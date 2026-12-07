import {
  Body,
  Controller,
  Get,
  GatewayTimeoutException,
  BadGatewayException,
  HttpCode,
  Inject,
  NotFoundException,
  Param,
  Post,
  Query,
  Res,
} from "@nestjs/common";
import type { Response } from "express";

import type { Identity } from "../shared/auth.ts";
import { clientGoneSignal, errorFields } from "../shared/http.ts";
import { type ProjectStore, type ProjectView, toView } from "../shared/projects.ts";
import {
  type BudgetQuery,
  budgetQuerySchema,
  type CreateProject,
  createProjectSchema,
  projectIdSchema,
} from "../shared/schemas.ts";
import {
  fetchExchangeRate,
  UpstreamError,
  UpstreamTimeoutError,
} from "../shared/upstream.ts";
import { CurrentIdentity } from "./auth.ts";
import { APP_CONFIG, type NestAppConfig, PROJECT_STORE } from "./config.ts";

@Controller("projects")
export class ProjectsController {
  constructor(
    @Inject(PROJECT_STORE) private readonly store: ProjectStore,
    @Inject(APP_CONFIG) private readonly config: NestAppConfig,
  ) {}

  @Post()
  @HttpCode(201)
  create(
    @Body({ schema: createProjectSchema }) body: CreateProject,
    @CurrentIdentity() identity: Identity,
    @Res({ passthrough: true }) res: Response,
  ): ProjectView {
    const project = this.store.create(identity, body);
    res.location(`/projects/${project.id}`);
    return toView(project);
  }

  @Get(":id")
  get(@Param("id") id: string, @CurrentIdentity() identity: Identity): ProjectView {
    return toView(this.#find(identity, id));
  }

  @Get(":id/budget")
  async budget(
    @Param("id") id: string,
    @Query({ schema: budgetQuerySchema }) query: BudgetQuery,
    @CurrentIdentity() identity: Identity,
    @Res({ passthrough: true }) res: Response,
  ): Promise<{ currency: string; amountMinor: number }> {
    const requestId = res.locals["requestId"] as string | undefined;
    const project = this.#find(identity, id);
    try {
      const rate = await fetchExchangeRate(this.config.ratesBaseUrl, query.currency, {
        timeoutMs: this.config.upstreamTimeoutMs,
        signal: clientGoneSignal(res),
      });
      return { currency: query.currency, amountMinor: Math.round(project.budgetCents * rate) };
    } catch (error) {
      if (error instanceof UpstreamTimeoutError) {
        throw new GatewayTimeoutException();
      }
      if (error instanceof UpstreamError) {
        this.config.log({ event: "upstream_error", requestId, ...errorFields(error) });
        throw new BadGatewayException();
      }
      throw error;
    }
  }

  /** A malformed ID and another tenant's project both look missing. */
  #find(identity: Identity, id: string) {
    const parsed = projectIdSchema.safeParse(id);
    const project = parsed.success
      ? this.store.findForTenant(identity.tenantId, parsed.data)
      : undefined;
    if (project === undefined) {
      throw new NotFoundException();
    }
    return project;
  }
}
