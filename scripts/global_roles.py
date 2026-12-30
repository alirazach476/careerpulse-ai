"""Generic role texts written by AI (Claude) for listed companies with no real ad found. They describe a typical role in that kind of business, never a vacancy at the company."""

ROLES = {k: (d, s) for k, d, s in (x.strip().split(" | ") for x in """
Retail Sales Associate | Greets customers, helps them find and choose products, keeps shelves filled and tidy and processes sales and returns. Works to store targets and follows cash-handling and safety rules. | Customer Service; Product Knowledge; Point of Sale; Merchandising; Communication
Store Manager | Runs daily store operations, plans staff schedules, controls stock and shrinkage and coaches the team to reach sales and service targets. | Team Leadership; Sales Management; Inventory Control; Scheduling; Customer Service
Stock and Fulfilment Associate | Unloads deliveries, moves stock to shelves, picks online orders and keeps stock records accurate. | Inventory Handling; Order Picking; Handheld Scanners; Attention to Detail; Safety Procedures
Merchandise Planner | Forecasts demand, plans product ranges and stock levels and reviews sales results with buyers and stores. | Demand Forecasting; MS Excel; Retail Analytics; Inventory Planning; Reporting
Restaurant Team Member | Takes orders, prepares food to standard recipes, serves guests and keeps work areas clean under food-safety rules. | Food Safety; Customer Service; Cash Handling; Teamwork; Time Management
Restaurant Manager | Leads each shift, trains and schedules staff, controls food and labour cost and keeps service, cleanliness and safety at the required level. | Team Leadership; Food Safety; Cost Control; Scheduling; Customer Service
Cook | Prepares ingredients and cooks menu items to recipe, checks quality and temperature and keeps the kitchen clean and stocked. | Food Preparation; Food Safety; Kitchen Equipment; Time Management; Teamwork
Front Desk Agent | Checks guests in and out, handles bookings and payments, answers questions and resolves complaints. | Customer Service; Reservation Systems; Cash Handling; Communication; Problem Solving
Housekeeping Attendant | Cleans and prepares rooms and public areas, restocks supplies and reports maintenance problems. | Cleaning Standards; Attention to Detail; Time Management; Safety Procedures
Registered Nurse | Assesses patients, gives medication and treatment as ordered, records care and works with doctors and families on the care plan. A nursing licence is normally required. | Patient Care; Medication Administration; Electronic Health Records; Clinical Assessment; Communication
Medical Assistant | Prepares patients for examination, takes vital signs, supports clinicians and keeps records and appointments in order. | Vital Signs; Patient Care; Electronic Health Records; Scheduling; Infection Control
Physical Therapist | Assesses movement problems, plans and delivers therapy and records patient progress. A professional licence is normally required. | Patient Assessment; Rehabilitation; Treatment Planning; Documentation; Communication
Patient Services Representative | Registers patients, checks insurance details, books appointments and answers questions by phone and in person. | Customer Service; Medical Terminology; Scheduling; Data Entry; Communication
Research Assistant | Collects and analyses data, runs experiments or surveys, keeps records and helps prepare papers and reports. | Research Methods; Data Analysis; Statistics; Report Writing; MS Office
Assistant Professor | Teaches courses, supervises students, carries out research and takes part in department work. | Teaching; Research; Academic Writing; Student Supervision; Presentation Skills
Academic Program Coordinator | Organises courses, events and student records, answers student questions and supports teaching staff. | Administration; Scheduling; Student Services; MS Office; Communication
Teacher | Plans and delivers lessons, assesses progress, manages the classroom and keeps in touch with parents. | Lesson Planning; Classroom Management; Assessment; Communication; Subject Knowledge
Early Childhood Teacher | Cares for young children, plans play and learning activities, keeps children safe and reports progress to parents. | Child Care; Activity Planning; First Aid; Communication; Patience
Relationship Banker | Opens accounts, explains banking products, serves customers and refers them to lending or investment staff. | Customer Service; Banking Products; Sales; Compliance; Communication
Financial Analyst | Builds financial models, analyses results and trends and prepares reports for management decisions. | Financial Modelling; MS Excel; Forecasting; Reporting; SQL
Risk and Compliance Analyst | Reviews activity against laws and policies, assesses risk, documents findings and follows up corrective action. | Risk Assessment; Regulatory Compliance; Reporting; Data Analysis; Attention to Detail
Financial Advisor | Learns clients' goals, recommends suitable savings and investment plans and reviews them regularly. A licence is normally required. | Financial Planning; Investments; Client Relationships; Sales; Communication
Mortgage Loan Officer | Takes loan applications, checks income and credit, explains options and guides customers to closing. A licence is normally required. | Mortgage Lending; Credit Analysis; Sales; Compliance; Customer Service
Claims Representative | Investigates insurance claims, reviews cover and evidence, decides or recommends payment and keeps customers informed. | Claims Handling; Investigation; Negotiation; Customer Service; Documentation
Insurance Sales Agent | Finds prospects, explains policies, prepares quotes and services existing customers. A licence is normally required. | Sales; Insurance Products; Prospecting; Customer Service; CRM
Underwriter | Evaluates applications and risk data, sets terms and prices within guidelines and explains decisions to agents. | Risk Analysis; Underwriting; MS Excel; Decision Making; Communication
Management Consultant | Analyses business problems, interviews stakeholders, builds recommendations and supports clients in putting them into practice. | Problem Solving; Data Analysis; PowerPoint; Stakeholder Management; Project Management
Audit Associate | Tests financial records and controls, documents evidence and reports findings to the engagement team. | Auditing; Accounting Standards; MS Excel; Documentation; Attention to Detail
Business Analyst | Gathers requirements, maps processes, analyses data and works with technical teams to deliver improvements. | Requirements Gathering; Process Mapping; SQL; MS Excel; Stakeholder Management
Software Engineer | Designs, builds, tests and maintains software, reviews code and works with product and design teams. | Java; Python; SQL; REST APIs; Git; Software Testing
Data Analyst | Collects and cleans data, builds dashboards and explains trends to support decisions. | SQL; Python; Power BI; MS Excel; Statistics
Cloud Engineer | Builds and runs cloud infrastructure, automates deployment and monitors reliability, cost and security. | AWS; Azure; Terraform; Docker; Linux; CI/CD
Cybersecurity Analyst | Monitors alerts, investigates incidents, checks systems for weaknesses and helps improve security controls. | SIEM; Incident Response; Network Security; Vulnerability Management; Risk Assessment
IT Support Specialist | Resolves hardware, software and network problems, sets up accounts and devices and records support requests. | Technical Support; Windows; Networking; Ticketing Systems; Customer Service
Product Manager | Defines product goals, prioritises features with engineering and design and measures results after release. | Product Strategy; Roadmapping; User Research; Data Analysis; Agile
Account Executive | Finds and develops business customers, presents solutions, negotiates contracts and manages a sales pipeline. | B2B Sales; Negotiation; CRM; Presentation Skills; Account Management
Marketing Specialist | Plans campaigns, prepares content, manages channels and reports on results. | Digital Marketing; Content Creation; Campaign Management; Analytics; Communication
UX Designer | Researches user needs, creates wireframes and prototypes and refines designs from test results. | Figma; User Research; Wireframing; Prototyping; Usability Testing
Hardware Design Engineer | Designs and simulates chips or boards, reviews timing and power and supports testing in the lab. | Verilog; Circuit Design; Simulation; PCB Design; Lab Testing
Process Engineer | Improves production steps, analyses yield and quality data and introduces new equipment or materials. | Process Improvement; Statistical Process Control; Data Analysis; Root Cause Analysis; Lean
Clinical Research Associate | Monitors clinical trial sites, checks data and consent records and makes sure the study follows its protocol and regulations. | Clinical Trials; GCP; Site Monitoring; Documentation; Communication
Scientist | Plans and runs laboratory experiments, analyses results and reports findings to project teams. | Laboratory Techniques; Experimental Design; Data Analysis; Scientific Writing; Quality Procedures
Quality Assurance Specialist | Reviews records and processes against quality standards, investigates deviations and follows corrective action. | Quality Management; GMP; Auditing; Documentation; Root Cause Analysis
Production Operator | Runs production equipment, checks product quality, records output and follows safety procedures. | Machine Operation; Quality Checks; Safety Procedures; Teamwork; Attention to Detail
Maintenance Technician | Inspects, repairs and services equipment, finds the cause of faults and keeps maintenance records. | Preventive Maintenance; Electrical Troubleshooting; Mechanical Repair; Safety Procedures
Mechanical Engineer | Designs and tests mechanical parts and systems, prepares drawings and supports production. | SolidWorks; CAD; Mechanical Design; Testing; Problem Solving
Systems Engineer | Defines system requirements, integrates hardware and software and verifies performance through testing. | Systems Engineering; Requirements Management; Integration Testing; MATLAB; Documentation
Supply Chain Analyst | Analyses inventory, orders and supplier performance and recommends ways to cut cost and delay. | Supply Chain Management; MS Excel; Data Analysis; SAP; Forecasting
Field Engineer | Installs, tests and services equipment at customer or project sites and reports work and safety checks. | Field Service; Troubleshooting; Technical Reporting; Safety Procedures; Customer Communication
Electrical Lineworker | Builds, inspects and repairs power lines and equipment and restores service after faults under strict safety rules. | Electrical Safety; Line Maintenance; Troubleshooting; Working at Height; Teamwork
Flight Attendant | Keeps passengers safe, demonstrates emergency procedures and provides service during flights. | Passenger Safety; Customer Service; First Aid; Communication; Teamwork
Aircraft Maintenance Technician | Inspects, repairs and services aircraft and records the work to aviation standards. Certification is normally required. | Aircraft Maintenance; Technical Manuals; Inspection; Troubleshooting; Safety Procedures
Warehouse Associate | Receives, stores, picks and loads goods, checks quantities and keeps the work area safe. | Order Picking; Inventory Handling; Forklift Operation; Safety Procedures; Teamwork
Delivery Driver | Loads and delivers goods on a planned route, checks the vehicle and records deliveries. A valid driving licence is required. | Safe Driving; Route Planning; Customer Service; Time Management; Vehicle Checks
Truck Driver | Drives heavy vehicles over planned routes, secures loads, inspects the vehicle and keeps driving records. A commercial licence is required. | Commercial Driving; Vehicle Inspection; Load Securing; Safety Rules; Time Management
Logistics Coordinator | Arranges shipments, tracks deliveries, prepares documents and solves delays with carriers and customers. | Logistics; Scheduling; MS Excel; Communication; Problem Solving
Recruiter | Finds and screens candidates, arranges interviews and advises hiring managers through to the job offer. | Sourcing; Interviewing; Applicant Tracking Systems; Communication; Negotiation
Customer Service Representative | Answers customer questions by phone, chat or email, resolves problems and records each contact. | Customer Service; Communication; CRM; Problem Solving; Typing
Network Engineer | Designs, installs and maintains network equipment and investigates performance or outage problems. | Cisco; Routing and Switching; Network Security; Troubleshooting; Linux
Field Service Technician | Installs and repairs customer equipment, tests service quality and explains use to customers. | Technical Installation; Troubleshooting; Customer Service; Safe Driving; Hand Tools
Content Producer | Plans, produces and edits content for broadcast or digital channels and meets production deadlines. | Content Production; Video Editing; Storytelling; Project Coordination; Social Media
Real Estate Agent | Lists and shows properties, advises buyers and sellers, negotiates offers and follows the sale to closing. A licence is normally required. | Sales; Negotiation; Property Marketing; Customer Service; Local Market Knowledge
Property Manager | Manages buildings and leases, handles tenant requests, arranges maintenance and controls budgets. | Property Management; Leasing; Budgeting; Vendor Management; Customer Service
Civil Engineer | Prepares designs, calculations and drawings, checks site work and coordinates with contractors and authorities. | AutoCAD; Civil 3D; Structural Analysis; Project Coordination; Technical Reporting
Construction Project Manager | Plans schedules and budgets, manages contractors and controls safety, quality and progress on site. | Project Management; Scheduling; Cost Control; Construction Safety; Contract Management
Program Analyst | Reviews how programmes perform, analyses data, prepares reports and recommends improvements. | Program Evaluation; Data Analysis; Report Writing; MS Excel; Communication
Administrative Officer | Manages office services, records, correspondence and purchasing and supports senior staff. | Administration; Record Keeping; MS Office; Communication; Organisation
Service Member (Technical Specialist) | Trains in a technical field, operates and maintains equipment and serves as part of a unit. Entry is through official recruiters and has set eligibility rules. | Technical Training; Discipline; Teamwork; Equipment Maintenance; Physical Fitness
Community Program Coordinator | Organises community services, volunteers and events, keeps records and reports results to funders. | Program Coordination; Volunteer Management; Event Planning; Communication; Report Writing
Fitness Coach | Leads workouts, shows safe technique, helps members set goals and supports membership sales. | Fitness Instruction; Exercise Safety; Customer Service; Motivation; Sales
Hair and Beauty Specialist | Provides beauty services to clients, advises on products and keeps tools and work areas hygienic. A licence is normally required. | Beauty Services; Client Consultation; Hygiene Standards; Product Sales; Communication
Massage Therapist | Discusses clients' needs, gives massage treatments safely and records each session. A licence is normally required. | Massage Techniques; Anatomy; Client Care; Hygiene Standards; Communication
Automotive Technician | Diagnoses and repairs vehicles, carries out routine servicing and explains the work needed. | Vehicle Diagnostics; Brake and Engine Repair; Hand Tools; Customer Service; Safety Procedures
Auto Parts Specialist | Finds the right parts for customers, answers repair questions and manages stock and orders. | Automotive Knowledge; Customer Service; Parts Catalogues; Inventory Control; Sales
Security Officer | Patrols and monitors a site, controls access, responds to incidents and writes reports. | Access Control; Surveillance; Report Writing; Incident Response; Communication
Guest Attraction Host | Welcomes guests, operates or supervises attractions, explains safety rules and keeps the area running smoothly. | Customer Service; Safety Procedures; Communication; Teamwork; Crowd Management
Veterinary Assistant | Handles and prepares animals, supports vets during treatment and keeps rooms, tools and records in order. | Animal Handling; Veterinary Support; Hygiene Standards; Record Keeping; Customer Service
Dental Assistant | Prepares patients and instruments, supports the dentist during treatment and keeps infection-control records. | Chairside Assistance; Infection Control; Patient Care; Scheduling; Dental X-rays
Legal and Editorial Analyst | Researches, checks and summarises legal or professional content and keeps it accurate and up to date. | Legal Research; Editing; Attention to Detail; Database Search; Writing
Home Health Aide | Helps clients at home with personal care, meals and mobility and reports changes in condition. | Personal Care; Patient Safety; Communication; Record Keeping; Compassion
Data Annotation Specialist | Labels and checks text, image or audio data to written guidelines so it can be used to train AI models. | Data Labelling; Attention to Detail; Quality Checks; Language Skills; Computer Literacy
""".strip().splitlines())}

