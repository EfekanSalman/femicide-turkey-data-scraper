import pandas as pd
import pytest

from femicide_scraper.translations import tr_lower, translate_frame, translate_value


def test_tr_lower_handles_dotted_and_dotless_i():
    assert tr_lower("İSTANBUL") == "istanbul"
    assert tr_lower("ISPARTA") == "ısparta"


@pytest.mark.parametrize(
    ("column", "raw", "expected"),
    [
        ("Perpetrator", "Eski Kocası", "Ex-Husband"),
        ("Perpetrator", "Eskİ Kocası", "Ex-Husband"),
        ("Perpetrator", "Kızının Eski Sevgilisi", "Daughter's Ex-Partner"),
        ("Perpetrator", "Tanıdığı\xa0Birisi", "Acquaintance"),
        ("Perpetrator", "Abisi, Babası", "Older Brother, Father"),
        ("Age", "Re\x01şit", "Adult"),
        ("Age", "Rşit", "Adult"),
        ("Status", "Tutuku", "Arrested"),
        ("Reason", "Tartışma, Boşanma Talebi", "Argument, Wanting divorce"),
        ("Protection_Order", "YoK", "No"),
    ],
)
def test_translate_value(column, raw, expected):
    assert translate_value(column, raw) == expected


def test_compound_value_is_not_half_translated():
    assert translate_value("Reason", "Tartışma, tamamen bilinmeyen sebep") is None


def test_unrelated_short_words_are_not_fuzzy_matched():
    assert translate_value("Status", "Kar") is None


def test_translate_frame_keeps_numeric_ages_and_reports_leftovers():
    df = pd.DataFrame({"Age": ["Reşit", "25", None], "Perpetrator": ["Kocası", "Komşu abla", None]})
    out, unmatched = translate_frame(df)
    assert out["Age"].tolist()[:2] == ["Adult", "25"]
    assert out["Perpetrator"].iloc[0] == "Husband"
    assert out["Perpetrator"].iloc[1] == "Komşu abla"  # kept as-is
    assert unmatched == {"Perpetrator": ["Komşu abla"]}  # numeric age not reported


def test_translated_values_survive_a_csv_round_trip(tmp_path):
    out, _ = translate_frame(pd.DataFrame({"Protection_Order": ["Yok"], "Status": ["Yok"]}))
    path = tmp_path / "x.csv"
    out.to_csv(path, index=False)
    back = pd.read_csv(path)
    assert back["Protection_Order"].iloc[0] == "No"
    assert not back["Status"].isna().any()  # not the string "None" -> NaN
