"""Adaptive medical interview engine.

One call = one patient turn. Pipeline: extract → merge with provenance → SAFETY → plan next slot
→ phrase. Works fully without an LLM; when one is configured it can only add information
(provenance "extracted", method "llm") and add hypotheses labelled as such.
"""
from __future__ import annotations

import logging
import random
import re
from dataclasses import dataclass, field

from ..safety import engine as safety
from ..safety.normalize import detect_language, normalize
from ..safety.rules import LEVEL_ORDER
from . import protocols as P
from .extractor import extract, parse_list, parse_yes_no
from .labels import CONCEPTS, lbl

log = logging.getLogger("medverse.interview")

MAX_QUESTIONS = 16
_FINISH = re.compile(
    r"^(?:that'?s (?:all|it)|nothing else|done|finish|c'est tout|rien d'autre|termine[rz]?|fini|"
    r"هذا كل شيء|خلاص|يزي|kahaw|barka|safi)\b"
)

# Body-map region (pain) -> implied complaint concept
REGION_COMPLAINT = {
    "chest": "chest_pain", "head": "headache", "upper_abdomen": "abdominal_pain", "lower_abdomen": "abdominal_pain",
    "abdomen": "abdominal_pain", "back": "back_pain", "throat": "sore_throat", "ears": "ear_pain", "legs": "joint_pain",
    "left_leg": "joint_pain", "right_leg": "joint_pain", "arms": "joint_pain", "left_arm": "joint_pain",
    "right_arm": "joint_pain", "neck": "joint_pain", "shoulders": "joint_pain", "pelvis": "abdominal_pain",
}


def new_frame(language: str, persona: str, patient: dict | None = None, profile_prefill: dict | None = None) -> dict:
    frame = {
        "version": 1,
        "language": language,
        "persona": persona,
        "patient": patient or {},
        "chief_complaint": None,
        "findings": {},
        "fields": {},
        "asked": [],
        "pending_slot": None,
        "turn": 0,
        "clarify_count": 0,
        "unclear_retries": 0,
        "urgent_notified": False,
        "safety": {"level": "routine", "rule_ids": []},
        "hypotheses": [],
        "done": False,
    }
    for key in ("history", "allergies", "medications"):
        items = (profile_prefill or {}).get(key)
        if items:
            frame["fields"][key] = {"value": items, "provenance": "patient_reported", "method": "profile", "turn": 0}
    return frame


@dataclass
class TurnResult:
    messages: list[dict]
    safety: dict
    frame: dict
    done: bool
    progress: dict
    events: list[dict] = field(default_factory=list)


def _set_finding(frame: dict, concept: str, present: bool | None, provenance: str, method: str) -> None:
    cur = frame["findings"].get(concept)
    if cur and cur.get("present") is True and present is not True:
        # safety bias: an affirmed red flag is never silently cleared; keep it and note the contradiction
        cur["contradicted"] = True
        return
    frame["findings"][concept] = {"present": present, "provenance": provenance, "method": method, "turn": frame["turn"]}


def _set_field(frame: dict, name: str, value, provenance: str, method: str, text: str | None = None, overwrite: bool = False) -> None:
    if not overwrite and name in frame["fields"] and frame["fields"][name].get("value") not in (None, [], ""):
        return
    entry = {"value": value, "provenance": provenance, "method": method, "turn": frame["turn"]}
    if text:
        entry["text"] = text[:300]
    frame["fields"][name] = entry


def _merge_regions(frame: dict, regions: list[str], provenance: str, method: str) -> None:
    if not regions:
        return
    cur = frame["fields"].get("locations", {}).get("value") or []
    merged = list(dict.fromkeys([*cur, *regions]))
    frame["fields"]["locations"] = {"value": merged, "provenance": provenance, "method": method, "turn": frame["turn"]}


def _slot_filled(frame: dict, slot: P.Slot) -> bool:
    if slot.kind == "yesno":
        f = frame["findings"].get(slot.concept)
        return f is not None
    if slot.field:
        v = frame["fields"].get(slot.field)
        return v is not None
    return False


def _slot_applicable(frame: dict, slot_id: str) -> bool:
    pat = frame.get("patient") or {}
    if slot_id in P.PREGNANCY_SLOTS:
        sex, age = pat.get("sex"), pat.get("age")
        if sex == "male":
            return False
        if age is not None and not (12 <= age <= 55):
            return False
    return True


