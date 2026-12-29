import {
   ClockCircleOutlined,
   FileTextOutlined,
   HistoryOutlined,
   RobotOutlined,
   TableOutlined
} from "@kontext-tech/icons";
import {
   formatDateTime,
   formatNumber,
   useTranslation
} from "@kontext-tech/i18n";
import type { DescriptionsProps } from "antd";
import { Descriptions, Empty, Space, Typography, theme } from "antd";

const { Text, Paragraph } = Typography;

export interface ProvenanceInfoProps {
   /** Notebook file ID that generated or owns the artifact. */
   notebookId?: string | null;
   /** Query session ID that produced the underlying data. */
   querySessionId?: string | null;
   /** AI chat session ID that generated the artifact. */
   chatSessionId?: string | null;
   /** SQL statement behind the artifact's data, when known. */
   sql?: string | null;
   /** Creation timestamp of the persisted artifact. */
   createdAt?: string | number | Date | null;
   /** Total rows in the full result row store, when materialized. */
   rowCount?: number | null;
   /** Additional descriptor rows (e.g. chart author/version/tags). */
   extraItems?: DescriptionsProps["items"];
   /** Optional title for the descriptions block. */
   title?: string;
}

const CopyableId: React.FC<{ value: string }> = ({ value }) => {
   const { t } = useTranslation("common");

   return (
      <Space size="small">
         <Text type="secondary" style={{ fontSize: 12 }}>
            {t("provenance.id")}
         </Text>
         <Text code copyable={{ text: value }}>
            {value}
         </Text>
      </Space>
   );
};

/**
 * ProvenanceInfo - Renders generation provenance metadata for persisted
 * artifacts (charts and `.dt` data tables) so users can trace an artifact back
 * to the notebook, query session, or AI chat session that produced it.
 */
const ProvenanceInfo: React.FC<ProvenanceInfoProps> = ({
   notebookId,
   querySessionId,
   chatSessionId,
   sql,
   createdAt,
   rowCount,
   extraItems,
   title
}) => {
   const { t } = useTranslation("common");
   const { token } = theme.useToken();

   const items: NonNullable<DescriptionsProps["items"]> = [
      ...(notebookId
         ? [
              {
                 key: "notebookId",
                 label: (
                    <Space size="small">
                       <FileTextOutlined />
                       {t("provenance.notebook")}
                    </Space>
                 ),
                 children: <CopyableId value={notebookId} />
              }
           ]
         : []),
      ...(querySessionId
         ? [
              {
                 key: "querySessionId",
                 label: (
                    <Space size="small">
                       <TableOutlined />
                       {t("provenance.querySession")}
                    </Space>
                 ),
                 children: <CopyableId value={querySessionId} />
              }
           ]
         : []),
      ...(chatSessionId
         ? [
              {
                 key: "chatSessionId",
                 label: (
                    <Space size="small">
                       <RobotOutlined />
                       {t("provenance.aiSession")}
                    </Space>
                 ),
                 children: <CopyableId value={chatSessionId} />
              }
           ]
         : []),
      ...(rowCount !== null && rowCount !== undefined
         ? [
              {
                 key: "rowCount",
                 label: (
                    <Space size="small">
                       <TableOutlined />
                       {t("provenance.rows")}
                    </Space>
                 ),
                 children: <Text>{formatNumber(rowCount)}</Text>
              }
           ]
         : []),
      ...(createdAt
         ? [
              {
                 key: "createdAt",
                 label: (
                    <Space size="small">
                       <ClockCircleOutlined />
                       {t("provenance.generated")}
                    </Space>
                 ),
                 children: <Text>{formatDateTime(createdAt)}</Text>
              }
           ]
         : []),
      ...(extraItems ?? [])
   ];

   const hasProvenance =
      items.length > 0 || (sql !== null && sql !== undefined && sql !== "");

   if (!hasProvenance) {
      return <Empty description={t("provenance.empty")} />;
   }

   return (
      <Space orientation="vertical" size="middle" style={{ width: "100%" }}>
         {items.length > 0 && (
            <Descriptions
               column={1}
               size="small"
               bordered
               title={title ?? t("provenance.title")}
               items={items}
            />
         )}

         {sql !== null && sql !== undefined && sql !== "" && (
            <div>
               <Space align="center" style={{ marginBottom: token.marginXS }}>
                  <HistoryOutlined style={{ color: token.colorPrimary }} />
                  <Text strong>{t("provenance.sql")}</Text>
               </Space>
               <Paragraph
                  style={{
                     margin: 0,
                     padding: token.paddingSM,
                     background: token.colorFillTertiary,
                     borderRadius: token.borderRadiusSM,
                     fontFamily: "monospace",
                     whiteSpace: "pre-wrap",
                     wordBreak: "break-word"
                  }}
               >
                  {sql}
               </Paragraph>
            </div>
         )}
      </Space>
   );
};

export default ProvenanceInfo;
