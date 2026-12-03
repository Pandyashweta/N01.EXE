"""Reference Solution Engine: applies TypeScript implementations in isolated worktrees, verifies tests + mutation, and emits Git patches."""

from __future__ import annotations

import subprocess
from pathlib import Path

from n01.config import N01Settings
from n01.models import GeneratedSolution, GeneratedTaskSpec, GeneratedTestSuite
from n01.repository.manager import RepositoryManager


_IMPLEMENTATIONS: dict[str, tuple[str, str, str]] = {
    "security-redaction": (
        "packages/zod/src/v4/classic/redact.ts",
        'export { redact } from "./redact.js";\n',
        """import type * as core from "../core/index.js";

export interface RedactOptions {
  replacement?: string;
  sensitiveKeys?: string[];
}

const DEFAULT_SENSITIVE_KEYS = ["password", "secret", "token", "apikey", "api_key", "authorization", "ssn"];

function redactValue(value: unknown, sensitive: Set<string>, replacement: string): unknown {
  if (Array.isArray(value)) {
    return value.map((item) => redactValue(item, sensitive, replacement));
  }
  if (value !== null && typeof value === "object") {
    const result: Record<string, unknown> = {};
    for (const [key, val] of Object.entries(value as Record<string, unknown>)) {
      if (sensitive.has(key.toLowerCase())) {
        result[key] = replacement;
      } else {
        result[key] = redactValue(val, sensitive, replacement);
      }
    }
    return result;
  }
  return value;
}

export function redact<T extends core.$ZodType>(
  _schema: T,
  input: unknown,
  options?: RedactOptions
): unknown {
  const replacement = options?.replacement ?? "[REDACTED]";
  const keys = options?.sensitiveKeys ?? DEFAULT_SENSITIVE_KEYS;
  const sensitive = new Set(keys.map((k) => k.toLowerCase()));
  return redactValue(input, sensitive, replacement);
}
""",
    ),
    "batch-validation": (
        "packages/zod/src/v4/classic/validate-batch.ts",
        'export { validateBatch } from "./validate-batch.js";\n',
        """import type * as core from "../core/index.js";
import { safeParse } from "./parse.js";

export interface BatchValidItem<T> {
  index: number;
  data: T;
}

export interface BatchInvalidItem {
  index: number;
  issues: core.$ZodIssue[];
}

export interface BatchValidationResult<T> {
  total: number;
  valid: BatchValidItem<T>[];
  invalid: BatchInvalidItem[];
  allValid: boolean;
}

export function validateBatch<T extends core.$ZodType>(
  schema: T,
  items: readonly unknown[]
): BatchValidationResult<core.output<T>> {
  const valid: BatchValidItem<core.output<T>>[] = [];
  const invalid: BatchInvalidItem[] = [];

  for (let index = 0; index < items.length; index++) {
    const parsed = safeParse(schema, items[index]);
    if (parsed.success) {
      valid.push({ index, data: parsed.data });
    } else {
      invalid.push({ index, issues: parsed.error.issues });
    }
  }

  return {
    total: items.length,
    valid,
    invalid,
    allValid: invalid.length === 0,
  };
}
""",
    ),
    "error-formatting": (
        "packages/zod/src/v4/classic/format-issue-paths.ts",
        'export { formatIssuePaths } from "./format-issue-paths.js";\n',
        """import type * as core from "../core/index.js";

function toPathString(path: readonly PropertyKey[]): string {
  if (path.length === 0) return "_root";
  let out = "";
  for (const segment of path) {
    if (typeof segment === "number") {
      out += `[${segment}]`;
    } else {
      const key = String(segment);
      out += out.length === 0 ? key : `.${key}`;
    }
  }
  return out;
}

export function formatIssuePaths(error: core.$ZodError): Record<string, string[]> {
  const grouped: Record<string, string[]> = {};
  for (const issue of error.issues) {
    const key = toPathString(issue.path);
    if (!grouped[key]) {
      grouped[key] = [];
    }
    grouped[key].push(issue.message);
  }
  return grouped;
}
""",
    ),
    "schema-diffing": (
        "packages/zod/src/v4/classic/diff-objects.ts",
        'export { diffObjects } from "./diff-objects.js";\n',
        """import type * as core from "../core/index.js";
import { parse } from "./parse.js";

export interface ObjectDiffResult {
  added: Record<string, unknown>;
  removed: Record<string, unknown>;
  changed: Record<string, { from: unknown; to: unknown }>;
  equal: boolean;
}

export function diffObjects<T extends core.$ZodType>(
  schema: T,
  beforeInput: Record<string, unknown>,
  afterInput: Record<string, unknown>
): ObjectDiffResult {
  const before = parse(schema, beforeInput) as Record<string, unknown>;
  const after = parse(schema, afterInput) as Record<string, unknown>;

  const added: Record<string, unknown> = {};
  const removed: Record<string, unknown> = {};
  const changed: Record<string, { from: unknown; to: unknown }> = {};

  const keys = new Set([...Object.keys(before), ...Object.keys(after)]);
  for (const key of keys) {
    const inBefore = Object.prototype.hasOwnProperty.call(before, key) && before[key] !== undefined;
    const inAfter = Object.prototype.hasOwnProperty.call(after, key) && after[key] !== undefined;
    if (!inBefore && inAfter) {
      added[key] = after[key];
    } else if (inBefore && !inAfter) {
      removed[key] = before[key];
    } else if (inBefore && inAfter && !Object.is(before[key], after[key])) {
      if (JSON.stringify(before[key]) !== JSON.stringify(after[key])) {
        changed[key] = { from: before[key], to: after[key] };
      }
    }
  }

  const equal =
    Object.keys(added).length === 0 &&
    Object.keys(removed).length === 0 &&
    Object.keys(changed).length === 0;

  return { added, removed, changed, equal };
}
""",
    ),
    "schema-introspection": (
        "packages/zod/src/v4/classic/summarize-schema.ts",
        'export { summarizeSchema } from "./summarize-schema.js";\n',
        """import type * as core from "../core/index.js";

export interface SchemaFieldSummary {
  name: string;
  type: string;
  optional: boolean;
}

export interface SchemaSummary {
  type: string;
  optional: boolean;
  fields: SchemaFieldSummary[];
}

function unwrapOptional(schema: any): { inner: any; optional: boolean } {
  let current = schema;
  let optional = false;
  while (current?._zod?.def?.type === "optional" || current?._zod?.def?.type === "default") {
    optional = true;
    current = current._zod.def.innerType;
  }
  return { inner: current, optional };
}

export function summarizeSchema(schema: core.$ZodType): SchemaSummary {
  const { inner, optional } = unwrapOptional(schema);
  const def = inner?._zod?.def;
  const type = String(def?.type ?? "unknown");
  const fields: SchemaFieldSummary[] = [];

  if (type === "object" && def?.shape) {
    for (const [name, fieldSchema] of Object.entries(def.shape)) {
      const unwrapped = unwrapOptional(fieldSchema);
      fields.push({
        name,
        type: String(unwrapped.inner?._zod?.def?.type ?? "unknown"),
        optional: unwrapped.optional,
      });
    }
  }

  return { type, optional, fields };
}
""",
    ),
}


