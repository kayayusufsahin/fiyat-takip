"""HTML içinden ürün adı ve fiyatını bulur. Ağ erişimi yoktur."""

import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup


class PriceNotFound(Exception):
    pass


@dataclass(frozen=True)
class Product:
    name: str
    price: Decimal
    currency: str


def parse_price(text):
    """İnsan için yazılmış fiyatı çevirir: '1.299,90 TL', '1,299.90', '1.299' ..."""
    match = re.search(r"\d[\d.,\s]*", text)
    if not match:
        raise ValueError(f"fiyat okunamadı: {text!r}")

    number = re.sub(r"\s", "", match.group()).rstrip(".,")
    last = max(number.rfind("."), number.rfind(","))
    if last == -1:
        return Decimal(number)

    separator = number[last]
    digits_after = len(number) - last - 1
    # Tek tür ayraç var ve ardından üç hane geliyorsa binlik ayraçtır: 1.299 -> 1299
    only_one_kind = not ({".", ","} - {separator}) & set(number)
    if only_one_kind and (digits_after == 3 or number.count(separator) > 1):
        return Decimal(re.sub(r"[.,]", "", number))

    whole = re.sub(r"[.,]", "", number[:last])
    return Decimal(f"{whole}.{number[last + 1:]}")


def extract(html):
    soup = BeautifulSoup(html, "html.parser")
    product = _from_json_ld(soup) or _from_meta(soup)
    if product is None:
        raise PriceNotFound("sayfada fiyat bilgisi bulunamadı")
    return product


def _from_json_ld(soup):
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except json.JSONDecodeError:
            continue

        for node in _walk(data):
            types = node.get("@type")
            if "Product" not in (types if isinstance(types, list) else [types]):
                continue
            for offer in _walk(node.get("offers")):
                price = _machine_price(offer.get("price", offer.get("lowPrice")))
                if price is not None:
                    return Product(str(node.get("name", "")).strip(), price, offer.get("priceCurrency", "TRY"))
    return None


def _from_meta(soup):
    for key in ("product:price:amount", "og:price:amount"):
        tag = soup.find("meta", property=key)
        price = _machine_price(tag.get("content")) if tag else None
        if price is not None:
            currency = soup.find("meta", property=key.replace("amount", "currency"))
            return Product(_title(soup), price, currency.get("content", "TRY") if currency else "TRY")
    return None


def _walk(data):
    """İç içe liste ve sözlüklerdeki bütün sözlükleri dolaşır."""
    if isinstance(data, list):
        for item in data:
            yield from _walk(item)
    elif isinstance(data, dict):
        yield data
        for value in data.values():
            if isinstance(value, (dict, list)):
                yield from _walk(value)


def _machine_price(value):
    # Yapısal veride ondalık ayracı noktadır, bu yüzden 1.299 burada bin iki yüz doksan dokuz değildir.
    # Buna uymayan siteler için parse_price'a düşülür.
    if value is None or isinstance(value, bool):
        return None
    try:
        price = Decimal(str(value).strip())
    except InvalidOperation:
        try:
            price = parse_price(str(value))
        except ValueError:
            return None
    return price if price.is_finite() and price > 0 else None


def _title(soup):
    tag = soup.find("meta", property="og:title")
    if tag and tag.get("content"):
        return tag["content"].strip()
    return soup.title.get_text(strip=True) if soup.title else ""
