"""Chinese job titles -> a plain English title the skill library knows. First match wins; used only to choose skills and AI text, the real title is kept."""
import re
import unicodedata

_T = """
实习|见习|培训生|管培生|校招|应届|储备干部 ~ Intern
护士|护理 ~ Registered Nurse
药师 ~ Pharmacist
医学联络|(?<![A-Za-z])MSL(?![A-Za-z]) ~ Medical Science Liaison
医药代表|医药信息|医务代表|医务专员|治疗领域|客户专员|客户解决方案|产品线专队|上市专员|(?<![A-Za-z])(?:DSM|RSM|RLL|RLS|SMR|RAS|RAM)(?![A-Za-z])|医学信息|学术推广|(?<![A-Za-z])MR(?![A-Za-z]) ~ Medical Sales Representative
临床监查|临床研究|临床试验|(?<![A-Za-z])CRA(?![A-Za-z]) ~ Clinical Research Associate
注册事务|法规事务|药政 ~ Regulatory Affairs Specialist
医生|医师 ~ Doctor
机器学习|算法|人工智能|大模型|深度学习 ~ Machine Learning Engineer
数据科学 ~ Data Scientist
数据工程|数据开发|大数据 ~ Data Engineer
数据分析|商业分析|分析师 ~ Data Analyst
信息安全|网络安全 ~ Cybersecurity Analyst
嵌入式|固件 ~ Embedded Software Engineer
芯片|集成电路|版图 ~ VLSI Design Engineer
测试开发|软件测试 ~ Software Test Engineer
软件|前端|后端|开发工程师|程序员|架构师|全栈|客户端 ~ Software Engineer
网络工程|运维|系统工程师 ~ Network Engineer
技术支持|桌面支持|IT ?支持 ~ IT Support Engineer
产品经理|产品专员 ~ Product Manager
项目经理|项目管理|项目主管|项目工程师 ~ Project Manager
自动化|电控|(?<![A-Za-z])PLC(?![A-Za-z]) ~ Automation Engineer
设备|维修|维护|保养|机修|售后|现场服务|服务工程师|服务技师|钳工|维保|电工|电梯 ~ Maintenance Technician
质量|品质|质检|检验|化验|(?<![A-Za-z])Q[ACE](?![A-Za-z]) ~ Quality Assurance Engineer
环境健康|安全工程|安全员|安全主管|安全经理|安全|(?<![A-Za-z])EHS(?![A-Za-z]) ~ Health and Safety Officer
工艺|制程 ~ Process Engineer
机械|结构工程|模具 ~ Mechanical Design Engineer
电气|电子|硬件 ~ Electrical Engineer
焊工|焊接 ~ Welder
土建|建筑|施工|造价 ~ Civil Engineer
实验室|研究员|研发|科学家|研究 ~ Research Scientist
销售工程|应用工程|售前 ~ Sales Engineer
店长|副店|门店经理|店铺经理 ~ Store Manager
导购|店员|营业员|美容顾问|彩妆|门店|店铺|零售|香水|销售顾问 ~ Retail Sales Associate
销售|客户经理|大客户|商务拓展|业务员|业务代表|渠道 ~ Sales Representative
客服|客户服务|呼叫中心|客户成功 ~ Customer Service Representative
(?<![A-Za-z])S?BM(?![A-Za-z]) ~ Brand Manager
市场|营销|投放|品牌|公关|推广 ~ Marketing Specialist
新媒体|文案|编辑|内容 ~ Content Writer
设计师|美工|视觉 ~ Graphic Designer
税务|会计|出纳|应付|应收 ~ Accountant
财务|资金|成本 ~ Financial Analyst
审计|内控 ~ Internal Auditor
法务|律师|合规 ~ Legal Counsel
人事|人力资源|招聘|薪酬|培训专员|(?<![A-Za-z])HR(?![A-Za-z]) ~ HR Officer
采购|买手 ~ Purchasing Officer
仓库|仓储|仓管|物流|供应链|计划员|关务|报关|单证|叉车|发货|收货 ~ Logistics Coordinator
司机|驾驶员 ~ Driver
咖啡师 ~ Barista
厨师|厨工|厨房|西点|面点 ~ Cook
服务员|餐厅|餐饮|宴会 ~ Waiter
客房|保洁|清洁 ~ Housekeeper
前台|礼宾|宾客|酒店 ~ Hotel Receptionist
保安|安保 ~ Security Guard
翻译 ~ Translator
教师|老师|讲师|教练 ~ Teacher
操作工|操作员|普工|生产|装配|技工|制造|机加工|冷作|行挂|数控|机器操作|包装|作业员|班组长|线长 ~ Production Operator
保险|精算|理赔|核保 ~ Insurance Advisor
投资|基金|证券|研究助理 ~ Investment Analyst
风险|风控 ~ Risk Analyst
咨询|顾问 ~ Management Consultant
运营 ~ Business Operations Specialist
战略|策略 ~ Strategy Analyst
助理|秘书|行政|文员|文秘|事务员|宿舍 ~ Administrative Assistant
工程师|技术员|技师 ~ Engineer
经理|副理|管理师|管理职|课长|主管|总监|主任|负责人 ~ Manager
"""
TITLES = [(re.compile(k), v) for k, v in (x.split(" ~ ") for x in _T.strip().splitlines())]
OLD = str.maketrans("師經設資會維機員測軟產開發專級護醫藥務銷售業運營電氣質檢製數據總監課長顧問門購貨倉儲項驅動實習術", "师经设资会维机员测软产开发专级护医药务销售业运营电气质检制数据总监课长顾问门购货仓储项驱动实习术")  # traditional -> simplified, for matching only
CHINESE = re.compile(r"[\u4e00-\u9fff]")
WORDS = re.compile(r"[A-Za-z]{4,}")
BRACKET = re.compile(r"[\[【].*?[\]】]")


def english(title):
    """titles that already hold enough English words are left alone"""
    if not CHINESE.search(title):
        return title
    plain = unicodedata.normalize("NFKC", title).translate(OLD)
    work = BRACKET.sub(" ", plain)  # bracketed team and campaign names say nothing about the work
    if len(WORDS.findall(work)) >= 2:
        return title
    return next((v for t in (work, plain) for k, v in TITLES if k.search(t)), title)
