import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseCreateUser } from "../src/parse.js";

/** @type {{ name: string, input: unknown, ok: boolean, value?: unknown, errors?: unknown }[]} */
const vectors = JSON.parse(readFileSync(new URL("../../vectors/create-user.json", import.meta.url), "utf8"));

for (const v of vectors) {
  test(`shared vector: ${v.name}`, () => {
    const result = parseCreateUser(v.input);
    assert.equal(result.ok, v.ok);
    if (result.ok) assert.deepEqual(result.value, v.value);
    else assert.deepEqual(result.errors, v.errors);
  });
}
