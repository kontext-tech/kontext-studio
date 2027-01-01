import { z } from "zod";
export * from "./model-catalog.js";
export * from "./catalog.js";
import { ModelConnectionKindSchema } from "./model-catalog.js";

/**
 * Core Domain: Infrastructure
 */

export const CuratedModelSchema = z
   .object({
      canonicalModelId: z.string(),
      name: z.string(),
      description: z.string().nullable().optional(),
      maxTokens: z.number().int().nullable().optional(),
      contextWindow: z
         .number()
         .int()
         .nullable()
         .optional()
         .describe("Maximum input tokens the model's context window holds"),
      reasoningSupported: z.boolean().default(false),
      supportedConnectionKinds: z
         .array(z.lazy(() => ModelConnectionKindSchema))
         .default([]),
      providerModelAliases: z.record(z.string(), z.string()).default({})
   })
   .describe("Curated Model");

export type CuratedModel = z.infer<typeof CuratedModelSchema>;

// Export config schemas (culture info, file type configuration)
export * from "./config.js";
