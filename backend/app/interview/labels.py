"""Display labels for concepts, body regions and frame fields (EN / FR / AR)."""
from __future__ import annotations

CONCEPTS: dict[str, tuple[str, str, str]] = {
    "chest_pain": ("Chest pain", "Douleur thoracique", "ألم في الصدر"),
    "chest_pain_crushing": ("Crushing / pressure-type chest pain", "Douleur thoracique en étau", "ألم صدري ضاغط"),
    "pain_radiating_arm_jaw": ("Pain spreading to arm, jaw, neck or back", "Douleur irradiant vers bras, mâchoire, cou ou dos", "ألم ينتشر إلى الذراع أو الفك أو الرقبة أو الظهر"),
    "diaphoresis": ("Sweating / cold sweat", "Sueurs / sueurs froides", "تعرق / عرق بارد"),
    "nausea_vomiting": ("Nausea or vomiting", "Nausées ou vomissements", "غثيان أو تقيؤ"),
    "dyspnea": ("Shortness of breath", "Essoufflement", "ضيق في التنفس"),
    "dyspnea_severe": ("Severe breathing difficulty", "Difficulté respiratoire sévère", "صعوبة شديدة في التنفس"),
    "cyanosis": ("Blue lips or face", "Lèvres ou visage bleutés", "ازرقاق الشفاه أو الوجه"),
    "palpitations": ("Palpitations", "Palpitations", "خفقان"),
    "face_droop": ("Facial droop", "Asymétrie du visage", "تدلي الوجه"),
    "unilateral_weakness": ("Weakness or numbness on one side", "Faiblesse ou engourdissement d'un côté", "ضعف أو خدر في جهة واحدة"),
    "speech_difficulty": ("Difficulty speaking", "Difficulté à parler", "صعوبة في الكلام"),
    "vision_loss_sudden": ("Sudden vision loss or double vision", "Perte de vue soudaine ou vision double", "فقدان مفاجئ للرؤية أو رؤية مزدوجة"),
    "neuro_deficit": ("New weakness, numbness, speech or vision problem", "Nouveau déficit (force, sensibilité, parole, vision)", "عجز عصبي جديد (قوة، إحساس، كلام، رؤية)"),
    "unconscious": ("Unresponsive", "Inconscience", "فقدان الوعي"),
    "syncope": ("Fainting / loss of consciousness", "Malaise / perte de connaissance", "إغماء"),
    "seizure": ("Seizure", "Convulsions", "تشنجات"),
    "confusion": ("Sudden confusion", "Confusion soudaine", "ارتباك مفاجئ"),
    "thunderclap_headache": ("Sudden severe headache", "Céphalée brutale et intense", "صداع مفاجئ وشديد"),
    "headache": ("Headache", "Mal de tête", "صداع"),
    "neck_stiffness": ("Stiff neck", "Raideur de nuque", "تيبس الرقبة"),
    "head_injury": ("Head injury", "Choc à la tête", "إصابة في الرأس"),
    "dizziness": ("Dizziness", "Vertiges", "دوخة"),
    "fever": ("Fever", "Fièvre", "حمى"),
    "petechial_rash": ("Non-fading rash", "Taches ne s'effaçant pas", "طفح لا يختفي بالضغط"),
    "throat_swelling": ("Swelling of throat, tongue, lips or face", "Gonflement gorge, langue, lèvres ou visage", "تورم الحلق أو اللسان أو الشفاه أو الوجه"),
    "allergic_reaction": ("Allergic reaction", "Réaction allergique", "رد فعل تحسسي"),
    "poisoning": ("Possible poisoning / overdose", "Intoxication / surdose possible", "تسمم / جرعة زائدة محتملة"),
    "severe_bleeding": ("Heavy bleeding", "Saignement abondant", "نزيف حاد"),
    "hematemesis": ("Vomiting blood", "Vomissement de sang", "تقيؤ دم"),
    "melena": ("Black or bloody stools", "Selles noires ou sanglantes", "براز أسود أو دموي"),
    "hemoptysis": ("Coughing up blood", "Crachats de sang", "سعال دموي"),
    "abdominal_pain": ("Abdominal pain", "Douleur abdominale", "ألم في البطن"),
    "abdominal_pain_severe": ("Severe abdominal pain", "Douleur abdominale intense", "ألم بطني شديد"),
    "rigid_abdomen": ("Hard / rigid abdomen", "Ventre dur", "بطن صلب"),
    "diarrhea": ("Diarrhoea", "Diarrhée", "إسهال"),
    "dehydration": ("Unable to keep fluids down / little urine", "Ne garde pas les liquides / urine peu", "عدم الاحتفاظ بالسوائل / قلة البول"),
    "pregnancy": ("Possible pregnancy", "Grossesse possible", "حمل محتمل"),
    "vaginal_bleeding": ("Vaginal bleeding", "Saignement vaginal", "نزيف مهبلي"),
    "urinary_pain": ("Pain or burning when urinating", "Brûlures urinaires", "حرقان عند التبول"),
    "bladder_bowel_loss": ("Loss of bladder/bowel control or saddle numbness", "Perte de contrôle sphinctérien ou anesthésie en selle", "فقدان التحكم في البول/البراز"),
    "back_pain": ("Back pain", "Mal de dos", "ألم في الظهر"),
    "cough": ("Cough", "Toux", "سعال"),
    "sore_throat": ("Sore throat", "Mal de gorge", "التهاب الحلق"),
    "rash": ("Rash", "Éruption cutanée", "طفح جلدي"),
    "fatigue": ("Fatigue", "Fatigue", "تعب"),
    "joint_pain": ("Joint pain", "Douleurs articulaires", "ألم في المفاصل"),
    "ear_pain": ("Ear pain", "Mal d'oreille", "ألم في الأذن"),
    "anxiety": ("Anxiety", "Anxiété", "قلق"),
    "low_mood": ("Low mood", "Humeur basse", "مزاج منخفض"),
    "suicidal_ideation": ("Thoughts of self-harm or suicide", "Idées suicidaires ou d'automutilation", "أفكار انتحارية أو إيذاء النفس"),
    "self_harm": ("Self-harm", "Automutilation", "إيذاء النفس"),
}

