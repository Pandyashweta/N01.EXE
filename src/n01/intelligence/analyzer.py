"""Repository Intelligence Engine: scans any repository and produces repository_analysis.json."""

from __future__ import annotations

import json
import re
from pathlib import Path

from n01.config import N01Settings
from n01.models import RepositoryAnalysis, SourceModuleInfo

_EXPORT_RE = re.compile(
    r"(?:export\s+(?:async\s+)?(?:function|const|class|type|interface|enum)\s+([A-Za-z0-9_]+)"
    r"|^(?:def|class)\s+([A-Za-z0-9_]+)"
    r"|^func\s+(?:\([^)]+\)\s+)?([A-Z][A-Za-z0-9_]+))",
    flags=re.MULTILINE,
)
_CODE_EXTS = {".ts", ".tsx", ".js", ".jsx", ".py", ".go", ".rs", ".java", ".rb", ".cs"}
_IGNORE_DIRS = {"node_modules", ".git", "dist", "build", "__pycache__", ".venv", "venv", "target", ".next"}


class RepositoryAnalyzer:
    """Analyzes repository structure, exports, tests, patterns, and dependencies."""

    def __init__(self, settings: N01Settings) -> None:
        self.settings = settings
        self.repo_dir = settings.repo_dir

    def analyze(self, commit_hash: str) -> RepositoryAnalysis:
        pkg_json_path = self.repo_dir / "package.json"
        pkg_data = json.loads(pkg_json_path.read_text(encoding="utf-8")) if pkg_json_path.exists() else {}

        packages_dir = self.repo_dir / "packages"
        workspace_packages: list[str] = []
        if packages_dir.exists():
            workspace_packages = sorted(p.name for p in packages_dir.iterdir() if p.is_dir())
        else:
            workspace_packages = sorted(
                p.name for p in self.repo_dir.iterdir()
                if p.is_dir() and p.name not in _IGNORE_DIRS and not p.name.startswith(".")
            )[:20]

        code_files: list[Path] = []
        for p in self.repo_dir.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in _CODE_EXTS:
                continue
            if any(part in _IGNORE_DIRS for part in p.parts):
                continue
            code_files.append(p)

        test_files = [
            p for p in code_files
            if ".test." in p.name or ".spec." in p.name or p.name.startswith("test_") or "__tests__" in p.parts or "tests" in p.parts or "test" in p.parts
        ]
        src_files = [p for p in code_files if p not in test_files]

        key_modules: list[SourceModuleInfo] = []
        all_exports: set[str] = set()

        for sf in sorted(src_files)[:250]:
            try:
                text = sf.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            raw_matches = _EXPORT_RE.findall(text)
            exports = [next(g for g in m if g) for m in raw_matches if any(m)]
            all_exports.update(exports)
            rel = sf.relative_to(self.repo_dir).as_posix()
            if exports or len(text.splitlines()) >= 25:
                key_modules.append(
                    SourceModuleInfo(
                        path=rel,
                        exports=sorted(set(exports))[:25],
                        line_count=len(text.splitlines()),
                        category=sf.suffix.lstrip("."),
                    )
                )

        patterns: list[str] = []
        if pkg_json_path.exists():
            patterns.append("Node.js / TypeScript project (package.json)")
        if (self.repo_dir / "pnpm-workspace.yaml").exists() or packages_dir.exists():
            patterns.append("Monorepo / multi-package layout")
        if (self.repo_dir / "pyproject.toml").exists() or (self.repo_dir / "requirements.txt").exists():
            patterns.append("Python package / module architecture")
        if (self.repo_dir / "go.mod").exists():
            patterns.append("Go module architecture (go.mod)")
        if (self.repo_dir / "Dockerfile").exists() or (self.repo_dir / "docker-compose.yml").exists():
            patterns.append("Containerized service configuration")
        if test_files:
            patterns.append(f"Automated test suite ({len(test_files)} test files detected)")
        if not patterns:
            patterns.append(f"Modular source layout ({len(src_files)} source files)")

        deps: dict[str, str] = {}
        for section in ("dependencies", "devDependencies"):
            for k, v in list((pkg_data.get(section) or {}).items())[:15]:
                deps[k] = str(v)

        pm = "pnpm" if (self.repo_dir / "pnpm-lock.yaml").exists() else ("npm" if pkg_json_path.exists() else "pip")
        runner = "vitest" if "vitest" in deps else ("jest" if "jest" in deps else ("pytest" if (self.repo_dir / "pyproject.toml").exists() else "default"))

        analysis = RepositoryAnalysis(
            repo_name=self.settings.repository.name,
            commit_hash=commit_hash,
            package_manager=pm,
            test_runner=runner,
            workspace_packages=workspace_packages,
            source_files_count=len(src_files),
            test_files_count=len(test_files),
            key_modules=key_modules[:60],
            public_exports=sorted(all_exports)[:150],
            architectural_patterns=patterns,
            dependencies=deps,
        )

        self.settings.analysis_dir.mkdir(parents=True, exist_ok=True)
        (self.settings.analysis_dir / "repository_analysis.json").write_text(
            analysis.model_dump_json(indent=2),
            encoding="utf-8",
        )
        return analysis
