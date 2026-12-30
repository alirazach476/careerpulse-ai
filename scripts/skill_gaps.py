"""Fill blank skills from the job title. Filled rows are marked in skills_source, so ad wording and AI text stay apart."""
import re

from fill_descriptions import fill
from pk_role_texts import WEAK, describe
from role_library import match

GENERAL = "Communication; Teamwork; Problem Solving; Time Management; Basic Computer Skills"
# titles the other libraries miss or misread (government posts, Urdu post names, non-English ads); first match wins
_T = r"""
\bjobs? 20\d\d$|initiativbewerbung|future opportunit|^test\b|screening test|req testing ~
\blectu|professor ~ Teaching; Subject Knowledge; Lesson Planning; Assessment; Communication
financial (?:counsel|rep) ~ Financial Guidance; Customer Service; Budgeting; Communication; Documentation
national account|account manager ~ Sales; Account Management; Negotiation; Customer Relations; CRM
collector|collections (?:spec|agent) ~ Debt Collection; Negotiation; Record Keeping; Customer Communication
monitoring (?:and|&) eval|\bm&e\b ~ Monitoring and Evaluation; Data Collection; Reporting; MS Excel
\bm\.?i\.?s\b|data ?base ~ Database Management; SQL; MS Excel; Reporting; Data Accuracy
moharir|muharir|muqaddam|stamp v|tameel|registration window|compiler|program organi|cumminity org ~ Record Keeping; Documentation; Public Dealing; Communication; Time Management
\b(?:dmo|smo)\b|chief medical consult|junior octor|pathologist|^pathology ~ Clinical Assessment; Diagnosis; Treatment Planning; Patient Care; Medical Records
contrat ~ Contract Management; Documentation; Negotiation; Attention to Detail
recluiter ~ Recruitment; Interviewing; Communication; Language Fluency
wiremen|\blvhv\b ~ Electrical Wiring; Fault Finding; Tool Handling; Safety Procedures
day care|child spec ~ Child Care; Safety; Communication; Patience; Activity Planning
health education ~ Public Health; Health Education; Community Outreach; Communication; Reporting
hydrolog ~ Hydrology; Data Collection; Field Work; Report Writing
entomolog|insect|agronom|horticult|plant prot|crop|soil|seed|agricultur|field man|fumigat|locust ~ Crop Science; Field Work; Data Collection; Pest Control; Record Keeping
^(?!.*(?:office boy|medical officer|driver|security|nurs|\blab|data|clerk|account|financ)).*(?:epidemiolog|malaria|\bhiv\b|\btb\b|public health|\bbcc\b|hygienist) ~ Public Health; Data Collection; Disease Monitoring; Reporting; Community Outreach
cardi[oa]log|endocrin|allerg|dermatolog|oncologist|periodont|ent special|eye special|anesthesiolog|anaesthetist|an[ae]*s?[eh]*[st]*[he]*[ts]*[ei]*s?t?ist\b|^an[ae]sthesia \(|intensive care|intensivist|pa?ediatrician|surgical & allied|\bmedical director|^registrar \(bs|gyn\w*logist|physician(?! (?:cod|support|pro)) ~ Clinical Assessment; Diagnosis; Treatment Planning; Patient Care; Medical Records
nurse practition|\bnp\b|physician assistant|advanced practice|^crna ~ Clinical Assessment; Patient Care; Treatment Planning; Medication Management; Documentation
\bcoder\b|coding|tumor regis|cancer regis|him cod|charge capture ~ Medical Coding; Medical Records; Regulatory Compliance; Accuracy; Healthcare Software
physiother|physical therap|psysio ~ Physical Therapy; Patient Assessment; Exercise Planning; Patient Education; Documentation
psycho|almoner|almuner|counsel(?:l?or)\b|therapist|grief ~ Counselling; Assessment; Empathy; Case Notes; Confidentiality
audiolog|prosth|perfusion|cardiac percus|lithotrip|neurodiag|optomet ~ Clinical Procedures; Medical Equipment; Patient Care; Record Keeping
x-?ray|radiograph|sonograph|\bmri\b|ct scan|nuclear medicine|ultrasound|imaging tech ~ Medical Imaging; Radiation Safety; Patient Positioning; Patient Care; Documentation
dispens|compunder|compounder|pharmac(?!olog) ~ Dispensing; Prescription Checking; Medicine Stock Control; Patient Guidance; Record Keeping
(?:technician|technologist).*(?:\blab|pathol|blood)|(?:\blab|pathol|blood).*(?:technician|technologist|attend|assist|scientist)|phlebotom ~ Laboratory Testing; Sample Handling; Equipment Handling; Infection Control; Record Keeping
technician.*(?:\bot\b|an\w*?sth|surg|\bmch\b|gyna|icu|cardi|dress|emerg|medical)|(?:\bicu\b|\bot\b|ecg|emergency|\bed\b|surgical).*(?:tech|assist|nurs)|^icu\b|paramed ~ Patient Care; Clinical Equipment; Infection Control; Emergency Support; Record Keeping
dental tech|dentor|dental assist ~ Dental Procedures; Dental Equipment; Infection Control; Patient Care
birth attend|\ba+ya\b|\bkhala\b|ward (?:boy|master|serv)|pfleg|medizinische fach|\bmfa\b|patient transport|transport aide|care navig|nursing attend ~ Patient Care; Hygiene; Patient Support; Record Keeping; Empathy
dead bod?y ~ Mortuary Procedures; Hygiene; Safe Handling; Record Keeping; Respectful Conduct
veterin|livestock|\bamve\b|\bmve\b|\bbull? ?lock|camel ?man|shepherd|\bsais\b|groom|milk test ~ Animal Care; Feeding and Handling; Health Checks; Hygiene; Record Keeping
extensionist ~ Animal Health; Farmer Outreach; Training; Record Keeping
forensic ~ Forensic Analysis; Evidence Handling; Laboratory Techniques; Report Writing; Attention to Detail
polygraph|investigat|special agent|intelligence ~ Investigation; Evidence Gathering; Interviewing; Report Writing; Confidentiality
prosecutor|solicitor|attorney|judicial|qazi|mufti|arbitrat|lawyer|legal|juriste|derecho|\bcounsel\b|gen cnsl|law officer|litigat ~ Legal Research; Legal Drafting; Case Management; Negotiation; Attention to Detail
baili?f|process serv|notice serv|ahlamd|nazir|court orderly|bulavi|piyada|barkand|barkund ~ Court Procedures; Serving Notices; Record Keeping; Punctuality; Communication
tehsildar|gardawar|tapedar|tapadar|patwari|jareeb|land comm|enumerat ~ Land Records; Land Measurement; Revenue Rules; Record Keeping; Public Dealing
imam|khatib|khadim|mo[az]+[ai]*n|muazzin|mozz?an|\bdaie\b|granthi|padri|religious ~ Religious Knowledge; Recitation; Community Guidance; Punctuality
qari|muallim|muddaris|madrass ~ Quran Recitation; Teaching; Classroom Management; Patience
bread mak|chapatti|laangri|langri|masalchi|cook|chef\b|food prep|pantry|dishwash|kitchen|catering|table girl ~ Food Preparation; Food Safety; Kitchen Hygiene; Teamwork; Time Management
\bbera\b|abdar|valet|bearer|waiter|waiting ~ Table Service; Customer Service; Hygiene; Teamwork
kitchen design ~ Kitchen Design; CAD Software; Measuring; Customer Service; Sales
hajjam|barber|makeup ~ Grooming Services; Hygiene; Tool Handling; Customer Care
mehtar|mehter|methar|sweep|clean|clene|farr?ash|khakroob|sanitary|mashki|common area att ~ Cleaning; Waste Handling; Hygiene; Reliability; Time Management
naib q|\bquli\b|\bcoo?ll?[iy]|\bcollie|\bhelpe|peon|orderly|office att|door keep|follower|switch ?board att ~ Office Support; Punctuality; Moving Files and Goods; Basic Record Handling; Courtesy
postm[ae]n|\bposter\b|mail proc|\bbill dist|sorter|record sart ~ Sorting; Delivery; Route Knowledge; Record Keeping; Reliability
ch?o[wv]+k?i?dar|gate serg|gate keep|sergeant|risaldar|dafedaar|ha[vw]aldar|\bnaik\b|lance nik|watchm|sepoy|constable|encroach|border pat|correction|police|lascar|armor|pma long ~ Security Duties; Discipline; Physical Fitness; Alertness; Incident Reporting
^member\b|chairm|chairp|vice che?an|\bpresident\b|director.? general|\bsvp\b|\bavp\b ~ Leadership; Strategic Planning; Policy; Budgeting; Decision Making
fire ?fight ~ Firefighting; Emergency Response; Physical Fitness; First Aid; Equipment Handling
valv?e?\W?m[ae]n|pump|watermas|oil ?man|greaser|line clear|spray|rod man|demolition|manpower|muawan|khalasi|hard man|workman|skill?ed|work ?man|wiper|levi man|field operation ~ Manual Work; Tool Handling; Equipment Care; Safety Procedures; Teamwork
fitter|tarkhan|carpent|\bmistr|taylor|engraver|molder|melter|plate mak|kamani|balloon mak|boilerm|rigger|schwei|钳工|zerspan|m[ée]tallurg|painter|polisher|upholst ~ Trade Skills; Hand and Power Tools; Measuring; Safety Procedures; Attention to Detail
diver\b|divers|diever|swimm ~ Swimming; Water Safety; Physical Fitness; Rescue Skills; First Aid
\bship\b|shipp|boatman|fleet|bulk car|tanker|syrang|\bdeck\b|marine|portman|captain|train conduct|loco|avionic|aviation ~ Transport Operations; Safety Procedures; Equipment Operation; Scheduling; Teamwork
\bsso|\bgso\b|grid|transmission|sub ?station|power tech|electro|elektro|[ée]lectri|koeltech|mechatron ~ Electrical Systems; Equipment Operation; Fault Finding; Maintenance; Safety Procedures
technik|t[ée]cnico.*manten|technicien|automati ~ Technical Maintenance; Fault Finding; Tool Handling; Safety Procedures
d/man|draws man|draftman|cart?iograph|tracer ~ Technical Drawing; Measuring; AutoCAD; Map or Plan Reading; Accuracy
geographic|\bgis\b ~ GIS Software; Spatial Analysis; Data Management; Map Production
surve(?:y|iy)|serveyor|over ?seer|\bmapper|measurer|hydrographic ~ Surveying; Measuring; Data Collection; Technical Drawing; Record Keeping
calligraph|drawing|craft master|dress (?:mak|des)|puppet|cutting master ~ Creative Skills; Craft Techniques; Tool Handling; Attention to Detail; Teaching
catalog|classifier|shelver|librar|collection|museum|conservat|skeleton prep|\bguides?\b|archiv ~ Cataloguing; Record Keeping; Collection Care; Research; Public Service
forest|wildlife|tracker|environment|climate|homologat ~ Environmental Knowledge; Field Work; Data Collection; Monitoring; Report Writing
clerk|secrat|proof read|\b[ul]\.?d\.?c\b|(?:lower|upper) div|junior scale|computer o\w*rat|data valid|secr[ea]+try|secretariat|ground? cum|documentation res ~ Typing; MS Office; Data Entry; Record Keeping; Filing
superint|s[up]+[er]+vis|inspectress|hostel ward ~ Supervision; Staff Coordination; Record Keeping; Problem Solving; Reporting
\blect|profes+or|insturct|pak studies|political sci|anthropol|\bpet\b|cadre|subject spec|demonstrat|\btgt\b|substitute|\bdean\b(?!')|defence & strat|master in|teacher ~ Teaching; Subject Knowledge; Lesson Planning; Assessment; Communication
rea?r?s?earch|microscop|bioinform|physicist|postdoc|post doc|recherche|scientif|economic|statistic|demograph ~ Research Methods; Data Analysis; Report Writing; Critical Thinking
personal banker|souscript|underwrit|doradca|insurance|appraiser|sachverst ~ Financial Products; Customer Service; Risk Assessment; Sales; Documentation
steuer|fiscal|contas|buchhalt|payable|treasur|financ|account(?:s|ing|ant)\b ~ Accounting; Financial Reporting; Tax Knowledge; MS Excel; Accuracy
interpret|int[ée]rprete|translat|linguist|language c|lanagauge ~ Language Fluency; Translation; Communication; Cultural Awareness
cr[eé]w|call(?:er)?\b.*female|teleoperador|atendimento|atenci[oó]n|kundenbet|support assist|call center ~ Customer Service; Communication; Problem Solving; Teamwork; CRM
\bventas?\b|vendas|vendite|verk[äa]uf|vertrieb|au[sß]endienst|neg[óo]cio|asesor|portabilidad|trabaja|销售|販売|美容顾问|point de vente|gestionnaire des v|associado|ambassador|b2b|asm\b ~ Sales; Customer Service; Communication; Negotiation; Target Achievement
epic app|epic an|workday|salesforce ~ Application Configuration; System Testing; User Support; Requirements Gathering; Troubleshooting
it-system|wirtschaftsinf|mainframe|troubleshoot|data ctr|netwoerk|threat intel|computer sci ~ IT Support; Networking; Troubleshooting; Systems Knowledge; Documentation
software eng\w+|developer(?!.*(?:sheranwala|engage)) ~ Programming; SQL; REST APIs; Debugging; Git
lagerlog|gro[sß]- und|warehouse|picker ~ Warehouse Work; Stock Control; Order Picking; Record Keeping; Teamwork
camer?a?man|boom boy|recording|videograph ~ Camera or Sound Operation; Shooting; Editing; Equipment Care; Teamwork
interviewer|observer|desk monitor ~ Data Collection; Interviewing; Observation; Accurate Recording; Communication
praktik|stage\b|ausbildung|duales|实习|校园|practicante|intern\b ~ Willingness to Learn; Communication; MS Office; Teamwork
b\.e\.|b\.sc ~ Engineering Knowledge; Technical Analysis; Problem Solving; Teamwork; Safety Procedures
planning|planner|plann?ification ~ Planning; Data Analysis; Coordination; Reporting; MS Excel
"""
OVER = [(re.compile(a.strip(), re.I), b.strip()) for a, b in (x.split(" ~", 1) for x in _T.strip().splitlines())]


def lookup(t, company="", pakistan=False):
    if (company and t.lower().startswith(company.lower()[:12]) and re.search(r"(?i)jobs? 20\d\d", t)) or OVER[0][0].search(t):
        return ""
    for rx, sk in OVER[1:]:
        if rx.search(t):
            return sk
    role, _, sk = describe(t)
    g = match(t) if pakistan and (not role or role in WEAK) else None  # this library knows government posts better
    return (g[2] if g else "") or sk or (fill(t, company)[2] if pakistan else "")


def add_skills(rows, pakistan=False):
    for r in rows:
        r["skills_source"] = ""
        if not r["skills"].strip():
            sk = lookup(r["job_title"], r["company"], pakistan)
            r["skills_source"] = "AI-written from the job title (the ad named no skills)" if sk else "AI-written general work skills (the title does not say enough)"
            r["skills"] = re.sub(r";\s*", "; ", sk or GENERAL)
