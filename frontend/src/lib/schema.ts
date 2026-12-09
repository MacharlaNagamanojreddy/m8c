import type { JsonSchema } from "../types/api";

export interface FieldRow {
  name: string;
  type: string;
  required: boolean;
  notes: string[];
}

function resolve(schema: JsonSchema, defs: Record<string, JsonSchema>): JsonSchema {
  if (schema.$ref) {
    const target = defs[schema.$ref.split("/").pop() ?? ""];
    return target ? { ...target, ...schema, $ref: undefined } : schema;
  }
  return schema;
}

/** A short human type such as "string", "string[]", "low | medium | high" or "string?". */
export function typeLabel(schema: JsonSchema, defs: Record<string, JsonSchema> = {}): string {
  const s = resolve(schema, defs);
  if (s.enum) return s.enum.map(String).join(" | ");
  if (s.anyOf) {
    const nullable = s.anyOf.some((x) => x.type === "null");
    const parts = s.anyOf.filter((x) => x.type !== "null").map((x) => typeLabel(x, defs));
    return parts.join(" | ") + (nullable ? "?" : "");
  }
  if (s.type === "array") return `${typeLabel(s.items ?? {}, defs)}[]`;
  if (s.format) return `${s.type ?? "string"} (${s.format})`;
  return s.type ?? "object";
}

function notes(schema: JsonSchema, defs: Record<string, JsonSchema>): string[] {
  const s = resolve(schema.anyOf ? (schema.anyOf.find((x) => x.type !== "null") ?? schema) : schema, defs);
  const out: string[] = [];
  if (s.minLength != null || s.maxLength != null) {
    out.push(`${s.minLength ?? 0}–${s.maxLength ?? "∞"} characters`);
  }
  if (s.minimum != null || s.maximum != null) out.push(`${s.minimum ?? "−∞"} to ${s.maximum ?? "∞"}`);
  if (s.minItems != null || s.maxItems != null) out.push(`${s.minItems ?? 0}–${s.maxItems ?? "∞"} items`);
  if (schema.default !== undefined && schema.default !== null) out.push(`default ${JSON.stringify(schema.default)}`);
  return out;
}

/** Flatten a tool's input schema into one row per argument. */
export function describeSchema(schema: JsonSchema): FieldRow[] {
  const defs = schema.$defs ?? {};
  const required = new Set(schema.required ?? []);
  return Object.entries(schema.properties ?? {}).map(([name, prop]) => ({
    name,
    type: typeLabel(prop, defs),
    required: required.has(name),
    notes: notes(prop, defs),
  }));
}
