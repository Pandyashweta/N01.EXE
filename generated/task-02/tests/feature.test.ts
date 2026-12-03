import { describe, expect, test } from "vitest";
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
