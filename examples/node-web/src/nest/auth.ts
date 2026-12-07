import {
  type CanActivate,
  createParamDecorator,
  type ExecutionContext,
  Inject,
  Injectable,
  SetMetadata,
  UnauthorizedException,
} from "@nestjs/common";
import { Reflector } from "@nestjs/core";
import type { Request } from "express";

import { authenticate, type Identity } from "../shared/auth.ts";
import { APP_CONFIG, type NestAppConfig } from "./config.ts";

const IS_PUBLIC = "app:isPublic";

/** Opts a handler or controller out of the global authentication guard. */
export const Public = (): MethodDecorator & ClassDecorator => SetMetadata(IS_PUBLIC, true);

type AuthenticatedRequest = Request & { identity?: Identity };

/**
 * Registered as APP_GUARD, so every route requires a token unless it is
 * marked @Public(): a new route is protected without anyone remembering to.
 */
@Injectable()
export class BearerAuthGuard implements CanActivate {
  constructor(
    private readonly reflector: Reflector,
    @Inject(APP_CONFIG) private readonly config: NestAppConfig,
  ) {}

  canActivate(context: ExecutionContext): boolean {
    const isPublic = this.reflector.getAllAndOverride<boolean | undefined>(IS_PUBLIC, [
      context.getHandler(),
      context.getClass(),
    ]);
    if (isPublic === true) {
      return true;
    }
    const request = context.switchToHttp().getRequest<AuthenticatedRequest>();
    const identity = authenticate(request.headers.authorization, this.config.tokens);
    if (identity === undefined) {
      throw new UnauthorizedException();
    }
    request.identity = identity;
    return true;
  }
}

export const CurrentIdentity = createParamDecorator(
  (_data: unknown, context: ExecutionContext): Identity => {
    const identity = context.switchToHttp().getRequest<AuthenticatedRequest>().identity;
    if (identity === undefined) {
      throw new Error("@CurrentIdentity() used on a public route");
    }
    return identity;
  },
);
