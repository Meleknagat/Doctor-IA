# Clinical safety design

MEDVERSE is an AI health companion that **structures** what a person reports and **routes** them to the right level of care. It does not diagnose, prescribe or replace a clinician.
Safety decisions are deterministic code, never a language model.

## Principles

1. **Deterministic triage.** Red flags are evaluated by a rule engine (`backend/app/safety/`) on the structured interview frame, after every turn and on every free-text entry: the timeline, journal, emergency quick check and body map. An LLM, when one is configured, can only rephrase questions. It cannot change triage or clear a red flag.
2. **Fail towards care.**
   - Routine outcomes never reassure: they always include safety-netting (when to seek help), and this is tested.
   - An "I don't know" to a red-flag question is recorded as **unknown**. It is listed under "unknown" in the assessment and the clinician report, but it does not escalate by itself. Whether it should is an open question for clinical review.
   - An emergency halts the consultation (HTTP 409 on later turns) and shows a full-screen takeover. The takeover cannot be dismissed with Escape and needs an explicit acknowledgement, which is recorded.
3. **Provenance on every fact.** Each finding in the assessment is tagged as reported by the patient, inferred by the engine, or unknown. Negatives the patient denied are listed separately. Nothing is presented as examined or confirmed.
4. **No invented sources.** Education snippets come only from the bundled MedlinePlus corpus (public domain). Each one carries its URL, publisher, licence and retrieval date. If nothing relevant is retrieved, nothing is shown.
5. **Verified emergency numbers only.** `backend/app/safety/emergency_resources.json` lists Tunisia and France, each with a source URL and a verification date. Any other region falls back to 112 and the UI says so.
6. **No qualification claims.** The personas (Nour, Adam, Lina) introduce themselves as AI health assistants who are "not a doctor" in their first sentence, in all three languages. The e2e suite checks this.

## Triage levels

| Level | Meaning | UI |
|---|---|---|
| `emergency` | Call emergency services now | Full-screen takeover with `tel:` links; consultation halted |
| `urgent` | Same-day medical assessment | Red banner; the interview continues |
| `soon` | See a clinician within days | Badge and next steps |
| `routine` | Self-care with safety-netting | Badge, education and when to seek help |

## Rule set (protocol `2026.12-draft.1`, not clinically reviewed)

33 rules, grouped by category:
- **Cardiac:** chest pain with associated features, severe chest pain, chest pain (urgent), palpitations (soon).
- **Respiratory:** severe breathlessness, dyspnoea, haemoptysis.
- **Allergy:** anaphylaxis, allergic reaction with breathing involvement.
- **Neurological:** stroke (FAST), unconsciousness, seizure, new confusion, thunderclap headache, head injury (2 levels), syncope.
- **Infection:** meningism, non-blanching rash, high fever. **Paediatric:** fever in infants.
- **Bleeding and abdominal:** severe bleeding, melaena, severe abdominal pain (2 levels), dehydration.
- **Obstetric:** bleeding or pain in pregnancy.
- **Spine:** cauda equina. **Toxicology:** poisoning.
- **Mental health:** suicidal ideation. This is a crisis rule: it uses crisis-specific steps and, in France, adds the 3114 suicide-prevention line. No verified Tunisian crisis line is listed yet, so Tunisia shows the emergency numbers.
- **General:** severity ≥ 9/10 (urgent), low mood (soon).

The full list, with every rule's trigger and the reason shown to the patient, is served at `GET /api/safety/rules` and shown in the admin console.

## What must happen before any real-patient use

- A named clinical safety officer reviews every rule, its thresholds and its wording in FR, EN and AR.
- The engine is tested against a vignette set (for example published triage case sets), and sensitivity is reported for emergency and urgent cases.
- A hazard log (DCB0129-style) and a post-market incident process are in place.
- The Arabic and Derja safety scripts are reviewed by native-speaking clinicians.
- A decision is made on how unknown answers to red-flag questions should affect triage.
- Regulatory classification is done for each target market.

## Testing today

- `backend/tests/test_safety.py` covers rule triggering, multilingual phrasing (FR, EN, AR and Derja keywords), negation, halting and audit.
- The e2e suite enters a red-flag sentence in French and checks:
  - the takeover appears;
  - Escape does not close it;
  - `tel:190` is offered for Tunisia;
  - the consultation is halted.
- The audit log records `safety.escalation` events without the patient's words (asserted in tests).
