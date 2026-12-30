"""Ads for institutions with no job in the main files: National Job Portal back to 2020, PakistanJobsBank archive back to 2013, ilmkidunya.com -> reports/pk_jobs/gov_old_jobs.json.

Only ads linked to a listed institution are kept. build_combined.py uses them only for institutions with no newer real job. Most are closed; each row says so."""
import html
import json
import re
from collections import Counter
from datetime import date

import pjb_jobs
from gov_jobs import CUT, FOR_COMPANY, R, fix, iso, njp_row, official
from gov_link import BLOCKED, BYKEY, NAMES, key
from gov_missing_bodies import branch
from pjb_jobs import norm

# pattern of "employer | places" => institution, for names the general matching misses
RULES = [ln.split("=>") for ln in r"""
^(UET|University of Engineering (and|&) Technology) Taxila=>University of Engineering & Technology, Taxila
^(UET|University of Engineering (and|&) Technology) Peshawar=>University of Engineering & Technology
^(University of Science (and|&) Technology|UST) Bannu=>University of Science & Technology
^(The )?Women University Multan=>The Women University
^Islamia University (of )?Bahawalpur|^IUB\b=>Islamia University
^(BZU|Bahauddin Zakariya)=>Bahauddin Zakariya University
^(GCUF|GC University Faisalabad|Government College University Faisalabad)=>Government College University, Faisalabad
^(GCWUF|GC Women University Faisalabad|Government College Women University Faisalabad)=>Government College Women University, Faisalabad
^(GCWUS|GC Women University Sialkot|Government College Women University Sialkot)=>Government College for Women University, Sialkot
^(GC University|Government College University) Hyderabad=>Government College University, Hyderabad
^(King Edward Medical|KEMU)=>King Edward Medical University
^(Lahore College for Women|LCWU)=>Lahore College for Women University
^(ITU|Information Technology University)\b(?!.*Karachi)=>Information Technology University of the Punjab
^(NFC Institute|NFC IET)=>NFC Institute of Engineering & Technology
^MNS (UET|University of Engineering)|^Muhammad Nawaz Sharif (UET|University of Engineering)=>Muhammad Nawaz Sharif University of Engineering & Technology
^National College of Arts|^NCA (Lahore|Rawalpindi)=>National College of Arts
^Rawalpindi Medical Univ=>Rawalpindi Medical University
^Faisalabad Medical Univ=>Faisalabad Medical University, Faisalabad
^University of (Home Economics)=>University of Home Economics, Lahore
^University of Child Health=>University of Child Health Sciences, Lahore
^Punjab Tianjin=>Punjab Tianjin University of Technology, Lahore
^Thal University=>Thal University, Bhakkar
^(FUUAST|Federal Urdu Univ)=>Federal Urdu University of Arts, Sciences & Technology
^(IST|Institute of Space Technology)\b=>Institute of Space Technology
^(NUTECH|National University of Technology)\b=>National University of Technology (NUTECH), Islamabad
^(PIEAS)\b=>Pakistan Institute of Engineering & Applied Sciences
^(SZABMU)\b=>Shaheed Zulfiqar Ali Bhutto Medical University
^(NED Univ|NEDUET)=>NED University of Engineering & Technology
^(MUET|Mehran Univ)=>Mehran University of Engineering & Technology
^(LUMHS|Liaquat University of Medical)=>Liaquat University of Medical & Health Sciences
^(QUEST|Quaid e Awam|Quaid-e-Awam)\b=>Quaid-e-Awam University of Engineering, Sciences & Technology
^(Dawood University|DUET)\b=>Dawood University of Engineering & Technology
^(Sindh Agriculture University)=>Sindh Agriculture University, Tandojam
^(SBBUVAS|Shaheed Benazir Bhutto University of Veterinary)=>Shaheed Benazir Bhutto University of Veterinary & Animal Sciences
^(Benazir Bhutto Shaheed University|BBSU).*(Lyari|Karachi)=>Benazir Bhutto Shaheed University Lyari
^(BBSUTSD|Benazir Bhutto Shaheed University of Tech)=>Benazir Bhutto Shaheed University of Technology & Skill Development, Khairpur Mirs
^(SZABUL|Shaheed Zulfiqar Ali Bhutto University of Law)=>Shaheed Zulfiqar Ali Bhutto University of Law
^(GIMS|Gambat Institute)\b=>Gambat Institute of Medical Sciences
^(Shaikh Ayaz|Sheikh Ayaz) Univ=>The Shaikh Ayaz University, Shikarpur Sindh
^Aror University=>Aror University of Art, Architecture, Design and Heritage, Sukkur
^University of (Larkano|Larkana)=>The University of Larkano
^University of Mirpurkhas=>The University of Mirpurkhas
^(Karachi Medical and Dental|KMDC)=>Karachi Metropolitan University, Karachi
^(BUITEMS)\b=>Balochistan University of Information Technology, Engineering & Management Sciences (BUITEMS)
^(BUET|Balochistan University of Engineering).*=>Balochistan University of Engineering & Technology
^(SBKWU|Sardar Bahadur Khan)=>Sardar Bahadur Khan Women University
^(BUMHS|Bolan University)=>The Bolan University of Medical and Health Sciences, Quetta
^(University of Balochistan|UOB)\b=>University of Balochistan
^Mir Chakar Khan Rind University Sibi=>Mir Chakar Khan Rind University, Sibi Balochistan
^(KIU|Karakoram International|Karakurum)\b=>Karakurum International University
^University of Baltistan=>University of Baltistan, Skardu
^(MUST|Mirpur University)\b=>Mirpur University of Science & Technology
^University of (Azad Jammu|AJ&?K|AJK)|^(UAJK)\b=>University of Azad Jammu & Kashmir
^Women University (of )?(AJK|Azad|Bagh)=>Women University of Azad Jammu & Kashmir
^University of Kotli=>University of Kotli
^University of (the )?Poonch=>University of Poonch
^University of Bhimber=>The Azad Jammu & Kashmir University of Bhimber
^(AUST|Abbottabad University)\b=>Abbottabad University of Science and Technology (AUST)
^(KUST|Kohat University)\b=>Kohat University of Science and Technology
^(KMU|Khyber Medical University)\b=>Khyber Medical University
^(SBBWU|Shaheed Benazir Bhutto Women)=>Shaheed Benazir Bhutto Women University
^(UEAS|University of Engineering (and|&) Applied Sciences)=>University of Engineering and Applied Sciences, Swat
^(University of FATA|FATA University)=>University of FATA
^(Agriculture University|University of Agriculture) (D\.? ?I\.? ?Khan|Dera Ismail)=>The University of Agriculture, D. I. Khan
^(Agriculture University|University of Agriculture) Peshawar=>The University of Agriculture, Peshawar
^(Agriculture University|University of Agriculture) Swat=>The University of Agriculture, Swat
^Islamia College (University )?Peshawar=>Islamia College Peshawar
^National University of Pakistan=>National University of Pakistan
^Ministry of States (&|and) Front=>Ministry of Kashmir Affairs, Gilgit-Baltistan and States and Frontier Regions
^BBS University of Technology=>Benazir Bhutto Shaheed University of Technology & Skill Development, Khairpur Mirs
^Communications? and Works Department AJK=>Communications and Works Department AJK
^(Agriculture|Livestock.*) Department AJK=>Agriculture and Livestock Department AJK
^AJK Tourism=>Tourism Department AJK
^(Employees )?Social Security Institution KPK|^ESSI KPK?=>Employees Social Security Institution KP
^Provincial Housing Authority KPK=>Provincial Housing Authority KP
^Transport.*Department KPK=>Transport Department Khyber Pakhtunkhwa
^(Industries.*Department|Directorate of Industries.*) KPK=>Industries Department Khyber Pakhtunkhwa
^Local Government.*Department KPK=>Local Government Department Khyber Pakhtunkhwa
^Elementary Education Foundation KPK=>Elementary and Secondary Education Foundation KP
^KPK Service Tribunal=>Khyber Pakhtunkhwa Service Tribunal
^(Lahore|Punjab) Central Business=>Central Business District Punjab
^Pir Abdul Qadir Shah=>Gambat Institute of Medical Sciences
^Local Government.*Department Sindh=>Local Government and Housing Town Planning Department Sindh
^(Directorate of Labour|Labour.*Department) Sindh=>Labour and Human Resources Department Sindh
^(Directorate of Manpower.*|Labour.*Department) Balochistan=>Labour and Manpower Department Balochistan
^Fisheries.*Department Balochistan=>Fisheries and Coastal Development Department Balochistan
^(Provincial Transport Authority|Transport Department) Balochistan=>Transport Department Balochistan
^(Sports.*Department|Directorate of Sports) Balochistan=>Sports and Youth Affairs Department Balochistan
^(Directorate (General )?(of )?Public Relations|DGPR|Information.*Department) Balochistan=>Information Department Balochistan
^(Forest|Wildlife).*Department Gilgit=>Forest, Wildlife and Environment Department Gilgit-Baltistan
^WASA Quetta=>Quetta Water and Sanitation Authority
^AHK National=>Akhtar Hameed Khan National Centre for Rural Development
^Environment(al)? Protection (Department|Agency) Balochistan=>Balochistan Environmental Protection Agency
^(AJK )?Ehtesab Bureau (Azad|AJK)=>AJK Ehtesab Bureau
^KPK Board of Technical Education=>Khyber Pakhtunkhwa Board of Technical Education
^Provincial Disaster Management Authority KPK=>Provincial Disaster Management Authority KP
^Services Department Gilgit=>Services and General Administration Department Gilgit-Baltistan
^University of Art,? Design and Heritages?=>Shaheed Allah Buksh Soomro University of Arts, Design and Heritages, Jamshoro
^Shuhada.e.APS Univ=>Shuhada-e-Army Public School University of Technology, Nowshera
^Small Industries Development Board KPK=>Small Industries Development Board KP
^Directorate of Industries Sindh=>Industries and Commerce Department Sindh
^HMC Taxila|^Heavy Mechanical=>Heavy Mechanical Complex, Taxila
^HIT\b|^Heavy Industries Tax=>Heavy Industries Taxila
^(NRTC)\b=>National Radio and Telecommunication Corporation
^(DESTO)\b=>Defence Science and Technology Organization
^(AWC|Air Weapons)\b=>Air Weapons Complex
^ISPR\b=>Inter-Services Public Relations
^(AWT|Army Welfare Trust)\b=>Army Welfare Trust
^Bahria Foundation=>Bahria Foundation
^Shaheen Foundation=>Shaheen Foundation
^DHA Multan=>Defence Housing Authority Multan
^DHA Gujranwala=>Defence Housing Authority Gujranwala
^DHA Bahawalpur=>Defence Housing Authority Bahawalpur
^DHA Peshawar=>Defence Housing Authority Peshawar
^DHA Quetta=>Defence Housing Authority Quetta
^KPK IT Board|^KPITB|^KP IT Board=>Khyber Pakhtunkhwa Information Technology Board
^PEMRA\b=>Pakistan Electronic Media Regulatory Authority
^PNRA(?! Fellow)\b=>Pakistan Nuclear Regulatory Authority
^(IPO Pakistan|IPO|Intellectual Property)\b=>Intellectual Property Organization of Pakistan
^PEC (Islamabad|Pakistan)|^PEC$|^Pakistan Engineering Council=>Pakistan Engineering Council
^(PMDC|PMC|Pakistan Medical Commission|Pakistan Medical (and|&) Dental)\b=>Pakistan Medical and Dental Council
^(PNC|PNMC|Pakistan Nursing Council)\b=>Pakistan Nursing and Midwifery Council
^(PVMC)\b=>Pakistan Veterinary Medical Council
^(PNAC)\b=>Pakistan National Accreditation Council
^PEIRA\b=>Private Educational Institutions Regulatory Authority
^(FMU|Financial Monitoring Unit)=>Financial Monitoring Unit
^(EOBI)\b=>Employees Old-Age Benefits Institution
^(ETPB|Evacuee Trust)=>Evacuee Trust Property Board
^(PPAF)\b=>Pakistan Poverty Alleviation Fund
^(FGEHA|FGEHF|Federal Government Employees Housing)=>Federal Government Employees Housing Authority
^(NAPHDA|Naya Pakistan)=>Naya Pakistan Housing and Development Authority
^APP\b|^Associated Press of Pak=>Associated Press of Pakistan
^PITAC\b=>Pakistan Industrial Technical Assistance Centre
^(MCI|Metropolitan Corporation) Islamabad=>Metropolitan Corporation Islamabad
^(AEDB)\b=>Alternative Energy Development Board
^(PCRWR)\b=>Pakistan Council of Research in Water Resources
^(PCRET)\b=>Pakistan Council of Renewable Energy Technologies
^(NIO|National Institute of Oceano)=>National Institute of Oceanography
^(NIBGE)\b=>National Institute for Biotechnology and Genetic Engineering
^(NIAB)\b=>Nuclear Institute for Agriculture and Biology
^(NIFA)\b=>Nuclear Institute for Food and Agriculture
^(NIA) Tando=>Nuclear Institute of Agriculture, Tandojam
^(PHRC|Health Research Council|Pakistan Health Research)=>Pakistan Health Research Council
^(PCCC|Pakistan Central Cotton|Central Cotton Research)=>Pakistan Central Cotton Committee
^(Pakistan Forest Institute|PFI Peshawar)=>Pakistan Forest Institute, Peshawar
^PARCO\b|^Pak Arab Refinery=>Pak Arab Refinery Company
^PSO\b|^Pakistan State Oil=>Pakistan State Oil Company Limited
^JPCL\b|^Jamshoro Power=>Jamshoro Power Company Limited (GENCO-I)
^CPGCL\b|^Central Power Generation|^GENCO.?(II|2)\b=>Central Power Generation Company Limited (GENCO-II), Guddu
^NPGCL\b|^Northern Power Gen|^GENCO.?(III|3)\b=>Northern Power Generation Company Limited (GENCO-III), Muzaffargarh
^(PBC|Radio Pakistan|Pakistan Broadcasting)\b=>Pakistan Broadcasting Corporation (Radio Pakistan)
^(NSPC|National Security Printing)=>National Security Printing Company (Private) Limited
^(EPZA)\b=>Export Processing Zones Authority
^NESPAK\b=>National Engineering Services Pakistan (Private) Limited
^(NFC|National Fertilizer Corp)\b(?!.*(Institute|IET))=>National Fertilizer Corporation of Pakistan (Private) Limited
^(OEC|Overseas Employment Corp)=>Overseas Employment Corporation (Private) Limited
^National Construction L=>National Construction Limited
^Neelum Jhelum=>Neelum Jhelum Hydropower Company
^Pakistan Steel(?! Cadet)( Mills?)?\b=>Pakistan Steel Mills Corporation (Private) Limited
^PASSCO\b=>Pakistan Agricultural Storage and Services Corporation Limited
^PTDC\b=>Pakistan Tourism Development Corporation
^PTCL\b=>Pakistan Telecommunication Company Limited
^(PIA|Pakistan International Airlines)\b(?!.*(Holding|Hotel))=>Pakistan International Airlines Corporation Limited
^First Women Bank=>First Women Bank Limited
^SME Bank=>SME Bank Limited
^Mari (Petroleum|Energies|Gas)=>Mari Energies Limited
^(PLL|Pakistan LNG)\b=>Pakistan LNG Limited
^(PMRC|Pakistan Mortgage)\b=>Pakistan Mortgage Refinance Company
^(RAILCOP|Railcop)\b=>Railway Constructions Pakistan Limited
^(PRACS)\b=>Pakistan Railway Advisory and Consultancy Services
^Pakistan Post Foundation=>Pakistan Post Foundation
^Pakistan Post(?! ?(Foundation|Grad))=>Pakistan Post Office Department (Pakistan Post)
^Saindak=>Saindak Metals Limited
^Pak Kuwait=>Pak Kuwait Investment Company (Private) Limited
^Pak Oman (Inv|Isl)=>Pak Oman Investment Company
^Pak Libya=>Pak Libya Holding Company (Private) Limited
^Saudi Pak=>Saudi Pak Industrial and Agricultural Investment Company Limited
^Pak Brunei=>Pak Brunei Investment Company
^Pak Iran=>Pak Iran Investment Company
^(PBS|Pakistan Bureau of Statistics)\b=>Pakistan Bureau of Statistics
^(DPP|Department of Plant Protection)\b=>Department of Plant Protection
^Agriculture Policy Inst=>Agricultural Policy Institute
^(Immigration (and|&) Passports?|Directorate General (of )?Immigration|DGIP|Passport Office)=>Directorate General of Immigration and Passports
^(PID|Press Information Dep)\b=>Press Information Department
^(Directorate General )?(of )?Special Education (Islamabad|Federal)|^Directorate General of Special Education(?! (Lahore|Punjab))=>Directorate General of Special Education
^(NTB|National Training Bureau)=>National Training Bureau
^(Pakistan Embassy|Embassy of Pakistan|High Commission (of|for) Pakistan)=>Pakistan Missions Abroad (embassies and high commissions)
^(Chief Commissioner).*Islamabad|^Office of the Deputy Commissioner - ICT|^ICT Admin=>Chief Commissioner Office, Islamabad Capital Territory
^(CCAR|Chief Commissionerate|Commissionerate).*Afghan.*Punjab=>Commissionerate for Afghan Refugees Punjab
^(CCAR|Chief Commissionerate).*Afghan=>Chief Commissionerate for Afghan Refugees
^(NIRM)\b=>National Institute of Rehabilitation Medicine, Islamabad
^(MH|Military Hospital) Rawalpindi=>Military Hospital Rawalpindi
^AFIC\b|^Armed Forces Institute of Cardio=>Armed Forces Institute of Cardiology
^AFIP\b|^Armed Forces Institute of Patho=>Armed Forces Institute of Pathology
^AFIRM\b|^Armed Forces Institute of Rehab=>Armed Forces Institute of Rehabilitation Medicine
^PNS (Shifa|Hafeez|Rahat)=>Pakistan Naval Ships hospitals (PNS Shifa, PNS Hafeez)
^Capital Hospital|^CDA Hospital=>Capital Hospital (CDA), Islamabad
^(INMOL|KIRAN|MINAR|NORI|IRNUM|BINO|LINAR|NIMRA|CENAR|AEMC|GINUM|SINOR|PINUM)\b=>PAEC cancer hospitals (INMOL, KIRAN, MINAR and others)
^(Pakistan )?Railways? (General )?Hospital=>Pakistan Railways hospitals
^Coast Guard=>Pakistan Coast Guards
^(FC|Frontier Constabulary)$=>Frontier Constabulary
^(Intelligence Bureau|IB)\b(?!.*(IBA|Division))=>Intelligence Bureau
^(Pakistan )?Railways? Police=>Pakistan Railways Police
^National Police Bureau=>National Police Bureau
^(Pakistan )?(PMSA|Maritime Security)=>Pakistan Maritime Security Agency
^Ministry of Communication(s)?\b=>Ministry of Communications
^Ministry of Finance=>Ministry of Finance and Revenue
^Ministry of Industries=>Ministry of Industries and Production
^Ministry of Inter.?Provincial=>Ministry of Inter-Provincial Coordination
^Ministry of (Kashmir Affairs|States and Frontier|SAFRON)(?!.*Stipend)=>Ministry of Kashmir Affairs, Gilgit-Baltistan and States and Frontier Regions
^Ministry of Parliamentary=>Ministry of Parliamentary Affairs
^Ministry of Privati[sz]=>Ministry of Privatization
^Ministry of Science=>Ministry of Science and Technology
^Ministry of Water Res=>Ministry of Water Resources
^(Cabinet (Secretariat))=>Cabinet Secretariat
^National Assembly=>National Assembly of Pakistan (Secretariat)
^Senate (of Pakistan|Secretariat)=>Senate of Pakistan (Secretariat)
^(President|Aiwan e Sadr).*(Secretariat|Sadr)=>President's Secretariat (Aiwan-e-Sadr)
^(Attorney General)=>Attorney General for Pakistan Office
^(AGPR|Accountant General Pakistan)=>Accountant General Pakistan Revenues
^(NCHR)\b=>National Commission for Human Rights
^(PIPS)\b=>Pakistan Institute for Parliamentary Services
^(IHC|Islamabad High Court)=>Islamabad High Court
^Federal Constitutional Court=>Federal Constitutional Court of Pakistan
^(District (and|&) Sessions? Courts?|District Judiciary|Civil Courts?|Session Court) Islamabad=>District Judiciary Islamabad
^(Accountability Court)=>Accountability Courts
^(Anti.?Terrorism Court|ATC )(?!.*Control)=>Anti-Terrorism Courts
^Banking Court=>Banking Courts
^Special Court=>Special Courts (Central)
^Federal Judicial Acad=>Federal Judicial Academy
^Law (and|&) Justice Comm=>Law and Justice Commission of Pakistan
^(NCHD)\b=>National Commission for Human Development
^(NBF(?! Fund)|National Book Foundation)=>National Book Foundation
^(CSA|Civil Services Academy)\b=>Civil Services Academy, Lahore
^(NSPP|National School of Public Policy)=>National School of Public Policy
^(NISTE|National Institute of Science (and|&) Tech)=>National Institute of Science and Technical Education
^(PARD|Pakistan Academy for Rural)=>Pakistan Academy for Rural Development, Peshawar
^Quaid.(e|i).Azam Mazar=>Quaid-e-Azam Mazar Management Board
^(Quaid e Azam Academy|Quaid i Azam Academy)=>Quaid-i-Azam Academy
Lok Virsa=>Lok Virsa (National Institute of Folk and Traditional Heritage)
^(PNCA|Pakistan National Council of (the )?Arts)=>Pakistan National Council of the Arts
^(BECS|Basic Education Community)=>Basic Education Community Schools
^(Islamabad Model (School|College)|Islamabad College)=>Islamabad Model Schools and Colleges
^Supreme Court.*(AJK|Azad)=>Supreme Court of Azad Jammu and Kashmir
^High Court.*(AJK|Azad)|^AJK High Court=>High Court of Azad Jammu and Kashmir
^(AJK|Azad.*) Police|^Police Department AJK=>Azad Jammu and Kashmir Police
^(AJKPSC|AJK Public Service|AJK PSC)=>Azad Jammu and Kashmir Public Service Commission
^BISE (Mirpur )?AJK|^BISE Mirpur(?!k)=>BISE Mirpur AJK
^(BISE|Balochistan Board).*(Quetta|Balochistan)=>Balochistan Board of Intermediate and Secondary Education, Quetta
^(Balochistan High Court|High Court of Balochistan)=>Balochistan High Court
^(BPSC|Balochistan Public Service)=>Balochistan Public Service Commission
^(Balochistan )?Levies|Levies Force=>Balochistan Levies Force
^(QDA|Quetta Development)\b=>Quetta Development Authority
^(GDA) Gwadar|^Gwadar Development=>Gwadar Development Authority
^(BTEVTA|B-?TEVTA)=>Balochistan Technical Education and Vocational Training Authority
^(BDA Quetta|Balochistan Development Authority)=>Balochistan Development Authority
^Bolan Medical Comp=>Bolan Medical Complex Hospital, Quetta
^(Civil|Sandeman).*Hospital Quetta=>Sandeman Provincial Hospital, Quetta
^(Sheikh|Shaikh) Zayed.*Quetta=>Sheikh Zayed Hospital, Quetta
^(Gilgit Baltistan|GB) (Police)|^Police Department (GB|Gilgit)=>Gilgit-Baltistan Police
^(GB|Gilgit Baltistan) Chief Court|^Chief Court (GB|Gilgit)=>Gilgit-Baltistan Chief Court
^(Supreme Appellate Court)=>Supreme Appellate Court Gilgit-Baltistan
^(LRH|Lady Reading)\b=>Lady Reading Hospital, Peshawar
^(KTH|Khyber Teaching)\b=>Khyber Teaching Hospital, Peshawar
^(HMC Peshawar|Hayatabad Medical)=>Hayatabad Medical Complex, Peshawar
^(ATH|Ayub Teaching)\b=>Ayub Teaching Hospital, Abbottabad
^(Saidu (Teaching|Group))=>Saidu Teaching Hospital, Swat
^(MMC|Mardan Medical Complex|MTI Mardan)\b=>Mardan Medical Complex
^(KPK|KP|Khyber Pakhtunkhwa) Police|^Police Department KPK=>Khyber Pakhtunkhwa Police
^(Prisons? Department|Jail).*KPK=>Khyber Pakhtunkhwa Prisons Department
^(Rescue 1122|Emergency Rescue).*(KPK|Khyber)|^(KPK|KP) Rescue=>Khyber Pakhtunkhwa Emergency Rescue Service 1122
^(ETEA)\b=>Educational Testing and Evaluation Agency
^(PEDO)\b=>Pakhtunkhwa Energy Development Organization
^(KPOGCL)\b=>Khyber Pakhtunkhwa Oil and Gas Company
^(KPEZDMC)\b=>Khyber Pakhtunkhwa Economic Zones Development and Management Company
^(PDMA) (KPK|KP|Peshawar)=>Provincial Disaster Management Authority KP
^(PDA) Peshawar|^Peshawar Development Auth=>Peshawar Development Authority
^(GDA) (Abbottabad|Galiyat)|^Galiy?at Dev=>Galiyat Development Authority
^(KDA) (Mansehra|Kaghan)|^Kaghan Dev=>Kaghan Development Authority
^WSSP?C? Peshawar|^WSSP\b|^Water (and|&) Sanitation Services (Company )?Peshawar=>Water and Sanitation Services Peshawar
^WSSC?A? Abbottabad|^Water (and|&) Sanitation Services Company Abbottabad=>Water and Sanitation Services Abbottabad
^WSSC?M? Mardan|^Water (and|&) Sanitation Services Company Mardan=>Water and Sanitation Services Mardan
^(TMA|Tehsil Municipal Admin).*(\||KPK).*(KPK|Khyber)=>Tehsil Municipal Administrations (KP)
^Trans ?Peshawar=>Khyber Pakhtunkhwa Urban Mobility Authority
^(KPK|KP) (Food (Safety|Authority))=>Khyber Pakhtunkhwa Food Safety and Halal Food Authority
^(KPK|KP) Health ?care Comm=>Khyber Pakhtunkhwa Healthcare Commission
^(KPK|KP) (TEVTA)|^TEVTA (KPK|KP)=>Khyber Pakhtunkhwa Technical Education and Vocational Training Authority
^(KPK|KP) (Text ?Book)=>Khyber Pakhtunkhwa Textbook Board
^(KPK|KP|Khyber Pakhtunkhwa|Provincial) Assembly.*(KPK|Khyber)|^KPK Assembly=>Provincial Assembly of Khyber Pakhtunkhwa
^(PKHA|KPK Highways?)=>Khyber Pakhtunkhwa Highways Authority
^Tourism Corporation (KPK|Khyber)|^TCKP=>Khyber Pakhtunkhwa Culture and Tourism Authority
^(ESEF|Elementary (and|&) Secondary Education Foundation)=>Elementary and Secondary Education Foundation KP
^(CBD Punjab|CBD Lahore|Central Business District|LCBDDA|PCBDDA)=>Central Business District Punjab
^(RDA|Rawalpindi Development)\b=>Rawalpindi Development Authority
^(FDA|Faisalabad Development)\b=>Faisalabad Development Authority
^(MDA|Multan Development Authority)( Multan)?$=>Multan Development Authority
^GDA Gujranwala|^Gujranwala Dev=>Gujranwala Development Authority
^BDA Bahawalpur=>Bahawalpur Development Authority
^SDA Sargodha=>Sargodha Development Authority
^WASA Rawalpindi=>Water and Sanitation Agency Rawalpindi
^WASA Faisalabad=>Water and Sanitation Agency Faisalabad
^WASA Gujranwala=>Water and Sanitation Agency Gujranwala
^LWMC\b=>Lahore Waste Management Company
^RWMC\b=>Rawalpindi Waste Management Company
^FWMC\b=>Faisalabad Waste Management Company
^MWMC\b=>Multan Waste Management Company
^BWMC\b=>Bahawalpur Waste Management Company
^(Lahore Parking|LEPARK)=>Lahore Parking Company
^Cattle Market=>Cattle Market Management Companies (Punjab)
^(PHA|Parks (and|&) Horticulture (Authority|Agency)) (?!Lahore|Foundation|Islamabad)\w+=>Parks and Horticulture Authorities (Rawalpindi, Faisalabad, Multan and others)
^(Municipal (Corporation|Committee)|MC) .*(\|).*Punjab=>Municipal Corporations and Committees (Punjab)
^(Metropolitan Corporation Lahore|MCL)\b=>Metropolitan Corporation Lahore
^(District (and|&) Sessions?|Sessions?|Civil) (Courts?|Judge).*\|.*Punjab=>District Judiciary Punjab
^(District (and|&) Sessions?|Sessions?|Civil) (Courts?|Judge).*\|.*Balochistan=>District Judiciary Balochistan
^(Jinnah Hospital) Lahore=>Jinnah Hospital, Lahore
^(Services Hospital|SIMS) Lahore=>Services Hospital, Lahore
^(Lahore General Hospital|LGH)=>Lahore General Hospital
^(Sir )?Ganga Ram=>Sir Ganga Ram Hospital, Lahore
^(The )?(Children'?s? Hospital|Children Hospital).*Lahore=>Children's Hospital, Lahore
^(The )?(Children'?s? Hospital|Children Hospital).*Multan=>Children Hospital Multan
^Lady Willingdon=>Lady Willingdon Hospital, Lahore
^(PIC Lahore|PIC$|Punjab Institute of Cardio)=>Punjab Institute of Cardiology, Lahore
^(PIMH|Punjab Institute of Mental)=>Punjab Institute of Mental Health, Lahore
^(PINS Lahore|PINS$|Punjab Institute of Neuro)=>Punjab Institute of Neurosciences, Lahore
^Holy Family.*Rawalpindi=>Holy Family Hospital, Rawalpindi
^Benazir Bhutto Hospital=>Benazir Bhutto Hospital, Rawalpindi
^(RIU|Rawalpindi Institute of Urology)=>Rawalpindi Institute of Urology
^(FIC|Faisalabad Institute of Cardio)\b=>Faisalabad Institute of Cardiology
^Nishtar (Hospital|Medical)=>Nishtar Hospital, Multan
^(CPEIC|(Ch|Chaudhry).*(Per|Par)vai?z (E|I)lahi)(?!.*(Bahawalpur|Wazirabad))=>Chaudhry Pervaiz Elahi Institute of Cardiology, Multan
^(BVH|Bahawal Victoria)=>Bahawal Victoria Hospital, Bahawalpur
^Wazirabad Institute of Cardio=>Wazirabad Institute of Cardiology
^(Punjab )?Traffic Police Punjab|^Punjab Traffic Police=>Punjab Traffic Police
^(Punjab Highway Patrol|PHP )=>Punjab Highway Patrol
^(CTD|Counter Terrorism Dep).*(Punjab|Lahore)=>Counter Terrorism Department Punjab
^(City )?Traffic Police Lahore=>City Traffic Police Lahore
^(City )?Traffic Police Multan=>City Traffic Police Multan
^(Provincial Assembly (of )?(the )?Punjab|Punjab Assembly)=>Provincial Assembly of the Punjab
^Governor.*(Secretariat|House) (Lahore|Punjab)=>Governor's Secretariat Punjab
^(Ombudsman Punjab|Punjab Ombudsman)=>Ombudsman Punjab
^Advocate General (Punjab|Lahore|Office Lahore)=>Advocate General Punjab
^Accountant General (Punjab|Lahore)=>Accountant General Punjab
^(ACE Punjab|Anti Corruption.*Punjab)=>Anti-Corruption Establishment Punjab
^(PRA (Punjab|Lahore)|PRA$|Punjab Revenue Auth)=>Punjab Revenue Authority
^(PPRA (Punjab|Lahore)|Punjab Procurement)=>Punjab Procurement Regulatory Authority
^(PEF)\b=>Punjab Education Foundation
^(PEC Punjab|PEC Lahore|Punjab Examination)=>Punjab Examination Commission
^(PCTB|Punjab (Curriculum|Text ?Book))=>Punjab Curriculum and Textbook Board
^(PVTC)\b=>Punjab Vocational Training Council
^(PSDA|Punjab Skills Dev.*Auth)\b=>Punjab Skills Development Authority
^(PBTE)\b=>Punjab Board of Technical Education
^(PESSI|Punjab Social Security|Social Security Hospital.*Punjab)=>Punjab Employees Social Security Institution
^(PBIT)\b=>Punjab Board of Investment and Trade
^(PSC (Lahore|Punjab)|Punjab Seed)=>Punjab Seed Corporation
^(PARB)\b=>Punjab Agricultural Research Board
^On Farm Water Man.*(Punjab|Lahore)=>On Farm Water Management Punjab
^(ABAD Rawalpindi|Agency for Barani)=>Agency for Barani Areas Development
^(Punjab Arts Council|Punjab Council of the Arts)=>Punjab Arts Council
^(Alhamra|Lahore Arts Council)=>Lahore Arts Council (Alhamra)
^Punjab Transport Company=>Punjab Transport Company
^(PPDB)\b=>Punjab Power Development Board
^(PPIF)\b=>Punjab Population Innovation Fund
^(Punjab Bureau of Stat|Bureau of Statistics Punjab)=>Punjab Bureau of Statistics
^(Aab e Pak|Punjab Aab)=>Punjab Aab-e-Pak Authority
^(Punjab )?Overseas Pakistanis Commission=>Punjab Overseas Pakistanis Commission
^(Cooperatives? Department) (Punjab|Lahore)=>Cooperatives Department Punjab
^Food Department (Punjab|Lahore)=>Food Department Punjab
^Home Department (Punjab|Lahore)=>Home Department Punjab
^(Housing.*|Public Health Engineering|PHE).*Department.*Punjab=>Housing, Urban Development and Public Health Engineering Department Punjab
^(Public )?Prosecution Department (Punjab|Lahore)=>Public Prosecution Department Punjab
^Zakat.*(Punjab|Lahore)=>Zakat and Ushr Department Punjab
^(KDA|Karachi Development)( Karachi)?\b(?!.*(Mansehra|Kaghan))=>Karachi Development Authority
^(LDA Karachi|Lyari Dev)=>Lyari Development Authority
^(MDA Karachi|Malir Dev)=>Malir Development Authority
^(HDA|Hyderabad Dev)\b=>Hyderabad Development Authority
^(SDA (Jamshoro|Sehwan)|Sehwan Dev)=>Sehwan Development Authority
^(Hyderabad Municipal|Municipal Corporation Hyderabad|HMC Hyderabad)=>Hyderabad Municipal Corporation
^(TMC|Town Municipal Corp).*Karachi=>Town Municipal Corporations of Karachi
^(BSEK|Board of Secondary Education Karachi)=>Board of Secondary Education Karachi
^(BIEK|Board of Intermediate Education Karachi)=>Board of Intermediate Education Karachi
^(JPMC|Jinnah Post)=>Jinnah Postgraduate Medical Centre, Karachi
^(NICH|National Institute of Child Health)\b=>National Institute of Child Health, Karachi
^Abbasi Shaheed=>Abbasi Shaheed Hospital, Karachi
^(KIHD|Karachi Institute of Heart)=>Karachi Institute of Heart Diseases
^(LUH|Liaquat University Hospital)=>Liaquat University Hospital, Hyderabad
^Chandka=>Chandka Medical College Hospital, Larkana
^(Lyari General|Shaheed.*Lyari General|SMBBGHL)=>Lyari General Hospital, Karachi
^(Rescue 1122|Emergency Rescue).*Sindh|^Sindh (Emergency )?Rescue=>Sindh Emergency Rescue Service 1122
^(Sindh Assembly|Provincial Assembly (of )?Sindh)=>Provincial Assembly of Sindh
^(CM|Chief Minister).*Sindh=>Chief Minister's Secretariat Sindh
^(Governor House|Governor.*Secretariat).*(Karachi|Sindh)=>Sindh Governor House
^(Prosecutor General).*Sindh=>Prosecutor General Sindh
^(Anti.?Corruption).*Sindh=>Enquiries and Anti-Corruption Establishment Sindh
^SEPA\b|^Sindh Environmental=>Sindh Environmental Protection Agency
^(SFA (Karachi|Sindh))=>Sindh Food Authority
^(SHEC|Sindh HEC)\b=>Sindh Higher Education Commission
^(SMTA)\b=>Sindh Mass Transit Authority
^(STEVTA|TEVTA Sindh|Sindh TEVTA)\b=>Sindh Technical Education and Vocational Training Authority
^(SPPRA)\b=>Sindh Public Procurement Regulatory Authority
^(SBCA)\b=>Sindh Building Control Authority
^(SEF|Sindh Education Foundation)\b=>Sindh Education Foundation
^(SCDA|Sindh Coastal)\b=>Sindh Coastal Development Authority
^(Fisheries Harbour|Karachi Fish)=>Karachi Fisheries Harbour Authority
^(BBSHRRDB|Benazir Bhutto Shaheed (Human|Youth))=>Benazir Bhutto Shaheed Human Resource Research and Development Board
^(SRB)\b=>Sindh Revenue Board
^(SHCC)\b=>Sindh Healthcare Commission
^(SBTE)\b=>Sindh Board of Technical Education
^(SSWMB|Sindh Solid)\b=>Sindh Solid Waste Management Board
^(STDC|Sindh Transmission)\b=>Sindh Transmission and Dispatch Company
^(SIDA|Sindh Irrigation (and|&) Drain)\b=>Sindh Irrigation and Drainage Authority
""".strip().split("\n")]
RULES = [(re.compile(p), n) for p, n in RULES]
# ads checked by hand whose heading names a ministry, a PO box or a website: the institution is named elsewhere in the title
PINS = dict(ln.split("=", 1) for ln in """57161=BISE Bannu
56676=BISE Swat
61879=National Metrology Institute of Pakistan
48658=Capital Metropolitan Government Peshawar
63005=Pakistan Oilseed Department
53290=Archaeology Department AJK
60558=Balochistan Technical Education and Vocational Training Authority
39437=Basic Education Community Schools
58421=Central Board of Film Censors
26504=Chief Minister's Special Monitoring Unit Punjab
32776=Defence Science and Technology Organization
63353=Department of Explosives
64569=Digital Communication Department
59851=Directorate General of Trade Organizations
47450=Gilgit-Baltistan Police
54820=Nuclear Institute for Food and Agriculture
42405=Pakistan Health Research Council
38265=Pakistan Health Research Council
39973=Punjab Local Government Board
55843=Punjab Traffic Police
63191=Sindh Civil Defence
32476=Strategic Plans Division
52688=Military Intelligence
49207=Military Intelligence
67346=University of Child Health Sciences, Lahore
69768=National Development Complex
69034=National Development Complex
72970=Punjab Transport Company
72695=Punjab Transport Company
62135=Chief Commissionerate for Afghan Refugees
47368=Sheikh Zayed Hospital, Quetta
48396=Sheikh Zayed Hospital, Quetta
51359=Sheikh Zayed Hospital, Quetta
61655=Sheikh Zayed Hospital, Quetta
64143=Sheikh Zayed Hospital, Quetta
23529=Provincial Ombudsman Sindh (Harassment of Women at Workplace)
59731=On Farm Water Management Punjab
65968=On Farm Water Management Punjab
55856=On Farm Water Management Punjab
68007=On Farm Water Management Punjab""".split("\n"))
# posts a service commission advertised for one body: ad ids | pattern in the post or its heading | institution (each match read by hand)
FFC = "Office of the Chief Engineering Adviser and Chairman Federal Flood Commission"
SHARED = {"43097", "43102", "55772"}
UNITS = [(set(a.split()), re.compile(p), n) for a, p, n in (
    ("34809", "", "Special Courts (Central)"),
    ("43097", "", "Accountant General Pakistan Revenues"),  # the ad names AGPR and its sub-offices among the accounts offices
    ("43102 55772", "", "Accountant General Punjab"),
    ("73113", "Office of the Attorney General", "Attorney General for Pakistan Office"),
    ("73113 69109", "Agriculture,? Livestock & Fisheries Department", "Agriculture, Livestock and Fisheries Department Gilgit-Baltistan"),
    ("73113 44357", r"\bARDE\b", "Armament Research and Development Establishment"),
    ("66097", r"\bMVRDE\b", "Military Vehicles Research and Development Establishment"),
    ("43982", "Directorate of Dock Workers Safety", "Directorate of Dock Workers' Safety, Karachi"),
    ("54178 23365", "Appellate Tribunal Inland Revenue", "Appellate Tribunal Inland Revenue"),
    ("32252 32266 23365 53820", "Federal Flood Commission", FFC),
    ("55457 52191 50596 49846 47813 47461 33244", "Engineering Advis[eo]r", FFC),
    ("34517", "Department Of Libraries", "Department of Libraries"),
    ("45997", "^Junior Librarians", "Department of Libraries"),
    ("59633 48862", "Bureau of Statistics", "Balochistan Bureau of Statistics"),
    ("65943", "Commissioner Inland Revenue", "Inland Revenue Department AJK"),
    ("59674", "^Assistant Superintendant Jail", "Home Department AJK"),
    ("40882 37670", "Rehabilitation Department", "Rehabilitation Department Sindh"),
    ("55203 48402", "Prosecutors? General", "Prosecutor General Sindh"),
    ("59727 64214 66035 67378 68222", "Water Management Wing", "On Farm Water Management Punjab"))]
