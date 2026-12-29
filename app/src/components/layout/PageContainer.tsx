import MetaTags from "@/components/common/MetaTags";
import { RouteNames } from "@/types";
import { PageHeaderBase } from "@kontext-tech/layout";
import type { ProjectModel, ProjectNavModel } from "@kontext-tech/schema";
import { Flex, Space } from "antd";
import React, { type ReactNode } from "react";
import BreadcrumbNav from "./BreadcrumbNav";

export interface PageContainerProps {
   title: string;
   subTitle?: string;
   /** Rendered as the document meta description. */
   description?: string;
   routeName: RouteNames;
   project?: ProjectNavModel | ProjectModel | null;
   actions?: ReactNode;
   subContent?: ReactNode;
   showBreadcrumb?: boolean;
   showPageTitle?: boolean;
   headerVariant?: "document" | "application";
   fluid?: boolean;
   contentMaxWidth?: number | string;
   style?: React.CSSProperties;
   children: ReactNode;
}

const PageContainer: React.FC<PageContainerProps> = ({
   title,
   subTitle,
   description,
   routeName,
   project,
   actions,
   subContent,
   showBreadcrumb = false,
   showPageTitle = true,
   headerVariant = "application",
   fluid = false,
   contentMaxWidth,
   style,
   children
}) => {
   const pageBodyPadding = "16px var(--app-page-content-padding, 24px) 24px";
   const useApplicationChrome =
      showPageTitle &&
      headerVariant === "application" &&
      !fluid &&
      !contentMaxWidth;
   const applicationBodyIntro = useApplicationChrome ? subContent : undefined;
   const headerContent = showPageTitle ? (
      <PageHeaderBase
         title={title}
         actions={actions}
         subContent={useApplicationChrome ? undefined : subContent}
         variant={headerVariant}
         breadcrumb={
            showBreadcrumb ? (
               <BreadcrumbNav routeName={routeName} project={project} />
            ) : undefined
         }
      />
   ) : undefined;
   const containerStyle = fluid
      ? style
      : useApplicationChrome
        ? style
        : { padding: pageBodyPadding, ...style };
   const pageContent = fluid ? (
      children
   ) : useApplicationChrome ? (
      <div style={{ padding: pageBodyPadding, flex: 1, minHeight: 0 }}>
         {applicationBodyIntro && (
            <div style={{ marginBottom: 16 }}>{applicationBodyIntro}</div>
         )}
         {children}
      </div>
   ) : (
      <Space orientation="vertical" style={{ width: "100%" }}>
         {children}
      </Space>
   );

   const containerContent = (
      <>
         <MetaTags
            title={title}
            subTitle={subTitle}
            description={description}
            projectName={project?.projectName}
         />
         {showPageTitle ? (
            useApplicationChrome ? (
               <div
                  style={{
                     marginTop:
                        "calc(var(--app-shell-content-padding, 0px) * -1)",
                     marginLeft:
                        "calc(var(--app-shell-content-padding, 0px) * -1)",
                     marginRight:
                        "calc(var(--app-shell-content-padding, 0px) * -1)",
                     position: "sticky",
                     top: "calc(var(--app-shell-content-padding, 0px) * -1)",
                     zIndex: 20
                  }}
               >
                  {headerContent}
               </div>
            ) : (
               headerContent
            )
         ) : null}
         {!showPageTitle && actions && (
            <div style={{ display: "flex", justifyContent: "flex-end" }}>
               {actions}
            </div>
         )}
         {!showPageTitle && subContent && <div>{subContent}</div>}
         <div style={{ flex: 1, minHeight: 0 }}>{pageContent}</div>
      </>
   );

   const gap = contentMaxWidth
      ? 0
      : fluid
        ? 0
        : useApplicationChrome
          ? 0
          : "small";
   return (
      <Flex
         vertical
         gap={gap}
         style={{ ...containerStyle, flex: 1, minHeight: 0 }}
      >
         {contentMaxWidth ? (
            <Flex
               vertical
               gap={fluid ? 0 : useApplicationChrome ? 0 : "small"}
               style={{
                  width: "100%",
                  maxWidth: contentMaxWidth,
                  margin: "0 auto",
                  flex: 1,
                  minHeight: 0
               }}
            >
               {containerContent}
            </Flex>
         ) : (
            containerContent
         )}
      </Flex>
   );
};

export default PageContainer;
