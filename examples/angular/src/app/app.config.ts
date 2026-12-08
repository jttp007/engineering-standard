import { type ApplicationConfig, provideBrowserGlobalErrorListeners } from "@angular/core";
import { provideHttpClient, withXsrfConfiguration } from "@angular/common/http";
import { provideRouter, withComponentInputBinding, withRouterConfig } from "@angular/router";
import { routes } from "./app.routes";

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    // Angular 22 uses fetch by default. The XSRF interceptor is on by default; naming it here
    // documents the contract with the server: cookie XSRF-TOKEN, header X-XSRF-TOKEN, sent only on
    // state-changing requests to relative or same-origin URLs.
    provideHttpClient(withXsrfConfiguration({ cookieName: "XSRF-TOKEN", headerName: "X-XSRF-TOKEN" })),
    provideRouter(routes, withComponentInputBinding(), withRouterConfig({ onSameUrlNavigation: "ignore" })),
  ],
};
