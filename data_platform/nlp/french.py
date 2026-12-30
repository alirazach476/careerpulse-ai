"""French skill reading (Phase 10): the English reader plus a French alias list, used only for ads the language check calls French.

Why separate: the English reader and its taxonomy are untouched, so English results cannot change (code_hash in run.py does not cover this file).
The French aliases below were written by the assistant (Claude), not taken from a source list; they are tested in evaluate_french.py on a sample labelled by the assistant.
How: the text is folded (accents removed, apostrophes turned to spaces, one character for one character so places in the text stay the same), the French dictionary is
matched on the folded text and the English dictionary on the original text; overlapping matches keep the longest; the usual step then sets level, confidence and evidence.
Limits: levels (required / preferred) use English cue words and headings, so most French skills come out as 'mentioned'; standard company paragraphs are not detected in French.
"""
from __future__ import annotations

import dataclasses
import unicodedata

from data_platform.nlp import extract as X
from data_platform.nlp import text as T
from data_platform.nlp.taxonomy import SKILLS

FR: dict[str, str] = {
    # soft skills
    "Teamwork": "travail en équipe; travail d'équipe; esprit d'équipe; travailler en équipe; sens du travail en équipe; collaboration",
    "Problem Solving": "résolution de problèmes; résolution de problème; résoudre des problèmes; résoudre les problèmes",
    "Time Management": "gestion du temps; gérer son temps; gestion des priorités",
    "Attention to Detail": "souci du détail; sens du détail; attention aux détails; souci du détail",
    "Adaptability": "adaptabilité; capacité d'adaptation; faire preuve d'adaptation",
    "Creativity": "créativité; esprit créatif",
    "Negotiation": "négociation; négocier; négociations",
    "Presentation Skills": "présentation orale; compétences de présentation; prise de parole en public",
    "Customer Service": "service client; service à la clientèle; service clientèle; relation client; relations clients; relation clientèle; accueil client",
    "Interpersonal Skills": "relations interpersonnelles; sens relationnel; aisance relationnelle; qualités relationnelles; compétences interpersonnelles",
    "Mentoring": "mentorat; tutorat; coaching",
    "Stakeholder Management": "gestion des parties prenantes; parties prenantes",
    "Decision Making": "prise de décision; prise de décisions; prendre des décisions",
    "Conflict Resolution": "gestion des conflits; résolution de conflits",
    "Empathy": "empathie; faire preuve d'empathie",
    "Leadership": "capacité à diriger; leadership",
    "Communication": "compétences en communication; aptitudes en communication; communication orale; communication écrite",
    # domain knowledge
    "Project Management": "gestion de projet; gestion de projets; gestion des projets; management de projet; conduite de projet; pilotage de projet; chef de projet",
    "Product Management": "gestion de produit; gestion de produits; gestion produit",
    "Agile": "méthode agile; méthodes agiles; méthodologie agile; méthodologies agiles",
    "Risk Management": "gestion des risques; gestion du risque; gestion de risque; maîtrise des risques",
    "Supply Chain": "chaîne d'approvisionnement; chaîne logistique",
    "Procurement": "gestion des achats; service achats; service des achats; approvisionnements",
    "Inventory Management": "gestion des stocks; gestion de stock; gestion d'inventaire",
    "Accounting": "comptabilité; comptabilité générale",
    "Financial Analysis": "analyse financière; analyses financières",
    "Taxation": "fiscalité; déclarations fiscales; droit fiscal",
    "Auditing": "audit interne; audit financier; commissariat aux comptes; audit",
    "Payroll": "gestion de la paie; gestion paie; bulletins de paie; paie",
    "Compliance": "conformité réglementaire; mise en conformité",
    "Human Resources": "ressources humaines; ressource humaine; gestion des ressources humaines",
    "Recruitment": "chargé de recrutement; chargée de recrutement; chargé(e) de recrutement; sourcing",
    "Sales": "techniques de vente; développement commercial; prospection; prospection commerciale; démarchage",
    "Marketing": "marketing digital; mercatique; stratégie marketing; plan marketing",
    "Social Media": "réseaux sociaux; médias sociaux; community management",
    "Content Writing": "rédaction de contenu; rédaction de contenus; rédaction web; création de contenu",
    "Teaching": "enseigner; pédagogie",
    "Patient Care": "soins aux patients; prise en charge des patients; soins infirmiers; accompagnement des patients; soin des patients",
    "Legal Research": "recherche juridique; veille juridique",
    "Construction Management": "gestion de chantier; conduite de travaux; suivi de chantier; direction de chantier",
    "Quality Assurance": "assurance qualité; contrôle qualité; gestion de la qualité; démarche qualité",
    "Manufacturing": "fabrication; industrie manufacturière; usinage",
    "Health and Safety": "santé et sécurité; hygiène et sécurité; sécurité au travail; santé sécurité; hse",
    "Maintenance": "maintenance préventive; maintenance corrective; entretien des équipements",
    "Food Safety": "sécurité alimentaire; hygiène alimentaire; normes haccp",
    "Retail Operations": "gestion de magasin; vente au détail; commerce de détail; gestion de point de vente; mise en rayon",
    "Commercial Driving": "permis poids lourd; poids lourds; conduite de poids lourds",
    "Social Work": "travail social; action sociale; intervention sociale",
    "Research Methods": "méthodologie de recherche; méthodes de recherche",
    "Public Administration": "administration publique; fonction publique",
    "Banking": "services bancaires; secteur bancaire; produits bancaires; opérations bancaires",
    "Insurance": "produits d'assurance; secteur de l'assurance; secteur des assurances; courtage en assurance; contrats d'assurance",
    "Real Estate": "gestion immobilière; transaction immobilière; secteur immobilier; marché immobilier",
    "Hospitality": "hôtellerie; hospitalité",
    "Business Analysis": "analyse métier; analyse des besoins métier; analyste d'affaires; analyse d'affaires",
    "Embedded Systems": "systèmes embarqués; système embarqué; logiciel embarqué",
    "Electronics": "électronique",
    "Telecommunications": "télécommunications; télécoms; télécom",
    "Robotics": "robotique",
    # data, AI, infrastructure, security
    "Data Analysis": "analyse de données; analyse des données; analyses de données; analyse de donnees",
    "Data Visualization": "visualisation de données; visualisation des données; dataviz; data visualisation",
    "A/B Testing": "tests a/b; test a/b",
    "Statistics": "statistiques; statistique; analyses statistiques",
    "Data Warehouse": "entrepôt de données; entrepôts de données",
    "Data Modeling": "modélisation de données; modélisation des données",
    "Data Lake": "lac de données",
    "Natural Language Processing": "traitement du langage naturel; traitement automatique des langues",
    "Large Language Models": "grands modèles de langage; grand modèle de langage; modèles de langage",
    "Generative AI": "ia générative; intelligence artificielle générative",
    "Chatbots": "agents conversationnels; agent conversationnel",
    "Speech Recognition": "reconnaissance vocale",
    "Artificial Intelligence": "intelligence artificielle",
    "Machine Learning": "apprentissage automatique; apprentissage machine",
    "Deep Learning": "apprentissage profond",
    "Computer Vision": "vision par ordinateur",
    "Time Series": "séries temporelles; série temporelle",
    "Predictive Modeling": "modélisation prédictive; analyse prédictive",
    "Networking": "réseaux informatiques; administration réseau; administration des réseaux",
    "Cybersecurity": "cybersécurité; sécurité informatique; sécurité des systèmes d'information",
    "Penetration Testing": "tests d'intrusion; test d'intrusion; pentest",
    "Firewall": "pare-feu; pare feu",
    "Vulnerability Management": "gestion des vulnérabilités",
    "Identity and Access Management": "gestion des identités et des accès; gestion des identités",
    "Encryption": "chiffrement; cryptage",
    "Incident Response": "réponse aux incidents; gestion des incidents",
    "Microsoft Office": "suite office; pack office",
    "Graphic Design": "conception graphique; infographie; graphisme",
    "Video Editing": "montage vidéo",
    "Mechanical Engineering": "génie mécanique; ingénierie mécanique",
    "Electrical Engineering": "génie électrique; ingénierie électrique",
    "Civil Engineering": "génie civil",
    "Chemical Engineering": "génie chimique",
    "Systems Engineering": "ingénierie des systèmes; ingénierie système",
    "Scrum Master": "scrum master",
    "Six Sigma": "six sigma; lean six sigma",
}
_TABLE = {c: (lambda d: d[0] if len(d) > 1 and unicodedata.combining(d[1]) else chr(c))(unicodedata.normalize("NFD", chr(c))) for c in range(0xC0, 0x180)}
_TABLE |= {0x2019: " ", 0x27: " ", 0x2018: " ", 0x60: " "}   # apostrophes become spaces; every replacement is one character, so places in the text stay the same
_FR_DICT: X.Dictionary | None = None


def fold(s: str) -> str:
    return s.translate(_TABLE)


def _dictionary() -> X.Dictionary:
    global _FR_DICT
    if _FR_DICT is None:
        by = {s.name: s for s in SKILLS}
        sk = []
        for name, al in FR.items():
            assert name in by, name
            sk.append(dataclasses.replace(by[name], aliases=tuple(fold(a.strip().lower()) for a in al.split(";") if a.strip()), name_matches=False, case_sensitive=False, needs_context=False))
        _FR_DICT = X.Dictionary(sk)
    return _FR_DICT


def match_french(text: str) -> list:
    return X._longest(X.dictionary().matches(text) + _dictionary().matches(fold(text)))


def extract_french(raw_text: str | None) -> X.Result:
    t = T.clean(raw_text)
    return X.finalize(t, match_french(t)) if t else X.Result()


def extract_any(raw_text: str | None) -> X.Result:
    """Language-aware reading: French ads use the French-aware reader, everything else the unchanged English one."""
    t = T.clean(raw_text)
    if not t:
        return X.Result()
    return X.finalize(t, match_french(t)) if T.language(t) == "fr" else X.finalize(t, X.match_dictionary(t))
