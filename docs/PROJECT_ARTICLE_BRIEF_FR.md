# MEDVERSE — dossier de référence pour rédiger un article

**Langue :** français  
**Mise à jour :** 10 décembre 2026  
**Public visé :** journaliste, rédacteur, agent IA ou partenaire préparant un article sur MEDVERSE.  
**Statut du produit :** prototype logiciel à données synthétiques; ni dispositif médical certifié, ni service clinique en production.

> **Consigne éditoriale importante :** distinguer les fonctionnalités présentes dans le dépôt, celles qui ont été testées, et les idées de feuille de route. Ne pas présenter une perspective comme une fonctionnalité livrée. MEDVERSE ne pose pas de diagnostic, ne prescrit pas et ne remplace pas un professionnel de santé.

## 1. Résumé du projet

MEDVERSE est un prototype de compagnon numérique de santé qui aide une personne à décrire ses symptômes, à organiser des informations de santé et à préparer un échange avec un professionnel. Il associe un entretien structuré multilingue, des règles de sécurité déterministes, des dossiers contrôlés par la personne, des parcours texte et voix, ainsi qu’une expérience visuelle avec avatar et atlas anatomique 3D.

La proposition centrale n’est pas de remplacer la décision clinique par une intelligence artificielle. Le prototype cherche plutôt à structurer les informations rapportées, à rendre leur provenance visible, à signaler certains signes d’alerte suivant des règles explicites et à laisser la personne contrôler les éventuels partages.

**Formulation courte suggérée :**  
*MEDVERSE est un prototype de compagnon de santé numérique qui structure les symptômes et les informations du patient pour faciliter la préparation d’un échange avec un professionnel, tout en gardant les alertes de sécurité indépendantes du modèle de langage.*

## 2. À qui le produit s’adresse

- **Personne/patient :** décrire un problème, gérer ses informations et préparer une consultation.
- **Proche ou responsable de profil familial :** tenir un profil dépendant avec une attestation de consentement du représentant; les règles applicables aux mineurs restent à valider.
- **Professionnel candidat :** demander un accès, en attendant une revue administrative interne.
- **Clinicien approuvé en interne :** relire un rapport explicitement partagé ou consulter le résumé minimal auquel la personne a donné son accord.
- **Pharmacie candidate et membre pharmacie :** demander une organisation, puis gérer un inventaire manuel limité à une organisation approuvée en interne.
- **Administrateur :** gérer certains comptes, examens internes et demandes d’organisation.

Les statuts « approuvé » décrits ici correspondent à des décisions administratives internes du prototype. Ils ne constituent pas une vérification externe d’identité, de diplôme, de licence professionnelle ou d’entité juridique.

## 3. Fonctionnalités présentes dans le prototype

### Expérience patient

- Création de compte et connexion avec contrôle d’accès par rôle.
- Consentement principal versionné; consentements voix, reconnaissance vocale du navigateur et partage facultatifs, laissés au choix de la personne.
- Profils individuels et familiaux, avec données personnelles de santé séparées par propriétaire.
- Tableau de bord synthétisant certains rendez-vous, médicaments, résultats, observations et consultations.
- Questionnaires et entretien de symptômes adaptatif, par texte ou par tours vocaux; interface en français, anglais et arabe, avec mise en page RTL.
- Carte corporelle 2D accessible et vue anatomique 3D avec rotations et filtres de couches (ensemble, muscles, squelette, organes). La sélection d’une zone peut amorcer une consultation ciblée.
- Atlas dérivé de 600 maillages BodyParts3D 4.0 : peau, muscles, os et organes principaux. Chargement 3D à la demande; carte 2D conservée comme alternative. L’atlas sert au repérage éducatif et n’a pas été validé cliniquement.
- Rapport de consultation à l’état de brouillon, export PDF, partage explicite et révocable avec un clinicien, historique de revue.
- Téléversement et suppression de documents, extraction de texte PDF et extraction de certains résultats de laboratoire à partir de règles de motifs.
- Médicaments, prises consignées, rendez-vous personnels, journal, chronologie, notifications et observations/aperçus explicables.
- Export JSON des données et parcours de demande de suppression de compte.
- Messagerie textuelle patient-clinicien limitée à une relation active autorisée par le patient; révocation de l’accès du clinicien.

### Consultation, sécurité et contenu

