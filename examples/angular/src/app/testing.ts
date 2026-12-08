// Shared helpers for the component tests.
import { provideHttpClient } from "@angular/common/http";
import { provideHttpClientTesting } from "@angular/common/http/testing";
import { provideRouter } from "@angular/router";
import { routes } from "./app.routes";

export const ID = "11111111-1111-4111-8111-111111111111";
export const OTHER_ID = "22222222-2222-4222-8222-222222222222";
export const project = { id: ID, name: "Alpha", budgetMinor: 125050, createdAt: "2026-12-08T10:00:00Z" };

export const testProviders = [provideHttpClient(), provideHttpClientTesting(), provideRouter(routes)];

export function text(element: Element): string {
  return (element.textContent ?? "").replace(/\s+/g, " ").trim();
}
