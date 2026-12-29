import { Welcome } from "@ant-design/x";
import { RobotOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { theme } from "antd";
import React from "react";

const ChatWelcome = () => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");

   const gradientStyle = {
      ["--gradient-start"]: token.colorPrimary,
      ["--gradient-end"]: token.colorInfo
   } as unknown as React.CSSProperties;

   return (
      <div
         style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: "16px"
         }}
      >
         <Welcome
            variant="borderless"
            icon={
               <span className="gradient-text" style={gradientStyle}>
                  <RobotOutlined
                     className="gradient-text"
                     style={{ fontSize: "48px" }}
                  />
               </span>
            }
            title={t("welcome.title")}
            description={t("welcome.description")}
         />
      </div>
   );
};

export default ChatWelcome;
