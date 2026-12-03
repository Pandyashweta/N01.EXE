# N01 System Architecture

## Overview

N01 is structured as a modular Python 3.12+ pipeline under `src/n01/`:

1. **`config.py` & `models.py`**: Pydantic configuration and domain schemas with zero-cost validation guards (`provider == "ollama"`, `base_url` restricted to `localhost`/`127.0.0.1`).
2. **`llm/ollama_client.py`**: Thread-locked sequential Ollama HTTP client (`num_ctx=4096`, JSON mode, retries, timeouts) ensuring CPU/16GB RAM stability.
3. **`repository/manager.py`**: Clones `colinhacks/zod`, pins commit `e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653` (`v4.5.4`), verifies baseline build/tests, and creates isolated Git worktrees.
4. **`intelligence/analyzer.py`**: Scans TypeScript packages, exports, test files, and architectural patterns to emit `workspace/analysis/repository_analysis.json`.
5. **`discovery/engine.py`**: Proposes, filters, and ranks 5 distinct non-trivial feature opportunities (`feature_opportunities.json`).
6. **`generation/task_generator.py`**: Generates structured specifications (`GeneratedTaskSpec`) via Ollama with deterministic fallback.
7. **`testing/test_generator.py`**: Produces Vitest feature tests, `fail_to_pass.json`, and `pass_to_pass.json`, verifying baseline failure and regression safety.
8. **`solutions/solution_engine.py`**: Applies reference implementations in isolated worktrees, verifies feature tests, regression tests, `pnpm build`, and mutation detection, and emits unified Git patches.
9. **`packaging/harbor_builder.py`**: Builds Harbor 0.25.0 (`schema_version = "1.4"`) task packages under `generated/task-01` .. `generated/task-05`.
10. **`evaluation/harbor_runner.py`**: Executes `harbor run -a nop` and `harbor run -a oracle` and records rewards, stdout/stderr, and timings.
