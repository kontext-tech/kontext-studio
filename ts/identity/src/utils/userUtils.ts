import { translate } from "@kontext-tech/i18n";

export function getUserDisplayName(user: {
   firstName?: string | null;
   lastName?: string | null;
}): string {
   return (
      [user.firstName, user.lastName].filter(Boolean).join(" ") ||
      translate("common", "user.default")
   );
}
