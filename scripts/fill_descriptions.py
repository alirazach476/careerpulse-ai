"""AI-written text (Claude) for rows that still have no description. fill(title, employer) -> (kind, text, skills).
kind "role": the listing names a job. kind "notice": it is only a headline ("X Lahore Jobs 2026"), so the text says that no job title was given."""
import re

from newspaper_roles import L, W, describe

HEADLINE = re.compile(r"(?i)\bjobs? 20\d\d|\bwalk$|^\(onsite\)$|\(PIC$|computer based tests|career opportunity")
ROLE = {r[0]: r for r in W + L}
USE = [  # titles the matcher cannot place, or places badly -> role
    (r"^(ACCA|CA) Trainee", "Accounts / Finance Officer"), (r"Mentorship|DAE Trainee", "Intern / Trainee"), (r"^iOS|Kotlin|Site Reliability|^Automation Engineer|Automation Test|Software QA", "Software Developer"),
    (r"Dealer Development|Lead Generation|Email Marketer", "Marketing Officer"), (r"Car Hauling Broker", "Sales Officer"), (r"Health Care Assistant", "Ward Attendant"), (r"Game Design|^Actor|Singer", "Photographer / Video and Graphics Designer"),
    (r"(FCPS|MD / MS|Fellowship) ?Training|\((Diploma|MD / MS)\)", "Postgraduate Medical Trainee"), (r"^Lascar", "Police, Army or Uniformed Staff"), (r"Tally Checker", "Storekeeper / Logistics Officer"),
    (r"Embroidery Puncher", "Carpenter, Mason, Painter or Plumber"), (r"Daily Wage|All Rounders", "General Labourer"), (r"Switch Board", "Electrician / Electronics Technician"), (r"^AM \(Planning", "Manager / Supervisor"),
    (r"following Disciplines", "Intern / Trainee"), (r"^(Pathology|Radiology)$", "Specialist / Consultant Doctor"), (r"^Inspector Piling|^Civil \(Technical", "Sub Engineer / Technical Supervisor"), (r"^Medical Record Review", "Medical Officer"),
    (r"Invigilat", "Examination Officer / University Administrator"), (r"^Arts & Design", "University Faculty"), (r"^AD FA&R", "Accounts / Finance Officer"), (r"^Perfume", "Sales Officer"), (r"Field Force", "Officer / Executive"),
]
OWN = {"Actor": ("Plays a character in recorded or live drama.", "Learns scripts and rehearses scenes;Performs under the director's guidance;Works with costume, camera and sound teams", "Acting ability, usually shown in an audition", "Acting; Script Memorisation; Communication; Teamwork"),
       "Embroidery Puncher": ("Turns artwork into stitch files for computerised embroidery machines.", "Digitises designs in embroidery software;Sets stitch type, density and colour order;Checks samples and corrects the file", "Experience with embroidery digitising software", "Embroidery Digitising; Wilcom or similar; Attention to Detail; Textile Knowledge"),
       "Tally Checker": ("Counts and checks cargo as it is loaded or unloaded.", "Counts packages and compares them with documents;Records shortages or damage;Passes tally sheets to the office", "Matric with basic record keeping", "Cargo Counting; Record Keeping; Attention to Detail"),
       "Onsite Car Hauling Broker": ("Arranges vehicle transport between customers and carriers.", "Contacts customers and quotes prices;Finds carriers and books loads;Follows deliveries and updates records", "Good spoken English and sales or logistics experience", "Sales; Negotiation; Logistics Coordination; Communication")}