AMBIGUOUS = {key(x) for x in ("University of Engineering & Technology", "University of Science & Technology", "The Women University", "Government College University", "Workers Welfare Board")}


def institution(company, place):
    c = re.sub(r"^Board of Intermediate and Secondary Education(?= \w)", "BISE", html.unescape(company))
    n = branch(c, NAMES) or (c if c in NAMES else None)
    if n or c.startswith("Employer not named") or any(b.search(c) for b in BLOCKED):
        return n
    for rx, n in RULES:
        if rx.search(f"{c} | {place}"):
            return n
    w = c.split()
    for k in (1, 2, 3):  # "Hazara University Mansehra": the same name without the town at the end
        t = key(" ".join(w[:-k]))
        if len(w) - k >= 2 and t in BYKEY and t not in AMBIGUOUS:
            return BYKEY[t]
    return None


NOT_A_JOB = re.compile(r"(?i)^jobs? (in|at|by)\b|^(latest|new|various|multiple|government|govt)\.? (jobs?|vacanc)|jobs? \d{1,2} \w+ 20\d\d|\d{1,2} \w{3,9} 20\d\d|fellowship|scholarship|admission|pre.?requisite|free course|^others?$|^jobs?$|tender|auction|\?\?|^\d+ ?-?R[A-Z]/20|\bjobs in\b|announced")


