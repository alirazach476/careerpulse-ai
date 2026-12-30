"""Correct employer names that came from a board code, in every country file.  python scripts/fix_employer_names.py [tag ...]

The code is matched together with its job system, because one code can belong to two companies
(cc is Climate Corps on Greenhouse and Chanel on Workday).
"""
import csv
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from user_list_companies import ROOT, no_staff_names

csv.field_size_limit(10**9)
TAGS = ("india", "usa", "uk", "canada", "australia", "germany", "uae", "saudi", "qatar", "kuwait", "bahrain", "oman", "singapore", "malaysia", "indonesia", "philippines", "thailand", "vietnam", "japan", "korea", "china", "hongkong", "macau", "taiwan", "france", "pakistan", "italy", "newzealand", "southafrica", "westindies", "bangladesh", "russia", "spain")
NAMES = {("workday" if k[0] == "w" else "lever" if k[0] == "l" else "ashby" if k[0] == "a" else "greenhouse", k[2:]): v for k, v in (x.split("=", 1) for x in (
    "w:elparaguas=Grupo Paraguas|a:fonio=fonio|a:g2=G2|a:gt-hq=GT|g:hotmartcareersesp=Hotmart|g:li-thermal-works=Thermal Works|w:lsi=Arxada|g:rithumliboard=Rithum|g:soficonv=Sofico|g:spcareers=Socialpoint|l:tryjeeves=Jeeves|w:woden=IKEA (Canary and Balearic Islands)|w:enagas=Enagás|g:dlocal=dLocal|w:adient=Adient|g:senndertechnologies=sennder|w:cc=Chanel|w:nshs=Endeavor Health|w:ufpi=UFP Industries|w:choa=Children's Healthcare of Atlanta|w:nmhs=North Mississippi Health Services|w:sfmc=Saint Francis Healthcare System|w:mtb=M&T Bank|w:tamus=Texas A&M University System|w:selinc=Schweitzer Engineering Laboratories|w:weis=Weis Markets|g:lpc=Lincoln Property Company|w:osu=The Ohio State University|w:csusystem=Colorado State University System|w:rrhs=Rochester Regional Health|g:successacademycharterschool=Success Academy Charter Schools|w:creditacceptance=Credit Acceptance|w:cvgrp=CVG|a:finalroundai=Final Round AI|g:skylotechnologies=Skylo Technologies|g:strongholdim=Stronghold Investment Management|l:ninjavan=Ninja Van|g:boldbusiness=Bold Business|g:nomiso=NomiSo|a:joist-ai=Joist AI|w:medimarketgroup=Medi-Market|w:sellagroup=Gruppo Sella|w:eng=Engineering Ingegneria Informatica|w:q8hcm=Q8 (Kuwait Petroleum)|w:seminolehardrock=Hard Rock|w:agcbio=AGC Biologics|g:gympass=Wellhub|a:lilt-production=LILT|l:tsmg=TSMG|w:ttiemea=Techtronic Industries (TTI)|a:veliu=Veliu|w:silgandispensing=Silgan Dispensing|w:cip=Copenhagen Infrastructure Partners|w:wmeimg=WME|w:carharttwip=Carhartt WIP|g:scalapaysrl=Scalapay|l:scalapaysrl=Scalapay|a:scalapaysrl=Scalapay|w:demegroup=DEME Group|w:dssmith=DS Smith|w:villeroyboch=Villeroy & Boch|w:lombardodier=Lombard Odier|w:pierrefabre=Pierre Fabre|w:mvh=Antech|w:theirc=International Rescue Committee|w:madrigalpharma=Madrigal Pharmaceuticals|w:tmhcc=Tokio Marine HCC|w:sonymusiccareersitaly=Sony Music|g:sonymusiccareersitaly=Sony Music|w:revlonmanufacturing=Revlon|w:hysteryale=Hyster-Yale|w:hbfuller=H.B. Fuller|w:talentmanagementsolution=Contour Software|w:atsg=XTIUM|w:surbanajurong=SMEC (Surbana Jurong)|w:galileo=Galileo Global Education|w:fina=Deloitte|w:bdf=Banque de France|w:mouvrh=fresh. (Mouv'RH)|w:hrhub=Euronext|w:nrf=Norton Rose Fulbright|w:lgroup=L-Acoustics|w:resideetudes=Réside Études|w:bernergroup=Berner|w:manh=Manhattan Associates|w:neosoft=Néosoft|w:terega=Teréga|w:endurance=Sompo|w:sonymusiccareersfrance=Sony Music|g:sonymusiccareersfrance=Sony Music|l:c12qe=C12|l:foresea-technologies=OVRSEA|l:tryriot=Riot|g:ddome=DataDome|g:planetlabs=Planet Labs|g:decathlontechnology=Decathlon Technology|g:mirakllabs=Mirakl|g:go1eu=Go1|a:beparallel=Parallel|a:epackpro=ePackPro|l:unisoninfra=Unison|l:mistral=Mistral AI|a:mistral=Mistral AI|w:ctbcholding=CTBC|g:tomofunfurbo=Tomofun (Furbo)|w:veritiongroup=Verition Group|g:veritiongroup=Verition Group|w:christies=Christie's|g:mwinternshipprogram=Marshall Wace|w:ah=Aven Hospitality|w:cmno=CMS|l:cmgx=Capital Markets Gateway (CMG)|g:ogroup=OKX|g:careers=Vaidio|g:xntltd=XNT|a:lyte=Lyte|w:connect=ZT Systems|w:options-it=Options IT|w:baincapital=Bain Capital|g:oldmissioncapital=Old Mission Capital|w:harbourvest=HarbourVest|w:canadagoose=Canada Goose|w:gtweed=Greene Tweed|w:tollgroup=Toll Group|a:kandou-ai=Kandou AI|a:d-matrix=d-Matrix|w:charleskeith=CHARLES & KEITH|a:fireworkhq=Firework|g:fireworkhq=Firework|a:ridealso=ALSO|w:worldwide=Worldwide Clinical Trials|g:testendouble=ACT Group|w:lighting=Signify|w:averis=RGE (Averis)|w:kidsii=Kids2|w:jas=JAS Worldwide|l:dnb=Dun & Bradstreet|w:clarioclinical=Clario|w:hoganas=Höganäs|w:wattswater=Watts Water Technologies|w:creationtech=Creation Technologies|w:ottoint=Otto International|w:xboxgaming=Microsoft Gaming (Blizzard, Xbox)|w:storaenso=Stora Enso|w:nba=NBA|a:overview=Overview.ai|w:calyx=Perceptive Imaging (Calyx)|l:metaprise.ai=Metaprise|w:som=SOM|g:lgresearch=LG AI Research|g:pubgcorporation=PUBG (KRAFTON)|w:boseallaboutme=Bose|a:protopie=ProtoPie|w:unhcr=UNHCR|w:diptyqueparis=diptyque|w:resmed=Resmed|g:siei=Sony Interactive Entertainment|l:tx-inc.com=Telexistence (TX Inc.)|l:zoyi=Channel Corp (Channel Talk)|a:tinkermode=MODE|a:aiand=ai&|w:nb=Neuberger|a:sierra-jp=Sierra|w:shhotelsandresorts=Starwood Hotels (SH Hotels & Resorts)|w:umgc=UMGC|w:biibhr=Biogen|w:rhe=Rhenus|l:clovirtualfashion=CLO Virtual Fashion|w:ouryahoo=Yahoo|l:cagents=CAI|w:unitytech=Unity|a:applied=Applied Intuition|l:applike=adjoe|a:akur8=Akur8|g:coupanginternal=Coupang|w:fil=Fidelity International|w:bydeluxe=Deluxe|l:ispace-inc=ispace|l:bluebottlecoffee=Blue Bottle Coffee|a:polene-paris=Polène|w:nngroup=NN Group|w:ultragenyxpharmaceutical=Ultragenyx|w:weforum=World Economic Forum|w:tempurpedic=Tempur|l:arcteryx.com=Arc'teryx|w:stellamccartney=Stella McCartney|w:taylormadegolf=TaylorMade|w:smithweb=Smith|g:rakutenmedicaljpn=Rakuten Medical|w:wnc=WNC (Wistron NeWeb)|w:mii=MiTek|w:strongtie=Simpson Strong-Tie|w:biomarpeople=BioMar|w:rockwoolgroup=ROCKWOOL Group|w:mhs=FORTNA"
    "|w:spinmaster=Spin Master|w:tcbrands=Topgolf Callaway Brands|w:theaccessgroup=The Access Group|l:brooksrunning=Brooks Running|l:clearer=Clearer.io|l:uei=UEI|a:what3words=what3words|g:persefoniaiinc=Persefoni|g:go1vn=Go1|w:minor=Minor International|w:peopleplus=Siam Commercial Bank (SCB)|w:osp=Osotspa|w:sbdinc=Stanley Black & Decker|w:onelinxens=Linxens"
    "|w:yeticoolers=YETI|w:csagroup=CSA Group|w:thinkbrg=Berkeley Research Group|w:psg_careers=PSG Global Solutions|w:mynt=Mynt (GCash)|w:languageline=LanguageLine Solutions|w:globe=Globe Telecom|w:acquireai=Acquire Intelligence"
    "|w:allegromicro=Allegro MicroSystems|w:archgroup=Arch Capital Group|w:venaenergy=Vena Energy|w:weareeverise=Everise|w:irhythmtech=iRhythm|w:communitybrands=Momentive Software"
    "|w:mdtkangaroo=MiniMed|w:peak6group=PEAK6|w:fph=First Philippine Holdings|w:athenago=Athena|w:ryzesuperfoods=RYZE|w:tbc=Lyric|w:spe=Sony Pictures Entertainment"
    "|g:cteph=Career Team|g:palmettocleantech=Palmetto|g:neweratechph=New Era Technology|g:powerdigitalmarketing=Power Digital|l:getwingapp=Wing Assistant|l:coins=Coins.ph|l:nxscale=nXscale"
    "|a:multiplymii=MultiplyMii|w:goldenagri=Golden Agri-Resources|w:tiketdotcom=tiket.com|w:mymvw=Marriott Vacations Worldwide|w:scj=SC Johnson|w:fhi=FHI 360"
    "|w:webtravelgroup=Web Travel Group|w:lifung=Li & Fung|w:airasia=AirAsia|w:ipas=Ipas|g:acommerce=aCommerce|g:neteasegames=NetEase Games|g:dkatalislabs=DKatalis"
    "|l:gotogroup=GoTo Group|l:repurposeglobal=rePurpose Global|a:bjakcareer=BJAK|w:maxine=Maxis|w:brooksauto=Brooks Automation|w:rgare=RGA|w:qsrbrands=QSR Brands|w:cgg=Viridien|w:sdguthrie=SD Guthrie|w:frenckengroup=Frencken Group|g:impact=impact.com"
    "|a:stack-infrastructure-apac-pte-ltd=STACK Infrastructure|w:gsknch=Haleon|w:kcura=Relativity|w:hlb=Hong Leong Bank|g:actgroup=ACT Group|w:uobgroup=UOB|w:sggovterp=Singapore Public Service|w:knightfrank=Knight Frank|w:capgroup=Capital Group|w:pacificlife=Pacific Life"
    "|w:fastretailing=Fast Retailing|w:viavisolutions=VIAVI Solutions|w:nxp=NXP|g:thoughtworksreferral=Thoughtworks|g:pitchbookdata=PitchBook|g:intrinsicrobotics=Intrinsic"
    "|g:rimestechnologies=RIMES Technologies|g:xai=xAI|g:expressvpn=ExpressVPN|l:sonarsource=SonarSource|w:trendmicro=Trend Micro|w:gdit=GDIT|l:rws=RWS|w:djeholdings=Edelman|w:hmhw=HMH|w:internationalschools=International Schools Partnership|w:coke=The Coca-Cola Company|w:teamwass=Wasserman"
    "|w:georgfischer=Georg Fischer|w:marquardbahls=Marquard & Bahls|w:generalmotors=General Motors|w:juliusbaer=Julius Baer|w:pernodricard=Pernod Ricard"
    "|w:rothschildandco=Rothschild & Co|w:championx=ChampionX|w:tbinstitute=Tony Blair Institute for Global Change|w:corelab=Core Laboratories|w:alliance=Nissan"
    "|w:cabotcorp=Cabot Corporation|w:cambridgeassociates=Cambridge Associates|w:ptcbio=PTC Therapeutics|w:inspirebrands=Inspire Brands"
    "|w:hksinc=HKS|w:brinks=Brink's|l:crypto=Crypto.com|l:capital=Capital.com|l:veonhq=VEON|l:flowlife=Flow|l:econstruct=e.construct"
    "|l:ifm-us=Institute of Foundation Models|a:mexdigital=MultiBank Group|a:sana-roles=Sana|g:dmgevents=dmg events|g:hyphenconnect=Hyphen Connect"
    "|w:health=Ministry of Health (New Zealand)|l:kpmgnz=KPMG New Zealand|w:busybeesanz=Busy Bees|w:pamunewzealand=Pāmu (Landcorp Farming)|w:westpacnz=Westpac New Zealand|l:cin7=Cin7|w:callaghaninnovation=Callaghan Innovation|w:cbrands=Constellation Brands"
    "|a:deaa6ad2-d184-436b-b69e-17f761da1d94=Spring Health|w:myhcm=Super Group (Betway)|w:wfscorp=World Kinect (World Fuel Services)|w:adcorpgroup=Adcorp Group|w:osfglobal=Open Society Foundations|w:sbasite=SBA Communications|l:dlocal=dLocal|g:ncinoinc=nCino"
    "|l:wr=World Relief|w:deepwater=Transocean|w:wsc=Wright Service Corp.|w:gici=Goodwill of Central & Southern Indiana|w:jdgroupnam=JD Sports / Finish Line|l:tracksuit-limited=Tracksuit"
).split("|"))}
HOSTS = (("workday", re.compile(r"(?i)https?://(?:languageline|globe)\.wd\d\.myworkdayjobs\.com/(psg_careers|mynt)/")), ("workday", re.compile(r"https?://([^./]+)\.wd\d+\.myworkday")), ("lever", re.compile(r"https?://jobs\.(?:eu\.)?lever\.co/([^/?]+)")),
         ("ashby", re.compile(r"https?://jobs\.ashbyhq\.com/([^/?]+)")), ("greenhouse", re.compile(r"https?://(?:job-)?boards\.(?:eu\.)?greenhouse\.io/([^/?]+)")),
         ("greenhouse", re.compile(r"https?://jobs\.gem\.com/(careers)/")), ("greenhouse", re.compile(r"https?://careers\.(actgroup)\.com/")), ("greenhouse", re.compile(r"https?://www\.(lgresearch)\.ai/")))


