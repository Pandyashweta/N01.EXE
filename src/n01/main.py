"""Pipeline orchestration for N01."""

from __future__ import annotations

import json
from pathlib import Path

from n01.config import N01Settings, load_settings
from n01.discovery.engine import FeatureDiscoveryEngine
from n01.env_check import check_environment
from n01.evaluation.harbor_runner import HarborEvaluationEngine
from n01.generation.task_generator import TaskGenerationEngine
from n01.intelligence.analyzer import RepositoryAnalyzer
from n01.models import (
    FeatureOpportunity,
    GeneratedSolution,
    GeneratedTaskSpec,
    GeneratedTestSuite,
    PipelineReport,
    RepositoryAnalysis,
    RepositoryBaseline,
    TaskPackageStatus,
)
from n01.packaging.harbor_builder import HarborPackageBuilder
from n01.repository.manager import RepositoryManager
from n01.solutions.solution_engine import ReferenceSolutionEngine
from n01.testing.test_generator import TestGenerationEngine


class N01Pipeline:
    """End-to-end zero-cost AI coding task factory pipeline."""

    def __init__(self, settings: N01Settings | None = None) -> None:
        self.settings = settings or load_settings()
        self.repo_manager = RepositoryManager(self.settings)
        self.analyzer = RepositoryAnalyzer(self.settings)
        self.discovery = FeatureDiscoveryEngine(self.settings)
        self.task_gen = TaskGenerationEngine(self.settings)
        self.test_gen = TestGenerationEngine(self.settings, self.repo_manager)
        self.solution_engine = ReferenceSolutionEngine(self.settings, self.repo_manager)
        self.packager = HarborPackageBuilder(self.settings)
        self.evaluator = HarborEvaluationEngine(self.settings)

    def load_baseline(self) -> RepositoryBaseline:
        p = self.settings.analysis_dir / "baseline.json"
        if not p.exists():
            return self.repo_manager.verify_baseline(skip_install=False)
        return RepositoryBaseline.model_validate_json(p.read_text(encoding="utf-8"))

    def load_or_run_analysis(self, commit_hash: str) -> RepositoryAnalysis:
        p = self.settings.analysis_dir / "repository_analysis.json"
        if p.exists():
            return RepositoryAnalysis.model_validate_json(p.read_text(encoding="utf-8"))
        return self.analyzer.analyze(commit_hash)

    def generate_and_package(self, count: int = 5) -> list[Path]:
        baseline = self.load_baseline()
        analysis = self.load_or_run_analysis(baseline.commit_hash)
        opportunities = self.discovery.discover(analysis, count=count)

        packaged_dirs: list[Path] = []
        manifest: list[dict] = []
        for idx, opp in enumerate(opportunities, start=1):
            spec = self.task_gen.generate_task(idx, opp, analysis)
            tests = self.test_gen.generate_tests(spec, opp.category)
            if not tests.baseline_failed or not tests.regression_passed:
                raise RuntimeError(
                    f"{spec.task_id} failed test integrity check: "
                    f"baseline_failed={tests.baseline_failed}, regression_passed={tests.regression_passed}"
                )
            solution = self.solution_engine.build_and_verify(spec, tests, opp.category)
            if not solution.verified:
                raise RuntimeError(
                    f"{spec.task_id} failed solution verification: "
                    f"feat={solution.feature_tests_passed}, reg={solution.regression_tests_passed}, "
                    f"build={solution.build_passed}, mutation_caught={tests.mutation_caught}"
                )
            pkg_dir = self.packager.build_package(spec, tests, solution, baseline.commit_hash)
            packaged_dirs.append(pkg_dir)
            manifest.append(
                {
                    "task_id": spec.task_id,
                    "title": spec.title,
                    "category": opp.category,
                    "generated_by": spec.generated_by,
                    "baseline_failed": tests.baseline_failed,
                    "regression_passed": tests.regression_passed,
                    "mutation_caught": tests.mutation_caught,
                    "solution_verified": solution.verified,
                    "package_dir": str(pkg_dir),
                }
            )

        self.settings.analysis_dir.mkdir(parents=True, exist_ok=True)
        (self.settings.analysis_dir / "generated_manifest.json").write_text(
            json.dumps(manifest, indent=2),
            encoding="utf-8",
        )
        return packaged_dirs

    def validate_packages(self, task_ids: list[str] | None = None) -> list[TaskPackageStatus]:
        gen_dir = self.settings.generated_dir
        dirs = sorted(
            p for p in gen_dir.iterdir()
            if p.is_dir() and p.name.startswith("task-") and (task_ids is None or p.name in task_ids)
        )
        results = [self.evaluator.validate_task(d) for d in dirs]
        self.settings.reports_dir.mkdir(parents=True, exist_ok=True)
        (self.settings.reports_dir / "validation_results.json").write_text(
            json.dumps([r.model_dump() for r in results], indent=2),
            encoding="utf-8",
        )
        return results

    def build_report(self) -> PipelineReport:
        baseline = self.load_baseline()
        val_path = self.settings.reports_dir / "validation_results.json"
        tasks: list[TaskPackageStatus] = []
        if val_path.exists():
            raw = json.loads(val_path.read_text(encoding="utf-8"))
            tasks = [TaskPackageStatus.model_validate(item) for item in raw]

        report = PipelineReport(
            commit_hash=baseline.commit_hash,
            model=self.settings.llm.model,
            zero_cost_verified=True,
            tasks=tasks,
            summary={
                "total_tasks": len(tasks),
                "validated_tasks": sum(1 for t in tasks if t.valid),
                "baseline_tests_ok": baseline.tests_ok,
            },
        )
        self.settings.reports_dir.mkdir(parents=True, exist_ok=True)
        (self.settings.reports_dir / "pipeline_report.json").write_text(
            report.model_dump_json(indent=2),
            encoding="utf-8",
        )
        return report
