"""Turkish -> English value mappings shared by the scraper pipeline.

The scraper stores raw (Turkish) data; translation is a separate, repeatable
step so no information is lost and the mappings live in exactly one place.

Because the source fields are free text typed by many editors, a value is
translated in this order:

1. exact match against the column's dictionary (after normalising case,
   whitespace and invisible characters),
2. structural composition for ``Perpetrator`` ("Eski Kocası" -> "Ex-Husband",
   "Kızının Sevgilisi" -> "Daughter's Partner"),
3. typo correction by close match against the dictionary keys,
4. splitting compound values ("Tartışma, Boşanma Talebi") and translating each
   part.

A compound value is translated only if *every* part is, so output is never a
confusing half-translated mix. Anything left over stays Turkish and is reported.
"""

from __future__ import annotations

import difflib
import re
import unicodedata

import pandas as pd

FUZZY_CUTOFF = 0.85
_SPLIT_RE = re.compile(r"\s*(?:,|;|/|\s-\s|\sve\s)\s*")


def tr_lower(text: str) -> str:
    """Lower-case Turkish text correctly (İ -> i, I -> ı), preserving length."""
    return text.replace("İ", "i").replace("I", "ı").lower()


def _norm(value: str) -> str:
    """Normalise for lookup: drop control chars, unify spaces, Turkish-lowercase."""
    text = "".join(
        " " if ch.isspace() else ch
        for ch in str(value)
        if not unicodedata.category(ch).startswith("C") or ch.isspace()
    )
    return " ".join(tr_lower(text).split()).strip(" .")


# --------------------------------------------------------------------------- #
# Dictionaries (Turkish key -> English value)
# --------------------------------------------------------------------------- #
UNKNOWN = {"Bilinmiyor": "Unknown", "Belirtilmemiş": "Unknown", "-": "Unknown"}
UNDETERMINED = {"Tespit Edilemeyen": "Undetermined", "Tespit EdilemeyenBilinmiyor": "Undetermined"}

AGE = {
    "Reşit": "Adult",
    "Reşit Değil": "Minor",
    "Yaşlı": "Elderly",
    "Reşıt": "Adult",
    **UNKNOWN,
    **UNDETERMINED,
}

# Base relations; "Eski"/"Üvey"/"Dini Nikahlı" prefixes and "X'in" owners are composed.
PERPETRATOR = {
    "Koca": "Husband",
    "Kocası": "Husband",
    "Eşi": "Spouse",
    "Dini Nikahlı Kocası": "Religious-marriage Husband",
    "Dini Nikahlı Eşi": "Religious-marriage Spouse",
    "Sevgilisi": "Partner",
    "Sevgili": "Partner",
    "Nişanlısı": "Fiancé",
    "Erkek Arkadaş": "Boyfriend",
    "Erkek Arkadaşı": "Boyfriend",
    "Arkadaşı": "Friend",
    "İş Arkadaşı": "Coworker",
    "Komşusu": "Neighbor",
    "Oğul": "Son",
    "Oğlu": "Son",
    "Baba": "Father",
    "Babası": "Father",
    "Damadı": "Son-in-law",
    "Kayınpederi": "Father-in-law",
    "Kayınbiraderi": "Brother-in-law",
    "Eniştesi": "Brother-in-law",
    "Torunu": "Grandchild",
    "Erkek Kardeş": "Brother",
    "Erkek Kardeşi": "Brother",
    "Kardeşi": "Sibling",
    "Abi": "Older Brother",
    "Abisi": "Older Brother",
    "Ağabey": "Older Brother",
    "Abileri": "Older Brothers",
    "Amcası": "Uncle (paternal)",
    "Dayısı": "Uncle (maternal)",
    "Yeğeni": "Nephew",
    "Kuzeni": "Cousin",
    "Akraba": "Relative",
    "Akrabası": "Relative",
    "Akrabaları": "Relatives",
    "Tanıdık": "Acquaintance",
    "Tanıdığı Birisi": "Acquaintance",
    "Tanıdığı Biri": "Acquaintance",
    "Tanıdığı Birileri": "Acquaintances",
    "Yabancı": "Stranger",
    "Tanımadığı Birisi": "Stranger",
    "Tanımadığı Biri": "Stranger",
    "Tanımadığı Birileri": "Strangers",
    "Karısı": "Wife",
    "Dedesi": "Grandfather",
    "Annesi": "Mother",
    "Ailesi": "Family",
    "Torunları": "Grandchildren",
    "Patron": "Employer",
    "Küçük Oğlu": "Younger Son",
    "Hırsız": "Thief",
    "Aile Meclisi": "Family council",
    "Dayısı ve Eşi": "Uncle and his wife",
    **UNKNOWN,
    **UNDETERMINED,
}
PERPETRATOR_PREFIXES = {  # concatenated directly; the value carries its own separator
    "eski": "Ex-",
    "üvey": "Step-",
    "dini nikahlı": "Religious-marriage ",
}
PERPETRATOR_OWNERS = {
    "kızının": "Daughter's",
    "annesinin": "Mother's",
    "kocasının": "Husband's",
    "arkadaşının": "Friend's",
    "sevgilisinin": "Partner's",
    "kız kardeşinin": "Sister's",
    "oğlunun": "Son's",
    "amcasının": "Uncle's",
    "dayısının": "Uncle's",
    "kuzeninin": "Cousin's",
    "babasının": "Father's",
    "eşinin": "Spouse's",
    "kardeşinin": "Sibling's",
}

