/// <reference types="jest" />

import {
   formatCacheHit,
   formatCacheHitPercent,
   formatExactTokenCount,
   formatTokenCount,
   formatUsagePercent,
   summarizeSubAgentUsage
} from "../tokenUsage";
import type { ChatMessage } from "@kontext-tech/schema";

describe("token count formatting", () => {
   it("keeps counts below one thousand exact", () => {
      expect(formatTokenCount(0)).toBe("0");
      expect(formatTokenCount(950)).toBe("950");
   });

   it("compacts thousands and millions", () => {
      expect(formatTokenCount(12_400)).toBe("12.4K");
      expect(formatTokenCount(198_500)).toBe("198.5K");
      expect(formatTokenCount(1_250_000)).toBe("1.3M");
   });

   it("formats exact counts with thousands separators", () => {
      expect(formatExactTokenCount(12400)).toBe("12,400");
   });

   it("keeps a decimal on sub-10% usage figures", () => {
      expect(formatUsagePercent(0.6915)).toBe("0.7%");
      expect(formatUsagePercent(4)).toBe("4%");
      expect(formatUsagePercent(48.24)).toBe("48%");
      expect(formatUsagePercent(0)).toBe("0%");
   });

   it("formats cache hit tokens and percentages", () => {
      expect(formatCacheHit(240, 1200)).toBe("240 (20%)");
      expect(formatCacheHit(0, 1200)).toBe("0");
      expect(formatCacheHitPercent(240, 1200)).toBe("20%");
      expect(formatCacheHitPercent(240, 0)).toBeNull();
   });
});

const messageWith = (segments: unknown[]): ChatMessage =>
   ({
      id: "message-1",
      type: "assistant",
      status: "completed",
      segments
   }) as ChatMessage;

const delegationSegment = (
   id: string,
   agentName: string,
   inputTokens: number,
   outputTokens: number,
   overrides: Record<string, unknown> = {}
) => ({
   segmentType: "tool_call",
   toolCallId: id,
   toolName: "delegate_task_to_member",
   agentName,
   usage: {
      inputTokens,
      outputTokens,
      totalTokens: inputTokens + outputTokens
   },
   ...overrides
});

describe("summarizeSubAgentUsage", () => {
   it("aggregates top-level delegation calls per agent, sorted by total", () => {
      const summaries = summarizeSubAgentUsage([
         messageWith([
            delegationSegment("d1", "SQL Agent", 1000, 100),
            delegationSegment("d2", "Chart Agent", 200, 20),
            delegationSegment("d3", "SQL Agent", 500, 50)
         ])
      ]);

      expect(summaries).toEqual([
         {
            agentName: "SQL Agent",
            inputTokens: 1500,
            outputTokens: 150,
            cacheReadTokens: 0,
            totalTokens: 1650,
            delegations: 2
         },
         {
            agentName: "Chart Agent",
            inputTokens: 200,
            outputTokens: 20,
            cacheReadTokens: 0,
            totalTokens: 220,
            delegations: 1
         }
      ]);
   });

   it("ignores nested segments, non-delegation tools, and usage-less delegations", () => {
      const summaries = summarizeSubAgentUsage([
         messageWith([
            delegationSegment("d1", "SQL Agent", 1000, 100),
            delegationSegment("nested", "SQL Agent", 9000, 900, {
               parentId: "d1"
            }),
            {
               segmentType: "tool_call",
               toolCallId: "plain",
               toolName: "execute_sql",
               agentName: "SQL Agent",
               usage: {
                  inputTokens: 500,
                  outputTokens: 50,
                  totalTokens: 550
               }
            },
            {
               segmentType: "tool_call",
               toolCallId: "no-usage",
               toolName: "delegate_task_to_member",
               agentName: "Chart Agent"
            }
         ])
      ]);

      expect(summaries).toEqual([
         {
            agentName: "SQL Agent",
            inputTokens: 1000,
            outputTokens: 100,
            cacheReadTokens: 0,
            totalTokens: 1100,
            delegations: 1
         }
      ]);
   });
});

describe("summarizeSubAgentUsage cache hits", () => {
   it("aggregates cached input tokens per agent", () => {
      const summaries = summarizeSubAgentUsage([
         messageWith([
            delegationSegment("d1", "SQL Agent", 1000, 100, {
               usage: {
                  inputTokens: 1000,
                  outputTokens: 100,
                  totalTokens: 1100,
                  cacheReadTokens: 400
               }
            })
         ])
      ]);

      expect(summaries).toEqual([
         {
            agentName: "SQL Agent",
            inputTokens: 1000,
            outputTokens: 100,
            cacheReadTokens: 400,
            totalTokens: 1100,
            delegations: 1
         }
      ]);
   });
});
