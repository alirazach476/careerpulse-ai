"""German job titles -> a plain English title the skill library knows. First match wins; used only to choose skills and AI text, the real title is kept."""
import re

_T = r"""
initiativbewerbung ~ Open application
augenoptik|optometrist ~ Optician
hörakust|hoerakust ~ Hearing aid audiologist
pflegefach|pflegehelfer|krankenpfleg|altenpfleg|gesundheits- und|pflegekraft|stationsleitung|pflege\b ~ Registered Nurse
rettungssanit|notfallsanit ~ Emergency Medical Technician
physiotherap ~ Physiotherapist
apothek|pharmazeut ~ Pharmacist
pharmaberater|pharmareferent ~ Medical Sales Representative
facharzt|oberarzt|assistenzarzt|chefarzt|\bärzt|\barzt ~ Doctor
medizinische[rn]? fachang|\bmfa\b|arzthelfer|plasma ~ Medical Assistant
laborant|\b[mb]ta\b|laborhelfer ~ Laboratory Technician
chemikant|pharmakant ~ Chemical Plant Operator
fachinformatiker|softwareentwick|anwendungsentwick|wirtschaftsinformat|entwickler ~ Software Developer
systemadministrat|it-administrat|netzwerkadmin|it-support ~ System Administrator
datenanaly|datenwissen ~ Data Analyst
steuerfach|steuerberat|referent.*steuer|wirtschaftsprüf ~ Tax Accountant
buchhalt|finanzbuch|bilanz ~ Accountant
controller|controlling ~ Financial Controller
rechtsanw|referendar|jurist|rechtsref|gesellschaftsrecht|insolvenz ~ Lawyer
bankkauf|bankberat|bankfiliale|privatkunden|finanzanlagen|vermögensber|beratungscenter ~ Bank Relationship Officer
versicherung ~ Insurance Advisor
personalref|personalsach|personalberat|recruiting ~ HR Officer
einkäufer|einkauf|beschaffung ~ Purchasing Officer
disponent|disposition|spedition|speditions ~ Logistics Coordinator
staplerfahrer ~ Forklift Operator
lkw|kraftfahrer|\bfahrer|kurier|zusteller|auslieferung ~ Truck Driver
lagerlogistik|lager|kommission|versand|logistik ~ Warehouse Worker
arbeitssicherheit|sicherheitsingen|brandschutz ~ Safety Officer
sicherheitsmitarb|wachdienst|werkschutz ~ Security Guard
bauleit|bauingen|hochbau|tiefbau|schlüsselfertig|fachplaner|polier ~ Civil Engineer
architekt ~ Architect
elektroingen|elektroplan ~ Electrical Engineer
elektro|elektriker|automatisierungstech|gebäudeautom|betriebstech ~ Electrician
kfz|baumaschinen|fahrzeugglas|autoglas|reifenmont|karosserie|landmaschinen ~ Auto Mechanic
mechatronik|instandhalt|fluggerät|servicetechnik|kältetech|kälteanlagen|anlagenmech|versorgungstech|industriemech|mechaniker|schlosser|monteur|montage ~ Maintenance Technician
schweiß|schweiss ~ Welder
zerspan|\bcnc|dreher|fräser|werkzeugmech|maschinenbedien|maschinenführ|anlagenführ|anlagenbedien|anlagenfahr|maschineneinricht|verfahrensmech ~ Machine Operator
qualitätsprüf|qualitätskontr|qualitätssich|prüffeld ~ Quality Inspector
entwicklungsingen|konstrukt|maschinenbau|prozessingen|ingenieur ~ Mechanical Engineer
produktion|fertigung|schichtleit|vorarbeiter ~ Production Worker
koch\b|köch|küche ~ Cook
hotelfach|rezeption|empfang ~ Hotel Receptionist
servicekraft|kellner|restaurantfach|barista|gastronom ~ Waiter
reinigung ~ Cleaner
filialleit|storeleit|marktleit|betriebsleitung.*optik ~ Store Manager
verkaufsberat|verkäufer|verkauf|filiale|weihnachtsaush|einzelhandel ~ Sales Associate
vermietung ~ Rental Agent
außendienst|aussendienst|vertrieb|direktvertrieb|kundenberat|verkaufsleit ~ Sales Representative
kundenservice|kundenbetreu|kundendienst ~ Customer Service Representative
projektleit|projektmanag ~ Project Manager
bürokauf|büromanag|industriekauf|außenhandel|kaufleute|kaufm[aä]nn|kauffrau|sachbearbeit|teamassist|assistenz|innendienst|sekretär ~ Administrative Assistant
redakteur|öffentlichkeitsarb ~ Content Writer
lehrbeauftr|dozent|erzieher|lehrer ~ Teacher
wissenschaftliche|forschung ~ Research Assistant
teamleit|abteilungsleit|bereichsleit|gruppenleit|betriebsleit ~ Operations Manager
"""
RULES = [(re.compile(a.strip(), re.I), b.strip()) for a, b in (ln.split(" ~ ") for ln in _T.strip().splitlines())]


def english(title):
    return next((b for rx, b in RULES if rx.search(title)), title)
