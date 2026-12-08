"""Fetch MedlinePlus health-topic summaries (NLM) into the RAG seed file.

Licensing: MedlinePlus health-topic summaries are public domain per NLM; attribution requested.
Drug monographs (ASHP), encyclopedia (A.D.A.M.) and images are copyrighted and are NOT fetched.
https://medlineplus.gov/faq/copyrightfaq.html · API: https://medlineplus.gov/about/developers/webservices/
Rate limit: NLM asks for <= 85 requests/minute; we wait 1 s between requests.

Usage:  python scripts/fetch_medlineplus.py
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import httpx

TOPICS = [
    "Chest Pain", "Heart Attack", "Stroke", "Headache", "Migraine", "Fever", "Abdominal Pain", "Cough",
    "Breathing Problems", "Asthma", "Anaphylaxis", "Allergy", "Dizziness and Vertigo", "Fainting", "Back Pain",
    "Urinary Tract Infections", "Diarrhea", "Nausea and Vomiting", "Dehydration", "Sore Throat", "Rashes",
    "Meningitis", "Seizures", "Head Injuries", "Bleeding", "Gastrointestinal Bleeding", "Depression",
    "Suicide", "Anxiety", "High Blood Pressure", "Diabetes", "Flu", "COVID-19", "Pneumonia", "Heart Diseases",
    "Pregnancy", "Ear Infections", "Fatigue", "Palpitations", "Poisoning",
]
API = "https://wsearch.nlm.nih.gov/ws/query"
OUT = Path(__file__).resolve().parent.parent / "app" / "rag" / "seed" / "medlineplus_topics.json"


def clean(s: str) -> str:
    s = html.unescape(s)
    s = re.sub(r"<span class=\"qt0\">|</span>", "", s)
    s = re.sub(r"</p>|<br\s*/?>|</li>", "\n\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"[ \t]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n\n", s).strip()


def fetch(term: str, client: httpx.Client) -> dict | None:
    r = client.get(API, params={"db": "healthTopics", "term": f'title:"{term}"', "retmax": 1})
    r.raise_for_status()
    root = ET.fromstring(r.text)
    doc = root.find(".//document")
    if doc is None:
        r = client.get(API, params={"db": "healthTopics", "term": term, "retmax": 1})
        root = ET.fromstring(r.text)
        doc = root.find(".//document")
        if doc is None:
            return None
    fields = {c.get("name"): c.text or "" for c in doc.findall("content")}
    summary = clean(fields.get("FullSummary", ""))
    if len(summary) < 200:
        return None
    return {"title": clean(fields.get("title", term)), "url": doc.get("url"), "summary": summary}


def main() -> int:
    docs, seen = [], set()
    with httpx.Client(timeout=20, headers={"User-Agent": "medverse-ai-ingest/0.1"}) as client:
        for t in TOPICS:
            try:
                d = fetch(t, client)
            except Exception as e:  # noqa: BLE001
                print(f"  ! {t}: {e}")
                d = None
            if d and d["url"] not in seen:
                seen.add(d["url"])
                docs.append(d)
                print(f"  + {d['title']}  ({len(d['summary'])} chars)")
            time.sleep(1.0)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "publisher": "MedlinePlus, U.S. National Library of Medicine",
        "license": "Public domain (NLM health-topic summaries); attribution: 'Source: MedlinePlus.gov'",
        "license_url": "https://medlineplus.gov/faq/copyrightfaq.html",
        "retrieved_on": date.today().isoformat(),
        "documents": docs,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(docs)} documents -> {OUT}")
    return 0 if docs else 1


if __name__ == "__main__":
    sys.exit(main())
