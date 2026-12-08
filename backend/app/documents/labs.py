"""Medical document processing: validation, encrypted storage, text extraction, lab-result parsing.

Lab parsing is conservative: a line becomes a result only if an analyte from the dictionary,
a numeric value and (usually) a unit are found. Each result keeps page + line + raw text for
traceability. Flags compare ONLY against the reference range printed on the document.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass

from pypdf import PdfReader

from ..safety.normalize import normalize

MAGIC = {
    b"%PDF-": "application/pdf",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
}


def sniff_mime(data: bytes) -> str | None:
    for magic, mime in MAGIC.items():
        if data.startswith(magic):
            return mime
    return None


# analyte code -> (display label, alias regexes on normalised text)
ANALYTES: dict[str, tuple[str, list[str]]] = {
    "HGB": ("Hemoglobin", [r"h(?:e|ae)moglobin(?:e)?", r"\bhb\b", r"\bhgb\b"]),
    "WBC": ("White blood cells", [r"white blood cells?", r"leucocytes?", r"globules blancs", r"\bwbc\b", r"\bgb\b"]),
    "PLT": ("Platelets", [r"platelets?", r"plaquettes", r"\bplt\b"]),
    "RBC": ("Red blood cells", [r"red blood cells?", r"hematies", r"globules rouges", r"\brbc\b"]),
    "GLU": ("Glucose (fasting)", [r"glucose(?: a jeun| fasting)?", r"glycemie(?: a jeun)?", r"fasting (?:blood )?glucose"]),
    "HBA1C": ("HbA1c", [r"hba1c", r"h(?:e|ae)moglobine glyquee", r"glycated h(?:a)?emoglobin"]),
    "CREAT": ("Creatinine", [r"creatinine?(?:mie)?"]),
    "UREA": ("Urea", [r"\buree\b", r"\burea\b", r"\bbun\b"]),
    "CHOL": ("Total cholesterol", [r"cholesterol(?:e)? total", r"total cholesterol", r"cholesterol(?:e)?\b(?! hdl| ldl)"]),
    "HDL": ("HDL cholesterol", [r"\bhdl\b(?:[- ]c(?:holesterol(?:e)?)?)?"]),
    "LDL": ("LDL cholesterol", [r"\bldl\b(?:[- ]c(?:holesterol(?:e)?)?)?"]),
    "TG": ("Triglycerides", [r"triglycerides?"]),
    "TSH": ("TSH", [r"\btsh\b(?:us)?"]),
    "ALT": ("ALT (ALAT / SGPT)", [r"\balt\b", r"\balat\b", r"\bsgpt\b", r"\btgp\b"]),
    "AST": ("AST (ASAT / SGOT)", [r"\bast\b", r"\basat\b", r"\bsgot\b", r"\btgo\b"]),
    "CRP": ("C-reactive protein", [r"\bcrp\b", r"c[- ]reactive protein", r"proteine c[- ]reactive"]),
    "NA": ("Sodium", [r"sodium", r"natremie", r"\bna\+?\b"]),
    "K": ("Potassium", [r"potassium", r"kaliemie", r"\bk\+?\b"]),
    "FERR": ("Ferritin", [r"ferritine?"]),
    "VITD": ("Vitamin D (25-OH)", [r"vitamin(?:e)? d", r"25[- ]?oh"]),
}

_NUM = r"(\d+(?:[.,]\d+)?)"
_UNIT = r"(g/dl|g/l|mg/dl|mg/l|mmol/l|µmol/l|umol/l|µui/ml|uui/ml|mui/l|miu/l|mui/ml|u/l|ui/l|iu/l|ng/ml|pg/ml|nmol/l|%|10\^?\d+/[µu]?l|g/l|/mm3|x10\^?9/l|giga/l|tera/l|10\^9/l|10\^12/l|fl|pg)"
_VALUE_RE = re.compile(r"[:\s]" + _NUM + r"\s*" + _UNIT + r"?")
_RANGE_RE = re.compile(r"[\(\[]?\s*" + _NUM + r"\s*(?:-|–|à|a|to)\s*" + _NUM + r"\s*[\)\]]?")
_LT_RE = re.compile(r"(?:<|inf(?:erieur)? a|less than)\s*" + _NUM)
_GT_RE = re.compile(r"(?:>|sup(?:erieur)? a|greater than)\s*" + _NUM)
_DATE_RE = re.compile(r"(\d{2})[/.-](\d{2})[/.-](\d{4})|(\d{4})-(\d{2})-(\d{2})")


_UNITS = {"g/dl": "g/dL", "mg/dl": "mg/dL", "g/l": "g/L", "mg/l": "mg/L", "mmol/l": "mmol/L", "umol/l": "µmol/L", "µmol/l": "µmol/L",
          "ng/ml": "ng/mL", "pg/ml": "pg/mL", "nmol/l": "nmol/L", "mui/l": "mUI/L", "miu/l": "mIU/L", "mui/ml": "mUI/mL", "µui/ml": "µUI/mL",
          "uui/ml": "µUI/mL", "u/l": "U/L", "ui/l": "UI/L", "iu/l": "IU/L", "fl": "fL", "giga/l": "G/L", "tera/l": "T/L"}


def _canon_unit(u: str) -> str:
    return _UNITS.get(u, u)


@dataclass
class ParsedLab:
    code: str
    label: str
    value: float
    unit: str
    ref_low: float | None
    ref_high: float | None
    flag: str
    page: int
    line_no: int
    raw: str


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def parse_lab_line(line: str, page: int, line_no: int) -> ParsedLab | None:
    norm = normalize(line)
    for code, (label, aliases) in ANALYTES.items():
        m_alias = None
        for a in aliases:
            m_alias = re.search(a, norm)
            if m_alias:
                break
        if not m_alias:
            continue
        rest = norm[m_alias.end():]
        vm = _VALUE_RE.search(" " + rest)
        if not vm:
            return None
        value = _f(vm.group(1))
        unit = _canon_unit(vm.group(2) or "")
        after = rest[vm.end() - 1:]
        low = high = None
        rm = _RANGE_RE.search(after)
        if rm:
            low, high = _f(rm.group(1)), _f(rm.group(2))
            if low > high:
                low, high = high, low
        else:
            lt, gt = _LT_RE.search(after), _GT_RE.search(after)
            if lt:
                high = _f(lt.group(1))
            if gt:
                low = _f(gt.group(1))
        if low is None and high is None:
            flag = "unknown"
        elif low is not None and value < low:
            flag = "low"
        elif high is not None and value > high:
            flag = "high"
        else:
            flag = "in_range"
        return ParsedLab(code, label, value, unit, low, high, flag, page, line_no, line.strip()[:240])
    return None


def extract_pdf(data: bytes) -> tuple[list[str], int]:
    reader = PdfReader(io.BytesIO(data))
    pages = [(p.extract_text() or "") for p in reader.pages]
    return pages, len(reader.pages)


def parse_labs(pages: list[str]) -> list[ParsedLab]:
    results, seen = [], set()
    for pi, text in enumerate(pages, start=1):
        for li, line in enumerate(text.splitlines(), start=1):
            if len(line.strip()) < 4:
                continue
            r = parse_lab_line(line, pi, li)
            if r and (r.code, r.value) not in seen:
                seen.add((r.code, r.value))
                results.append(r)
    return results


def find_collection_date(pages: list[str]) -> str | None:
    for text in pages[:1]:
        for m in _DATE_RE.finditer(text):
            if m.group(3):
                return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
            return f"{m.group(4)}-{m.group(5)}-{m.group(6)}"
    return None
