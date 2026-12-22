# fiyat-takip

İnternetten alacağın ürünlerin fiyatını takip eden küçük bir komut satırı aracı. Ürünü eklersin, `kontrol` dedikçe fiyatı yeniden okur, ne kadar değiştiğini ve hedefinin altına inip inmediğini söyler.

```
$ fiyat-takip ekle https://ornek-magaza.com/kulaklik --hedef 850
#1 Kulaklık: 1.000,00 TRY

$ fiyat-takip kontrol
#1 Kulaklık: 800,00 TRY (%20.0 düştü)  <- hedefin altında

$ fiyat-takip gecmis 1
2026-12-23 09:00:00  1.000,00 TRY
2026-12-24 09:00:00  800,00 TRY
```

## Kurulum

Python 3.10 veya üstü gerekir.

```
git clone https://github.com/kayayusufsahin/fiyat-takip
cd fiyat-takip
pip install .
```

## Fiyatı nereden buluyor?

Her site için ayrı seçici yazmak yerine sayfadaki yapısal veriye bakıyor:

1. JSON-LD içindeki `Product` kaydı
2. `product:price:amount` ve `og:price:amount` meta etiketleri

Mağazalar bu alanları arama motorları için dolduruyor, o yüzden sayfa tasarımı değişince bozulmuyor. İkisi de yoksa tahmin yürütmek yerine hata veriyor.

Fiyatlar `Decimal` ile hesaplanıp SQLite'ta metin olarak tutuluyor. `1.299` ve `1.299,90` gibi Türkçe yazımlar da okunuyor.

## Otomatik çalıştırma

Linux'ta cron ile her sabah 9'da:

```
0 9 * * * fiyat-takip kontrol
```

Bir ürün okunamazsa diğerlerine devam eder, sonunda çıkış kodu 1 olur.

## Sınırlar

- Fiyatı JavaScript ile yükleyen sitelerde çalışmaz
- Bazı siteler otomatik erişime izin vermez, kullanım koşullarına bak
- İstekler arasında 2 saniye bekler

## Test

```
pip install -e ".[dev]"
pytest
```