# pages the site filed under a wrong employer (the ad text names another one); empty = leave the ad out
AROR, KIWI = "Aror University of Art, Architecture, Design and Heritage, Sukkur", "Kalam Bibi International Women Institute, Bannu"
ILM_FIX = {"236832": "Balochistan Development Authority", "235031": "National Council for Tibb", "235712": KIWI, "242565": KIWI, "242185": "Railway Estate Development and Marketing Company",
           "239900": "Railway Estate Development and Marketing Company", "240579": "Tourism, Archaeology and Museums Department Punjab", "239133": "Health Department Balochistan",
           **dict.fromkeys("242219 240515 239498".split(), "The University of Mirpurkhas"),
           **dict.fromkeys("242699 242005 241815 241034 239389".split(), AROR),
           **dict.fromkeys("238699 243390 242650 243413 211442 211377 211220 241254 228990 231943 229661 206891 206720 208364 208213".split(), "")}


def ilm_rows():
    for j in json.loads((R / "ilm_raw.json").read_text("utf-8"))["jobs"]:
        n = ILM_FIX.get(j["url"].rsplit("-", 1)[-1], j["institution"])
        if not n:
            continue
        if n != j["institution"]:
            j |= dict(institution=n, employer=n)
        if j["institution"].startswith("Provincial Ombudsman Sindh (") or j["employer"].startswith("Lahore Transport"):
            continue  # a different body with a similar name
        for x in j["posts"]:
            t = html.unescape(x["post"]).strip(" .,-")
            if len(t) < 3 or len(t) > 120 or NOT_A_JOB.search(t):
                continue
            d = [f"{t} at {j['institution']}.", f"Vacancies: {x['seats']}" if x["seats"] else "", f"Qualification: {x['qualification']}" if x["qualification"] else "", f"Other details: {x['other']}" if x["other"] else "",
                 f"Ad dated {j['posted']}, closing date {j['closes'] or 'not given'}.", f"Text shown with the ad (covers all its posts):\n{j['text'][:3000]}" if len(j["text"]) > 200 else ""]
            yield dict(company=j["institution"], job_title=t, location=f"{j['place']}, Pakistan" if j["place"] and j["place"] != "Pakistan" else "Pakistan (city not stated)", description="\n".join(y for y in d if y),
                       job_url=j["url"], posted_at=j["posted"], source="ilmkidunya", employment_type="", department=j["employer"], closing_date=j["closes"], closed_note="")


