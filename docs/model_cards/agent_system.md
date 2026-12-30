# Agent system (rule-based supervisor, typed tools, validation)

**What it does**: plans multi-step requests (job search, market analysis, resume to recommendations, skill gap, reports), runs typed tools, validates every claim, asks for approval before any external action.
**What it is not**: it has no language model, writes no free text beyond templates, never applies, emails or messages anyone (no such integration exists), and does not store resumes.
**Measured**: 46 hand-made tasks, 46 pass after fixing the bugs the first run found (42 on the first run); Copilot on the comparable 16: 12; validation agent catches all planted faults (synthetic). See docs/architecture/06_agents.md.
**Known weaknesses**: small, self-written benchmark; routing is rules; recommender is a baseline; skills from resumes are rule-read; country needed; in-memory checkpoints.
**Misuse limits**: results are market information, not hiring advice; pay is advertised pay; a link may point to an ad that changed after collection.
