# N01 — Zero-Cost AI Coding Task Factory

**N01** is an autonomous, strictly zero-cost AI engineering pipeline built for the **Innodata AI Hackathon (Track 1)**. It analyzes an approved open-source repository (`colinhacks/zod`), discovers novel feature opportunities using local Ollama inference (`qwen2.5-coder:3b`) with deterministic fallbacks, generates Vitest feature tests and reference TypeScript implementations in isolated Git worktrees, and packages five independent tasks compatible with **Harbor 0.25.x**.

## Zero-Cost Policy

- **Local AI only**: `http://localhost:11434` (`ollama` + `qwen2.5-coder:3b`, `num_ctx=4096`, sequential inference).
- **No paid APIs or cloud services**: Enforced by `n01.config.LLMConfig` validators.
- **Local execution**: Git worktrees, local `pnpm`/`vitest`, local Docker, and local Harbor 0.25.0.

## CLI Commands

```bash
n01 init
n01 check
n01 repository clone
n01 repository analyze
n01 generate --count 5
n01 package
n01 validate
n01 report
n01 run
```

## Quick Start

```bash
pip install -e . --no-deps
python -m unittest discover -s tests -v
python -m n01.cli check
python -m n01.cli run --count 5 --skip-install
```
