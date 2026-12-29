import {
   MoonOutlined,
   SunMoonOutlined,
   SunOutlined
} from "@kontext-tech/icons";
import {
   LOCALE_OPTIONS,
   useLocale,
   useTranslation,
   type Locale
} from "@kontext-tech/i18n";
import { ThemeMode, themeModeLabel, useTheme } from "@kontext-tech/theme";
import { Card, Flex, Radio, Typography } from "antd";

const THEME_OPTIONS = [
   { value: ThemeMode.System, icon: <SunMoonOutlined /> },
   { value: ThemeMode.Light, icon: <SunOutlined /> },
   { value: ThemeMode.Dark, icon: <MoonOutlined /> }
] as const;

const AppearanceSettingsSection = () => {
   const { t } = useTranslation("settings");
   const { themeMode, handleThemeModeChange } = useTheme();
   const { locale, setLocale } = useLocale();

   return (
      <Flex vertical gap="middle" style={{ width: "100%" }}>
         <Card title={t("appearance.theme.title")}>
            <Flex vertical gap="small">
               <Typography.Text type="secondary">
                  {t("appearance.theme.description")}
               </Typography.Text>
               <Radio.Group
                  value={themeMode}
                  onChange={(event) =>
                     handleThemeModeChange(event.target.value as ThemeMode)
                  }
               >
                  <Flex vertical gap="small">
                     {THEME_OPTIONS.map(({ value, icon }) => (
                        <Radio key={value} value={value}>
                           <span
                              style={{
                                 display: "inline-flex",
                                 alignItems: "center",
                                 gap: 6
                              }}
                           >
                              {icon}
                              {themeModeLabel(value)}
                           </span>
                        </Radio>
                     ))}
                  </Flex>
               </Radio.Group>
            </Flex>
         </Card>
         <Card title={t("appearance.language.title")}>
            <Flex vertical gap="small">
               <Typography.Text type="secondary">
                  {t("appearance.language.description")}
               </Typography.Text>
               <Radio.Group
                  value={locale}
                  onChange={(event) => {
                     void setLocale(event.target.value as Locale);
                  }}
               >
                  <Flex vertical gap="small">
                     {LOCALE_OPTIONS.map((option) => (
                        <Radio key={option.value} value={option.value}>
                           {option.label}
                        </Radio>
                     ))}
                  </Flex>
               </Radio.Group>
            </Flex>
         </Card>
      </Flex>
   );
};

export default AppearanceSettingsSection;
