import { UserOutlined } from "@kontext-tech/icons";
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
   tooltipText = "User"
}) => {
   const avatarElement = (
      <Avatar
         size={size}
         icon={<UserOutlined />}
         alt={`Avatar for ${tooltipText}`}
      />
   );

   if (showTooltip) {
      return <Tooltip title={tooltipText}>{avatarElement}</Tooltip>;
   }

   return avatarElement;
};

export default UserAvatarById;
