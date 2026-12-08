from app.interview import engine as iv
from app.interview.extractor import parse_duration, parse_severity, parse_temperature, parse_yes_no


def run(frame, *turns):
    res = None
    for t in turns:
        res = iv.process_turn(frame, t)
        frame = res.frame
    return res


def test_adaptive_skips_known_slots():
    f = iv.new_frame("en", "nour", {"age": 40, "sex": "male"})
    res = run(f, "I've had a headache for 3 days, about 6/10")
    assert res.frame["fields"]["duration"]["value"] == 72
    assert res.frame["fields"]["severity"]["value"] == 6
    asked = res.frame["asked"]
    assert "duration" not in asked and "severity" not in asked
    assert res.messages[-1]["slot"] == "rf_thunderclap"  # red-flag screening first


def test_multi_turn_red_flag_combination_escalates():
    f = iv.new_frame("en", "adam", {"age": 55, "sex": "male"})
    res = run(f, "I have chest pain since an hour")
    assert not res.done and res.safety["level"] in ("urgent",)
    # answer the planner's red-flag questions until sweating is asked
    for _ in range(6):
        slot = res.frame["pending_slot"]
        res = iv.process_turn(res.frame, "yes" if slot == "rf_diaphoresis" else "no")
        if res.done:
            break
    assert res.done and res.safety["level"] == "emergency"
    assert res.frame["findings"]["diaphoresis"]["provenance"] == "patient_reported"


def test_yes_no_restated_symptom_and_unclear_retry():
    f = iv.new_frame("fr", "nour", {"age": 30, "sex": "female"})
    res = run(f, "j'ai de la fièvre depuis hier")
    pending = res.frame["pending_slot"]
    res = iv.process_turn(res.frame, "euh je regarde la télé")
    assert res.frame["pending_slot"] == pending  # re-asked once
    res = iv.process_turn(res.frame, "toujours pas compris")
    assert res.frame["pending_slot"] != pending  # moved on, recorded unknown


def test_pregnancy_slot_skipped_for_male():
    f = iv.new_frame("en", "nour", {"age": 30, "sex": "male"})
    res = run(f, "stomach pain since yesterday", "lower belly", "no", "no", "no", "no", "no")
    assert "rf_pregnancy" not in res.frame["asked"]


def test_negated_answer_records_pertinent_negative():
    f = iv.new_frame("en", "nour", {"age": 30, "sex": "female"})
    res = run(f, "headache since this morning", "no")
    neg = res.frame["findings"]["thunderclap_headache"]
    assert neg["present"] is False and neg["provenance"] == "patient_reported"


def test_finish_phrase_ends_without_being_recorded_as_answer():
    f = iv.new_frame("fr", "nour", {"age": 30, "sex": "female"})
    res = run(f, "toux depuis 3 jours", "c'est tout")
    assert res.done
    assert all("c'est tout" not in str(v.get("text", "")) for v in res.frame["fields"].values())


def test_body_map_region_starts_complaint():
    f = iv.new_frame("en", "nour", {"age": 30, "sex": "female"})
    res = iv.process_turn(f, "", regions=["chest"], input_mode="bodymap")
    assert res.frame["chief_complaint"]["concept"] == "chest_pain"
    assert res.frame["findings"]["chest_pain"]["method"] == "bodymap"


def test_extractors():
    assert parse_duration("depuis 2 semaines")["hours"] == 336
    assert parse_duration("منذ يومين")["hours"] == 48
    assert parse_severity("douleur 7 sur 10") == 7
    assert parse_temperature("39,5 degrés") == 39.5
    assert parse_yes_no("oui") == "yes" and parse_yes_no("لا") == "no" and parse_yes_no("je ne sais pas") == "unsure"