REASON = {
    "Tartışma": "Argument",
    "Kıskançlık": "Jealousy",
    "Reddedilme": "Rejection",
    "Reddetme": "Rejection",
    "Boşanma Talebi": "Wanting divorce",
    "Boşanmak istemesi": "Wanting divorce",
    "Boşanma": "Divorce",
    "Ayrılma Talebi": "Wanting to break up",
    "Ayrılma isteği": "Wanting to break up",
    "Ayrılık": "Breakup",
    "Ayrılma": "Breakup",
    "Para": "Money",
    "Ekonomik": "Economic",
    "Miras": "Inheritance",
    "Gasp": "Robbery",
    "Hırsızlık": "Theft",
    "Namus": "Honor",
    "Töre": "Honor (custom)",
    "Töre Cinayeti": "Honor killing",
    "Husumet": "Feud",
    "Aile Husumeti": "Family feud",
    "İntikam": "Revenge",
    "Nefret Cinayeti": "Hate crime",
    "Aldatma": "Infidelity",
    "Aldatma Şüphesi": "Suspected infidelity",
    "Aldatılma Şüphesi": "Suspected infidelity",
    "Tecavüz": "Rape",
    "Kaza": "Accident",
    "Maganda Kurşunu": "Stray bullet",
    "Kriz ve İşsizlik": "Crisis and unemployment",
    "Şiddetli Geçimsizlik": "Severe marital discord",
    "Erkeğin istediği bir şeyin gerçekleşmemesi sebebiyle": "Man's wishes not fulfilled",
    "Kadın hayatına dair bir karar vermek istediği için": "Woman wanted to decide her own life",
    "Kendi Hayatına Dair Karar Verdiği İçin": "Woman decided about her own life",
    "Kızını Korurken": "While protecting her daughter",
    "Kızını Korumaya Çalışırken": "While protecting her daughter",
    "Annesini Korurken": "While protecting her mother",
    "Kız Kardeşini Korurken": "While protecting her sister",
    "Arkadaşını Korurken": "While protecting her friend",
    "Annesinin Boşanma Talebi": "Mother's divorce request",
    "Kriz": "Crisis",
    "Akrabasını Korurken": "While protecting a relative",
    "Başka Bir Kadını Korumak İçin": "To protect another woman",
    "Platonik Aşk": "Platonic love",
    "Dedikodu": "Gossip",
    "Anlaşmazlık": "Disagreement",
    "Kavga": "Fight",
    "Şiddet": "Violence",
    "Kaza Kurşunu": "Stray bullet",
    "Namus cinayeti": "Honor killing",
    "Evlilik Teklifini Reddetme": "Rejecting a marriage proposal",
    "Tecavüze uğrayıp katledildi": "Raped and killed",
    "Şüpheli": "Suspicious Death",
    "Şüpheli Ölüm": "Suspicious Death",
    **UNKNOWN,
    **UNDETERMINED,
}

