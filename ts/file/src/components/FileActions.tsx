import {
   DeleteOutlined,
   DownloadOutlined,
   EyeOutlined,
   InfoCircleOutlined
} from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { type FileModel } from "@kontext-tech/schema";
import { Button, Space, Tooltip } from "antd";
import { isImageResource } from "../utils/fileUtils";

export interface FileActionsProps {
   file: FileModel;
   onDownload: (file: FileModel) => void;
   onPreview?: (file: FileModel) => void;
   onViewDetails?: (file: FileModel) => void;
   onDelete?: (file: FileModel) => void;
   showPreview?: boolean;
   showViewDetails?: boolean;
   showDelete?: boolean;
   size?: "small" | "middle" | "large";
   canDownload?: boolean;
   canViewDetails?: boolean;
   canDelete?: boolean;
   downloadDisabledReason?: string;
   viewDetailsDisabledReason?: string;
   deleteDisabledReason?: string;
}

const FileActions = ({
   file,
   onDownload,
   onPreview,
   onViewDetails,
   onDelete,
   showPreview = true,
   showViewDetails = false,
   showDelete = false,
   size = "small",
   canDownload,
   canViewDetails,
   canDelete,
   downloadDisabledReason,
   viewDetailsDisabledReason,
   deleteDisabledReason
}: FileActionsProps) => {
   const { t } = useTranslation("files");
   const showPreviewButton = showPreview && isImageResource(file) && onPreview;
   const resolvedCanDownload = canDownload ?? true;
   const resolvedCanViewDetails = canViewDetails ?? true;
   const resolvedCanDelete = canDelete ?? true;

   return (
      <Space size="small">
         {showPreviewButton && (
            <Button
               size={size}
               icon={<EyeOutlined />}
               onClick={() => onPreview(file)}
               type="text"
               title={t("actions.preview")}
            />
         )}
         {!isImageResource(file) && (
            <Tooltip
               title={
                  !resolvedCanDownload
                     ? downloadDisabledReason ||
                       t("actions.downloadUnavailable")
                     : undefined
               }
            >
               <Button
                  size={size}
                  icon={<DownloadOutlined />}
                  onClick={() => onDownload(file)}
                  type="text"
                  title={t("actions.download")}
                  disabled={!resolvedCanDownload}
               />
            </Tooltip>
         )}
         {showViewDetails && onViewDetails && (
            <Tooltip
               title={
                  !resolvedCanViewDetails
                     ? viewDetailsDisabledReason ||
                       t("actions.detailsUnavailable")
                     : undefined
               }
            >
               <Button
                  size={size}
                  icon={<InfoCircleOutlined />}
                  onClick={() => onViewDetails(file)}
                  type="text"
                  title={t("actions.viewDetails")}
                  disabled={!resolvedCanViewDetails}
               />
            </Tooltip>
         )}
         {showDelete && onDelete && (
            <Tooltip
               title={
                  !resolvedCanDelete
                     ? deleteDisabledReason || t("actions.deleteUnavailable")
                     : undefined
               }
            >
               <Button
                  size={size}
                  icon={<DeleteOutlined />}
                  onClick={() => onDelete(file)}
                  type="text"
                  title={t("actions.deleteFile")}
                  danger
                  disabled={!resolvedCanDelete}
               />
            </Tooltip>
         )}
      </Space>
   );
};

export default FileActions;
