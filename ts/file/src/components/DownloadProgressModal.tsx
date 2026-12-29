import { useTranslation } from "@kontext-tech/i18n";
import { Modal, Progress } from "antd";

export interface DownloadProgressModalProps {
   open: boolean;
   progress: number;
   fileName?: string;
   onCancel?: () => void;
}

const DownloadProgressModal = ({
   open,
   progress,
   fileName,
   onCancel
}: DownloadProgressModalProps) => {
   const { t } = useTranslation("files");
   const resolvedFileName = fileName ?? t("downloadProgress.defaultFileName");

   return (
      <Modal
         title={t("downloadProgress.title", { fileName: resolvedFileName })}
         open={open}
         footer={null}
         onCancel={onCancel}
         closable={!!onCancel}
         centered
      >
         <Progress
            percent={Math.round(progress * 100)}
            status={progress < 1 ? "active" : "success"}
         />
      </Modal>
   );
};

export default DownloadProgressModal;
