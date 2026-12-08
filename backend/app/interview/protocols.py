"""Complaint-specific interview protocols and multilingual question templates.

A slot is one piece of clinical information. Red-flag screening slots (kind="yesno") map a yes
answer onto a safety concept, so the deterministic safety engine re-evaluates immediately.

STATUS: draft question set, pending clinical review (see docs/CLINICAL_SAFETY.md).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Slot:
    id: str
    kind: str  # yesno | duration | severity | onset | frequency | location | text | list | temperature
    q: dict[str, str]
    concept: str | None = None  # for yesno: the finding a "yes" asserts
    field: str | None = None  # for non-yesno: frame field it fills
    chips: dict[str, list[str]] | None = None  # quick replies for the UI


YN = {"en": ["Yes", "No", "Not sure"], "fr": ["Oui", "Non", "Je ne sais pas"], "ar": ["نعم", "لا", "لست متأكداً"]}

SLOTS: dict[str, Slot] = {s.id: s for s in [
    Slot("duration", "duration", field="duration", q={
        "en": "When did this start? For example: two hours ago, since yesterday, for three days.",
        "fr": "Depuis quand cela a-t-il commencé ? Par exemple : il y a deux heures, depuis hier, depuis trois jours.",
        "ar": "متى بدأ ذلك؟ مثلاً: منذ ساعتين، منذ الأمس، منذ ثلاثة أيام.",
    }),
    Slot("onset", "onset", field="onset", q={
        "en": "Did it come on suddenly, within seconds or minutes, or gradually?",
        "fr": "Est-ce apparu brutalement, en quelques secondes ou minutes, ou progressivement ?",
        "ar": "هل بدأ فجأة خلال ثوانٍ أو دقائق، أم تدريجياً؟",
    }, chips={"en": ["Suddenly", "Gradually"], "fr": ["Brutalement", "Progressivement"], "ar": ["فجأة", "تدريجياً"]}),
    Slot("severity", "severity", field="severity", q={
        "en": "On a scale from 0 to 10, where 10 is the worst you can imagine, how strong is it right now?",
        "fr": "Sur une échelle de 0 à 10, 10 étant le pire imaginable, quelle est son intensité en ce moment ?",
        "ar": "على مقياس من 0 إلى 10، حيث 10 هو الأسوأ، ما شدته الآن؟",
    }),
    Slot("location", "location", field="locations", q={
        "en": "Where exactly do you feel it? You can also point to it on the body map.",
        "fr": "Où exactement le ressentez-vous ? Vous pouvez aussi l'indiquer sur la carte du corps.",
        "ar": "أين تشعر به بالضبط؟ يمكنك أيضاً تحديده على خريطة الجسم.",
    }),
    Slot("frequency", "frequency", field="frequency", q={
        "en": "Is it there all the time, or does it come and go?",
        "fr": "Est-ce permanent, ou cela va et vient ?",
        "ar": "هل هو موجود طوال الوقت، أم يأتي ويذهب؟",
    }, chips={"en": ["All the time", "Comes and goes"], "fr": ["Tout le temps", "Ça va et ça vient"], "ar": ["طوال الوقت", "يأتي ويذهب"]}),
    Slot("aggravating", "text", field="aggravating", q={
        "en": "Does anything make it worse, such as movement, effort, eating or breathing in?",
        "fr": "Qu'est-ce qui l'aggrave, par exemple le mouvement, l'effort, les repas ou l'inspiration ?",
        "ar": "هل هناك ما يزيده سوءاً، مثل الحركة أو المجهود أو الأكل أو التنفس؟",
    }),
    Slot("relieving", "text", field="relieving", q={
        "en": "Has anything helped, like rest or a medicine you already took?",
        "fr": "Est-ce que quelque chose vous a soulagé, comme le repos ou un médicament déjà pris ?",
        "ar": "هل خفّفه شيء، كالراحة أو دواء تناولته بالفعل؟",
    }),
    Slot("associated", "text", field="associated_notes", q={
        "en": "Have you noticed any other symptoms alongside this?",
        "fr": "Avez-vous remarqué d'autres symptômes en même temps ?",
        "ar": "هل لاحظت أعراضاً أخرى مصاحبة؟",
    }),
    Slot("history", "list", field="history", q={
        "en": "Do you have any ongoing health conditions, such as diabetes, high blood pressure or asthma?",
        "fr": "Avez-vous des problèmes de santé connus, comme du diabète, de l'hypertension ou de l'asthme ?",
        "ar": "هل لديك أمراض مزمنة، مثل السكري أو ارتفاع ضغط الدم أو الربو؟",
    }),
    Slot("medications", "list", field="medications", q={
        "en": "Which medicines do you take regularly, including any you took for this problem?",
        "fr": "Quels médicaments prenez-vous régulièrement, y compris pour ce problème ?",
        "ar": "ما الأدوية التي تتناولها بانتظام، بما فيها ما أخذته لهذه المشكلة؟",
    }),
    Slot("allergies", "list", field="allergies", q={
        "en": "Do you have any allergies, to medicines or anything else?",
        "fr": "Avez-vous des allergies, à des médicaments ou autre ?",
        "ar": "هل لديك أي حساسية من أدوية أو غيرها؟",
    }),
    Slot("temperature", "temperature", field="temperature_c", q={
        "en": "Have you measured your temperature? If so, what was the highest reading?",
        "fr": "Avez-vous pris votre température ? Si oui, quelle a été la valeur la plus haute ?",
        "ar": "هل قست حرارتك؟ إذا نعم، ما أعلى قراءة؟",
    }),
    # ── red-flag screening (yes/no) ──
    Slot("rf_radiation", "yesno", concept="pain_radiating_arm_jaw", q={
        "en": "Does the pain spread to your arm, jaw, neck or back?",
        "fr": "La douleur s'étend-elle vers le bras, la mâchoire, le cou ou le dos ?",
        "ar": "هل ينتشر الألم إلى الذراع أو الفك أو الرقبة أو الظهر؟",
    }),
    Slot("rf_diaphoresis", "yesno", concept="diaphoresis", q={
        "en": "Are you sweating, or do you feel cold and clammy?",
        "fr": "Transpirez-vous, ou avez-vous des sueurs froides ?",
        "ar": "هل تتعرق أو تشعر بعرق بارد؟",
    }),
    Slot("rf_dyspnea", "yesno", concept="dyspnea", q={
        "en": "Are you short of breath?",
        "fr": "Êtes-vous essoufflé·e ?",
        "ar": "هل تعاني من ضيق في التنفس؟",
    }),
    Slot("rf_dyspnea_severe", "yesno", concept="dyspnea_severe", q={
        "en": "Are you so short of breath that you cannot speak in full sentences?",
        "fr": "Êtes-vous tellement essoufflé·e que vous ne pouvez pas finir vos phrases ?",
        "ar": "هل ضيق التنفس شديد لدرجة أنك لا تستطيع إكمال جملك؟",
    }),
    Slot("rf_nausea", "yesno", concept="nausea_vomiting", q={
        "en": "Do you feel sick or have you vomited?",
        "fr": "Avez-vous la nausée ou avez-vous vomi ?",
        "ar": "هل تشعر بالغثيان أو تقيأت؟",
    }),
    Slot("rf_thunderclap", "yesno", concept="thunderclap_headache", q={
        "en": "Did the headache start suddenly and reach its worst within about a minute, like a thunderclap?",
        "fr": "Le mal de tête a-t-il commencé brutalement, atteignant son maximum en environ une minute, comme un coup de tonnerre ?",
        "ar": "هل بدأ الصداع فجأة ووصل إلى أشده خلال دقيقة تقريباً، كالصاعقة؟",
    }),
    Slot("rf_neck_stiffness", "yesno", concept="neck_stiffness", q={
        "en": "Is your neck stiff, making it hard to touch your chin to your chest?",
        "fr": "Avez-vous la nuque raide, au point d'avoir du mal à toucher la poitrine avec le menton ?",
        "ar": "هل رقبتك متيبسة بحيث يصعب عليك لمس صدرك بذقنك؟",
    }),
    Slot("rf_neuro", "yesno", concept="neuro_deficit", q={
        "en": "Have you had any new weakness or numbness, a drooping face, trouble speaking, or loss of vision?",
        "fr": "Avez-vous eu une faiblesse ou un engourdissement nouveau, le visage qui tombe, du mal à parler ou une perte de la vue ?",
        "ar": "هل حدث ضعف أو خدر جديد، أو تدلٍّ في الوجه، أو صعوبة في الكلام، أو فقدان للرؤية؟",
    }),
    Slot("rf_fever", "yesno", concept="fever", q={
        "en": "Do you have a fever or chills?",
        "fr": "Avez-vous de la fièvre ou des frissons ?",
        "ar": "هل لديك حمى أو قشعريرة؟",
    }),
    Slot("rf_head_injury", "yesno", concept="head_injury", q={
        "en": "Did this follow a fall or a knock to the head?",
        "fr": "Est-ce survenu après une chute ou un choc à la tête ?",
        "ar": "هل حدث ذلك بعد سقوط أو ضربة على الرأس؟",
    }),
    Slot("rf_vomiting_blood", "yesno", concept="hematemesis", q={
        "en": "Have you vomited blood or something that looks like coffee grounds?",
        "fr": "Avez-vous vomi du sang ou quelque chose qui ressemble à du marc de café ?",
        "ar": "هل تقيأت دماً أو شيئاً يشبه تفل القهوة؟",
    }),
    Slot("rf_melena", "yesno", concept="melena", q={
        "en": "Have your stools been black, tar-like, or bloody?",
        "fr": "Vos selles sont-elles noires, comme du goudron, ou contiennent-elles du sang ?",
        "ar": "هل كان برازك أسود كالقطران أو به دم؟",
    }),
    Slot("rf_rigid", "yesno", concept="abdominal_pain_severe", q={
        "en": "Is the pain severe, so that you cannot stay still or the belly feels hard?",
        "fr": "La douleur est-elle intense, au point de ne pas pouvoir rester immobile, ou le ventre est-il dur ?",
        "ar": "هل الألم شديد لدرجة أنك لا تستطيع البقاء ساكناً، أو هل البطن صلب؟",
    }),
    Slot("rf_pregnancy", "yesno", concept="pregnancy", q={
        "en": "Is there any chance you could be pregnant?",
        "fr": "Y a-t-il une possibilité que vous soyez enceinte ?",
        "ar": "هل هناك أي احتمال أن تكوني حاملاً؟",
    }),
    Slot("rf_petechiae", "yesno", concept="petechial_rash", q={
        "en": "Is there a rash that does not fade when you press a glass against it?",
        "fr": "Y a-t-il des taches qui ne s'effacent pas quand on appuie un verre dessus ?",
        "ar": "هل يوجد طفح لا يختفي عند الضغط عليه بكأس زجاجي؟",
    }),
    Slot("rf_hemoptysis", "yesno", concept="hemoptysis", q={
        "en": "Have you coughed up any blood?",
        "fr": "Avez-vous craché du sang en toussant ?",
        "ar": "هل سعلت دماً؟",
    }),
    Slot("rf_chest_pain", "yesno", concept="chest_pain", q={
        "en": "Do you have any chest pain or pressure?",
        "fr": "Avez-vous une douleur ou une oppression dans la poitrine ?",
        "ar": "هل لديك ألم أو ضغط في الصدر؟",
    }),
    Slot("rf_syncope", "yesno", concept="syncope", q={
        "en": "Have you fainted or lost consciousness?",
        "fr": "Avez-vous fait un malaise ou perdu connaissance ?",
        "ar": "هل أغمي عليك أو فقدت الوعي؟",
    }),
    Slot("rf_palpitations", "yesno", concept="palpitations", q={
        "en": "Have you felt your heart racing or beating irregularly?",
        "fr": "Avez-vous senti votre cœur s'emballer ou battre de façon irrégulière ?",
        "ar": "هل شعرت بتسارع ضربات قلبك أو عدم انتظامها؟",
    }),
    Slot("rf_throat_swelling", "yesno", concept="throat_swelling", q={
        "en": "Is there any swelling of your lips, tongue, face or throat?",
        "fr": "Y a-t-il un gonflement des lèvres, de la langue, du visage ou de la gorge ?",
        "ar": "هل يوجد تورم في الشفاه أو اللسان أو الوجه أو الحلق؟",
    }),
    Slot("rf_cauda", "yesno", concept="bladder_bowel_loss", q={
        "en": "Have you had any new problems controlling your bladder or bowels, or numbness between your legs?",
        "fr": "Avez-vous de nouveaux problèmes pour contrôler vos urines ou vos selles, ou un engourdissement entre les jambes ?",
        "ar": "هل لديك مشكلة جديدة في التحكم في البول أو البراز، أو خدر بين الساقين؟",
    }),
    Slot("rf_dehydration", "yesno", concept="dehydration", q={
        "en": "Are you unable to keep fluids down, or passing much less urine than usual?",
        "fr": "Êtes-vous incapable de garder les liquides, ou urinez-vous beaucoup moins que d'habitude ?",
        "ar": "هل لا تستطيع الاحتفاظ بالسوائل، أو تتبول أقل بكثير من المعتاد؟",
    }),
    Slot("rf_flank", "yesno", concept="back_pain", q={
        "en": "Do you have pain in your side or lower back?",
        "fr": "Avez-vous mal sur le côté ou dans le bas du dos ?",
        "ar": "هل لديك ألم في الجنب أو أسفل الظهر؟",
    }),
    Slot("rf_suicidal", "yesno", concept="suicidal_ideation", q={
        "en": "Sometimes when people feel this way, they have thoughts of hurting themselves or ending their life. Have you had thoughts like that?",
        "fr": "Parfois, quand on se sent ainsi, on a des pensées de se faire du mal ou de mettre fin à ses jours. Avez-vous eu ce genre de pensées ?",
        "ar": "أحياناً عندما يشعر الناس هكذا، تراودهم أفكار عن إيذاء أنفسهم أو إنهاء حياتهم. هل راودتك أفكار كهذه؟",
    }),
]}

# concept detected in the first message -> protocol
COMPLAINT_PROTOCOL: dict[str, str] = {
    "chest_pain": "chest_pain", "chest_pain_crushing": "chest_pain",
    "thunderclap_headache": "headache", "headache": "headache",
    "abdominal_pain_severe": "abdominal_pain", "abdominal_pain": "abdominal_pain",
    "dyspnea": "respiratory", "cough": "respiratory", "sore_throat": "respiratory", "hemoptysis": "respiratory",
    "fever": "fever",
    "dizziness": "dizziness", "syncope": "dizziness", "palpitations": "dizziness",
    "rash": "skin_allergy", "allergic_reaction": "skin_allergy",
    "back_pain": "back_pain", "urinary_pain": "urinary",
    "diarrhea": "gastro", "nausea_vomiting": "gastro",
    "anxiety": "mental_health", "low_mood": "mental_health",
    "joint_pain": "general", "ear_pain": "general", "fatigue": "general",
}

_TAIL = ["severity", "frequency", "aggravating", "relieving", "associated", "history", "medications", "allergies"]

PROTOCOLS: dict[str, list[str]] = {
    "chest_pain": ["duration", "onset", "rf_radiation", "rf_diaphoresis", "rf_dyspnea", "rf_nausea", "location", *_TAIL],
    "headache": ["duration", "rf_thunderclap", "rf_neuro", "rf_fever", "rf_neck_stiffness", "rf_head_injury", "location", *_TAIL],
    "abdominal_pain": ["duration", "location", "rf_rigid", "rf_nausea", "rf_vomiting_blood", "rf_melena", "rf_fever", "rf_pregnancy", *_TAIL],
    "respiratory": ["duration", "rf_dyspnea_severe", "rf_chest_pain", "rf_fever", "rf_hemoptysis", *_TAIL],
    "fever": ["duration", "temperature", "rf_neck_stiffness", "rf_petechiae", "rf_dyspnea", "rf_neuro", *_TAIL],
    "dizziness": ["duration", "onset", "rf_syncope", "rf_chest_pain", "rf_palpitations", "rf_neuro", *_TAIL],
    "skin_allergy": ["duration", "rf_throat_swelling", "rf_dyspnea", "rf_fever", "rf_petechiae", "location", *_TAIL],
    "back_pain": ["duration", "onset", "rf_cauda", "rf_neuro", "rf_fever", "location", *_TAIL],
    "urinary": ["duration", "rf_fever", "rf_flank", "rf_pregnancy", *_TAIL],
    "gastro": ["duration", "rf_vomiting_blood", "rf_melena", "rf_dehydration", "rf_rigid", "rf_fever", *_TAIL],
    "mental_health": ["duration", "rf_suicidal", "severity", "associated", "history", "medications", "allergies"],
    "general": ["duration", "onset", "location", "rf_fever", *_TAIL],
}

# slots that only apply to some patients
PREGNANCY_SLOTS = {"rf_pregnancy"}

ACKS = {
    "en": ["Thank you.", "Understood.", "Thanks, that helps.", "Okay.", "I see."],
    "fr": ["Merci.", "D'accord.", "Merci, c'est utile.", "Je comprends.", "Très bien."],
    "ar": ["شكراً لك.", "مفهوم.", "شكراً، هذا مفيد.", "حسناً.", "فهمت."],
}

OPENERS = {
    "en": "I'm {name}, an AI health assistant, not a doctor. I'll ask a few questions to understand what's happening, check for warning signs, and prepare a summary you can share with a clinician. What brings you here today?",
    "fr": "Je suis {name}, une assistante santé IA, pas un médecin. Je vais vous poser quelques questions pour comprendre ce qui se passe, vérifier les signes d'alerte et préparer un résumé à partager avec un professionnel de santé. Qu'est-ce qui vous amène aujourd'hui ?",
    "ar": "أنا {name}، مساعد صحي يعمل بالذكاء الاصطناعي ولست طبيباً. سأطرح بعض الأسئلة لفهم ما يحدث، والتحقق من علامات الخطر، وإعداد ملخص يمكنك مشاركته مع طبيب. ما الذي أتى بك اليوم؟",
}

CLARIFY = {
    "en": "Could you describe your main symptom in a few words? For example: headache, chest pain, fever, cough, stomach pain.",
    "fr": "Pouvez-vous décrire votre symptôme principal en quelques mots ? Par exemple : mal de tête, douleur à la poitrine, fièvre, toux, mal de ventre.",
    "ar": "هل يمكنك وصف العرض الرئيسي ببضع كلمات؟ مثلاً: صداع، ألم في الصدر، حمى، سعال، ألم في البطن.",
}

UNCLEAR_YN = {
    "en": "I didn't quite catch that. Is the answer yes or no?",
    "fr": "Je n'ai pas bien compris. La réponse est-elle oui ou non ?",
    "ar": "لم أفهم تماماً. هل الإجابة نعم أم لا؟",
}

URGENT_INLINE = {
    "en": "Based on what you've said, please arrange to be seen by a clinician today. If things get worse, call emergency services. I'll keep going with a few questions for your summary.",
    "fr": "D'après ce que vous dites, faites-vous examiner par un professionnel de santé aujourd'hui. Si cela s'aggrave, appelez les secours. Je continue avec quelques questions pour votre résumé.",
    "ar": "بناءً على ما ذكرته، يرجى مراجعة طبيب اليوم. إذا ساءت الحالة، اتصل بالإسعاف. سأكمل ببعض الأسئلة لإعداد ملخصك.",
}

PERSONAS = {
    "nour": {"name": "Nour", "avatar": "medical_female_a", "voice": {"pitch": 1.05, "rate": 0.98, "gender": "female"},
             "tone": {"en": "warm and unhurried", "fr": "chaleureuse et posée", "ar": "دافئة وهادئة"}},
    "adam": {"name": "Adam", "avatar": "medical_male_a", "voice": {"pitch": 0.92, "rate": 1.0, "gender": "male"},
             "tone": {"en": "calm and structured", "fr": "calme et structuré", "ar": "هادئ ومنظم"}},
    "lina": {"name": "Lina", "avatar": "medical_female_b", "voice": {"pitch": 1.1, "rate": 0.95, "gender": "female"},
             "tone": {"en": "gentle and reassuring in tone", "fr": "douce et rassurante dans le ton", "ar": "لطيفة في نبرتها"}},
}


def resp_lang(lang: str) -> str:
    """Response language: Tunisian Derja input is answered in Arabic (Derja output is on the roadmap)."""
    return {"tn": "ar"}.get(lang, lang if lang in ("en", "fr", "ar") else "fr")