- Entretien structuré qui recueille les réponses dans un cadre clinique et conserve la provenance des informations.
- Moteur déterministe de signes d’alerte exécuté indépendamment du LLM. Une escalade d’urgence interrompt la consultation et affiche une interface de sécurité avec ressources locales.
- Les règles et seuils constituent un protocole de travail **non validé cliniquement**; leur présence ne prouve pas une performance de triage.
- Base de connaissances limitée à des résumés MedlinePlus attribués. Le corpus intégré est principalement en anglais; ce n’est pas une encyclopédie médicale exhaustive.
- Les modèles de langage sont optionnels. Le mode sans LLM reste disponible; le texte généré ne doit pas annuler un signalement du moteur déterministe.

### Voix et personnages numériques

- Capture microphone dans le navigateur, détection d’activité vocale et transcription par tours.
- Moteur Whisper ONNX exécuté côté serveur; reconnaissance vocale du navigateur disponible en option avec consentement séparé.
- Synthèse vocale du navigateur et adaptateurs facultatifs vers des moteurs TTS externes au processus.
- Trois personnages fictifs (Nour, Adam, Lina), avatar 3D, animations et synchronisation labiale approximative.
- Ce n’est pas un appel vidéo en duplex intégral : la conversation vocale reste organisée par tours. La qualité des voix, langues, appareils et environnements réels n’est pas entièrement évaluée.

### Espaces professionnels, pharmacie et administration

- **Clinicien :** candidature et revue interne; partage de rapports par le patient; revue, correction, acceptation ou rejet de certains rapports; accès éventuel à un résumé minimal sur consentement actif. Pas de dossier patient longitudinal général.
- **Relation de soins :** demande/initiation patient, acceptation ou refus par le clinicien approuvé en interne, résumé de profil limité et révocation. Les profils dépendants ne sont pas inclus dans ce partage.
- **Pharmacie :** articles d’inventaire saisis manuellement, seuils et péremptions, ajustements et historique de mouvements, dans une organisation pharmacie approuvée en interne. Pas de vérification du stock en temps réel.
- **Organisations :** demande de clinique ou pharmacie et échange textuel chiffré pendant l’examen administratif d’une demande d’information. Ce mécanisme n’est pas une vérification externe.
- **Administration :** gestion de certains rôles/statuts, revue interne de candidats/organisations, accès à des métadonnées et audit.

## 4. Architecture technique

| Couche | Technologie / rôle |
|---|---|
| Interface web | Next.js App Router, React, TypeScript, Tailwind CSS |
| Visualisation 3D | Three.js, React Three Fiber, Drei; scènes d’avatar et atlas corporel |
| API | FastAPI en monolithe modulaire, Pydantic et SQLAlchemy |
| Données locales | SQLite en développement; PostgreSQL/pgvector prévu/configuré pour certaines exécutions, mais non qualifié pour la production |
| Authentification | Cookie de session HTTP-only et contrôles d’accès par rôle côté serveur |
| IA de langage | Abstraction backend avec fournisseur `none`, Ollama, API compatible OpenAI, Gemini et adaptateur MedGemma optionnel |
| Reconnaissance vocale | Whisper ONNX local ou fournisseur navigateur optionnel |
| Recherche documentaire | RAG hybride et corpus attribué limité |
| Sécurité des données | Consentements, chiffrement de champs/fichiers, journalisation de métadonnées, limites d’accès et mécanismes de suppression |

Le navigateur appelle l’API par le proxy same-origin `/api`. Les secrets et les clés de fournisseurs doivent rester dans l’environnement backend, jamais dans le client web.

## 5. Comment fonctionne une consultation

1. La personne accepte le consentement requis et choisit un profil.
2. Elle transmet un texte, une transcription vocale, une réponse de questionnaire ou des zones corporelles sélectionnées.
3. Le backend normalise le texte et vérifie les signes d’alerte à l’aide du moteur déterministe.
4. Les informations sont extraites et ajoutées au cadre structuré avec une indication de provenance.
5. Le moteur de sécurité réévalue le cadre après le tour; il conserve la priorité sur la génération du langage.
6. Un planificateur choisit la prochaine question. Un LLM configuré peut aider à extraire ou reformuler du texte, selon le chemin d’exécution existant.
7. La personne peut terminer l’entretien et créer un rapport brouillon, qu’elle peut choisir de partager.
8. Un clinicien ayant l’accès requis peut relire le rapport; la revue humaine reste distincte de la génération automatique.

## 6. IA actuellement présente : ne pas confondre les modèles

