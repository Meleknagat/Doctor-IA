"""Independent safety & triage engine. Deterministic: regex lexicon + negation + rules. No LLM.

Contract for the rest of the system:
  * evaluate() is called on EVERY patient input (text, voice transcript, body map, questionnaire).
  * Other modules may only RAISE the level (e.g. an LLM flagging extra concern); nothing lowers it.
  * Output never claims that a condition is absent. "routine" means "no rule matched".
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

from .lexicon import BODY_REGIONS, LEXICON
from .normalize import has_arabic, normalize
from .rules import CLINICALLY_REVIEWED, LEVEL_ORDER, PROTOCOL_VERSION, RULES

_AR_PREFIX = r"(?<!\w)(?:[وفبلك])?(?:ال|لل)?"
_AR_SUFFIX = r"(?:ي|ه|ها|ك|نا|هم|ني)?(?!\w)"

# negation cues (normalised forms)
_NEG_TOKENS = {
    # en
    "no", "not", "never", "without", "denies", "deny", "dont", "don't", "doesnt", "doesn't", "didnt", "didn't",
    "havent", "haven't", "hasnt", "hasn't", "isnt", "isn't", "arent", "aren't", "wasnt", "wasn't", "none", "nor", "neither",
    # fr
    "pas", "sans", "aucun", "aucune", "jamais", "ni", "non", "plus",
    # ar / derja (arabic script)
    "لا", "ليس", "ليست", "لم", "لن", "بدون", "دون", "غير", "مافماش", "مافيش", "ماعنديش", "عنديش", "موش", "مش", "منغير", "بلا", "ماهوش", "ماهيش",
    # arabizi
    "mouch", "mech", "mich", "manich", "bla", "ma3andich", "ma3andix", "mafamech", "mafamach",
}
_NEG_REGEX_TOKENS = [re.compile(r"^ما\w{2,}ش$"), re.compile(r"^ma\w*(?:ch|sh|x)$")]
_CLAUSE_BREAK = re.compile(r"[.;!?،؛\n]|,|\b(?:but|however|although|mais|cependant|pourtant|sauf que|ama|amma)\b|\bلكن\b|\bاما\b|\bاما\b|\bبصح\b")
_NEG_WINDOW = 5


@dataclass
class Detection:
    concept: str
    negated: bool
    start: int
    end: int
    matched: str


def _compile(pattern: str) -> re.Pattern:
    p = normalize(pattern) if not any(x in pattern for x in ("\\", "(", "[")) else _normalize_regex(pattern)
    if has_arabic(p):
        return re.compile(_AR_PREFIX + "(?:" + p + ")" + _AR_SUFFIX)
    return re.compile(r"(?<!\w)(?:" + p + r")(?!\w)")


def _normalize_regex(pattern: str) -> str:
    """Normalise only literal letters of a regex: keep escapes like \\s, \\w, \\S intact."""
    out, i = [], 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\" and i + 1 < len(pattern):
            out.append(pattern[i : i + 2])
            i += 2
            continue
        out.append(normalize(ch) if ch.strip() else ch)
        i += 1
    return "".join(out)


@lru_cache
def _compiled_lexicon() -> dict[str, list[re.Pattern]]:
    return {concept: [_compile(p) for p in pats] for concept, pats in LEXICON.items()}


@lru_cache
def _compiled_regions() -> dict[str, list[re.Pattern]]:
    return {region: [_compile(p) for p in pats] for region, pats in BODY_REGIONS.items()}


def _is_negated(norm: str, start: int) -> bool:
    prefix = norm[:start]
    breaks = list(_CLAUSE_BREAK.finditer(prefix))
    clause = prefix[breaks[-1].end():] if breaks else prefix
    tokens = re.findall(r"[\w']+", clause)[-_NEG_WINDOW:]
    for tok in tokens:
        if tok in _NEG_TOKENS or any(r.match(tok) for r in _NEG_REGEX_TOKENS):
            return True
    return False


# Concepts that subsume others: if the specific one is present, the generic one is implied.
_IMPLIES = {
    "dyspnea_severe": ["dyspnea"],
    "thunderclap_headache": ["headache"],
    "abdominal_pain_severe": ["abdominal_pain"],
    "chest_pain_crushing": [],
}


def detect(text: str) -> list[Detection]:
    norm = normalize(text)
    found: dict[str, Detection] = {}
    for concept, patterns in _compiled_lexicon().items():
        for pat in patterns:
            for m in pat.finditer(norm):
                neg = _is_negated(norm, m.start())
                prev = found.get(concept)
                # an affirmed mention always wins over a negated one (safety bias)
                if prev is None or (prev.negated and not neg):
                    found[concept] = Detection(concept, neg, m.start(), m.end(), m.group(0))
    # remove generic findings fully contained in a more specific match (e.g. headache inside thunderclap)
    for specific, generics in _IMPLIES.items():
        if specific in found and not found[specific].negated:
            for g in generics:
                found.setdefault(g, Detection(g, False, found[specific].start, found[specific].end, found[specific].matched))
    return sorted(found.values(), key=lambda d: d.start)


def detect_regions(text: str) -> list[str]:
    norm = normalize(text)
    hits = []
    for region, patterns in _compiled_regions().items():
        if any(p.search(norm) for p in patterns):
            hits.append(region)
    # prefer specific abdominal regions over the generic one
    if "abdomen" in hits and ({"upper_abdomen", "lower_abdomen"} & set(hits)):
        hits.remove("abdomen")
    if "arms" in hits and ({"left_arm", "right_arm"} & set(hits)):
        hits.remove("arms")
    return hits


# ───────────────────────────── assessment ─────────────────────────────


@dataclass
class TriggeredRule:
    rule_id: str
    level: str
    title: str
    findings: list[str]
    note: str | None = None
    crisis: bool = False


@dataclass
class SafetyAssessment:
    level: str
    halt: bool
    triggered: list[TriggeredRule] = field(default_factory=list)
    headline: str = ""
    instructions: list[str] = field(default_factory=list)
    resources: list[dict] = field(default_factory=list)
    crisis: bool = False
    protocol_version: str = PROTOCOL_VERSION
    clinically_reviewed: bool = CLINICALLY_REVIEWED
    disclaimer: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


_LANG_FALLBACK = {"tn": "ar"}


def _t(d: dict[str, str], lang: str) -> str:
    lang = _LANG_FALLBACK.get(lang, lang)
    return d.get(lang) or d.get("en") or next(iter(d.values()))


_HEADLINES = {
    "emergency": {
        "en": "This may be an emergency. Call emergency services now.",
        "fr": "Cela peut être une urgence. Appelez les secours maintenant.",
        "ar": "قد تكون هذه حالة طارئة. اتصل بالإسعاف الآن.",
    },
    "urgent": {
        "en": "Please get medical assessment today.",
        "fr": "Faites-vous examiner par un professionnel de santé aujourd'hui.",
        "ar": "يرجى الحصول على تقييم طبي اليوم.",
    },
    "soon": {
        "en": "Contact a doctor in the next few days.",
        "fr": "Contactez un médecin dans les prochains jours.",
        "ar": "تواصل مع طبيب خلال الأيام القادمة.",
    },
    "routine": {
        "en": "No emergency warning sign was detected by the safety rules so far.",
        "fr": "Aucun signe d'alerte n'a été détecté par les règles de sécurité à ce stade.",
        "ar": "لم تكتشف قواعد السلامة أي علامة إنذار حتى الآن.",
    },
}

_EMERGENCY_STEPS = {
    "en": [
        "Call the emergency number below now, or ask someone nearby to call.",
        "Do not drive yourself. Stay where you can be reached and unlock the door if you can.",
        "Stay with the person. Do not give food or drink.",
    ],
    "fr": [
        "Appelez maintenant le numéro d'urgence ci-dessous, ou demandez à quelqu'un de le faire.",
        "Ne conduisez pas vous-même. Restez joignable et déverrouillez la porte si possible.",
        "Restez auprès de la personne. Ne donnez ni à boire ni à manger.",
    ],
    "ar": [
        "اتصل الآن برقم الطوارئ أدناه، أو اطلب من شخص قريب أن يتصل.",
        "لا تقد السيارة بنفسك. ابقَ في مكان يمكن الوصول إليك فيه وافتح الباب إن أمكن.",
        "ابقَ مع الشخص. لا تعطه طعاماً أو شراباً.",
    ],
}

_CRISIS_STEPS = {
    "en": [
        "You are not alone, and help is available right now.",
        "If you are in immediate danger, call the emergency number below.",
        "If you can, stay with someone you trust and move away from anything you could use to hurt yourself.",
    ],
    "fr": [
        "Vous n'êtes pas seul·e, et de l'aide est disponible maintenant.",
        "Si vous êtes en danger immédiat, appelez le numéro d'urgence ci-dessous.",
        "Si possible, restez avec une personne de confiance et éloignez-vous de ce qui pourrait vous blesser.",
    ],
    "ar": [
        "لست وحدك، والمساعدة متاحة الآن.",
        "إذا كنت في خطر فوري، اتصل برقم الطوارئ أدناه.",
        "إن أمكن، ابقَ مع شخص تثق به وابتعد عن أي شيء قد تؤذي به نفسك.",
    ],
}

_DISCLAIMER = {
    "en": "Automated safety check (draft protocol, not clinically validated). It cannot rule out a serious condition.",
    "fr": "Contrôle de sécurité automatisé (protocole provisoire, non validé cliniquement). Il ne peut pas exclure une affection grave.",
    "ar": "فحص سلامة آلي (بروتوكول أولي غير مُصادق عليه سريرياً). لا يمكنه استبعاد حالة خطيرة.",
}


@lru_cache
def _resources() -> dict:
    return json.loads((Path(__file__).parent / "emergency_resources.json").read_text(encoding="utf-8"))


def emergency_resources(region: str, lang: str) -> list[dict]:
    data = _resources()
    entry = data["regions"].get(region.upper()) or data["regions"]["DEFAULT"]
    lang = _LANG_FALLBACK.get(lang, lang)
    out = []
    for r in entry["numbers"]:
        out.append(
            {
                "number": r["number"],
                "label": r["label"].get(lang) or r["label"]["en"],
                "kind": r["kind"],
                "primary": r.get("primary", False),
                "source_url": entry["source_url"],
                "verified_on": entry["verified_on"],
            }
        )
    return out


def build_context(frame: dict, patient: dict | None = None) -> tuple[set[str], dict]:
    present = {c for c, f in (frame.get("findings") or {}).items() if f.get("present")}
    fields = frame.get("fields") or {}
    ctx = {
        "severity": (fields.get("severity") or {}).get("value"),
        "temperature_c": (fields.get("temperature_c") or {}).get("value"),
        "age": (patient or frame.get("patient") or {}).get("age"),
        "sex": (patient or frame.get("patient") or {}).get("sex"),
    }
    return present, ctx


def evaluate(frame: dict, lang: str = "en", region: str = "TN", patient: dict | None = None) -> SafetyAssessment:
    present, ctx = build_context(frame, patient)
    triggered: list[TriggeredRule] = []
    for rule in RULES:
        hits = rule.matches(present, ctx)
        if hits is None:
            continue
        triggered.append(
            TriggeredRule(
                rule_id=rule.id,
                level=rule.level,
                title=_t(rule.title, lang),
                findings=hits,
                note=_t(rule.note, lang) if rule.note else None,
                crisis=rule.crisis,
            )
        )
    level = max((t.level for t in triggered), key=lambda lv: LEVEL_ORDER[lv], default="routine")
    # keep only the rules at the top level (plus notes) to keep the message focused
    top = [t for t in triggered if t.level == level] if triggered else []
    crisis = any(t.crisis for t in top)
    l2 = _LANG_FALLBACK.get(lang, lang)
    if l2 not in ("en", "fr", "ar"):
        l2 = "en"
    instructions: list[str] = []
    if level == "emergency":
        instructions = list((_CRISIS_STEPS if crisis else _EMERGENCY_STEPS)[l2])
    for t in top:
        if t.note:
            instructions.append(t.note)
    return SafetyAssessment(
        level=level,
        halt=level == "emergency",
        triggered=top,
        headline=_HEADLINES[level][l2],
        instructions=instructions,
        resources=emergency_resources(region, l2) if level in ("emergency", "urgent") else [],
        crisis=crisis,
        disclaimer=_DISCLAIMER[l2],
    )


def max_level(*levels: str | None) -> str:
    return max((lv for lv in levels if lv), key=lambda lv: LEVEL_ORDER[lv], default="routine")
