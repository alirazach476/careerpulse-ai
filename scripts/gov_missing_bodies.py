"""Government bodies named as employers in newspaper ads that the first institution list lacked, and branches of bodies already on it.
Line format for NEW: category | level | name | abbreviation | pattern of the employer name in ads."""
import re

NEW = [ln.split("|", 4) for ln in r"""
Authority, board or autonomous body|Federal|National Disaster Risk Management Fund|NDRMF|^NDRMF
Authority, board or autonomous body|Federal|Office of the Military Accountant General||Military Accountant General
Research body|Federal|Institute of Regional Studies, Islamabad|IRS|^Institute of Regional Studies
Research body|Federal|Khan Research Laboratories|KRL|^KRL$
State-owned company|Federal|NADRA Technologies Limited|NTL|^NADRA Technologies
State-owned company|Federal|Raast Payments Pakistan (Private) Limited||^Raast
State-owned company|Federal|Power Information Technology Company|PITC|^Power Information Tech
State-owned company|Federal|Energy Infrastructure Development and Management Company||^Energy Infrastructure Dev
State-owned company|Federal|Pakistan Economic Zones Development and Management Company||^Pakistan Economic Zone
State-owned company|Federal|Jinnah Medical Construction Company, Islamabad||^Jinnah Medical Construction
State-owned company|Federal|Peoples Steel Mills Limited, Karachi||^Peoples Steel
State-owned company|Federal|Karachi Tools, Dies and Moulds Centre|KTDMC|^Karachi Tools
State-owned company|Federal|Global Industrial and Defence Solutions|GIDS|^Global Industrial
Education, training and culture body|Sindh|Cadet College Ghotki||^Cadet College Ghotki
Education, training and culture body|Sindh|Cadet College Sanghar||^Cadet College Sanghar
Education, training and culture body|Khyber Pakhtunkhwa|Cadet College Mohmand||^Cadet College Mohmand
Education, training and culture body|Khyber Pakhtunkhwa|Cadet College Wana||^Cadet College Wana
Education, training and culture body|Khyber Pakhtunkhwa|Karnal Sher Khan Cadet College, Swabi||^Karnal Sher Khan
Education, training and culture body|Khyber Pakhtunkhwa|Pakistan Scouts Cadet College, Batrasi||^Pakistan Scouts Cadet
Education, training and culture body|Punjab|Sadiq Public School, Bahawalpur||^Sadiq Public School
Education, training and culture body|Punjab|Divisional Public Schools and Colleges (Punjab)|DPS|Divisional Public School
Hospital or health institute|Sindh|Shaheed Mohtarma Benazir Bhutto Institute of Trauma|SMBBIT|Benazir Bhutto Institute of Trauma
Hospital or health institute|Sindh|Sindh Institute of Child Health and Neonatology|SICHN|^Sindh Institute of Child Health
Hospital or health institute|Sindh|Sindh Government Services Hospital, Karachi||^Sindh Government Services
Hospital or health institute|Sindh|Regional Blood Centres Sindh||^Regional Blood
Provincial authority, board or company|Sindh|Peoples Primary Healthcare Initiative Sindh|PPHI|^PPHI Sindh
Provincial authority, board or company|Sindh|Sindh Energy Holding Company (Private) Limited||^Sindh Energy Holding
Provincial authority, board or company|Sindh|Sindh Social Protection Authority||^Sindh Social Protection
Provincial authority, board or company|Sindh|Sindh Labour Appellate Tribunal||^Sindh Labour App
Provincial authority, board or company|Sindh|Sindh Bar Council||^Sindh Bar
Provincial authority, board or company|Sindh|Workers Welfare Board Sindh||^Workers Welfare Board Sindh
Provincial authority, board or company|Sindh|Directorate General Health Services Sindh||^Directorate General Health Services Sindh
Provincial authority, board or company|Sindh|Criminal Prosecution Service Sindh||^Criminal Prosecution Services
City, development or local authority|Sindh|Sukkur Water and Sewerage Corporation||^Sukkur Water
City, development or local authority|Sindh|Town and Municipal Committees Sindh||^Town Committee
City, development or local authority|Punjab|Water and Sanitation Agency Bahawalpur|WASA|^WASA Bahawalpur
City, development or local authority|Punjab|Water and Sanitation Agency Hafizabad|WASA|^WASA Hafizabad
City, development or local authority|Punjab|Water and Sanitation Agency Layyah|WASA|^WASA Layyah
City, development or local authority|Punjab|Water and Sanitation Agency Chakwal|WASA|Sanitation Agency Chakwal
City, development or local authority|Punjab|Water and Sanitation Agency Kasur|WASA|Sanitation Agency Kasur
City, development or local authority|Punjab|Water and Sanitation Agency Rahim Yar Khan|WASA|Sanitation Agency Rahim
City, development or local authority|Punjab|Horticulture Agency Jhang||^Horticulture Agency
City, development or local authority|Punjab|Market Committees (Punjab)||^Market Committee
Hospital or health institute|Punjab|Jinnah Institute of Cardiology, Lahore||^Jinnah Institute of Card
Hospital or health institute|Punjab|Nawaz Sharif Institute of Cardiology, Sargodha||^Nawaz Sharif Institute of Card
Hospital or health institute|Punjab|Nawaz Sharif Cardiac Center, Samli Murree||^Nawaz Sharif Cardiac
Hospital or health institute|Punjab|Government Sardar Begum Teaching Hospital, Sialkot||Sardar Begum
Hospital or health institute|Punjab|District Health Authorities (Punjab)|DHA|^District Health Authority
Hospital or health institute|Punjab|Provincial TB Control Program Punjab||^Provincial TB
Public university or degree institute|Punjab|Sargodha Medical College||^Sargodha Medical College
Public university or degree institute|Punjab|Maryam Nawaz Sharif Medical College, Mianwali||^Maryam Nawaz Sharif Med
Provincial authority, board or company|Punjab|Punjab Provincial Cooperative Bank Limited|PPCBL|^PPCBL
Provincial authority, board or company|Punjab|Punjab Kisan Bank Limited||^Punjab Kisan
Provincial authority, board or company|Punjab|Punjab Life Insurance Company||^Punjab Life
Provincial authority, board or company|Punjab|Punjab Rural Municipal Services Company||^Punjab Rural Mun
Provincial authority, board or company|Punjab|Punjab Development Program||^Punjab Development Prog
Provincial authority, board or company|Punjab|Punjab Higher Education Commission|PHEC|^Punjab Higher Education Comm
Provincial authority, board or company|Punjab|Directorate of Civil Defence Punjab||^Directorate of Civil Defence P
Provincial authority, board or company|Punjab|Border Military Police, Dera Ghazi Khan|BMP|^Border Military
Provincial government department|Punjab|Information Technology and Innovation Department Punjab||^Information Technology and Innovation Dep
Public university or degree institute|Khyber Pakhtunkhwa|Ayub Medical College, Abbottabad||^Ayub Medical
City, development or local authority|Khyber Pakhtunkhwa|Water and Sanitation Services Company Kohat|WSSC|Sanitation Services Company Kohat
Provincial authority, board or company|Balochistan|Workers Welfare Board Balochistan||^Workers Welfare Board Bal
Provincial authority, board or company|Balochistan|Peoples Primary Healthcare Initiative Balochistan|PPHI|^PPHI Bal
Hospital or health institute|Balochistan|Sheikh Mohamed Bin Zayed Al Nahyan Institute of Cardiology, Quetta||Bin Zayed Al Nahyan
Hospital or health institute|Gilgit-Baltistan|Shaheed Saif ur Rehman Government Teaching Hospital, Gilgit||^Shaheed Saif
Hospital or health institute|Gilgit-Baltistan|Kuwait Medical Complex, Skardu||^Kuwait Medical
Hospital or health institute|Azad Jammu & Kashmir|Divisional Headquarters Teaching Hospital, Mirpur|DHQ|^Divisional Headquarters Teaching
Education, training and culture body|Punjab|Cadet College Choa Saiden Shah, Chakwal||^Cadet College Choa Sai
State-owned company|Federal|Kissan Support Services (Private) Limited|KSSL|^KSSL$|^Kiss?an Support
Provincial authority, board or company|Khyber Pakhtunkhwa|Policy Board for Medical Teaching Institutions Khyber Pakhtunkhwa||^Policy Board KPK
Regional government department|Azad Jammu & Kashmir|Law, Justice, Parliamentary Affairs and Human Rights Department AJK||^Law,? Justice,? Parliamentary Affairs and Human Rights
""".strip().split("\n")]