# read by hand from the authority's own ad (PDF listed on smta.sindh.gov.pk/jobs on 6 July 2023); seats only where the scan is readable
SMTA = """Assistant|BPS-14|2|Graduate from a recognized university with computer skills
Accountant|BPS-14|1|Bachelor degree in Commerce or Business Administration from a recognized university, with computer skills and command of MS Office
Inspector / Supervisor|BPS-12|4|DAE in Automobile, Mechanical, Mechanics, IT, Electrical or Electronic from an institute recognized by the Sindh Board of Technical Education
Computer Operator|BPS-12||Graduate from a recognized university with CIT/DIT
CAD Operator|BPS-11|1|Intermediate with AutoCAD courses, preferably one year of experience in the relevant field
IT Technician|BPS-11||Diploma in IT, preferably one year of experience in the relevant field
Sub-Engineer Civil|BPS-11|8|DAE in Civil Engineering / urban infrastructure engineering with at least two years of experience of road or highway projects in a reputable organization, preferably B.Tech / B.E.
Sub-Engineer Electrical|BPS-11|1|DAE in Electrical Engineering with at least two years of experience in the relevant field, preferably B.Tech / B.E.
Sub-Engineer Mechanical|BPS-11||DAE in Mechanical Engineering with at least two years of experience in the relevant field, preferably B.Tech / B.E."""


