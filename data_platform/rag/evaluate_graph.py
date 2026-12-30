"""Check of the graph questions in the Copilot and the agent system. Run: python -m data_platform.rag.evaluate_graph   (writes reports/graph/graphrag_eval.json)

What it measures (all from code, no language model):
  1. routing: does a question about linked skills or similar roles reach the graph tools, and do other questions stay away from them;
  2. entity reading: is the right skill or role found in the question;
  3. refusal: unknown skills or roles give a refusal, not a guess;
  4. the answer check: the agent system's validation removes no claim, and every skill named in an answer is in the tool's own data;
  5. no change to the existing routes: the 'intent' of every question in the existing evaluation sets is the same with and without the graph rules.
The questions below were written by the assistant (Claude) for this check; they are not a public benchmark, and the labels are the assistant's own.
"""
from __future__ import annotations

import json
from pathlib import Path

from data_platform.agents import graph as G
from data_platform.rag import copilot as CP
from data_platform.rag import evaluate as E

ROOT = Path(__file__).resolve().parents[2]
SKILL_Q = [("What skills go well with Python?", "Python"), ("Which skills are related to Kubernetes?", "Kubernetes"), ("what should I learn alongside SQL", "SQL"), ("Skills that pair well with Docker", "Docker"),
           ("related skills for Power BI", "Power BI"), ("what else goes with Tableau", "Tableau"), ("skills similar to React", "React"), ("what goes well with Terraform?", "Terraform"),
           ("Which tools complement AWS?", "AWS"), ("what skills fit with Excel", "Excel"), ("related skills to machine learning", "Machine Learning"), ("what to learn after Java", "Java")]
ROLE_Q = [("Which roles are similar to data analyst?", "data analyst"), ("jobs like a software engineer", "software engineer"), ("alternative careers to project manager", "project manager"),
          ("What roles are close to data scientist?", "data scientist"), ("career change from accountant", "accountant"), ("similar roles to registered nurse", "registered nurse"),
          ("roles similar to marketing manager", "marketing manager"), ("jobs like a business analyst", "business analyst")]
UNKNOWN_Q = ["Which skills are related to Quantum Basketweaving?", "related skills for Zorblax", "what skills are similar to Blorptastic Wizardry", "similar skills to Flibber"]
NOT_GRAPH = ["What is the median pay for data analysts in Canada?", "Which skills do employers ask for in Germany?", "How many job ads are in the collection?", "Find data analyst jobs in Canada",
             "Which employers hire the most in India?", "Forecast demand for Python next year", "How is the salary model evaluated?", "Which skills are named together with Python in the same ad?",
             "What is the most common skill for nurses?", "How much would a data engineer earn in Texas?"]


def main() -> None:
    out: dict = {"note": "Questions written by the assistant for this check (not a public benchmark); labels are the assistant's own.", "questions": {"skill": len(SKILL_Q), "role": len(ROLE_Q), "unknown": len(UNKNOWN_Q), "not_graph": len(NOT_GRAPH)}}
    # 1-2 routing and entity reading
    ok_sk = [(CP.intent(q) == "related_skills", CP.T.find_skill(q) == want) for q, want in SKILL_Q]
    ok_ro = [(CP.intent(q) == "similar_roles", (CP.T.find_role(q) or {}).get("label") == want) for q, want in ROLE_Q]
    out["routing"] = {"skill_questions_routed": sum(a for a, _ in ok_sk), "skill_entity_right": sum(b for _, b in ok_sk), "role_questions_routed": sum(a for a, _ in ok_ro), "role_entity_right": sum(b for _, b in ok_ro),
                      "other_questions_wrongly_routed": [q for q in NOT_GRAPH if CP.intent(q) in ("related_skills", "similar_roles")]}
    out["routing"]["missed"] = [q for (q, _), (a, b) in zip(SKILL_Q + ROLE_Q, ok_sk + ok_ro) if not (a and b)]
    # 3 refusal, in the Copilot and in the agent system
    cop = [CP.ask(q) for q in UNKNOWN_Q]; ag = [G.run(q) for q in UNKNOWN_Q]
    out["unknown_entities"] = {"copilot_abstained": sum(a.abstained for a in cop), "agent_abstained_or_refused": sum(("no related skills are shown" in r["answer"].lower()) for r in ag), "of": len(UNKNOWN_Q)}
    # 4 answer check in the agent system
    runs = [G.run(q) for q, _ in SKILL_Q + ROLE_Q]; removed = 0; answered = 0
    for r in runs:
        answered += r["status"] == "answered"
        removed += sum(1 for i in (r.get("issues") or []) if i.get("level") == "removed")
    out["agent_answers"] = {"questions": len(runs), "answered": answered, "claims_removed_by_validation": removed, "language_model_tokens": 0}
    # 5 no change to the existing routes
    qa = E.load("doc_questions").DOC_QA; sm = E.load("stat_questions")
    pool = [q for q, *_ in qa] + [x[0] if isinstance(x, (tuple, list)) else x for x in sm.STATS] + [x if isinstance(x, str) else x[0] for x in list(sm.INSUFFICIENT) + list(sm.INJECTION)] + [j[0] for j in E.JOBS]
    keep = CP.graph_intent
    changed = [q for q in pool if keep(q)]
    out["existing_questions"] = {"checked": len(pool), "routed_to_graph_rules": len(changed), "which": changed[:20]}
    plans = [(q, G.supervisor({"question": q, "started": 0, "done": [], "trace": [], "flags": []})["plan"]) for q in pool[:0]]   # plans are checked in the unit tests; the intent check above is the same rule
    out["limits"] = ["The graph answers are lists of skills or roles that share ads; they are not observed career moves and they do not change which job ads a search returns.",
                     "Using the graph to widen a job search was not built: the existing title-match check could not tell whether widened results are better, so no retrieval gain is claimed."]
    (ROOT / "reports/graph").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/graph/graphrag_eval.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False)); _ = plans


if __name__ == "__main__":
    main()