def plan_next(frame: dict) -> P.Slot | None:
    cc = frame.get("chief_complaint") or {}
    protocol = P.PROTOCOLS.get(cc.get("protocol") or "general", P.PROTOCOLS["general"])
    if len(frame["asked"]) >= MAX_QUESTIONS:
        return None
    for sid in protocol:
        slot = P.SLOTS[sid]
        if sid in frame["asked"] or not _slot_applicable(frame, sid) or _slot_filled(frame, slot):
            continue
        return slot
    return None


def progress(frame: dict) -> dict:
    cc = frame.get("chief_complaint") or {}
    protocol = P.PROTOCOLS.get(cc.get("protocol") or "general", P.PROTOCOLS["general"])
    applicable = [s for s in protocol if _slot_applicable(frame, s)]
    covered = [s for s in applicable if s in frame["asked"] or _slot_filled(frame, P.SLOTS[s])]
    return {"covered": len(covered), "total": len(applicable), "protocol": cc.get("protocol")}


def _apply_answer(frame: dict, slot: P.Slot, text: str, ex: dict, regions: list[str]) -> str:
    """Interpret the reply to the pending slot. Returns 'ok' | 'unclear'."""
    if slot.kind == "yesno":
        yn = parse_yes_no(text)
        if yn is None:
            # the reply may restate the symptom ("I am sweating") or deny it ("no sweating")
            det = next((d for d in ex["detections"] if d.concept == slot.concept), None)
            if det is not None:
                yn = "no" if det.negated else "yes"
        if yn is None:
            return "unclear"
        if yn == "unsure":
            _set_finding(frame, slot.concept, None, "unknown", "answer")
        else:
            _set_finding(frame, slot.concept, yn == "yes", "patient_reported", "answer")
        return "ok"
    if slot.kind == "duration":
        d = ex["duration"]
        _set_field(frame, "duration", d["hours"] if d else None, "patient_reported", "answer", text=(d or {}).get("text") or text, overwrite=True)
        return "ok"
    if slot.kind == "severity":
        if ex["severity"] is None:
            return "unclear"
        _set_field(frame, "severity", ex["severity"], "patient_reported", "answer", text=text, overwrite=True)
        return "ok"
    if slot.kind == "onset":
        _set_field(frame, "onset", ex["onset"], "patient_reported", "answer", text=text, overwrite=True)
        return "ok"
    if slot.kind == "frequency":
        _set_field(frame, "frequency", ex["frequency"], "patient_reported", "answer", text=text, overwrite=True)
        return "ok"
    if slot.kind == "location":
        if regions:
            _merge_regions(frame, regions, "patient_reported", "answer")
        else:
            _set_field(frame, "locations", [], "patient_reported", "answer", text=text, overwrite=True)
        return "ok"
    if slot.kind == "temperature":
        t = ex["temperature_c"]
        if t is None and parse_yes_no(text) is None and not re.search(r"\d", text) and not ex["detections"]:
            return "unclear"
        _set_field(frame, "temperature_c", t, "patient_reported", "answer", text=text, overwrite=True)
        return "ok"
    if slot.kind == "list":
        _set_field(frame, slot.field, parse_list(text), "patient_reported", "answer", text=text, overwrite=True)
        return "ok"
    # free text
    _set_field(frame, slot.field, text.strip()[:300], "patient_reported", "answer", overwrite=True)
    return "ok"


def _choose_complaint(frame: dict, ex: dict, text: str, regions: list[str]) -> None:
    if frame.get("chief_complaint"):
        return
    for d in ex["detections"]:
        if not d.negated and d.concept in P.COMPLAINT_PROTOCOL:
            frame["chief_complaint"] = {
                "concept": d.concept, "protocol": P.COMPLAINT_PROTOCOL[d.concept],
                "text": text[:300], "provenance": "extracted", "method": "rules", "turn": frame["turn"],
            }
            return
    for r in regions:
        concept = REGION_COMPLAINT.get(r)
        if concept:
            _set_finding(frame, concept, True, "patient_reported", "bodymap")
            frame["chief_complaint"] = {
                "concept": concept, "protocol": P.COMPLAINT_PROTOCOL.get(concept, "general"),
                "text": text[:300] or f"region:{r}", "provenance": "patient_reported", "method": "bodymap", "turn": frame["turn"],
            }
            return
    # red-flag-only presentations (e.g. "my face is drooping") still get an interview frame
    for d in ex["detections"]:
        if not d.negated:
            frame["chief_complaint"] = {
                "concept": d.concept, "protocol": "general", "text": text[:300],
                "provenance": "extracted", "method": "rules", "turn": frame["turn"],
            }
            return


