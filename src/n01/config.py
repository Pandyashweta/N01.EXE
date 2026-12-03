"""Configuration management for N01 with strict zero-cost policy enforcement."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator


class ProjectConfig(BaseModel):
    name: str = "N01"
    version: str = "0.1.0"
    zero_cost_policy: bool = True

    @field_validator("zero_cost_policy")
    @classmethod
    def must_be_zero_cost(cls, v: bool) -> bool:
        if not v:
            raise ValueError("N01 enforces a strict zero-cost policy; zero_cost_policy must be True.")
        return v


class RepositoryConfig(BaseModel):
    name: str = "zod"
    url: str = "https://github.com/colinhacks/zod.git"
    language: str = "typescript"
    package_manager: str = "pnpm"
    test_runner: str = "vitest"
    install_command: str = "pnpm install"
    build_command: str = "pnpm build"
    test_command: str = "pnpm test"
    preferred_tag: str = "v4.5.4"
    pinned_commit: str = "e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653"
    local_path: str = "workspace/repositories/zod"


class LLMConfig(BaseModel):
    provider: str = "ollama"
    base_url: str = "http://localhost:11434"
    model: str = "qwen2.5-coder:3b"
    num_ctx: int = 4096
    temperature: float = 0.2
    max_tokens: int = 2048
    timeout_sec: int = 180
    max_retries: int = 2
    sequential_only: bool = True
    deterministic_fallback: bool = True

    @field_validator("provider")
    @classmethod
    def enforce_local_provider(cls, v: str) -> str:
        if v.lower() != "ollama":
            raise ValueError(f"Zero-cost policy violation: provider '{v}' is not allowed. Only 'ollama' is permitted.")
        return "ollama"

    @field_validator("base_url")
    @classmethod
    def enforce_local_url(cls, v: str) -> str:
        lower = v.lower()
        if not (lower.startswith("http://localhost") or lower.startswith("http://127.0.0.1")):
            raise ValueError(f"Zero-cost policy violation: remote LLM endpoint '{v}' is prohibited.")
        return v.rstrip("/")


class GenerationConfig(BaseModel):
    target_task_count: int = 5
    harbor_schema_version: str = "1.4"
    verifier_timeout_sec: float = 900.0
    agent_timeout_sec: float = 900.0
    environment_build_timeout_sec: float = 600.0


class PathsConfig(BaseModel):
    workspace_dir: str = "workspace"
    analysis_dir: str = "workspace/analysis"
    generated_dir: str = "generated"
    reports_dir: str = "reports"


class N01Settings(BaseModel):
    root_dir: Path = Field(default_factory=lambda: Path.cwd())
    project: ProjectConfig = Field(default_factory=ProjectConfig)
    repository: RepositoryConfig = Field(default_factory=RepositoryConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    generation: GenerationConfig = Field(default_factory=GenerationConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)

    def resolve_path(self, rel_or_abs: str | Path) -> Path:
        p = Path(rel_or_abs)
        return p if p.is_absolute() else (self.root_dir / p).resolve()

    @property
    def repo_dir(self) -> Path:
        return self.resolve_path(self.repository.local_path)

    @property
    def analysis_dir(self) -> Path:
        return self.resolve_path(self.paths.analysis_dir)

    @property
    def generated_dir(self) -> Path:
        return self.resolve_path(self.paths.generated_dir)

    @property
    def reports_dir(self) -> Path:
        return self.resolve_path(self.paths.reports_dir)

    def for_workspace(
        self,
        workspace_root: Path,
        repo_url: str | None = None,
        pinned_commit: str | None = None,
        repo_name: str | None = None,
    ) -> "N01Settings":
        """Create an isolated N01Settings instance scoped to a user/job workspace."""
        repo_cfg = self.repository.model_copy(
            update={
                "url": repo_url or self.repository.url,
                "pinned_commit": pinned_commit or self.repository.pinned_commit,
                "name": repo_name or self.repository.name,
                "local_path": str(workspace_root / "repo"),
            }
        )
        paths_cfg = PathsConfig(
            workspace_dir=str(workspace_root),
            analysis_dir=str(workspace_root / "analysis"),
            generated_dir=str(workspace_root / "generated"),
            reports_dir=str(workspace_root / "reports"),
        )
        return self.model_copy(
            update={
                "root_dir": workspace_root,
                "repository": repo_cfg,
                "paths": paths_cfg,
            }
        )


def find_project_root(start: Path | None = None) -> Path:
    """Locate the N01 project root containing config/settings.yaml or pyproject.toml."""
    current = (start or Path.cwd()).resolve()
    for candidate in [current, *current.parents]:
        if (candidate / "config" / "settings.yaml").exists() or (candidate / "pyproject.toml").exists():
            return candidate
    return current


def load_settings(config_path: str | Path | None = None) -> N01Settings:
    """Load N01Settings from YAML and local environment overrides."""
    root = find_project_root()
    cfg_file = Path(config_path) if config_path else (root / "config" / "settings.yaml")

    raw: dict[str, Any] = {}
    if cfg_file.exists():
        with cfg_file.open("r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}

    raw["root_dir"] = root
    settings = N01Settings.model_validate(raw)

    # Apply safe local-only environment overrides
    if env_url := os.getenv("N01_OLLAMA_BASE_URL"):
        settings.llm = settings.llm.model_copy(update={"base_url": env_url})
        settings.llm = LLMConfig.model_validate(settings.llm.model_dump())
    if env_model := os.getenv("N01_OLLAMA_MODEL"):
        settings.llm = settings.llm.model_copy(update={"model": env_model})
    if env_ctx := os.getenv("N01_OLLAMA_NUM_CTX"):
        settings.llm = settings.llm.model_copy(update={"num_ctx": int(env_ctx)})
    if env_timeout := os.getenv("N01_OLLAMA_TIMEOUT_SEC"):
        settings.llm = settings.llm.model_copy(update={"timeout_sec": int(env_timeout)})

    return settings
