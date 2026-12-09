import { describe, expect, it } from "vitest";

import { describeSchema, typeLabel } from "./schema";

describe("describeSchema", () => {
  const schema = {
    type: "object",
    required: ["title"],
    $defs: { TaskPriority: { type: "string", enum: ["low", "medium", "high"] } },
    properties: {
      title: { type: "string", minLength: 1, maxLength: 200 },
      priority: { $ref: "#/$defs/TaskPriority", default: "medium" },
      due_at: { anyOf: [{ type: "string", format: "date-time" }, { type: "null" }], default: null },
      to: { type: "array", items: { type: "string", format: "email" }, minItems: 1, maxItems: 10 },
    },
  };

  it("lists each argument with type, requirement and constraints", () => {
    const rows = Object.fromEntries(describeSchema(schema).map((r) => [r.name, r]));
    expect(rows.title).toMatchObject({ type: "string", required: true, notes: ["1–200 characters"] });
    expect(rows.priority).toMatchObject({ type: "low | medium | high", required: false, notes: ['default "medium"'] });
    expect(rows.due_at).toMatchObject({ type: "string (date-time)?", required: false });
    expect(rows.to).toMatchObject({ type: "string (email)[]", notes: ["1–10 items"] });
  });

  it("falls back for unknown shapes", () => {
    expect(typeLabel({})).toBe("object");
  });
});