class ReferenceSolutionEngine:
    """Generates, applies, tests, mutation-checks, and diffs reference solutions."""

    def __init__(self, settings: N01Settings, repo_manager: RepositoryManager) -> None:
        self.settings = settings
        self.repo_manager = repo_manager

    def build_and_verify(
        self,
        spec: GeneratedTaskSpec,
        test_suite: GeneratedTestSuite,
        category: str,
    ) -> GeneratedSolution:
        if category not in _IMPLEMENTATIONS:
            raise ValueError(f"No reference implementation template for category '{category}'")

        rel_impl_path, export_line, impl_code = _IMPLEMENTATIONS[category]
        external_rel = "packages/zod/src/v4/classic/external.ts"

        wt_name = f"solution-{spec.task_id}"
        wt_path = self.repo_manager.create_worktree(wt_name)
        try:
            impl_file = wt_path / rel_impl_path
            impl_file.parent.mkdir(parents=True, exist_ok=True)
            impl_file.write_text(impl_code, encoding="utf-8")

            ext_file = wt_path / external_rel
            ext_text = ext_file.read_text(encoding="utf-8")
            if export_line.strip() not in ext_text:
                ext_file.write_text(ext_text.rstrip() + "\n" + export_line, encoding="utf-8")

            # Generate unified Git patch BEFORE adding the temporary test file
            subprocess.run(["git", "add", rel_impl_path, external_rel], cwd=str(wt_path), check=True)
            diff_proc = subprocess.run(
                ["git", "diff", "--cached"],
                cwd=str(wt_path),
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            patch_diff = diff_proc.stdout

            # Write feature test in worktree and run it
            test_file = wt_path / test_suite.test_file_path
            test_file.parent.mkdir(parents=True, exist_ok=True)
            test_file.write_text(test_suite.test_code, encoding="utf-8")

            feat_proc = subprocess.run(
                f"pnpm exec vitest run {test_suite.test_file_path}",
                cwd=str(wt_path),
                capture_output=True,
                text=True,
                shell=True,
                timeout=180,
            )
            feature_ok = feat_proc.returncode == 0

            # Run regression tests
            reg_cmd = "pnpm exec vitest run " + " ".join(test_suite.pass_to_pass)
            reg_proc = subprocess.run(
                reg_cmd,
                cwd=str(wt_path),
                capture_output=True,
                text=True,
                shell=True,
                timeout=180,
            )
            reg_ok = reg_proc.returncode == 0

            # Run build
            bld_proc = subprocess.run(
                self.settings.repository.build_command,
                cwd=str(wt_path),
                capture_output=True,
                text=True,
                shell=True,
                timeout=240,
            )
            build_ok = bld_proc.returncode == 0

            # Mutation check: replace implementation with a broken stub and ensure feature tests FAIL
            fn_name = export_line.split("{")[1].split("}")[0].strip()
            impl_file.write_text(f"export function {fn_name}(..._args: unknown[]): unknown {{ return undefined; }}\n", encoding="utf-8")
            mut_proc = subprocess.run(
                f"pnpm exec vitest run {test_suite.test_file_path}",
                cwd=str(wt_path),
                capture_output=True,
                text=True,
                shell=True,
                timeout=180,
            )
            test_suite.mutation_caught = mut_proc.returncode != 0

            verified = all([feature_ok, reg_ok, build_ok, test_suite.mutation_caught, bool(patch_diff.strip())])
            return GeneratedSolution(
                task_id=spec.task_id,
                modified_files=[rel_impl_path, external_rel],
                patch_diff=patch_diff,
                feature_tests_passed=feature_ok,
                regression_tests_passed=reg_ok,
                build_passed=build_ok,
                verified=verified,
            )
        finally:
            self.repo_manager.remove_worktree(wt_name)
