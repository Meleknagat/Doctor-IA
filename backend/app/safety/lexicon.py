"""Multilingual symptom lexicon: concept id -> regex phrases (EN, FR, AR, Tunisian Derja + Arabizi).

Patterns are normalised with the same function as the input (lower case, no Latin accents,
unified Arabic letters), so they may be written naturally. Use lowercase regex escapes only.

STATUS: development draft. Coverage must be expanded and reviewed by clinicians and native
speakers (Derja in particular) before any real-patient use. Add phrases, never remove them
without a clinical sign-off: false negatives are the dangerous failure mode.
"""
from __future__ import annotations

# A gap of up to N short words, for phrases like "pain in my chest".
G2 = r"(?:\s+\S+){0,2}\s+"
G3 = r"(?:\s+\S+){0,3}\s+"

LEXICON: dict[str, list[str]] = {
    # ───────────────────────────── cardio-respiratory ─────────────────────────────
    "chest_pain": [
        r"chest pains?", r"pain" + G3 + r"chest", r"chest (?:tightness|pressure|discomfort|hurts?|is hurting)",
        r"tight(?:ness)? (?:in (?:my|the) )?chest", r"pressure" + G2 + r"chest", r"my chest hurts",
        r"douleurs? (?:a la |dans la |de la )?poitrine", r"douleurs? thoraciques?", r"mal (?:a|dans) la poitrine",
        r"oppression thoracique", r"(?:serrement|poids|pression) (?:dans|sur) la poitrine", r"poitrine (?:serree|qui serre|me fait mal)",
        r"mal au thorax", r"douleur" + G3 + r"poitrine",
        r"الم (?:في|ب)\s?(?:ال)?صدر", r"وجع (?:في|ب)\s?(?:ال)?صدر", r"ضيق (?:في )?(?:ال)?صدر", r"صدري (?:يوجعني|يوجع|يؤلمني|توجع)",
        r"وجيعه (?:في|ف)\s?صدري", r"صدري ضايق", r"ضغط (?:على|في) صدري",
        r"wji3a f(?:i)? ?sadri", r"sadri (?:ywja3ni|yewja3|youja3|touja3|ywaja3ni|dayek)", r"waja3 f(?:i)? ?sadri",
    ],
    "chest_pain_crushing": [
        r"crushing", r"like an? (?:elephant|weight) on (?:my )?chest", r"heavy (?:feeling in|weight on) (?:my )?chest",
        r"ecrasement", r"comme un etau", r"en etau", r"serre comme", r"ecrase la poitrine",
        r"(?:ضغط|ثقل) (?:كبير |شديد )?(?:على|في) (?:ال)?صدر", r"كانه (?:حجر|حاجه ثقيله) على صدري",
    ],
    "pain_radiating_arm_jaw": [
        r"(?:radiat|spread|go|shoot|mov)\w*" + G3 + r"(?:arm|jaw|shoulder|back|neck)", r"(?:left )?arm (?:pain|hurts|is numb)",
        r"jaw pain", r"(?:irradie|descend|monte|file|part)\w*" + G3 + r"(?:bras|machoire|epaule|cou|dos)",
        r"mal (?:au|dans le) bras gauche", r"douleur (?:au|dans le) bras", r"douleur (?:a la|dans la) machoire",
        r"ينتشر" + G3 + r"(?:الذراع|ذراع|اليد|الفك|الكتف)", r"(?:الم|وجع) (?:في )?(?:ذراعي|ذراع|يدي) (?:ال)?(?:يسار|يسري|اليسار)",
        r"(?:يوجعني|توجعني|يوجع) (?:ذراعي|يدي|حنكي|فكي)", r"(?:yedi|dra3i|7anki) (?:touja3|ywja3)",
    ],
    "diaphoresis": [
        r"(?:cold )?sweat(?:s|ing|y)?", r"clammy", r"drenched",
        r"sueurs?(?: froides)?", r"(?:je )?transpire", r"en sueur", r"transpiration", r"moite",
        r"عرق(?: بارد)?", r"تعرق", r"نعرق", r"عرقان", r"na3req", r"3ar9an", r"3arkan",
    ],
    "nausea_vomiting": [
        r"nause(?:a|ous|ated)", r"vomit(?:ing|ed)?", r"throw(?:ing)? up", r"threw up", r"feel(?:ing)? sick",
        r"nausee?s?", r"vomi(?:r|s|t|ssements?)?", r"envie de vomir", r"mal au coeur",
        r"غثيان", r"تقيؤ", r"قيء", r"استفراغ", r"نتقيا", r"نرجع", r"قلبي (?:يلوج|مقلوب)", r"(?:n)?tkayya", r"9alb(?:i)? (?:yloj|ma9loub)",
    ],
    "dyspnea": [
        r"short(?:ness)? of breath", r"breathless", r"(?:hard|difficult|trouble|difficulty) (?:to )?breath(?:e|ing)",
        r"out of breath", r"winded", r"wheez(?:e|ing)",
        r"essouffl(?:e|ement)", r"souffle court", r"(?:du mal|difficulte?s?) a respirer", r"respir(?:e|ation) difficile",
        r"manque d'air", r"j'ai du mal a respirer",
        r"ضيق (?:في )?(?:ال)?تنفس", r"ضيق نفس", r"صعوبه (?:في )?(?:ال)?تنفس", r"نفسي (?:ضايق|قصير)", r"نهجان", r"نلهث",
        r"nafsi (?:dayek|9sir)", r"nahjan", r"diq (?:fi )?(?:el )?tanaffos",
    ],
    "dyspnea_severe": [
        r"can(?:not|'t|t) (?:catch my )?breathe?", r"unable to breathe", r"struggling to breathe", r"gasping",
        r"choking", r"severe(?:ly)? (?:short(?:ness)? of breath|breathless)", r"can(?:'t|not) speak in full sentences",
        r"(?:je )?(?:n'arrive|narrive|n'arrive) (?:pas|plus) a respirer", r"(?:je )?(?:ne )?peux (?:pas|plus) respirer", r"j'etouffe",
        r"etouff(?:e|ement)", r"detresse respiratoire", r"suffo(?:que|cation)",
        r"لا (?:استطيع|اقدر) (?:ان )?(?:اتنفس|التنفس)", r"اختناق", r"مخنوق", r"ما نجمش نتنفس", r"مانجمش نتنفس",
        r"نفسي مقطوع", r"صعوبه (?:شديده|كبيره) (?:في )?(?:ال)?تنفس", r"ما ?ن?قدرش نتنفس",
        r"ma ?n(?:a|e)jj?a?mch? (?:n)?(?:e|i)tn?aff?e?s", r"manajamch netnafes", r"nafsi m(?:9|k|q)ata3", r"ma(?:n)? ?n(?:9|k)darch netnafes",
    ],
    "cyanosis": [
        r"(?:lips|face|fingers?) (?:are |is )?(?:turning |turned |going |gone )?blue", r"blue lips", r"cyanos(?:e|is)",
        r"levres? (?:bleues?|violettes?)", r"(?:devient|devenu|est) bleu",
        r"شفاه(?:ه|ي)? (?:زرقاء|زرق)", r"ازرقاق", r"زرقان", r"شلاغمي زرق",
    ],
    "palpitations": [
        r"palpitations?", r"heart (?:is )?(?:racing|pounding|fluttering|beating fast)", r"racing heart",
        r"coeur (?:qui )?(?:bat|s'emballe|cogne)", r"tachycardie",
        r"خفقان", r"قلبي (?:يدق|يخبط|يضرب) (?:بسرعه|برشا)", r"9albi (?:ydo9|yokhbot|ykhabet)",
    ],
    # ───────────────────────────── neurological ─────────────────────────────
    "face_droop": [
        r"face (?:is )?(?:droop|drooping|dropped|numb on one side)", r"droop(?:ing|y)? (?:face|mouth|smile)",
        r"one side of (?:my|his|her|the) face", r"(?:mouth|smile) (?:is )?(?:crooked|uneven|lopsided)",
        r"visage (?:paralyse|asymetrique|deforme|tombant)", r"bouche (?:de travers|tordue|deviee|tombante)",
        r"(?:un|d'un) cote du visage", r"deformation du visage", r"paralysie faciale",
        r"(?:تدلي|ارتخاء|شلل) (?:في )?(?:ال)?وجه", r"وجه(?:ي|ه|ها)? (?:معوج|مايل|طايح)", r"فم(?:ي|ه|ها)? (?:معوج|مايل)",
        r"wejh(?:i|ou|ha)? (?:m3awej|mayel)", r"foum(?:i|ou|ha)? (?:m3awej|mayel)",
    ],
    "unilateral_weakness": [
        r"(?:weak(?:ness)?|numb(?:ness)?|paralys\w*) (?:on|in|of) (?:one|the (?:left|right)) (?:side|arm|leg)",
        r"(?:can'?t|cannot|unable to) (?:move|lift|feel) (?:my |his |her )?(?:left |right )?(?:arm|leg|hand)",
        r"(?:arm|leg) (?:is |went |feels )?(?:weak|numb|dead|limp)", r"one side (?:is |feels )?(?:weak|numb)",
        r"faiblesse (?:d'un|du) cote", r"(?:bras|jambe) (?:faible|engourdi|paralyse|lourd)", r"paralysie",
        r"(?:ne )?(?:peux|arrive) (?:pas|plus) (?:a )?(?:bouger|lever) (?:mon|le|ma|la) (?:bras|jambe|main)",
        r"engourdissement (?:d'un|du) cote", r"hemiplegie",
        r"ضعف (?:في )?(?:جهه|جانب|الجانب|الجهه)", r"شلل", r"خدر (?:في )?(?:جهه|جانب)", r"ما نجمش نحرك (?:يدي|ساقي|رجلي)",
        r"(?:يدي|ساقي|رجلي) (?:ماتت|مخدره|ثقيله)", r"ma ?n(?:a|e)jjamch n7arek (?:yedi|sa9i|rjli)",
    ],
    "speech_difficulty": [
        r"slurr(?:ed|ing) (?:speech|words)", r"(?:trouble|difficulty|can'?t|cannot) (?:speak(?:ing)?|talk(?:ing)?|find(?:ing)? words)",
        r"speech (?:is )?(?:slurred|garbled|strange)", r"words (?:come out )?(?:wrong|jumbled)",
        r"(?:du mal|difficulte?s?) a parler", r"(?:ne )?(?:peux|arrive) (?:pas|plus) (?:a )?parler", r"parole (?:confuse|bizarre|difficile)",
        r"bafouill\w*", r"mots qui ne sortent pas", r"aphasie",
        r"صعوبه (?:في )?(?:ال)?(?:كلام|نطق)", r"(?:لساني|لسانه|كلامي|كلامه) (?:ثقيل|متلخبط)", r"ما نجمش نتكلم",
        r"lsani t(?:9|k)il", r"ma ?n(?:a|e)jjamch netkallem",
    ],
    "vision_loss_sudden": [
        r"(?:sudden(?:ly)? )?(?:loss of|lost (?:my )?) (?:vision|sight)", r"(?:can'?t|cannot) see (?:out of|from)", r"went blind",
        r"double vision", r"perte (?:brutale )?de (?:la )?vue", r"(?:je )?(?:ne )?vois plus", r"vision double",
        r"فقدان (?:ال)?(?:بصر|رؤيه)", r"ما عادش نشوف", r"نشوف زوز",
    ],
    "unconscious": [
        r"unconscious", r"unresponsive", r"(?:won'?t|will not|doesn'?t|does not|isn'?t) (?:wake up|respond(?:ing)?)", r"not breathing",
        r"inconscient(?:e)?", r"ne (?:se )?reveille pas", r"ne repond plus", r"ne respire plus",
        r"فاقد (?:لل)?وعي", r"غايب على الدنيا", r"ما يفيقش", r"ما يتنفسش", r"ma yfi9ch", r"ghayeb 3al dénya",
    ],
    "syncope": [
        r"(?:passed|blacked) out", r"faint(?:ed|ing)?", r"lost consciousness", r"loss of consciousness", r"collapsed",
        r"(?:je )?(?:me )?suis evanoui(?:e)?", r"evanoui(?:e|ssement)?", r"perte de connaissance", r"malaise", r"syncope",
        r"(?:اغمي|اغماء) (?:علي|عليه|عليها)?", r"اغماء", r"فقدان (?:ال)?وعي", r"فقدت (?:ال)?وعي", r"طحت (?:و)?غبت", r"غاب عليا", r"ghab 3liya", r"t(?:o|a)7t",
    ],
    "seizure": [
        r"seizures?", r"convuls(?:ion|ions|ing)", r"(?:having|had|has) a fit",r"shaking uncontrollabl\w*",
        r"crises? (?:convulsives?|d'epilepsie)", r"convulsions?", r"(?:il|elle) convulse",
        r"تشنج(?:ات)?", r"نوبه صرع", r"صرع", r"تشنجات",
    ],
    "confusion": [
        r"sudden(?:ly)? confus\w*", r"(?:very|acutely|really) confused", r"disoriented", r"not making sense",
        r"doesn'?t know where (?:he|she|i) (?:is|am)", r"doesn'?t recogni[sz]e",
        r"confusion (?:soudaine|brutale)", r"(?:soudainement|brutalement|subitement|tres) confus\w*", r"desoriente(?:e)?",
        r"ne sait plus ou (?:il|elle|je)", r"ne (?:me|nous) reconnait (?:plus|pas)", r"incoherent",
        r"(?:ارتباك|تشوش) (?:ذهني|مفاجئ)", r"ما يعرفش وين هو", r"ما عادش يعرف حد", r"متلخبط فجاه",
    ],
    "thunderclap_headache": [
        r"worst headache (?:of|in) my life", r"(?:sudden|thunderclap|explosive) (?:severe )?headache", r"headache came on (?:suddenly|all of a sudden)",
        r"pire mal de tete de ma vie", r"(?:cephalee|mal de tete) (?:brutale?|soudaine?|en coup de tonnerre|explosive?)",
        r"(?:mal de tete|cephalee) (?:violente?|intense) (?:et )?(?:brutale?|soudaine?)",
        r"اسوا صداع", r"صداع (?:مفاجئ|فجائي) (?:و)?(?:شديد|قوي)?", r"صداع (?:شديد|قوي) (?:و)?(?:مفاجئ|فجائي|فجاه)",
    ],
    "headache": [
        r"head ?aches?", r"migraines?", r"my head hurts", r"pain in (?:my )?head",
        r"mal (?:a|de) (?:la )?tete", r"maux de tete", r"cephalees?", r"migraines?",
        r"صداع", r"(?:الم|وجع) (?:في )?(?:ال)?راس", r"راسي (?:يوجع|يوجعني|توجع|يضرب)", r"شقيقه", r"rasi (?:ywja3ni|yewja3|youja3|ydor)", r"soda3",
    ],
    "neck_stiffness": [
        r"stiff neck", r"neck (?:is )?stiff", r"can'?t (?:bend|move) my neck",
        r"nuque raide", r"raideur (?:de la |dans la )?nuque", r"cou raide",
        r"تيبس (?:في )?(?:ال)?رقبه", r"رقبه (?:متيبسه|متصلبه)", r"رقبتي (?:متصلبه|ما تتحركش|جامده)", r"ra9bti (?:jamda|m9ayda)",
    ],
    "head_injury": [
        r"hit (?:my|his|her) head", r"head (?:injury|trauma)", r"fell on (?:my|his|her) head", r"concussion",
        r"(?:choc|coup|traumatisme) (?:a|sur) la tete", r"traumatisme cranien", r"tombe sur la tete",
        r"ضربه (?:في|على) (?:ال)?راس", r"طاح على راسه", r"t(?:a|o)7 3la rasou",
    ],
    "dizziness": [
        r"dizz(?:y|iness)", r"lightheaded", r"vertigo", r"room (?:is )?spinning",
        r"vertiges?", r"etourdissements?", r"tete qui tourne",
        r"دوخه", r"دوار", r"راسي يدور", r"dokh(?:a|et)", r"rasi ydour",
    ],
    # ───────────────────────────── infection / general ─────────────────────────────
    "fever": [
        r"fever(?:ish)?", r"high temperature", r"temperature of", r"chills",
        r"fievre", r"(?:de la )?temperature", r"frissons", r"fiebre",
        r"حمى", r"حراره", r"سخانه", r"سخون", r"skhana", r"s5ana", r"s5oun", r"skhoun",
    ],
    "petechial_rash": [
        r"rash (?:that )?(?:does(?:n'?t| not) fade|won'?t fade) (?:under|when pressed)", r"purple (?:spots|rash|blotches)", r"petechi\w*",
        r"non-?blanching rash", r"taches (?:violettes|pourpres|rouges qui ne s'effacent pas)", r"purpura",
        r"طفح (?:جلدي )?(?:لا يختفي|ما يمشيش)", r"بقع (?:بنفسجيه|حمراء ما تمشيش)",
    ],
    "throat_swelling": [
        r"(?:throat|tongue|lips?|face) (?:is |are )?(?:swell(?:ing|ed)?|swollen|closing)", r"swollen (?:throat|tongue|lips?|face)",
        r"(?:throat|airway) (?:is )?closing", r"anaphyla\w*",
        r"gonflement (?:de la |des )?(?:gorge|langue|levres?|visage)", r"(?:gorge|langue|levres?|visage) (?:gonfle(?:e|s)?|enfle(?:e|s)?)",
        r"oedeme de quincke", r"gorge qui se (?:ferme|serre)", r"choc anaphylactique",
        r"تورم (?:في )?(?:ال)?(?:حلق|لسان|شفايف|شفاه|وجه)", r"(?:حلقي|لساني|شفايفي|وجهي) (?:منفوخ|تنفخ|متورم)", r"(?:7al9i|lsani|chfayfi|wejhi) (?:mnafekh|tnaffakh)",
    ],
    "allergic_reaction": [
        r"allergic reaction", r"hives", r"urticaria", r"allergy attack",
        r"reaction allergique", r"urticaire", r"crise d'allergie",
        r"حساسيه (?:قويه|شديده)?", r"شري", r"ردة فعل تحسسيه", r"7assasiya",
    ],
    "poisoning": [
        r"overdose", r"took too many (?:pills|tablets)", r"swallowed (?:bleach|poison|chemicals?|pills)", r"poison(?:ed|ing)",
        r"surdose", r"intoxication", r"(?:avale|pris) (?:trop de|des|une boite de) (?:medicaments|comprimes|cachets)", r"empoisonn\w*",
        r"تسمم", r"جرعه زائده", r"شرب (?:دواء|جافيل|سم)", r"بلع (?:دواء|حبوب|سم)",
    ],
    # ───────────────────────────── bleeding / GI ─────────────────────────────
    "severe_bleeding": [
        r"bleeding (?:heavily|a lot|badly|profusely)", r"(?:won'?t|will not|doesn'?t|does not|can'?t) stop bleeding", r"heavy bleeding",
        r"lots of blood", r"hemorrhag\w*", r"haemorrhag\w*", r"blood everywhere",
        r"saigne (?:beaucoup|abondamment|enormement)", r"hemorragie", r"saignement (?:abondant|important|qui ne s'arrete pas)",
        r"(?:ne )?s'arrete pas de saigner", r"beaucoup de sang",
        r"نزيف (?:حاد|قوي|كبير)?", r"دم برشا", r"الدم ما (?:حبش|يحبش) يوقف", r"dam barcha", r"demm? barcha",
    ],
    "hematemesis": [
        r"(?:vomit(?:ing|ed)?|throw(?:ing)? up|threw up) blood", r"blood in (?:my )?vomit",
        r"vomi(?:r|s|t|ssements?)? (?:du |de )?sang", r"hematemese",
        r"(?:تقيؤ|استفراغ|قيء) (?:ال)?دم", r"نرجع (?:في )?(?:ال)?دم",
    ],
    "melena": [
        r"black (?:tarry )?(?:stools?|poop)", r"blood in (?:my )?(?:stool|poop)", r"rectal bleeding",
        r"selles? noires?", r"sang dans les selles", r"melena", r"rectorragie",
        r"براز اسود", r"دم في (?:ال)?براز", r"نزيف (?:من )?(?:ال)?شرج",
    ],
    "hemoptysis": [r"cough(?:ing)? (?:up )?blood", r"crach(?:e|er|ats?) (?:du |de )?sang", r"hemoptysie", r"(?:كحه|سعال) (?:مع|بال)?\s?دم"],
    "abdominal_pain": [
        r"(?:stomach|belly|abdominal|tummy) (?:pain|ache|cramps?)", r"stomach ?ache", r"pain" + G3 + r"(?:stomach|belly|abdomen|tummy)",
        r"(?:my )?(?:stomach|belly|tummy) hurts",
        r"mal (?:au|de) ventre", r"douleurs? (?:abdominales?|au ventre|a l'estomac)", r"mal a l'estomac", r"crampes? (?:abdominales?|d'estomac)",
        r"(?:الم|وجع) (?:في )?(?:ال)?(?:بطن|معده)", r"كرشي (?:توجع|يوجع|توجعني)", r"مغص", r"وجيعه في كرشي",
        r"kerch?i (?:touja3|tewja3|ywja3)", r"wji3a f(?:i)? ?kerch?i",
    ],
    "abdominal_pain_severe": [
        r"(?:severe|excruciating|unbearable|worst) (?:stomach|abdominal|belly) pain", r"(?:stomach|abdominal|belly) pain (?:is )?(?:severe|unbearable|excruciating)",
        r"douleur (?:abdominale|au ventre) (?:intense|violente|insupportable|atroce)", r"(?:violente|intense|atroce) douleur (?:au ventre|abdominale)",
        r"(?:الم|وجع) (?:شديد|قوي) (?:في )?(?:ال)?(?:بطن|معده)", r"كرشي (?:توجع|توجعني) برشا برشا",
    ],
    "rigid_abdomen": [r"(?:stomach|abdomen|belly) (?:is )?(?:rigid|hard as a board)", r"ventre (?:dur|de bois|rigide)", r"بطن(?:ي)? (?:صلب|قاسي)", r"كرشي (?:قاسحه|صلبه)"],
    "diarrhea": [r"diarrh(?:o)?ea", r"loose stools?", r"diarrhee", r"selles liquides", r"اسهال", r"كرشي (?:تجري|ماشيه)", r"kerch?i tejri"],
    "dehydration": [
        r"(?:not|haven'?t been) (?:able to )?(?:drink|keep (?:anything|fluids) down)", r"no urine", r"not peeing",
        r"(?:ne )?(?:peut|peux|arrive) (?:pas|plus) (?:a )?boire", r"n'urine plus", r"deshydrat\w*",
        r"جفاف", r"ما يشربش", r"ما نجمش نشرب",
    ],
    # ───────────────────────────── obstetric / urinary / back ─────────────────────────────
    "pregnancy": [r"pregnan(?:t|cy)", r"enceinte", r"grossesse", r"حامل", r"حمل", r"7amla", r"hamla"],
    "vaginal_bleeding": [
        r"vaginal bleeding", r"bleeding (?:from (?:the|my) )?vagina", r"pertes de sang", r"saignements? vaginaux?", r"metrorragie",
        r"نزيف (?:مهبلي|من المهبل)",
    ],
    "urinary_pain": [
        r"(?:burning|pain|hurts) (?:when|while) (?:i )?(?:pee|urinat\w*)", r"painful urination", r"dysuria",
        r"brulures? (?:en|quand j') urin\w*", r"mal en urinant", r"brule quand je fais pipi",
        r"حرقان (?:في|عند) (?:ال)?(?:بول|تبول)", r"(?:الم|وجع) (?:عند|وقت) (?:ال)?تبول", r"تحرقني وقت نبول",
    ],
    "bladder_bowel_loss": [
        r"(?:can'?t|cannot|unable to) control (?:my )?(?:bladder|bowels?)", r"(?:lost|loss of) (?:bladder|bowel) control",
        r"numb(?:ness)? (?:between|around) (?:my )?(?:legs|groin|buttocks)", r"saddle (?:numbness|anaesthesia|anesthesia)",
        r"(?:perte|fuites?) (?:d'urine|urinaires?) (?:soudaine|nouvelle)?", r"(?:ne )?(?:controle|retiens) (?:plus|pas) (?:mes urines|ma vessie)",
        r"anesthesie en selle", r"engourdissement (?:entre les jambes|du perinee)",
        r"ما نجمش نتحكم في (?:ال)?بول", r"فقدان (?:ال)?(?:تحكم|سيطره) (?:في|على) (?:ال)?(?:بول|مثانه)",
    ],
    "back_pain": [
        r"back ?(?:pain|ache)", r"(?:my )?(?:lower )?back hurts", r"mal (?:au|de) dos", r"douleurs? (?:au|du) dos", r"lombalgie", r"sciatique",
        r"(?:الم|وجع) (?:في )?(?:ال)?ظهر", r"ظهري (?:يوجعني|يوجع)", r"dhahri (?:ywja3ni|yewja3)", r"dahri",
    ],
    # ───────────────────────────── respiratory / ENT / skin / general ─────────────────────────────
    "cough": [r"cough(?:ing)?", r"\btoux\b", r"(?:je )?tousse", r"كحه", r"سعال", r"نكح", r"ka77a", r"kou7a", r"nko7"],
    "sore_throat": [r"sore throat", r"throat (?:hurts|pain)", r"mal (?:a|de) (?:la )?gorge", r"angine", r"(?:الم|وجع) (?:في )?(?:ال)?حلق", r"حلقي يوجعني", r"7al9i"],
    "rash": [r"\brash\b", r"spots on (?:my )?skin", r"itchy skin", r"eruption (?:cutanee)?", r"boutons", r"plaques rouges", r"طفح(?: جلدي)?", r"حبوب في (?:ال)?جلد", r"حكه"],
    "fatigue": [r"tired(?:ness)?", r"fatigue(?:d)?", r"exhaust(?:ed|ion)", r"no energy", r"epuise(?:e)?", r"creve", r"تعب", r"ارهاق", r"فشلان", r"ta3ban", r"fachlen"],
    "joint_pain": [r"joint pain", r"(?:knee|hip|shoulder|wrist|ankle) (?:pain|hurts)", r"douleurs? articulaires?", r"mal (?:au|aux) (?:genou|hanche|epaule|poignet|cheville)", r"(?:الم|وجع) (?:في )?(?:ال)?(?:مفاصل|ركبه)"],
    "ear_pain": [r"ear ?(?:ache|pain)", r"(?:my )?ear hurts", r"mal (?:a l'|aux )oreilles?", r"otite", r"(?:الم|وجع) (?:في )?(?:ال)?اذن", r"وذني توجعني"],
    "anxiety": [r"anxi(?:ous|ety)", r"panic attacks?", r"stressed", r"angoiss\w*", r"anxi(?:eux|ete)", r"crise de panique", r"قلق", r"خوف", r"نوبه هلع", r"mkala9", r"stress"],
    "low_mood": [r"depress(?:ed|ion)", r"hopeless", r"feel(?:ing)? (?:very )?(?:down|low|empty)", r"deprim(?:e|ee)", r"depression", r"sans espoir", r"اكتئاب", r"حزين", r"مكتئب", r"قلقان برشا", r"ma9hour"],
    # ───────────────────────────── mental health crisis ─────────────────────────────
    "suicidal_ideation": [
        r"(?:want|wanna|going|plan(?:ning)?) to (?:die|kill myself|end (?:it|my life))", r"kill myself", r"suicid\w*", r"end my life",
        r"(?:don'?t|do not) want to (?:live|be alive)", r"better off dead", r"no reason to live",
        r"envie de mourir", r"(?:me )?suicider", r"suicide", r"en finir", r"mettre fin a mes jours", r"(?:veux|veut) mourir", r"me tuer",
        r"plus envie de vivre",
        r"(?:اريد|بدي|نحب|نحبش) (?:ان )?(?:اموت|نموت)", r"انتحار", r"انتحر", r"(?:اقتل|نقتل) (?:نفسي|روحي)", r"ننتحر", r"ما عادش نحب نعيش",
        r"nheb nmout", r"n(?:o|e)9tel rou7i", r"nantaher", r"ma3adech nheb n3ich",
    ],
    "self_harm": [r"self[- ]?harm", r"cut(?:ting)? myself", r"hurt(?:ing)? myself", r"me (?:couper|scarifier|faire du mal)", r"automutilation", r"ايذاء (?:ال)?نفس", r"نجرح (?:في )?روحي", r"نضر روحي"],
}

