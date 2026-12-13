import PageContainer from "@/components/layout/SeoPageContainer";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { RouteNames } from "@/types";
import { ProfileManager } from "@kontext-tech/account";
import { EDIT_MODE, MODE_QUERY_PARAM } from "@kontext-tech/common";
import { useSiteCultures } from "@kontext-tech/site";
import { useUiFeedback } from "@kontext-tech/ui";
import { Col, Row } from "antd";
import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router-dom";

const AccountPage = () => {
   const [searchParams, setSearchParams] = useSearchParams();
   const apiErrorHandler = useApiErrorHandler();
   const ui = useUiFeedback();
   const isEditMode = searchParams.get(MODE_QUERY_PARAM) === EDIT_MODE;
   const { cultures, loading: culturesLoading } = useSiteCultures({
      errorHandler: apiErrorHandler
   });
   const languageOptions = useMemo(
      () =>
         cultures.map((culture) => ({
            value: culture.code,
            label: culture.nativeName
         })),
      [cultures]
   );

   // Callback to remove the mode query parameter
   const handleEditComplete = useCallback(() => {
      const newSearchParams = new URLSearchParams(searchParams);
      newSearchParams.delete(MODE_QUERY_PARAM);
      setSearchParams(newSearchParams);
   }, [searchParams, setSearchParams]);

   return (
      <PageContainer
         key="account-settings"
         title="Account Settings"
         description="Manage your profile and preferences."
         routeName={RouteNames.ACCOUNT_SETTINGS}
         type="website"
         showBreadcrumb={false}
      >
         <Row justify="start">
            <Col xs={24} sm={24} md={20} lg={16} xl={14}>
               <ProfileManager
                  initialEditMode={isEditMode}
                  onEditComplete={handleEditComplete}
                  errorHandler={apiErrorHandler}
                  ui={ui}
                  languageOptions={languageOptions}
                  languageOptionsLoading={culturesLoading}
               />
            </Col>
         </Row>
      </PageContainer>
   );
};

export default AccountPage;