PROTECTION = {
    "Yok": "No",
    "Yol": "No",
    "Yo": "No",
    "Var": "Yes",
    "Annesinin Var": "Yes (mother's)",
    "Jandarmaya şikayet": "Complaint to gendarmerie",
    "Var (Uzaklaştırma Kararı)": "Yes (restraining order)",
    "Var Uzaklaştırma Kararı": "Yes (restraining order)",
    "Var - Uzaklaştırma Kararı": "Yes (restraining order)",
    "Uzaklaştırma Kararı": "Yes (restraining order)",
    "Uzaklaştırma Kararı Var": "Yes (restraining order)",
    "Var (Koruma Kararı)": "Yes (protection order)",
    "Korunma Talebi Var": "Yes (protection requested)",
    "Korunma Altında": "Under protection",
    "Var - Kadın Sığınma Evi": "Yes (women's shelter)",
    "Var - Sığınmaevi": "Yes (shelter)",
    "Var - Verilmiş": "Yes (granted)",
    "Gerçekleşmemiş": "Not carried out",
    "Şikayetçi olmuş": "Had filed a complaint",
    "Polise Şikayet Var": "Police complaint filed",
    "Karokal Şikayeti Var": "Police complaint filed",
    "KADES çağrı": "KADES call",
    **UNKNOWN,
    **UNDETERMINED,
}

METHOD = {
    "Ateşli Silah": "Firearm",
    "Kesici Alet": "Sharp object",
    "Bıçaklama": "Stabbing",
    "Vurucu Alet": "Blunt object",
    "Vurucu Silah": "Blunt object",
    "Darp": "Beating",
    "Dövülme": "Beating",
    "İşkence": "Torture",
    "Boğularak": "Strangulation",
    "Boğulma": "Strangulation",
    "Boğma": "Strangulation",
    "Asılarak": "Hanging",
    "Asılma": "Hanging",
    "Yakılarak": "Burning",
    "Yanma": "Burning",
    "Yüksekten Düşme": "Fall from height",
    "Balkondan Düşme": "Fall from height",
    "İntihar": "Suicide",
    "Yanarak": "Burning",
    "Yakılma": "Burning",
    "Yangın": "Fire",
    "Araba Kazası": "Car accident",
    "Zehirlenme": "Poisoning",
    "Darbe": "Beating",
    "Sert Cisim": "Blunt object",
    "İlaç": "Medication",
    "Yüksek Dozda Uyuşturucu": "Drug overdose",
    "Karbonmonoksit Gazı": "Carbon monoxide",
    "Düşme": "Fall",
    "Atılma": "Thrown",
    **UNKNOWN,
    **UNDETERMINED,
}

