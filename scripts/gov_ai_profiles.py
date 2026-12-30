"""Longer AI-written role profiles for government institutions with no readable real ad.

General knowledge only: no vacancy, salary, number of posts or date is claimed, and every text opens by saying it is not an ad.
"""

# role = typical duties, separated by ";" | what such posts usually ask for
ROLES = {k: (d.split("; "), q) for k, d, q in (ln.split("|") for ln in """Accounts Officer|prepares bills, vouchers and monthly accounts; checks spending against the approved budget; reconciles bank and treasury balances; answers audit observations and keeps supporting records|a degree in commerce, accounting or finance, and knowledge of government financial rules
Computer Operator|enters and updates office records and databases; types letters, notes and reports; prepares spreadsheets and presentations; keeps backups and reports equipment faults|a degree or diploma in computer science or IT, with good typing speed and MS Office
Network / IT Administrator|keeps the local network, servers and internet service running; manages user accounts and access rights; installs updates and watches for security problems; gives first-line support to staff|a degree in computer science or IT; networking certificates and experience help
Stenotypist|takes dictation in shorthand; types letters, minutes and orders; keeps the officer's diary and files; handles calls and routine correspondence|intermediate education, a shorthand and typing test, and basic computer skills
Assistant Director (Administration)|supervises establishment, leave and service records; prepares cases, summaries and office orders; coordinates procurement, transport and security of the office; follows up on decisions with other departments|a master's degree or 16 years of education, and knowledge of service rules
Lower Division Clerk|receives, diaries and dispatches letters; opens and maintains files; types routine letters; traces papers for officers when needed|matric or intermediate, and a typing test
Legal Officer|drafts replies, agreements and legal opinions; follows the institution's cases in courts and tribunals; briefs outside counsel; checks rules and notifications before they are issued|an LLB, enrolment as an advocate, and some years of practice
Inspector (Field Compliance)|visits sites to check that rules and licences are followed; records findings and collects samples or evidence; issues notices as the law allows; writes inspection reports and follows up on corrections|a degree in a relevant subject, fitness for field work and clear report writing
Sub Engineer|supervises daily work at the site; takes measurements and keeps the measurement book; prepares simple estimates and drawings; checks materials against the specification|a three-year Diploma of Associate Engineering in the relevant trade
Assistant Engineer (Civil)|plans and supervises construction and repair works; checks designs, estimates and contractor bills; inspects quality at the site; reports progress to the project head|a BSc in civil engineering and registration with the Pakistan Engineering Council
Librarian|catalogues and classifies books and journals; manages lending and digital resources; helps readers find material; prepares purchase lists and stock checks|a master's degree or BS in library and information science
Senior Scale Stenographer|takes dictation at speed and prepares confidential letters; drafts minutes of meetings; manages appointments and files of a senior officer; tracks replies that are due|a bachelor's degree, a shorthand and typing test, and discretion
Teacher|plans and gives lessons under the approved syllabus; marks work and keeps attendance and results; supports pupils who need extra help; meets parents and takes part in school activities|a degree in the subject and a teaching qualification such as B.Ed
Town Planner|prepares land-use and housing scheme plans; checks private schemes against the planning rules; uses maps and GIS to study growth and traffic; presents proposals to the authority|a degree in city and regional planning, and registration with the planners' council
Building Inspector|inspects buildings under construction against the approved plan; reports illegal construction and encroachment; serves notices and keeps site records; helps with completion certificates|a diploma or degree in civil engineering or architecture
Regulatory Affairs Officer|reviews applications for registration, licences or approvals; checks that regulated parties meet the rules; drafts guidelines and decisions; keeps the public register up to date|a degree in law, public policy or the regulated field
Assistant Controller of Examinations|prepares date sheets, centres and supervisory staff lists; arranges the safe movement of question papers and scripts; oversees marking and results; deals with rechecking and unfair-means cases|a master's degree, and experience in examinations or education administration
Data Entry Operator|enters forms and records in the database; compares entries with the source documents and corrects errors; prints lists and reports; keeps scanned copies in order|intermediate education, fast and accurate typing, and basic computer skills
Civil Judge's Reader|prepares the daily cause list; keeps the case files and records dates and orders; calls cases and informs the parties of the next date; prepares monthly statements|a bachelor's degree, computer typing, and knowledge of court procedure
Law Clerk / Research Assistant|researches statutes and case law; writes short briefs on pending cases; checks citations in draft judgments and opinions; keeps research files|an LLB with a good academic record, and strong legal writing
Process Server|delivers summons, notices and orders of the court; records how and when each was served; returns served papers to the court on time; reports wrong addresses or refusals|matric education, local knowledge and willingness to travel
Investigation Officer|records complaints and statements; collects documents and other evidence; prepares the case file and findings; presents the case to the competent forum|a degree in law, criminology or a related subject, and careful record keeping
Lecturer|teaches degree classes and prepares course material; sets and marks examinations; guides students' projects; takes part in research and department work|a master's or MPhil degree in the subject; higher degrees are preferred at universities
Lab Engineer / Lab Instructor|sets up experiments and shows students safe use of equipment; maintains and calibrates instruments; keeps lab records and stock; assesses lab work|a degree in the relevant engineering or science subject
Monitoring and Evaluation Officer|sets indicators and data collection forms; visits projects and checks progress against the plan; analyses data and writes reports; suggests corrections to managers|a degree in economics, statistics, social sciences or development studies
Assistant Engineer (Mechanical)|plans maintenance of machinery, vehicles and plant; checks repair work and spare parts; prepares technical specifications for purchases; keeps safety and maintenance records|a BSc in mechanical engineering and registration with the Pakistan Engineering Council
Internal Auditor|checks payments, stores and payroll against the rules; reports weak controls and losses; follows up on earlier audit points; helps prepare for external audit|a degree in accounting or finance, or part-qualification as an accountant
Social Welfare Officer|registers and visits people who need support; connects them with shelters, aid and other services; keeps confidential case records; runs awareness sessions in the community|a degree in social work, sociology or psychology
Police Constable|carries out patrol, guard and traffic duty; helps at checkpoints and public events; assists in arrests and investigations; keeps duty records|matric or intermediate, set physical standards, and a written and running test
Assistant Sub-Inspector|registers complaints and helps investigate cases; leads small teams on patrol and raids; prepares case papers for court; supervises constables on duty|a bachelor's degree, set physical standards, and police training
Curator / Cultural Officer|cares for collections, manuscripts or exhibits; plans exhibitions, lectures and events; writes catalogues and labels; works with scholars and visitors|a degree in history, literature, fine arts or museum studies
Tourism Officer|helps visitors and runs information points; checks hotels and tour services against the rules; plans events and promotion; collects visitor data|a degree in tourism, hospitality or a related subject, and good communication
Training Coordinator|prepares training calendars and course material; arranges trainers, rooms and participants; collects feedback and test results; reports on training results|a degree in education, HR or a related subject, and organizing skills
Management Trainee Officer|rotates through the main departments; helps with analysis, reports and client files; learns policies and systems; completes assigned projects|a recent 16-year degree in business, finance or economics with good grades
Research Officer|collects and analyses data; reviews literature and policies; writes research papers and briefs; helps organize seminars|a master's or MPhil degree in the field, and statistical and writing skills
Storekeeper|receives goods and checks them against the order; issues items on approved demand; keeps stock registers; carries out physical stock checks|intermediate or a degree, and experience in keeping store records
Procurement Officer|prepares tender documents under the procurement rules; publishes tenders and arranges bid opening; prepares comparative statements; manages contracts and deliveries|a degree in business, commerce or supply chain, and knowledge of public procurement rules
Agriculture Officer|advises growers on seed, fertilizer and pest control; runs field trials and demonstrations; collects crop data; inspects quality and reports problems|a BSc (Hons) in agriculture
Labour Officer|checks working conditions and wages at workplaces; hears complaints and helps settle disputes; keeps records of inspections; explains labour law to workers and employers|a degree in law, social sciences or public administration
Customer Services Officer|receives applications and answers questions; explains procedures and required documents; records complaints and follows them up; keeps service records|a bachelor's degree, good communication and basic computer skills
Section Officer|examines cases and prepares notes for decision; drafts letters, summaries and notifications; keeps track of court and parliamentary matters; supervises the section's staff|a bachelor's degree or higher, usually through a competitive examination
Medical Officer|examines and treats patients; keeps medical records; refers serious cases to hospitals; supports public health campaigns|an MBBS, a completed house job and a valid medical council licence
Staff Nurse|gives nursing care and medicines as prescribed; watches patients and records vital signs; helps doctors with procedures; keeps the ward clean and stocked|a nursing diploma or BSc in nursing and a valid nursing licence
Pharmacist|dispenses medicines and checks prescriptions; controls storage and expiry dates; keeps records of controlled drugs; advises patients and staff|a Pharm-D and registration with a pharmacy council
Medical Laboratory Technologist|collects and tests samples; runs and calibrates lab equipment; records and reports results; follows safety and quality rules|a degree or diploma in medical laboratory technology
Planning Officer|prepares development schemes and project papers; collects data on needs and costs; follows approvals and releases of funds; reports on progress|a degree in economics, development studies or public administration
Assistant Engineer (Electrical)|supervises electrical installation and maintenance; checks load, safety and drawings; prepares estimates and specifications; keeps test records|a BSc in electrical engineering and registration with the Pakistan Engineering Council
Civilian Technician|operates and repairs workshop equipment; follows technical drawings and safety rules; keeps job records; helps test finished work|a technical diploma or trade certificate
Branch Banking Officer|serves customers and opens accounts; checks documents and transactions; explains products; follows banking and anti-money-laundering rules|a bachelor's degree in business, commerce or finance
Credit Officer|collects and checks loan applications; studies financial statements and security; prepares credit proposals; follows up on repayments|a degree in finance, commerce or business
Software Developer|builds and maintains web and office applications; writes tests and fixes errors; works with databases; documents the system for users|a degree in computer science or software engineering, and programming experience
Mines Inspector / Geologist|visits mines and checks safety and production records; studies geological maps and samples; investigates accidents; advises on safe working|a degree in mining engineering or geology
Forest / Wildlife Officer|patrols and protects forests and wildlife; plans planting and conservation work; acts on illegal cutting and hunting; works with local communities|a degree in forestry, wildlife or environmental science
Assistant Professor|teaches and designs courses; supervises student research; publishes research; serves on academic committees|a PhD in the subject, under the Higher Education Commission's criteria
Assistant Registrar|handles admissions, enrolment or academic records; prepares meeting papers and notifications; answers students' and departments' requests; keeps statutes and rules up to date|a master's degree and experience in university administration""".split("\n"))}

