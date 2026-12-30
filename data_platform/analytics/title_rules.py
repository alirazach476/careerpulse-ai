"""Reads the job field and level from a job title with keyword rules.

Keywords cover English, Spanish, Catalan, Italian, French, German, Russian, Chinese, Japanese and Korean. The first match wins.
A title that matches nothing is 'Not classified': nothing is guessed. The trained classifier belongs to Phase 4.
"""
from __future__ import annotations

import re
import unicodedata

# (result, pattern, pattern that must not match)
FIELDS = [
    ('Cybersecurity', r'\b(cyber|cybersecurity|infosec|information security|security (engineer|analyst|architect|operations|researcher|consultant)|penetration test|pentest|soc analyst|ciberseguridad|cybersecurite)', None),
    ('Data and AI', r'\b(data (scien|engineer|analy|architect|model|platform|govern|manager|steward|annotat|warehouse)\w*|machine learning|ml engineer|mlops|deep learning|artificial intelligence|ai|genai|llm|nlp|computer vision|business intelligence|bi (developer|analyst|engineer)|analytics|big data|statistician|datos)\b', r'data entry'),
    ('Education', r'大學|大学|助理教授|\b(teacher|teaching|professor|lecturer|tutor|headmaster|headteacher|head teacher|early years|petite enfance|cover supervisor|faculty|instructor|curriculum|education|educator|academic|nursery|kindergarten|(primary|secondary|high|middle|elementary) school|docente|docent|profesor|professore|maestr|enseignant|professeur|lehrer|erzieher|professora|formateur|ricercator|universita|phd|doctoral|postdoc|contratt[io] di ricerca|assegn[io] di ricerca)', None),
    ('Healthcare', r'\b(nurse|nursing(?! home cook)|doctor|physician|medical|clinical|clinic|pharmac|therap|dental|dentist|surgeon|surgery|health|hospital|patient|caregiver|care (assistant|worker|coordinator|manager)|radiolog|radiograph|midwif|psycholog|psychiatr|veterinar|paramedic|phlebotom|cna|lpn|rn|enfermer|infermier|medic[oi]?|dirigente medico|fisioterap|farmac|infirmier|soignant|medecin|pfleg|arzt|krankensch|optometr|sanitari|auxiliar(es)? de enfermeria|hebamme|specialist registrar|speech.language|pathologist|porteur|auxiliaire de vie|aide.soignant|diet[ie]t|sonograph|lab technician|laboratory)', None),
    ('Software and IT', r'\b(software|developer|programmer|full.?stack|front.?end|back.?end|devops|sre|site reliability|cloud|web (dev|design|engineer|admin)|mobile (app|dev|engineer)|android|ios|java|javascript|python|php|dotnet|react|node|golang|ruby|c\+\+|qa (engineer|analyst|tester)|test automation|sdet|it (support|manager|specialist|technician|administrator|analyst|director|project|infrastructure|service|operations|consultant|engineer|officer)|system administrator|systems administrator|sysadmin|network (engineer|administrator)|database|solution(s)? architect|enterprise architect|technical support|help ?desk|desktop support|service desk|sap|salesforce|erp|computer|informatic|informatik|desarrollador|programador|sviluppatore|developpeur|entwickler|forward deployed|sistemas|servicenow|oracle)', None),
    ('Software and IT', r'\.net\b', None),
    ('Legal and compliance', r'\b(lawyer|attorney|legal|paralegal|counsel|solicitor|barrister|compliance|regulatory|judge|abogad|avvocat|juriste|avocat|jurist|rechts|juridic|notar)', None),
    ('Human resources', r'\b(human resources|hr|hrbp|rh|recruit|recruiter|talent|payroll|people (partner|operations|manager|business)|recursos humanos|risorse umane|ressources humaines|personal(referent|sachbearbeit))', None),
    ('Finance and insurance', r'\b(account(ant|ing|s)|audit|auditor|finance|financial|tax|treasury|bank|banking|credit|loan|actuar|investment|underwrit|insurance|economist|bookkeep|risk (analyst|manager)|contab|contador|finanz|comptab|buchhalt|tesorer|(financial|finance|business|credit) controller|controlling|wealth|equity|economic[oa]|teller|broker|claims)', None),
    ('Marketing, design and media', r'\b(marketing|brand|content|copywriter|social media|seo|graphic|(?<!civil )(?<!cad )(?<!3d )(?<!mechanical )(?<!electrical )(?<!piping )designer|(web|product|interior|visual|instructional|game|graphic|fashion|ux|ui) design|creative|ux|ui|communications?|public relations|media(?!the)|video|photograph|journalis|editor|animator|artist|advertis|diseno|comunicacion|comunicazione|redact|writer|producer|musician|stage manager|music|musica|actor|dancer|film)', r'design (engineer|verification)|(mechanical|electrical|chip|vlsi|rtl|asic|circuit|physical|structural|piping|civil) design'),
    ('Engineering', r'\b(engineer|engineering|engineers|mechanical|electrical|electronics|vlsi|asic|fpga|rtl|chip|semiconductor|embedded|firmware|hardware|aerospace|structural|ingenier|ingegner|ingenieur|engineur|architect|architetto|arquitect|tecnico progettista|robotic|autocad|cad\b(?!illac)|geolog|surveyor|enginyer)', None),
    ('Retail', r'\b((retail|store|grocery|seasonal) .{0,20}associate|sales associate|sales assistant|shop assistant)', None),
    ('Sales', r'\b(sales|account (executive|manager|director)|business development|seller|sdr|bdr|commercial|telesales|ventas|vendit|vendeu|vertrieb|comercial|commerciale?|relationship manager|key account|presales|pre-sales|partnership|real estate|service a la clientele|conseiller|vente|verkauf|agente)', None),
    ('Customer service', r'\b(customer|call cent|contact cent|client (service|support|success|advisor|relation)|support (specialist|representative|agent)|guest (service|relation|experience)|kundenservice|kundenberat|atencion al cliente|servizio clienti|receptionist|front desk|recepcion|empfang)', None),
    ('Hospitality and food', r'\b(chef(?!(/cheffe)? d(e|u|.)\b)|cook|kitchen|waiter|waitress|server|barista|bartender|restaurant|hotel|housekeep|food|beverage|catering|baker|dishwasher|hospitality|cocin|cuoc|camarer|cameriere|cuisin|serveu|koch|tourism|travel|crew member|steward|sommelier|butcher|pastry|barman)', None),
    ('Retail', r'\b(retail|store|cashier|merchandis|shop|boutique|stock associate|beauty advisor|key ?holder|verkaufer|magasin|tienda|fashion|visual merch|service colleague|team member|shift (leader|supervisor|manager))', None),
    ('Transport and logistics', r'\b(driver|logistic|warehouse|supply chain|delivery|courier|truck|forklift|transport|shipping|procurement|purchas|buyer|inventory|fleet|dispatch|material handler|freight|chauffeur|conductor|autista|conducent|fahrer|lager|logisti[ck]|almacen|magazzin|pilot|flight|cabin crew|aircraft|airport|sourcing|import|export|compras|cariste|package handler|postal|mail)', None),
    ('Security and public safety', r'\b(police|constable|guard|security|firefighter|fire|military|army|soldier|navy|air force|polici|polizia|bombero|vigil|patrol|detective|correction|prison|loss prevention|lifeguard|intelligence|agente de policia|agent de securite|wach)', None),
    ('Trades, production and maintenance', r'\b(electrician|plumber|mechanic|welder|technician|technicien|tecnic(?! de (gestio|gestion|administracio))|(?<!data entry )operator|operario|operaio|operai|machinist|carpenter|mason|painter|maintenance|production|manufacturing|assembl|fabricat|factory|plant|construction|labou?rer|foreman|installer|mantenimiento|manutenzione|maintien|monteur|mechatronik|elektr|operateur|peon|oficial|obra|site (manager|supervisor|engineer)|quality (control|inspector|technician|assurance)|hvac|helper|millwright|handwerk|fitter|jardiner|garden|landscap|cleaner|cleaning|chowkidar|mali|conserge|porter|interventions techniques|janitor|custodian|limpieza|pulizia|nettoyage|agent d.entretien|sweeper|equipment|brigada|ouvrier|soudeu|usineur|facilities|facility)', None),
    ('Science, research and farming', r'\b(scientist|research|biolog|chemist|chemical|physic|laborator|environment|agricultur|agronom|farm|forest|lab|r&d|ecolog|geograph|archaeolog|investigador|recherche|chercheu|chimi|quimic|wissenschaft)', None),
    ('Social care, community and sport', r'\b(social (work|service|care|educator)|support worker|community|counsel+or|youth|childcare|child care|care|volunteer|case manager|trabajador(a|/a)? social|treballador.{0,4} social|assistente sociale|assistant social|sozial|travail social|animateur|animador|monitor|educador|educatore|nanny|babysit|sport|coach|fitness|athlet|trainer|lifestyle)', None),
    ('Management and consulting', r'\b(product (manager|owner|lead|director|management)|project|program(me)? (manager|director|lead|coordinator)|scrum|agile|strateg\w*|consult(ant|ing)|business analyst|chief|ceo|cfo|cto|coo|general manager|managing director|vice president|transformation|operations|pmo|chef de projet|projekt|jefe|director|directeur|dirigente|head of|associate director|president|management|partner|(service|branch|area|regional|district|duty|assistant|department|unit) manager)\b', None),
    ('Administration and public office', r'\b(admin|administrat|administrador|clerk|secretar|office|assistant|typist|data entry|bibliotec|mediathe|coordinator|receptionist|stenograph|naib qasid|peon|aide|auxiliar|amministrativ|segretar|assistent|sachbearbeit|verwaltung|tecnic[oa]? de (gestio|gestion|administracio)|administratiu|gestor|gestion|gestionnaire|burokauf|funzionari|collaboratore|istruttore|bibliote|librar|archiv|officer|personal laboral|funcionari|tramitac|adjoint|agent administratif|mairie|profili professionali)', None),
    ('Software and IT', r'программист|разработчик|системный администратор|информационн|软件|軟體|程式|(软件|系统|前端)开发|前端|后端|プログラマ|ソフトウェア|システムエンジニア|(소프트웨어|웹|앱|게임|프로그램) ?개발|소프트웨어|프로그래머|전산', None),
    ('Data and AI', r'数据|數據|算法|人工智能|データ|데이터|인공지능', None),
    ('Healthcare', r'护士|護理|护理|照顧|照服|医|醫|藥|药|看護|介護|薬|간호|의사|요양|의료|약사|물리치료|안마사|врач|медиц', None),
    ('Education', r'教師|教师|老師|老师|教保|讲师|講師|教員|교사|강사|교수|보육|교육|учител|преподават', None),
    ('Engineering', r'инженер|технолог|конструктор|工程師|工程师|設計|エンジニア|技術|技术|엔지니어|기술|설계', None),
    ('Finance and insurance', r'會計|会计|財務|财务|審計|经理人|経理|회계|재무|бухгалт|экономист', None),
    ('Sales', r'業務|销售|銷售|営業|영업|판매', None),
    ('Retail', r'門市|店員|店员|收銀|零售|販売|매장', None),
    ('Hospitality and food', r'廚|厨|餐|調理|咖啡|旅館|酒店|ホテル|レストラン|조리|주방|바리스타|호텔|영양사', None),
    ('Transport and logistics', r'司機|司机|倉管|倉儲|物流|送貨|運輸|仓|采购|採購|ドライバ|運転|운전|배송|물류', None),
    ('Security and public safety', r'保全|保安|警|경비|보안|경찰|охран', None),
    ('Customer service', r'客服|客戶|客户|顧客|고객|상담', None),
    ('Administration and public office', r'行政|文員|秘書|助理|事務|人員|사무|행정|비서|비서|공무직', None),
    ('Trades, production and maintenance', r'操作|作業員|技工|技術員|生產|製造|清潔|清洁|維修|維護|製造|工場|미화|청소|생산|제조|조립|시설|정비|단순종사|용접|слесар|монтаж|электр|механик', None),
    ('Social care, community and sport', r'社工|幫傭|사회복지|돌봄|복지', None),
    ('Management and consulting', r'经理|經理|主管|总监|店長|マネージャ|팀장|매니저', None),
]
LEVELS = [
    ('Intern or trainee', r'\b(intern|interns|internship|internships|trainee|traineeship|apprentice|apprenticeship|stagiaire|stage(?! manager)|alternance|alternant|apprenti|werkstudent|praktikum|praktikant|ausbildung|becari[oa]|practicas|tirocin|stagista|working student|co-?op)\b', None),
    ('Director or executive', r'\b(chief|ceo|cfo|cto|coo|ciso|vp|svp|evp|avp|vice president|president|director|directeur|directrice|direttore|head of|managing director|general manager|dirigente)\b', None),
    ('Manager or lead', r'\b(manager|supervisor|foreman|team lead(er)?|lead|responsabile|responsable|leiter|jefe|jefa|gerente|chef de)\b', None),
    ('Senior', r'\b(senior|sr|principal|staff (software|engineer|scientist|data|product|machine|security|hardware|design|technical|ml|ai)|expert|snr)\b', None),
    ('Entry level', r'\b(junior|jr|entry[- ]level|graduate|fresher|fresh|new grad|early career|debutant|berufseinsteiger|associate (engineer|analyst|developer|consultant|software|product))\b', None),
]
AI = r"\b(ai|genai|artificial intelligence|machine learning|ml engineer|mlops|deep learning|llm|nlp|computer vision|generative)\b"
REMOTE = r"\b(remote|work from home|wfh|teletrabajo|homeoffice|home office|teletravail)\b"
HYBRID = r"\b(hybrid|hibrido|hybride)\b"

_F = [(a, re.compile(b), re.compile(c) if c else None) for a, b, c in FIELDS]
_L = [(a, re.compile(b), re.compile(c) if c else None) for a, b, c in LEVELS]
_AI, _REMOTE, _HYBRID = (re.compile(x) for x in (AI, REMOTE, HYBRID))


def plain(title: str) -> str:
    """lower case, Latin letters without accents; other alphabets stay as they are"""
    t = unicodedata.normalize("NFKD", title.lower())
    return unicodedata.normalize("NFC", "".join(c for c in t if not 0x300 <= ord(c) <= 0x36F))


def _first(rules: list, t: str, default: str) -> str:
    return next((a for a, yes, no in rules if yes.search(t) and not (no and no.search(t))), default)


def features(title: str) -> tuple[str, str, bool, bool, bool]:
    """(job field, level, title is about AI, says remote, says hybrid)"""
    t = plain(title)
    return (_first(_F, t, "Not classified"), _first(_L, t, "Not stated"), bool(_AI.search(t)), bool(_REMOTE.search(t)),
            bool(_HYBRID.search(t)))
