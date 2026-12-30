"""Industry of companies on the second list (see global_sectors.py)."""
S2 = """
retail: Crate and Barrel|Neiman Marcus|Louis Vuitton|the LEGO Group|Guitar Center|The GIANT Company|Follett|Ashley Furniture|Pacific Sunwear|PVH Corp.|Aéropostale|francesca's|Hot Topic|Bass Pro Shops|LUSH North America|RH|Total Wine & More|Renewal by Andersen|ASDA|rue21|Capri Holdings|Aritzia|Payless ShoeSource|Skechers U.S.A.|The Buckle|Men's Wearhouse|Walgreens Boots Alliance|Guess?|Fossil Group|Finish Line|Tillys|Prime Communications|The Container Store|Hannaford|RaceTrac|Casey's|SAS Retail Services|ALDO Group|Pet Supplies Plus|The Vitamin Shoppe|World Market|Charlotte Russe|Altar'd State|Savers|Ingles Markets|Weis Markets|Torrid|Zumiez|Zulily|Giant Food|TCC Verizon Authorized Retailer|Clarks|Warby Parker|Lowes Foods|Swarovski|Cotton On|Marks & Spencer|SpartanNash|Tory Burch|Plato's Closet|Build-A-Bear|Camping World|Nespresso|Columbia Sportswear|Kendra Scott|WinCo Foods|Barnes & Noble Education|Chanel|Books-A-Million|Visionworks|Gucci|Conn's|Lane Bryant|Big 5 Sporting Goods|Bealls|Von Maur|Pilot Flying J|Spirit Halloween|Safelite|Rent-A-Center|Maurices
restaurant: Darden|TGI Fridays|Zaxby's|BJ's Restaurants|Noodles & Company|Tropical Smoothie Cafe|Cold Stone Creamery|Dutch Bros.|Ruby Tuesday|Hooters|Nothing Bundt Cakes|Peet's Coffee|Hardee's|Steak ‘n Shake|Smoothie King|Wingstop|Jamba|Firehouse Subs|Marco's Pizza|Krispy Kreme|MOD Pizza|Caribou Coffee|First Watch|Bojangles'|Crumbl Cookies Franchises|Potbelly Sandwich Works|Shake Shack|Delaware North
hotel: Extended Stay America|Marriott Vacations Worldwide|Bluegreen Vacations|Great Wolf Lodge|Aimbridge Hospitality|Norwegian Cruise Line Holdings Ltd|Fairmont Hotels & Resorts|Towne
leisure: SeaWorld Parks & Entertainment|Lucky Strike Entertainment
fitness: Gold's Gym|Crunch Fitness|Anytime Fitness
beauty: Sport Clips|Milan Laser Hair Removal|Ideal Image
health: AMR|Texas Children's Hospital|Weill Cornell Medicine|BJC HealthCare|NYC Health + Hospitals|AdventHealth Corporate|Dana-Farber Cancer Institute|UCLA Health|University Hospitals Parma Medical Center|Rush University Medical Center|Allina Health|Beth Israel Deaconess Medical Center|OhioHealth|Hackensack Meridian Health|UNC Health|Montefiore Medical|Oak Street Health|Scripps Health|Beaumont Health|Thomas Jefferson University and Jefferson Health|Nationwide Children's Hospital|Prime Healthcare Services|Parallon|Mercy Health|CITYMD|UnityPoint Health|Fred Hutch Cancer Center|Lehigh Valley Hospital and Health Network|RWJBarnabas Health|Methodist Health System|Steward Health Care System|Universal Health Services, Inc.|HonorHealth|Atlantic Health System|OSF HealthCare|TeamHealth|Allegheny Health Network|The Ohio State University Wexner Medical Center|St. Luke's Health System|Geisinger|CSL Plasma|Structure Health
therapy: Select Medical|ATI Physical Therapy|Hopebridge
homecare: Home Instead|Amedisys|Trilogy Health Services|Life Care Centers of America|Atria Senior Living|Visiting Angels|Lincare|Apria Healthcare|Service Corporation International
dental: PDS Health
university: Princeton University|Georgetown University|Temple University|Texas Tech University|University of Phoenix|University of Connecticut|Western Governors University|Georgia State University|University of North Texas|UC Santa Barbara|UT Dallas|LSU|Colorado State University|University of Alabama at Birmingham|Oregon State University|University of Oklahoma|CUNY (City University of New York)|University of Texas at Arlington|UC Riverside|Virginia Commonwealth University|Oklahoma State University|Clemson University|Case Western Reserve University|University of South Carolina|Brown University|Auburn University|The University of Kansas|Syracuse University|Stony Brook University|Tufts University|The University of Massachusetts Amherst|Wayne State|University of Delaware|Rice University|University of Houston System|University of Houston|SUNY Buffalo|Drexel University|RIT (Rochester Institute of Technology)|West Virginia University|University of Oregon|San José State University|UC Santa Cruz|DePaul University|The University of Alabama|Caltech (California)|Boston College|UNC Charlotte|University of Nebraska–Lincoln|Kansas State University|Loyola University Chicago|University of Texas at San Antonio|American University|University of Louisville|Dartmouth
school: Houston ISD|Fairfax County Public Schools|K12|WyzAnt|Orange County Public Schools (FL)|Charlotte-Mecklenburg Schools|EF (Education First)|Wake County Public Schools|Denver Public Schools|Clark County School District|KIPP Schools|Broward County Public Schools
bank: First Citizens Bank|Itaú Unibanco|Woodforest National Bank|Union Bank|Crédit Agricole|Bank of China|Nomura|Natixis|Bread Financial|SoFi|Revolut|Empower
invest: Citadel|CME Group|Susquehanna International Group|Jane Street|Intercontinental Exchange|Brown Brothers Harriman|Jefferies|SEI Investments|Invesco|LSEG (London Stock Exchange Group)|AllianceBernstein|PIMCO|Nasdaq|FINRA|MSCI|Optiver|Citco|The Blackstone Group|Computershare|Equitable Advisors
mortgage: Veterans United Home Loans
insurance: USI Insurance Services|Lockton Companies|Blue Shield Of California|Bankers Life|Zurich Insurance|Goosehead Insurance|CSAA Insurance Group, a AAA Insurer|CNA|Swiss Re|Guardian Life|National General Insurance|Mutual of Omaha|Auto-Owners Insurance|GoHealth|AmTrust Financial|EMPLOYERS|Blue Cross and Blue Shield of North Carolina|AAA The Auto Club Group|Thrivent|Amica Insurance
consulting: Oliver Wyman|ERM|Forrester|L.E.K. Consulting|BearingPoint|Analysis Group|GEP|UL Solutions
accounting: Forvis Mazars Group|CohnReznick|Ryan|alliantgroup, LP|CBIZ|Jackson Hewitt
itservices: CompuCom|NTT DATA Business Solutions|Lionbridge|BairesDev|Revature|Mu Sigma|HTC Global Services|ITC Infotech|LanceSoft|Artech L.L.C.|Luxoft|Synechron|System Soft Technologies|CitiusTech|Ciber|Fractal|Ness Digital Engineering|HCL Global Systems|TeKnowledge|Xceltech|eTeam|Fast Enterprises|Belcan
software: Amadeus|Allscripts|Tyler Technologies|BlackBerry|Pegasystems|McAfee|MicroStrategy|Gusto|Hyland|AppFolio|Meditech|Veritas Technologies|Cornerstone OnDemand|LexisNexis Risk Solutions|Paycor|eClinicalWorks|Dynatrace|Odoo|Meltwater|Mindbody|Epicor Software|Medallia|Inovalon|PowerSchool Group|Blue Yonder|Insperity
internet: Snap|Vacasa|Ubisoft|Rakuten International|Box|Noom|BYJU'S|Criteo|AOL|Zynga|CareerBuilder|Shutterfly|Tencent
security: Brink's, Incorporated
chip: Samsung Austin Semiconductor|TSMC|AMS|Samsung Semiconductor Inc (US)|STMicroelectronics
pharma: bioMérieux|Exact Sciences|Beckman Coulter Diagnostics
manufacturing: Smith+Nephew|ZF Group|Bridgestone Americas|BMW Group|ArcelorMittal|Air Liquide|DENSO|Mercedes-Benz Group|Hilti North America|Peloton Interactive|Kohler Co.|W. L. Gore & Associates|Linde|Toyota Motor Corporation|International|LG Electronics|Samsung Electronics America|Mitsubishi|Lucid Motors|Nissan North America|Nissan|Harley-Davidson, Inc.|Hyundai Motor Company|Atlas Copco Group|Air Products|Align Technology|Olympus Corporation|Quad|Volkswagen Group|OTIS|BorgWarner|JLR|Canon U.S.A.|Daikin|Univar Solutions|Polaris|PACCAR|LyondellBasell|Michelin|Schweitzer Engineering Laboratories|United States Steel|Daimler Truck North America|Cruise|Hitachi
consumer: The Clorox Company|JBS|Reynolds American|Coty|Avon|SC Johnson|Altria|Coca-Cola Consolidated|Hasbro|The J.M. Smucker Co.
aerospace: General Dynamics Electric Boat|Gulfstream|Westinghouse|Moog Inc.|Embraer|Peraton
energy: TotalEnergies|Koch|Marathon Petroleum|ConocoPhillips|ESS|Vestas Wind Systems|Rio Tinto|Freeport-McMoRan|Occidental Petroleum
utility: Southern California Edison|Exelon|Dominion Energy|Southern Company|EDF|DTE Energy|Entergy
airline: Swissport|Alaska Airlines|Spirit Airlines|Frontier Airlines|Unifi|Allegiant Air|Republic Airways
parcel: Expeditors|UNFI|CEVA Logistics|Kuehne+Nagel|Gordon Food Service|DB Schenker|Echo Global Logistics|McLane Company|DHL Global Forwarding, Freight
trucking: Schneider|Marten Transport|U.S. Xpress|Swift Transportation|Werner Enterprises
rail: Metropolitan Transportation Authority
staffing: Michael Page|Beacon Hill|Tenth Revolution Group|Magnit Global|GRANDISON MANAGEMENT|CareerStaff Unlimited|PeopleReady|PeopleShare|AppleOne|Vaco|All American Healthcare|connectRN|Populus Group
bpo: West Technology Group|iQor|IBEX Global|ResultsCX|Arise
telecom: UScellular|Orange|Bell|Granite Telecommunications|Crown Castle|Frontier
media: Condé Nast|SiriusXM|Penguin Random House|HMH Education|Sinclair Broadcast Group|Universal Music Group
agency: OMD|Horizon Media|Weber Shandwick|Hibu|Mosaic North America|Havas Media|MRM|FleishmanHillard
realestate: RE/MAX|Coldwell Banker
property: Regus|Willow Bridge Property Company|Public Storage|American Campus Communities|The Connor Group|Bozzuto
engineering: Tetra Tech|Worley|Whiting-Turner|Mott MacDonald|Skanska|TRC Companies|Clark Construction Group|D.R. Horton|Lennar
government: United States House of Representatives|US Forest Service|State of Michigan|State of California|Texas Health and Human Services Commission|Los Angeles County|State of Florida|Centers for Disease Control and Prevention|U.S. Senate|Texas Department of Criminal Justice|Environmental Protection Agency
nonprofit: United Nations|City Year|AmeriCorps|ETS|Girl Scouts USA|Self Employed Womens Association|Habitat for Humanity|Volunteers of America
research: Sandia National Laboratories|Los Alamos National Laboratory|Battelle|Lawrence Berkeley Lab|The Broad Institute
autoservice: Mavis Tire|Pep Boys|Copart|Servpro Industries
legal: Morgan & Morgan
travel: American Express Global Business Travel
distribution: Tech Data|Avnet
services: Healthcare Services Group|Terminix|RGIS|Lifetouch|WIS International|Aptive Environmental|2020 Companies
"""