STATUS = {
    "Tutuklu": "Arrested",
    "Tutuklandı": "Arrested",
    "Tutuklu Değil": "Not arrested",
    "İntihar": "Suicide",
    "İntihar Etti": "Suicide",
    "İntihara Teşebbüs": "Suicide attempt",
    "İntihar Teşebbüsü": "Suicide attempt",
    "Soruşturma Sürüyor": "Under investigation",
    "Soruşturma": "Under investigation",
    "Soruşturma Devam Ediyor": "Under investigation",
    "Yargılanıyor": "On trial",
    "Dava Sürüyor": "On trial",
    "Aranıyor": "Wanted",
    "Kaçak": "Fugitive",
    "Firar": "Fugitive",
    "Firarı": "Fugitive",
    "Yakalandı": "Caught",
    "Yakalanamadı": "Not caught",
    "Yakalama Kararı": "Arrest warrant",
    "Gözaltı": "In custody",
    "Gözaltında": "In custody",
    "4 kişi gözaltında": "4 people in custody",
    "Gözetim Altında": "Under surveillance",
    "Serbest": "Released",
    "Yok": "Not applicable",
    "Serbest Bırakıldı": "Released",
    "Ağır Yaralı": "Seriously injured",
    "Otopsi": "Autopsy",
    "Araştırılıyor": "Under investigation",
    "Tutuksuz Yargılanmak Üzere Serbest Bırakıldı": "Released pending trial",
    "Teslim oldu": "Surrendered",
    "Teslim oldu,sonucu bilinmiyor": "Surrendered, outcome unknown",
    "İtiraf etti,sonucu bilinmiyor": "Confessed, outcome unknown",
    "Öldü": "Died",
    "Polis Çatışmasına Öldü": "Died in clash with police",
    **UNKNOWN,
    **UNDETERMINED,
}

MAPPINGS: dict[str, dict[str, str]] = {
    "Age": AGE,
    "Perpetrator": PERPETRATOR,
    "Reason": REASON,
    "Protection_Order": PROTECTION,
    "Method_of_Killing": METHOD,
    "Status": STATUS,
}

_LOOKUP = {col: {_norm(k): v for k, v in m.items()} for col, m in MAPPINGS.items()}
_PREFIXES = {_norm(k): v for k, v in PERPETRATOR_PREFIXES.items()}
_OWNERS = {_norm(k): v for k, v in PERPETRATOR_OWNERS.items()}


# --------------------------------------------------------------------------- #
# Translation engine
# --------------------------------------------------------------------------- #
def _lookup_term(col: str, key: str, depth: int = 0) -> str | None:
    """Translate one normalised term: exact -> composition -> typo correction."""
    table = _LOOKUP[col]
    if key in table:
        return table[key]

    if col == "Perpetrator" and depth < 4:
        for owner, owner_en in _OWNERS.items():
            if key.startswith(owner + " "):
                rest = _lookup_term(col, key[len(owner) + 1 :], depth + 1)
                if rest:
                    return f"{owner_en} {rest}"
        for prefix, prefix_en in _PREFIXES.items():
            if key.startswith(prefix + " "):
                rest = _lookup_term(col, key[len(prefix) + 1 :], depth + 1)
                if rest:
                    return f"{prefix_en}{rest}"

    close = difflib.get_close_matches(key, table.keys(), n=1, cutoff=FUZZY_CUTOFF)
    return table[close[0]] if close else None


def translate_value(col: str, value: str) -> str | None:
    """Return the English value, or None if it cannot be fully translated."""
    key = _norm(value)
    if not key:
        return None
    hit = _lookup_term(col, key)
    if hit is not None:
        return hit

    parts = [p for p in _SPLIT_RE.split(key) if p]
    if len(parts) > 1:
        translated = [_lookup_term(col, p) for p in parts]
        if all(translated):
            return ", ".join(translated)
    return None


def translate_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    """Return a translated copy of ``df`` and the values left untranslated.

    Numeric ages (e.g. "25") are kept without being reported. The second return
    value lists, per column, the distinct values that could not be translated,
    most frequent first.
    """
    out = df.copy()
    unmatched: dict[str, list[str]] = {}

    for col in MAPPINGS:
        if col not in out.columns:
            continue

        cache = {v: translate_value(col, v) for v in out[col].dropna().unique()}
        original = out[col]
        translated = original.map(cache)
        out[col] = translated.where(translated.notna(), original)

        left = original[translated.isna() & original.notna()].astype(str).str.strip()
        left = left[~left.str.fullmatch(r"\d+")]
        if not left.empty:
            unmatched[col] = list(left.value_counts().index)

    return out, unmatched