BISE = "Conducts the matric and intermediate examinations of its area, registers candidates, affiliates schools and colleges, and issues results and certificates."
COLLEGE = "A public college that teaches intermediate and degree classes under the Punjab Higher Education Department."
PUBLIC_PROC = "Regulates public buying: it sets procurement rules, watches how public bodies follow them, and publishes tenders."
DEVAUTH = "Plans and controls development in its area: land use, housing schemes, building control, roads and basic services."
ABOUT = dict(ln.split("=", 1) for ln in f"""AJK Board of Investment=Promotes investment in Azad Jammu and Kashmir and helps investors with projects and approvals.
AJK Council=A constitutional body that links the governments of Pakistan and Azad Jammu and Kashmir.
AJK Election Commission=Organizes elections and keeps the electoral rolls in Azad Jammu and Kashmir.
AJK Food Authority=Sets and enforces food safety standards in Azad Jammu and Kashmir.
AJK Public Procurement Regulatory Authority={PUBLIC_PROC}
AJK Small Industries Corporation=Supports small and cottage industries in Azad Jammu and Kashmir.
BISE Mirpur AJK={BISE}
Mirpur Development Authority={DEVAUTH}
Muzaffarabad Development Authority={DEVAUTH}
The Azad Jammu & Kashmir University of Bhimber=A public university in Bhimber that teaches degree programmes and carries out research.
Balochistan Judicial Academy=Trains judges, court staff and other legal professionals in Balochistan.
Balochistan Service Tribunal=Hears appeals of Balochistan's civil servants about their terms of service.
Balochistan Textbook Board=Prepares and publishes school textbooks for Balochistan.
Accountability Courts=Special courts that try corruption cases under the national accountability law.
Aiwan-i-Iqbal=A complex in Lahore dedicated to Allama Iqbal, used for cultural and official events.
Banking Courts=Special courts that decide loan recovery and other cases between banks and their customers.
Competition Appellate Tribunal=Hears appeals against decisions of the Competition Commission of Pakistan.
Cotton Board=A federal body concerned with cotton policy and standards.
Council of Common Interests=A constitutional forum where the federation and the provinces decide shared policy matters.
Customs Appellate Tribunal=Hears appeals against decisions of customs authorities.
Department of Stationery and Forms=Buys, stores and supplies stationery and printed forms for federal offices.
Directorate General Munitions Production=Works on defence production and related supplies under the federal government.
Directorate of Health Services (Azad Kashmir)=Runs public health services and health facilities in Azad Jammu and Kashmir.
Directorate of Workers' Education=Provides education and training for workers and trade union members.
Environmental Protection Tribunal Islamabad=Hears cases and appeals under the environmental protection law.
Implementation Tribunal for Newspaper Employees=Deals with the implementation of wage awards for newspaper employees.
Indigenous Research and Development Agency (formerly STEDEC)=Helps bring locally developed technology and research products to use.
Intelligence Bureau Division=The federal division for the country's civilian intelligence service. Its real posts are not usually described in public.
Inter Boards Coordination Commission=Coordinates the examination boards, and handles equivalence and attestation of school certificates.
Inter-Services Intelligence=Pakistan's inter-services intelligence agency. Its real posts are not usually described in public.
Inter-Services Public Relations=The media and public relations wing of the armed forces.
Lakhra Coal Development Company=A public company set up to develop coal mining in the Lakhra field in Sindh.
National Book Foundation=Publishes affordable books and promotes reading.
National Commission for Minorities=Works on the rights and concerns of religious minorities.
National Economic Council=A constitutional body that reviews the economy and approves national development plans.
National Fertilizer Development Centre=Collects data and advises on the use and supply of fertilizer.
National Finance Commission=A constitutional body that recommends how federal revenue is shared with the provinces.
National Institute of Science and Technical Education=Trains teachers and develops curricula in science and technical education.
National Police Bureau=Supports police research, statistics, standards and coordination between police forces.
National Security Council=A high-level forum for advice on national security matters.
Pak Iran Investment Company=A joint investment company of Pakistan and Iran that finances projects in Pakistan.
Pakistan Audit and Accounts Academy=Trains officers and staff of the audit and accounts service.
Pakistan Bar Council=The elected national body of lawyers; it regulates the legal profession and legal education.
Pakistan Cotton Standards Institute=Works on cotton grading, classing and quality standards.
Pakistan Institute of International Affairs=A research institute in Karachi for the study of international relations.
Pakistan Land Port Authority=Manages and coordinates operations at Pakistan's land border crossing points.
Pakistan Nursing and Midwifery Council=Registers nurses and midwives, and sets standards for their education and practice.
Pakistan Poverty Alleviation Fund=Funds community development, livelihoods and small loans through partner organizations.
Pakistan Sovereign Wealth Fund=A state fund set up to hold and manage public assets.
Power Holding (Private) Limited=A state company that holds debt of the power sector.
Quaid-i-Azam Academy=Supports research and publications on Quaid-i-Azam and the Pakistan Movement.
Social Media Protection and Regulatory Authority=A federal body for the regulation of social media and online safety.
Supreme Judicial Council=A constitutional body that inquires into the conduct of superior court judges.
Trust for Voluntary Organizations=Gives grants and support to voluntary and community organizations.
Urdu Dictionary Board=Compiles and publishes the comprehensive Urdu dictionary.
Gilgit-Baltistan Assembly=The elected legislature of Gilgit-Baltistan, supported by its secretariat.
Local Government and Rural Development Department Gilgit-Baltistan=Oversees local councils and rural development works in Gilgit-Baltistan.
Administration Department Khyber Pakhtunkhwa=Manages government offices, housing, transport and general services for the province.
Anti-Corruption Establishment Khyber Pakhtunkhwa=Investigates corruption complaints against public servants of the province.
BISE Dera Ismail Khan={BISE}
BISE Kohat={BISE}
BISE Mardan={BISE}
Housing Department Khyber Pakhtunkhwa=Plans and develops housing schemes for government employees and the public.
Kaghan Development Authority=Plans development and tourism facilities in the Kaghan valley, and controls building there.
Khyber Pakhtunkhwa Public Procurement Regulatory Authority={PUBLIC_PROC}
Khyber Pakhtunkhwa Textbook Board=Prepares and publishes school textbooks for Khyber Pakhtunkhwa.
Provincial Assembly of Khyber Pakhtunkhwa=The elected legislature of the province, supported by its secretariat.
Capital City Police Lahore=Responsible for law and order, investigation and public safety in Lahore.
City Traffic Police Lahore=Manages traffic, enforces traffic law and issues driving licences in Lahore.
City Traffic Police Multan=Manages traffic, enforces traffic law and issues driving licences in Multan.
Dera Ghazi Khan Development Authority={DEVAUTH}
Government Associate College Kasur={COLLEGE}
Government Associate College for Women Khudian Khas, Kasur={COLLEGE}
Government Associate College for Women, Kot Lakhpat={COLLEGE}
Government Associate College for Women, Sharaqpur Sharif, Sheikhupura={COLLEGE}
Government College for Women Gulberg={COLLEGE}
Government Degree College of Special Education, Bahawalpur=A public college for students with special educational needs in Bahawalpur.
Murree Development Authority={DEVAUTH}
Police Training College Lahore=Trains recruits and serving officers of the Punjab Police.
Punjab Mental Health Authority=Oversees mental health care standards and patients' rights in Punjab.
BISE Hyderabad={BISE}
BISE Mirpurkhas={BISE}
Benazir Bhutto Shaheed Human Resource Research and Development Board=Runs skills training for young people in Sindh through training partners.
Board of Intermediate Education Karachi=Conducts the intermediate examinations in Karachi and issues results and certificates.
Human Settlement Department Sindh=Works on housing, informal settlements and land regularization in Sindh.
Inter Provincial Coordination Department Sindh=Coordinates Sindh's position on matters shared with the federation and other provinces.
Karachi Fisheries Harbour Authority=Runs fish harbour facilities in Karachi for fishing boats, auction and processing.
Lyari Development Authority={DEVAUTH}
Provincial Local Government Commission Sindh=Oversees and inspects local councils in Sindh.
Sehwan Development Authority={DEVAUTH}
Sindh Board of Technical Education=Conducts technical and vocational examinations in Sindh and issues diplomas and certificates.
Sindh Child Protection Authority=Protects children at risk in Sindh and coordinates child protection services.
Sindh Coal Authority=Supports the development of Sindh's coal resources.
Sindh Commission for Protection of Journalists and other Media Practitioners=Deals with complaints and protection of journalists and media workers in Sindh.
Sindh Commission on the Status of Women=Reviews laws and policies and works for women's rights in Sindh.
Sindh Educational Endowment Fund=Provides scholarships to students of Sindh.
Sindh Mental Health Authority=Oversees mental health care standards and patients' rights in Sindh.
Sindh Persons with Disabilities Protection Authority=Protects the rights of persons with disabilities in Sindh and coordinates services for them.
Sindh Public Procurement Regulatory Authority={PUBLIC_PROC}
Sindh Small Industries Corporation=Supports small industries and crafts in Sindh through estates, training and sales outlets.
Thar Coal and Energy Board=Guides the development of Thar coal and related energy projects.
Town Municipal Corporations of Karachi=The town councils of Karachi; they look after local streets, parks, drains and other municipal services.""".split("\n"))


def profile(name, title, summary):
    """Full text for one AI-written row; the short summary is kept when the role is not in the list."""
    duties, asks = ROLES.get(title, (None, None))
    parts = ["AI-written profile of a typical post, not a real vacancy.", f"About {name}: {ABOUT[name]}" if name in ABOUT else "", f"Role: {title}. {summary}"]
    if duties:
        parts += ["Typical duties:\n" + "\n".join(f"- {d[0].upper()}{d[1:]}" for d in duties), f"Usually asked for: {asks}."]
    return "\n".join(x for x in parts if x)
