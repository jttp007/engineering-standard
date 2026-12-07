import { Controller, Get } from "@nestjs/common";

import { Public } from "./auth.ts";

@Public()
@Controller("health")
export class HealthController {
  @Get("live")
  live(): { status: string } {
    return { status: "ok" };
  }

  @Get("ready")
  ready(): { status: string } {
    return { status: "ready" };
  }
}
