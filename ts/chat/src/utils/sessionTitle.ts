import { formatDateTime, translate } from "@kontext-tech/i18n";

const MAX_SEED_TITLE_LENGTH = 60;

export const buildSeedSessionTitle = (message: string): string => {
   const normalized = message.replace(/\s+/g, " ").trim();
   if (!normalized) {
      return translate("chat", "sessionTitle.fallback", {
         date: formatDateTime(new Date())
      });
   }
   if (normalized.length <= MAX_SEED_TITLE_LENGTH) {
      return normalized;
   }
   return `${normalized.slice(0, MAX_SEED_TITLE_LENGTH - 1).trimEnd()}…`;
};
