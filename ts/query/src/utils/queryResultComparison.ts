import { formatNumber, translate } from "@kontext-tech/i18n";
import type { QueryResponse } from "@kontext-tech/schema";

export type QueryResultChange = "changed" | "same-row-count" | "unknown";

export interface QueryResultComparison {
   change: QueryResultChange;
   baselineRowCount: number | null;
   rerunRowCount: number | null;
}

const readRowCount = (response: QueryResponse): number | null => {
   const result = response.result;
   if (!result) {
      return null;
   }
   if (typeof result.rowCount === "number") {
      return result.rowCount;
   }
   return Array.isArray(result.rows) ? result.rows.length : null;
};

/**
 * Compare a re-run to the row count recorded when the artifact was saved.
 * Row count is the only dependable signal available on both sides; equal
 * counts do not prove equal values, so callers should phrase it that way.
 */
export const compareQueryResult = (
   response: QueryResponse,
   baselineRowCount?: number | null
): QueryResultComparison => {
   const rerunRowCount = readRowCount(response);
   const baseline =
      typeof baselineRowCount === "number" ? baselineRowCount : null;

   if (baseline === null || rerunRowCount === null) {
      return { change: "unknown", baselineRowCount: baseline, rerunRowCount };
   }

   return {
      change: baseline === rerunRowCount ? "same-row-count" : "changed",
      baselineRowCount: baseline,
      rerunRowCount
   };
};

export const describeQueryResultChange = (
   comparison: QueryResultComparison
): string => {
   const { change, baselineRowCount, rerunRowCount } = comparison;
   const format = (value: number | null) =>
      value === null
         ? translate("query", "comparison.unknown")
         : formatNumber(value);

   switch (change) {
      case "changed":
         return translate("query", "comparison.changed", {
            baseline: format(baselineRowCount),
            rerun: format(rerunRowCount)
         });
      case "same-row-count":
         return translate("query", "comparison.sameRowCount", {
            rowCount: format(rerunRowCount)
         });
      default:
         return rerunRowCount === null
            ? translate("query", "comparison.rerun")
            : translate("query", "comparison.rerunWithCount", {
                 rowCount: format(rerunRowCount)
              });
   }
};
