import { type BlockAPI, default as EditorJS } from "@editorjs/editorjs";
import { logger } from "@kontext-tech/common";
import type { ArtifactAction } from "@kontext-tech/schema";

/**
 * Apply incremental notebook artifact actions to a live EditorJS instance.
 * Returns false when any action failed so the caller can force a full re-render.
 */
export async function applyNotebookActionsToEditor(
   editor: EditorJS,
   actions: ArtifactAction[]
): Promise<boolean> {
   let succeeded = true;

   const getBlockIndexSafe = (cid: string): number => {
      try {
         // Check existence first to avoid console console errors from getBlockIndex
         const block = editor.blocks.getById(cid);
         if (!block) return -1;
         return editor.blocks.getBlockIndex(cid);
      } catch {
         return -1;
      }
   };

   for (const action of actions) {
      try {
         switch (action.actionType) {
            case "upsertBlock": {
               const { cid, blockType, data, position } = action.payload;

               // Check if block exists
               const blockIndex = getBlockIndexSafe(cid);

               if (blockIndex !== -1) {
                  // 1. Check if type changed
                  const blockCount = editor.blocks.getBlocksCount();
                  const existingBlock =
                     blockIndex >= 0 && blockIndex < blockCount
                        ? editor.blocks.getBlockByIndex(blockIndex)
                        : null;

                  const currentType = (existingBlock as BlockAPI)?.name;

                  if (
                     existingBlock &&
                     currentType &&
                     currentType !== blockType
                  ) {
                     logger.debug(
                        `[NotebookEditor] Block type changed from ${currentType} to ${blockType}, replacing...`
                     );
                     editor.blocks.delete(blockIndex);
                     await editor.blocks.insert(
                        blockType,
                        data,
                        {},
                        position ?? blockIndex,
                        true,
                        false,
                        cid
                     );
                  } else {
                     // 2. Update data
                     try {
                        // Check if block exists before update to prevent errors
                        const currentIdx = getBlockIndexSafe(cid);
                        if (currentIdx !== -1) {
                           await editor.blocks.update(cid, data);
                        }
                     } catch (updateErr) {
                        // Ignore update errors as they can occur during rapid changes
                        logger.debug(
                           `[NotebookEditor] Checked failed update for block ${cid}:`,
                           updateErr
                        );
                     }

                     // 3. Update position if needed
                     if (position !== undefined && position !== null) {
                        const currentIdx = getBlockIndexSafe(cid);
                        if (currentIdx !== -1 && currentIdx !== position) {
                           const blockCount = editor.blocks.getBlocksCount();
                           const maxIndex = Math.max(0, blockCount - 1);
                           const nextIdx = Math.max(
                              0,
                              Math.min(position, maxIndex)
                           );

                           // Validate indices before calling move (EditorJS throws if out of bounds)
                           if (
                              currentIdx >= 0 &&
                              currentIdx < blockCount &&
                              nextIdx >= 0 &&
                              nextIdx < blockCount
                           ) {
                              try {
                                 // EditorJS: move(toIndex, fromIndex)
                                 editor.blocks.move(nextIdx, currentIdx);
                              } catch (moveErr) {
                                 console.warn(
                                    `[NotebookEditor] Move failed:`,
                                    moveErr
                                 );
                              }
                           }
                        }
                     }
                  }
               } else {
                  // New block
                  try {
                     await editor.blocks.insert(
                        blockType,
                        data,
                        {},
                        position ?? editor.blocks.getBlocksCount(),
                        true,
                        false,
                        cid
                     );
                  } catch (insertError) {
                     console.error(
                        `[NotebookEditor] Failed to insert block ${cid} (type: ${blockType}):`,
                        insertError
                     );
                  }
               }
               break;
            }
            case "patchBlockContent": {
               const { cid, field, value } = action.payload;
               if (!field) break;

               const blockIndex = getBlockIndexSafe(cid);

               const existingBlock =
                  blockIndex !== -1
                     ? editor.blocks.getBlockByIndex(blockIndex)
                     : null;

               if (existingBlock) {
                  try {
                     const currentData = await existingBlock.save();
                     if (currentData?.data) {
                        const idx = getBlockIndexSafe(cid);
                        if (idx !== -1) {
                           editor.blocks.update(cid, {
                              ...currentData.data,
                              [field]: value
                           });
                        }
                     }
                  } catch (err) {
                     console.error(
                        `[NotebookEditor] Failed to patch block ${cid}:`,
                        err
                     );
                  }
               } else {
                  console.warn(
                     `[NotebookEditor] Cannot patch block ${cid}: not found`
                  );
               }
               break;
            }
            case "removeBlock": {
               const { cid } = action.payload;
               const blockIndex = getBlockIndexSafe(cid);

               if (blockIndex !== -1) {
                  editor.blocks.delete(blockIndex);
               } else {
                  console.warn(
                     `[NotebookEditor] Cannot remove block ${cid}: not found`
                  );
               }
               break;
            }
            case "setBlockOutput": {
               // setBlockOutput is mostly for state, but some blocks (like SQL)
               // might need to refresh their UI if the output is passed in config.
               // For now, we update data to trigger block-internal re-renders.
               const { cid, outputs } = action.payload;

               const blockIndex = getBlockIndexSafe(cid);

               const existingBlock =
                  blockIndex !== -1
                     ? editor.blocks.getBlockByIndex(blockIndex)
                     : null;

               if (existingBlock) {
                  try {
                     const currentData = await existingBlock.save();
                     if (currentData?.data) {
                        const idx = getBlockIndexSafe(cid);
                        if (idx !== -1) {
                           editor.blocks.update(cid, {
                              ...currentData.data,
                              outputs
                           });
                        }
                     }
                  } catch (err) {
                     console.error(
                        `[NotebookEditor] Failed to set block output for ${cid}:`,
                        err
                     );
                  }
               }
               break;
            }
         }
      } catch (err) {
         console.error(
            "[NotebookEditor] Failed to apply incremental action:",
            action,
            err
         );
         // Force a full re-render on next structural change as recovery
         succeeded = false;
      }
   }

   return succeeded;
}
