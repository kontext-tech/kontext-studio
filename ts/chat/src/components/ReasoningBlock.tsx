import { Think } from "@ant-design/x";
import { SparklesOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { theme } from "antd";
import React, { useEffect, useRef, useState } from "react";

export interface ReasoningBlockProps {
   content: string;
   active: boolean;
   nested?: boolean;
}

const ReasoningBlock: React.FC<ReasoningBlockProps> = ({
   content,
   active,
   nested = false
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");
   const [expanded, setExpanded] = useState(active);
   const previousActiveRef = useRef(active);

   useEffect(() => {
      if (previousActiveRef.current === active) {
         return;
      }
      previousActiveRef.current = active;
      setExpanded(active);
   }, [active]);

   return (
      <Think
         style={{ marginBottom: nested ? 8 : 12 }}
         icon={<SparklesOutlined />}
         title={
            active
               ? t("messageSegments.thinking")
               : t("messageSegments.reasoning")
         }
         loading={active}
         expanded={expanded}
         onExpand={(nextExpanded) => setExpanded(nextExpanded)}
      >
         <div
            style={{
               whiteSpace: "pre-wrap",
               wordBreak: "break-word",
               opacity: 0.8,
               fontSize: token.fontSizeSM,
               lineHeight: 1.5
            }}
         >
            {content}
         </div>
      </Think>
   );
};

export default ReasoningBlock;
