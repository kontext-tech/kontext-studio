import {
   CloseOutlined,
   DownOutlined,
   RightOutlined
} from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import type { Artifact } from "@kontext-tech/schema";
import { ArtifactType } from "@kontext-tech/schema";
import { Button, Card, Flex, Typography, theme } from "antd";
import React from "react";
import { useChatSessionStore } from "../stores/chatSessionStore";
import ArtifactTypeIcon, { getArtifactTypeLabelKey } from "./ArtifactTypeIcon";

const { Text } = Typography;

export interface ArtifactsSidebarRenderParams {
   artifact: Artifact;
   onTitleChange: (title: string) => void;
}

export interface ArtifactsSidebarProps {
   artifacts: Artifact[];
   onRemoveArtifact?: (artifactId: string) => void;
   renderArtifactContent: (
      params: ArtifactsSidebarRenderParams
   ) => React.ReactNode;
}

const GROUP_ORDER: ArtifactType[] = [
   ArtifactType.Notebook,
   ArtifactType.Chart,
   ArtifactType.DataTable,
   ArtifactType.Image
];

const ArtifactsSidebar: React.FC<ArtifactsSidebarProps> = ({
   artifacts,
   onRemoveArtifact,
   renderArtifactContent
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");
   const [titleOverrides, setTitleOverrides] = React.useState<
      Record<string, string>
   >({});
   const [collapsedGroups, setCollapsedGroups] = React.useState<
      Record<string, boolean>
   >({});
   const activeArtifactId = useChatSessionStore(
      (state) => state.activeArtifactId
   );
   const setActiveArtifact = useChatSessionStore(
      (state) => state.setActiveArtifact
   );
   const chromeRowHeight = "var(--app-chrome-row-height, 56px)";

   const activeArtifact =
      artifacts.find((artifact) => artifact.artifactId === activeArtifactId) ??
      artifacts[0] ??
      null;
   const effectiveActiveId = activeArtifact?.artifactId ?? null;

   React.useEffect(() => {
      if (activeArtifact && activeArtifactId !== activeArtifact.artifactId) {
         setActiveArtifact(activeArtifact.artifactId);
      }
   }, [activeArtifact, activeArtifactId, setActiveArtifact]);

   const groups = React.useMemo(() => {
      const byType = new Map<string, Artifact[]>();
      for (const artifact of artifacts) {
         const type = artifact.artifactType || "Artifact";
         const items = byType.get(type);
         if (items) {
            items.push(artifact);
         } else {
            byType.set(type, [artifact]);
         }
      }
      const ordered: Array<{ type: string; items: Artifact[] }> = [];
      for (const type of GROUP_ORDER) {
         const items = byType.get(type);
         if (items) {
            ordered.push({ type, items });
            byType.delete(type);
         }
      }
      for (const [type, items] of byType) {
         ordered.push({ type, items });
      }
      return ordered;
   }, [artifacts]);

   const getTitle = (artifact: Artifact): string =>
      titleOverrides[artifact.artifactId] ||
      artifact.title ||
      t(getArtifactTypeLabelKey(artifact.artifactType));

   const updateTitle = React.useCallback(
      (artifactId: string, title: string) => {
         setTitleOverrides((previous) =>
            previous[artifactId] === title
               ? previous
               : { ...previous, [artifactId]: title }
         );
      },
      []
   );

   return (
      <Flex
         vertical
         style={{
            height: "100%",
            overflow: "hidden"
         }}
      >
         <Flex
            align="center"
            gap={8}
            style={{
               minHeight: chromeRowHeight,
               padding: `0 ${token.paddingXS}px`,
               borderBottom: `1px solid ${token.colorBorderSecondary}`,
               flexShrink: 0
            }}
         >
            {activeArtifact ? (
               <Flex align="center" gap={8} style={{ minWidth: 0, flex: 1 }}>
                  <ArtifactTypeIcon
                     type={activeArtifact.artifactType as ArtifactType}
                  />
                  <Text
                     strong
                     data-testid="artifact-panel-active-title"
                     title={getTitle(activeArtifact)}
                     style={{
                        minWidth: 0,
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                        fontSize: token.fontSize
                     }}
                  >
                     {getTitle(activeArtifact)}
                  </Text>
               </Flex>
            ) : (
               <Text strong style={{ fontSize: token.fontSize }}>
                  {t("artifacts.panelTitle")}
               </Text>
            )}
         </Flex>

         {artifacts.length === 0 ? (
            <div style={{ padding: 12, flexShrink: 0 }}>
               <Card size="small">
                  <Text type="secondary" style={{ textAlign: "center" }}>
                     {t("artifacts.empty")}
                  </Text>
               </Card>
            </div>
         ) : (
            <Flex style={{ flex: 1, minHeight: 0, overflow: "hidden" }}>
               <div
                  style={{
                     width: 240,
                     flexShrink: 0,
                     borderRight: `1px solid ${token.colorBorderSecondary}`,
                     overflowY: "auto",
                     padding: "6px 4px"
                  }}
               >
                  {groups.map(({ type, items }) => {
                     const collapsed = Boolean(collapsedGroups[type]);
                     const typeLabel = t(getArtifactTypeLabelKey(type));
                     return (
                        <div key={type} style={{ marginBottom: 6 }}>
                           <button
                              type="button"
                              aria-expanded={!collapsed}
                              onClick={() =>
                                 setCollapsedGroups((previous) => ({
                                    ...previous,
                                    [type]: !collapsed
                                 }))
                              }
                              style={{
                                 display: "flex",
                                 alignItems: "center",
                                 gap: 6,
                                 width: "100%",
                                 padding: "4px 6px",
                                 border: "none",
                                 background: "transparent",
                                 cursor: "pointer",
                                 color: token.colorTextSecondary,
                                 fontSize: token.fontSizeSM
                              }}
                           >
                              {collapsed ? (
                                 <RightOutlined style={{ fontSize: "10px" }} />
                              ) : (
                                 <DownOutlined style={{ fontSize: "10px" }} />
                              )}
                              <span
                                 style={{
                                    flex: 1,
                                    textAlign: "left",
                                    fontWeight: 600
                                 }}
                              >
                                 {typeLabel}
                              </span>
                              <span>{items.length}</span>
                           </button>
                           {!collapsed &&
                              items.map((artifact) => {
                                 const active =
                                    artifact.artifactId === effectiveActiveId;
                                 const title = getTitle(artifact);
                                 return (
                                    <div
                                       key={artifact.artifactId}
                                       style={{
                                          display: "flex",
                                          alignItems: "center",
                                          borderRadius: token.borderRadiusSM,
                                          backgroundColor: active
                                             ? token.colorFillSecondary
                                             : "transparent",
                                          marginBottom: 2
                                       }}
                                    >
                                       <button
                                          type="button"
                                          aria-current={
                                             active ? "true" : undefined
                                          }
                                          onClick={() =>
                                             setActiveArtifact(
                                                artifact.artifactId
                                             )
                                          }
                                          title={title}
                                          style={{
                                             display: "flex",
                                             alignItems: "center",
                                             gap: 8,
                                             flex: 1,
                                             minWidth: 0,
                                             padding: "6px 8px",
                                             border: "none",
                                             background: "transparent",
                                             cursor: "pointer",
                                             textAlign: "left",
                                             color: token.colorText,
                                             fontSize: token.fontSizeSM
                                          }}
                                       >
                                          <ArtifactTypeIcon
                                             type={
                                                artifact.artifactType as ArtifactType
                                             }
                                          />
                                          <span
                                             style={{
                                                overflow: "hidden",
                                                textOverflow: "ellipsis",
                                                whiteSpace: "nowrap",
                                                flex: 1
                                             }}
                                          >
                                             {title}
                                          </span>
                                       </button>
                                       {onRemoveArtifact && (
                                          <Button
                                             type="text"
                                             size="small"
                                             icon={<CloseOutlined />}
                                             title={t("artifacts.remove")}
                                             onClick={() =>
                                                onRemoveArtifact(
                                                   artifact.artifactId
                                                )
                                             }
                                             style={{
                                                marginRight: 2,
                                                flexShrink: 0
                                             }}
                                          />
                                       )}
                                    </div>
                                 );
                              })}
                        </div>
                     );
                  })}
               </div>

               <div
                  style={{
                     flex: 1,
                     minWidth: 0,
                     height: "100%",
                     overflow: "hidden",
                     display: "flex",
                     flexDirection: "column"
                  }}
               >
                  {activeArtifact &&
                     renderArtifactContent({
                        artifact: activeArtifact,
                        onTitleChange: (title) =>
                           updateTitle(activeArtifact.artifactId, title)
                     })}
               </div>
            </Flex>
         )}
      </Flex>
   );
};

export default ArtifactsSidebar;
