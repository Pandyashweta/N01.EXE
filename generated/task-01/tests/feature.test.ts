import { describe, expect, test } from "vitest";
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
