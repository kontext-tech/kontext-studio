import enAccount from "./locales/en/account.json";
import enAuth from "./locales/en/auth.json";
import enChart from "./locales/en/chart.json";
import enChat from "./locales/en/chat.json";
import enCommon from "./locales/en/common.json";
import enFiles from "./locales/en/files.json";
import enHome from "./locales/en/home.json";
import enJob from "./locales/en/job.json";
import enKnowledge from "./locales/en/knowledge.json";
import enNotebook from "./locales/en/notebook.json";
import enProjects from "./locales/en/projects.json";
import enQuery from "./locales/en/query.json";
import enSettings from "./locales/en/settings.json";
import enShell from "./locales/en/shell.json";
import zhAccount from "./locales/zh-CN/account.json";
import zhAuth from "./locales/zh-CN/auth.json";
import zhChart from "./locales/zh-CN/chart.json";
import zhChat from "./locales/zh-CN/chat.json";
import zhCommon from "./locales/zh-CN/common.json";
import zhFiles from "./locales/zh-CN/files.json";
import zhHome from "./locales/zh-CN/home.json";
import zhJob from "./locales/zh-CN/job.json";
import zhKnowledge from "./locales/zh-CN/knowledge.json";
import zhNotebook from "./locales/zh-CN/notebook.json";
import zhProjects from "./locales/zh-CN/projects.json";
import zhQuery from "./locales/zh-CN/query.json";
import zhSettings from "./locales/zh-CN/settings.json";
import zhShell from "./locales/zh-CN/shell.json";

export const NAMESPACES = [
   "common",
   "shell",
   "auth",
   "home",
   "settings",
   "projects",
   "chat",
   "files",
   "knowledge",
   "notebook",
   "chart",
   "query",
   "job",
   "account"
] as const;

export const resources = {
   "en": {
      common: enCommon,
      shell: enShell,
      auth: enAuth,
      home: enHome,
      settings: enSettings,
      projects: enProjects,
      chat: enChat,
      files: enFiles,
      knowledge: enKnowledge,
      notebook: enNotebook,
      chart: enChart,
      query: enQuery,
      job: enJob,
      account: enAccount
   },
   "zh-CN": {
      common: zhCommon,
      shell: zhShell,
      auth: zhAuth,
      home: zhHome,
      settings: zhSettings,
      projects: zhProjects,
      chat: zhChat,
      files: zhFiles,
      knowledge: zhKnowledge,
      notebook: zhNotebook,
      chart: zhChart,
      query: zhQuery,
      job: zhJob,
      account: zhAccount
   }
} as const;
