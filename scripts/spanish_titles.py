"""Spanish and Catalan job titles -> a plain English title the skill library knows. First match wins; used only to choose skills and AI text, the real title is kept."""
import re
from functools import lru_cache

import role_text_fixes
from french_titles import plain

# patterns are matched on the title in small letters without accents; most cover both languages (tecnic matches tecnico and tecnic)
_T = r"""
administracion? electronic|gestio(?:n)? documental ~ Administrative Assistant
candidatura (?:espontanea|espontania)|autocandidatura ~ Open application
(?:profesor|professor|docent|maestr|mestr[ea]|catedratic|lector\b|lectora\b|formador|educador\w* .*(?:adult)|monitor.*(?:idiom|angles|ingles)) ~ Teacher
policia|guardia (?:local|municipal|urbana|civil)|guardia\b|mosso|vigilant|agutzil|alguacil|agent\w* (?:civic|rural)|seguretat privada|vigilante ~ Security Guard
bomber|proteccio(?:n)? civil|socorrist|emergenc|conductor.*ambulanc ~ Emergency Medical Technician
veterinar ~ Veterinarian
odontolog|dentist|higienista ~ Dental Assistant
llevador|matron|comadron ~ Midwife
psicoleg|psicolog|psicopedag ~ Psychologist
treball social|educacio(?:n)? social|trabajo social|treballador\w* social|trabajador\w* social|educador\w* social|integrador\w* social|insercio|insercion|serveis socials|servicios sociales|mediador|orientador ~ Social Worker
\btcai\b|gerocultor|auxiliar\w*.*(?:geriatr|infermer|enfermer|clinic|sanitar|ajuda a domicili|ayuda a domicilio)|cures auxiliars|cuidados auxiliares|treballador\w* familiar|trabajador\w* familiar|cuidador|celador|zelador|auxiliar de la llar|asistencia domiciliaria ~ Caregiver
farmac ~ Pharmacist
fisioterap|terapeuta|logoped|osteopat ~ Physiotherapist
dietist|nutricion ~ Dietitian
optometr|\boptic[oa]?\b|audioprotes ~ Optician
infermer|enfermer|\bdue\b|\bnurse ~ Registered Nurse
visitador\w* medic|delegad[oa]\w* (?:medic|comercial.*(?:farma|salud))|medical (?:rep|science) ~ Medical Sales Representative
\bmedic[oa]?\b|\bmetge|\bmetgessa|facultati|cirurg|cirujan|radioleg|radiolog|pediatr|anestesi|cardiolog|oncolog|neurolog|neurocirurg|medicina (?:interna|intensiva|familiar)|urgencies|urgencias|cap de (?:servei|seccio) .*(?:medic|clinic) ~ Doctor
tecnic.*(?:laborator|anatomia|diagnostic|imatge)|laborator|biolog|analista quimic|biobanc|laboratory|estabulari ~ Laboratory Technician
educador.*(?:bressol|infants|infantil)|educacio(?:n)? infantil|escola bressol|llar d'infants|puericult|vetllador|canguro|auxiliar d'educacio ~ Childcare Worker
monitor.*(?:lleure|menjador|comedor|tiempo libre|ocio|casal)|dinamitzador|dinamizador|animador|director\w* de casal|lleure|joventut|juventud ~ Youth Worker
monitor|entrenador|esport|deport|piscin|fitness|natacio ~ Sports Coach
biblioteca|bibliotecari|arxiv|archiver|museu|museo|patrimoni|documentalist ~ Librarian
music|artist|actor|actriz|escenograf|audiovisual|so i llum|teatre|teatro|dansa|cultur ~ Event Coordinator
ajudant\w* investigador|ayudante de investigacion|investigador|postdoc|predoctoral|doctorand|research|recerca|investigacio|scientist|principal investigator|beca.*(?:investig|recerca) ~ Research Associate
interpret|traductor|linguist|correccio|normalitzacio ~ Translator
periodist|redactor|editor de cont|locutor ~ Content Writer
arquitecte tecnic|arquitecto tecnico|aparellador|cap d'obra|jefe de obra|capataz|encargad\w+ de obra|topograf|geometre|delineant|delineante|obres|obra civil|edificacio|urbanis ~ Civil Engineer
arquitect ~ Architect
ciberseguret|cibersegurid|seguridad informatica|seguretat (?:de la )?informa ~ Cybersecurity Analyst
data (?:scientist|engineer)|cientific\w* de datos|ciencia de dades|intel·?ligencia artificial|inteligencia artificial|machine learning ~ Data Scientist
analista de dat|analista.*(?:dades|bi)\b|estadistic ~ Data Analyst
devops|desarrollador|desenvolupador|programador(?!.*(?:cnc|plc|taller|produccio))|full.?stack|software|front.?end|back.?end|analista.?program ~ Software Engineer
informatic|sistemas\b(?!.*gestio)|sistemes\b(?!.*gestio)|\btic\b|\btics\b|soporte tecnico|suport tecnic|microinform|help.?desk|telecomunic|\bxarxes\b|\bredes\b(?! sociales) ~ IT Support Technician
prevencio|riesgos laborales|riscos laborals|\bprl\b|seguretat i salut|seguridad y salud|\bhse\b ~ Safety Officer
medi ambient|medio ambiente|ambiental|sostenibil|residus|residuos|canvi climatic|deixalleria|punto limpio ~ Environmental Officer
agricol|agronom|forestal|jardin|vivero|agrari|peon agrario|ramader ~ Gardener
electromecan|ascensor|tecnic.*(?:manten|montaj|muntat|instal|servicio|servei tecnic|electric|climat|frigor|puertas|campo)|mecanic|electricist|lampist|fontaner|soldador|calefacc|manteniment|mantenimiento|taller|montador|caldere|chapista|electronic ~ Maintenance Technician
enginy.*(?:informatic|telecom)|ingenier.*(?:informatic|telecom|software|datos|cloud) ~ Software Engineer
(?:enginy|ingenier).*(?:electr|energ)|electric[oa]\b|energ ~ Electrical Engineer
(?:enginy|ingenier).*(?:civil|camins|caminos|obres|obras|municipal|forestal|agric)|subestacion ~ Civil Engineer
enginy|ingenier|projectist|proyectist|automatiz|automatitz|industrializ ~ Mechanical Engineer
cuiner|cociner|\bcuina\b|cocina|ajudant de cuina|menjador|comedor|catering|\bchef ~ Cook
cambrer|camarer|\bbar\b|barman|sala y barra|runner ~ Waiter
recepcion|conserge|conserje|porter\b|subaltern|ordenanca|ordenanza|bidel|telefonist|informador|intendencia|atencio (?:al public|ciutadan|a la ciutadania)|atencion (?:al publico|ciudadan)|\boac\b ~ Receptionist
netej|limpieza|limpiador|bugader|lavander|\bpiso?s\b|camarera de|gobernant|governant ~ Cleaner
xofer|conductor|chofer|repartid|camion|transportista|\bcamio|conduccio ~ Driver
magatzem|almacen|mozo|carretiller|logistic|reponedor|preparador\w* de pedidos|aprovisiona|mosso de magatzem|handler|\brampa\b ~ Warehouse Worker
paleta|albanil|construccio|pintor|fuster|carpinter|peo\b|peon\b|brigada|operari\w*.*(?:brigada|obres|via|serveis|poliv)|oficial (?:1a|2a|1|2|primera|segunda|d'ofici)|enterrador|sepulturer ~ General Laborer
operari|operador.*(?:produccio|maquin|planta)|produccio|fabrica|linea|costur|confeccion|matarif ~ Production Operator
tresorer|tesorer|intervent|comptab|contab|fiscal|tribut|recaptac|recaudac|auditor|nomin[ae]s?\b|gestio economic|gestion economic|economist|financ|finanz|control de gestion|controller|cobros|facturac|hisenda|hacienda ~ Accountant
advoca|abogad|juridic|\bdret\b|derecho|legal|lletrad|letrad|secretari\w*(?:[- ]| d'| de l')*(?:interven|ajuntament|d'administracio local)|notari|compliance|contractacio|contratacion ~ Legal Officer
recursos hum|\brrhh\b|\brh\b|seleccio|reclut|talent|personal docent|relaciones laborales|relacions laborals|formacio\b|formacion ~ HR Specialist
comunicacio|marketing|marqueting|publicid|redes sociales|xarxes socials|community|\bmedios\b|\bdigital\b|esdeveniment|eventos|protocol|relaciones publicas ~ Marketing Specialist
dissen|disen|grafic|creativ ~ Graphic Designer
turisme|turismo|viajes|agente de viajes|\bguia\b ~ Travel Agent
dependient|vendedor|venedor|tienda|botiga|cajer|caixer|campana (?:de )?(?:navidad|verano|black)|shop|store|visual merch|\bmoda\b|expert\w* (?:de )?venta|promotor|perfumer|azafat|asesor\w* de belleza ~ Retail Sales Associate
teleoperad|atencio\w* (?:al |a la )?(?:cliente|client)|customer|call.?center|contact.?center|servicio al cliente|gestor\w* telefon ~ Customer Service Representative
gestor\w* de clientes|banca|oficina bancaria|seguros|siniestros|director\w* de oficina ~ Bank Teller
compras|compres|comprador|procurement ~ Procurement Specialist
comercial|ventas|vendes|key account|captador|desarrollo de negocio|account|asesor\w* (?:inmobiliari|energ)|agente (?:inmobiliari|comercial)|delegad|promocio economic|promocion economic ~ Sales Representative
calidad|qualitat ~ Quality Inspector
quimic|processos|procesos ~ Laboratory Technician
planificac|planner|supply ~ Supply Chain Planner
consultor ~ Management Consultant
cap de projecte|jefe de proyecto|projectes|proyectos|project|\bprojecte\b|gestor\w* de proyecto ~ Project Manager
inspector ~ Quality Inspector
administrat|administrac|secretar|oficinist|auxiliar|\btag\b|\baux\b|tecnic\w* (?:superior|mitja|medi[oa]?|de gestio|gestio|especialist|auxiliar|de grau|especialitz|de suport|de grado|d'administracio)|gestor|registro|cos (?:superior|de|tecnic|administ|general)|cuerpo|escala|assessor|asesor|habilitac|tramit|oficial\b|personal de suport|titulat ~ Administrative Assistant
gerent|director|directiv|jef[ea]|\bcap\b|responsab|coordinad|encarreg|encargad|supervisor|regidor|sotscap|subdirec ~ Operations Manager
tecnic ~ Administrative Assistant
"""
RULES = [(re.compile(a.strip()), b.strip()) for a, b in (ln.split(" ~ ") for ln in _T.strip().splitlines())]
# where the workplace starts: "Administratiu a la Direccio General de la Policia" is a clerk, not a police officer
PLACE = re.compile(r"\s(?:(?:al|als|a la|a les|a l'|per a la|per al|per a l'|del|de la|de l')\s?(?=[A-ZÀ-Ý])|\().*")
LOCAL = re.compile(r"(?i)[àáèéíòóúïñç·]|\b(?:de|del|la|el|los|las|els|les|al|per|para|con|amb|en|i|y|beca\w*|becari\w*|pr[aá]cticas|campaña|campana|t[eé]cnic\w*|comercial|vendedor\w*|dependiente|operari\w*|mozo|m[eé]dic\w*|recepcionista|gestor\w*|jefe|auxiliar|administrativ\w*|responsable|limpieza|profesor\w*|analista|asesor\w*|agente|delegad\w*)\b|\w+(?:ci[oó]n?|[ae]dor[ae]?s?|er[oa]s?|ista|dad|tat)\b|^\W*d'")


@lru_cache(None)
def english(title):
    if not LOCAL.search(title) and "general" not in role_text_fixes.write_up(title)[2]:
        return title  # already English, and the shared writer knows it
    whole, short = simple(title), simple(PLACE.sub("", title.replace("’", "'")))
    return next((b for t in (short, whole) if len(t) > 3 for rx, b in RULES if rx.search(t)), title)


def simple(title):
    return re.sub(r"\s*[/(]\s*(?:a|o|as|os|es|ra|na|era|ora|oras|iva|ica|x|e)\b\)?", "", plain(title.replace("’", "'").replace("·", "")))