SECTORS = {
    "research": ["Scientist", "Research Assistant", "Systems Engineer", "Cybersecurity Analyst"],
    "travel": ["Customer Service Representative", "Account Executive", "Software Engineer"],
    "distribution": ["Account Executive", "Warehouse Associate", "Supply Chain Analyst"],
    "retail": ["Retail Sales Associate", "Store Manager", "Stock and Fulfilment Associate", "Merchandise Planner"],
    "restaurant": ["Restaurant Team Member", "Restaurant Manager", "Cook"],
    "hotel": ["Front Desk Agent", "Housekeeping Attendant", "Cook"],
    "health": ["Registered Nurse", "Medical Assistant", "Patient Services Representative"],
    "homecare": ["Home Health Aide", "Registered Nurse", "Patient Services Representative"],
    "therapy": ["Physical Therapist", "Registered Nurse", "Patient Services Representative"],
    "university": ["Research Assistant", "Assistant Professor", "Academic Program Coordinator", "IT Support Specialist"],
    "school": ["Teacher", "Academic Program Coordinator", "Administrative Officer"],
    "childcare": ["Early Childhood Teacher", "Academic Program Coordinator"],
    "bank": ["Relationship Banker", "Financial Analyst", "Risk and Compliance Analyst", "Software Engineer"],
    "invest": ["Financial Analyst", "Financial Advisor", "Risk and Compliance Analyst", "Software Engineer"],
    "mortgage": ["Mortgage Loan Officer", "Underwriter", "Customer Service Representative"],
    "insurance": ["Claims Representative", "Insurance Sales Agent", "Underwriter", "Data Analyst"],
    "consulting": ["Management Consultant", "Business Analyst", "Data Analyst"],
    "accounting": ["Audit Associate", "Management Consultant", "Business Analyst", "Cybersecurity Analyst"],
    "itservices": ["Software Engineer", "Cloud Engineer", "Business Analyst", "IT Support Specialist"],
    "software": ["Software Engineer", "Product Manager", "Data Analyst", "Account Executive"],
    "internet": ["Software Engineer", "Product Manager", "UX Designer", "Data Analyst"],
    "security": ["Security Officer", "Customer Service Representative"],
    "chip": ["Hardware Design Engineer", "Process Engineer", "Software Engineer"],
    "pharma": ["Scientist", "Clinical Research Associate", "Quality Assurance Specialist", "Production Operator"],
    "manufacturing": ["Production Operator", "Maintenance Technician", "Mechanical Engineer", "Supply Chain Analyst"],
    "consumer": ["Marketing Specialist", "Supply Chain Analyst", "Production Operator", "Account Executive"],
    "aerospace": ["Systems Engineer", "Mechanical Engineer", "Software Engineer", "Production Operator"],
    "energy": ["Field Engineer", "Mechanical Engineer", "Maintenance Technician", "Supply Chain Analyst"],
    "utility": ["Electrical Lineworker", "Field Engineer", "Customer Service Representative"],
    "airline": ["Flight Attendant", "Aircraft Maintenance Technician", "Customer Service Representative"],
    "parcel": ["Delivery Driver", "Warehouse Associate", "Logistics Coordinator"],
    "trucking": ["Truck Driver", "Logistics Coordinator", "Warehouse Associate"],
    "rail": ["Maintenance Technician", "Field Engineer", "Logistics Coordinator"],
    "staffing": ["Recruiter", "Account Executive", "Customer Service Representative"],
    "bpo": ["Customer Service Representative", "IT Support Specialist", "Data Analyst"],
    "telecom": ["Network Engineer", "Field Service Technician", "Retail Sales Associate", "Customer Service Representative"],
    "media": ["Content Producer", "Marketing Specialist", "Account Executive"],
    "agency": ["Marketing Specialist", "Data Analyst", "Account Executive", "UX Designer"],
    "realestate": ["Real Estate Agent", "Marketing Specialist", "Administrative Officer"],
    "property": ["Property Manager", "Maintenance Technician", "Front Desk Agent"],
    "engineering": ["Civil Engineer", "Construction Project Manager", "Mechanical Engineer"],
    "government": ["Program Analyst", "Administrative Officer", "Cybersecurity Analyst"],
    "military": ["Service Member (Technical Specialist)"],
    "nonprofit": ["Community Program Coordinator", "Administrative Officer"],
    "fitness": ["Fitness Coach", "Front Desk Agent"],
    "beauty": ["Hair and Beauty Specialist", "Front Desk Agent"],
    "massage": ["Massage Therapist", "Front Desk Agent"],
    "autoservice": ["Automotive Technician", "Auto Parts Specialist", "Store Manager"],
    "carrental": ["Customer Service Representative", "Automotive Technician", "Account Executive"],
    "leisure": ["Guest Attraction Host", "Cook", "Maintenance Technician"],
    "vet": ["Veterinary Assistant", "Retail Sales Associate", "Store Manager"],
    "dental": ["Dental Assistant", "Patient Services Representative"],
    "legal": ["Legal and Editorial Analyst", "Software Engineer", "Account Executive"],
    "aidata": ["Data Annotation Specialist", "Software Engineer"],
    "directsales": ["Account Executive", "Field Service Technician", "Customer Service Representative"],
    "services": ["Customer Service Representative", "Field Service Technician", "Account Executive"],
}
assert not {r for v in SECTORS.values() for r in v} - set(ROLES)
