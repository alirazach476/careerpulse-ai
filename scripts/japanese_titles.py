"""Japanese job titles -> a plain English title the skill library knows. First match wins; used only to choose skills and AI text, the real title is kept."""
import re
import unicodedata

_T = """
インターン|新卒|実習 ~ Intern
バリスタ|カフェ|Barista ~ Barista
ショップスタッフ|ショッパー ~ Retail Sales Associate
基地局 ~ Telecommunications Engineer
ソリューションアーキテクト|ソリューション アーキテクト ~ Solutions Architect
コピーライター|UXライター ~ Copywriter
MSL ~ Medical Science Liaison
FP&A ~ Financial Analyst
クーリエ ~ Courier
据付|検査員 ~ Maintenance Technician
DBA|データベース ~ Database Administrator
SRE ~ Site Reliability Engineer
开发工程师|アプリケーション開発 ~ Software Engineer
統計 ~ Statistician
ローカライズ ~ Translator
HRビジネス ~ HR Officer
産業医|医師 ~ Doctor
溶接 ~ Welder
M&A|コーポレート・ディベロップメント ~ Financial Analyst
ビジネスオペレーション ~ Business Operations Specialist
看護 ~ Registered Nurse
薬剤師 ~ Pharmacist
医薬情報担当|(?<![A-Za-z])MR(?![A-Za-z]) ~ Medical Sales Representative
臨床開発|治験 ~ Clinical Research Associate
薬事 ~ Regulatory Affairs Specialist
機械学習|人工知能 ~ Machine Learning Engineer
データサイエン ~ Data Scientist
データエンジニア ~ Data Engineer
データ分析|アナリスト|データアナ ~ Data Analyst
セキュリティ ~ Cybersecurity Analyst
インフラ|ネットワークエンジニア|サーバー ~ Network Engineer
組み込み|組込 ~ Embedded Software Engineer
ソフトウェア|フロントエンド|バックエンド|プログラマ|アプリ開発|システム開発|フルスタック ~ Software Engineer
ヘルプデスク|社内SE|情報システム|テクニカルサポート ~ IT Support Engineer
プロダクトマネ ~ Product Manager
プロジェクトマネ ~ Project Manager
フィールドサービス|サービスエンジニア|サービス技術|保守|保全|メンテナンス|整備 ~ Maintenance Technician
品質 ~ Quality Assurance Engineer
機械設計|メカ ~ Mechanical Design Engineer
電気|回路|電子 ~ Electrical Engineer
施工|建築|設備管理|ファシリティ|不動産管理|プロパティ ~ Facilities Manager
研究 ~ Research Scientist
受発注|営業事務|営業アシスタント ~ Administrative Assistant
セールスエンジニア|技術営業|プリセールス ~ Sales Engineer
仲介 ~ Real Estate Agent
営業|セールス|Sales Rep|BDR|アカウントマネ|アカウントエグゼ ~ Sales Representative
カスタマーサクセス|カスタマーサポート|カスタマーサービス|コールセンター|お客様|お客さま|ゲストリレーション|カスタマーコンタクト|クライアントサービス|CX ~ Customer Service Representative
マーケティング|広報|広告 ~ Marketing Specialist
経理|会計|税務 ~ Accountant
財務|ファイナンス ~ Financial Analyst
内部監査|監査 ~ Internal Auditor
法務|弁護士|コンプライアンス|リーガル ~ Legal Counsel
人事|採用|労務 ~ HR Officer
購買|調達|バイヤー ~ Purchasing Officer
物流|倉庫|ロジスティ|配送|サプライチェーン ~ Logistics Coordinator
ドライバー|運転 ~ Truck Driver
店長|ストアマネ ~ Store Manager
販売|店舗|ストア|リテール|ビューティ|美容部員|ファッションエキスパート|ファッションアドバイザー ~ Retail Sales Associate
調理|シェフ|キッチン ~ Cook
製造|生産|工場|オペレーター|組立|作業員|作業者|充填|包装 ~ Production Operator
デザイナ|デザイン ~ Graphic Designer
翻訳|通訳 ~ Translator
教師|講師|教員 ~ Teacher
保険|アンダーライ ~ Insurance Advisor
コンサル ~ Management Consultant
秘書|アシスタント|事務|総務|受付 ~ Administrative Assistant
コーディネーター?|コーディネータ ~ Coordinator
テクニシャン ~ Maintenance Technician
オペレーション|業務推進|事業管理|経営管理 ~ Business Operations Specialist
技術者|エンジニア|技術 ~ Engineer
マネージャ|部長|課長|リーダー|責任者|ディレクター ~ Manager
"""
TITLES = [(re.compile(k), v) for k, v in (x.split(" ~ ") for x in _T.strip().splitlines())]
JAPANESE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
WORDS = re.compile(r"[A-Za-z]{4,}")


def english(title):
    """titles that already hold enough English words are left alone"""
    if not JAPANESE.search(title):
        return title
    plain = unicodedata.normalize("NFKC", title)  # half-width katakana to normal
    if len(WORDS.findall(re.sub(r"【.*?】", " ", plain))) >= 2:  # bracketed employer and team names say nothing about the job
        return title
    return next((v for k, v in TITLES if k.search(plain)), title)
