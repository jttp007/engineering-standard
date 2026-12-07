import { Injectable, type NestMiddleware, UnsupportedMediaTypeException } from "@nestjs/common";
import type { NextFunction, Request, Response } from "express";

/**
 * The JSON parser skips other media types, leaving no body; answer 415
 * instead of a misleading validation error. Thrown from Nest middleware, the
 * exception goes through the exception filters.
 */
@Injectable()
export class RequireJsonMiddleware implements NestMiddleware {
  use(req: Request, _res: Response, next: NextFunction): void {
    if (req.is("application/json") === false) {
      throw new UnsupportedMediaTypeException();
    }
    next();
  }
}
