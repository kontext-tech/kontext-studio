import { CopyOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { useNotebookStore } from "@notebook/stores/notebookStore";
import {
   Button,
   Input,
   Popover,
   Space,
   Tag,
   Tooltip,
   Typography,
   theme
} from "antd";
import React from "react";
import { findSqlAliasError, sqlLoadDataSnippet } from "../../utils/sqlAlias";

/**
 * Notebook-scope alias chip for SQL block results: shows the alias the
 * block's results are loadable by (`await kontext.load_data("df_1")`),
 * offers copy-to-clipboard of the exact snippet and a rename popover with
 * pattern/uniqueness validation. Renders nothing while no alias is bound
 * (Jupyter semantics: a name exists once the block saved results).
 */
export const SqlAliasTag = ({
   alias,
   blockId,
   instanceId,
   readonly,
   onCommit
}: {
   alias: string | undefined;
   blockId: string;
   instanceId: string;
   readonly: boolean;
   onCommit: (alias: string | undefined) => void;
}) => {
   const { t } = useTranslation("notebook");
   const { token } = theme.useToken();
   const [open, setOpen] = React.useState(false);
   const [draft, setDraft] = React.useState(alias ?? "");
   const [error, setError] = React.useState<string | null>(null);

   if (!alias) {
      return null;
   }

   const commit = () => {
      const trimmed = draft.trim();
      if (!trimmed) {
         onCommit(undefined);
         setOpen(false);
         setError(null);
         return;
      }
      const documentBlocks =
         useNotebookStore.getState().instances[instanceId]?.document?.blocks ??
         [];
      const aliasError = findSqlAliasError(trimmed, documentBlocks, blockId);
      if (aliasError) {
         setError(aliasError);
         return;
      }
      onCommit(trimmed);
      setOpen(false);
      setError(null);
   };

   const copySnippet = async () => {
      try {
         await navigator.clipboard?.writeText(sqlLoadDataSnippet(alias));
      } catch {
         // Clipboard may be unavailable (permissions/jsdom); ignore silently.
      }
   };

   return (
      <Space.Compact>
         <Popover
            open={open}
            trigger={readonly ? [] : "click"}
            onOpenChange={(nextOpen) => {
               setOpen(nextOpen);
               if (nextOpen) {
                  setDraft(alias);
                  setError(null);
               }
            }}
            title={t("sqlBlock.alias.popoverTitle")}
            content={
               <div
                  style={{
                     display: "flex",
                     flexDirection: "column",
                     gap: 6,
                     width: 260
                  }}
               >
                  <Input
                     size="small"
                     value={draft}
                     onChange={(event) => setDraft(event.target.value)}
                     onPressEnter={commit}
                     placeholder={t("sqlBlock.alias.placeholder")}
                     data-testid="sql-alias-input"
                  />
                  {error && (
                     <Typography.Text type="danger" style={{ fontSize: 12 }}>
                        {error}
                     </Typography.Text>
                  )}
                  <Button
                     size="small"
                     type="primary"
                     onClick={commit}
                     data-testid="sql-alias-save"
                  >
                     {t("sqlBlock.alias.save")}
                  </Button>
               </div>
            }
         >
            <Tag
               data-testid="sql-alias-tag"
               color="geekblue"
               style={{
                  fontFamily: token.fontFamilyCode,
                  cursor: readonly ? "default" : "pointer",
                  marginInlineEnd: 0
               }}
            >
               {alias}
            </Tag>
         </Popover>
         <Tooltip
            title={t("sqlBlock.alias.copyTooltip", {
               snippet: sqlLoadDataSnippet(alias)
            })}
         >
            <Button
               type="text"
               size="small"
               icon={<CopyOutlined />}
               onClick={copySnippet}
               style={{ minWidth: 0 }}
               aria-label={t("sqlBlock.alias.copyAria")}
            />
         </Tooltip>
      </Space.Compact>
   );
};
