import type { User } from "#lib/server/auth.ts";

declare global {
  namespace App {
    interface Locals {
      user: User | null;
    }
    interface Error {
      message: string;
      // An ID to quote to support; it is also in the server log.
      reference?: string;
    }
  }
}

export {};
