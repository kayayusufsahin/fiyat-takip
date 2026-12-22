from decimal import Decimal

import pytest

from fiyat_takip.extract import PriceNotFound, extract, parse_price


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1299", "1299"),
        ("1.299 TL", "1299"),
        ("1.299,90 TL", "1299.90"),
        ("₺ 1,299.90", "1299.90"),
        ("49,9", "49.9"),
        ("1.234.567", "1234567"),
        ("12 499,00 TL", "12499.00"),
    ],
)
def test_parse_price(text, expected):
    assert parse_price(text) == Decimal(expected)


def test_parse_price_rejects_text_without_digits():
    with pytest.raises(ValueError):
        parse_price("fiyat sorunuz")


def ld(body):
    return f'<script type="application/ld+json">{body}</script>'


def test_reads_json_ld_inside_graph():
    html = ld('{"@graph": [{"@type": "WebPage"}, {"@type": "Product", "name": " Kulaklık ",'
              ' "offers": {"@type": "Offer", "price": "899.50", "priceCurrency": "TRY"}}]}')

    product = extract(html)

    assert (product.name, product.price, product.currency) == ("Kulaklık", Decimal("899.50"), "TRY")


def test_aggregate_offer_uses_lowest_price():
    html = ld('{"@type": ["Product"], "name": "Klavye", "offers": {"lowPrice": 700, "highPrice": 950}}')

    assert extract(html).price == Decimal("700")


def test_broken_json_ld_falls_back_to_meta():
    html = (ld("{bozuk")
            + '<meta property="og:title" content="Mouse">'
            + '<meta property="product:price:amount" content="1.499,00">'
            + '<meta property="product:price:currency" content="TRY">')

    product = extract(html)

    assert (product.name, product.price) == ("Mouse", Decimal("1499.00"))


@pytest.mark.parametrize("html", ["<p>499 TL</p>", ld('{"@type": "Product", "offers": {"price": 0}}')])
def test_missing_or_zero_price_is_an_error(html):
    with pytest.raises(PriceNotFound):
        extract(html)
