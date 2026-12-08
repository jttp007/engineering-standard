import { describe, expect, it } from "vitest";
import { MAX_PAGE, MAX_QUERY, parseListParams, toSearch } from "../src/url-state.ts";

describe("list parameters in the URL", () => {
  it("reads the defaults from an empty query string", () => {
    expect(parseListParams("")).toEqual({ q: "", sort: "created", page: 1 });
  });

  it("keeps valid values", () => {
    expect(parseListParams("?q=apollo&sort=budget&page=3")).toEqual({ q: "apollo", sort: "budget", page: 3 });
  });

  it("replaces a sort key that is not on the allow-list", () => {
    for (const sort of ["password", "name;drop", "constructor", "__proto__", ""]) {
      expect(parseListParams(`?sort=${encodeURIComponent(sort)}`).sort).toBe("created");
    }
  });

  it("clamps and validates the page number", () => {
    expect(parseListParams("?page=0").page).toBe(1);
    expect(parseListParams("?page=-4").page).toBe(1);
    expect(parseListParams("?page=2.5").page).toBe(1);
    expect(parseListParams("?page=1e3").page).toBe(1);
    expect(parseListParams("?page=abc").page).toBe(1);
    expect(parseListParams("?page=99999999").page).toBe(1);
    expect(parseListParams("?page=5000").page).toBe(MAX_PAGE);
  });

  it("trims and limits the search text, and keeps markup as text", () => {
    expect(parseListParams(`?q=${"x".repeat(500)}`).q).toHaveLength(MAX_QUERY);
    expect(parseListParams("?q=%20%20apollo%20").q).toBe("apollo");
    expect(parseListParams("?q=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E").q).toBe("<img src=x onerror=alert(1)>");
  });

  it("uses the first value when a parameter repeats", () => {
    expect(parseListParams("?sort=name&sort=budget").sort).toBe("name");
  });

  it("writes one canonical form, leaving defaults out, so equal states give equal URLs", () => {
    expect(toSearch({ q: "", sort: "created", page: 1 })).toBe("");
    expect(toSearch({ q: "a b&c", sort: "name", page: 2 })).toBe("?q=a+b%26c&sort=name&page=2");
    expect(parseListParams(toSearch({ q: "a b&c", sort: "name", page: 2 }))).toEqual({ q: "a b&c", sort: "name", page: 2 });
  });
});