- **Groq :** peut être raccordé via l’adaptateur compatible OpenAI. Il s’agit d’un fournisseur distant, pas d’une exécution locale de MedGemma.
- **Ollama / API compatible OpenAI / Gemini :** interfaces optionnelles du backend; disponibilité réelle dépend de la configuration et du service ciblé.
- **MedGemma :** le code contient un adaptateur optionnel ciblant un serveur compatible OpenAI et un identifiant par défaut `medgemma-2-e4b-it`. Il vérifie la présence de ce modèle sur `/v1/models`, puis envoie des messages textuels à `/v1/chat/completions`.
- **État réel de MedGemma dans ce dépôt :** aucun poids MedGemma ni serveur d’inférence n’est fourni ou configuré. Les tests backend vérifient le raccordement par simulation et le garde-fou de confidentialité; ils ne démontrent pas une inférence réelle.
- **Limite majeure :** malgré les capacités multimodales de MedGemma 2 en amont, l’adaptateur actuel transmet uniquement des messages texte. Il n’intègre pas d’image, d’audio médical natif, d’appel d’outil ou d’agent spécialisé.
- Le garde-fou bloque les fournisseurs distants avec `DATA_MODE=real` sauf configuration d’exception explicite. Une exception de configuration ne remplace ni consentement valable, ni base légale, ni accord contractuel, ni analyse de sécurité.

### MedGemma 2 — contexte vérifié auprès de Google

Au moment de la rédaction, la documentation officielle de Google présente MedGemma 2 comme une famille de modèles basés sur Gemma 4, orientés vers les développeurs d’applications de santé :

- **E4B** : entrées texte, image et audio; sorties texte; variante compacte comparée à la grande variante.
- **26B MoE / A4B** : entrées texte et vision; sorties texte; conçue pour des déploiements plus puissants.
- Les capacités annoncées incluent compréhension de texte médical, documents et dossiers, réponses ancrées dans des références fournies, appels d’outils structurés et génération de code/calculs à exécuter dans un environnement contrôlé.
- Les capacités de l’API de l’application ne changent pas simplement parce que le modèle en amont sait traiter une modalité. Il faut développer et valider explicitement les chemins image/audio/outils.
- Google précise que MedGemma n’est pas un modèle clinique prêt à l’emploi : les développeurs doivent l’adapter et valider les performances pour leur cas d’usage.

**Matériel et choix de déploiement, selon le guide officiel consulté :**

| Variante | Mémoire d’inférence indicative | Matériel recommandé par Google | Pertinence MEDVERSE |
|---|---:|---|---|
| MedGemma 2 E4B en bfloat16 | environ 18 Go | GPU 24 Go ou plus | Évaluation sur poste ou serveur adéquat |
| E4B quantifié LiteRT-LM | environ 4–5 Go d’inférence | appareil avec 12 Go ou plus recommandés | Expérimentation edge; valider chaque appareil |
| MedGemma 2 26B MoE/A4B en bfloat16 | environ 58 Go | GPU 80 Go ou plus | Serveur spécialisé/VPC, pas le poste de développement courant |

Ces chiffres sont les estimations de Google, pas des mesures du projet. Les documents du dépôt décrivent le poste de développement comme ayant environ 4 Go de VRAM; cela ne suffit pas pour conclure que les variantes standards E4B ou 26B peuvent y tourner. La variante LiteRT est à tester séparément et requiert elle aussi une validation de mémoire, vitesse et stabilité sur la machine cible.

## 7. Perspectives d’intégration de MedGemma 2

L’approche recommandée est progressive et backend-first; conserver l’entretien et les barrières de sécurité qui fonctionnent déjà.

### Étape A — choisir une capacité limitée et une architecture d’exécution

1. Choisir un seul cas d’usage à évaluer, par exemple extraction structurée de texte d’un document synthétique, résumé structuré d’un entretien, ou aide à la recherche d’information ancrée dans une source approuvée.
2. Déterminer si le modèle s’exécute sur un serveur privé/VPC, une machine locale ou un appareil. Comparer coût, latence, mémoire, confidentialité et maintenance.
3. Sélectionner la variante exacte, le runtime et l’identifiant du checkpoint; vérifier les formats d’entrée réellement pris en charge par ce runtime.
4. Accepter et examiner les conditions HAI-DEF, politiques d’usage interdit, conditions de distribution/hébergement et obligations applicables avec la personne responsable de la conformité. Le code d’exemple Apache-2.0 ne remplace pas les conditions des poids.

### Étape B — brancher le modèle sans élargir les permissions

