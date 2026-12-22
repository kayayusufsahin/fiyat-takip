import pytest
import requests

from fiyat_takip import cli

URL = "https://magaza.test/kulaklik"


def page(price):
    return ('<script type="application/ld+json">{"@type": "Product", "name": "Kulaklık",'
            f' "offers": {{"price": "{price}", "priceCurrency": "TRY"}}}}</script>')


@pytest.fixture
def run(tmp_path, monkeypatch):
    pages = {}

    def fake_fetch(url):
        if url not in pages:
            raise requests.ConnectionError("bağlantı yok")
        return pages[url]

    monkeypatch.setattr(cli, "fetch", fake_fetch)
    monkeypatch.setattr(cli, "DELAY_SECONDS", 0)

    def _run(*args):
        return cli.main(["--db", str(tmp_path / "test.db"), *args])

    _run.pages = pages
    return _run


def test_price_drop_below_target_is_reported(run, capsys):
    run.pages[URL] = page("1000.00")
    assert run("ekle", URL, "--hedef", "850") == 0
    run.pages[URL] = page("800.00")

    assert run("kontrol") == 0

    out = capsys.readouterr().out
    assert "800,00 TRY (%20.0 düştü)  <- hedefin altında" in out


def test_one_failing_site_does_not_stop_the_others(run, capsys):
    other = "https://diger.test/urun"
    run.pages.update({URL: page("100"), other: page("200")})
    run("ekle", URL)
    run("ekle", other)
    del run.pages[URL]
    run.pages[other] = page("220")

    assert run("kontrol") == 1

    captured = capsys.readouterr()
    assert "#1 Kulaklık: okunamadı" in captured.err
    assert "#2 Kulaklık: 220,00 TRY (%10.0 arttı)" in captured.out


def test_same_url_is_added_once(run):
    run.pages[URL] = page("100")

    assert run("ekle", URL) == 0
    assert run("ekle", URL) == 1


def test_removing_a_product_removes_its_history(run):
    run.pages[URL] = page("100")
    run("ekle", URL)

    assert run("sil", "1") == 0
    assert run("gecmis", "1") == 1
