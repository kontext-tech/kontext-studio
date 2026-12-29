import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import { LocalSetupService } from "@/services/LocalSetupService";
import { K_RETURN_URL } from "@kontext-tech/auth";
import { navigateToUrl } from "@kontext-tech/common/utils";
import { Trans, useTranslation } from "@kontext-tech/i18n";
import MetaTags from "../../../components/common/MetaTags";
import { useIsLocalMode, useSiteConfigStore } from "@kontext-tech/common";
import { useUiApp } from "@kontext-tech/ui";
import { useUserStore } from "@kontext-tech/identity";
import { Button, Checkbox, Flex, Form, Input, Typography } from "antd";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

const { Paragraph } = Typography;

const TERMS_VERSION = "1.0";
const TERMS_URL =
   "https://github.com/kontext-tech/kontext-studio/blob/main/TERMS.md";
const PRIVACY_URL =
   "https://github.com/kontext-tech/kontext-studio/blob/main/PRIVACY.md";

const LocalSetupPage = () => {
   const { t } = useTranslation("auth");
   const [loading, setLoading] = useState(false);
   const localMode = useIsLocalMode();
   const siteConfig = useSiteConfigStore((state) => state.siteConfig);
   const navigate = useNavigate();
   const [searchParams] = useSearchParams();
   const { message, modal } = useUiApp();
   const apiErrorHandler = useApiErrorHandler();
   const { getGeneralRoutePath } = useRoute();
   const setTokens = useUserStore((state) => state.setTokens);
   const fetchUser = useUserStore((state) => state.fetchUser);
   const service = useMemo(() => new LocalSetupService(), []);

   useEffect(() => {
      if (!siteConfig) {
         return;
      }

      if (!localMode) {
         navigate(getGeneralRoutePath(RouteNames.LOGIN), { replace: true });
         return;
      }

      let cancelled = false;

      const checkStatus = async () => {
         const status = await service.getStatus();
         if (status.isSetupComplete && !cancelled) {
            navigate(
               {
                  pathname: getGeneralRoutePath(RouteNames.LOGIN),
                  search: searchParams.toString()
                     ? `?${searchParams.toString()}`
                     : ""
               },
               { replace: true }
            );
         }
      };

      void checkStatus();

      return () => {
         cancelled = true;
      };
   }, [
      getGeneralRoutePath,
      localMode,
      navigate,
      searchParams,
      service,
      siteConfig
   ]);

   const onFinish = async (values: {
      firstName: string;
      lastName?: string;
      email: string;
      acceptTerms: boolean;
   }) => {
      setLoading(true);
      try {
         const setupValues = {
            firstName: values.firstName,
            lastName: values.lastName,
            email: values.email
         };
         const tokens = await service.completeSetup(setupValues);
         setTokens(tokens);
         const loadedUser = await fetchUser(apiErrorHandler);
         if (!loadedUser) {
            throw new Error(t("localSetup.profileLoadFailed"));
         }
         window.localStorage.setItem(
            "kontext.terms.accepted",
            JSON.stringify({
               version: TERMS_VERSION,
               acceptedAt: new Date().toISOString()
            })
         );
         message.success(t("localSetup.success"));
         const returnUrl = searchParams.get(K_RETURN_URL);
         if (returnUrl) {
            navigateToUrl(decodeURIComponent(returnUrl));
            return;
         }
         navigate(getGeneralRoutePath(RouteNames.HOME), { replace: true });
      } catch (error) {
         const content =
            error instanceof Error ? error.message : t("localSetup.failed");
         modal.error({
            title: t("localSetup.failedTitle"),
            content
         });
      } finally {
         setLoading(false);
      }
   };

   return (
      <Flex vertical gap="middle">
         <MetaTags title={t("localSetup.pageTitle")} />
         <h1>{t("localSetup.heading")}</h1>
         <Paragraph type="secondary">{t("localSetup.intro")}</Paragraph>
         <Form layout="vertical" onFinish={onFinish} requiredMark={false}>
            <Form.Item
               label={t("localSetup.firstName")}
               name="firstName"
               rules={[
                  {
                     required: true,
                     message: t("localSetup.firstNameRequired")
                  }
               ]}
            >
               <Input autoComplete="given-name" />
            </Form.Item>
            <Form.Item label={t("localSetup.lastName")} name="lastName">
               <Input autoComplete="family-name" />
            </Form.Item>
            <Form.Item
               label={t("localSetup.email")}
               name="email"
               rules={[
                  {
                     required: true,
                     message: t("localSetup.emailRequired")
                  },
                  {
                     type: "email",
                     message: t("localSetup.emailInvalid")
                  }
               ]}
            >
               <Input autoComplete="email" />
            </Form.Item>
            <Form.Item
               name="acceptTerms"
               valuePropName="checked"
               rules={[
                  {
                     validator: (_, value) =>
                        value
                           ? Promise.resolve()
                           : Promise.reject(
                                new Error(t("localSetup.acceptTerms"))
                             )
                  }
               ]}
            >
               <Checkbox>
                  <Trans
                     ns="auth"
                     i18nKey="localSetup.terms"
                     components={[
                        <a
                           key="terms"
                           href={TERMS_URL}
                           target="_blank"
                           rel="noreferrer"
                           onClick={(event) => event.stopPropagation()}
                        />,
                        <a
                           key="privacy"
                           href={PRIVACY_URL}
                           target="_blank"
                           rel="noreferrer"
                           onClick={(event) => event.stopPropagation()}
                        />
                     ]}
                  />
               </Checkbox>
            </Form.Item>
            <Form.Item style={{ marginBottom: 0 }}>
               <Button type="primary" htmlType="submit" loading={loading} block>
                  {t("localSetup.submit")}
               </Button>
            </Form.Item>
         </Form>
      </Flex>
   );
};

export default LocalSetupPage;