- Conserver un adaptateur serveur derrière l’interface de fournisseur existante; aucun appel direct du navigateur au modèle.
- Garder les appels existants textuels tant qu’une fonctionnalité multimodale distincte n’a pas été développée et évaluée.
- Si les appels d’outils sont explorés, exposer des outils métier étroits, autorisés par l’utilisateur et par le backend. Ne pas exécuter directement du SQL, du code Python ou des requêtes FHIR inventés par le modèle; toute exécution nécessite liste d’autorisation, validation stricte, bac à sable et journalisation sans contenu sensible.
- Les recherches RAG doivent utiliser des sources approuvées et conserver leur provenance; le modèle ne doit pas pouvoir fabriquer des citations.
- Limiter les données envoyées au strict nécessaire, protéger les journaux, documenter rétention et région d’hébergement, obtenir les consentements applicables et garder les secrets hors du frontend.

### Étape C — ajouter séparément les modalités futures

- **Images/documents :** définir formats et limites, antivirus/validation, consentement, chiffrement, extraction de métadonnées et suppression; ne jamais traiter un scan comme un diagnostic automatisé. Le parseur PDF actuel ne fournit pas d’OCR général pour les scans.
- **Audio natif :** comparer son apport avec le pipeline Whisper local existant. Demander un consentement d’enregistrement explicite, mesurer les langues et accents pertinents, et ne pas activer d’écoute ambiante ou continue.
- **Appels d’outils :** définir les seules opérations autorisées; faire les contrôles d’accès sur chaque appel au backend, indépendamment de ce que demande ou génère le modèle.
- **Résumé de dossier/FHIR :** commencer par des données synthétiques et un schéma versionné; toute interopérabilité FHIR nécessite profils, tests de conformité, autorisations et audit. MEDVERSE ne possède pas actuellement de serveur FHIR.

### Étape D — évaluer avant toute démonstration de bénéfice

- Constituer un jeu de tests synthétiques et contrôlés, revu par des professionnels qualifiés; séparer développement et test.
- Mesurer extraction structurée (exactitude par champ), omissions, hallucinations, fidélité des citations, robustesse aux négations/ambiguïtés, performance par langue, latence, mémoire et taux d’échec.
- Inclure les langues réellement revendiquées (français, anglais, arabe; Derja si c’est une cible) et les cas de sécurité; demander une revue clinique indépendante.
- Vérifier que le modèle ne peut ni diminuer une alerte déterministe, ni envoyer un conseil présenté comme diagnostic, ni transformer un brouillon en validation médicale.
- Publier les résultats et limites sans généraliser les scores de benchmark Google à la performance MEDVERSE.
- Avant tout usage réel : examens de sécurité et confidentialité, gouvernance clinique, analyse réglementaire par marché, plans de réponse aux incidents et validation du déploiement.

**Priorité éditoriale pour la feuille de route :** présenter MedGemma 2 comme une piste de recherche et d’évaluation, pas comme une fonctionnalité activée ni comme une promesse de diagnostic. Sa valeur potentielle pour MEDVERSE est d’explorer des tâches multimodales ou des workflows structurés, sous contrôle backend et supervision humaine, une fois les capacités, le matériel, les droits et la sécurité validés.

## 8. Différenciateurs raisonnables à présenter

- Une orientation vers la **préparation de la consultation**, plutôt qu’une promesse de remplacement du médecin.
- Des contrôles de signes d’alerte conçus pour rester **déterministes et indépendants du LLM**.
- Une attention à la **provenance des informations**, au consentement et au partage révocable.
- Des parcours en français, anglais et arabe avec support RTL; la qualité des traductions médicales et la reconnaissance de Derja restent à évaluer.
- Une expérience combinant texte, voix, avatar et carte anatomique, sans confondre immersion visuelle et validation clinique.
- Une architecture par fournisseurs qui permet d’évaluer plusieurs moteurs, tout en gardant une solution sans LLM.

Éviter de qualifier MEDVERSE de première plateforme, dispositif médical, outil diagnostique, système certifié ou solution cliniquement validée sans preuves externes correspondantes.

## 9. État de validation et limites à signaler

