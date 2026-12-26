const splitSegments = (value: string) =>
   value.split(/[\\/]+/).filter((segment) => segment.length > 0);

export const isSameOrAncestorFolder = (folder: string, target: string) => {
   const folderSegments = splitSegments(folder);
   const targetSegments = splitSegments(target);
   return (
      folderSegments.length > 0 &&
      folderSegments.length <= targetSegments.length &&
      folderSegments.every(
         (segment, index) =>
            segment.toLowerCase() === targetSegments[index]?.toLowerCase()
      )
   );
};

/** True when granting *folder* would also expose the managed storage root. */
export const folderContainsManagedStorage = (
   folder: string,
   storageRoot: string
) => {
   if (!storageRoot || folder === storageRoot) {
      return false;
   }
   return isSameOrAncestorFolder(folder, storageRoot);
};

/** Parent folder of a (usually file) path, keeping the root/volume separator. */
export const parentFolderOf = (filePath: string) => {
   const trimmed = filePath.replace(/[\\/]+$/, "");
   const separatorIndex = Math.max(
      trimmed.lastIndexOf("/"),
      trimmed.lastIndexOf("\\")
   );
   if (separatorIndex < 0) {
      return trimmed;
   }
   if (separatorIndex === 0) {
      return trimmed[0];
   }
   const parent = trimmed.slice(0, separatorIndex);
   return /^[A-Za-z]:$/.test(parent)
      ? parent + trimmed[separatorIndex]
      : parent;
};
