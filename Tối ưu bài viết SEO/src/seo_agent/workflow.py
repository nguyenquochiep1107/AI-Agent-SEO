"""Phase 0/1 job lifecycle and artifact orchestration."""

from __future__ import annotations

import hashlib
import html
import json
import uuid
from pathlib import Path
from typing import Any

from .budget import BudgetLedger
from .audit import audit_candidate
from .content import build_candidate
from .config import Settings
from .excel import read_input, write_result_workbook
from .knowledge import DEFAULT_KNOWLEDGE_DIR, load_rule_pack
from .models import JobState, Provenance, to_jsonable
from .providers import (
    CodexWebAiOverviewProvider,
    CodexWebSerpProvider,
    FixtureAiOverviewProvider,
    FixtureContentFetcher,
    FixtureSerpProvider,
    LiveContentFetcher,
    LiveAiOverviewProvider,
    LiveSerpProvider,
)
from .reporting import render_optimization_report, render_report, report_summary
from .research import ResearchEngine
from .strategy import build_optimization_plan
from .storage import ArtifactStore, DuplicateJobError, JobStore


class WorkflowError(RuntimeError):
    pass


class WorkflowOrchestrator:
    def __init__(
        self,
        *,
        settings: Settings,
        output_root: str | Path,
        fixture: bool = False,
        knowledge_dir: str | Path | None = None,
        wp_env_file: str | Path | None = None,
        serp_credentials_file: str | Path | None = None,
        web_research_file: str | Path | None = None,
    ):
        self.settings = settings
        self.output_root = Path(output_root)
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.job_store = JobStore(self.output_root / "agent.sqlite3")
        self.artifacts = ArtifactStore(self.output_root, self.job_store)
        self.knowledge_dir = Path(knowledge_dir) if knowledge_dir else Path(__file__).resolve().parents[2] / Path(DEFAULT_KNOWLEDGE_DIR)
        self.wp_env_file = Path(wp_env_file) if wp_env_file else None
        self.serp_credentials_file = Path(serp_credentials_file) if serp_credentials_file else None
        self.web_research_file = Path(web_research_file) if web_research_file else None
        self.fixture = fixture or settings.provenance_mode == Provenance.FIXTURE
        if fixture:
            # An explicit CLI flag is authoritative: synthetic output can never
            # be labelled LIVE even when a caller passes a live config file.
            self.settings.provenance_mode = Provenance.FIXTURE
            self.settings.serp.provider = "fixture"

    def validate(self, input_path: str | Path, *, sheet: str | None = None, base_url: str | None = None) -> dict[str, Any]:
        report = read_input(input_path, sheet=sheet, base_url=base_url, locale=self.settings.locale, device=self.settings.device)
        payload = to_jsonable(report)
        path = self.output_root / "validation.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return payload

    def run_research(self, input_path: str | Path, *, sheet: str | None = None, base_url: str | None = None) -> dict[str, Any]:
        validation = read_input(input_path, sheet=sheet, base_url=base_url, locale=self.settings.locale, device=self.settings.device)
        self.output_root.mkdir(parents=True, exist_ok=True)
        (self.output_root / "validation.json").write_text(json.dumps(to_jsonable(validation), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        results: list[dict[str, Any]] = []
        for article in validation.articles:
            job_id = "job_" + uuid.uuid4().hex[:12]
            try:
                self.job_store.create_job(
                    job_id=job_id,
                    job_key=article.job_key or hashlib.sha256(article.url.encode()).hexdigest(),
                    input_data=article,
                    config_hash=hashlib.sha256(repr(self.settings).encode()).hexdigest(),
                )
            except DuplicateJobError as exc:
                results.append({"row_number": article.row_number, "status": "DUPLICATE_JOB", "provenance": self.settings.provenance_mode.value, "error": str(exc)})
                continue
            result = {"row_number": article.row_number, "job_id": job_id, "provenance": self.settings.provenance_mode.value}
            try:
                self.job_store.transition(job_id, JobState.QUEUED.value, JobState.VALIDATED.value)
                self.artifacts.put_json(job_id, "input.json", article)
                engine = self._engine()
                self.job_store.transition(job_id, JobState.VALIDATED.value, JobState.SNAPSHOTTED.value, note="Original snapshot will be written with research bundle")
                research = engine.run(job_id, article)
                self.artifacts.put_json(job_id, "original.json", research.original)
                self.artifacts.put_json(job_id, "serp.json", research.serp)
                self.artifacts.put_json(job_id, "ai_overview.json", research.ai_overview)
                self.artifacts.put_json(job_id, "competitors.json", research.competitors)
                self.artifacts.put_json(job_id, "evidence.json", research.evidence)
                self.artifacts.put_json(job_id, "intent.json", research.intent)
                self.job_store.transition(job_id, JobState.SNAPSHOTTED.value, JobState.RESEARCHED.value)
                self.artifacts.put_json(job_id, "gap.json", {"cells": research.gap_cells, "gaps": research.gaps})
                self.job_store.transition(job_id, JobState.RESEARCHED.value, JobState.GAP_READY.value)
                self.artifacts.put_json(job_id, "research.json", research)
                self.artifacts.put_json(job_id, "summary.json", report_summary(research))
                self.artifacts.put_text(job_id, "report.md", render_report(research))
                self.job_store.transition(job_id, JobState.GAP_READY.value, JobState.DRY_RUN_COMPLETE.value)
                result.update({"status": JobState.DRY_RUN_COMPLETE.value, "gap_count": len(research.gaps), "evidence_count": len(research.evidence)})
            except Exception as exc:  # noqa: BLE001 - workflow must record safe failure
                current = self.job_store.get(job_id)["state"]
                if current in {JobState.QUEUED.value, JobState.VALIDATED.value, JobState.SNAPSHOTTED.value, JobState.RESEARCHED.value, JobState.GAP_READY.value}:
                    try:
                        self.job_store.fail(job_id, str(exc))
                    except Exception:
                        pass
                result.update({"status": JobState.FAILED.value, "error": str(exc)})
            results.append(result)
        result_path = write_result_workbook(validation, results, self.output_root / "results.xlsx")
        summary = {
            "mode": "FIXTURE_DRY_RUN" if self.fixture else self.settings.mode,
            "provenance": self.settings.provenance_mode.value,
            "input": str(input_path),
            "source_sha256": validation.source_sha256,
            "rows_seen": validation.rows_seen,
            "valid_rows": validation.valid_rows,
            "issues": len(validation.issues),
            "results": results,
            "results_workbook": str(result_path),
            "network_used": False,
            "cms_writes": 0,
        }
        (self.output_root / "run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return summary

    def run_optimize(self, input_path: str | Path, *, sheet: str | None = None, base_url: str | None = None) -> dict[str, Any]:
        """Run Phase 1 plus Phase 2 candidate/audit in one dry-run workflow."""

        validation = read_input(input_path, sheet=sheet, base_url=base_url, locale=self.settings.locale, device=self.settings.device)
        (self.output_root / "validation.json").write_text(json.dumps(to_jsonable(validation), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        results: list[dict[str, Any]] = []
        rules = load_rule_pack(self.knowledge_dir)
        for article in validation.articles:
            job_id = "job_" + uuid.uuid4().hex[:12]
            try:
                self.job_store.create_job(
                    job_id=job_id,
                    job_key=article.job_key or hashlib.sha256(article.url.encode()).hexdigest(),
                    input_data=article,
                    config_hash=hashlib.sha256(repr(self.settings).encode()).hexdigest(),
                )
            except DuplicateJobError as exc:
                results.append({"row_number": article.row_number, "status": "DUPLICATE_JOB", "provenance": self.settings.provenance_mode.value, "error": str(exc)})
                continue
            result = {"row_number": article.row_number, "job_id": job_id, "provenance": self.settings.provenance_mode.value}
            try:
                self.job_store.transition(job_id, JobState.QUEUED.value, JobState.VALIDATED.value)
                self.artifacts.put_json(job_id, "input.json", article)
                self.job_store.transition(job_id, JobState.VALIDATED.value, JobState.SNAPSHOTTED.value)
                research = self._engine().run(job_id, article)
                for name, value in (("original.json", research.original), ("serp.json", research.serp), ("ai_overview.json", research.ai_overview), ("competitors.json", research.competitors), ("evidence.json", research.evidence), ("intent.json", research.intent)):
                    self.artifacts.put_json(job_id, name, value)
                self.job_store.transition(job_id, JobState.SNAPSHOTTED.value, JobState.RESEARCHED.value)
                self.artifacts.put_json(job_id, "gap.json", {"cells": research.gap_cells, "gaps": research.gaps})
                self.job_store.transition(job_id, JobState.RESEARCHED.value, JobState.GAP_READY.value)

                self.artifacts.put_json(job_id, "knowledge.json", rules)
                plan = build_optimization_plan(research, rules)
                self.artifacts.put_json(job_id, "plan.json", plan)
                self.job_store.transition(job_id, JobState.GAP_READY.value, JobState.PLAN_READY.value)

                candidate = build_candidate(research.original, plan, rules)
                self.artifacts.put_json(job_id, "candidate.json", candidate)
                self.artifacts.put_text(job_id, "diff.txt", candidate.diff)
                self.artifacts.put_text(job_id, "diff.html", "<pre>" + html.escape(candidate.diff) + "</pre>\n")
                self.job_store.transition(job_id, JobState.PLAN_READY.value, JobState.CANDIDATE_READY.value)

                audit = audit_candidate(research, plan, candidate, rules)
                self.artifacts.put_json(job_id, "audit.json", audit)
                self.artifacts.put_json(job_id, "research.json", research)
                self.artifacts.put_json(job_id, "summary.json", {**report_summary(research), "plan_status": plan.status, "candidate_changes": len(candidate.changes), "audit_score": audit.total_score, "audit_verdict": audit.verdict})
                self.artifacts.put_text(job_id, "report.md", render_optimization_report(research, plan, candidate, audit))
                if audit.verdict == "PASS":
                    self.job_store.transition(job_id, JobState.CANDIDATE_READY.value, JobState.AUDIT_PASSED.value)
                    self.job_store.transition(job_id, JobState.AUDIT_PASSED.value, JobState.DRY_RUN_COMPLETE.value)
                    result.update({"status": JobState.DRY_RUN_COMPLETE.value, "audit_score": audit.total_score, "audit_verdict": audit.verdict, "candidate_changes": len(candidate.changes), "gap_count": len(research.gaps), "knowledge_status": rules.status})
                else:
                    self.job_store.transition(job_id, JobState.CANDIDATE_READY.value, JobState.NEEDS_REVIEW.value, note=audit.verdict)
                    result.update({"status": JobState.NEEDS_REVIEW.value, "audit_score": audit.total_score, "audit_verdict": audit.verdict, "candidate_changes": len(candidate.changes), "gap_count": len(research.gaps), "knowledge_status": rules.status})
            except Exception as exc:  # noqa: BLE001 - record safe workflow failure
                current = self.job_store.get(job_id)["state"]
                if current in {JobState.QUEUED.value, JobState.VALIDATED.value, JobState.SNAPSHOTTED.value, JobState.RESEARCHED.value, JobState.GAP_READY.value, JobState.PLAN_READY.value, JobState.CANDIDATE_READY.value, JobState.AUDIT_PASSED.value}:
                    try:
                        self.job_store.fail(job_id, str(exc))
                    except Exception:
                        pass
                result.update({"status": JobState.FAILED.value, "error": str(exc)})
            results.append(result)
        result_path = write_result_workbook(validation, results, self.output_root / "results.xlsx")
        summary = {
            "phase": "2",
            "mode": "FIXTURE_DRY_RUN" if self.fixture else self.settings.mode,
            "provenance": self.settings.provenance_mode.value,
            "input": str(input_path),
            "source_sha256": validation.source_sha256,
            "rows_seen": validation.rows_seen,
            "valid_rows": validation.valid_rows,
            "issues": len(validation.issues),
            "results": results,
            "results_workbook": str(result_path),
            "network_used": False,
            "cms_writes": 0,
            "knowledge_dir": str(self.knowledge_dir),
            "knowledge_status": rules.status,
        }
        (self.output_root / "run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return summary

    def _engine(self) -> ResearchEngine:
        if self.fixture:
            content = FixtureContentFetcher()
            serp = FixtureSerpProvider()
            aio = FixtureAiOverviewProvider()
        else:
            content = LiveContentFetcher(wp_env_file=self.wp_env_file)
            if self.settings.serp.provider.casefold() == "codex_web":
                if self.web_research_file is None:
                    raise WorkflowError("SERP provider codex_web cần --web-research-file")
                serp = CodexWebSerpProvider(self.web_research_file, max_results=self.settings.serp.organic_limit)
                aio = CodexWebAiOverviewProvider(self.web_research_file)
            else:
                serp = LiveSerpProvider(
                    self.settings.serp.provider,
                    credentials_file=self.serp_credentials_file,
                    allow_paid_calls=self.settings.budget.allow_paid_calls,
                    max_results=self.settings.serp.organic_limit,
                )
                aio = LiveAiOverviewProvider()
        budget = BudgetLedger(
            max_cost_usd=self.settings.budget.max_cost_per_job_usd,
            max_requests=min(self.settings.budget.max_requests_per_job, self.settings.serp.max_requests_per_job),
        )
        return ResearchEngine(settings=self.settings, content_fetcher=content, serp_provider=serp, aio_provider=aio, budget=budget)

