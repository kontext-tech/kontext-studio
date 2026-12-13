/**
 * Identity Domain: Authentication Models
 *
 * Zod-first schema definitions for authentication and authorization.
 */

import { z } from "zod";

// ============================================================================
// Authentication Response Models
// ============================================================================

export const AccessTokenResponseSchema = z
   .object({
      tokenType: z.string().nullable().optional(),
      accessToken: z.string(),
      expiresIn: z.number().int(),
      refreshToken: z.string()
   })
   .describe("Access Token Response");

export type AccessTokenResponse = z.infer<typeof AccessTokenResponseSchema>;
