import { formatNumberWithCommas } from "@kontext-tech/common";
import { translate } from "@kontext-tech/i18n";
import type { ChatMessage } from "@kontext-tech/schema";
import { isDelegationTool } from "./toolNameUtils";

const compactTokenFormatter = new Intl.NumberFormat("en-US", {
   notation: "compact",
   maximumFractionDigits: 1
});

export const formatTokenCount = (count: number): string =>
   compactTokenFormatter.format(count);

export const formatExactTokenCount = (count: number): string =>
   formatNumberWithCommas(count);

export const formatTokenPair = (inbound: number, outbound: number): string =>
   translate("chat", "tokenUsage.pair", {
      inbound: formatTokenCount(inbound),
      outbound: formatTokenCount(outbound)
   });

export const formatExactTokenPair = (
   inbound: number,
   outbound: number
): string =>
   translate("chat", "tokenUsage.pair", {
      inbound: formatExactTokenCount(inbound),
      outbound: formatExactTokenCount(outbound)
   });

export const formatCacheHit = (
   cacheReadTokens: number,
   promptTokens: number
): string => {
   if (!Number.isFinite(cacheReadTokens) || cacheReadTokens <= 0) {
      return formatTokenCount(0);
   }
   const percent =
      Number.isFinite(promptTokens) && promptTokens > 0
         ? Math.min(100, (cacheReadTokens / promptTokens) * 100)
         : null;
   const amount = formatTokenCount(cacheReadTokens);
   return percent != null
      ? `${amount} (${formatUsagePercent(percent)})`
      : amount;
};

export const formatCacheHitPercent = (
   cacheReadTokens: number,
   promptTokens: number
): string | null => {
   if (!Number.isFinite(cacheReadTokens) || cacheReadTokens <= 0) {
      return null;
   }
   if (!Number.isFinite(promptTokens) || promptTokens <= 0) {
      return null;
   }
   return formatUsagePercent(
      Math.min(100, (cacheReadTokens / promptTokens) * 100)
   );
};

export const formatUsagePercent = (value: number): string => {
   if (!Number.isFinite(value) || value <= 0) {
      return "0%";
   }
   if (value < 10) {
      const rounded = Math.round(value * 10) / 10;
      return rounded % 1 === 0 ? `${rounded}%` : `${rounded.toFixed(1)}%`;
   }
   return `${Math.round(value)}%`;
};

export interface SubAgentUsageSummary {
   agentName: string;
   inputTokens: number;
   outputTokens: number;
   cacheReadTokens: number;
   totalTokens: number;
   delegations: number;
}

/**
 * Sum delegated sub-agent usage across a conversation's top-level delegation
 * calls. Nested member segments and non-delegation tools are ignored.
 */
export const summarizeSubAgentUsage = (
   messages: readonly ChatMessage[]
): SubAgentUsageSummary[] => {
   const byAgent = new Map<string, SubAgentUsageSummary>();
   for (const message of messages) {
      for (const segment of message.segments) {
         if (
            segment.segmentType !== "tool_call" ||
            segment.parentId ||
            !isDelegationTool(segment.toolName) ||
            !segment.usage
         ) {
            continue;
         }
         const agentName =
            segment.agentName?.trim() ||
            translate("chat", "tokenUsage.subAgentFallback");
         const entry = byAgent.get(agentName) ?? {
            agentName,
            inputTokens: 0,
            outputTokens: 0,
            cacheReadTokens: 0,
            totalTokens: 0,
            delegations: 0
         };
         entry.inputTokens += segment.usage.inputTokens ?? 0;
         entry.outputTokens += segment.usage.outputTokens ?? 0;
         entry.cacheReadTokens += segment.usage.cacheReadTokens ?? 0;
         entry.totalTokens +=
            segment.usage.totalTokens ??
            (segment.usage.inputTokens ?? 0) +
               (segment.usage.outputTokens ?? 0);
         entry.delegations += 1;
         byAgent.set(agentName, entry);
      }
   }
   return Array.from(byAgent.values()).sort(
      (a, b) => b.totalTokens - a.totalTokens
   );
};
