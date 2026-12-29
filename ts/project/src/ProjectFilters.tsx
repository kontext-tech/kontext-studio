import { useTranslation } from "@kontext-tech/i18n";
import {
   FilterOutlined,
   ReloadOutlined,
   SearchOutlined
} from "@kontext-tech/icons";
import { DebouncedSearch } from "@kontext-tech/ui";
import { Button, Card, Flex, Space, theme } from "antd";
import type { ReactNode } from "react";

export interface ProjectFiltersProps {
   searchText?: string;
   onSearch?: (value: string) => void;
   onResetFilters: () => void;
   showSearch?: boolean;
   title?: string;
   cardStyle?: React.CSSProperties;
   searchPrefix?: ReactNode;
   searchPlaceholder?: string;
}

const ProjectFilters = ({
   searchText = "",
   onSearch,
   onResetFilters,
   showSearch = false,
   title,
   cardStyle,
   searchPrefix = <SearchOutlined />,
   searchPlaceholder
}: ProjectFiltersProps) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("projects");
   const titleText = title ?? t("filters.title");
   const placeholder = searchPlaceholder ?? t("filters.searchPlaceholder");

   return (
      <Card
         size="small"
         style={{
            background: token.colorBgElevated,
            width: "100%",
            ...cardStyle
         }}
      >
         <Space orientation="vertical" size="middle" style={{ width: "100%" }}>
            <Flex align="center" justify="space-between">
               <span style={{ fontWeight: "bold", fontSize: "16px" }}>
                  <FilterOutlined /> {titleText}
               </span>
            </Flex>

            {showSearch && onSearch ? (
               <DebouncedSearch
                  key={searchText}
                  placeholder={placeholder}
                  allowClear
                  style={{ width: "100%" }}
                  onSearch={onSearch}
                  defaultValue={searchText}
                  prefix={searchPrefix}
               />
            ) : null}

            <Button
               onClick={onResetFilters}
               variant="outlined"
               icon={<ReloadOutlined />}
            >
               {t("filters.reset")}
            </Button>
         </Space>
      </Card>
   );
};

export default ProjectFilters;
