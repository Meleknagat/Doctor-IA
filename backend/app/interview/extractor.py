"""Deterministic extraction of structured clinical information from free text (EN/FR/AR/Derja)."""
from __future__ import annotations

import re

from ..safety.engine import detect, detect_regions
from ..safety.normalize import normalize

_NUM_WORDS = {
    # en
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "a couple of": 2, "a few": 3, "several": 4,
    # fr
    "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
    "quelques": 3, "plusieurs": 4,
    # ar / derja
    "واحد": 1, "يوم": 1, "يومين": 2, "ساعتين": 2, "ثلاث": 3, "ثلاثه": 3, "ثلاثة": 3, "اربع": 4, "اربعه": 4, "خمس": 5, "خمسه": 5,
    "عشره": 10, "زوز": 2, "تلاثه": 3, "ثلاثه ايام": 3,
}
_UNIT_HOURS = {
    "minute": 1 / 60, "minutes": 1 / 60, "min": 1 / 60, "mins": 1 / 60,
    "hour": 1, "hours": 1, "hr": 1, "hrs": 1, "heure": 1, "heures": 1, "h": 1,
    "day": 24, "days": 24, "jour": 24, "jours": 24, "nuit": 24, "nuits": 24, "night": 24, "nights": 24,
    "week": 168, "weeks": 168, "semaine": 168, "semaines": 168,
    "month": 720, "months": 720, "mois": 720, "year": 8760, "years": 8760, "an": 8760, "ans": 8760,
    "دقيقه": 1 / 60, "دقائق": 1 / 60, "دقايق": 1 / 60, "ساعه": 1, "ساعات": 1, "سوايع": 1, "ساعتين": 1,
    "يوم": 24, "ايام": 24, "يومين": 24, "اسبوع": 168, "اسابيع": 168, "جمعه": 168, "جمعات": 168, "شهر": 720, "اشهر": 720, "شهور": 720,
    "sa3a": 1, "swaye3": 1, "ayam": 24, "nhar": 24, "jem3a": 168, "chhar": 720,
}

_DUR_RE = re.compile(
    r"(?<!\w)(?:(\d+(?:[.,]\d+)?|a couple of|a few|several|an?|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|quelques|plusieurs|زوز|ثلاث|ثلاثه|تلاثه|اربع|اربعه|خمس|خمسه)\s*)?"
    r"(minutes?|mins?|hours?|hrs?|heures?|h|days?|jours?|nuits?|nights?|weeks?|semaines?|months?|mois|years?|ans?|"
    r"دقيقه|دقائق|دقايق|ساعه|ساعات|سوايع|ساعتين|يوم|ايام|يومين|اسبوع|اسابيع|جمعه|جمعات|شهر|اشهر|شهور|sa3a|swaye3|ayam|nhar|jem3a|chhar)(?!\w)"
)
_RELATIVE = [
    (re.compile(r"\b(?:since |depuis )?(?:yesterday|hier)\b|البارح|امس|ملي البارح|el ?bare7|lbare7"), 24.0, "since yesterday"),
    (re.compile(r"\b(?:this morning|ce matin|tonight|cette nuit|last night)\b|الصباح|الليله|اليوم|el ?sbe7|lyoum"), 8.0, "since today"),
    (re.compile(r"\b(?:just now|a moment ago|tout a l'heure|a l'instant|right now|il y a peu)\b|توا|الان|tawa"), 0.5, "just now"),
]

_SEVERITY_NUM = re.compile(r"(?<!\d)(10|[0-9])(?:[.,]5)?\s*(?:/|sur|out of|over|من|على)\s*10\b|(?:(?:severity|intensite|niveau|level|score)\s*(?:of|de|:)?\s*)(10|[0-9])\b")
_SEV_WORDS = [
    (re.compile(r"\b(?:worst|unbearable|excruciating|insupportable|atroce|terrible)\b|لا يطاق|ما ?نجمش نصبر"), 10),
    (re.compile(r"\b(?:severe|very bad|really bad|intense|violente?|tres forte?|tres mal|fort(?:e)?)\b|شديد|قوي|برشا برشا|barcha barcha|ya?sser"), 8),
    (re.compile(r"\b(?:moderate|moyenne?|modere(?:e)?|assez)\b|متوسط|شويه برشا"), 5),
    (re.compile(r"\b(?:mild|slight|a little|legere?|un peu|faible)\b|خفيف|شويه|chwaya|chouaya"), 3),
]
_ONSET = [
    (re.compile(r"\b(?:sudden(?:ly)?|all of a sudden|abrupt(?:ly)?|out of nowhere|brutal(?:e|ement)?|soudain(?:e|ement)?|d'un coup|brusque(?:ment)?|subit(?:e|ement)?)\b|فجاه|فجأه|مفاجئ|فجائي|bel ?ghoflal|fajaa"), "sudden"),
    (re.compile(r"\b(?:gradual(?:ly)?|slowly|little by little|over time|progressi(?:f|ve|vement)|petit a petit|peu a peu)\b|تدريجي|تدريجيا|شويه بشويه|bechwaya"), "gradual"),
]
_FREQ = [
    (re.compile(r"\b(?:constant(?:ly)?|all the time|continuous(?:ly)?|non[- ]stop|permanent(?:e)?|tout le temps|en permanence|continue?)\b|مستمر|طول الوقت|ديما|dima|tool el wa9t"), "constant"),
    (re.compile(r"\b(?:comes? and goes?|on and off|intermittent(?:ly)?|sometimes|from time to time|par moments|de temps en temps|ca va et (?:ca )?vient|par intermittence|parfois)\b|يجي ويمشي|احيانا|ساعات ساعات|marra marra|ki yji w ymchi"), "intermittent"),
]
_TEMP_RE = re.compile(r"(?<!\d)(3[5-9]|4[0-3])(?:[.,](\d))?\s*(?:°\s*c?|degrees?|degres?|درجه|c\b)?")

