import { CodeHighlighter } from "@ant-design/x";
import { theme, Typography } from "antd";
import React, { useMemo } from "react";
import {
   isInternalToolArgumentKey,
   parseToolArguments
} from "../utils/toolResult";

export interface ToolArgumentsViewProps {
   args: unknown;
}

const { Text } = Typography;

const CODE_KEY_PATTERN = /(^|_)(code|sql|script|statements)$/i;
const TEXT_KEY_PATTERN =
   /(^|_)(task|prompt|content|text|instruction|instructions|query)$/i;

const getCodeLanguage = (key: string, value: string): string | null => {
   if (/sql|statements/i.test(key)) {
      return "sql";
   }
   if (/(python|script|code)/i.test(key)) {
      return "python";
   }
   const trimmed = value.trim();
   return trimmed.startsWith("{") || trimmed.startsWith("[") ? "json" : null;
};

const formatScalar = (value: unknown): string => {
   if (value === null) {
      return "null";
   }
   if (value === undefined) {
      return "undefined";
   }
   if (typeof value === "string") {
      return value === "" ? '""' : value;
   }
   if (typeof value === "number" || typeof value === "boolean") {
      return String(value);
   }
   if (
      Array.isArray(value) &&
      value.every(
         (item) =>
            typeof item === "string" ||
            typeof item === "number" ||
            typeof item === "boolean"
      )
   ) {
      return value.join(", ");
   }
   return JSON.stringify(value);
};

const CodeBlock: React.FC<{ children: string }> = ({ children }) => {
   const { token } = theme.useToken();
   return (
      <div
         style={{
            whiteSpace: "pre-wrap",
            wordBreak: "break-word",
            padding: "6px 8px",
            backgroundColor: token.colorFillQuaternary,
            borderRadius: token.borderRadiusSM,
            fontSize: token.fontSizeSM,
            lineHeight: 1.5,
            fontFamily: token.fontFamilyCode
         }}
      >
         {children}
      </div>
   );
};

const ArgumentItem: React.FC<{ name: string; value: unknown }> = ({
   name,
   value
}) => {
   const { token } = theme.useToken();
   const label = (
      <Text
         type="secondary"
         style={{
            fontSize: token.fontSizeSM,
            fontFamily: token.fontFamilyCode
         }}
      >
         {name}
      </Text>
   );

   if (typeof value === "string") {
      if (CODE_KEY_PATTERN.test(name)) {
         return (
            <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
               {label}
               <CodeHighlighter
                  lang={getCodeLanguage(name, value) ?? "text"}
                  highlightProps={{ wrapLines: true }}
               >
                  {value}
               </CodeHighlighter>
            </div>
         );
      }
      if (
         TEXT_KEY_PATTERN.test(name) &&
         (value.includes("\n") || value.length > 80)
      ) {
         return (
            <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
               {label}
               <div
                  style={{
                     whiteSpace: "pre-wrap",
                     wordBreak: "break-word",
                     padding: "6px 8px",
                     backgroundColor: token.colorFillQuaternary,
                     borderRadius: token.borderRadiusSM,
                     fontSize: token.fontSizeSM,
                     lineHeight: 1.5
                  }}
               >
                  {value}
               </div>
            </div>
         );
      }
   }

   if (typeof value === "object" && value !== null) {
      if (
         Array.isArray(value) &&
         value.every((item) => typeof item === "string") &&
         CODE_KEY_PATTERN.test(name)
      ) {
         const code = value.join("\n");
         return (
            <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
               {label}
               <CodeHighlighter
                  lang={getCodeLanguage(name, code) ?? "text"}
                  highlightProps={{ wrapLines: true }}
               >
                  {code}
               </CodeHighlighter>
            </div>
         );
      }
      const isPrimitiveList =
         Array.isArray(value) &&
         value.every(
            (item) =>
               typeof item === "string" ||
               typeof item === "number" ||
               typeof item === "boolean"
         );
      return (
         <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
            {label}
            <CodeBlock>
               {isPrimitiveList
                  ? (value as unknown[]).join(", ")
                  : JSON.stringify(value, null, 2)}
            </CodeBlock>
         </div>
      );
   }

   return (
      <div
         style={{
            display: "grid",
            gridTemplateColumns: "minmax(96px, 28%) minmax(0, 1fr)",
            gap: token.paddingXS,
            alignItems: "baseline"
         }}
      >
         <span style={{ wordBreak: "break-word" }}>{label}</span>
         <Text style={{ fontSize: token.fontSizeSM, wordBreak: "break-word" }}>
            {formatScalar(value)}
         </Text>
      </div>
   );
};

const ToolArgumentsView: React.FC<ToolArgumentsViewProps> = ({ args }) => {
   const { token } = theme.useToken();
   const entries = useMemo(() => {
      const parsed = parseToolArguments(args);
      if (!parsed) {
         return [];
      }
      return Object.entries(parsed).filter(
         ([key]) => !isInternalToolArgumentKey(key)
      );
   }, [args]);

   if (entries.length === 0) {
      return null;
   }

   return (
      <div
         style={{
            display: "flex",
            flexDirection: "column",
            gap: token.marginXS
         }}
      >
         {entries.map(([key, value]) => (
            <ArgumentItem key={key} name={key} value={value} />
         ))}
      </div>
   );
};

export default ToolArgumentsView;
