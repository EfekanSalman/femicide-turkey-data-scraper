import pandas as pd
from bs4 import BeautifulSoup

from femicide_scraper import scraper

# Mirrors the real details.aspx layout: label and value on separate lines.
DETAIL_HTML = """
<html><body><nav>Anasayfa Veriler</nav>
<p>Ad Soyad:</p><p>Ayşe Örnek</p>
<p>Maktülün yaşı:</p><p>Reşit</p>
<p>İl/ilçe:</p><p>Aksaray/Merkez</p>
<p>Tarih:</p><p>12/11/2026</p>
<p>Neden öldürüldü:</p><p>Reddedilme</p>
<p>Kim tarafından öldürüldü:</p><p>Eski Kocası</p>
<p>Korunma talebi:</p><p>Yok</p>
<p>Öldürülme şekli:</p><p>Kesici Alet</p>
<p>Failin durumu:</p><p>Tutuklu</p>
<p>Kaynak:</p><p>https://example.com/a</p><p>https://example.com/b</p>
</body></html>
"""


def parse(html: str) -> dict:
    return scraper.parse_detail_page(BeautifulSoup(html, "html.parser"))


def test_parse_detail_page_extracts_all_fields():
    data = parse(DETAIL_HTML)
    assert data["Age"] == "Reşit"
    assert data["City"] == "Aksaray"
    assert data["District"] == "Merkez"
    assert data["Date"] == "12/11/2026"
    assert data["Perpetrator"] == "Eski Kocası"
    assert data["Method_of_Killing"] == "Kesici Alet"
    assert data["Status"] == "Tutuklu"


def test_parse_detail_page_joins_multiple_sources():
    assert parse(DETAIL_HTML)["News_Source"] == "https://example.com/a | https://example.com/b"


def test_parse_detail_page_accepts_same_line_values_and_turkish_case():
    data = parse("<p>İL/İLÇE: İstanbul</p><p>TARİH: 01/02/2020</p>")
    assert data["City"] == "İstanbul"
    assert data["Date"] == "01/02/2020"


def test_parse_detail_page_does_not_treat_unrelated_text_as_a_field():
    assert "City" not in parse("<p>Detail: il/ilçe is not here</p>")


def test_parse_detail_page_snippet_skips_site_menu():
    assert not parse(DETAIL_HTML)["Details_Raw"].startswith("Anasayfa")


def test_is_record_link():
    assert scraper.is_record_link("Ayşe Örnek", "details.aspx?id=12")
    assert not scraper.is_record_link("ENGLISH", "popen.html")
    assert not scraper.is_record_link("", "details.aspx?id=12")


def test_parse_date_accepts_messy_formats():
    assert scraper.parse_date("05/010/2025") == pd.Timestamp(2025, 10, 5)
    assert scraper.parse_date("04.07.2017") == pd.Timestamp(2017, 7, 4)
    assert scraper.parse_date("26/07/ 2010") == pd.Timestamp(2010, 7, 26)


def test_parse_date_rejects_invalid_values():
    assert pd.isna(scraper.parse_date("31/02/2020"))
    assert pd.isna(scraper.parse_date("not a date"))
    assert pd.isna(scraper.parse_date(None))


def test_add_year_keeps_unparseable_dates_empty():
    df = scraper.add_year(pd.DataFrame({"Date": ["01/01/2019", "bad"]}))
    assert df["Year"].iloc[0] == 2019
    assert pd.isna(df["Year"].iloc[1])


def test_save_and_resume_skips_only_successful_rows(tmp_path):
    path = tmp_path / "out.csv"
    rows = [
        {"Name": "A", "Source_Link": "l1", "Date": "01/01/2020"},
        {"Name": "B", "Source_Link": "l2", "Error": "HTTPError: 403"},
    ]
    scraper.save(rows, path)
    resumed = scraper.load_existing(path)
    assert [r["Source_Link"] for r in resumed] == ["l1"]
    assert "Year" not in resumed[0]  # derived again on save
