import { describe, expect, test } from "vitest";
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
