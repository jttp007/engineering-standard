import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseCreateUser } from "../src/parse.ts";

type Vector = { name: string; input: unknown; ok: boolean; value?: unknown; errors?: unknown };
const vectors = JSON.parse(readFileSync(new URL("../../vectors/create-user.json", import.meta.url), "utf8")) as Vector[];

for (const v of vectors) {
  test(`shared vector: ${v.name}`, () => {
    const result = parseCreateUser(v.input);
    assert.equal(result.ok, v.ok);
    if (result.ok) assert.deepEqual(result.value, v.value);
    else assert.deepEqual(result.errors, v.errors);
  });
}

test("a successful result does not alias the input object", () => {
  const input = { email: "a@b.co" };
  const result = parseCreateUser(input);
  assert.ok(result.ok);
  assert.notEqual(result.value as object, input);
});
