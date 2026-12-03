#!/bin/bash
set -u
mkdir -p /logs/verifier
cd /app
pnpm exec vitest run packages/zod/src/v4/classic/tests/string.test.ts packages/zod/src/v4/classic/tests/object.test.ts
REG_RC=$?
cp /tests/feature.test.ts "/app/packages/zod/src/v4/classic/tests/n01_task_05.test.ts"
pnpm exec vitest run packages/zod/src/v4/classic/tests/n01_task_05.test.ts
FEAT_RC=$?
if [ $FEAT_RC -eq 0 ] && [ $REG_RC -eq 0 ]; then
  echo "1.0" > /logs/verifier/reward.txt
  exit 0
else
  echo "0.0" > /logs/verifier/reward.txt
  exit 0
fi
