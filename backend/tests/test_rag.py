"""Retrieval evaluation on the bundled MedlinePlus seed: recall@3 and MRR over labelled queries."""
from app.db import SessionLocal
from app.rag.core import chunk_text, search

EVAL = [
    ("pain in the chest when climbing stairs", "Chest Pain"),
    ("heart attack warning signs", "Heart Attack"),
    ("severe one-sided throbbing headache with nausea", "Migraine"),
    ("child has a high temperature", "Fever"),
    ("burning when I pee", "Urinary Tract Infections"),
    ("loose watery stools", "Diarrhea"),
    ("feeling the room spin", "Dizziness and Vertigo"),
    ("passed out for a few seconds", "Fainting"),
    ("severe allergic reaction swelling throat", "Anaphylaxis"),
    ("wheezing and inhaler", "Asthma"),
    ("lower back pain lifting", "Back Pain"),
    ("feeling sad and hopeless for weeks", "Depression"),
    ("blood pressure too high", "High Blood Pressure"),
    ("not drinking enough fluids", "Dehydration"),
    ("ear ache in toddler", "Ear Infections"),
]


def test_retrieval_quality(app):
    hits_at_3, rr = 0, 0.0
    with SessionLocal() as db:
        for q, expected in EVAL:
            titles = [h.title for h in search(db, q, k=3, min_score=0.0)]
            if expected in titles:
                hits_at_3 += 1
                rr += 1 / (titles.index(expected) + 1)
    recall = hits_at_3 / len(EVAL)
    mrr = rr / len(EVAL)
    print(f"recall@3={recall:.2f} mrr={mrr:.2f}")
    assert recall >= 0.8, recall
    assert mrr >= 0.6, mrr


def test_every_hit_is_attributed(app):
    with SessionLocal() as db:
        for h in search(db, "fever and cough", k=4):
            assert h.url.startswith("https://") and h.publisher and h.license and h.retrieved_on


def test_chunking_respects_target():
    text = " ".join(["Sentence number %d is here." % i for i in range(300)])
    chunks = chunk_text(text, target=500)
    assert len(chunks) > 3 and all(len(c) <= 700 for c in chunks)
