import { useTranslation } from "@kontext-tech/i18n";
import {
   EditOutlined,
   ExportOutlined,
   EyeOutlined,
   ImportOutlined,
   MoreOutlined,
   PanelRightCloseOutlined,
   PanelRightOpenOutlined,
   PrinterOutlined,
   SettingOutlined
} from "@kontext-tech/icons";
import {
   Button,
   Checkbox,
   Dropdown,
   Flex,
   Input,
   Space,
   Tooltip,
   theme
} from "antd";
import type React from "react";

export interface NotebookEditorHeaderProps {
   titleValue: string;
   fallbackTitle: string;
   readonly: boolean;
   effectivePreviewMode: boolean;
   isEditorLoading: boolean;
   isTitleHovered: boolean;
   showSaveButton: boolean;
   isDirty: boolean;
   saveButtonIcon: React.ReactNode;
   saveButtonText: string;
   showEditToggleButton: boolean;
   isEditButtonDisabled: boolean;
   rightPanelOpen: boolean;
   sidebarMode: "sidebar" | "popup";
   onTitleChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
   onTitleBlur: () => void;
   onTitleHoverChange: (hovered: boolean) => void;
   onSave: () => void;
   onPreviewToggle: () => void;
   onPrint: () => void;
   onToggleRightPanel: () => void;
   onOpenMetadata: () => void;
   onImport: () => void;
   onExport: () => void;
   onSidebarModeChange: (mode: "sidebar" | "popup") => void;
}

export const NotebookEditorHeader: React.FC<NotebookEditorHeaderProps> = ({
   titleValue,
   fallbackTitle,
   readonly,
   effectivePreviewMode,
   isEditorLoading,
   isTitleHovered,
   showSaveButton,
   isDirty,
   saveButtonIcon,
   saveButtonText,
   showEditToggleButton,
   isEditButtonDisabled,
   rightPanelOpen,
   sidebarMode,
   onTitleChange,
   onTitleBlur,
   onTitleHoverChange,
   onSave,
   onPreviewToggle,
   onPrint,
   onToggleRightPanel,
   onOpenMetadata,
   onImport,
   onExport,
   onSidebarModeChange
}) => {
   const { t } = useTranslation("notebook");
   const { token } = theme.useToken();

   return (
      <Flex
         style={{
            background: token.colorBgContainer,
            minHeight: "var(--app-chrome-row-height, 56px)",
            padding: "0 var(--app-page-content-padding, 24px)",
            borderBottom: `1px solid ${token.colorBorder}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            position: "sticky",
            top: 0,
            zIndex: 100,
            gap: token.paddingSM
         }}
      >
         <div style={{ display: "flex", alignItems: "center", flex: 1 }}>
            {readonly || effectivePreviewMode ? (
               <div
                  style={{
                     fontSize: "16px",
                     fontWeight: 600,
                     padding: "4px 8px",
                     marginRight: "16px",
                     flex: 1,
                     minWidth: 0,
                     color: token.colorText,
                     overflow: "hidden",
                     textOverflow: "ellipsis",
                     whiteSpace: "nowrap"
                  }}
               >
                  {titleValue || fallbackTitle}
               </div>
            ) : (
               <Input
                  value={titleValue}
                  onChange={onTitleChange}
                  onBlur={onTitleBlur}
                  onPressEnter={(e) => (e.target as HTMLInputElement).blur()}
                  placeholder={fallbackTitle}
                  disabled={readonly}
                  onMouseEnter={() => onTitleHoverChange(true)}
                  onMouseLeave={() => onTitleHoverChange(false)}
                  style={{
                     fontSize: "16px",
                     fontWeight: 600,
                     border: "none",
                     boxShadow: "none",
                     padding: "4px 8px",
                     marginRight: "16px",
                     borderRadius: token.borderRadius,
                     flex: 1,
                     minWidth: 0,
                     color: token.colorText,
                     transition: "background-color 0.2s ease-in-out",
                     backgroundColor:
                        isTitleHovered && !readonly
                           ? token.colorBgTextHover
                           : "transparent",
                     overflow: "hidden",
                     textOverflow: "ellipsis",
                     whiteSpace: "nowrap"
                  }}
               />
            )}
         </div>
         <Space size="middle">
            {showSaveButton && (
               <Button
                  icon={saveButtonIcon}
                  type="primary"
                  onClick={onSave}
                  disabled={isEditorLoading || !isDirty}
               >
                  {saveButtonText}
               </Button>
            )}

            <Space size={4}>
               {showEditToggleButton && (
                  <Tooltip
                     title={
                        effectivePreviewMode
                           ? t("editor.switchToEditMode")
                           : t("editor.switchToPreviewMode")
                     }
                  >
                     <Button
                        icon={
                           effectivePreviewMode ? (
                              <EditOutlined />
                           ) : (
                              <EyeOutlined />
                           )
                        }
                        type="text"
                        onClick={onPreviewToggle}
                        disabled={isEditButtonDisabled}
                        style={{ border: "none" }}
                     />
                  </Tooltip>
               )}
               {effectivePreviewMode && (
                  <Tooltip title={t("editor.printOrSavePdf")}>
                     <Button
                        type="text"
                        icon={<PrinterOutlined />}
                        onClick={onPrint}
                        disabled={isEditorLoading}
                        style={{ border: "none" }}
                     />
                  </Tooltip>
               )}
               {!effectivePreviewMode && sidebarMode === "sidebar" && (
                  <Tooltip
                     title={
                        rightPanelOpen
                           ? t("editor.closeSidebar")
                           : t("editor.openSidebar")
                     }
                  >
                     <Button
                        type="text"
                        icon={
                           rightPanelOpen ? (
                              <PanelRightCloseOutlined />
                           ) : (
                              <PanelRightOpenOutlined />
                           )
                        }
                        onClick={() => onToggleRightPanel()}
                        style={{ border: "none" }}
                     />
                  </Tooltip>
               )}
               {!effectivePreviewMode && sidebarMode === "popup" && (
                  <Tooltip title={t("editor.notebookSettings")}>
                     <Button
                        type="text"
                        icon={<SettingOutlined />}
                        onClick={() => onOpenMetadata()}
                        style={{ border: "none" }}
                     />
                  </Tooltip>
               )}
               {!effectivePreviewMode && (
                  <Dropdown
                     menu={{
                        items: [
                           {
                              key: "import-notebook",
                              label: t("editor.importNotebook"),
                              icon: <ImportOutlined />,
                              onClick: onImport,
                              disabled: isEditorLoading || readonly
                           },
                           {
                              key: "toggle-sidebar-mode",
                              label: (
                                 <Checkbox
                                    checked={sidebarMode === "sidebar"}
                                    onChange={(e) =>
                                       onSidebarModeChange(
                                          e.target.checked ? "sidebar" : "popup"
                                       )
                                    }
                                 >
                                    {t("editor.dockSidebar")}
                                 </Checkbox>
                              )
                           },
                           {
                              type: "divider"
                           },
                           {
                              key: "export-notebook",
                              label: t("editor.exportNotebook"),
                              icon: <ExportOutlined />,
                              onClick: onExport,
                              disabled: isEditorLoading || readonly
                           }
                        ]
                     }}
                     trigger={["click"]}
                     placement="bottomRight"
                  >
                     <Button
                        type="text"
                        icon={<MoreOutlined />}
                        disabled={isEditorLoading}
                        style={{ border: "none" }}
                     />
                  </Dropdown>
               )}
            </Space>
         </Space>
      </Flex>
   );
};
