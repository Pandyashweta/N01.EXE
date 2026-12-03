"""Harbor Package Builder: emits Harbor 0.25.x compatible task-XX packages."""

from __future__ import annotations

import json
from pathlib import Path

from n01.config import N01Settings
from n01.models import GeneratedSolution, GeneratedTaskSpec, GeneratedTestSuite


class HarborPackageBuilder:
    """Packages generated tasks, tests, and reference solutions for Harbor 0.25.x."""

    def __init__(self, settings: N01Settings) -> None:
        self.settings = settings

    def build_package(
        self,
        spec: GeneratedTaskSpec,
        test_suite: GeneratedTestSuite,
        solution: GeneratedSolution,
        commit_hash: str,
    ) -> Path:
        task_dir = self.settings.generated_dir / spec.task_id
        env_dir = task_dir / "environment"
        sol_dir = task_dir / "solution"
        tests_dir = task_dir / "tests"

        for d in (task_dir, env_dir, sol_dir, tests_dir):
            d.mkdir(parents=True, exist_ok=True)

        # 1. instruction.md
        instruction_md = self._render_instruction(spec)
        (task_dir / "instruction.md").write_text(instruction_md, encoding="utf-8")

        # 2. task.toml (Harbor 0.25.0 schema_version = "1.4")
        task_toml = self._render_task_toml(spec, commit_hash)
        (task_dir / "task.toml").write_text(task_toml, encoding="utf-8")

        # 3. environment/Dockerfile
        dockerfile = self._render_dockerfile(commit_hash)
        (env_dir / "Dockerfile").write_text(dockerfile, encoding="utf-8")

        # 4. solution/solution.patch + solution/solve.sh (LF line endings for Linux container)
        patch_path = sol_dir / "solution.patch"
        patch_path.write_bytes(solution.patch_diff.replace("\r\n", "\n").encode("utf-8"))

        solve_sh = (
            "#!/bin/bash\n"
            "set -euo pipefail\n"
            "cd /app\n"
            "git apply /solution/solution.patch\n"
        )
        (sol_dir / "solve.sh").write_bytes(solve_sh.encode("utf-8"))

        # 5. tests/feature.test.ts + fail_to_pass.json + pass_to_pass.json + test.sh
        (tests_dir / "feature.test.ts").write_bytes(
            test_suite.test_code.replace("\r\n", "\n").encode("utf-8")
        )
        (tests_dir / "fail_to_pass.json").write_text(
            json.dumps(
                {
                    "test_file": test_suite.test_file_path,
                    "tests": test_suite.fail_to_pass,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (tests_dir / "pass_to_pass.json").write_text(
            json.dumps(
                {
                    "tests": test_suite.pass_to_pass,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        reg_tests = " ".join(test_suite.pass_to_pass)
        test_sh = (
            "#!/bin/bash\n"
            "set -u\n"
            "mkdir -p /logs/verifier\n"
            "cd /app\n"
            f"pnpm exec vitest run {reg_tests}\n"
            "REG_RC=$?\n"
            f'cp /tests/feature.test.ts "/app/{test_suite.test_file_path}"\n'
            f"pnpm exec vitest run {test_suite.test_file_path}\n"
            "FEAT_RC=$?\n"
            "if [ $FEAT_RC -eq 0 ] && [ $REG_RC -eq 0 ]; then\n"
            '  echo "1.0" > /logs/verifier/reward.txt\n'
            "  exit 0\n"
            "else\n"
            '  echo "0.0" > /logs/verifier/reward.txt\n'
            "  exit 0\n"
            "fi\n"
        )
        (tests_dir / "test.sh").write_bytes(test_sh.encode("utf-8"))

        return task_dir

    @staticmethod
    def _render_instruction(spec: GeneratedTaskSpec) -> str:
        reqs = "\n".join(f"- {r}" for r in spec.requirements)
        beh = "\n".join(f"- {b}" for b in spec.expected_behavior)
        acc = "\n".join(f"- {a}" for a in spec.acceptance_criteria)
        edges = "\n".join(f"- {e}" for e in spec.edge_cases)
        cons = "\n".join(f"- {c}" for c in spec.technical_constraints)
        files = "\n".join(f"- `{f}`" for f in spec.relevant_files)
        return (
            f"# {spec.title}\n\n"
            f"## Problem Statement\n{spec.problem_statement}\n\n"
            f"## Requirements\n{reqs}\n\n"
            f"## Expected Behavior\n{beh}\n\n"
            f"## Acceptance Criteria\n{acc}\n\n"
            f"## Edge Cases\n{edges}\n\n"
            f"## Technical Constraints\n{cons}\n\n"
            f"## Relevant Files\n{files}\n"
        )

    def _render_task_toml(self, spec: GeneratedTaskSpec, commit_hash: str) -> str:
        safe_title = spec.title.replace('"', '\\"')
        return (
            f'schema_version = "{self.settings.generation.harbor_schema_version}"\n\n'
            "[metadata]\n"
            f'task_id = "{spec.task_id}"\n'
            f'title = "{safe_title}"\n'
            f'repo = "{self.settings.repository.url}"\n'
            f'base_commit = "{commit_hash}"\n'
            'generator = "N01"\n\n'
            "[verifier]\n"
            f"timeout_sec = {self.settings.generation.verifier_timeout_sec}\n\n"
            "[agent]\n"
            f"timeout_sec = {self.settings.generation.agent_timeout_sec}\n\n"
            "[environment]\n"
            f"build_timeout_sec = {self.settings.generation.environment_build_timeout_sec}\n"
        )

    def _render_dockerfile(self, commit_hash: str) -> str:
        return (
            "FROM node:22-bookworm-slim\n\n"
            "RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*\n"
            "RUN corepack enable && corepack prepare pnpm@10.12.1 --activate\n\n"
            "WORKDIR /app\n"
            f"RUN git clone {self.settings.repository.url} /app && git checkout {commit_hash}\n"
            "RUN pnpm install --frozen-lockfile\n"
        )
