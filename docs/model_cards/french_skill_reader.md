# Model card: French skill reader (Phase 10)

**What it is.** The rule-based skill reader plus a French alias list (`data_platform/nlp/french.py`): 270 French phrases for 95 of the 331 skills ("gestion de projet", "esprit d'équipe", "analyse de données", "gestion des risques"). Text is folded (accents removed, apostrophes turned to spaces, same length), the French phrases are matched on the folded text and the English dictionary on the original text, longest match wins. Used only for ads the language check calls French; `extract_any()` picks the reader. English reading is unchanged (a test compares the output).

**Who wrote what.** The French phrases and every label below were written by the assistant (Claude). No human or outside list checked them. Labels: `reports/nlp/french_skill_labels.json`; results: `reports/nlp/french_skill_eval.json`; run `python -m data_platform.nlp.evaluate_french [--full]` (needs the local ad text).

**Data.** 20,936 French ads with employer-written text (France and Canada sources). French was chosen as the largest non-English group with long text; Chinese ads are short and the Russian collection was stopped by the owner.

**Measured.**
| Check | English reader on French ads | French reader |
|---|---|---|
| Skills per ad (all 20,936 ads) | 3.88 | 5.88 |
| Ads with no skill found | 4,727 (22.6%) | 1,225 (5.9%) |
| Recall on 20 ads read in full (36 skills named) | 9 of 36 (25%) | 23 of 36 (64%; 95% interval 48 to 78%) |
| Precision of the skills each adds, labelled sample | 89 of 100 (95% interval 81 to 94%), English-reader matches | 185 of 200 (92.5%; 95% interval 88 to 95%), French-only matches |

Precision for the French-only matches was measured with the phrase list as it stood on a sample drawn after a first round of tightening on a separate 1,200-ad set. Two phrases that failed in the labelled sample ("recruteur", "comptable") were removed afterwards; without them 185 of 192 remain right (96.4%), but that figure is on the data used to tune it. The all-ads numbers (5.88 skills per ad) are for the final list.

**Known errors.** Employer boilerplate counts when the words mean the skill (company descriptions, benefits); "recruitment" and "accounting" wording in company text, "réseaux sociaux" in "follow us", "électronique" in "signature électronique" and "négociation" in "systèmes de négociation" were wrong. The English reader on French ads also mislabels "agile" (adjective), "CAD" (currency), "onboarding" and "analytical skills".

**Limits.** One language. Levels (required, preferred) and standard company paragraphs use English cues, so French skills come out mostly as "mentioned". Skills the taxonomy lacks (XML, PL/SQL, JSON) are not found. 20 ads for recall is a small sample. **Applied to the warehouse (2026-12-31):** `python -m data_platform.nlp.apply_french` re-read all 21,230 ads tagged French and replaced their rows in `nlp.ad_skill` and `nlp.ad_text` (mean skills per French ad now 5.89); old rows are kept in `nlp.ad_skill_fr_backup` and `nlp.ad_text_fr_backup` (undo: `--undo`). The text-skill report tables, career paths and graph were rebuilt. A later full re-run of the main reading pipeline (`nlp.run` + `nlp.load`) would overwrite this unless it is changed to call `extract_any`.
