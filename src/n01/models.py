"""Shared Pydantic domain models for the N01 pipeline."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class ToolCheckResult(BaseModel):
    name: str
    available: bool
    version: str = ""
    path: str = ""
    details: str = ""


class EnvironmentReport(BaseModel):
    python_ok: bool
    git_ok: bool
    docker_ok: bool
    harbor_ok: bool
    node_ok: bool
    pnpm_ok: bool
    ollama_ok: bool
    model_ok: bool
    ram_total_gb: float = 0.0
    ram_free_gb: float = 0.0
    disk_free_gb: float = 0.0
    tools: list[ToolCheckResult] = Field(default_factory=list)
    ready: bool = False


class RepositoryBaseline(BaseModel):
    repo_name: str
    repo_url: str
    local_path: str
    commit_hash: str
    tag_or_ref: str
    clean: bool
    install_ok: bool
    build_ok: bool
    tests_ok: bool
    test_command: str
    test_summary: str = ""
    duration_sec: float = 0.0


class SourceModuleInfo(BaseModel):
    path: str
    exports: list[str] = Field(default_factory=list)
    line_count: int = 0
    category: str = "core"


class RepositoryAnalysis(BaseModel):
    repo_name: str
    commit_hash: str
    package_manager: str
    test_runner: str
    workspace_packages: list[str] = Field(default_factory=list)
    source_files_count: int = 0
    test_files_count: int = 0
    key_modules: list[SourceModuleInfo] = Field(default_factory=list)
    public_exports: list[str] = Field(default_factory=list)
    architectural_patterns: list[str] = Field(default_factory=list)
    dependencies: dict[str, str] = Field(default_factory=dict)


class FeatureOpportunity(BaseModel):
    id: str
    title: str
    category: str
    target_files: list[str]
    rationale: str
    feasibility_score: float = Field(ge=0.0, le=1.0)
    novelty_score: float = Field(ge=0.0, le=1.0)
    dependencies: list[str] = Field(default_factory=list)
    rejected_reason: str | None = None


class GeneratedTaskSpec(BaseModel):
    task_id: str
    opportunity_id: str
    title: str
    problem_statement: str
    requirements: list[str]
    expected_behavior: list[str]
    acceptance_criteria: list[str]
    edge_cases: list[str]
    technical_constraints: list[str]
    relevant_files: list[str]
    generated_by: str = "ollama"


class GeneratedTestSuite(BaseModel):
    task_id: str
    test_file_path: str
    test_code: str
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    baseline_failed: bool = False
    regression_passed: bool = False
    mutation_caught: bool = False


class GeneratedSolution(BaseModel):
    task_id: str
    modified_files: list[str]
    patch_diff: str
    feature_tests_passed: bool = False
    regression_tests_passed: bool = False
    build_passed: bool = False
    verified: bool = False


class HarborValidationRun(BaseModel):
    task_id: str
    agent: str  # "nop" or "oracle"
    command: str
    exit_code: int
    reward: float | None = None
    duration_sec: float = 0.0
    stdout_tail: str = ""
    stderr_tail: str = ""
    job_dir: str = ""
    passed_expectation: bool = False
    error: str = ""


class TaskPackageStatus(BaseModel):
    task_id: str
    package_dir: str
    nop: HarborValidationRun | None = None
    oracle: HarborValidationRun | None = None
    valid: bool = False


class PipelineReport(BaseModel):
    project: str = "N01"
    commit_hash: str
    model: str
    zero_cost_verified: bool = True
    tasks: list[TaskPackageStatus] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)
