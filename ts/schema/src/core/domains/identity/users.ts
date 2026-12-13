/**
 * Identity Domain: User Models
 *
 * Zod-first schema definitions for user management.
 */

import { z } from "zod";

// ============================================================================
// User Request Models
// ============================================================================

export const UpdateUserProfileRequestSchema = z
   .object({
      firstName: z
         .string()
         .min(1, "First name is required")
         .max(100, "First name must not exceed 100 characters")
         .regex(
            /^[a-zA-ZÀ-ÿ][-'a-zA-ZÀ-ÿ ]{1,}$/,
            "First name must start with a letter and can only contain letters, hyphens, apostrophes and spaces"
         ),
      lastName: z
         .string()
         .max(100, "Last name must not exceed 100 characters")
         .regex(
            /^[a-zA-ZÀ-ÿ][-'a-zA-ZÀ-ÿ ]{0,}$/,
            "Last name must start with a letter and can only contain letters, hyphens, apostrophes and spaces"
         )
         .nullable()
         .optional(),
      preferredLanguageCode: z
         .string()
         .max(16, "Language code must not exceed 16 characters")
         .regex(
            /^[a-zA-Z]{2,3}(-[a-zA-Z]{2,8})*$/,
            "Invalid language code format"
         )
         .nullable()
         .optional()
   })
   .describe("Update User Profile Request");

export type UpdateUserProfileRequest = z.infer<
   typeof UpdateUserProfileRequestSchema
>;
