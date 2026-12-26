/**
 * Formats a file size in bytes into a human-readable string (KB, MB, GB, etc.).
 * @param bytes - The file size in bytes.
 * @param decimals - The number of decimal places to display.
 * @returns A formatted string representing the file size.
 */
export const formatFileSize = (bytes: number, decimals = 2): string => {
   if (bytes === 0) return "0 Bytes";

   const k = 1024;
   const dm = decimals < 0 ? 0 : decimals;
   const sizes = ["Bytes", "KB", "MB", "GB", "TB", "PB", "EB", "ZB", "YB"];

   const i = Math.floor(Math.log(bytes) / Math.log(k));

   return (
      parseFloat((bytes / Math.pow(k, i)).toFixed(dm)).toString() +
      " " +
      sizes[i]
   );
};
