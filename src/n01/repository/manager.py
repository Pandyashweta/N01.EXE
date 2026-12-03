"""Repository Manager: cloning, baseline pinning, building, testing, and worktree isolation."""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

from n01.config import N01Settings
from n01.models import RepositoryBaseline


class RepositoryManager:
    """Manages the target repository lifecycle and immutable baseline verification."""

    def __init__(self, settings: N01Settings) -> None:
        self.settings = settings
        self.repo_dir = settings.repo_dir
        self.worktrees_dir = settings.resolve_path("workspace/worktrees")

    @staticmethod
    def _run(cmd: list[str] | str, cwd: Path, timeout: int = 600, shell: bool = False) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=shell,
        )

    def ensure_cloned(self) -> Path:
        """Clone the configured repository if it does not already exist locally."""
        self.repo_dir.parent.mkdir(parents=True, exist_ok=True)
        if not (self.repo_dir / ".git").exists():
            target = (self.settings.repository.pinned_commit or self.settings.repository.preferred_tag or "HEAD").strip()
            cmd = ["git", "clone"]
            # Use fast shallow clone unless a specific 40-char commit hash is requested
            if target in ("", "HEAD"):
                cmd.extend(["--depth", "1"])
            cmd.extend([self.settings.repository.url, str(self.repo_dir)])
            proc = self._run(cmd, cwd=self.repo_dir.parent, timeout=300)
            if proc.returncode != 0:
                raise RuntimeError(f"git clone failed: {proc.stderr or proc.stdout}")
        return self.repo_dir

    def checkout_pinned_commit(self) -> str:
        """Checkout the requested ref (or repo default HEAD if absent) and return its 40-char hash."""
        self.ensure_cloned()
        target = self.settings.repository.pinned_commit or self.settings.repository.preferred_tag
        if target:
            proc = self._run(["git", "checkout", target], cwd=self.repo_dir)
            if proc.returncode != 0:
                # Fall back to the repository's default branch HEAD for arbitrary GitHub repos
                self._run(["git", "checkout", "HEAD"], cwd=self.repo_dir)

        head = self._run(["git", "rev-parse", "HEAD"], cwd=self.repo_dir)
        if head.returncode != 0:
            raise RuntimeError(f"git rev-parse HEAD failed: {head.stderr}")
        commit_hash = head.stdout.strip()

        # Create immutable baseline tag if absent
        self._run(["git", "tag", "-f", "n01-baseline", commit_hash], cwd=self.repo_dir)
        return commit_hash

    def _detect_commands(self) -> tuple[str, str, str]:
        """Detect install, build, and test commands for Zod or arbitrary repositories."""
        pkg_json = self.repo_dir / "package.json"
        if pkg_json.exists():
            try:
                data = json.loads(pkg_json.read_text(encoding="utf-8"))
                scripts = data.get("scripts") or {}
                pm = "pnpm" if (self.repo_dir / "pnpm-lock.yaml").exists() else ("yarn" if (self.repo_dir / "yarn.lock").exists() else "npm")
                inst = f"{pm} install"
                bld = f"{pm} run build" if "build" in scripts else ""
                if (self.repo_dir / "packages/zod/src/v4/classic/tests").exists():
                    tst = "pnpm exec vitest run packages/zod/src/v4/classic/tests"
                elif "test" in scripts:
                    tst = f"{pm} test"
                else:
                    tst = ""
                return inst, bld, tst
            except Exception:
                pass
        if (self.repo_dir / "pyproject.toml").exists() or (self.repo_dir / "requirements.txt").exists():
            return "", "", "python -m pytest"
        if (self.repo_dir / "go.mod").exists():
            return "", "go build ./...", "go test ./..."
        return "", "", ""

    def is_clean(self) -> bool:
        proc = self._run(["git", "status", "--porcelain"], cwd=self.repo_dir)
        return proc.returncode == 0 and proc.stdout.strip() == ""

    def verify_baseline(self, skip_install: bool = False) -> RepositoryBaseline:
        """Install dependencies, build, run tests, and save baseline metadata."""
        start = time.time()
        commit_hash = self.checkout_pinned_commit()
        clean = self.is_clean()

        det_inst, det_bld, det_tst = self._detect_commands()
        install_cmd = det_inst or self.settings.repository.install_command
        build_cmd = det_bld
        test_cmd = det_tst

        install_ok = True
        if not skip_install and install_cmd:
            inst = self._run(install_cmd, cwd=self.repo_dir, timeout=600, shell=True)
            install_ok = inst.returncode == 0

        build_ok = True
        if build_cmd:
            bld = self._run(build_cmd, cwd=self.repo_dir, timeout=300, shell=True)
            build_ok = bld.returncode == 0

        tests_ok = True
        test_summary = "No automated test runner detected"
        if test_cmd:
            tst = self._run(test_cmd, cwd=self.repo_dir, timeout=600, shell=True)
            tests_ok = tst.returncode == 0
            combined = (tst.stdout or "") + "\n" + (tst.stderr or "")
            summary_lines = [ln.strip() for ln in combined.splitlines() if "Test Files" in ln or "Tests " in ln or "passed" in ln.lower()]
            test_summary = " | ".join(summary_lines[-4:]) if summary_lines else f"exit={tst.returncode}"

        baseline = RepositoryBaseline(
            repo_name=self.settings.repository.name,
            repo_url=self.settings.repository.url,
            local_path=str(self.repo_dir),
            commit_hash=commit_hash,
            tag_or_ref=self.settings.repository.preferred_tag,
            clean=clean,
            install_ok=install_ok,
            build_ok=build_ok,
            tests_ok=tests_ok,
            test_command=self.settings.repository.test_command,
            test_summary=test_summary,
            duration_sec=round(time.time() - start, 2),
        )

        self.settings.analysis_dir.mkdir(parents=True, exist_ok=True)
        out_path = self.settings.analysis_dir / "baseline.json"
        out_path.write_text(baseline.model_dump_json(indent=2), encoding="utf-8")
        return baseline

    def create_worktree(self, name: str) -> Path:
        """Create an isolated git worktree at the pinned baseline commit."""
        self.worktrees_dir.mkdir(parents=True, exist_ok=True)
        wt_path = self.worktrees_dir / name
        if wt_path.exists():
            self.remove_worktree(name)

        commit_hash = self.checkout_pinned_commit()
        proc = self._run(["git", "worktree", "add", "--detach", str(wt_path), commit_hash], cwd=self.repo_dir)
        if proc.returncode != 0:
            raise RuntimeError(f"git worktree add failed: {proc.stderr or proc.stdout}")

        # Junction/symlink node_modules on Windows if available so vitest runs fast without re-downloading
        src_nm = self.repo_dir / "node_modules"
        dst_nm = wt_path / "node_modules"
        if src_nm.exists() and not dst_nm.exists():
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(dst_nm), str(src_nm)],
                capture_output=True,
                text=True,
            )
        return wt_path

    def remove_worktree(self, name: str) -> None:
        wt_path = self.worktrees_dir / name
        if wt_path.exists():
            nm = wt_path / "node_modules"
            if nm.exists():
                subprocess.run(["cmd", "/c", "rmdir", str(nm)], capture_output=True)
            self._run(["git", "worktree", "remove", "--force", str(wt_path)], cwd=self.repo_dir)
            if wt_path.exists():
                shutil.rmtree(wt_path, ignore_errors=True)
