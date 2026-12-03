"""Evaluation Engine: executes Harbor NOP and Oracle runs and collects verified metrics."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

from n01.config import N01Settings
from n01.env_check import find_executable
from n01.models import HarborValidationRun, TaskPackageStatus


class HarborEvaluationEngine:
    """Runs Harbor 0.25.x NOP and Oracle validations against packaged tasks."""

    def __init__(self, settings: N01Settings) -> None:
        self.settings = settings
        self.harbor_exe = find_executable(
            "harbor",
            [
                r"%APPDATA%\Python\Python313\Scripts\harbor.exe",
                r"%APPDATA%\Python\Python312\Scripts\harbor.exe",
            ],
        )

    def run_agent(self, task_dir: Path, agent: str, out_dir: Path) -> HarborValidationRun:
        task_id = task_dir.name
        if not self.harbor_exe:
            return HarborValidationRun(
                task_id=task_id,
                agent=agent,
                command="",
                exit_code=-1,
                error="harbor executable not found",
            )

        out_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            self.harbor_exe,
            "run",
            "-p",
            str(task_dir),
            "-a",
            agent,
            "-k",
            "1",
            "-o",
            str(out_dir),
            "--no-delete",
            "-y",
        ]
        cmd_str = " ".join(cmd)
        env = dict(os.environ)
        docker_dir = str(Path(r"C:\Users\Lenovo\AppData\Local\Programs\DockerDesktop\resources\bin"))
        scripts_dir = str(Path(self.harbor_exe).parent)
        env["PATH"] = f"{docker_dir};{scripts_dir};" + env.get("PATH", "")

        start = time.time()
        try:
            proc = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=int(self.settings.generation.verifier_timeout_sec + 300),
            )
            duration = round(time.time() - start, 2)
        except Exception as exc:
            return HarborValidationRun(
                task_id=task_id,
                agent=agent,
                command=cmd_str,
                exit_code=-1,
                duration_sec=round(time.time() - start, 2),
                error=str(exc),
            )

        reward = self._extract_reward(out_dir)
        expected = 0.0 if agent == "nop" else 1.0
        passed_exp = proc.returncode == 0 and reward is not None and abs(reward - expected) < 1e-6

        return HarborValidationRun(
            task_id=task_id,
            agent=agent,
            command=cmd_str,
            exit_code=proc.returncode,
            reward=reward,
            duration_sec=duration,
            stdout_tail=(proc.stdout or "")[-1500:],
            stderr_tail=(proc.stderr or "")[-1500:],
            job_dir=str(out_dir),
            passed_expectation=passed_exp,
            error="" if proc.returncode == 0 else f"Harbor exited with code {proc.returncode}",
        )

    def validate_task(self, task_dir: Path) -> TaskPackageStatus:
        task_id = task_dir.name
        nop_out = self.settings.reports_dir / "harbor" / task_id / "nop"
        oracle_out = self.settings.reports_dir / "harbor" / task_id / "oracle"

        nop_run = self.run_agent(task_dir, "nop", nop_out)
        oracle_run = self.run_agent(task_dir, "oracle", oracle_out)
        valid = nop_run.passed_expectation and oracle_run.passed_expectation

        return TaskPackageStatus(
            task_id=task_id,
            package_dir=str(task_dir),
            nop=nop_run,
            oracle=oracle_run,
            valid=valid,
        )

    @staticmethod
    def _extract_reward(out_dir: Path) -> float | None:
        # Check reward.txt files emitted by Harbor verifier
        for reward_file in sorted(out_dir.rglob("reward.txt")):
            try:
                return float(reward_file.read_text(encoding="utf-8").strip())
            except ValueError:
                continue

        # Fallback: inspect result.json files
        for res_file in sorted(out_dir.rglob("result.json")):
            try:
                data = json.loads(res_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    if "reward" in data and data["reward"] is not None:
                        return float(data["reward"])
                    vr = data.get("verifier_result") or {}
                    rewards = vr.get("rewards") or {}
                    if "reward" in rewards:
                        return float(rewards["reward"])
            except Exception:
                continue
        return None
