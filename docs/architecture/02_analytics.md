# Analytics, API and dashboard (Phase 3)

```mermaid
flowchart LR
  W[Warehouse: wh.*] --> T[titles.py: job field and level] --> F[wh.title_features]
  W --> D[dbt models/analytics]
  F --> D --> M[marts.mart_*]
  M --> R[research.py] --> J[findings.json]
  M --> A[FastAPI] --> N[Next.js dashboard]
  J --> A
```
The weekly Airflow workflow runs all of it except the API and dashboard.

## Tables behind the dashboard
| Table | Answers |
|---|---|
| `mart_ad_cube` | number of ads by country, field, level, work mode, state and month |
| `mart_employer_cube` | ads per employer |
| `mart_city_cube` | ads per city |
| `mart_skill_cube`, `mart_skill_base`, `mart_skill_pairs` | skills, the number of ads they are a share of, skills named together |
| `mart_pay_ads` | one row for each ad with usable stated pay |

## What the numbers mean
- **An ad is counted once.** Repeats are removed before counting. AI-written role profiles are never counted; only the Data quality page shows them.
- **State:** *confirmed open*, *not known to be closed* (default view, includes confirmed open), and *all* (includes closed ads).
- **Coverage is what we were allowed to collect**, not the whole market. Comparing countries mostly compares sources.
- **Trends are not hiring growth.** Most older ads were already offline when we collected, so recent months look bigger.
- **Field and level** come from keyword rules on the title: about 89% right in 150 titles read by hand; 84% of ads get a field. The field stands in for industry, which no source states.
- **Pay** is what ads state. Nothing is estimated and no currency is converted. Hourly pay x 2,080, daily x 260, weekly x 52, monthly x 12. Groups under 30 ads or 5 employers are hidden.
- **Skills** count only when taken from the ad's own text or stated by the source.

## Statistics
Eight questions in `research.py`. Each stores the answer, the test, the sample size, the effect size and what it cannot show. They describe links, not causes.

## API
Read only, parameterised SQL, 15-second limit for each query, answers kept in memory for 10 minutes. Unknown filters return an error, never an empty chart. There is no login and no rate limit yet, so keep it on this computer.
