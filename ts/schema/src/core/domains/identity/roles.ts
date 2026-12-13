/**
 * Identity Domain: User + Role Models
 *
 * Zod-first schema definitions for the identity model exposed by the host.
 */

import { z } from "zod";
import { UserNavModelSchema } from "./types.js";

// ============================================================================
// User + Role Combined Models
// ============================================================================

export const UserWithRolesModelSchema = UserNavModelSchema.extend({
   roles: z.array(z.string()).default([]),
   permissionClaims: z.array(z.string()).default([]),
   projectRoles: z.record(z.string(), z.array(z.string())).default({}),
   dateRegister: z.iso.datetime({ offset: true }).nullable().optional()
}).describe("User With Roles Model");

export type UserWithRolesModel = z.infer<typeof UserWithRolesModelSchema>;