# Concepts treated as body-location hints for the body map and the frame.
BODY_REGIONS: dict[str, list[str]] = {
    "head": [r"head", r"tete", r"راس", r"ras(?:i)?\b"],
    "face": [r"face", r"visage", r"وجه", r"wejh"],
    "eyes": [r"eyes?", r"yeux", r"oeil", r"عين(?:ي|يا)?", r"3in(?:i|iya)"],
    "ears": [r"ears?", r"oreilles?", r"اذن", r"وذن(?:ي)?", r"oudhni"],
    "throat": [r"throat", r"gorge", r"حلق", r"7al9"],
    "neck": [r"neck", r"cou", r"nuque", r"رقبه", r"ra9ba"],
    "chest": [r"chest", r"poitrine", r"thorax", r"صدر", r"sadr(?:i)?"],
    "upper_abdomen": [r"upper (?:stomach|abdomen|belly)", r"stomach", r"estomac", r"epigastr\w*", r"haut du ventre", r"معده", r"m3ida"],
    "lower_abdomen": [r"lower (?:stomach|abdomen|belly)", r"bas (?:du )?ventre", r"pelvi\w*", r"اسفل (?:ال)?بطن", r"تحت كرشي"],
    "abdomen": [r"abdom\w*", r"belly", r"tummy", r"ventre", r"بطن", r"كرش", r"kerch?i?"],
    "back": [r"(?:lower |upper )?back", r"dos", r"lombaires?", r"ظهر", r"dhahr", r"dahr"],
    "left_arm": [r"left arm", r"bras gauche", r"(?:ذراع|يد)(?:ي)? (?:ال)?(?:يسار|يسري)"],
    "right_arm": [r"right arm", r"bras droit", r"(?:ذراع|يد)(?:ي)? (?:ال)?(?:يمين|يمني)"],
    "arms": [r"arms?", r"bras", r"ذراع", r"يدي", r"yedi"],
    "legs": [r"legs?", r"jambes?", r"(?:ساق|رجل)(?:ي|يا)?", r"knees?", r"genoux?", r"ركبه"],
    "skin": [r"skin", r"peau", r"جلد"],
    "pelvis_urinary": [r"bladder", r"vessie", r"مثانه"],
}
