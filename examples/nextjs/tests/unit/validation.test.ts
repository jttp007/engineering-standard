import assert from "node:assert/strict";
import { describe, test } from "node:test";
import { BUDGET_MAX_MINOR, formFields, NAME_MAX, parseProject, toMinorUnits } from "../../lib/validation.ts";

const errorsOf = (input: unknown) => {
  const result = parseProject(input);
  assert.equal(result.ok, false);
  return result.ok ? {} : result.errors;
};

describe("parseProject", () => {
  test("accepts a valid project, trims the name and converts the budget to minor units", () => {
    assert.deepEqual(parseProject({ name: "  Apollo  ", budget: "1250.5" }), { ok: true, data: { name: "Apollo", budgetMinor: 125050 } });
  });

  test("trims the budget before checking its format", () => {
    assert.deepEqual(parseProject({ name: "A", budget: " 12 " }), { ok: true, data: { name: "A", budgetMinor: 1200 } });
  });

  test("requires a name that is not only spaces", () => {
    assert.deepEqual(errorsOf({ name: "   ", budget: "10" }), { name: "Enter a project name." });
    assert.deepEqual(errorsOf({ budget: "10" }), { name: "Enter a project name." });
    assert.deepEqual(errorsOf({ name: 42, budget: "10" }), { name: "Enter a project name." });
  });

  test(`allows ${NAME_MAX} characters and refuses one more`, () => {
    assert.equal(parseProject({ name: "x".repeat(NAME_MAX), budget: "1" }).ok, true);
    assert.deepEqual(errorsOf({ name: "x".repeat(NAME_MAX + 1), budget: "1" }), { name: `Use ${NAME_MAX} characters or fewer.` });
  });

  test("requires a budget", () => {
    assert.deepEqual(errorsOf({ name: "A", budget: "" }), { budget: "Enter a budget." });
    assert.deepEqual(errorsOf({ name: "A" }), { budget: "Enter a budget." });
  });

  for (const budget of ["1e3", "-5", "1.234", "12,50", "abc", "0x10", "12.", ".5", "Infinity", "12345678"]) {
    test(`refuses the budget format ${JSON.stringify(budget)}`, () => {
      assert.deepEqual(errorsOf({ name: "A", budget }), { budget: "Enter an amount such as 1250 or 1250.50." });
    });
  }

  test("refuses zero and amounts over the maximum, and accepts both ends of the range", () => {
    const range = { budget: "Enter an amount from 0.01 to 1,000,000.00." };
    assert.deepEqual(errorsOf({ name: "A", budget: "0" }), range);
    assert.deepEqual(errorsOf({ name: "A", budget: "0.00" }), range);
    assert.deepEqual(errorsOf({ name: "A", budget: "1000000.01" }), range);
    assert.deepEqual(parseProject({ name: "A", budget: "0.01" }), { ok: true, data: { name: "A", budgetMinor: 1 } });
    assert.deepEqual(parseProject({ name: "A", budget: "1000000.00" }), { ok: true, data: { name: "A", budgetMinor: BUDGET_MAX_MINOR } });
  });

  test("reports both fields at once", () => {
    assert.deepEqual(errorsOf({ name: "", budget: "x" }), { name: "Enter a project name.", budget: "Enter an amount such as 1250 or 1250.50." });
  });

  test("refuses unknown fields instead of ignoring them", () => {
    assert.deepEqual(errorsOf({ name: "A", budget: "1", ownerId: "bob" }), { form: "Remove unknown fields: ownerId." });
    assert.deepEqual(errorsOf({ name: "", budget: "1", ownerId: "bob", role: "admin" }), {
      name: "Enter a project name.",
      form: "Remove unknown fields: ownerId, role.",
    });
  });

  for (const input of [null, [], "Apollo", 7]) {
    test(`refuses a body that is not an object: ${JSON.stringify(input)}`, () => {
      assert.deepEqual(errorsOf(input), { name: "Enter a project name.", budget: "Enter a budget." });
    });
  }
});

describe("toMinorUnits", () => {
  test("converts decimal text without floating point error", () => {
    assert.equal(toMinorUnits("0.07"), 7);
    assert.equal(toMinorUnits("12.5"), 1250);
    assert.equal(toMinorUnits("1000000"), 100000000);
    assert.equal(toMinorUnits("19.99"), 1999);
  });
});

describe("formFields", () => {
  test("keeps only the project fields, not the framework's own form fields", () => {
    const form = new FormData();
    form.set("name", "Apollo");
    form.set("budget", "10");
    form.set("$ACTION_ID_abc", "");
    form.set("ownerId", "bob");
    assert.deepEqual(formFields(form), { name: "Apollo", budget: "10" });
  });

  test("leaves missing fields undefined so the schema reports them", () => {
    assert.deepEqual(formFields(new FormData()), { name: undefined, budget: undefined });
  });
});