KINDS = [  # employer kind | pattern | what such employers do | roles they commonly hire
    ("a school or educational institute", r"school|college|academy|university|language cent|education (comm|and prof)|atfal|MOFEPT|UOB|FJWU", "It teaches students or manages education.", "teachers or lecturers, administrative staff, computer operators and support staff"),
    ("a health-care employer", r"health(?!y)|(?<!consultancy )clinic|dental|hospitals?\b|medical univ|cardiolog|pharma|NHSRC", "It provides health services or medical products.", "doctors or nurses, technicians, pharmacists, receptionists and support staff"),
    ("a medical billing company", r"medical coding|\bRCM\b|billing", "It handles insurance claims and billing for medical practices.", "medical billers, coders, accounts-receivable callers and team leads"),
    ("a power, gas or energy body", r"electric|LESCO|QESCO|TESCO|power|gas pipe|SNGPL|petroleum|LVHV|voltaic", "It supplies or manages energy.", "engineers, sub engineers, linemen or technicians, meter readers and office staff"),
    ("a government body", r"ministry|department|authority|commission|NAVTTC|bait ul mal|printing corporation|public sector|civil judge|staff welfare|KPT|port trust|HEC|MOHR|CDA|tourism internship|national grid|KPPSC", "It carries out public duties under government rules.", "officers, assistants, computer operators, clerks, technicians, drivers and naib qasids"),
    ("an IT or digital agency", r"digital|tech\b|labs|IT (solution|consult)|kodestra|kommerce|ecom|techrush|software", "It provides software, online marketing or e-commerce services.", "developers, designers, digital marketers, sales executives and project coordinators"),
    ("a call-centre or outsourcing company", r"outsource|dispatch", "It handles customers, sales or back-office work for other businesses.", "customer support representatives, sales agents, dispatchers, quality analysts and team leads"),
    ("a travel, immigration or study-abroad consultancy", r"travel|immigration|overseas education", "It advises people on travel, visas or study abroad.", "counsellors, visa officers, sales executives and receptionists"),
    ("an accounting or business-services firm", r"accountax", "It keeps accounts and handles taxes for clients.", "accountants, bookkeepers, tax assistants and client-service officers"),
    ("a recruitment firm", r"human resource", "It finds staff for other employers.", "recruiters, HR officers, coordinators and data-entry staff"),
    ("a property or construction business", r"real estate|developer|architect|engineering|cement", "It designs, builds or sells property, or makes building materials.", "engineers, site supervisors, sales executives, accountants and office staff"),
    ("a hospitality, beauty or entertainment business", r"hospitality|spa|entertainment|flavou?r|limelite", "It serves guests, clients or audiences.", "customer-service staff, trained service providers, supervisors, cashiers and marketing staff"),
    ("a trading, retail or manufacturing business", r"perfume|gloves|honda|trading|print|chem|enterprises|company|corporation|group|life ?style", "It makes, buys or sells goods.", "sales staff, accountants, store and warehouse staff, machine operators and supervisors"),
]


def _text(summary, duties, need):
    return f"{summary}\nTypical duties:\n" + "\n".join("- " + d for d in duties.split(";")) + f"\nUsually asked for: {need}."


def fill(title, employer):
    if HEADLINE.search(title):
        if re.search(r"(?i)computer based tests", title):
            return "notice", "This listing is a test schedule published by the commission, not a vacancy. Candidates who already applied sit a computer-based test on the dates given.", ""
        if re.search(r"(?i)internship program", title):
            return "notice", "The listing announces an internship programme and gives no further details.\nInterns in such programmes usually assist a team, complete short assignments and attend training.", "Communication; MS Office; Willingness to Learn"
        text = re.sub(r"(?i)\bjobs? 20\d\d.*$", "", title) + " " + employer
        kind = next(((k, w, r) for k, p, w, r in KINDS if re.search(rf"(?i)(?<![A-Za-z])(?:{p})", text)), None)
        head = f"This is a hiring notice for {employer}. The listing gives only the employer's name, so the actual vacancies are not known."
        if not kind:
            return "notice", head + "\nThe name does not show what kind of business it is. Open the link, or contact the employer, for the job titles and requirements.", ""
        return "notice", f"{head}\nFrom its name it appears to be {kind[0]}. {kind[1]}\nEmployers of this kind commonly hire {kind[2]}. These are examples, not confirmed vacancies.", ""
    if title == "Artist / Model / Singer":
        return "role", _text("Performs or models for drama, music or advertising projects.", "Rehearses and performs for camera or stage;Follows the director's or photographer's guidance;Works with costume, make-up and sound teams", "An audition or samples of earlier work"), "Performance; Communication; Teamwork"
    if title in OWN:
        s, d, n, k = OWN[title]
        return "role", _text(s, d, n), k
    name = next((r for p, r in USE if re.search(p, title, re.I)), None)
    if name:
        _, _, s, d, need, k = ROLE[name]
        s = s.replace("in {subject}", "in the assigned subject").replace("{subject}", "the assigned subjects")
        return "role", _text(s, ";".join(d), need), k
    g = describe(title, employer)
    if g:
        return "role", g[1], g[2]
    return "notice", "The listing gives too little detail to tell what the job is. Open the link for the full notice.", ""
