/**
 * Base Zod schemas for notebook blocks
 */

import { z } from "zod";

// ============================================================================
// Notebook Block Type Enum
// ============================================================================

export const NotebookBlockTypeSchema = z
   .enum([
      "paragraph",
      "header",
      "list",
      "code",
      "quote",
      "table",
      "delimiter",
      "image",
      "sql",
      "mermaid",
      "chart"
   ])
   .describe("Supported notebook block types");

export type NotebookBlockType = z.infer<typeof NotebookBlockTypeSchema>;
export const NotebookBlockType = NotebookBlockTypeSchema.enum;

// ============================================================================
// Base Block Schema
// ============================================================================

export const BaseBlockSchema = z
   .object({
      type: z.string().describe("Block type identifier"),
      id: z.guid().describe("Unique identifier for the block (UUID format)")
   })
   .describe("Base schema for all notebook blocks");

// ============================================================================
// Notebook Metadata Schema
// ============================================================================

export const NotebookMetadataSchema = z
   .object({
      description: z.string().optional().describe("Document description"),
      languageCode: z
         .string()
         .optional()
         .describe("Document language code (ISO 639-1)"),
      tags: z
         .array(z.string())
         .optional()
         .describe("Document tags for categorization"),
      keyWords: z.string().optional().describe("Article keywords"),
      imageUrl: z.string().optional().describe("Article image URL"),
      isPublished: z
         .boolean()
         .optional()
         .describe("Whether the article is published")
   })
   .describe("Optional document metadata");

export const NotebookDocumentMetadataSchema = NotebookMetadataSchema;
export type NotebookDocumentMetadata = z.infer<
   typeof NotebookDocumentMetadataSchema
>;

// ============================================================================
// Type Exports
// ============================================================================

export type NotebookMetadata = z.infer<typeof NotebookMetadataSchema>;
// Re-export types from core for use in notebook package
// Note: We don't export these from index.ts to avoid collisions with @kontext-tech/schema core exports
