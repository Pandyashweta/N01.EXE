# N01 — Zod End-to-End Validation Summary

- **Repository**: `https://github.com/colinhacks/zod.git`
- **Version / Commit**: `v4.5.4` (`e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653`)
- **Local AI**: Ollama (`http://localhost:11434`) + `qwen2.5-coder:3b` (`num_ctx=4096`, sequential)
- **Zero-Cost Policy**: Verified (`₹0` paid APIs or cloud services)

## Baseline Results
- `pnpm install` & `pnpm build`: Passed
- Classic Vitest baseline (`pnpm exec vitest run packages/zod/src/v4/classic/tests`): **267/267** test files passed, **4,493/4,493** tests passed
- Repository analysis: **375** source files, **196** test files

## Harbor 0.25.0 Validation Results

| Task | Category | Symbol | NOP Reward | Oracle Reward | Mutation Caught |
|---|---|---|---|---|---|
| `task-01` | `error-formatting` | `z.formatIssuePaths` | `0.0` | `1.0` | Yes |
| `task-02` | `schema-introspection` | `z.summarizeSchema` | `0.0` | `1.0` | Yes |
| `task-03` | `batch-validation` | `z.validateBatch` | `0.0` | `1.0` | Yes |
| `task-04` | `security-redaction` | `z.redact` | `0.0` | `1.0` | Yes |
| `task-05` | `schema-diffing` | `z.diffObjects` | `0.0` | `1.0` | Yes |

## Known Limitations
- On Windows hosts, Zod's `treeshake.test.ts` fails due to unescaped Windows backslashes in `esbuild` virtual stdin imports; all classic tests and Linux Docker container tests pass cleanly.
