import { describe, expect, test } from "vitest";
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
