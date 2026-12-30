"""Korean job titles -> a plain English title the skill library knows. First match wins; used only to choose skills and AI text, the real title is kept."""
import re
import unicodedata

_T = """
의사 ~ Doctor
간호사|보건관리자 ~ Registered Nurse
약사 ~ Pharmacist
레벨 디자이너|게임 ?기획|전투 시스템 ~ Game Designer
모델러|아티스트|스타일리스트|스타일링 ~ Graphic Designer
AML|민원|소비자보호|개인정보|개인\\(신용\\) ?정보 ~ Compliance Officer
재무|자금|공시|FP&A|가치평가 ~ Financial Analyst
변호사|법무|(?i:compliance)|컴플라이언스|준법|공정거래 ~ Legal Counsel
회계사|회계|세무 ~ Accountant
감사 ~ Internal Auditor
특허 ~ Patent Specialist
노무사|인사|채용담당|급여|노무|보상 담당|피플팀|스크리닝|(?<![A-Za-z])HRM?(?![A-Za-z])|Recruiter ~ HR Officer
통번역|번역|통역 ~ Translator
비서|총무|어시스턴트|사무 ~ Administrative Assistant
머신러닝|인공지능 ~ Machine Learning Engineer
데이터 ?사이언 ~ Data Scientist
데이터 ?엔지니어 ~ Data Engineer
정보보호|정보보안|보안 ~ Cybersecurity Analyst
개발자|소프트웨어|프론트엔드|백엔드|프로그래머 ~ Software Engineer
(?<!물류 )네트워크|시스템 ?엔지니어|인프라 ?엔지니어 ~ Network Engineer
(?<![A-Za-z])MR(?![A-Za-z])|제약영업 ~ Medical Sales Representative
(?<!프로젝트 )(?<![A-Za-z])RA(?![A-Za-z])|인허가 ~ Regulatory Affairs Specialist
임상 ~ Clinical Research Associate
연구원|연구 ~ Research Scientist
안전관리|건설 안전|산업안전|안전 ~ Health and Safety Officer
승강기|에스컬레이터|유지보수|보전|(?<!고)정비|시설|설비|공무(?![원직]) ~ Maintenance Technician
자동화 ~ Automation Engineer
품질|시험|(?<![A-Za-z])Q[AC](?:\\d?팀|(?![A-Za-z])) ~ Quality Assurance Engineer
기계설계|기구 ~ Mechanical Design Engineer
전기|전자|회로 ~ Electrical Engineer
공정 ~ Process Engineer
부동산 ~ Real Estate Agent
건설|건축|시공 ~ Construction Manager
마케팅|마케터|미디어 플래너|광고|홍보 ~ Marketing Specialist
세일즈|영업|어카운트|Sales Rep ~ Sales Representative
고객센터|고객 ?서비스|Concierge|상담|고객지원|고객경험|(?<![A-Za-z])C[SX](?![A-Za-z]) ~ Customer Service Representative
디자이너|디자인 ~ Graphic Designer
포토그래퍼|촬영|사진 ~ Photographer
영상|라이브 커머스|(?<![A-Za-z])PD(?![A-Za-z]) ~ Video Editor
카피라이터|콘텐츠|에디터 ~ Content Writer
리스크 ~ Risk Analyst
구매|조달|소싱 ~ Purchasing Officer
직매입|상품 ?기획|머천트|머천다이|(?<![A-Za-z])MD(?![A-Za-z]) ~ Merchandiser
브랜드 ?매니저|(?<![A-Za-z])BM(?![A-Za-z]) ~ Brand Manager
물류|배송|운송|재고|풀필먼트|밀크런|캠프 ~ Logistics Coordinator
배달|운전|(?<!속)기사 ~ Delivery Driver
데이터|분석 ~ Data Analyst
프로덕트|서비스 ?기획 ~ Product Manager
프로젝트|프로그램 ?매니저|(?<![A-Za-z])PM(?![A-Za-z]) ~ Project Manager
컨설턴트|컨설팅 ~ Management Consultant
바리스타|Barista ~ Barista
요리|조리|셰프|주방 ~ Cook
매장|(?<![A-Za-z])SC (?:채용|모집)|Supervisor|판매|스토어|Athlete \\d+[PF]T ~ Retail Sales Associate
생산|제조|오퍼레이터|검수|조립|제제 ~ Production Operator
보험|언더라이 ~ Insurance Advisor
강사|교사|교육 ~ Teacher
전략|기획|상품 ?개[발정]|개발 ?담당|사업개발|신사업 ~ Strategy Analyst
운영|오퍼레이션|관리 ~ Business Operations Specialist
엔지니어|기술 ~ Engineer
인턴 ~ Intern
팀장|매니저|디렉터 ~ Manager
"""
TITLES = [(re.compile(k), v) for k, v in (x.split(" ~ ") for x in _T.strip().splitlines())]
KOREAN = re.compile(r"[가-힣]")
WORDS = re.compile(r"[A-Za-z]{4,}")
EMPLOYER = re.compile(r"\[.*?\]|쿠팡(?:풀필먼트서비스|로지스틱스서비스|이츠서비스|이츠|페이|파이낸셜|플레이)?|\S*회계법인|로켓배송|\((?:~|경력|\d+년).*?\)")


def english(title):
    """titles that already hold enough English words are left alone"""
    plain = unicodedata.normalize("NFKC", title)
    if not KOREAN.search(plain) and not plain.startswith("Athlete "):
        return title
    work = EMPLOYER.sub(" ", plain)  # employer names and years of experience say nothing about the work
    if len(WORDS.findall(work)) >= 2:
        return title
    return next((v for t in (work, plain) for k, v in TITLES if k.search(t)), title)
