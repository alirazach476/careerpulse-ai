"""Check the Workday career-site address of listed employers, one slow request at a time (Workday answers 429 to anything quicker). Resumable."""
import json
import re
import sys
import time

import httpx
from global_companies import ROOT, load
from global_find import UA

P = ROOT / "reports/global_jobs/find_workday.json"
T = """Walmart=walmart.wd5;Target=target.wd5;Accenture=accenture.wd103;The Home Depot=homedepot.wd5;Wells Fargo=wf.wd1;CVS Health=cvshealth.wd1;Bank of America=ghr.wd1;AT&T=att.wd1
Lowe's Home Improvement=lowes.wd5;Intel Corporation=intel.wd1;Capital One=capitalone.wd12;Salesforce=salesforce.wd12;Comcast=comcast.wd5;Boeing=boeing.wd1;Nordstrom=nordstrom.wd501;Fidelity Investments=fmr.wd1
Walt Disney Company=disney.wd5;Kohl's=kohls.wd1;Northrop Grumman=ngc.wd1;Thermo Fisher Scientific=thermofisher.wd5;Procter & Gamble=pg.wd5;TD=td.wd3;Hewlett Packard Enterprise=hpe.wd5;DXC Technology=dxctechnology.wd1
Pfizer=pfizer.wd1;Medtronic=medtronic.wd1;Thomson Reuters=thomsonreuters.wd5;Abbott=abbott.wd5;Adobe=adobe.wd5;Philips=philips.wd3;PayPal=paypal.wd1;Jones Lang LaSalle=jll.wd1;Gartner=gartner.wd5;State Street=statestreet.wd1
Humana=humana.wd5;Travelers=travelers.wd5;GSK=gsk.wd5;Johnson Controls=jci.wd5;Expedia Group=expedia.wd108;Elevance Health=elevancehealth.wd1;Shell=shell.wd3;Vanguard=vanguard.wd5;Merck=msd.wd5;The Cigna Group=cigna.wd5
BlackRock=blackrock.wd1;Sanofi=sanofi.wd3;Unilever=unilever.wd3;Conduent=conduent.wd1;AIG=aig.wd1;Novartis=novartis.wd3;Samsung Electronics=sec.wd3;Workday=workday.wd5;eBay=ebay.wd5;Mastercard=mastercard.wd1;Leidos=leidos.wd5
AstraZeneca=astrazeneca.wd3;Cleveland Clinic=ccf.wd1;Micron Technology=micron.wd1;Roche=roche.wd3;S&P Global=spgi.wd5;Petco=petco.wd1;Broadcom=broadcom.wd1;The Ohio State University=osu.wd1;3M=3m.wd1;McKesson=mckesson.wd3
Applied Materials=amat.wd1;BD=bdx.wd1;Amgen=amgen.wd1;Discover=discover.wd5;Chevron=chevron.wd5;RTX=globalhr.wd5;Citi=citi.wd5;bp=bpinternational.wd3;ABB=abb.wd3;Warner Bros. Discovery=warnerbros.wd5
General Dynamics Information Technology=gdit.wd5;Eli Lilly and Company=lilly.wd5;Autodesk=autodesk.wd1;Northern Trust=ntrs.wd1;Motorola Solutions=motorolasolutions.wd5;Takeda Pharmaceuticals=takeda.wd3;Jabil=jabil.wd5;The Hartford=thehartford.wd5
Red Hat=redhat.wd5;Dow=dow.wd1;CACI International=caci.wd1;Gallagher=ajg.wd1;GE Aerospace=geaerospace.wd5;GE Vernova=gevernova.wd5;GE HealthCare=gehc.wd5;KBR=kbr.wd5;KeyBank=keybank.wd5;Baker Hughes=bakerhughes.wd5
Massachusetts General Hospital=massgeneralbrigham.wd1;Zillow=zillow.wd5;Gilead Sciences=gilead.wd1;Aflac=aflac.wd1;GEICO=geico.wd1;Northeastern University=northeastern.wd1;Mondelēz International=mdlz.wd3
LexisNexis Legal & Professional=relx.wd3;Wolters Kluwer=wk.wd3;Rockwell Automation=rockwellautomation.wd1;Ryder System=ryder.wd5;Assurant=assurant.wd1;Equifax=equifax.wd5;Thales=thales.wd3;Hitachi Vantara=hitachi.wd1;Cox Automotive=cox.wd1
Regeneron=regeneron.wd1;GlobalFoundries=globalfoundries.wd1;Vanderbilt University Medical Center=vumc.wd1;Magna International=magna.wd3;Morningstar=morningstar.wd5;Analog Devices=analogdevices.wd1;TransUnion=transunion.wd5;Ferguson=ferguson.wd1
Cadence Design Systems=cadence.wd1;Agilent Technologies=agilent.wd5;Capital Group=capgroup.wd1;American Family Insurance=amfam.wd1;CIBC=cibc.wd3;Dentsu=dentsuaegis.wd3;Biogen=biibhr.wd3;Arrow Electronics=arrow.wd1;Airbus=ag.wd3
Ingram Micro=ingrammicro.wd5;Charles River Laboratories=crl.wd1;T. Rowe Price=troweprice.wd5;Marvell Technology=marvell.wd1;Sabre=sabre.wd1;Live Nation Entertainment=livenation.wd503;Zendesk=zendesk.wd1;Alcon=alcon.wd5;Kimberly-Clark=kimberlyclark.wd1
BMO Financial Group=bmo.wd3;Dell Technologies=dell.wd1;NIKE=nike.wd1;PwC=pwc.wd3;Booz Allen Hamilton=bah.wd1;Morgan Stanley=ms.wd5;Johnson & Johnson=jj.wd5;Bristol Myers Squibb=bristolmyerssquibb.wd5;Deutsche Bank=db.wd3;Barclays=barclays.wd3
NVIDIA=nvidia.wd5;Cisco=cisco.wd5;University of Chicago=uchicago.wd5;University of Pennsylvania=upenn.wd1;Washington University in St. Louis=wustl.wd1;Yale University=yale.wd5;Cornell University=cornell.wd1;Texas A&M University=tamus.wd1
Brown=brown.wd5;Georgetown=georgetown.wd1;Prudential=pru.wd5;Huntington Bank=huntington.wd12;Fifth Third=fifththird.wd5;Regions Financial=regions.wd5;Citizens=citizensbank.wd5;Ally Financial=ally.wd1;MassMutual=massmutual.wd1;Nationwide=nationwide.wd1
Allstate=allstate.wd5;Principal Financial Group=principal.wd5;Edward Jones=edwardjones.wd5;Raymond James Financial=raymondjames.wd1;Ameriprise=ameriprise.wd5;Fiserv=fiserv.wd5;FIS=fis.wd5;Broadridge=broadridge.wd5;SS&C=ssctech.wd1;TIAA=tiaa.wd1
Navy Federal Credit Union=nfcu.wd5;M&T Bank=mtb.wd5;U.S. Bank=usbank.wd1;PNC Financial Services Group=pnc.wd5;Freddie Mac=freddiemac.wd5;Fannie Mae=fanniemae.wd1;Sun Life=sunlife.wd3;Unum=unum.wd1;AXA=axa.wd3;Aon=aon.wd1;Marsh=mmc.wd1;WTW=wtw.wd103
Nielsen=nielsen.wd5;IQVIA=iqvia.wd1;Labcorp=labcorp.wd1;Parexel=parexel.wd1;ICON=icon.wd3;Syneos Health=syneoshealth.wd12;Cardinal Health=cardinalhealth.wd1;Cencora=myhrabc.wd5;Baxter=baxter.wd1;Boston Scientific=bostonscientific.wd1;Stryker=stryker.wd1
Zimmer Biomet=zimmerbiomet.wd1;Illumina=illumina.wd1;Catalent Pharma=catalent.wd1;Banner Health=bannerhealth.wd108;Intermountain Health=imh.wd108;Sutter Health=sutterhealth.wd1;Providence=providence.wd5;Trinity Health=trinityhealth.wd1
SSM Health=ssmhealth.wd5;Mercy=mercy.wd1;Sentara Health=sentara.wd1;Novant Health=novanthealth.wd1;Atrium Health=aah.wd5;Advocate Aurora Health=aah.wd5;Henry Ford Health=henryford.wd1;Children's Hospital of Philadelphia=chop.wd5
Memorial Sloan Kettering Cancer Center=msk.wd1;Aya Healthcare=ayahealthcare.wd1;AMN Healthcare=amnhealthcare.wd1;Encompass Health=encompasshealth.wd5;Genesis HealthCare=genesishcc.wd1;Molina Healthcare=molina.wd1;Centene=centene.wd5
Health Care Service Corporation=hcsc.wd1;Highmark=highmarkhealth.wd1;UPMC=upmc.wd1;Wayfair=wayfair.wd1;Best Buy=bestbuy.wd5;Dollar Tree=dollartree.wd5;Ross Stores=rossstores.wd5;Ralph Lauren=ralphlauren.wd5;Gap=gapinc.wd1;Levi Strauss=levistraussandco.wd5
Coach=tapestry.wd5;Under Armour=underarmour.wd5;VF=vfc.wd5;Vans=vfc.wd5;Foot Locker=footlocker.wd1;Williams-Sonoma, Inc.=wsgc.wd5;Sally Beauty=sallybeauty.wd1;The Children's Place=childrensplace.wd1;Carter's=carters.wd5;Michaels=michaels.wd5
Advance Auto Parts=advanceauto.wd5;Tractor Supply=tractorsupply.wd1;Belk=belk.wd1;Chewy=chewy.wd5;Costco Wholesale=costco.wd5;US Foods=usfoods.wd1;Sysco=sysco.wd5;McDonald's=mcdonalds.wd5;Wendy's=wendys.wd5;Kraft Heinz=heinz.wd1;General Mills=generalmills.wd5
Mars=mars.wd3;The Coca-Cola Company=coke.wd1;Tyson Foods=tyson.wd5;Cargill=cargill.wd1;Colgate-Palmolive=colgate.wd5;Kellanova=kellanova.wd1;Reckitt=reckitt.wd3;Whirlpool Corporation=whirlpool.wd5;Caterpillar=cat.wd5;Trane Technologies=tranetechnologies.wd5
Otis=otis.wd5;Stanley Black & Decker=sbdinc.wd1;Lam Research=lamresearch.wd1;Seagate Technology=seagatecareers.wd1;WD=wdc.wd5;Synopsys=synopsys.wd1;Garmin=garmin.wd5;Rolls-Royce=rollsroyce.wd3;BAE Systems=baesystems.wd1;MITRE=mitre.wd5
General Atomics=ga.wd5;HII=hii.wd5;Kiewit Corporation=kiewit.wd5;Burns & McDonnell=burnsmcd.wd5;Black & Veatch=bv.wd5;HDR=hdr.wd5;Cushman & Wakefield=cw.wd1;CBRE=cbre.wd1;Greystar=greystar.wd1;CoStar Group=costar.wd1;Extra Space Storage=extraspace.wd5
Republic Services=republic.wd5;WM=wm.wd5;Stericycle=stericycle.wd5;Iron Mountain=ironmountain.wd5;Cintas=cintas.wd5;Allied Universal=aus.wd5;Avis Budget Group=avisbudget.wd1;Hertz=hertz.wd1;J.B. Hunt Transport=jbhunt.wd5;Union Pacific=up.wd5;FedEx=fedex.wd1
Delta Air Lines=delta.wd5;Southwest Airlines=swa.wd1;United Airlines=united.wd1;JetBlue=jetblue.wd5;American Airlines=aa.wd1;Marriott International=marriott.wd5;Vail Resorts=vailresorts.wd5;Caesars Entertainment=caesars.wd5;MGM Resorts International=mgmresorts.wd5
Omni Hotels=omnihotels.wd5;Universal Orlando Resort=universalorlando.wd5;Six Flags=sixflags.wd5;Paramount=paramount.wd5;NBCUniversal=nbcuniversal.wd5;Netflix=netflix.wd1;iHeartMedia=iheartmedia.wd5;USA TODAY Co.=gannett.wd5;Electronic Arts=ea.wd1
Verizon=verizon.wd12;T-Mobile=tmobile.wd1;Lumen=lumen.wd5;DISH=dish.wd5;VMware=vmware.wd1;Informatica=informatica.wd1;Rackspace Technology=rackspace.wd1;OpenText=opentext.wd3;NetApp=netapp.wd1;Juniper Networks=juniper.wd1;Akamai=akamai.wd1
CDW=cdw.wd5;Insight=insight.wd5;World Wide Technology=wwt.wd1;Slalom=slalom.wd1;Avanade=avanade.wd3;Perficient=perficient.wd1;NTT DATA=nttdata.wd1;Atos=atos.wd3;Genpact=genpact.wd1;Kyndryl=kyndryl.wd5;Alight Solutions=alight.wd1;Maximus=maximus.wd1
ICF=icf.wd5;Unisys=unisys.wd5;Protiviti=roberthalf.wd1;Robert Half=roberthalf.wd1;Korn Ferry=kornferry.wd1;FTI Consulting=fticonsulting.wd5;Huron Consulting Group=huron.wd1;Crowe=crowe.wd12;RSM=rsm.wd1;Grant Thornton=gt.wd5;BDO=bdo.wd5;Baker Tilly=bakertilly.wd5
Rocket=rocketcompanies.wd5;OneMain Financial=omf.wd1;loanDepot=loandepot.wd5;LPL Financial=lplfinancial.wd1;Charles Schwab=schwab.wd5;New York Life=nylhr.wd1;Northwestern Mutual=northwesternmutual.wd5;Lincoln Financial=lfg.wd1;Chubb=chubb.wd5;Sedgwick=sedgwick.wd1
Moody's=moodys.wd5;FactSet=factset.wd108;Pearson=pearson.wd3;Cengage=cengage.wd5;KinderCare Learning Centers=kindercare.wd5;Bright Horizons Family Solutions=brighthorizons.wd5;Duke Energy=dukeenergy.wd1;National Grid=nationalgrid.wd3;Georgia-Pacific=kochind.wd5
Corning=corning.wd5;PPG=ppg.wd5;DuPont=dupont.wd5;International Paper=ipaper.wd5;WestRock=westrock.wd5;Georgia Tech=gatech.wd1;Emory University=emory.wd1;Northwestern University=northwestern.wd1;University of Rochester=rochester.wd5;University of Virginia=uva.wd1
University of Miami=umiami.wd1;Penn State=psu.wd1;University of Pittsburgh=pitt.wd1;University of Texas at Austin=utaustin.wd1;Oregon Health & Science University=ohsu.wd1;Brigham Young University (BYU)=byu.wd1;University of Iowa=uiowa.wd1;Iowa State University=isu.wd1
Baylor College of Medicine=bcm.wd1;George Washington University=gwu.wd5;Carnegie Mellon University=cmu.wd5;Vanderbilt University=vanderbilt.wd1;University of Southern California=usc.wd5;Boston University=bu.wd1;Texas Roadhouse=texasroadhouse.wd5
University of Washington=uw.wd5;University of Minnesota=umn.wd1;Purdue University=purdue.wd1;Splunk=splunk.wd5;Yahoo=ouryahoo.wd5;Teradata=teradata.wd1;Qualcomm=qualcomm.wd5;AMD=amd.wd1;Docusign=docusign.wd1;Volvo Group=volvogroup.wd3;Alstom=alstom.wd3
Sodexo=sodexo.wd3;Compass Group=compassgroup.wd1;Arcadis=arcadis.wd3;Stantec=stantec.wd3;WSP=wsp.wd3;Arup=arup.wd3;Veolia=veolia.wd3;Vodafone=vodafone.wd3;MAERSK=maersk.wd3;adidas=adidas.wd3;Henkel=henkel.wd3;TE Connectivity=te.wd5;HARMAN=harman.wd3"""


