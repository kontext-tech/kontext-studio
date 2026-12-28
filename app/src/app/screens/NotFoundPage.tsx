import { useTranslation } from "@kontext-tech/i18n";
import { ArrowLeftOutlined } from "@kontext-tech/icons";
import MetaTags from "../../components/common/MetaTags";
import { Button, Flex, Result } from "antd";
import React from "react";
import { Link } from "react-router-dom";

const NotFoundPage: React.FC = () => {
   const { t } = useTranslation("shell");

   return (
      <Flex vertical gap="small">
         <MetaTags title={t("notFound.title")} />
         <Result
            status="404"
            title="404"
            subTitle={t("notFound.subtitle")}
            extra={
               <Link to="/">
                  <Button
                     type="primary"
                     size="large"
                     shape="round"
                     icon={<ArrowLeftOutlined />}
                  >
                     {t("notFound.backHome")}
                  </Button>
               </Link>
            }
         />
      </Flex>
   );
};

export default NotFoundPage;
