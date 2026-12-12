const MODULE_NOT_FOUND_PATTERN =
   /No module named ['"]([A-Za-z_][A-Za-z0-9_.-]*)['"]/;

/**
 * The top-level module named by the first `ModuleNotFoundError` in *texts*.
 *
 * Python repeats the message in the traceback and in the error summary, so
 * scanning raw tool text is enough; callers surface an install action for the
 * returned module.
 */
export function findMissingPythonModule(
   ...texts: Array<string | null | undefined>
): string | null {
   for (const text of texts) {
      if (!text) {
         continue;
      }

      const match = MODULE_NOT_FOUND_PATTERN.exec(text);
      if (match) {
         const module = match[1].split(".")[0];
         if (module) {
            return module;
         }
      }
   }

   return null;
}

/** Import names whose pip distribution name is not just a `-`/`_` swap. */
const DISTRIBUTION_ALIASES: Record<string, string> = {
   bs4: "beautifulsoup4",
   cv2: "opencv-python",
   pil: "pillow",
   sklearn: "scikit-learn",
   yaml: "pyyaml"
};

/** pip's distribution name for a module. */
export function distributionSpecForModule(module: string): string {
   return (
      DISTRIBUTION_ALIASES[module.toLowerCase()] ?? module.replace(/_/g, "-")
   );
}