def right_name(url):
    for system, rx in HOSTS:
        if m := rx.match(url):
            return NAMES.get((system, m[1].lower()))
    return None


def fix(tag):
    path = ROOT / f"reports/{tag}_jobs/{tag}_real_ads.csv"
    new, changed, n, seen = path.with_suffix(".tmp"), Counter(), 0, set()
    with path.open(encoding="utf-8-sig", newline="") as f, new.open("w", encoding="utf-8-sig", newline="") as g:
        rd = csv.DictReader(f)
        w = csv.DictWriter(g, rd.fieldnames)
        w.writeheader()
        for r in rd:
            n += 1
            name = right_name(r["job_url"])
            if name and name != r["company"]:
                changed[f"{r['company']} -> {name}"] += 1
                r["company"] = name
            if (title := no_staff_names(r["job_title"])) != r["job_title"]:
                changed["staff name taken out of a title"] += 1
                r["job_title"] = title or r["job_title"]
            if r["company"] == "Coupang":  # two boards (coupang, coupanginternal) carry the same ads
                same = re.sub(r"[\W_]+", "", r["job_title"].lower()), r["location"]
                if same in seen:
                    changed["same Coupang ad on its second board, removed"] += 1
                    n -= 1
                    continue
                seen.add(same)
            w.writerow(r)
    if changed:
        os.replace(new, path)
    else:
        new.unlink()
    return tag, n, changed


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        for tag, n, changed in pool.map(fix, sys.argv[1:] or TAGS):
            print(tag, n, "rows,", sum(changed.values()), "names corrected", dict(changed))
