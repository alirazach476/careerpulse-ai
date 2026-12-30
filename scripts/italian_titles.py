"""Italian job titles -> a plain English title the skill library knows. First match wins; used only to choose skills and AI text, the real title is kept."""
import re
from functools import lru_cache

import role_text_fixes
from french_titles import plain

# patterns are matched on the title in small letters without accents
_T = r"""
candidatura spontanea|autocandidatura ~ Open application
commercialist ~ Tax Accountant
accountant ~ Accountant
programmatore.*(?:cam|cnc)|tornit|fresat ~ Production Operator
progettista.*meccanic|disegnat.*meccanic ~ Mechanical Engineer
(?:di|gestione) commess[ae]\b ~ Project Manager
key account|sales account|agent[ei] di (?:commercio|vendita) ~ Sales Representative
sales assistant|c\.c\.|\bcentronova|^(?:sm|adv)_ ~ Retail Sales Associate
sportello|succursale ~ Bank Teller
assistent[ei] sanitari ~ Public Health Nurse
elaborazione dati ~ Laboratory Technician
post.?doc|^ricercat|assegn[oi] (?:di|per) (?:ricerca|collab) ~ Research Associate
professor ~ Professor
magistrat|procurator ~ Legal Officer
ortottist ~ Optician
podolog ~ Physiotherapist
piloti del porto|corporazione.*pilot|ormeggiator|\bnautic|marittim[oi] (?!di) ~ Seafarer
portiner|usciere ~ Receptionist
conservator|museal|\bmuse[oi]\b ~ Librarian
assistenza di base|ausiliari.*(?:socio|specializzat) ~ Caregiver
tecnic.*(?:fisiopatolog|audiometr|neurofisio|sanitari|ortopedic)|perfusion ~ Laboratory Technician
assistent[ei] tecnic|istruttor[ei](?: direttiv[oi])?(?: dei servizi)?(?: -)? tecnic|funzionari[o]?.* tecnic|servizi tecnici|area tecnica ~ Civil Engineer
(?:struttura|strutture|unita'? operativ\w+)(?: \w+)? compless|\bu\.?o\.?c\b|\bs\.?c\b\.?|incarico quinquennale|dirigent[ei] sanitari ~ Doctor
nefrolog|ematolog|medical science liaison ~ Doctor
bidell ~ Cleaner
archeolog|\btesi\b|\btesi/ ~ Research Associate
prevenzione|sicurezza sul ~ Safety Officer
societari|corporate governance ~ Legal Officer
palinsest ~ Content Writer
analista funzional ~ Business Analyst
programmazione distribuz|\bplanner\b ~ Supply Chain Planner
asilo nido|educat(?:ore|rice).*(?:infanzia|nido)|puericult|baby.?sit|\btata\b ~ Childcare Worker
operat(?:ore|rice|ori).*socio|\boss\b|\basa\b|badante|assistente.*(?:anziani|domiciliar|persona)|assistenza domiciliare ~ Caregiver
infermier ~ Registered Nurse
ostetric ~ Midwife
fisioterap|logoped|psicomotric|osteopat|terapista ~ Physiotherapist
psicolog ~ Psychologist
farmacist|farmaceutic.*banco ~ Pharmacist
informat(?:ore|rice).*(?:scientific|medic|farmac)|isf\b ~ Medical Sales Representative
odontoiatr|dentist|igienista dentale|assistente alla poltrona ~ Dental Assistant
ottic[oai]\b|audioprotes|optometr ~ Optician
veterinar ~ Veterinarian
\bmedic[oi]\b|chirurg|cardiolog|anestesist|dirigente medico|pediatr ~ Doctor
tecnic.*(?:laboratorio|radiolog)|biolog[oa]|analista chimic|laboratorist|microbiolog ~ Laboratory Technician
nutrizionist|dietist ~ Dietitian
autista.*ambulanz|soccorritor|vigile del fuoco|antincendio ~ Emergency Medical Technician
assistente sociale|educat(?:ore|rice)|servizi sociali|mediat(?:ore|rice) ~ Social Worker
animat(?:ore|rice)|centro estivo ~ Youth Worker
personal trainer|istrutt(?:ore|rice).*(?:fitness|sport|nuoto|palestra)|bagnin ~ Sports Coach
bibliotecar|archivist ~ Librarian
insegnant|docent|professor|formator|formatrice|tutor\b|maestr[oa] ~ Teacher
ricercat|ricerca e sviluppo|assegn.* ricerca|borsa di (?:studio|ricerca)|dottorat|\bchimic ~ Research Associate
sviluppat|programmatore(?!.*(?:cnc|plc|produzione))|software|full.?stack|back.?end|front.?end|\bjava\b|\.net|embedded|firmware ~ Software Engineer
\bdat[ia]\b.*(?:analis|scien)|analis.*dat[ia]\b|data analyst|statistic ~ Data Analyst
cyber|sicurezza informatic ~ Cybersecurity Analyst
devops|\bcloud\b ~ DevOps Engineer
sistemist|informatic|help.?desk|\breti\b|tecnico it\b|supporto it|sistemi informativ|\berp\b|\bsap\b ~ IT Support Engineer
fiscal|tributar ~ Tax Accountant
contabil|ragionier|fatturazion|amministrazione e (?:finanza|contab)|revisor|tesoreria|bilancio|crediti ~ Accountant
controll(?:o|er).{0,6}gestione|finanz ~ Financial Analyst
bancar|filiale.*banca|consulente.*(?:clientela|finanziar|patrimon)|gestore.*(?:clienti|affluent|privati|imprese)|\bbanca\b ~ Bank Relationship Officer
assicura|sinistri|liquidator ~ Insurance Advisor
risorse umane|\bhr\b|selezion(?:e|atore)|paghe|(?:ufficio|gestione del|amministrazione del|gestione) personale ~ HR Officer
avvocat|legal|giurist|praticante|notaio|contenzios ~ Legal Officer
compliance|antiriciclaggio ~ Compliance Officer
acquist|buyer|approvvigion ~ Purchasing Officer
carrellist|magazzin|mulett|logistic|pickerist|spedizion|scaffalist|allestitor|smistament|facchin|importazion|esportazion ~ Warehouse Worker
autist|corrier|conducente|fattorin|consegn|patente (?:c|d)\b|rider ~ Truck Driver
pulizi|addett.* pulizie|sanificaz|lavander|stirat|camerier[ae] ai piani|governante|portier[ei] nottur|custode|netturbin|ecologic ~ Cleaner
giardinier|agricol|braccian|vivais|potator|verde ~ Gardener
cuoc|\bchef\b|cucina|pizzaiol|pasticc|panettier|fornai|macella|gastronom|lavapiatti|pescher|ristorazione|mensa ~ Cook
camerier|barist|barman|barback|\bsala\b|bar\b|maitre|sommelier|commis ~ Waiter
receptionist|reception|front.?office|accoglien|centralin|hostess|concierge ~ Receptionist
immobiliar ~ Real Estate Agent
urbanist ~ Urban Planner
ambient|energ|sostenibil|\brinnovabil ~ Environmental Officer
\brspp\b|\baspp\b|\bhse\b|\bqhse|sicurezza (?:sul|del) lavoro|salute e sicurezza ~ Safety Officer
vigilan|guardia|addett.*sicurezza|antitaccheggio|polizia|agente di polizia|sorveglian ~ Security Guard
meccatronic|carrozz|gommist|autoffic|meccanic[oa] (?:auto|d'auto|veicol|moto|camion)|autoripar ~ Auto Mechanic
saldat|carpentier|lattonier ~ Welder
elettricist|elettromeccan|elettrotecnic|cablat|automazion|\bplc\b|impiantist|ascensor ~ Electrician
frigorist|idraulic|termoidraul|climatizz|manutent|assistenza tecnica|tecnic.*(?:trasfert|esterno|assistenza|service|campo|itinerant)|montat|installat|meccanic|trasfertist|collaudat|aggiustat ~ Maintenance Technician
\bcnc\b|tornit|fresat|rettific|operat(?:ore|rice|ori)|operai|addett.*(?:produzion|macchin|confezion|assembl|montagg|stampa|imball|linea|pressa|taglio)|assembl|confezion|stampator|verniciat|cucitric|sart[oa]|modellist|attrezzist|produzion|turnist|falegnam|orafo ~ Production Operator
architett ~ Architect
disegnat|progettista (?:cad|meccanic)|cadist ~ CAD Drafter
geometr|cantier|edil|murator|costruzion|ingegner.* civil|infrastruttur|strutturist|direttore lavori|preventivist|topograf|gruist|escavator ~ Civil Engineer
qualita ~ Quality Inspector
ingegner.*(?:elettr|electron)|elettronic ~ Electrical Engineer
ingegner|progettist|processo|industrializz|tecnolog ~ Mechanical Engineer
grafic|art director|illustrat ~ Graphic Designer
redatt|giornalist|traduttor|copywriter ~ Content Writer
marketing|comunicazione|social media|\beventi\b|e.?commerce|\bdigital ~ Marketing Specialist
visual|commess|addett.*(?:vendit|negozi|cassa|vendita|store|banco|reparto)|negozio|cassier|\bstore\b|punto vendita|vendit(?:ore|rice)|boutique|capo reparto|allievo ~ Retail Sales Associate
customer|call.?center|operatore telefon|assistenza clienti|servizio clienti|back.?office ~ Customer Service Representative
commercial|vendit|agente|area manager|account|procacciat|sviluppo business|promoter|promot ~ Sales Representative
viaggi|turis ~ Travel Agent
project|capo progetto|responsabile (?:di )?progett|commess[ae] ~ Project Manager
segretar|impiegat|amministrativ|assistente|ufficio|data entry|categorie protette|collaborat ~ Administrative Assistant
consulen ~ Management Consultant
tecnic[oa] ~ Maintenance Technician
responsabil|direttor|direttrice|coordinat|capo\b|supervisor|dirigent ~ Operations Manager
"""
RULES = [(re.compile(a.strip()), b.strip()) for a, b in (ln.split(" ~ ") for ln in _T.strip().splitlines())]
ITALIAN = re.compile(r"(?i)[àèéìòù]|\b(?:di|del|della|dei|degli|delle|al|alla|(?-i:ai|e)|alle|con|per|ed|in ambito|stage|tirocinio|addett\w+|tecnic[oaie]|impiegat\w+|responsabile|operai\w*|assistente|agente|commercial[ei]|ingegnere)\b|\b\w+(?:zione|ista|iere|iera|(?<!\bs)tore|trice)\b")


@lru_cache(None)
def english(title):
    if not ITALIAN.search(title) and "general" not in role_text_fixes.write_up(title)[2]:
        return title  # already English, and the shared writer knows it
    t = re.sub(r"[/*]\s*(?:a|e|i|o|trice|ice|rice|essa|ssa)\b", "", plain(title))
    return next((b for rx, b in RULES if rx.search(t)), title)
