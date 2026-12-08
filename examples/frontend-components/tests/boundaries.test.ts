// @vitest-environment node
import { ESLint } from "eslint";
import { describe, expect, test } from "vitest";

const eslint = new ESLint();
async function lint(filePath: string, code: string): Promise<string[]> {
  const [result] = await eslint.lintText(code, { filePath });
  return (result?.messages ?? []).map((m) => `${m.ruleId}: ${m.message}`);
}

describe("dependency boundaries", () => {
  test("the example's own source has no lint errors", async () => {
    const results = await eslint.lintFiles(["src", "scripts", "tests"]);
    expect(results.flatMap((r) => r.messages.map((m) => `${r.filePath}:${m.line} ${m.ruleId}`))).toEqual([]);
  });

  test("the design system may not import a feature", async () => {
    const messages = await lint("src/ui/Banner.tsx", `import { ProjectCard } from "../features/projects";\nexport const x = ProjectCard;\n`);
    expect(messages).toEqual([
      "no-restricted-imports: '../features/projects' import is restricted from being used by a pattern. The design system (src/ui) must not depend on features.",
    ]);
  });

  test("a feature may use another feature only through its index", async () => {
    const deep = await lint("src/features/billing/Invoice.tsx", `import { ProjectCard } from "../projects/ProjectCard";\nexport const x = ProjectCard;\n`);
    expect(deep).toHaveLength(1);
    expect(deep[0]).toMatch(/Import another feature through its index/);
    const viaIndex = await lint("src/features/billing/Invoice.tsx", `import { ProjectCard } from "../projects";\nexport const x = ProjectCard;\n`);
    expect(viaIndex).toEqual([]);
  });

  test("a feature uses the design system through its index, and its own files directly", async () => {
    const deep = await lint("src/features/billing/Invoice.tsx", `import { Button } from "../../ui/Button";\nexport const x = Button;\n`);
    expect(deep).toHaveLength(1);
    expect(deep[0]).toMatch(/Import the design system through its index/);
    const own = await lint("src/features/billing/Invoice.tsx", `import { BillingSummary } from "./BillingSummary";\nimport { Button } from "../../ui";\nexport const x = [BillingSummary, Button];\n`);
    expect(own).toEqual([]);
  });

  test("raw HTML injection is refused in every component", async () => {
    const messages = await lint("src/features/projects/Notes.tsx", `export const Notes = ({ html }: { html: string }) => <div dangerouslySetInnerHTML={{ __html: html }} />;\n`);
    expect(messages).toEqual([
      "no-restricted-syntax: Raw HTML is not allowed in components. Render text, or add a reviewed sanitizing component.",
    ]);
  });
});
