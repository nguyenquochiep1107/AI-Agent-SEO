# Skill Registry — 35 skills

These are proposed logical capabilities, not 35 independent services. Each has a starter `SKILL.md` under one of the four grouped directories in `skills/<group>/<skill-name>/`. Phase labels identify when to implement; V1 basic functionality may be expanded later.

| ID | Skill | Phase | Role | Output |
|---|---|---|---|---|
| 01 | `excel-data-reader` | V1/P0 | Master | ArticleInput[], validation report |
| 02 | `website-content-extractor` | V1/P1 | Research | PageSnapshot |
| 03 | `serp-research` | V1/P1 | Research | SERPSnapshot[] |
| 04 | `competitor-analysis` | V1/P1 | Research | CompetitorAnalysis[] |
| 05 | `ai-overview-research` | V1/P1 | Research | AiOverviewSnapshot |
| 06 | `search-console-analysis` | V2 (optional V1) | Analytics | MetricsSnapshot, opportunity report |
| 07 | `search-intent-analysis` | V1/P1 | Strategy | IntentResult[] |
| 08 | `keyword-clustering` | V1/P1 | Strategy | KeywordCluster |
| 09 | `content-gap-analysis` | V1/P1 | Strategy | GAP[] và matrix |
| 10 | `source-verification` | V1/P1 | Research/Audit | Evidence[], verification status |
| 11 | `content-audit` | V1/P1 | Research | OriginalAudit |
| 12 | `optimization-strategy` | V1/P2 | Strategy | OptimizationPlan |
| 13 | `seo-onpage-optimization` | V1/P2 | Content | OnPagePatch |
| 14 | `semantic-seo` | V1/P2 | Content | SemanticPatch |
| 15 | `ai-search-optimization` | V1/P2 | Content | AIReadinessPatch |
| 16 | `eeat-optimization` | V1/P2 | Content | TrustPatch |
| 17 | `content-writing` | V1/P2 | Content | Candidate, diff |
| 18 | `internal-link-optimization` | V1/P2 | Content | LinkPatch |
| 19 | `cannibalization-detection` | V1 basic/V2 full | Strategy/Analytics | CannibalizationReport |
| 20 | `conversion-optimization` | V1 limited/V2 full | Content | CTAPatch or recommendation |
| 21 | `fact-checking` | V1/P2 | Audit | FactCheckReport |
| 22 | `brand-compliance` | V1/P2 | Audit | BrandAudit |
| 23 | `content-originality` | V1/P2 | Audit | OriginalityReport |
| 24 | `technical-seo-audit` | V1/P2-P3 | Audit | TechnicalAudit |
| 25 | `html-validation` | V1/P2-P3 | Audit | HTMLValidation |
| 26 | `universal-audit` | V1/P2 | Audit | Audit verdict PASS/REPAIR/BLOCKED |
| 27 | `wordpress-publisher` | V1/P3 | Publishing | PublishResult |
| 28 | `backup-and-rollback` | V1/P3 | Publishing | Backup, RollbackResult |
| 29 | `task-prioritization` | V1 basic/V3 full | Master | PrioritizedQueue |
| 30 | `workflow-orchestration` | V1/P0 | Master | JobState, artifact references |
| 31 | `performance-monitoring` | V2/V3 | Analytics | PerformanceReport |
| 32 | `reporting` | V1 basic/V2 full | Analytics | report.md, JSON, later Excel |
| 33 | `cost-management` | V1/P0 | Master | BudgetLedger |
| 34 | `learning-feedback-loop` | V3 | Analytics | FeedbackProposal |
| 35 | `error-handling` | V1/P0 | Master | ErrorRecord, safe state |

## Usage
Implement deterministic tasks as code where possible; use LLM only for tasks requiring judgment. Shared contracts and gates in AGENTS.md and PROJECT_SPEC.md take precedence. These documents are a starting point and require verification in code.
