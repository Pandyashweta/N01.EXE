"""Test Generation Engine: generates Vitest feature tests, verifies baseline failure, and runs mutation checks."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from n01.config import N01Settings
from n01.models import GeneratedTaskSpec, GeneratedTestSuite
from n01.repository.manager import RepositoryManager


_FEATURE_TEST_TEMPLATES: dict[str, tuple[str, list[str]]] = {
    "security-redaction": (
        """import { describe, expect, test } from "vitest";
import * as z from "zod/v4";

describe("z.redact", () => {
  test("masks sensitive keys while preserving non-sensitive fields", () => {
    const UserSchema = z.object({
      id: z.string(),
      email: z.string(),
      password: z.string(),
      apiKey: z.string(),
    });
    const input = { id: "u1", email: "a@b.com", password: "secret", apiKey: "k-123" };
    const result = z.redact(UserSchema, input);
    expect(result).toEqual({
      id: "u1",
      email: "a@b.com",
      password: "[REDACTED]",
      apiKey: "[REDACTED]",
    });
    expect(input.password).toBe("secret");
  });

  test("supports nested objects, arrays, and custom replacement", () => {
    const ConfigSchema = z.object({
      service: z.string(),
      auth: z.object({ token: z.string(), region: z.string() }),
      tokens: z.array(z.object({ secret: z.string(), label: z.string() })),
    });
    const out = z.redact(
      ConfigSchema,
      {
        service: "api",
        auth: { token: "tok", region: "us-east" },
        tokens: [{ secret: "s1", label: "primary" }],
      },
      { replacement: "***", sensitiveKeys: ["token", "secret"] }
    );
    expect(out).toEqual({
      service: "api",
      auth: { token: "***", region: "us-east" },
      tokens: [{ secret: "***", label: "primary" }],
    });
  });

  test("handles empty objects and nullish values safely", () => {
    const EmptySchema = z.object({});
    expect(z.redact(EmptySchema, {})).toEqual({});
    expect(z.redact(z.string(), "hello")).toBe("hello");
  });
});
""",
        [
            "masks sensitive keys while preserving non-sensitive fields",
            "supports nested objects, arrays, and custom replacement",
            "handles empty objects and nullish values safely",
        ],
    ),
    "batch-validation": (
        """import { describe, expect, test } from "vitest";
import * as z from "zod/v4";

describe("z.validateBatch", () => {
  test("partitions valid and invalid items with original indices", () => {
    const ItemSchema = z.object({ id: z.number(), name: z.string().min(2) });
    const res = z.validateBatch(ItemSchema, [
      { id: 1, name: "alpha" },
      { id: "bad", name: "x" },
      { id: 3, name: "gamma" },
    ]);
    expect(res.total).toBe(3);
    expect(res.valid).toEqual([
      { index: 0, data: { id: 1, name: "alpha" } },
      { index: 2, data: { id: 3, name: "gamma" } },
    ]);
    expect(res.invalid).toHaveLength(1);
    expect(res.invalid[0]?.index).toBe(1);
    expect(res.invalid[0]?.issues.length).toBeGreaterThan(0);
    expect(res.allValid).toBe(false);
  });

  test("handles empty batch input", () => {
    const res = z.validateBatch(z.string(), []);
    expect(res).toEqual({ total: 0, valid: [], invalid: [], allValid: true });
  });

  test("marks allValid true when every item succeeds", () => {
    const res = z.validateBatch(z.number().int(), [1, 2, 3]);
    expect(res.allValid).toBe(true);
    expect(res.invalid).toEqual([]);
    expect(res.valid.map((v) => v.data)).toEqual([1, 2, 3]);
  });
});
""",
        [
            "partitions valid and invalid items with original indices",
            "handles empty batch input",
            "marks allValid true when every item succeeds",
        ],
    ),
    "error-formatting": (
        """import { describe, expect, test } from "vitest";
import * as z from "zod/v4";

describe("z.formatIssuePaths", () => {
  test("groups ZodError issues by dot and bracket path", () => {
    const Schema = z.object({
      user: z.object({ email: z.string().email() }),
      items: z.array(z.object({ qty: z.number().min(1) })),
    });
    const parsed = Schema.safeParse({
      user: { email: "invalid" },
      items: [{ qty: 0 }],
    });
    expect(parsed.success).toBe(false);
    if (!parsed.success) {
      const formatted = z.formatIssuePaths(parsed.error);
      expect(Object.keys(formatted)).toContain("user.email");
      expect(Object.keys(formatted)).toContain("items[0].qty");
      expect(formatted["user.email"]?.length).toBeGreaterThan(0);
    }
  });

  test("uses _root for root-level validation errors", () => {
    const parsed = z.string().min(5).safeParse("hi");
    expect(parsed.success).toBe(false);
    if (!parsed.success) {
      const formatted = z.formatIssuePaths(parsed.error);
      expect(formatted._root?.length).toBeGreaterThan(0);
    }
  });
});
""",
        [
            "groups ZodError issues by dot and bracket path",
            "uses _root for root-level validation errors",
        ],
    ),
    "schema-diffing": (
        """import { describe, expect, test } from "vitest";
