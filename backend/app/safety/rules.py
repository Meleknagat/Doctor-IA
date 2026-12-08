"""Deterministic red-flag rules.

PROTOCOL STATUS: DRAFT — written by the engineering team from widely published first-aid and
triage red flags (stroke FAST signs, chest pain with associated signs, anaphylaxis, meningism,
cauda equina, suicidal ideation). NOT clinically validated. Each rule must be reviewed and signed
by a qualified clinician before real-patient use (see docs/CLINICAL_SAFETY.md).

Levels, most to least severe:
  emergency : stop the conversation, call emergency services now
  urgent    : seek in-person medical assessment today (or now if it worsens)
  soon      : contact a doctor within 24-72h
  routine   : no rule-based red flag detected (this is NOT reassurance)
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

PROTOCOL_VERSION = "2026.12-draft.1"
CLINICALLY_REVIEWED = False

LEVEL_ORDER = {"routine": 0, "soon": 1, "urgent": 2, "emergency": 3}


@dataclass(frozen=True)
class Rule:
    id: str
    level: str
    title: dict[str, str]
    all_of: tuple[str, ...] = ()
    any_of: tuple[str, ...] = ()
    predicate: Callable[[dict], bool] | None = None
    category: str = "general"
    crisis: bool = False  # mental-health crisis: show crisis resources
    note: dict[str, str] = field(default_factory=dict)

    def matches(self, present: set[str], ctx: dict) -> list[str] | None:
        if self.all_of and not all(c in present for c in self.all_of):
            return None
        hit_any = [c for c in self.any_of if c in present]
        if self.any_of and not hit_any:
            return None
        if self.predicate and not self.predicate(ctx):
            return None
        return list(self.all_of) + hit_any


def _sev(ctx: dict) -> float | None:
    return ctx.get("severity")


def _age(ctx: dict) -> int | None:
    return ctx.get("age")


RULES: list[Rule] = [
    # ── Stroke (FAST) ──
    Rule(
        "STROKE-FAST-01", "emergency", category="neuro",
        any_of=("face_droop", "unilateral_weakness", "speech_difficulty", "vision_loss_sudden", "neuro_deficit"),
        title={
            "en": "Possible stroke signs (face, arm, speech or sudden vision change)",
            "fr": "Signes possibles d'AVC (visage, bras, parole ou vision soudainement atteints)",
            "ar": "علامات محتملة لجلطة دماغية (الوجه، الذراع، الكلام أو فقدان مفاجئ للرؤية)",
        },
        note={
            "en": "Note the time symptoms started. Every minute counts.",
            "fr": "Notez l'heure de début des symptômes. Chaque minute compte.",
            "ar": "سجّل وقت بداية الأعراض. كل دقيقة مهمة.",
        },
    ),
    # ── Cardiac ──
    Rule(
        "CARDIAC-CP-ASSOC-01", "emergency", category="cardiac",
        all_of=("chest_pain",), any_of=("diaphoresis", "pain_radiating_arm_jaw", "dyspnea", "dyspnea_severe", "nausea_vomiting", "syncope", "chest_pain_crushing"),
        title={
            "en": "Chest pain with associated warning signs",
            "fr": "Douleur thoracique avec signes associés inquiétants",
            "ar": "ألم في الصدر مع علامات مصاحبة مقلقة",
        },
    ),
    Rule(
        "CARDIAC-CP-SEVERE-01", "emergency", category="cardiac",
        all_of=("chest_pain",), predicate=lambda c: (_sev(c) or 0) >= 7,
        title={"en": "Severe chest pain", "fr": "Douleur thoracique sévère", "ar": "ألم شديد في الصدر"},
    ),
    Rule(
        "CARDIAC-CP-01", "urgent", category="cardiac", all_of=("chest_pain",),
        title={
            "en": "Chest pain needs prompt medical assessment",
            "fr": "Une douleur thoracique nécessite une évaluation médicale rapide",
            "ar": "ألم الصدر يحتاج إلى تقييم طبي سريع",
        },
        note={
            "en": "Call emergency services immediately if it becomes severe, crushing, spreads to the arm or jaw, or comes with sweating or breathlessness.",
            "fr": "Appelez immédiatement les secours si elle devient intense, oppressante, irradie vers le bras ou la mâchoire, ou s'accompagne de sueurs ou d'essoufflement.",
            "ar": "اتصل فوراً بالإسعاف إذا أصبح الألم شديداً أو ضاغطاً، أو انتشر إلى الذراع أو الفك، أو صاحبه تعرق أو ضيق تنفس.",
        },
    ),
    # ── Respiratory ──
    Rule(
        "RESP-SEVERE-01", "emergency", category="respiratory", any_of=("dyspnea_severe", "cyanosis"),
        title={
            "en": "Severe difficulty breathing",
            "fr": "Difficulté respiratoire sévère",
            "ar": "صعوبة شديدة في التنفس",
        },
    ),
    Rule(
        "RESP-DYSPNEA-01", "urgent", category="respiratory", any_of=("dyspnea",),
        title={"en": "Shortness of breath", "fr": "Essoufflement", "ar": "ضيق في التنفس"},
        note={
            "en": "If breathing becomes very difficult, or lips turn blue, call emergency services.",
            "fr": "Si la respiration devient très difficile ou si les lèvres bleuissent, appelez les secours.",
            "ar": "إذا أصبح التنفس صعباً جداً أو ازرقت الشفاه، اتصل بالإسعاف.",
        },
    ),
    Rule(
        "RESP-HEMOPTYSIS-01", "urgent", category="respiratory", any_of=("hemoptysis",),
        title={"en": "Coughing up blood", "fr": "Crachats de sang", "ar": "سعال مصحوب بالدم"},
    ),
    # ── Anaphylaxis ──
    Rule(
        "ALLERGY-ANAPHYLAXIS-01", "emergency", category="allergy", any_of=("throat_swelling",),
        title={
            "en": "Possible severe allergic reaction (swelling of throat, tongue, lips or face)",
            "fr": "Possible réaction allergique grave (gonflement de la gorge, de la langue, des lèvres ou du visage)",
            "ar": "رد فعل تحسسي شديد محتمل (تورم الحلق أو اللسان أو الشفاه أو الوجه)",
        },
        note={
            "en": "If an adrenaline auto-injector has been prescribed, use it as instructed.",
            "fr": "Si un stylo d'adrénaline a été prescrit, utilisez-le selon les instructions.",
            "ar": "إذا كان لديك قلم أدرينالين موصوف، استخدمه حسب التعليمات.",
        },
    ),
    Rule(
        "ALLERGY-RESP-01", "emergency", category="allergy",
        all_of=("allergic_reaction",), any_of=("dyspnea", "dyspnea_severe", "dizziness", "syncope"),
        title={
            "en": "Allergic reaction with breathing difficulty or faintness",
            "fr": "Réaction allergique avec gêne respiratoire ou malaise",
            "ar": "رد فعل تحسسي مع صعوبة تنفس أو دوار",
        },
    ),
    # ── Neuro ──
    Rule(
        "NEURO-UNCONSCIOUS-01", "emergency", category="neuro", any_of=("unconscious",),
        title={"en": "Unresponsive or not breathing normally", "fr": "Personne inconsciente ou qui ne respire pas normalement", "ar": "شخص فاقد للوعي أو لا يتنفس بشكل طبيعي"},
    ),
    Rule(
        "NEURO-SEIZURE-01", "emergency", category="neuro", any_of=("seizure",),
        title={"en": "Seizure", "fr": "Crise convulsive", "ar": "نوبة تشنج"},
    ),
    Rule(
        "NEURO-CONFUSION-01", "emergency", category="neuro", any_of=("confusion",),
        title={"en": "Sudden confusion", "fr": "Confusion soudaine", "ar": "ارتباك ذهني مفاجئ"},
    ),
    Rule(
        "NEURO-THUNDERCLAP-01", "emergency", category="neuro", any_of=("thunderclap_headache",),
        title={"en": "Sudden, severe 'worst-ever' headache", "fr": "Mal de tête brutal et très intense", "ar": "صداع مفاجئ وشديد جداً"},
    ),
    Rule(
        "NEURO-HEADINJURY-01", "emergency", category="neuro",
        all_of=("head_injury",), any_of=("syncope", "nausea_vomiting", "confusion", "seizure", "unconscious"),
        title={"en": "Head injury with warning signs", "fr": "Choc à la tête avec signes inquiétants", "ar": "إصابة في الرأس مع علامات مقلقة"},
    ),
    Rule(
        "NEURO-SYNCOPE-01", "urgent", category="neuro", any_of=("syncope",),
        title={"en": "Fainting or loss of consciousness", "fr": "Malaise ou perte de connaissance", "ar": "إغماء أو فقدان للوعي"},
    ),
    Rule(
        "NEURO-HEADINJURY-02", "urgent", category="neuro", any_of=("head_injury",),
        title={"en": "Head injury", "fr": "Choc à la tête", "ar": "إصابة في الرأس"},
    ),
    # ── Infection ──
    Rule(
        "INF-MENINGISM-01", "emergency", category="infection",
        all_of=("fever",), any_of=("neck_stiffness", "petechial_rash", "confusion"),
        title={
            "en": "Fever with stiff neck, non-fading rash or confusion",
            "fr": "Fièvre avec nuque raide, taches qui ne s'effacent pas ou confusion",
            "ar": "حمى مع تيبس الرقبة أو طفح لا يختفي أو ارتباك",
        },
    ),
    Rule(
        "INF-PETECHIAE-01", "emergency", category="infection", any_of=("petechial_rash",),
        title={"en": "Rash that does not fade under pressure", "fr": "Taches qui ne s'effacent pas à la pression", "ar": "طفح لا يختفي عند الضغط عليه"},
    ),
    Rule(
        "INF-FEVER-HIGH-01", "urgent", category="infection", all_of=("fever",),
        predicate=lambda c: (c.get("temperature_c") or 0) >= 40,
        title={"en": "Very high fever (40 °C or more)", "fr": "Fièvre très élevée (40 °C ou plus)", "ar": "حمى مرتفعة جداً (40 درجة أو أكثر)"},
    ),
    Rule(
        "PED-FEVER-INFANT-01", "urgent", category="paediatric", all_of=("fever",),
        predicate=lambda c: _age(c) is not None and _age(c) < 1,
        title={"en": "Fever in a baby under 1 year", "fr": "Fièvre chez un bébé de moins d'un an", "ar": "حمى عند رضيع أقل من سنة"},
        note={
            "en": "A baby under 3 months with a fever needs emergency assessment now.",
            "fr": "Un bébé de moins de 3 mois avec de la fièvre doit être évalué en urgence immédiatement.",
            "ar": "الرضيع الأقل من 3 أشهر المصاب بالحمى يحتاج إلى تقييم طارئ فوراً.",
        },
    ),
    # ── Bleeding / GI ──
    Rule(
        "BLEED-SEVERE-01", "emergency", category="bleeding", any_of=("severe_bleeding", "hematemesis"),
        title={"en": "Heavy bleeding or vomiting blood", "fr": "Saignement abondant ou vomissement de sang", "ar": "نزيف حاد أو تقيؤ دم"},
        note={
            "en": "Apply firm, direct pressure to an external wound while waiting for help.",
            "fr": "Comprimez fermement et directement une plaie externe en attendant les secours.",
            "ar": "اضغط بقوة ومباشرة على الجرح الخارجي في انتظار المساعدة.",
        },
    ),
    Rule(
        "GI-MELENA-01", "urgent", category="bleeding", any_of=("melena",),
        title={"en": "Black stools or blood in stools", "fr": "Selles noires ou sang dans les selles", "ar": "براز أسود أو دم في البراز"},
    ),
    Rule(
        "GI-ABDO-SEVERE-01", "emergency", category="abdominal",
        all_of=("abdominal_pain_severe",), any_of=("rigid_abdomen", "hematemesis", "melena", "pregnancy", "syncope", "fever"),
        title={"en": "Severe abdominal pain with warning signs", "fr": "Douleur abdominale intense avec signes inquiétants", "ar": "ألم بطني شديد مع علامات مقلقة"},
    ),
    Rule(
        "GI-ABDO-SEVERE-02", "urgent", category="abdominal", any_of=("abdominal_pain_severe", "rigid_abdomen"),
        title={"en": "Severe abdominal pain", "fr": "Douleur abdominale intense", "ar": "ألم شديد في البطن"},
    ),
    Rule(
        "GI-DEHYDRATION-01", "urgent", category="abdominal", any_of=("dehydration",),
        title={"en": "Unable to keep fluids down / signs of dehydration", "fr": "Impossible de boire / signes de déshydratation", "ar": "عدم القدرة على الشرب / علامات جفاف"},
    ),
    # ── Obstetric ──
    Rule(
        "OBS-PREG-BLEED-01", "emergency", category="obstetric",
        all_of=("pregnancy",), any_of=("vaginal_bleeding", "abdominal_pain_severe", "severe_bleeding"),
        title={"en": "Pregnancy with bleeding or severe abdominal pain", "fr": "Grossesse avec saignement ou douleur abdominale intense", "ar": "حمل مع نزيف أو ألم بطني شديد"},
    ),
    Rule(
        "OBS-PREG-PAIN-01", "urgent", category="obstetric", all_of=("pregnancy",), any_of=("abdominal_pain", "headache", "fever"),
        title={"en": "Symptoms during pregnancy", "fr": "Symptômes pendant la grossesse", "ar": "أعراض أثناء الحمل"},
    ),
    # ── Spine ──
    Rule(
        "SPINE-CAUDA-01", "emergency", category="spine", any_of=("bladder_bowel_loss",),
        title={
            "en": "Loss of bladder/bowel control or numbness between the legs",
            "fr": "Perte du contrôle urinaire/fécal ou engourdissement entre les jambes",
            "ar": "فقدان التحكم في البول/البراز أو خدر بين الساقين",
        },
    ),
    # ── Toxicology ──
    Rule(
        "TOX-POISON-01", "emergency", category="toxicology", any_of=("poisoning",),
        title={"en": "Possible poisoning or overdose", "fr": "Possible intoxication ou surdose", "ar": "تسمم أو جرعة زائدة محتملة"},
    ),
    # ── Mental health crisis ──
    Rule(
        "MH-SUICIDE-01", "emergency", category="mental_health", any_of=("suicidal_ideation", "self_harm"), crisis=True,
        title={
            "en": "You mentioned thoughts of ending your life or harming yourself",
            "fr": "Vous avez évoqué des pensées de mettre fin à vos jours ou de vous faire du mal",
            "ar": "ذكرتَ أفكاراً عن إنهاء حياتك أو إيذاء نفسك",
        },
    ),
    # ── Generic severity ──
    Rule(
        "GEN-SEVERITY-01", "urgent", category="general", predicate=lambda c: (_sev(c) or 0) >= 9,
        title={"en": "Very severe symptoms (9-10/10)", "fr": "Symptômes très intenses (9-10/10)", "ar": "أعراض شديدة جداً (9-10/10)"},
    ),
    Rule(
        "GEN-PALPITATIONS-01", "soon", category="cardiac", any_of=("palpitations",),
        title={"en": "Palpitations", "fr": "Palpitations", "ar": "خفقان"},
        note={
            "en": "Seek urgent care if palpitations come with chest pain, fainting or breathlessness.",
            "fr": "Consultez en urgence si les palpitations s'accompagnent de douleur thoracique, de malaise ou d'essoufflement.",
            "ar": "اطلب رعاية عاجلة إذا صاحب الخفقان ألم في الصدر أو إغماء أو ضيق تنفس.",
        },
    ),
    Rule(
        "GEN-LOWMOOD-01", "soon", category="mental_health", any_of=("low_mood",),
        title={"en": "Low mood", "fr": "Humeur dépressive", "ar": "مزاج منخفض"},
    ),
]
