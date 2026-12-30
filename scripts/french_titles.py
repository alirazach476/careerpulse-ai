"""French job titles -> a plain English title the skill library knows. First match wins; used only to choose skills and AI text, the real title is kept."""
import re
import unicodedata
from functools import lru_cache

import role_text_fixes

# patterns are matched on the title in small letters without accents
_T = r"""
candidature spontanee ~ Open application
puericultrice|puericultur|puericulteur|petite enfance|\bcreche|jeunes enfants|assistantes? maternelle|jeune enfant|\batsem\b|\beaje\b|\bnounou|garde d.enfant|baby.?sit ~ Childcare Worker
auxiliaire de vie|assistante?(?:\(e\)|\.e)? de vie|aide a domicile|aide aux personnes|aide.?soignant|accompagnant|aide medico|agent social|garde.malade ~ Caregiver
infirmi|\bide\b|\bibode\b|\biade\b|cadre de sante|unite de soins ~ Registered Nurse
sage.femme ~ Midwife
kinesither|psychomotric|ergotherap|orthophon|osteopath ~ Physiotherapist
dietet ~ Dietitian
medico.?technique|respiratoire|prestataire de sante ~ Medical Technologist
psychologue ~ Psychologist
pharmacien|preparat.*pharma ~ Pharmacist
visiteur medical|delegue.* (?:medical|pharma) ~ Medical Sales Representative
dentaire|dentiste ~ Dental Assistant
\bopticien|audioprothes ~ Optician
veterinaire ~ Veterinarian
secretaire medical ~ Medical Receptionist
\bmedecin|\bpraticien|chirurgien ~ Doctor
manipulat.*radio|laborantin|technicien.* labo|biologie|personnel de laboratoire|analyses medicales ~ Laboratory Technician
ambulancier|secouriste|pompier|sapeur|secours|incendie ~ Emergency Medical Technician
services? social|travailleu.* social|action sociale|intervention sociale|\bsocia(?:l|le|ux|les)\b|socio.?educ|educat(?:eur|rice).*specialis|insertion|moniteur.educ|mediat(?:eur|rice)|aide sociale|protection de l.enfance ~ Social Worker
animat(?:eur|rice|ion)|periscolaire|loisirs|enfance.?jeunesse|enfance, jeunesse|centre social|educatif ~ Youth Worker
entraineu|coach sportif|sportif|\bsports?\b|maitre.nageur|\bmns\b|piscine|surveillant de baignade ~ Sports Coach
bibliothe|mediatheque|archiviste|documentaliste|archives ~ Librarian
enseignant|professeur|formateur|formatrice|\blecturer|instituteur|pedagogi|ecole|\baesh\b|surveillant.*(?:lycee|college|scol)|scolarite|formation (?:tout|professionn|initiale)|ingenierie de formation ~ Teacher
chercheu|post.?doc|doctorant|\bthese\b|recherche|archeolog|experimentation|biologiste|chimi|ingenieur.* etude.*(?:bio|scien) ~ Research Associate
developpeu|logiciel|full.?stack|back.?end|front.?end|\bjava\b|\bphp\b|\.net|embarque ~ Software Engineer
donnees|\bdata\b|statisti|geomati|\bsig\b|cartograph|enquetes ~ Data Analyst
cyber|\brssi\b|securite (?:des systemes|informatique|si\b|du si) ~ Cybersecurity Analyst
devops|\bcloud\b|\bsre\b ~ DevOps Engineer
systemes? d.information|support utilisateurs?|informatique|helpdesk|reseaux? (?:et|informatique|,|telecom)|\btelecom|poste de travail|administrat.* (?:systeme|reseau|d.outils)|numerique|maitrise d.(?:oeuvre|œuvre|ouvrage) si|\bsi\b|systemes d.exploitation ~ IT Support Engineer
expert.?comptable|comptab|tresor(?:ier|erie)|facturation|recouvrement|regisseu.*(?:avances|recettes)|fiscal|\baudit ~ Accountant
controle(?:ur|use)?.{0,14} de gestion|budget|financ|\bactuari ~ Financial Analyst
conseiller.*(?:clientele|bancaire|patrimo|banque)|charge.*(?:clientele|affaires (?:professionnel|entreprise))|banque|gestion de patrimoine ~ Bank Relationship Officer
assurance|sinistre|souscript ~ Insurance Advisor
ressources humaines|\brh\b|recrut|\bpaie\b|carrieres?\b|\bsirh\b|retraites ~ HR Officer
conformite ~ Compliance Officer
juriste|\bdroit\b|juridique|avocat|notaire|greff|contentieux|reglementa|protection des donnees|elections|etat.civil|titres ~ Legal Officer
achete|\bachats?\b|marches publics|approvisionn ~ Purchasing Officer
support aux operations|receptionnaire|cariste|manutention|magasinier|preparat.*commande|logisti|entrepot|supply|gestionnaire de (?:flux|stock) ~ Warehouse Worker
chauffeu|livraison|avitaill|\bconduct(?:eur|rice)\b(?!.*(?:travaux|chantier|operation|ligne|machine|install))|conduct.*(?:vehicule|\bbus\b|\bcar\b|routier|poids|engin|\bpl\b|\bspl\b|ligne)|livreu|coursier|\bcollecte|ripeur ~ Truck Driver
antiparasit|\bcaces\b|dechet|proprete|nettoyage|agent de service|agent d.entretien|entretien des (?:locaux|chambres)|menage|\bvalet|femme de chambre|entretien et|hygiene des locaux|agent polyvalent.*(?:entretien|menage)|gouvernante|gardien ~ Cleaner
inspect(?:eur|rice) ~ Safety Officer
espaces? verts|jardin|paysag|forest|agricole|vigne|ouvrier.*vitic|horticol|elagu|espaces naturels|vegeta|animalier ~ Gardener
cuisin|\bcommis\b|\bchef de partie|patissi|boulang|boucher|charcut|poissonn|restauration|plongeu|cantine|\bpizz|intendance ~ Cook
serveu|barista|barman|\brestaurant|\bsalle\b|\brang\b ~ Waiter
receptionniste|accueil|standardiste|hote(?:sse)?\b|usager ~ Receptionist
urbanis|foncier|amenagement|habitat|logement|immobilier|locati(?:f|ve)|patrimoine|syndic|copropri ~ Urban Planner
environnement|biodivers|energi|developpement durable|climat|\brse\b|eau potable|assainissement|aquatique|littora|ecolog|riviere|transition ~ Environmental Officer
prevention des risques|\bhse\b|\bqse\b|\bqhse|securite au travail|risques professionnels|conditions de travail|sante.securite|inspection|risques ~ Safety Officer
polic(?:e|ier)\b|tranquillite|\bsecurite\b|surete|surveillan|penitentiaire|gendarm|\brenseignement|\bdefense|militaire|\basvp\b|vigile|protection des forces ~ Security Guard
vehicules legers|controleur.*technique|carross|mecanicien|garagiste|vehicules industriels|\bauto(?:mobile)?\b|pneumatic|motocul ~ Auto Mechanic
soudeu|chaudronn|tuyaut ~ Welder
electricien|electrotech|electromecan|automatic|automatis|ascenseur|courants? f ~ Electrician
frigorist|plombi|chauffag|climatic|\bcvc\b|genie climatique|couvreu|menuis|serrur|peintre|macon|maintenance|depann|interventions techniques|technicien.*(?:sav|itinerant|terrain)|agent technique|services? techniques?|monteu|ajusteu|maintien en condition|exploitation ~ Maintenance Technician
usin|\bcnc\b|tourneu|fraiseu|regleu|conduct.*(?:ligne|machine|install)|operat(?:eur|rice)|agent de (?:production|fabrication)|ouvrier|production|fabrication|atelier|conditionnement|imprim ~ Production Operator
architecte(?!.*(?:solution|logiciel|systeme|cloud|data|reseau)) ~ Architect
dessinat|projeteu ~ CAD Drafter
conduct.*(?:travaux|chantier|operation)|chef de chantier|travaux|\bchantier|genie civil|voirie|batiment|\bbtp\b|metreu|structure|topograph|construction ~ Civil Engineer
qualite|metrolog|controle non destructif ~ Quality Inspector
ingenieur.*(?:electr|electron|\brf\b|radar)|electronique ~ Electrical Engineer
ingenieur|methodes|\bcalcul|bureau d.etudes|mecanique|materiau|procedes|essais ~ Mechanical Engineer
graphis|maquett|webdesign|infograph|directeur artistique|illustrat ~ Graphic Designer
redact|journalis|traduct|editorial ~ Content Writer
communication|marketing|\bcommunity|relations publiques|reseaux sociaux|evenement|chef de produit|webmaster|e.?commerce|referencement ~ Marketing Specialist
spectacle|culturel|artisti|musee|regisseu|exposition|audiovis|projection|musique|theatre ~ Event Coordinator
vendeu|conseill.*vente|charge de vente|magasin|rayon|boutique|caiss|merchandis|parfum ~ Retail Sales Associate
service client|relation client|teleconseil|charge.*client|conseill.*client ~ Customer Service Representative
technico.?commercial|commercial|vente|business developer|responsable (?:de )?secteur|charge.*affaires|relations? entreprise|agent de location|attache.* commercial|responsable d.affaires|grands comptes ~ Sales Representative
coffreu|bancheu|plaquist|carreleu|facadier ~ Construction Worker
chef.*projet|charge.*projet|gestion de projet|conduite de projet ~ Project Manager
agent d.escale|agence de voyage|tourism ~ Travel Agent
funerair|cimetiere ~ Funeral Service Worker
secretaire|assistant.*direction|assistant.*(?:administrat|gestion|fonctionnel|polyvalent)|administrati|gestionnaire|agent d.administration|coordination administ|assistante\b|moyens generaux|mairie ~ Administrative Assistant
conseil en|consultante? ~ Management Consultant
technicien ~ Maintenance Technician
contremaitre|direct(?:eur|rice)|responsable|cadre dirigeant|chef(?:fe)? (?:de|d.) ?(?:service|bureau|departement|equipe|unite|pole)|encadrant|superviseu|chef d.equipe|\bcadre\b|manageur|adjointe? au|coordonnat|coordinat(?:eur|rice) ~ Operations Manager
developpement territorial|politiques? (?:publiques?|transversale)|charge.*(?:mission|developpement|etudes?|evaluation)|aides? au|relations europ|transports?|mobilite|partenariat ~ Policy Officer
"""
RULES = [(re.compile(a.strip()), b.strip()) for a, b in (ln.split(" ~ ") for ln in _T.strip().splitlines())]
# work the shared library has no text for; written by AI
OWN = {k: (w, s) for k, w, s in (x.split(" | ") for x in """
Childcare Worker | looks after babies or young children, plans play and meals, keeps them safe and talks with their parents | Child Care; Play and Early Learning; Hygiene and Safety; Communication with Parents; Teamwork
Caregiver | helps older, ill or disabled people with washing, dressing, meals and daily life and reports changes in their health | Personal Care; Mobility Help; Hygiene; Listening; Record Keeping
Registered Nurse | gives care and prescribed treatment, watches patients' health and keeps care records | Patient Care; Giving Medicines; Vital Signs; Hygiene Rules; Care Records
Midwife | follows pregnancies, helps with births and cares for mothers and newborn babies | Pregnancy Care; Birth Care; Newborn Care; Patient Advice; Care Records
Psychologist | meets people, assesses their needs, offers support or therapy and works with the care or school team | Interviews; Psychological Assessment; Counselling; Report Writing; Confidentiality
Social Worker | listens to people in difficulty, assesses their situation, helps them get their rights and follows up with partner services | Case Management; Listening; Social Rights Knowledge; Report Writing; Work with Partners
Youth Worker | plans and leads activities for children or young people, keeps them safe and works with families and schools | Activity Planning; Group Leadership; Child Safety; Communication; Teamwork
Sports Coach | plans and leads sports sessions, teaches technique and keeps people and equipment safe | Session Planning; Coaching; First Aid; Equipment Safety; Motivation
Librarian | looks after a collection, helps the public find documents and runs events or digital services | Cataloguing; Collection Care; Public Service; Library Software; Event Support
Cleaner | cleans rooms, buildings or public spaces, uses products and machines safely and reports problems | Cleaning Methods; Safe Use of Products; Attention to Detail; Time Keeping; Physical Stamina
Gardener | plants and looks after green spaces, mows, prunes and uses tools safely | Plant Care; Pruning and Mowing; Tool Use; Work Safety; Physical Stamina
Cook | prepares and serves meals, follows recipes and food hygiene rules and keeps the kitchen clean | Food Preparation; Food Hygiene; Kitchen Equipment; Stock Control; Teamwork
Urban Planner | handles planning, housing or property files, applies the rules and advises residents and officials | Planning Rules; File Processing; Mapping; Report Writing; Public Advice
Environmental Officer | follows water, energy, climate or nature projects, collects data and helps partners apply the rules | Environmental Rules; Data Collection; Project Follow-up; Report Writing; Work with Partners
Security Guard | watches over places and people, prevents incidents, applies the rules and writes reports | Surveillance; Incident Handling; Report Writing; Calm Under Pressure; Rules Knowledge
Event Coordinator | prepares cultural or public events, looks after venues and equipment and works with artists and visitors | Event Planning; Venue Set-up; Equipment Handling; Work with Artists; Organisation
Funeral Service Worker | welcomes families, looks after cemeteries or ceremonies and keeps the required records | Tact; Public Contact; Record Keeping; Site Upkeep; Rules Knowledge
Policy Officer | studies a public topic, prepares notes and projects, brings partners together and follows results | Policy Analysis; Project Management; Report Writing; Meeting Facilitation; Work with Partners
Legal Officer | checks rules and documents, prepares legal notes or files and advises colleagues or the public | Legal Research; Document Drafting; File Processing; Attention to Detail; Confidentiality
Emergency Medical Technician | responds to emergencies, gives first aid, protects people and looks after equipment | First Aid; Emergency Response; Equipment Checks; Calm Under Pressure; Teamwork
Operations Manager | leads a team or service, plans the work, follows the budget and reports results | Team Management; Planning; Budget Follow-up; Reporting; Decision Making
Mechanical Engineer | designs, calculates, tests or improves equipment, parts or processes and writes the technical files | Technical Design; CAD Software; Calculations; Testing; Technical Writing
Retail Sales Associate | welcomes customers, advises them, sells, takes payments and keeps the shelves in order | Customer Advice; Sales; Payment Handling; Stock and Display; Teamwork
Bank Relationship Officer | advises bank customers, follows their accounts and offers suitable savings, loans or insurance | Customer Advice; Banking Products; Sales; Rules and Risk Checks; Appointment Planning
Administrative Assistant | handles files, letters and appointments, keeps records up to date and answers questions | File Processing; MS Office; Writing; Organisation; Public Contact
""".strip().splitlines())}


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower().replace("œ", "oe").replace("’", "'")) if not unicodedata.combining(c))


FRENCH = re.compile(r"(?i)[àâçéèêëîïôùûœ]|\b[hf] ?/ ?[hf]\b|\b(?:de|du|des|la|le|les|et|en|aux?|pour|sur|stage|alternance|cdi|cdd|chef|d.affaires)\b")


@lru_cache(None)
def english(title):
    if not FRENCH.search(title) and "general" not in role_text_fixes.write_up(title)[2]:
        return title  # already English, and the shared writer knows it
    t = re.sub(r"\((?:e|ne|se|trice|euse|re|r?ice)\)|·e|\.e\b", "", plain(title))
    return next((b for rx, b in RULES if rx.search(t)), title)


# the shared writer checks these first; only programs that import this file see them
role_text_fixes.ROLES[:0] = [(re.compile(f"^{k}$"), k.lower(), w, s) for k, (w, s) in OWN.items()]
