"""Text normalisation shared by the safety engine and the interview extractor.

Handles: case, Latin diacritics (é→e), Arabic letter variants (أإآ→ا, ة→ه, ى→ي),
tashkeel and tatweel, typographic apostrophes, and keeps Arabizi digits (3, 5, 7, 9).
"""
from __future__ import annotations

import re
import unicodedata

_AR_DIACRITICS = re.compile(r"[ً-ٰٟۖ-ۭـ]")
_AR_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي"})
_ARABIC_CHAR = re.compile(r"[؀-ۿ]")
_WS = re.compile(r"\s+")


def strip_latin_accents(text: str) -> str:
    out = []
    for ch in unicodedata.normalize("NFD", text):
        if unicodedata.category(ch) == "Mn" and not ("؀" <= ch <= "ۿ"):
            continue
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))


def normalize(text: str) -> str:
    t = text.replace("’", "'").replace("`", "'").replace("‘", "'")
    t = t.lower()
    t = _AR_DIACRITICS.sub("", t)
    t = t.translate(_AR_MAP)
    t = strip_latin_accents(t)
    t = t.replace("œ", "oe").replace("æ", "ae")
    return _WS.sub(" ", t).strip()


def has_arabic(text: str) -> bool:
    return bool(_ARABIC_CHAR.search(text))


_FR_MARKERS = {
    "je", "j'ai", "j", "mal", "douleur", "depuis", "le", "la", "les", "et", "est", "pas", "mon", "ma", "mes",
    "une", "un", "des", "avec", "sans", "tres", "fievre", "tete", "ventre", "oui", "non", "bonjour", "suis",
    "ai", "il", "elle", "c'est", "jours", "semaine",
}
_EN_MARKERS = {
    "i", "i'm", "im", "my", "have", "pain", "the", "and", "is", "it", "since", "for", "with", "hurts", "feel",
    "yes", "no", "hello", "hi", "days", "week", "a", "an", "of", "in", "am", "been", "headache", "really",
}
_TN_LATIN_MARKERS = {
    "barcha", "3andi", "nheb", "ya3tik", "sa7a", "chnowa", "chnoua", "behi", "mouch", "fi", "ama", "tawa",
    "wji3a", "yewja3", "ywja3ni", "s5ana", "skhana", "rasi", "kerchi", "sadri", "ena", "inti", "enti",
    "nafsi", "dokha", "ma3andich", "manajamch", "l7ar", "3la", "w", "9a3ed", "nhar", "ayam",
}
_TN_AR_MARKERS = {"برشا", "توا", "نحب", "شنوه", "شنيه", "باهي", "موش", "ماعنديش", "عنديش", "كرشي", "راسي", "ياسر", "برشه", "نجمش", "سخانه"}


def detect_language(text: str) -> str:
    """Returns one of: fr, en, ar, tn (Tunisian Derja, Arabic script or Arabizi)."""
    t = normalize(text)
    tokens = re.findall(r"[\w']+", t)
    if has_arabic(t):
        tn = sum(1 for tok in tokens if tok in _TN_AR_MARKERS or (tok.startswith("ما") and tok.endswith("ش") and len(tok) > 3))
        return "tn" if tn else "ar"
    arabizi = sum(1 for tok in tokens if tok in _TN_LATIN_MARKERS or re.search(r"[a-z][3579][a-z]|^[3579][a-z]|[a-z][3579]$", tok))
    fr = sum(1 for tok in tokens if tok in _FR_MARKERS)
    en = sum(1 for tok in tokens if tok in _EN_MARKERS)
    if arabizi >= 1 and arabizi >= max(fr, en) * 0.6:
        return "tn"
    if fr == en == 0:
        return "unknown"
    return "fr" if fr >= en else "en"
