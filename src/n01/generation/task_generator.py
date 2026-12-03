"""Task Generation Engine: creates detailed, independent feature-development task specifications."""

from __future__ import annotations

import json
from typing import Any

from n01.config import N01Settings
from n01.llm.ollama_client import OllamaClient, OllamaError
from n01.models import FeatureOpportunity, GeneratedTaskSpec, RepositoryAnalysis

_SYSTEM_PROMPT = (
    "You are a senior TypeScript SDK architect writing clear, unambiguous feature specifications "
    "for Zod v4 (TypeScript, pnpm, Vitest). Output valid JSON only."
)


class TaskGenerationEngine:
    """Generates full task specifications from FeatureOpportunity items."""

    def __init__(self, settings: N01Settings, llm: OllamaClient | None = None) -> None:
        self.settings = settings
        self.llm = llm or OllamaClient(settings.llm)

    def generate_task(
        self,
        task_index: int,
        opportunity: FeatureOpportunity,
        analysis: RepositoryAnalysis,
    ) -> GeneratedTaskSpec:
        task_id = f"task-{task_index:02d}"
        spec: GeneratedTaskSpec | None = None

        if self.llm.is_running() and self.llm.is_model_available():
            try:
                spec = self._generate_via_ollama(task_id, opportunity, analysis)
            except (OllamaError, ValueError, KeyError):
                spec = None

        if spec is None:
            spec = self._deterministic_spec(task_id, opportunity)

        self.settings.analysis_dir.mkdir(parents=True, exist_ok=True)
        (self.settings.analysis_dir / f"{task_id}_spec.json").write_text(
            spec.model_dump_json(indent=2),
            encoding="utf-8",
        )
        return spec

    def _generate_via_ollama(
        self,
        task_id: str,
        opportunity: FeatureOpportunity,
        analysis: RepositoryAnalysis,
    ) -> GeneratedTaskSpec:
        prompt = (
            f"Target repository: {analysis.repo_name} (commit {analysis.commit_hash[:12]})\n"
            f"Feature ID: {opportunity.id}\n"
            f"Title: {opportunity.title}\n"
            f"Category: {opportunity.category}\n"
            f"Rationale: {opportunity.rationale}\n"
            f"Target files: {opportunity.target_files}\n\n"
            "Generate a complete engineering task specification as JSON with keys:\n"
            "- title (string)\n"
            "- problem_statement (string)\n"
            "- requirements (list of strings)\n"
            "- expected_behavior (list of strings)\n"
            "- acceptance_criteria (list of strings)\n"
            "- edge_cases (list of strings)\n"
            "- technical_constraints (list of strings)\n"
            "- relevant_files (list of strings)\n"
        )
        data: dict[str, Any] = self.llm.generate_json(prompt=prompt, system=_SYSTEM_PROMPT)
        return GeneratedTaskSpec(
            task_id=task_id,
            opportunity_id=opportunity.id,
            title=str(data.get("title") or opportunity.title),
            problem_statement=str(data.get("problem_statement") or opportunity.rationale),
            requirements=[str(x) for x in (data.get("requirements") or [opportunity.rationale])],
            expected_behavior=[str(x) for x in (data.get("expected_behavior") or ["Feature behaves deterministically."])],
            acceptance_criteria=[str(x) for x in (data.get("acceptance_criteria") or ["All Vitest tests pass."])],
            edge_cases=[str(x) for x in (data.get("edge_cases") or ["Handles null, undefined, and empty inputs."])],
            technical_constraints=[str(x) for x in (data.get("technical_constraints") or ["Zero external runtime dependencies."])],
            relevant_files=[str(x) for x in (data.get("relevant_files") or opportunity.target_files)],
            generated_by=f"ollama:{self.settings.llm.model}",
        )

    @staticmethod
    def _deterministic_spec(task_id: str, opportunity: FeatureOpportunity) -> GeneratedTaskSpec:
        return GeneratedTaskSpec(
            task_id=task_id,
            opportunity_id=opportunity.id,
            title=opportunity.title,
            problem_statement=opportunity.rationale,
            requirements=[
                f"Implement {opportunity.title} exported from the public Zod classic API (`packages/zod/src/v4/classic/external.ts`).",
                "Ensure full TypeScript type safety and compatibility with `pnpm build`.",
                "Do not break any existing Zod v4 or v3 functionality.",
            ],
            expected_behavior=[
                "Exposed helper is importable both via `z.<helper>` and named import from `zod`.",
                "Handles valid, invalid, and nested inputs deterministically without mutating caller objects.",
            ],
            acceptance_criteria=[
                "All newly added Vitest feature tests pass.",
                "Existing Zod regression test suite passes.",
                "TypeScript compilation and `pnpm build` succeed cleanly.",
            ],
            edge_cases=[
                "Empty objects or empty arrays.",
                "Null, undefined, and primitive inputs.",
                "Deeply nested structures and optional fields.",
            ],
            technical_constraints=[
                "TypeScript strict mode compatible.",
                "No new third-party runtime dependencies.",
                "No network calls during tests.",
            ],
            relevant_files=opportunity.target_files,
            generated_by="deterministic-fallback",
        )
