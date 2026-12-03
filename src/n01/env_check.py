"""Environment verification for N01."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from n01.config import N01Settings
from n01.llm.ollama_client import OllamaClient
from n01.models import EnvironmentReport, ToolCheckResult


def find_executable(name: str, extra_paths: list[str] | None = None) -> str | None:
    """Locate an executable on PATH or in known Windows install locations."""
    found = shutil.which(name)
    if found:
        return found
    for candidate in extra_paths or []:
        p = Path(os.path.expandvars(candidate))
        if p.exists():
            return str(p)
    return None


def _run_version(cmd: list[str]) -> tuple[bool, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        out = (proc.stdout or proc.stderr or "").strip().splitlines()
        return proc.returncode == 0, (out[0] if out else "")
    except Exception as exc:
        return False, str(exc)


def check_environment(settings: N01Settings) -> EnvironmentReport:
    """Verify all required local tools, Ollama model, RAM, and disk space."""
    tools: list[ToolCheckResult] = []

    py_ok = sys.version_info >= (3, 12)
    tools.append(
        ToolCheckResult(
            name="python",
            available=py_ok,
            version=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            path=sys.executable,
        )
    )

    git_path = find_executable("git")
    git_ok, git_ver = _run_version([git_path, "--version"]) if git_path else (False, "not found")
    tools.append(ToolCheckResult(name="git", available=git_ok, version=git_ver, path=git_path or ""))

    docker_path = find_executable(
        "docker",
        [
            r"%ProgramFiles%\Docker\Docker\resources\bin\docker.exe",
            r"%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin\docker.exe",
        ],
    )
    docker_ok, docker_ver = _run_version([docker_path, "info", "--format", "{{.ServerVersion}}"]) if docker_path else (False, "not found")
    tools.append(ToolCheckResult(name="docker", available=docker_ok, version=docker_ver, path=docker_path or ""))

    harbor_path = find_executable(
        "harbor",
        [
            r"%APPDATA%\Python\Python313\Scripts\harbor.exe",
            r"%APPDATA%\Python\Python312\Scripts\harbor.exe",
        ],
    )
    harbor_ok, harbor_ver = _run_version([harbor_path, "--version"]) if harbor_path else (False, "not found")
    tools.append(ToolCheckResult(name="harbor", available=harbor_ok, version=harbor_ver, path=harbor_path or ""))

    node_path = find_executable("node")
    node_ok, node_ver = _run_version([node_path, "--version"]) if node_path else (False, "not found")
    tools.append(ToolCheckResult(name="node", available=node_ok, version=node_ver, path=node_path or ""))

    pnpm_path = find_executable("pnpm")
    pnpm_ok, pnpm_ver = _run_version([pnpm_path, "--version"]) if pnpm_path else (False, "not found")
    tools.append(ToolCheckResult(name="pnpm", available=pnpm_ok, version=pnpm_ver, path=pnpm_path or ""))

    ollama_client = OllamaClient(settings.llm)
    ollama_ok = ollama_client.is_running()
    model_ok = ollama_client.is_model_available() if ollama_ok else False
    ollama_path = find_executable("ollama", [r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe"])
    tools.append(
        ToolCheckResult(
            name="ollama",
            available=ollama_ok,
            version=settings.llm.model if model_ok else "model missing",
            path=ollama_path or settings.llm.base_url,
            details=f"models={ollama_client.list_models()}" if ollama_ok else "daemon not reachable",
        )
    )

    disk_free_gb = round(shutil.disk_usage(settings.root_dir).free / (1024**3), 2)
    ram_total_gb = 0.0
    ram_free_gb = 0.0
    if os.name == "nt":
        try:
            ps = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "$o=Get-CimInstance Win32_OperatingSystem; Write-Output \"$($o.TotalVisibleMemorySize) $($o.FreePhysicalMemory)\"",
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )
            parts = ps.stdout.strip().split()
            if len(parts) == 2:
                ram_total_gb = round(int(parts[0]) / (1024**2), 2)
                ram_free_gb = round(int(parts[1]) / (1024**2), 2)
        except Exception:
            pass

    ready = all([py_ok, git_ok, docker_ok, harbor_ok, node_ok, pnpm_ok, ollama_ok, model_ok])
    return EnvironmentReport(
        python_ok=py_ok,
        git_ok=git_ok,
        docker_ok=docker_ok,
        harbor_ok=harbor_ok,
        node_ok=node_ok,
        pnpm_ok=pnpm_ok,
        ollama_ok=ollama_ok,
        model_ok=model_ok,
        ram_total_gb=ram_total_gb,
        ram_free_gb=ram_free_gb,
        disk_free_gb=disk_free_gb,
        tools=tools,
        ready=ready,
    )
