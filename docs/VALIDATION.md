# N01 Harbor Validation Evidence

All five task packages under `generated/task-01` through `generated/task-05` were validated using Harbor 0.25.0:

- **NOP**: `harbor run -p generated/task-XX -a nop -k 1 -o reports/harbor/task-XX/nop --no-delete -y` -> **Reward `0.0`** (0 exceptions) for all 5 tasks.
- **Oracle**: `harbor run -p generated/task-XX -a oracle -k 1 -o reports/harbor/task-XX/oracle --no-delete -y` -> **Reward `1.0`** (0 exceptions) for all 5 tasks.

Full machine-readable logs and `result.json` artifacts are preserved under `reports/harbor/task-01..task-05/` and consolidated in `reports/zod/harbor_validation_report.json`.
