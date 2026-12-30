"""Maintained skill taxonomy: one line per skill.

Format:  category | name | alias; alias; ... | flags
Flags:  nn  = the name itself is not matched (too generic), only its aliases
        cs  = match upper/lower case exactly (the word is also ordinary English or a common short word)
        ctx = also needs another skill nearby, because the word alone is too ambiguous (Go, R, C)
The name itself is always an alias. Names are the canonical skill; nothing here is a measured result.
Terms that mostly appear in standard company paragraphs (AI, Recruitment) carry the flag boiler.
"""
from __future__ import annotations

from dataclasses import dataclass

CATEGORIES = [
    "Programming language", "Framework or library", "Database", "Cloud platform", "Data engineering",
    "Machine learning", "AI technology", "DevOps and infrastructure", "Security", "Soft skill",
    "Certification", "Domain knowledge", "Business tool", "Design and media", "Engineering and hardware",
]

RAW = """
Programming language | Python | python3; python 3; python scripting | 
Programming language | Java | java se; java ee; j2ee; core java | cs
Programming language | JavaScript | js; ecmascript; es6 |
Programming language | TypeScript | ts |cs
Programming language | C++ | cpp; c plus plus |
Programming language | C# | c sharp; csharp |
Programming language | C | c language; c programming | ctx cs
Programming language | Go | golang; go lang | ctx cs
Programming language | R | r programming; r language | ctx cs
Programming language | Rust | | cs
Programming language | Swift | swiftui | cs
Programming language | Kotlin | |
Programming language | Scala | | cs
Programming language | Ruby | | cs
Programming language | PHP | |
Programming language | Perl | | cs
Programming language | Objective-C | objective c |
Programming language | MATLAB | |
Programming language | SQL | t-sql; tsql; pl/sql; plsql; pl-sql; transact-sql; ansi sql |
Programming language | Bash | shell scripting; shell script; bash scripting; shell programming |
Programming language | PowerShell | |
Programming language | Dart | | cs
Programming language | Julia | | ctx cs
Programming language | Groovy | | cs
Programming language | Lua | | cs
Programming language | Haskell | |
Programming language | Elixir | |
Programming language | COBOL | |
Programming language | Assembly | assembly language | ctx cs
Programming language | VBA | visual basic for applications; excel vba |
Programming language | Visual Basic | vb.net; vb6 |
Programming language | Fortran | |
Programming language | Solidity | |
Programming language | Verilog | systemverilog; system verilog |
Programming language | VHDL | |
Programming language | HTML | html5 |
Programming language | CSS | css3; scss; sass | cs
Framework or library | React | react.js; reactjs | cs
Framework or library | React Native | |
Framework or library | Angular | angularjs; angular.js | cs
Framework or library | Vue | vue.js; vuejs | cs
Framework or library | Next.js | nextjs |
Framework or library | Node.js | nodejs; node js |
Framework or library | Express.js | expressjs; express js |
Framework or library | NestJS | nest.js |
Framework or library | jQuery | |
Framework or library | Django | |
Framework or library | Flask | | cs
Framework or library | FastAPI | |
Framework or library | Spring Boot | spring framework; spring mvc; spring cloud |
Framework or library | Hibernate | |
Framework or library | Laravel | |
Framework or library | Symfony | |
Framework or library | Ruby on Rails | rails | cs ctx
Framework or library | ASP.NET | asp.net core; asp.net mvc |
Framework or library | .NET | dotnet; .net core; .net framework |
Framework or library | Flutter | |
Framework or library | Android | android sdk; android studio; android development | cs
Framework or library | iOS | ios development | cs
Framework or library | Tailwind CSS | tailwind |
Framework or library | Bootstrap | | cs
Framework or library | Redux | |
Framework or library | GraphQL | |
Framework or library | REST API | restful; rest apis; restful api; rest services |
Framework or library | gRPC | |
Framework or library | Unity | unity3d; unity 3d | cs
Framework or library | Unreal Engine | |
Framework or library | WordPress | |
Framework or library | Shopify | |
Framework or library | Magento | |
Framework or library | WooCommerce | |
Framework or library | Electron | | cs
Framework or library | Qt | | cs ctx
Framework or library | OpenCV | |
Framework or library | Selenium | |
Framework or library | Cypress | | cs
Framework or library | Playwright | | cs
Framework or library | Appium | |
Framework or library | JUnit | |
Framework or library | pytest | |
Database | PostgreSQL | postgres; postgresql |
Database | MySQL | |
Database | Oracle Database | oracle db; oracle database; oracle 19c; oracle 12c |
Database | SQL Server | microsoft sql server; mssql; ms sql |
Database | MongoDB | mongo |
Database | Redis | |
Database | Cassandra | apache cassandra |
Database | Elasticsearch | elastic search; opensearch |
Database | DynamoDB | |
Database | SQLite | |
Database | MariaDB | |
Database | Neo4j | |
Database | NoSQL | |
Database | Snowflake | | cs
Database | BigQuery | |
Database | Redshift | |
Database | Teradata | |
Database | Pinecone | |
Database | pgvector | |
Database | Vector Database | vector databases; vector db; vectordb |
Cloud platform | AWS | amazon web services; aws cloud |
Cloud platform | Azure | microsoft azure |
Cloud platform | Google Cloud | gcp; google cloud platform |
Cloud platform | Oracle Cloud | oci |  cs
Cloud platform | IBM Cloud | |
Cloud platform | Alibaba Cloud | aliyun |
Cloud platform | Heroku | |
Cloud platform | DigitalOcean | |
Cloud platform | Cloudflare | |
Cloud platform | Salesforce Platform | |
Cloud platform | AWS Lambda | lambda functions; serverless |
Cloud platform | Amazon S3 | s3 | cs
Cloud platform | EC2 | |
Data engineering | Apache Spark | spark; pyspark | cs
Data engineering | Hadoop | hdfs; mapreduce |
Data engineering | Kafka | apache kafka |
Data engineering | Airflow | apache airflow |
Data engineering | dbt | data build tool | cs
Data engineering | Databricks | |
Data engineering | ETL | elt; etl pipelines; data pipelines; data pipeline | cs
Data engineering | Data Warehouse | data warehousing; data warehouses; dwh; datawarehouse |
Data engineering | Data Modeling | data modelling; dimensional modeling |
Data engineering | Data Lake | data lakes; lakehouse |
Data engineering | Apache Flink | flink |
Data engineering | Apache Beam | |
Data engineering | NiFi | apache nifi |
Data engineering | Talend | |
Data engineering | Informatica | |
Data engineering | SSIS | |
Data engineering | Power BI | powerbi; power-bi |
Data engineering | Tableau | |
Data engineering | Looker | looker studio; data studio |
Data engineering | Qlik | qlikview; qlik sense |
Data engineering | Data Analysis | data analytics; analyzing data; analysing data; analytics; advanced analytics | 
Data engineering | Data Visualization | data visualisation |
Data engineering | A/B Testing | ab testing; a/b tests; split testing |
Data engineering | Statistics | statistical analysis; statistical modeling; statistical modelling; statistical methods |
Data engineering | Pandas | |
Data engineering | NumPy | |
Data engineering | Excel | microsoft excel; ms excel; advanced excel; excel spreadsheets | cs
Machine learning | Machine Learning | ml models; ml engineer |
Machine learning | Deep Learning | neural networks; neural network |
Machine learning | TensorFlow | |
Machine learning | PyTorch | |
Machine learning | scikit-learn | sklearn; scikit learn |
Machine learning | XGBoost | lightgbm; gradient boosting |
Machine learning | Keras | |
Machine learning | Computer Vision | image recognition; image processing |
Machine learning | Reinforcement Learning | |
Machine learning | Time Series | time series forecasting; forecasting models |
Machine learning | Recommender Systems | recommendation systems; recommendation engines |
Machine learning | MLOps | ml ops; model deployment; model serving |
Machine learning | Feature Engineering | |
Machine learning | Hugging Face | huggingface; transformers library |
Machine learning | Predictive Modeling | predictive modelling; predictive analytics |
AI technology | Natural Language Processing | nlp; text mining; computational linguistics |
AI technology | Large Language Models | llm; llms; large language model; gpt-4; gpt4; chatgpt |
AI technology | Generative AI | genai; gen ai; gen-ai; generative artificial intelligence |
AI technology | RAG | retrieval augmented generation; retrieval-augmented generation | cs
AI technology | LangChain | langgraph; llamaindex; llama index |
AI technology | Prompt Engineering | prompt design |
AI technology | Speech Recognition | speech-to-text; text-to-speech |
AI technology | Chatbots | chatbot; conversational ai; virtual assistants |
AI technology | Robotic Process Automation | rpa; uipath; automation anywhere; blue prism |
AI technology | Artificial Intelligence | ai/ml; ai and ml; AI; AI-powered; AI tools | boiler cs
AI technology | Agentic AI | ai agents; agentic workflows; multi-agent |
DevOps and infrastructure | Docker | containerization; containerisation; dockerfile |
DevOps and infrastructure | Kubernetes | k8s; eks; aks; gke; openshift |
DevOps and infrastructure | Terraform | infrastructure as code; iac; cloudformation; pulumi |
DevOps and infrastructure | Ansible | puppet |
DevOps and infrastructure | Jenkins | |
DevOps and infrastructure | CI/CD | continuous integration; continuous delivery; continuous deployment; ci cd; cicd |
DevOps and infrastructure | GitHub Actions | github action |
DevOps and infrastructure | GitLab CI | gitlab ci/cd |
DevOps and infrastructure | Git | github; gitlab; bitbucket; version control | cs
DevOps and infrastructure | Linux | unix; ubuntu; red hat; rhel; centos |
DevOps and infrastructure | Windows Server | |
DevOps and infrastructure | DevOps | devsecops; site reliability; sre | cs
DevOps and infrastructure | Prometheus | grafana; datadog; splunk; new relic; observability |
DevOps and infrastructure | Microservices | micro-services; microservice architecture |
DevOps and infrastructure | Networking | tcp/ip; lan/wan; routing and switching; network administration |
DevOps and infrastructure | VMware | vsphere; hyper-v; virtualization; virtualisation |
DevOps and infrastructure | Active Directory | ldap; group policy |
DevOps and infrastructure | Message Queues | rabbitmq; activemq; sqs; pub/sub |
DevOps and infrastructure | Nginx | apache http; load balancing |
Security | Cybersecurity | cyber security; information security; infosec |
Security | Penetration Testing | pentest; pen testing; ethical hacking; red team |
Security | SIEM | security information and event management; qradar |
Security | SOC | security operations center; security operations centre | cs
Security | Firewall | firewalls; palo alto; fortinet; checkpoint |
Security | Vulnerability Management | vulnerability assessment; nessus; qualys |
Security | Identity and Access Management | iam; okta; single sign-on; sso | cs
Security | Encryption | cryptography; pki |
Security | Incident Response | digital forensics; threat hunting; malware analysis |
Security | OWASP | application security; appsec; secure coding |
Security | Zero Trust | |
Soft skill | Communication | communication skills; written and verbal communication; verbal communication; written communication; excellent communication; communicator; communicate; communicating; communications | 
Soft skill | Teamwork | team player; collaboration; collaborate; work in a team; work well in a team; team work; part of a team; within a team; as a team; teammate; teammates; team environment; team working | 
Soft skill | Leadership | team leadership; leading teams; lead a team; people management; managing teams; lead by example; management skills | 
Soft skill | Problem Solving | problem-solving; troubleshooting; analytical skills; analytical thinking; critical thinking |
Soft skill | Time Management | prioritization; prioritisation; meeting deadlines; multitasking; multi-tasking; organizational skills; organisational skills; manage time; manages time; manage your time; meet deadlines; work under pressure; multitask; organizing; organising; planning and organizing | 
Soft skill | Attention to Detail | detail-oriented; detail oriented; attention to detail|
Soft skill | Adaptability | fast-paced environment; fast paced environment; adapt quickly; adaptable; think on your feet; rapidly changing; ever-changing | 
Soft skill | Creativity | creative thinking; innovative thinking |
Soft skill | Negotiation | negotiating; negotiation skills |
Soft skill | Presentation Skills | presenting; public speaking; presentations; presentation and facilitation | 
Soft skill | Customer Service | customer support; customer care; client service; customer focus; customer-facing |
Soft skill | Interpersonal Skills | relationship building; interpersonal communication; people skills |
Soft skill | Self-motivation | self-motivated; self motivated; self-starter; proactive |
Soft skill | Mentoring | coaching; mentorship; mentor junior; mentor | 
Soft skill | Stakeholder Management | stakeholder engagement; stakeholder communication; stakeholders | 
Soft skill | Decision Making | decision-making; sound judgment; judgement |
Soft skill | Conflict Resolution | conflict handling; conflict management | 
Soft skill | Empathy | compassion; compassionate |
Certification | PMP | project management professional |
Certification | CISSP | |
Certification | CISA | |
Certification | CISM | |
Certification | CEH | certified ethical hacker |
Certification | CompTIA Security+ | security+; comptia a+; comptia network+; comptia |
Certification | CCNA | ccnp; ccie; cisco certified |
Certification | AWS Certification | aws certified; aws solutions architect; aws certification |
Certification | Azure Certification | azure certified; az-900; az-104; az-305 |
Certification | Google Cloud Certification | google cloud certified |
Certification | CKA | certified kubernetes administrator |
Certification | ITIL | |
Certification | Scrum Master | psm; csm; certified scrum master |
Certification | Six Sigma | lean six sigma; green belt; black belt |
Certification | CPA | certified public accountant | cs
Certification | ACCA | |
Certification | CFA | chartered financial analyst | cs
Certification | CMA | certified management accountant | cs
Certification | ISO 27001 | iso27001; iso 27001 |
Certification | ISO 9001 | iso9001 |
Certification | RN License | registered nurse; rn license; nursing license; bls; acls |
Certification | CDL | commercial driver's license; commercial drivers license; class a cdl | cs
Certification | PRINCE2 | |
Certification | SHRM | phr; sphr; cipd |
Domain knowledge | Project Management | project planning; project delivery; managing projects |
Domain knowledge | Product Management | product roadmap; product owner |
Domain knowledge | Agile | scrum; kanban; sprint planning; agile methodologies |
Domain knowledge | Risk Management | risk assessment; risk analysis; manage risk; managing risk | 
Domain knowledge | Supply Chain | supply chain management; logistics; demand planning; warehouse management; scm | 
Domain knowledge | Procurement | purchasing; sourcing; vendor management; supplier management |
Domain knowledge | Inventory Management | stock control; inventory control; inventory | 
Domain knowledge | Accounting | accounts payable; accounts receivable; general ledger; reconciliation; month-end close; bookkeeping |
Domain knowledge | Financial Analysis | financial reporting; financial modeling; financial modelling; forecasting; budgeting; fp&a; expenditure analysis; budgetary control; budgetary; financial forecasting | 
Domain knowledge | Taxation | tax compliance; tax preparation; vat; gst |
Domain knowledge | Auditing | internal audit; external audit; audit |
Domain knowledge | Payroll | payroll processing |
Domain knowledge | IFRS | gaap; ifrs reporting |
Domain knowledge | Compliance | regulatory compliance; aml; kyc; anti-money laundering |
Domain knowledge | Human Resources | hr operations; employee relations; onboarding; talent management; performance reviews; hris |
Domain knowledge | Recruitment | recruiting; talent acquisition; sourcing candidates; headhunting | boiler
Domain knowledge | Sales | b2b sales; business development; lead generation; cold calling; account management; prospecting; closing deals; seller; account executive; account director; account manager; sales growth | 
Domain knowledge | Marketing | digital marketing; marketing campaigns; brand management; content marketing; email marketing; marketing strategy |
Domain knowledge | SEO | search engine optimization; search engine optimisation; ppc |
Domain knowledge | Social Media | social media marketing; social media management; community management |
Domain knowledge | Content Writing | copywriting; technical writing; content creation; editing; proofreading; blog writing |
Domain knowledge | Google Analytics | web analytics; google tag manager; ga4 |
Domain knowledge | Google Ads | adwords; google adwords; meta ads; facebook ads; paid media; paid advertising |
Domain knowledge | Teaching | lesson planning; classroom management; curriculum development; curriculum; classroom instruction |
Domain knowledge | Patient Care | clinical care; nursing; patient assessment; medication administration; phlebotomy; patient safety |
Domain knowledge | Healthcare Compliance | hipaa; joint commission; infection control |
Domain knowledge | Electronic Health Records | ehr; emr; cerner; electronic medical records |
Domain knowledge | Legal Research | contract drafting; litigation; legal drafting; contract review; paralegal |
Domain knowledge | Construction Management | site supervision; construction safety; building codes; estimating; takeoff |
Domain knowledge | Quality Assurance | quality control; qa testing; software testing; test automation; manual testing; test cases; qa |
Domain knowledge | Manufacturing | lean manufacturing; production planning; assembly line; cnc; machining; welding; plc |
Domain knowledge | Health and Safety | osha; workplace safety; ehs; hse; safety compliance |
Domain knowledge | Maintenance | preventive maintenance; equipment maintenance; hvac; electrical maintenance; mechanical maintenance; troubleshooting equipment |
Domain knowledge | Food Safety | haccp; food handling; food preparation |
Domain knowledge | Retail Operations | merchandising; point of sale; pos systems; cash handling; visual merchandising; cashier; retail store; retail stores | 
Domain knowledge | Commercial Driving | forklift; delivery driver; truck driver; route planning; fleet management; driving licence; driving license; driver's license | nn
Domain knowledge | Social Work | case management; counseling; counselling; child protection; safeguarding |
Domain knowledge | Research Methods | literature review; research methodology; data collection; clinical research; clinical trials; research design | nn
Domain knowledge | Public Administration | public policy; policy analysis; grant writing; procurement rules; government relations |
Domain knowledge | Banking | credit analysis; loan processing; underwriting; retail banking; treasury; wealth management |
Domain knowledge | Insurance | insurance claims; claims processing; claims adjusting; claims adjuster; actuarial; insurance underwriting; insurance sales | nn
Domain knowledge | Real Estate | property management; leasing; property valuation |
Domain knowledge | Hospitality | front desk; housekeeping; guest services; event planning; catering |
Domain knowledge | Business Analysis | requirements gathering; business requirements; process improvement; business process |
Domain knowledge | Blockchain | web3; smart contracts; cryptocurrency; defi |
Domain knowledge | Embedded Systems | firmware; rtos; microcontrollers; arm cortex; embedded c |
Domain knowledge | Electronics | circuit design; pcb design; analog design; schematic capture; altium |
Domain knowledge | VLSI | asic; fpga; rtl design; uvm; physical design; static timing analysis; rtl; formal verification | 
Domain knowledge | Telecommunications | 5g; lte; rf engineering; wireless networks |
Domain knowledge | Robotics | ros; motion planning; automation engineering; robotic; robots | 
Business tool | Microsoft Office | ms office; office 365; microsoft 365; m365; ms word; microsoft word; outlook; word, excel | 
Business tool | PowerPoint | microsoft powerpoint; ms powerpoint; powerpoint presentations; power point | 
Business tool | Google Workspace | g suite; google docs; google sheets |
Business tool | Salesforce | salesforce crm; sfdc; apex |
Business tool | HubSpot | |
Business tool | Zoho | zoho crm |
Business tool | CRM | customer relationship management; crm systems; crm software | cs
Business tool | SAP | sap erp; sap hana; sap s/4hana; sap fico; sap mm; sap sd; sap abap | cs
Business tool | Oracle ERP | oracle fusion; oracle ebs; oracle e-business; netsuite; peoplesoft; jd edwards |
Business tool | Microsoft Dynamics | dynamics 365; dynamics ax; dynamics crm; d365 |
Business tool | ERP | erp systems; erp software; enterprise resource planning | cs
Business tool | Odoo | |
Business tool | QuickBooks | quickbooks online; xero |
Business tool | Jira | confluence; atlassian |
Business tool | ServiceNow | |
Business tool | Workday | |
Business tool | Slack | microsoft teams|
Business tool | Asana | trello; monday.com; smartsheet; clickup |
Business tool | Zendesk | freshdesk; helpdesk software; ticketing system |
Business tool | AutoCAD | autodesk |
Business tool | SolidWorks | catia; creo; inventor; fusion 360; ansys |
Business tool | Revit | bim; navisworks; sketchup; archicad |
Business tool | Primavera | ms project; microsoft project; p6 |
Business tool | Zapier | n8n; make.com; power automate; power apps |
Design and media | Figma | |
Design and media | Adobe Photoshop | photoshop |
Design and media | Adobe Illustrator | illustrator | cs
Design and media | Adobe Creative Suite | adobe creative cloud; indesign; adobe xd; creative suite; lightroom |
Design and media | Video Editing | premiere pro; after effects; final cut; davinci resolve; motion graphics; video production |
Design and media | Graphic Design | visual design; brand design; layout design; typography; logo design |
Design and media | UI/UX Design | ux design; ui design; user experience; user interface design; wireframing; prototyping; user research; usability testing; ux research |
Design and media | Canva | |
Design and media | 3D Modeling | blender; maya; 3ds max; zbrush; cinema 4d; 3d modelling; 3d animation |
Design and media | Photography | photo editing; videography |
Design and media | Sketch | | cs ctx
Engineering and hardware | Mechanical Engineering | mechanical design; gd&t; product design; cad; cad/cam |
Engineering and hardware | Electrical Engineering | power systems; electrical design; switchgear; substation; protection relays |
Engineering and hardware | Civil Engineering | structural design; structural analysis; geotechnical; surveying; staad |
Engineering and hardware | Chemical Engineering | process engineering; process design; chemical process; aspen |
Engineering and hardware | Control Systems | scada; plc programming; dcs; instrumentation; hmi |
Engineering and hardware | Systems Engineering | requirements management; model-based systems engineering; mbse; doors |
Engineering and hardware | Aerospace | avionics; aerodynamics; flight; do-178c |
Engineering and hardware | Automotive | autosar; can bus; automotive software; adas |
"""


@dataclass(frozen=True)
class Skill:
    skill_id: int
    category: str
    name: str
    aliases: tuple[str, ...]
    case_sensitive: bool
    needs_context: bool
    boilerplate: bool
    name_matches: bool = True


def load() -> list[Skill]:
    out: list[Skill] = []
    seen: set[str] = set()
    for line in RAW.strip().splitlines():
        parts = [p.strip() for p in line.split("|")]
        category, name = parts[0], parts[1]
        aliases = tuple(a.strip() for a in (parts[2] if len(parts) > 2 else "").split(";") if a.strip())
        flags = set((parts[3] if len(parts) > 3 else "").split())
        assert category in CATEGORIES, line
        assert name.lower() not in seen, f"duplicate skill {name}"
        seen.add(name.lower())
        out.append(Skill(len(out) + 1, category, name, aliases, "cs" in flags, "ctx" in flags, "boiler" in flags, "nn" not in flags))
    return out


SKILLS = load()
