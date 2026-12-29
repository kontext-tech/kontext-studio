import { formatFileSize } from "@kontext-tech/common";
import { formatDateTime, useTranslation } from "@kontext-tech/i18n";
import type { FileModel } from "@kontext-tech/schema";
import { GeneratedByTag } from "@kontext-tech/ui";
import { Descriptions, Space, Typography } from "antd";

const { Text } = Typography;

export interface FileDetailViewProps {
   file: FileModel;
}

const FileDetailView = ({ file }: FileDetailViewProps) => {
   const { t } = useTranslation("files");

   return (
      <Descriptions column={1} bordered>
         <Descriptions.Item label={t("detail.fileId")}>
            <Text copyable code>
               {file.id}
            </Text>
         </Descriptions.Item>
         <Descriptions.Item label={t("detail.name")}>
            {file.name}
         </Descriptions.Item>
         <Descriptions.Item label={t("detail.type")}>
            {file.fileType}
         </Descriptions.Item>
         <Descriptions.Item label={t("detail.contentType")}>
            {file.contentType || t("detail.unknown")}
         </Descriptions.Item>
         <Descriptions.Item label={t("detail.size")}>
            {formatFileSize(file.size || 0)}
         </Descriptions.Item>
         <Descriptions.Item label={t("detail.accessLevel")}>
            {file.accessLevel}
         </Descriptions.Item>
         <Descriptions.Item label={t("detail.owner")}>
            {file.ownerId ? (
               <Text copyable code>
                  {file.ownerId}
               </Text>
            ) : (
               <Text type="secondary">{t("detail.unknown")}</Text>
            )}
         </Descriptions.Item>
         <Descriptions.Item label={t("detail.createdDate")}>
            {file.dateCreated
               ? formatDateTime(file.dateCreated)
               : t("detail.unknown")}
         </Descriptions.Item>
         {file.provenance && file.provenance.origin !== "upload" && (
            <Descriptions.Item label={t("detail.generatedBy")}>
               <Space direction="vertical" size={4}>
                  <GeneratedByTag
                     origin={file.provenance.origin}
                     createdBy={file.provenance.createdBy}
                  />
                  {file.provenance.executionRunId && (
                     <Text type="secondary">
                        {t("detail.executionRun", {
                           id: file.provenance.executionRunId
                        })}
                     </Text>
                  )}
               </Space>
            </Descriptions.Item>
         )}
      </Descriptions>
   );
};

export default FileDetailView;
