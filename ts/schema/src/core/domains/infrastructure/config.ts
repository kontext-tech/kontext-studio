import { z } from "zod";

/**
 * File Type Configuration - defines allowed file types and content types
 */
import { FileFormatTypeSchema } from "../base/types.js";

export const FileTypeConfigurationSchema = z
   .object({
      fileExtension: z.string(),
      fileFormatType: z.lazy(() => FileFormatTypeSchema),
      allowedContentTypes: z.array(z.string())
   })
   .describe("File Type Configuration model from Kontext API");

export type FileTypeConfiguration = z.infer<typeof FileTypeConfigurationSchema>;
