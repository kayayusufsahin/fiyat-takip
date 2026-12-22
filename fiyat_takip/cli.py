import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

from .extract import PriceNotFound, extract, parse_price
from .storage import DuplicateUrl, Storage

USER_AGENT = "fiyat-takip/0.1 (+https://github.com/kayayusufsahin/fiyat-takip)"
DELAY_SECONDS = 2


def fetch(url):
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=15)
    response.raise_for_status()
    return response.text


def money(price, currency):
    text = f"{price:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return f"{text} {currency}"


def cmd_add(storage, args):
    product = extract(fetch(args.url))
    try:
        product_id = storage.add(args.url, product, args.hedef, datetime.now())
    except DuplicateUrl:
        print("Bu ürün zaten listede.", file=sys.stderr)
        return 1
    print(f"#{product_id} {product.name}: {money(product.price, product.currency)}")
    return 0


def cmd_check(storage, args):
    failed = False
    for index, item in enumerate(storage.products()):
        if index:
            time.sleep(DELAY_SECONDS)
        try:
            product = extract(fetch(item["url"]))
        except (requests.RequestException, PriceNotFound) as error:
            # Bir site cevap vermiyor diye diğer ürünler atlanmasın.
            print(f"#{item['id']} {item['name']}: okunamadı ({error})", file=sys.stderr)
            failed = True
            continue

        storage.record(item["id"], product, datetime.now())
        print(f"#{item['id']} {item['name']}: {describe(item, product)}")
    return 1 if failed else 0


def describe(item, product):
    now = money(product.price, product.currency)
    if product.currency != item["currency"]:
        return f"{now} (para birimi değişti)"

    text = now
    if product.price != item["price"]:
        change = (product.price - item["price"]) / item["price"] * 100
        text += f" (%{abs(change):.1f} {'düştü' if change < 0 else 'arttı'})"
    if item["target"] is not None and product.price <= item["target"]:
        text += "  <- hedefin altında"
    return text


def cmd_list(storage, args):
    for item in storage.products():
        target = f", hedef {money(item['target'], item['currency'])}" if item["target"] is not None else ""
        print(f"#{item['id']} {item['name']}: {money(item['price'], item['currency'])}{target}")
    return 0


def cmd_history(storage, args):
    rows = storage.history(args.id)
    if not rows:
        print("Böyle bir ürün yok.", file=sys.stderr)
        return 1
    for price, currency, seen_at in rows:
        print(f"{seen_at.replace('T', ' ')}  {money(price, currency)}")
    return 0


def cmd_remove(storage, args):
    if storage.remove(args.id):
        return 0
    print("Böyle bir ürün yok.", file=sys.stderr)
    return 1


def build_parser():
    parser = argparse.ArgumentParser(prog="fiyat-takip", description="Ürün fiyatlarını takip eder.")
    parser.add_argument(
        "--db",
        default=os.environ.get("FIYAT_TAKIP_DB", Path.home() / "fiyat-takip.db"),
        help="veritabanı dosyası (varsayılan: %(default)s)",
    )
    commands = parser.add_subparsers(required=True, metavar="komut")

    add = commands.add_parser("ekle", help="ürünü listeye ekle")
    add.add_argument("url")
    add.add_argument("--hedef", type=parse_price, help="bu fiyatın altına inince belirt")
    add.set_defaults(run=cmd_add)

    commands.add_parser("kontrol", help="bütün fiyatları yenile").set_defaults(run=cmd_check)
    commands.add_parser("liste", help="takip edilen ürünler").set_defaults(run=cmd_list)

    for name, text, run in (("gecmis", "fiyat geçmişi", cmd_history), ("sil", "ürünü listeden çıkar", cmd_remove)):
        command = commands.add_parser(name, help=text)
        command.add_argument("id", type=int)
        command.set_defaults(run=run)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    storage = Storage(args.db)
    try:
        return args.run(storage, args)
    except (requests.RequestException, PriceNotFound) as error:
        print(f"Hata: {error}", file=sys.stderr)
        return 1
    finally:
        storage.close()