- Les tests unitaires/API du dépôt documentent 102 tests backend réussis; le rapport de QA précise les couvertures et ce qui n’a pas été testé.
- Le build de production, le contrôle TypeScript et des tests Playwright ciblés de la carte 2D, du dashboard et de l’atlas 3D ont été réussis lors des dernières vérifications du 10 décembre 2026.
- Le test navigateur de l’atlas vérifie le chargement du GLB, la sélection par clic, les filtres de couches et l’affichage de l’attribution.
- Les résultats antérieurs de suites plus larges sont datés et décrits dans [QA_REPORT.md](QA_REPORT.md); ne pas les présenter comme un nouveau test complet.
- PostgreSQL/Docker et les déploiements de production n’ont pas été qualifiés dans les contrôles cités. Médecine réelle, matériel mobile physique, microphone réel et essais cliniques ne sont pas établis.
- Le protocole de sécurité est un brouillon non validé; les numéros locaux et textes traduits ont un périmètre documenté.
- Le parseur de laboratoire est basé sur des motifs; il n’effectue pas d’OCR complet et ne convertit pas toutes les unités.
- Les comptes professionnels et organisations sont soumis à une revue interne qui n’est pas une vérification d’identifiants externes.
- L’inventaire pharmacie est manuel; il ne représente pas un stock vérifié, une disponibilité réelle ou une capacité de délivrance.
- L’application doit rester en mode données synthétiques tant que les validations réglementaires, cliniques, de sécurité, d’hébergement et de gouvernance ne sont pas accomplies.

## 10. Brief prêt à transmettre à un agent rédacteur

> Rédige un article de présentation de MEDVERSE à partir de ce dossier et des documents cités. Explique le problème auquel le prototype répond, les parcours réellement disponibles, l’architecture et les limites. Distingue clairement les fonctionnalités implémentées des perspectives. Consacre une section à MedGemma 2 : capacités annoncées par Google, adaptateur textuel actuellement présent dans le dépôt, absence de poids/runtime/inférence réelle, besoins matériels et intégration future progressive. N’affirme pas que MEDVERSE diagnostique, est certifié, est cliniquement validé, fonctionne avec des patients réels ou utilise déjà les capacités multimodales de MedGemma 2. Cite les sources officielles et présente toute proposition non implémentée comme une perspective. N’invente ni résultats, ni utilisateurs, ni partenaires, ni autorisations.

**Angle suggéré :** *De l’entretien de symptômes à la préparation d’une consultation : MEDVERSE explore une expérience de santé numérique centrée sur la structure, le consentement et la supervision humaine.*

**Structure d’article suggérée :**

1. Le problème et le positionnement de MEDVERSE.
2. Le parcours de la personne : entretien, signes d’alerte, dossier personnel et rapport partageable.
3. Pourquoi l’IA générative ne contrôle pas les alertes de sécurité.
4. L’expérience : voix, avatar, carte corporelle et atlas BodyParts3D.
5. Les fonctions professionnelles et leurs limites d’autorisation.
6. MedGemma 2 : ce qui existe déjà dans le code, ce qui reste à intégrer et comment l’évaluer.
7. Les limites actuelles et les conditions nécessaires avant une utilisation clinique.

## 11. Sources à citer

### Sources officielles MedGemma

- [Présentation MedGemma 2 — Google Health AI Developer Foundations](https://developers.google.com/health-ai-developer-foundations/medgemma)
- [Carte de modèle MedGemma 2](https://developers.google.com/health-ai-developer-foundations/medgemma/model-card.md.txt)
- [Guide de déploiement et estimation matérielle](https://developers.google.com/health-ai-developer-foundations/medgemma/get-started.md.txt)
- [Conditions HAI-DEF](https://developers.google.com/health-ai-developer-foundations/terms.md.txt)
- [Politique d’usages interdits HAI-DEF](https://developers.google.com/health-ai-developer-foundations/prohibited-use-policy.md.txt)
- [Dépôt officiel Google Health MedGemma](https://github.com/google-health/medgemma)

Les conditions d’utilisation des poids et les licences du code d’exemple sont distinctes. Les liens ci-dessus peuvent évoluer; vérifier les conditions et le modèle exact au moment de toute adoption ou publication.

### Sources internes du projet

- [Inventaire des fonctionnalités existantes](EXISTING_FEATURES.md)
- [Audit actuel du système](CURRENT_SYSTEM_AUDIT.md)
- [Architecture technique](TECHNICAL_ARCHITECTURE.md)
- [Sécurité et confidentialité](SECURITY_AND_PRIVACY.md)
- [Sécurité clinique](CLINICAL_SAFETY.md)
- [Limitations connues](KNOWN_LIMITATIONS.md)
- [Rapport QA](QA_REPORT.md)
- [Référence API](API.md)
- [Schéma de données](DATABASE_SCHEMA.md)
- [Feuille de route d’implémentation](IMPLEMENTATION_ROADMAP.md)
- [Licence et attribution des ressources](ASSET_LICENSES.md)
- [Recherche MedGemma et sources GitHub](GITHUB_REPOSITORY_RESEARCH.md)

### Ressources anatomiques

- [Licence officielle BodyParts3D 4.0 archive — CC BY 4.0](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html)
- Crédit exigé pour la base : “BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International”.
