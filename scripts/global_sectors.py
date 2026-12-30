"""Industry of listed companies, used only to choose AI-written example roles when no real ad was found."""
from global_sectors2 import S2
from global_sectors3 import S3

_S = """
retail: Amazon|Walmart|Best Buy|Kroger|Publix|Costco Wholesale|Dollar General|H E B|H&M|Sam's Club|Sears|JCPenney|Victoria's Secret|Trader Joe's|lululemon|Safeway|American Eagle Outfitters|The TJX Companies, Inc.|Goodwill|Rite Aid|Forever 21|Office Depot|GameStop|Barnes & Noble|Dillard's|Burlington Stores|Meijer|Wegmans Food Markets|Zara|Food Lion|Urban Outfitters|adidas|Menards|Lidl|Hy-Vee|Uniqlo|Sprouts Farmers Market|Harris Teeter|Kmart|Toys "R" Us|Academy Sports + Outdoors|REI|Hobby Lobby|Albertsons Companies|Anthropologie|Ralph Lauren|J. Crew|Express|Bloomingdale's|GNC|BJ's Wholesale Club|DSW|Tesco|Stop & Shop|Ace Hardware|Big Lots|JOANN Stores|Levi Strauss|Fred Meyer|Tractor Supply|Primark|The Fresh Market|Winn-Dixie|Sally Beauty|Ann Taylor|Coach|David's Bridal|Journeys|Claire's Stores|Harbor Freight Tools|Vans|Party City|The Children's Place|Jewel-Osco|RadioShack|Pier 1 Imports|Tiffany & Co.|Luxottica|Circle K|Love's Travel Stops & Country Stores|Speedway|IKEA|Bath & Body Works|Ulta Beauty|Family Dollar Stores|Dollar Tree|Belk|Five Below|Michaels|Carter's|Sherwin-Williams|Wawa|Sheetz|QuikTrip|Whole Foods Market|ALDI|Target
restaurant: McDonald's|Domino's|Burger King|Chick-fil-A Restaurants|Chick-fil-A Corporate|Taco Bell|Dunkin'|Wendy's|Applebee's|KFC|Panda Restaurant Group|Cracker Barrel|Chili's Grill and Bar|Texas Roadhouse|Sonic|Outback Steakhouse|The Cheesecake Factory|Dairy Queen|Papa John's|Red Lobster|In-N-Out Burger|Little Caesars Pizza|Tim Hortons|Waffle House|Jersey Mike's|Bob Evans Restaurants|Popeyes|Culver's|Jack in the Box|Subway|Panera Bread|Buffalo Wild Wings|Raising Cane's|Five Guys|Arby's|Jimmy John's|Whataburger|P.F. Chang's|Sodexo|Compass Group
hotel: IHG Hotels and Resorts|Omni Hotels|Four Seasons|Royal Caribbean Group
leisure: AMC Entertainment|Cinemark|Universal Orlando Resort|Chuck E. Cheese|Six Flags|Regal
fitness: The Y (YMCA)|Life Time|Planet Fitness|LA Fitness|24 Hour Fitness|Orangetheory Fitness|Equinox
beauty: Great Clips|European Wax Center
massage: Massage Envy
health: HCA Healthcare|Kaiser Permanente|Northside Hospital|UPMC|Baylor Scott & White Health|NYU Langone Health|Mount Sinai Health System|Intermountain Health|Johns Hopkins Health System|Massachusetts General Hospital|UT Southwestern Medical Center|MD Anderson Cancer Center|NHS|Atrium Health|Northwestern Medicine|Inova|Novant Health|Houston Methodist|Genesis HealthCare|Boston Children's Hospital|Indiana University Health|Kindred Hospitals|Brigham and Women's Hospital|Duke Health|CHRISTUS Health|Orlando Health|Henry Ford Health|BayCare Health System|Advocate Aurora Health|Fresenius Medical Care|DaVita|UCHealth|Mayo Clinic
therapy: Encompass Health
homecare: Maxim Healthcare|BAYADA Home Health Care|Brookdale Senior Living|Aveanna Healthcare|PruittHealth
dental: Aspen Dental|Heartland Dental
vet: Banfield Pet Hospital|VCA|PetSmart|Petco
university: University of Michigan|NYU (New York University)|Columbia University|Texas A&M University|University of Pennsylvania|Arizona State University|UC San Diego|University of Minnesota|Northwestern University|Penn State|MIT|Rutgers University|University of Maryland|University of Florida|University of Chicago|Indiana University|University of California Berkeley|Georgia Tech|University of Pittsburgh|UC San Francisco|UC Davis|University of Illinois at Urbana-Champaign|Boston University|Cornell University|University of Utah|Brigham Young University (BYU)|University of Illinois Chicago|UNC Chapel Hill|North Carolina State University|University of Georgia|Virginia Tech|UC Irvine|University of Colorado Boulder|University of South Florida|University of Central Florida|George Washington University|Florida State University|Iowa State University|University of Missouri|Florida International University|University of Arizona|University of Wisconsin-Madison|University of Iowa
school: New York City Department of Education|Success Academy Charter Schools|Chicago Public Schools|Dallas Independent School District|Varsity Tutors
childcare: Bright Horizons Family Solutions|KinderCare Learning Centers|The Goddard School
bank: Wells Fargo|Bank of America|Citi|UBS|J.P. Morgan|TD|BNP Paribas|Northern Trust|Société Générale|Fifth Third|Regions Financial|KeyBank|Navy Federal Credit Union|BBVA|Huntington Bank|MUFG|SunTrust|NatWest Group|HSBC|Goldman Sachs|Citizens|OneMain Financial
invest: Vanguard|BlackRock|Edward Jones|TIAA|Ameriprise|Macquarie Group|Raymond James Financial|Fisher Investments|Capital Group|T. Rowe Price|LPL Financial|Morningstar|Moody's|Bloomberg|SS&C
mortgage: Rocket|United Wholesale Mortgage (UWM)|loanDepot|Better|Freddie Mac|Fannie Mae
insurance: Liberty Mutual Insurance|Progressive|Elevance Health|AIG|Prudential|MetLife|New York Life|Allianz|Principal Financial Group|Chubb|Farmers Insurance Group|Molina Healthcare
consulting: McKinsey & Company|Boston Consulting Group|Bain & Company|ZS Associates|Kearney|Advisory Board|Huron Consulting Group|Alvarez & Marsal|FTI Consulting|GLG|Korn Ferry|ICF
accounting: KPMG|BDO|Grant Thornton
itservices: IBM|Tata Consultancy Services|CGI|Fujitsu|Mphasis|UST|Mastech Digital|Publicis Sapient|Zensar Technologies|Coforge|Larsen & Toubro|World Wide Technology|Cyient|Rackspace Technology|Patni Computer Systems|EXL Service|Compunnel|KPIT Technologies|FDM Group|LTM Limited|Persistent Systems|Globant|SAIC|Hitachi Vantara|Insight|HCLTech|Collabera|Deloitte|Leidos|Alight Solutions
software: Microsoft|Dell Technologies|ADP|VMware|Paycom|UKG|Paychex|Informatica|Paylocity|Nutanix|Reynolds and Reynolds|Cox Automotive|Yardi Systems|Akamai|CA Technologies|Palantir Technologies|MathWorks|Shopify|IHS Markit|Epic|Sage|NetApp|Fiserv|Intuit|National Instruments
internet: Google|Apple|Meta|Freelancer|Wayfair|LinkedIn|Expedia Group|TikTok|Yahoo|Angi|Groupon|X|Booking.com|Glassdoor|Stitch Fix|ByteDance|CARVANA
telecom: AT&T|Verizon|DISH|Lumen|Juniper Networks|Huawei Technologies|Cellular Sales|Motorola Mobility|Comcast
chip: WD|ASML|Marvell Technology
pharma: Thermo Fisher Scientific|Takeda Pharmaceuticals|Boehringer Ingelheim|Catalent Pharma|MilliporeSigma|Charles River Laboratories|Novo|Parexel|Merck
manufacturing: Honeywell Technologies|Tesla|GE|Caterpillar|3M|BASF|Henkel|Toyota North America|Panasonic|Georgia-Pacific|Parker Hannifin|Magna International|Trane Technologies|PPG|Safran|Saint-Gobain|Techtronic Industries North America|HARMAN|ALSTOM|WestRock|International Paper|Fastenal|Uline|Rolls-Royce|Garmin|Siemens|Siemens Digital Industries Software|Medline Industries|Whirlpool Corporation|Volvo Group
consumer: The Coca-Cola Company|Nestlé|General Mills|Anheuser-Busch InBev|Red Bull|Tyson Foods|Colgate-Palmolive|GALLO|Southern Glazer's Wine & Spirits|Hallmark|ADM|Cargill|Estée Lauder Companies|Reckitt
aerospace: General Atomics|Airbus|L3Harris|MITRE
energy: SLB|ExxonMobil|Shell|Chevron|bp|Baker Hughes|Halliburton
utility: National Grid|Duke Energy|Pacific Gas and Electric
airline: American Airlines|Delta Air Lines|United Airlines|Southwest Airlines|SkyWest Airlines
parcel: UPS|US Postal Service|DHL Supply Chain|DHL Express|The UPS Store|MAERSK
trucking: Total Quality Logistics|J.B. Hunt Transport|Hogan Transportation Companies|Penske Truck Leasing|First Student
rail: Union Pacific
carrental: Hertz|Enterprise Mobility
staffing: Kforce|Kelly|Express Employment Professionals|Cross Country|MedPro Healthcare Staffing|AMN Healthcare|MarketSource|CROSSMARK|Premium Retail Services|Everforth Apex Systems|Aerotek|TEKsystems
bpo: Alorica|Convergys
media: Warner Bros. Discovery|Anonymous Content|iHeartMedia
agency: Kantar|Epsilon|Merkle|Dentsu|Edelman
legal: LexisNexis Legal & Professional
realestate: Keller Williams|eXp Realty|Compass
property: CBRE|Jones Lang LaSalle|WeWork|Extra Space Storage|Vivmark Residential|FirstService Residential
engineering: Jacobs|WSP|Kiewit Corporation|Gensler|Arup|Burns & McDonnell|Black & Veatch|HDR|Kimley-Horn|Bechtel
government: US Department of Veterans Affairs|United States Federal Government|US Department of Defense|NIH|IRS|World Bank Group|US Census Bureau|NASA|Social Security Administration|TSA (Transportation Security Administration)|U.S. Department of State
military: US Army|US Navy|US Air Force|US Marine Corps|US Coast Guard
nonprofit: American Red Cross|The Salvation Army|Boys & Girls Clubs of America|Planned Parenthood
autoservice: AutoZone|O'Reilly Auto Parts|Discount Tire|Advance Auto Parts|CarMax
aidata: Appen
directsales: Power Home Remodeling|Vector Marketing|Vivint
services: Cintas|ABM Industries|TruGreen|Asurion|UniFirst
health2: ScribeAmerica
consulting2: Slalom
staffing2: Experis|ManpowerGroup
software2: Teradata
"""
SECTOR = {n: k.strip().rstrip("2") for k, v in (x.split(":", 1) for x in _S.strip().splitlines()) for n in v.strip().split("|")}
SECTOR |= {n: k.strip() for k, v in (x.split(":", 1) for x in (S2 + S3.lstrip()).strip().splitlines()) for n in v.strip().split("|") if n not in SECTOR}
