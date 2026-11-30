#!/usr/bin/env python3
"""
WooCommerce Scraper - export every product from your WooCommerce store to CSV or JSON.

Uses the official WooCommerce REST API (v3) with the store's API keys, so it only
works on stores you own or manage. Don't have admin access? See https://prodsift.com

Usage:
    python woocommerce_scraper.py https://yourstore.com --key ck_xxx --secret cs_xxx
    python woocommerce_scraper.py https://yourstore.com --json products.json
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from typing import Any, Iterator
from urllib.parse import urlparse

import requests

__version__ = "1.0.0"

PER_PAGE = 100  # the API's maximum
TIMEOUT = 30
MAX_RETRIES = 4
USER_AGENT = f"woocommerce-scraper/{__version__} (+https://github.com/sunjolabs/woocommerce-scraper)"

CSV_FIELDS = [
    "id",
    "name",
    "slug",
    "type",
    "status",
    "sku",
    "price",
    "regular_price",
    "sale_price",
    "stock_status",
    "stock_quantity",
    "categories",
    "tags",
    "images",
    "permalink",
    "date_created",
    "date_modified",
    "short_description",
    "description",
]


class ScraperError(Exception):
    pass


class WooCommerceClient:
    def __init__(self, store_url: str, key: str, secret: str) -> None:
        self.base = normalise_store_url(store_url)
        self.key = key
        self.secret = secret
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
        # Some hosts strip the Authorization header. WooCommerce also accepts the
        # keys as query parameters over HTTPS, so we fall back to that on a 401.
        self.use_query_auth = False

    def _request(self, path: str, params: dict[str, Any]) -> requests.Response:
        url = f"{self.base}/wp-json/wc/v3/{path.lstrip('/')}"
        for attempt in range(MAX_RETRIES + 1):
            query = dict(params)
            auth = None
            if self.use_query_auth:
                query.update(consumer_key=self.key, consumer_secret=self.secret)
            else:
                auth = (self.key, self.secret)

            try:
                resp = self.session.get(url, params=query, auth=auth, timeout=TIMEOUT)
            except requests.RequestException as exc:
                if attempt == MAX_RETRIES:
                    raise ScraperError(f"Could not reach {self.base}: {exc}") from exc
                backoff(attempt)
                continue

            if resp.status_code == 401 and not self.use_query_auth:
                self.use_query_auth = True
                continue
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt == MAX_RETRIES:
                    break
                wait = retry_after(resp) or backoff_seconds(attempt)
                time.sleep(wait)
                continue
            return resp

        raise ScraperError(f"The store kept failing ({resp.status_code}) after {MAX_RETRIES} retries.")

    def products(self, status: str) -> Iterator[dict[str, Any]]:
        page = 1
        total_pages = None
        while True:
            resp = self._request(
                "products",
                {"per_page": PER_PAGE, "page": page, "status": status, "orderby": "id", "order": "asc"},
            )
            if resp.status_code != 200:
                raise ScraperError(explain_error(resp))
            try:
                batch = resp.json()
            except ValueError as exc:
                raise ScraperError(
                    "The store didn't return JSON. Check the URL and that the WooCommerce REST API is enabled."
                ) from exc
            if not isinstance(batch, list):
                raise ScraperError("Unexpected response from the WooCommerce API.")

            if total_pages is None:
                total_pages = int(resp.headers.get("X-WP-TotalPages", "0") or 0)
                total = resp.headers.get("X-WP-Total")
                if total:
                    log(f"Found {total} products")

            yield from batch

            if not batch or len(batch) < PER_PAGE or (total_pages and page >= total_pages):
                return
            page += 1


def normalise_store_url(url: str) -> str:
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    if not parsed.netloc:
        raise ScraperError(f"Not a valid store URL: {url}")
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/')}"


def explain_error(resp: requests.Response) -> str:
    code = ""
    message = ""
    try:
        body = resp.json()
        code = body.get("code", "")
        message = body.get("message", "")
    except ValueError:
        pass

    if resp.status_code == 401 or code in ("woocommerce_rest_cannot_view", "woocommerce_rest_authentication_error"):
        return (
            "The store rejected your API keys. Check the key and secret, and that the key has Read permission "
            "(WooCommerce > Settings > Advanced > REST API).\n"
            "Don't have admin access to this store? Use https://prodsift.com/woocommerce-scraper instead."
        )
    if resp.status_code == 404 or code == "rest_no_route":
        return (
            "The WooCommerce REST API wasn't found at this address. Make sure WooCommerce is active and "
            "WordPress permalinks are not set to 'Plain' (Settings > Permalinks)."
        )
    detail = f": {message}" if message else ""
    return f"The store returned HTTP {resp.status_code}{detail}"


def retry_after(resp: requests.Response) -> float | None:
    value = resp.headers.get("Retry-After")
    try:
        return float(value) if value else None
    except ValueError:
        return None


def backoff_seconds(attempt: int) -> float:
    return min(2 ** attempt * 2, 30)


def backoff(attempt: int) -> None:
    time.sleep(backoff_seconds(attempt))


def to_row(product: dict[str, Any]) -> dict[str, Any]:
    row = {field: product.get(field, "") for field in CSV_FIELDS}
    row["categories"] = " | ".join(c.get("name", "") for c in product.get("categories") or [])
    row["tags"] = " | ".join(t.get("name", "") for t in product.get("tags") or [])
    row["images"] = " | ".join(i.get("src", "") for i in product.get("images") or [])
    if row["stock_quantity"] is None:
        row["stock_quantity"] = ""
    return row


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export every product from your WooCommerce store using the official REST API.",
    )
    parser.add_argument("store", help="Store URL, e.g. https://yourstore.com")
    parser.add_argument("--key", default=os.environ.get("WC_CONSUMER_KEY"), help="Consumer key (or set WC_CONSUMER_KEY)")
    parser.add_argument(
        "--secret", default=os.environ.get("WC_CONSUMER_SECRET"), help="Consumer secret (or set WC_CONSUMER_SECRET)"
    )
    parser.add_argument("--csv", dest="csv_path", default=None, help="CSV output file (default: products.csv)")
    parser.add_argument("--json", dest="json_path", default=None, help="Also/instead write the full raw JSON here")
    parser.add_argument(
        "--status",
        default="publish",
        choices=["publish", "draft", "pending", "private", "any"],
        help="Which products to export (default: publish)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)
    if not args.csv_path and not args.json_path:
        args.csv_path = "products.csv"
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.key or not args.secret:
        log(
            "API keys are required: pass --key and --secret, or set WC_CONSUMER_KEY and WC_CONSUMER_SECRET.\n"
            "Create them in WooCommerce > Settings > Advanced > REST API (Read permission is enough).\n"
            "Don't have admin access to this store? Use https://prodsift.com/woocommerce-scraper instead."
        )
        return 2

    try:
        client = WooCommerceClient(args.store, args.key, args.secret)
        if client.base.startswith("http://"):
            log("Warning: this store uses http://, so your API keys are sent unencrypted.")

        products: list[dict[str, Any]] = []
        for product in client.products(args.status):
            products.append(product)
            if len(products) % PER_PAGE == 0:
                log(f"  {len(products)} products...")
    except ScraperError as exc:
        log(f"Error: {exc}")
        return 1
    except KeyboardInterrupt:
        log("Stopped.")
        return 130

    if args.csv_path:
        with open(args.csv_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(to_row(p) for p in products)
        log(f"Saved {len(products)} products to {args.csv_path}")

    if args.json_path:
        with open(args.json_path, "w", encoding="utf-8") as f:
            json.dump(products, f, ensure_ascii=False, indent=2)
        log(f"Saved {len(products)} products to {args.json_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