def _llm_enrich(frame: dict, transcript: str, llm) -> None:
    """Optional: structured extraction by an LLM. Only fills empty fields / adds present findings."""
    schema = {
        "type": "object",
        "properties": {
            "symptoms_present": {"type": "array", "items": {"type": "string", "enum": sorted(CONCEPTS)}},
            "duration_hours": {"type": ["number", "null"]},
            "severity_0_10": {"type": ["integer", "null"], "minimum": 0, "maximum": 10},
            "onset": {"type": ["string", "null"], "enum": ["sudden", "gradual", None]},
            "aggravating": {"type": ["string", "null"]},
            "relieving": {"type": ["string", "null"]},
        },
        "required": ["symptoms_present"],
    }
    system = (
        "You extract structured clinical facts from a patient's own words. Only extract what the patient "
        "explicitly said. Never infer diagnoses. Use null when unknown. Output JSON only."
    )
    try:
        data = llm.chat_json(system, transcript[-4000:], schema, timeout=25.0)
    except Exception as e:  # noqa: BLE001 - LLM is optional; never break the interview
        log.info("llm extraction skipped: %s", type(e).__name__)
        return
    for c in data.get("symptoms_present") or []:
        if c in CONCEPTS and c not in frame["findings"]:
            _set_finding(frame, c, True, "extracted", "llm")
    if isinstance(data.get("duration_hours"), (int, float)):
        _set_field(frame, "duration", float(data["duration_hours"]), "extracted", "llm")
    sev = data.get("severity_0_10")
    if isinstance(sev, int) and 0 <= sev <= 10:
        _set_field(frame, "severity", sev, "extracted", "llm")
    if data.get("onset") in ("sudden", "gradual"):
        _set_field(frame, "onset", data["onset"], "extracted", "llm")
    for k in ("aggravating", "relieving"):
        if isinstance(data.get(k), str) and data[k].strip():
            _set_field(frame, k, data[k].strip()[:200], "extracted", "llm")


def _q(slot: P.Slot, lang: str) -> dict:
    chips = slot.chips.get(lang) if slot.chips else (P.YN[lang] if slot.kind == "yesno" else None)
    return {"role": "assistant", "kind": "question", "slot": slot.id, "text": slot.q[lang], "chips": chips}