_YES = re.compile(r"^(?:yes|yeah|yep|yup|sure|correct|i do|i have|indeed|oui|ouais|si|bien sur|exact(?:ement)?|effectivement|نعم|اجل|ايه|اي|ايوه|صحيح|eyh?|ey|iyeh|ih|aywa|e+h)\b")
_NO = re.compile(r"^(?:no|nope|nah|not really|never|none|i don'?t|i do not|non|pas du tout|aucun(?:e)?|jamais|pas vraiment|لا|ابدا|ماعنديش|ما عنديش|le+|la+|lé|abadan|ma3andich)\b")
_UNSURE = re.compile(r"\b(?:not sure|don'?t know|maybe|unsure|je ne sais pas|sais pas|peut[- ]etre|aucune idee|ما نعرفش|لا اعرف|ربما|manarech|ma na3rafch|mana3refch)\b|^(?:لست متاكدا|je ne suis pas sur)")
_NONE_ANSWERS = re.compile(r"^(?:no|none|nothing|nope|non|aucun(?:e)?|rien|pas de|لا|لا شيء|لا يوجد|ماعنديش|ما عنديش|walou|nothing at all)\b")
_SPLIT = re.compile(r"\s*(?:,|;|\band\b|\bet\b|\bplus\b|\s و|\bw\b|\+)\s*")


def parse_duration(text: str) -> dict | None:
    t = normalize(text)
    for m in _DUR_RE.finditer(t):
        qty_raw, unit = m.group(1), m.group(2)
        if unit in ("h",) and not qty_raw:
            continue
        if unit in ("an",) and not qty_raw:
            continue
        if unit in ("يومين", "ساعتين"):
            qty = 2.0
        elif qty_raw is None:
            if unit in ("nhar",) and "nhar" in t and not re.search(r"\d", t):
                qty = 1.0
            else:
                qty = 1.0
        else:
            qty_raw = qty_raw.strip()
            qty = float(qty_raw.replace(",", ".")) if qty_raw[0].isdigit() else float(_NUM_WORDS.get(qty_raw, 1))
        hours = qty * _UNIT_HOURS.get(unit, 24)
        return {"hours": round(hours, 2), "text": m.group(0).strip()}
    for rx, hours, label in _RELATIVE:
        if rx.search(t):
            return {"hours": hours, "text": label}
    return None


def parse_severity(text: str) -> int | None:
    t = normalize(text)
    m = _SEVERITY_NUM.search(t)
    if m:
        return int(m.group(1) or m.group(2))
    bare = re.fullmatch(r"\s*(10|[0-9])\s*", t)
    if bare:
        return int(bare.group(1))
    for rx, val in _SEV_WORDS:
        if rx.search(t):
            return val
    return None


def parse_onset(text: str) -> str | None:
    t = normalize(text)
    for rx, val in _ONSET:
        if rx.search(t):
            return val
    return None


def parse_frequency(text: str) -> str | None:
    t = normalize(text)
    for rx, val in _FREQ:
        if rx.search(t):
            return val
    return None


def parse_temperature(text: str) -> float | None:
    t = normalize(text)
    m = _TEMP_RE.search(t)
    if not m:
        return None
    val = float(m.group(1) + ("." + m.group(2) if m.group(2) else ""))
    return val if 35.0 <= val <= 43.5 else None


def parse_yes_no(text: str) -> str | None:
    t = normalize(text).strip(" .!?")
    if _UNSURE.search(t):
        return "unsure"
    if _NO.match(t):
        return "no"
    if _YES.match(t):
        return "yes"
    return None


def parse_list(text: str) -> list[str]:
    t = text.strip()
    if _NONE_ANSWERS.match(normalize(t)) and len(t) < 40:
        return []
    items = [i.strip(" .") for i in _SPLIT.split(t) if i and i.strip(" .")]
    return [i for i in items if 1 < len(i) < 80][:12]


def extract(text: str) -> dict:
    """Everything that can be extracted from one free-text utterance, regardless of the question asked."""
    detections = detect(text)
    return {
        "detections": detections,
        "regions": detect_regions(text),
        "duration": parse_duration(text),
        "severity": parse_severity(text),
        "onset": parse_onset(text),
        "frequency": parse_frequency(text),
        "temperature_c": parse_temperature(text),
    }
