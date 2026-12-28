const MAX_SEED_TITLE_LENGTH = 60;

export const buildSeedSessionTitle = (message: string): string => {
   const normalized = message.replace(/\s+/g, " ").trim();
   if (!normalized) {
      return `Chat - ${new Date().toLocaleString()}`;
   }
   if (normalized.length <= MAX_SEED_TITLE_LENGTH) {
      return normalized;
   }
   return `${normalized.slice(0, MAX_SEED_TITLE_LENGTH - 1).trimEnd()}…`;
};
