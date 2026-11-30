# WooCommerce Scraper

Export every product from a WooCommerce store to **CSV** or **JSON** with one command. This free, open-source Python script uses the official WooCommerce REST API. It handles pagination, retries and rate limits for you.

> **Don't have admin access to the store?**
> This script needs the store's API keys, so it only works on stores you own or manage.
> To scrape products from **any** WooCommerce store, including ones that block scrapers, use **[ProdSift](https://prodsift.com/woocommerce-scraper)**. It needs no code or keys and gives you a clean CSV in minutes.

## What it exports

One row per product, with the values exactly as WooCommerce returns them:

| Column | |
|---|---|
| `id`, `name`, `slug`, `type`, `status`, `sku` | Product basics |
| `price`, `regular_price`, `sale_price` | Prices |
| `stock_status`, `stock_quantity` | Stock |
| `categories`, `tags` | Names, separated by ` \| ` |
| `images` | Every image URL, separated by ` \| ` |
| `permalink`, `date_created`, `date_modified` | Links and dates |
| `short_description`, `description` | HTML |

Use `--json` to get the full raw API response for every product, including variation IDs, attributes, dimensions and meta data.

## Install

Requires Python 3.9 or newer.

```bash
git clone https://github.com/sunjolabs/woocommerce-scraper.git
cd woocommerce-scraper
pip install -r requirements.txt
```

## Get your API keys

1. In WordPress, go to **WooCommerce → Settings → Advanced → REST API**.
2. Click **Add key**, give it a description, and set **Permissions** to **Read**.
3. Click **Generate API key** and copy the **Consumer key** (`ck_…`) and **Consumer secret** (`cs_…`).

Read permission is all the script needs. It never changes anything in your store.

## Usage

```bash
python woocommerce_scraper.py https://yourstore.com --key ck_xxx --secret cs_xxx
```

This saves `products.csv` in the current folder. To keep the keys out of your shell history, set them as environment variables:

```bash
export WC_CONSUMER_KEY=ck_xxx
export WC_CONSUMER_SECRET=cs_xxx
python woocommerce_scraper.py https://yourstore.com
```

### Options

| Option | Default | |
|---|---|---|
| `--csv FILE` | `products.csv` | Where to save the CSV |
| `--json FILE` | | Save the full raw JSON as well (or instead) |
| `--status` | `publish` | `publish`, `draft`, `pending`, `private` or `any` |

```bash
# Every product, including drafts, as CSV and JSON
python woocommerce_scraper.py https://yourstore.com --status any --csv all.csv --json all.json
```

## Troubleshooting

**"The store rejected your API keys"**: check that you copied both keys and that the key has Read permission. Some hosts strip the login header from requests. The script detects this and retries automatically using the method WooCommerce documents for those hosts.

**"The WooCommerce REST API wasn't found"**: make sure WooCommerce is active and that **Settings → Permalinks** isn't set to *Plain*.

**Your store uses `http://`**: the keys are sent unencrypted. Use `https://` if your store supports it.

## Scraping stores you don't own

The WooCommerce REST API only opens with the store owner's keys. To export products from a competitor, a supplier or any public WooCommerce store, use **[ProdSift](https://prodsift.com/woocommerce-scraper)**:

- **No code or API keys.** Paste the store URL and download a CSV.
- **Variations, images and descriptions** are already formatted for import.
- **Stores that block scrapers** work through the free [Chrome extension](https://prodsift.com/chrome-extension).
- **Shopify stores too:** see the [Shopify scraper](https://prodsift.com/shopify-scraper).

## Related

- [shopify-scraper](https://github.com/sunjolabs/shopify-scraper): the same for Shopify stores.

## License

MIT. See [LICENSE](LICENSE).
