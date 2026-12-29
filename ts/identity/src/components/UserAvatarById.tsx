import { UserOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { Avatar, Tooltip } from "antd";
import React from "react";

export interface UserAvatarByIdProps {
   userId: string;
   size?: number | "large" | "small" | "default";
   showTooltip?: boolean;
   tooltipText?: string;
}

const UserAvatarById: React.FC<UserAvatarByIdProps> = ({
   size = "default",
   showTooltip = false,
   tooltipText
}) => {
   const { t } = useTranslation("common");
   const resolvedTooltipText = tooltipText ?? t("user.default");
   const avatarElement = (
      <Avatar
         size={size}
         icon={<UserOutlined />}
         alt={t("user.avatarAlt", { name: resolvedTooltipText })}
      />
   );

   if (showTooltip) {
      return <Tooltip title={resolvedTooltipText}>{avatarElement}</Tooltip>;
   }

   return avatarElement;
};

export default UserAvatarById;