def process_turn(
    frame: dict,
    text: str,
    *,
    input_mode: str = "text",
    regions: list[str] | None = None,
    region_code: str = "TN",
    llm=None,
    transcript: str = "",
) -> TurnResult:
    text = (text or "").strip()
    regions = list(regions or [])
    frame["turn"] += 1
    if frame.get("language") in (None, "auto"):
        detected = detect_language(text) if text else "unknown"
        frame["language"] = detected if detected != "unknown" else "fr"
    if text:
        frame["input_language"] = detect_language(text)
    lang = P.resp_lang(frame["language"])
    messages: list[dict] = []
    events: list[dict] = []

    ex = extract(text) if text else {"detections": [], "regions": [], "duration": None, "severity": None, "onset": None, "frequency": None, "temperature_c": None}
    text_regions = ex["regions"]
    all_regions = list(dict.fromkeys([*regions, *text_regions]))

    # 1) the pending question gets the first chance to interpret the reply
    pending_id = frame.get("pending_slot")
    unclear = False
    wants_finish = bool(text) and bool(_FINISH.match(normalize(text)))
    if wants_finish and pending_id:
        frame["pending_slot"] = None
        pending_id = None
    if pending_id and (text or regions):
        slot = P.SLOTS[pending_id]
        status = _apply_answer(frame, slot, text, ex, all_regions)
        if status == "unclear" and frame["unclear_retries"] < 1:
            unclear = True
            frame["unclear_retries"] += 1
        else:
            if status == "unclear" and slot.kind == "yesno":
                _set_finding(frame, slot.concept, None, "unknown", "answer")
            elif status == "unclear":
                _set_field(frame, slot.field, None, "unknown", "answer", text=text, overwrite=True)
            frame["unclear_retries"] = 0
            frame["pending_slot"] = None

    # 2) everything else said in the utterance (adaptive: fills future slots, records red flags)
    for d in ex["detections"]:
        if pending_id and P.SLOTS[pending_id].kind == "yesno" and d.concept == P.SLOTS[pending_id].concept:
            continue
        _set_finding(frame, d.concept, not d.negated, "extracted", "rules")
    if ex["duration"]:
        _set_field(frame, "duration", ex["duration"]["hours"], "extracted", "rules", text=ex["duration"]["text"])
    if ex["severity"] is not None:
        _set_field(frame, "severity", ex["severity"], "extracted", "rules")
    if ex["onset"]:
        _set_field(frame, "onset", ex["onset"], "extracted", "rules")
    if ex["frequency"]:
        _set_field(frame, "frequency", ex["frequency"], "extracted", "rules")
    if ex["temperature_c"] is not None:
        _set_field(frame, "temperature_c", ex["temperature_c"], "extracted", "rules")
        if ex["temperature_c"] >= 38.0:
            _set_finding(frame, "fever", True, "extracted", "rules")
    if regions:
        _merge_regions(frame, regions, "patient_reported", "bodymap")
    if text_regions and (not pending_id or P.SLOTS[pending_id].kind != "location"):
        _merge_regions(frame, text_regions, "extracted", "rules")

    _choose_complaint(frame, ex, text, regions)

    # 3) optional LLM enrichment (raise-only)
    if llm is not None and text:
        _llm_enrich(frame, transcript or text, llm)

    # 4) SAFETY — deterministic, every turn
    assessment = safety.evaluate(frame, lang=lang, region=region_code)
    prev_level = frame["safety"].get("level", "routine")
    frame["safety"] = {
        "level": assessment.level,
        "rule_ids": [t.rule_id for t in assessment.triggered],
        "max_level": safety.max_level(prev_level, frame["safety"].get("max_level"), assessment.level),
    }
    if LEVEL_ORDER[assessment.level] > LEVEL_ORDER.get(prev_level, 0):
        events.append({"type": "safety_level_raised", "level": assessment.level, "rule_ids": frame["safety"]["rule_ids"]})

    if assessment.halt:
        frame["done"] = True
        frame["pending_slot"] = None
        messages.append({"role": "safety", "kind": "emergency", "text": assessment.headline, "level": assessment.level})
        return TurnResult(messages, assessment.to_dict(), frame, True, progress(frame), events)

    if assessment.level == "urgent" and not frame["urgent_notified"]:
        frame["urgent_notified"] = True
        messages.append({"role": "safety", "kind": "urgent", "text": P.URGENT_INLINE[lang], "level": "urgent"})

    if unclear:
        slot = P.SLOTS[pending_id]
        msg = _q(slot, lang)
        msg["text"] = (P.UNCLEAR_YN[lang] + " " if slot.kind == "yesno" else "") + slot.q[lang]
        messages.append(msg)
        return TurnResult(messages, assessment.to_dict(), frame, False, progress(frame), events)

    # 5) no complaint identified yet → clarify (max twice), then fall back to a general protocol
    if not frame.get("chief_complaint"):
        if frame["clarify_count"] < 2 and text:
            frame["clarify_count"] += 1
            messages.append({"role": "assistant", "kind": "clarify", "text": P.CLARIFY[lang], "chips": None})
            return TurnResult(messages, assessment.to_dict(), frame, False, progress(frame), events)
        frame["chief_complaint"] = {"concept": None, "protocol": "general", "text": text[:300], "provenance": "patient_reported", "method": "free_text", "turn": frame["turn"]}

    # 6) finish request or plan the next question
    slot = None if wants_finish else plan_next(frame)
    if slot is None:
        frame["done"] = True
        frame["pending_slot"] = None
        return TurnResult(messages, assessment.to_dict(), frame, True, progress(frame), events)

    frame["pending_slot"] = slot.id
    frame["asked"].append(slot.id)
    q = _q(slot, lang)
    if frame["turn"] > 1 and messages == [] and random.random() < 0.7:
        q["text"] = random.choice(P.ACKS[lang]) + " " + q["text"]
    messages.append(q)
    return TurnResult(messages, assessment.to_dict(), frame, False, progress(frame), events)


def opener(persona_id: str, lang: str, dependant_name: str | None = None) -> str:
    lang = P.resp_lang(lang)
    persona = P.PERSONAS.get(persona_id, P.PERSONAS["nour"])
    text = P.OPENERS[lang].format(name=persona["name"])
    if lang == "fr" and persona["voice"]["gender"] == "male":
        text = text.replace("une assistante santé IA", "un assistant santé IA")
    if dependant_name:
        text += " " + {"en": f"We are talking about {dependant_name}: please answer the questions for them.",
                       "fr": f"Nous parlons de {dependant_name} : répondez aux questions pour cette personne.",
                       "ar": f"نتحدث عن {dependant_name}: يرجى الإجابة عن الأسئلة نيابة عنه."}[lang]
    return text