def main():
    st = json.loads(P.read_text("utf-8")) if P.exists() else {}
    names = {r["hires_through"] for r in load()}
    todo = [x.strip().split("=") for l in T.splitlines() for x in l.split(";")]
    todo = [(n, t) for n, t in todo if n in names and f"{n}|{t}" not in st]
    cs = json.loads((ROOT / "reports/global_jobs/career_sites.json").read_text("utf-8"))
    todo = [(n, t) for n, t in todo if not cs.get(n, {}).get("jobs")]
    print(len(todo), "addresses to check", flush=True)
    hold = 0
    with httpx.Client(headers={"User-Agent": UA}, timeout=25) as c:
        for i, (n, t) in enumerate(todo):
            r = c.get(f"https://{t}.myworkdayjobs.com/robots.txt")
            if r.status_code == 429:
                hold += 1
                print("429 at", i, "retry-after", r.headers.get("retry-after"), flush=True)
                if hold > 1:
                    break
                time.sleep(120)
                continue
            st[f"{n}|{t}"] = re.findall(r"(?i)sitemap:\s*(\S+)", r.text) if r.status_code == 200 else None
            P.write_text(json.dumps(st, ensure_ascii=False, indent=0), "utf-8")
            time.sleep(4)
    print("checked", len(st), "| live", sum(bool(v) for v in st.values()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
