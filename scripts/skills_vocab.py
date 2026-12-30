"""Fixed skill vocabulary. A skill is reported only if its term literally appears in the job text."""
import re

# case-insensitive, unambiguous terms
CI = """Python|Java|JavaScript|TypeScript|C++|C#|.NET|Golang|PHP|Kotlin|SQL|NoSQL|PostgreSQL|MySQL|MongoDB|Redis|PL/SQL|Oracle APEX|React|
React Native|Angular|Vue|Next.js|Node.js|Express.js|NestJS|Django|FastAPI|Spring Boot|Laravel|Symfony|ASP.NET|Flutter|Android|iOS|HTML|CSS|
Tailwind|jQuery|AWS|Azure|GCP|Google Cloud|Docker|Kubernetes|Terraform|Ansible|Jenkins|CI/CD|GitHub|GitLab|Linux|DevOps|Microservices|GraphQL|
Kafka|RabbitMQ|Elasticsearch|Machine Learning|Deep Learning|NLP|LLM|LLMs|Generative AI|RAG|LangChain|TensorFlow|PyTorch|Pandas|Computer Vision|
OpenCV|Apache Spark|PySpark|Hadoop|Airflow|dbt|Snowflake|Databricks|Tableau|Power BI|ETL|Data Warehouse|Data Modeling|Data Analysis|n8n|Zapier|
Selenium|Cypress|Playwright|Appium|Postman|JMeter|Test Automation|Cybersecurity|Penetration Testing|SIEM|Firewall|ISO 27001|CCNA|
Active Directory|VMware|Networking|Verilog|VHDL|SystemVerilog|FPGA|ASIC|UVM|RTOS|Embedded Systems|Figma|Photoshop|Adobe Illustrator|
After Effects|Premiere Pro|Video Editing|Graphic Design|UI/UX|Wireframing|Canva|Agile|Scrum|Jira|Salesforce|HubSpot|Dynamics 365|Odoo|Shopify|
WordPress|Magento|WooCommerce|Unity3D|Unreal Engine|SEO|Google Analytics|Google Ads|Meta Ads|Social Media|Content Writing|Copywriting|
Email Marketing|Digital Marketing|Lead Generation|Cold Calling|Business Development|CRM|Customer Service|Customer Support|Negotiation|
Project Management|Product Management|Stakeholder Management|Risk Management|Supply Chain|Procurement|Inventory Management|Accounting|Bookkeeping|
Financial Reporting|Financial Analysis|Financial Modeling|QuickBooks|Taxation|Payroll|Budgeting|Internal Audit|IFRS|ACCA|Recruitment|
Talent Acquisition|Performance Management|Blockchain|Solidity|Web3|MS Office|Microsoft Office|PowerPoint|AutoCAD|SolidWorks|MATLAB"""
# case-sensitive: ordinary English words when lower-case
CS = "Git|REST|RESTful|Excel|SAP|ERP|Swift|Scala|Rust|Ruby|Ruby on Rails|Unity|Oracle|Flask|Cisco|SOC|RTL|Illustrator|Sketch|Go developer|HRIS|AI"


def _p(s, flags=0):
    return re.compile(r"(?<![A-Za-z0-9+#.])" + re.escape(s) + r"(?![A-Za-z0-9+#])", flags)


PATS = [(s, _p(s, re.I)) for s in CI.replace("\n", "").split("|")] + [(s, _p(s)) for s in CS.split("|")]


def skills(text):
    low = (text or "").lower()  # plain word check first: same result, far fewer pattern searches
    return sorted({s for s, p in PATS if s.lower() in low and p.search(text)}, key=str.lower)