def smta_rows():
    for ln in SMTA.split("\n"):
        t, grade, seats, q = ln.split("|")
        d = [f"{t} at Sindh Mass Transit Authority, Transport & Mass Transit Department, Government of Sindh.", f"Grade: {grade}", f"Vacancies: {seats}" if seats else "", f"Qualification: {q}", "Age: 21-28",
             "For candidates with Sindh domicile who cleared the test conducted by IBA Sukkur Testing Service. Applications within 30 days of publication."]
        yield dict(company="Sindh Mass Transit Authority", job_title=t, location="Karachi, Sindh, Pakistan", description="\n".join(x for x in d if x), job_url="https://smta.sindh.gov.pk/storage/jobs/1FSjnVSRTSZSFyEXDm8XACOMBjVkU78GHFcDe2P1.pdf",
                   posted_at="2023-07-06", source="smta_sindh", employment_type="", department="Sindh Mass Transit Authority", closing_date="", closed_note="")


def main():
    assert not (bad := [n for n in [*(n for _, n in RULES), *filter(None, ILM_FIX.values()), *FOR_COMPANY.values(), *PINS.values(), *(u[2] for u in UNITS)] if n not in NAMES]), bad
    best, un = {}, Counter()
    seen = {}
    for f in ("njp_raw.json", "njp_old_raw.json"):
        seen |= {j["id"]: j for j in json.loads((R / f).read_text("utf-8"))["jobs"]}
    rows = [njp_row(j) for j in seen.values() if (iso(j["deadline"]) or iso(j["posted"])) < CUT]
    raw = {}
    for f in ("pjb_raw.json", "pjb_old_raw.json"):
        raw |= {j["url"]: j for j in json.loads((R / f).read_text("utf-8"))["jobs"]}
    (R / "pjb_all_raw.json").write_text(json.dumps(dict(jobs=list(raw.values())), ensure_ascii=False), "utf-8")
    rows += pjb_jobs.main("pjb_all_raw.json", "pjb_old_jobs.json", lambda d: d < CUT)
    for f in ("pjb_all_raw.json", "pjb_old_jobs.json"):
        (R / f).unlink()
    rows += ilm_rows()
    rows += smta_rows()
    rows += official(False)
    today = str(date.today())
    for r in sorted(rows, key=lambda r: r["posted_at"] or r["closing_date"]):  # the latest ad for the same post wins
        pin = None
        if r["source"] == "pakistanjobsbank" and (m := re.search(r"/Jobs/(\d+)/", r["job_url"])):
            pin = PINS.get(m[1])
            first, *rest = r["description"].split("\n")
            if u := next((n for a, p, n in UNITS if m[1] in a and (p.search(r["job_title"]) or p.search(first))), None):
                t = re.sub(r"\s*\((?!B[PS]+-)[^()]*\)$|\s*\(Agriculture Department.*$", "", r["job_title"])  # the heading, now the employer
                r |= dict(job_title=t, department=r["company"], description="\n".join([f"{t} at {u}, advertised by the {r['company']}." + (" The number of posts is the total for all the accounts offices named in the ad." if m[1] in SHARED else ""), *rest]))
                pin = u
        n = pin or r["company"] if pin or r["source"] in ("ilmkidunya", "institution_website", "iwork4sindh", "job_notice_page") else institution(r["company"], r["location"])
        if not n:
            un[r["source"], r["company"]] += 1
            continue
        for k in ("job_title", "department", "description"):
            r[k] = fix(html.unescape(html.unescape(r[k])))
        r["job_title"] = re.sub(r"\s*\(\d+ Posts / Positions / Vacancies\)", "", r["job_title"])  # the ad's total, not this post's
        if re.search(r"(?i)\b[FM]CPS\b|post ?graduate training|diploma holders|fellowship", r["job_title"]):
            continue  # a training place, not a job
        when = r["closing_date"] or r["posted_at"]
        r["closed_note"] = "" if (when or today) >= today else f"closed ({'closing date' if r['closing_date'] else 'newspaper ad of'} {when})"
        best[n, norm(r["job_title"])] = r | dict(government_institution=n)
    out = list(best.values())
    (R / "gov_old_jobs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")
    print(len(rows), "older positions read,", len(out), "kept at", len({r["government_institution"] for r in out}), "institutions")
    return out, un


if __name__ == "__main__":
    main()