REGIONS: dict[str, tuple[str, str, str]] = {
    "head": ("Head", "Tête", "الرأس"), "face": ("Face", "Visage", "الوجه"), "eyes": ("Eyes", "Yeux", "العينان"),
    "ears": ("Ears", "Oreilles", "الأذنان"), "throat": ("Throat", "Gorge", "الحلق"), "neck": ("Neck", "Cou", "الرقبة"),
    "chest": ("Chest", "Poitrine", "الصدر"), "upper_abdomen": ("Upper abdomen", "Haut du ventre", "أعلى البطن"),
    "lower_abdomen": ("Lower abdomen", "Bas du ventre", "أسفل البطن"), "abdomen": ("Abdomen", "Ventre", "البطن"),
    "back": ("Back", "Dos", "الظهر"), "left_arm": ("Left arm", "Bras gauche", "الذراع اليسرى"),
    "right_arm": ("Right arm", "Bras droit", "الذراع اليمنى"), "arms": ("Arms", "Bras", "الذراعان"),
    "legs": ("Legs", "Jambes", "الساقان"), "skin": ("Skin", "Peau", "الجلد"), "pelvis_urinary": ("Bladder area", "Vessie", "المثانة"),
    "left_leg": ("Left leg", "Jambe gauche", "الساق اليسرى"), "right_leg": ("Right leg", "Jambe droite", "الساق اليمنى"),
    "pelvis": ("Pelvis", "Bassin", "الحوض"), "shoulders": ("Shoulders", "Épaules", "الكتفان"),
}

FIELDS: dict[str, tuple[str, str, str]] = {
    "duration": ("Duration", "Durée", "المدة"), "onset": ("Onset", "Début", "البداية"),
    "severity": ("Severity (0-10)", "Intensité (0-10)", "الشدة (0-10)"), "frequency": ("Pattern", "Rythme", "النمط"),
    "locations": ("Location", "Localisation", "المكان"), "aggravating": ("Made worse by", "Aggravé par", "يزداد سوءاً مع"),
    "relieving": ("Eased by", "Soulagé par", "يخف مع"), "associated_notes": ("Other symptoms (patient's words)", "Autres symptômes (mots du patient)", "أعراض أخرى (بكلمات المريض)"),
    "history": ("Medical history", "Antécédents", "السوابق المرضية"), "medications": ("Medications", "Médicaments", "الأدوية"),
    "allergies": ("Allergies", "Allergies", "الحساسية"), "temperature_c": ("Highest temperature (°C)", "Température max (°C)", "أعلى حرارة (°م)"),
}

VALUES: dict[str, tuple[str, str, str]] = {
    "sudden": ("Sudden", "Brutal", "مفاجئ"), "gradual": ("Gradual", "Progressif", "تدريجي"),
    "constant": ("Constant", "Permanent", "مستمر"), "intermittent": ("Comes and goes", "Intermittent", "متقطع"),
}

PROVENANCE: dict[str, tuple[str, str, str]] = {
    "patient_reported": ("Patient-reported", "Déclaré par le patient", "أبلغ عنه المريض"),
    "extracted": ("Extracted from conversation", "Extrait de la conversation", "مستخرج من المحادثة"),
    "model_hypothesis": ("AI hypothesis (not a diagnosis)", "Hypothèse IA (pas un diagnostic)", "فرضية ذكاء اصطناعي (ليست تشخيصاً)"),
    "unknown": ("Unknown", "Inconnu", "غير معروف"),
    "clinician_validated": ("Validated by a clinician", "Validé par un clinicien", "تم التحقق من قبل طبيب"),
}

_IDX = {"en": 0, "fr": 1, "ar": 2}


def lbl(table: dict[str, tuple[str, str, str]], key: str, lang: str) -> str:
    row = table.get(key)
    if not row:
        return key.replace("_", " ")
    return row[_IDX.get(lang, 0)]
