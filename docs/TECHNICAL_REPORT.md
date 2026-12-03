# N01 Technical Report

## 1. System Overview
N01 is a zero-cost, local-first AI coding task factory built on Python 3.13, Pydantic, PyYAML, Git worktrees, local Ollama (`qwen2.5-coder:3b`), Docker Desktop (Linux containers), and Harbor 0.25.0.

## 2. AI Model & Tool Declaration
- **Local LLM Runtime**: Ollama `0.40.19` at `http://localhost:11434`
- **Model**: `qwen2.5-coder:3b` (`num_ctx=4096`, sequential lock)
- **Target Stack**: TypeScript, Node.js `v24.12.0`, `pnpm 10.20.0`, Vitest `4.1.5`
- **Container & Benchmark Harness**: Docker Engine `29.10.1` + Harbor `0.25.0` (`schema_version = "1.4"`)

## 3. Failures Encountered & Corrections
1. **Zod `v4.6.7` package manager**: `v4.6.7` migrated to `nub@0.8.3`; N01 pinned `v4.5.4` (`e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653`), which uses `pnpm@10.12.1`.
2. **Vitest global typecheck in worktrees**: Writing the new feature test before running baseline regression tests caused Vitest's `zod TS` project to fail typechecking. Fixed by running regression tests before introducing the new feature test file in both `test_generator.py` and Harbor `test.sh`.
3. **Ollama category naming**: `qwen2.5-coder:3b` emitted space-separated categories (`"schema introspection"`). Fixed via `_normalize_category()` in `discovery/engine.py`.
