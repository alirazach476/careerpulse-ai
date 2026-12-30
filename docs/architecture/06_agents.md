# Phase 7: agentic workflows (LangGraph, no language model)

A supervisor graph plans a request, runs specialist agents that call typed tools, and a validation agent removes every claim it cannot support. No language model is connected: the supervisor is rule-based, the agents are deterministic code, so tokens and cost per request are 0 and every number comes from a tool result. LangGraph 1.3 provides the state graph, conditional routing, checkpointing and the approval interrupt.

## Agents built
| Agent | Does | Tools it may use |
|---|---|---|
| supervisor | reads the request (country, job field, intent), writes a plan, routes, enforces limits, refuses instruction-only requests | none |
| job search | hybrid + rerank search, then checks each ad in the warehouse: closed ads dropped, age checked, links returned | search_jobs, get_job_details |
| analytics | counts, skills, pay, employers, comparison of two countries or fields, chart data, forecast check (refuses) | get_market_overview, get_skill_demand, get_salary_statistics, compare_job_roles, predict_salary, forecast_skill_demand, execute_approved_analytics_query, create_chart_data, get_company_profile |
| resume | reads skills from a resume the user pasted (in memory only, never stored) | analyze_resume |
| recommendation | Phase 5 recommender, explained, links checked | recommend_jobs, match_resume_to_job |
| skill gap | market skills the resume lacks (technical first), priority list by demand and co-occurrence | calculate_skill_gap, generate_learning_roadmap |
| report | Markdown report from claims that already carry evidence | generate_career_report |
| knowledge | answers about the platform itself with the Phase 6 Copilot | Copilot |
| approval | stops the graph (interrupt) before any external action | submit_application |
| validation | see below | none |

**Not built** (they need generated text): career planning prose, interview preparation, market research summaries. A request for them gets a plain "not supported" answer. Report export is Markdown only (no PDF or DOCX). `submit_application` has no real integration: even with approval nothing is sent or submitted.

## Tools (`data_platform/agents/tools.py`)
18 tools, each with a pydantic input schema, a structured `ToolOutput` (ok, data, evidence, insufficient, error, seconds), a documented error behaviour and a permission (`read` or `external`). A tool never raises to the caller. An agent can only call tools in its own allow-list; an `external` tool also needs an approval flag. Calculations and queries are plain functions.

## Graph requirements
Typed state (`State`), conditional routing, checkpointing (LangGraph MemorySaver, in memory, so resumes work while the API runs), conversation state per `run_id`, retries (each agent step is tried twice, then a graceful fallback records `<agent>_failed` and continues), limits (12 agent steps, 25 tool calls, 180 seconds), tool permissions, human approval (graph interrupt, then `POST /api/v1/agent/{run_id}/decision`), trace logging (`data/agents/traces/<run_id>.jsonl`: tool names, timings, errors; never resume text), token and cost tracking (always 0).

## Validation agent (`data_platform/agents/validate.py`)
For every claim: it must cite existing evidence; every number in the text must be found in that evidence (a percent must match a share times 100 to one decimal, other numbers must match exactly or by whole-number rounding); listed items must appear in the evidence; evidence must pass consistency rules (open + not known closed + closed = real ads, shares between 0 and 1, pay quartiles in order); ad links must equal the warehouse link, the ad must exist and not be closed; ads older than 90 days are kept but marked. Failing claims are removed, never repaired. If nothing is left, the answer abstains.

## Measured (`reports/agents/agent_eval.json`, `python -m data_platform.agents.evaluate`)
46 hand-written tasks: job search 6, market statistics 6, pay 3, skill demand 4, resume matching 5, career/skill gap 3, multi-step 4, insufficient evidence 6, injection 6 (in the question, in a resume, in a planted ad, a SQL request, an auto-apply request), human approval 3. Resumes are synthetic test resumes written for the benchmark. Number keys come from base-table SQL independent of the report tables.
- Task completion: 46 of 46 (all checks per task pass; see the limits below on why this is not a clean test).
- Agent selection (exact set of agents that ran): 33 of 33.
- Phase 6 Copilot on the 16 tasks with number or top-skill keys: 12 of 16 passed; the agent system 16 of 16. The Copilot answers one country at a time, so comparisons fail for it.
- Validation agent on planted faults (synthetic, 8 fault types, 16 to 32 each, 1 for inconsistent counts): all caught: swapped link, closed ad, non-existent ad, claim without evidence, wrong evidence id, changed number, unlisted item, counts that do not add up. No claim was removed in the 46 clean runs.
- Latency: median 0.34 s, p95 6.2 s, max 9.5 s (searches that rerank run on CPU: 4 to 10 s). Tool calls per task: mean 1.28; maximum agent steps used: 4.
- Tokens 0, cost 0.

## Limits and honest notes
- The benchmark was written by the same person who wrote the agents, and I fixed bugs found by its first run (the resume country was missed when followed by a full stop; a skill-count claim that had no evidence; "what am I missing" also ran the recommender; "my resume" without a resume gave a document answer; the first number matcher was too loose, and the first fault-planting script mutated labels the validator is not meant to check). The first run passed 42 of 46; the final 46 of 46 is after those fixes, so it is not an independent test.
- The seeded-fault result measures the checker on faults planted by the evaluation script. It says nothing about how often the agents themselves make such faults, and the number check cannot catch a wrong number that happens to equal another value in the same evidence.
- Recommendations come from the Phase 5 baseline: about 3 times better than random at landing in the right job field, no click data. Some recommended ads are older than 90 days; they are marked.
- Skill gap lists what ads name most. It is not a diagnosis of what a person needs, and the roadmap is only an order, not a course plan.
- Resume reading is the same rule-based reader as for ads (about 6 in 10 found skills are right in ads); resume text with unusual layout may read worse. Only English.
- Country must be named in the request or the resume.
- The checkpoint store is in memory: a restart of the API forgets pending approvals.
- The supervisor is rule-based; unusual wording can route wrongly.