# same body under another spelling, or a branch of a body on the list: only the government_institution column is filled, the ad's own name stays
BRANCH = r"""
^AIOU=>Allama Iqbal Open University
^National Defence Univ=>National Defense University
^NUML=>National University of Modern Languages
^NUMS=>National University of Medical Sciences
^LUAWMS=>Lasbela University of Agriculture, Water & Marine Sciences
^GC University Lahore=>Government College University, Lahore
^UET Lahore|^KICS UET=>University of Engineering & Technology, Lahore
^UET Mardan=>University of Engineering & Technology (UET), Mardan
^PUMHS=>Peoples University of Medical & Health Sciences for Women
^Arid Agri=>Pir Mehr Ali Shah Arid Agriculture University
^Khwaja Fareed=>Khawaja Freed University of Engineering & Information Technology, Rahim Yar Khan
^Women University Swabi=>Woman University Swabi
^University of Haveli=>University of Haveli
^University of Sindh Jam=>University of Sindh
^Sindh Madressatul=>Sindh Madresatul Islam University
^Quaid e Azam University=>Quaid-i-Azam University
^SMBBMU=>Shaheed Mohtarma Benazir Bhutto Medical University
^Begum Nusrat=>Begum Nustrat Bhutto Women University, Sukkur
^COMSATS? Univ=>COMSATS University, Islamabad
^Sukkur IBA Univ=>Sukkur IBA University
^IBA School=>Institute of Business Administration
^ICCBS=>University of Karachi
^Air University=>Air University
^PAF IAST=>Pak-Austria Fachhochschule Institute of Applied Sciences and Technology, Haripur
^College of Electrical and Mech=>National University of Sciences & Technology
^Military Engineering Services=>Military Engineer Services
^WASA Lahore=>Water and Sanitation Agency Lahore
^WASA Multan=>Water and Sanitation Agency Multan
^TEPA=>Lahore Development Authority
^CDA Hospital=>Capital Development Authority
^DHA Lahore|^DHA Education=>Defence Housing Authority Lahore
^DHA Karachi=>Defence Housing Authority Karachi
^DHA Islamabad=>Defence Housing Authority Islamabad-Rawalpindi
^HBFC=>House Building Finance Company Limited
^Islamabad Police=>Islamabad Capital Territory Police
^Frontier Corps KPK=>Frontier Corps Khyber Pakhtunkhwa
^Frontier Corps Hospital Turbat|^FC Public School=>Frontier Corps Balochistan
^Pakistan Rangers Punjab=>Pakistan Rangers (Punjab)
^Quaid e Azam Rangers=>Pakistan Rangers (Sindh)
^PDMA Balochistan=>Provincial Disaster Management Authority Balochistan
^PIMS=>Pakistan Institute of Medical Sciences, Islamabad
^SIUT|^Sindh Institute of Medical Sciences=>Sindh Institute of Urology and Transplantation
^Civil Hospital Karachi=>Dr Ruth K. M. Pfau Civil Hospital, Karachi
^Shaikh Zayed Hospital Lahore=>Shaikh Zayed Postgraduate Medical Institute, Lahore
^DHQ (Hospital|Government)=>District and Tehsil Headquarters Hospitals (Punjab)
^PAEC|^KINPOE=>Pakistan Atomic Energy Commission
^NDC / NESCOM|^NESCOM|^Islamabad Medical Complex=>National Engineering and Scientific Commission
^PAC Hospital=>Pakistan Aeronautical Complex, Kamra
^(Saleem Nawaz )?Fazaia(?!.*Medical)=>Fazaia schools and colleges (Pakistan Air Force)
^PAF .*Hospital=>PAF Hospitals
^Pakistan Air Force|^Fazaia.*Medical=>Pakistan Air Force
^Pakistan Navy|^Bahria College|^Pakistan Maritime Museum=>Pakistan Navy
^CMH=>Combined Military Hospitals
^Army Public|^Army Burn Hall|Garrison Education=>Army Public Schools and Colleges System
Ordnance Depot=>Ordnance Depots (Pakistan Army)
Ordnance (Unit|Cent)|\bEME\b|Army Aviation|Ammunition Depot|^Army (Canine|Selection)|Army Service Corps|\bASC\b|Regimental Center|^Mujahid Regiment|Army Survey|^Military Green|^Station Health|^CMT&SD|Pakistan Army$=>Pakistan Army
^Cantt Public=>Cantonment Boards (under Military Lands and Cantonments)
^ASF Public=>Airports Security Force
^Fauji Foundation=>Fauji Foundation
^NLC=>National Logistics Corporation
^National Police Foundation=>National Police Foundation
^Pakistan Railways=>Pakistan Railways
^State Bank Off=>State Bank of Pakistan
^Bank of Punjab=>Bank of Punjab
^Ministry of Energy Power=>Power Division
^Directorate of Hajj=>Hajj and Umrah Directorate
^DigiSkills=>Ignite National Technology Fund
^Deputy Commissioner=>Divisional Commissioner and Deputy Commissioner offices (every district)
^District Council|^Zila=>Zila and Union Councils
^Municipal Committee Kharan=>Local Government and Rural Development Department Balochistan
^District and Session Court Karachi=>District Judiciary Sindh
^Elite Police=>Punjab Police
^Excise and Taxation Department Punjab=>Excise, Taxation and Narcotics Control Department Punjab
^Forest Department (Lahore|Punjab)|^Upgradation of Green=>Forest, Wildlife and Fisheries Department Punjab
^Wildlife Department Sindh=>Forest and Wildlife Department Sindh
^Fisheries Department KPK=>Livestock, Fisheries and Cooperatives Department Khyber Pakhtunkhwa
^Agriculture Engineering Department Sindh=>Agriculture, Supply and Prices Department Sindh
^Livestock Animal Husbandry Sanghar=>Livestock and Fisheries Department Sindh
^Horse Mule=>Livestock and Dairy Development Department Punjab
^Sugarcane Research=>Ayub Agricultural Research Institute, Faisalabad
^Beekeeping=>National Agricultural Research Centre
^Punjab Agriculture Marketing=>Punjab Agricultural Marketing Regulatory Authority
^Board of Management Sundar=>Punjab Industrial Estates Development and Management Company
^Daanish School=>Punjab Daanish Schools and Centers of Excellence Authority
^Special Education Department Toba|^Government Special Education=>Special Education Department Punjab
^TEVTA Punjab|^Government College of Technology=>Technical Education and Vocational Training Authority Punjab
^Government (Associate|Islamia)=>Higher Education Department Punjab
^Workers Welfare School=>Punjab Workers Welfare Fund
^Chief Minister=>Chief Minister's Office Punjab
^Law Parliamentary Affairs & Crim=>Law and Parliamentary Affairs Department Sindh
^Irrigation Department (Khanpur)=>Irrigation Department Punjab
^Irrigation Department (Mithrao|Thar)|Drainage Division$=>Irrigation Department Sindh
^Public Health Engineering Division=>Public Health Engineering and Rural Development Department Sindh
^Highway Division|^Communication and Works Department Thatta=>Works and Services Department Sindh
^Education Department (Dadu|Jacobabad|Sujawal|Thatta)=>School Education and Literacy Department Sindh
^Education Department (Karak|Peshawar|Swabi)=>Elementary and Secondary Education Department Khyber Pakhtunkhwa
^Health Department (Malir|Sujawal|Thatta)=>Health Department Sindh
^Revenue Department Makran=>Board of Revenue Balochistan
^IBA (Institute of Emerging|Public School)=>Sukkur IBA University
^PEC Graduate Engineer=>Pakistan Engineering Council
^Product Development Center Sialkot=>Small and Medium Enterprises Development Authority
^Punjab House Rawalpindi=>Communication and Works Department Punjab
^Sheikh Zayed Federal=>Shaikh Zayed Postgraduate Medical Institute, Lahore
^DSF Corps=>Pakistan Army
""".strip().split("\n")
NEW_RX = [(re.compile(x[4]), x[2]) for x in NEW]


def branch(name, listed):
    """Institution for an employer name printed in an ad, or None. Targets that are not on the list are ignored (see check())."""
    for rx, n in NEW_RX:
        if rx.search(name) and n in listed:
            return n
    for ln in BRANCH:
        p, n = ln.split("=>")
        if n in listed and re.search(p, name):
            return n
    return None


def check(listed):
    return [ln for ln in BRANCH if ln.split("=>")[1] not in listed]
