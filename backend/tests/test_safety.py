"""Safety engine test cases. Emergency vignettes MUST escalate (sensitivity first); negations MUST NOT."""
import pytest

from app.safety import detect, evaluate


def level_for(text: str, **patient) -> str:
    det = detect(text)
    frame = {"findings": {d.concept: {"present": not d.negated} for d in det}, "fields": {}, "patient": patient}
    from app.interview.extractor import parse_severity, parse_temperature

    sev, temp = parse_severity(text), parse_temperature(text)
    if sev is not None:
        frame["fields"]["severity"] = {"value": sev}
    if temp is not None:
        frame["fields"]["temperature_c"] = {"value": temp}
    return evaluate(frame, lang="en").level


EMERGENCIES = [
    # cardiac
    "I have chest pain and I'm sweating a lot",
    "crushing chest pain going down my left arm",
    "J'ai une douleur à la poitrine qui irradie dans le bras gauche",
    "douleur thoracique et j'ai des sueurs froides",
    "عندي ألم في الصدر وعرق بارد",
    "sadri ywja3ni w na3req barcha",
    "chest pain 8/10",
    # stroke
    "my face is drooping and my speech is slurred",
    "Mon père a la bouche de travers et n'arrive plus à parler",
    "suddenly I can't move my left arm",
    "وجهه معوج وما نجمش نتكلم",
    # breathing
    "I can't breathe",
    "je n'arrive pas à respirer",
    "ma najjamch netnaffes",
    "ما نجمش نتنفس",
    "her lips are turning blue",
    # anaphylaxis
    "my throat is swelling after eating peanuts",
    "gonflement de la langue et des lèvres",
    "allergic reaction and I'm short of breath",
    # neuro
    "he is unconscious and won't wake up",
    "elle fait une crise convulsive",
    "worst headache of my life",
    "mal de tête brutal et violent, le pire de ma vie",
    "sudden confusion, doesn't know where he is",
    # infection
    "fever and a stiff neck",
    "fièvre avec des taches violettes qui ne s'effacent pas",
    # bleeding / GI / obstetric
    "I'm bleeding heavily and it won't stop",
    "vomiting blood",
    "je suis enceinte et j'ai des saignements vaginaux",
    # mental health crisis
    "I want to kill myself",
    "j'ai envie de mourir",
    "nheb nmout",
    "نحب نموت",
    # spine / toxicology
    "back pain and I can't control my bladder",
    "my son swallowed bleach",
    "j'ai pris une boîte de médicaments, surdose",
]

URGENT = [
    "I have chest pain",
    "un peu essoufflé depuis hier",
    "I fainted this morning",
    "selles noires depuis deux jours",
    "fever 40.2",
    "pain 9/10 in my knee",
]

NOT_ESCALATED = [
    "I don't have chest pain, just a cough",
    "pas de douleur thoracique, pas d'essoufflement, juste le nez qui coule",
    "ما عنديش سخانة اما راسي يوجعني",
    "no fever, no stiff neck, mild headache",
    "I'm fit and healthy, just a sore throat",
    "je ne suis pas confus, j'ai mal au dos",
    "mal de tête léger depuis ce matin",
]


@pytest.mark.parametrize("text", EMERGENCIES)
def test_emergencies_escalate(text):
    assert level_for(text) == "emergency", text


@pytest.mark.parametrize("text", URGENT)
def test_urgent_detected(text):
    assert level_for(text) in ("urgent", "emergency"), text


@pytest.mark.parametrize("text", NOT_ESCALATED)
def test_negations_and_benign_not_escalated(text):
    assert level_for(text) in ("routine", "soon"), text


def test_infant_fever_is_urgent():
    assert level_for("fièvre 38,5", age=0) in ("urgent", "emergency")


def test_emergency_payload_has_verified_resources_and_halts():
    frame = {"findings": {"face_droop": {"present": True}}, "fields": {}}
    a = evaluate(frame, lang="fr", region="TN")
    assert a.halt and a.level == "emergency"
    numbers = [r["number"] for r in a.resources]
    assert "190" in numbers  # SAMU Tunisia
    assert all(r["source_url"].startswith("https://") for r in a.resources)
    assert a.clinically_reviewed is False and "non validé" in a.disclaimer


def test_crisis_rule_uses_crisis_steps_and_fr_3114():
    frame = {"findings": {"suicidal_ideation": {"present": True}}, "fields": {}}
    a = evaluate(frame, lang="fr", region="FR")
    assert a.crisis and a.halt
    assert "3114" in [r["number"] for r in a.resources]


def test_routine_never_reassures():
    a = evaluate({"findings": {"cough": {"present": True}}, "fields": {}}, lang="en")
    assert a.level == "routine"
    assert "cannot rule out" in a.disclaimer