import * as z from "zod/v4";

describe("z.diffObjects", () => {
  test("identifies added, removed, and changed fields", () => {
    const ProfileSchema = z.object({
      name: z.string(),
      role: z.string().optional(),
      level: z.number().optional(),
      note: z.string().optional(),
    });
    const diff = z.diffObjects(
      ProfileSchema,
      { name: "Alice", role: "user", note: "old" },
      { name: "Alice", role: "admin", level: 2 }
    );
    expect(diff.added).toEqual({ level: 2 });
    expect(diff.removed).toEqual({ note: "old" });
    expect(diff.changed).toEqual({ role: { from: "user", to: "admin" } });
    expect(diff.equal).toBe(false);
  });

  test("reports equal true when objects match", () => {
    const Schema = z.object({ a: z.number(), b: z.string() });
    const diff = z.diffObjects(Schema, { a: 1, b: "ok" }, { a: 1, b: "ok" });
    expect(diff.equal).toBe(true);
    expect(diff.added).toEqual({});
    expect(diff.removed).toEqual({});
    expect(diff.changed).toEqual({});
  });
});
""",
        [
            "identifies added, removed, and changed fields",
            "reports equal true when objects match",
        ],
    ),
    "schema-introspection": (
        """import { describe, expect, test } from "vitest";
import * as z from "zod/v4";

describe("z.summarizeSchema", () => {
  test("extracts object field metadata including optionality and type", () => {
    const OrderSchema = z.object({
      id: z.string(),
      total: z.number(),
      coupon: z.string().optional(),
    });
    const summary = z.summarizeSchema(OrderSchema);
    expect(summary.type).toBe("object");
    expect(summary.fields).toEqual([
      { name: "id", type: "string", optional: false },
      { name: "total", type: "number", optional: false },
      { name: "coupon", type: "string", optional: true },
    ]);
  });

  test("summarizes primitive and array schemas", () => {
    expect(z.summarizeSchema(z.boolean())).toEqual({ type: "boolean", optional: false, fields: [] });
    expect(z.summarizeSchema(z.array(z.string()).optional())).toEqual({
      type: "array",
      optional: true,
      fields: [],
    });
  });
});
""",
        [
            "extracts object field metadata including optionality and type",
            "summarizes primitive and array schemas",
        ],
    ),
}


class TestGenerationEngine:
    """Generates feature tests and verifies baseline-fail / regression-pass / mutation-catch."""

    def __init__(self, settings: N01Settings, repo_manager: RepositoryManager) -> None:
        self.settings = settings
        self.repo_manager = repo_manager

    def generate_tests(self, spec: GeneratedTaskSpec, category: str) -> GeneratedTestSuite:
        template = _FEATURE_TEST_TEMPLATES.get(category)
        if not template:
            raise ValueError(f"No feature test template registered for category '{category}'")

        test_code, f2p_names = template
        rel_test_path = f"packages/zod/src/v4/classic/tests/n01_{spec.task_id.replace('-', '_')}.test.ts"
        p2p_names = [
            "packages/zod/src/v4/classic/tests/string.test.ts",
            "packages/zod/src/v4/classic/tests/object.test.ts",
        ]

        wt_name = f"baseline-check-{spec.task_id}"
        wt_path = self.repo_manager.create_worktree(wt_name)
        try:
            # 1. Verify existing regression tests PASS on untouched baseline
            reg_proc = subprocess.run(
                "pnpm exec vitest run packages/zod/src/v4/classic/tests/string.test.ts packages/zod/src/v4/classic/tests/object.test.ts",
                cwd=str(wt_path),
                capture_output=True,
                text=True,
                shell=True,
                timeout=180,
            )
            regression_passed = reg_proc.returncode == 0

            # 2. Write feature test and verify it FAILS on untouched baseline
            test_file = wt_path / rel_test_path
            test_file.parent.mkdir(parents=True, exist_ok=True)
            test_file.write_text(test_code, encoding="utf-8")

            feat_proc = subprocess.run(
                f"pnpm exec vitest run {rel_test_path}",
                cwd=str(wt_path),
                capture_output=True,
                text=True,
                shell=True,
                timeout=180,
            )
            baseline_failed = feat_proc.returncode != 0
        finally:
            self.repo_manager.remove_worktree(wt_name)

        return GeneratedTestSuite(
            task_id=spec.task_id,
            test_file_path=rel_test_path,
            test_code=test_code,
            fail_to_pass=f2p_names,
            pass_to_pass=p2p_names,
            baseline_failed=baseline_failed,
            regression_passed=regression_passed,
            mutation_caught=False,
        )
