# Skill graph and career graph (Phase 10)

Built by `python -m data_platform.analytics.graph` (about 80 seconds) from the 762,167 unique, employer-written ads that name at least one skill. Tables: `wh.skill_edge`, `wh.skill_cluster`, `wh.role_neighbor`, `wh.role_field` (migration 0011). API: `/api/v1/graph/*`. Page: `/career-graph`.

## Skill graph
- Two skills are linked when ads name both. Strength is normalised pointwise mutual information (NPMI, 0 to 1) and every link also shows lift (how many times more often than chance).
- Only pairs named together in at least 100 ads with NPMI of 0.05 or more are kept, and the 30 strongest links per skill.
- Skills are grouped into families with Louvain community detection on the link weights: 18 groups, modularity 0.479.
- Check: do the families line up with the hand-made skill categories? Category purity is 0.39 where one big group would score 0.151. The families are not the same as categories (a cloud tool and the language used on it end up together), which is the point of the graph.

## Role-to-role graph (career transitions)
- Each of the 252 roles with enough ads has a skill profile (the share of its ads naming each skill). Two roles are neighbours when their profiles point the same way (cosine similarity), with skills that nearly every ad names (communication, teamwork) given little weight.
- The page shows the 12 nearest roles, the skills both roles ask for, and the skills the neighbour asks for that this role rarely does.
- Check: how often are a role's 5 nearest neighbours in the same job field? 63.4%, against 8.1% expected by chance. The field of a role is the most common field of its titles, read by rule, so this check has its own error.

## What it is not
A neighbour is a role whose ads ask for alike skills. It is **not** an observed career move: no data on people changing jobs is held, so no direction, frequency or success rate is claimed. The page says this next to every result.

Measured output: `reports/graph/graph_eval.json`. Tests: `tests/integration/test_app.py` (graph endpoints, evaluation beats chance) and `tests/e2e/test_e2e.py` (page, accessibility).

## Graph answers in the Copilot (no language model)
- Routes: `related_skills` (skills most tied to a named skill) and `similar_roles` (roles with the closest skill profile, plus the skills each adds). The skill is found by longest match against the taxonomy names and aliases (names that are also ordinary words, like Go and R, need exact capitals); the role by longest match against the 251 role labels.
- Both the Copilot (`data_platform/rag/copilot.py`) and the agent system (`graph` agent, tools `get_related_skills` and `get_similar_roles`) answer from the stored tables; the agent's validation step still checks every number and every listed skill against the tool's own data.
- When the question clearly asks for related skills but no known skill is named, the answer is a refusal.
- Check: `python -m data_platform.rag.evaluate_graph` writes `reports/graph/graphrag_eval.json` (routing, entity reading, refusal, answer check, no change for older questions). The questions were written by the assistant, so it is a feature check, not an independent benchmark.

