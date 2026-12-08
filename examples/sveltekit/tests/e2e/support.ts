import { expect, type Page } from "@playwright/test";

export const PASSWORD = "correct horse battery staple";
export const ALICE_PROJECT = "0f4a7d52-8c1e-4b6a-9e3d-2a5b7c9d1e01";
export const BOB_PROJECT = "7b2e9c14-3d6f-4a8b-b1c5-8e0f2a4d6c02";

export async function signIn(page: Page, username: string, password = PASSWORD, path = "/signin") {
  await page.goto(path);
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

export async function signedInAs(page: Page, username: string) {
  await signIn(page, username);
  await expect(page).toHaveURL(/\/projects$/);
}

// Every <script> the server rendered must carry the nonce from this response's CSP.
export function nonceFrom(csp: string | null): string {
  const match = /'nonce-([A-Za-z0-9+/=]+)'/.exec(csp ?? "");
  if (match === null) throw new Error(`no nonce in CSP: ${csp}`);
  return match[1]!;
}
