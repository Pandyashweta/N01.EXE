import { describe, expect, test } from "vitest";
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
