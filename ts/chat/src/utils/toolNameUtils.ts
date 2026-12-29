import { translate } from "@kontext-tech/i18n";
import {
   AgentToolNames,
   DelegationToolNames,
   ExternalExecutionToolNames
} from "@kontext-tech/schema";

const TOOL_NAME_OVERRIDE_KEYS: Record<string, string> = {
   [AgentToolNames.executePythonCode]: "toolNames.executePythonCode",
   [AgentToolNames.executePythonScript]: "toolNames.executePythonScript",
   [AgentToolNames.delegateTaskToMember]: "toolNames.runSubAgent",
   [AgentToolNames.delegateTaskToMembers]: "toolNames.runSubAgents",
   // Delegation display titles some payloads emit instead of the ids.
   run_sub_agent: "toolNames.runSubAgent",
   run_sub_agents: "toolNames.runSubAgents"
};

// Kept separate from the translated display labels so delegation detection
// still works when the UI language is not English.
const SUB_AGENT_TOOL_NAMES = new Set([
   AgentToolNames.delegateTaskToMember,
   AgentToolNames.delegateTaskToMembers,
   "run_sub_agent",
   "run_sub_agents"
]);

const normalizeToolName = (value: string): string =>
   value.trim().toLowerCase().replace(/\s+/g, "_");

const toTitleCase = (value: string): string => {
   const parts = value
      .trim()
      .replace(/[._-]+/g, " ")
      .split(" ")
      .filter(Boolean);

   return parts
      .map((part) => {
         const lower = part.toLowerCase();
         return lower.length ? lower[0].toUpperCase() + lower.slice(1) : lower;
      })
      .join(" ");
};

/**
 * Checks if a tool name is a sub-agent delegation tool (canonical runtime
 * contract names and their display titles — see
 * `ts/schema/src/ai/tool-names.ts`).
 * External execution (HITL Python) tools are explicitly not delegation.
 */
export const isDelegationTool = (
   toolName: string | null | undefined
): boolean => {
   if (!toolName) return false;
   const normalized = normalizeToolName(toolName);
   return (
      DelegationToolNames.includes(normalized) ||
      SUB_AGENT_TOOL_NAMES.has(normalized)
   );
};

/**
 * Convert a tool identifier (often snake_case) into a user-friendly display name.
 * Keeps already-human-readable names intact.
 */
export const getToolDisplayName = (
   toolName: string | null | undefined
): string => {
   if (!toolName) return translate("chat", "toolNames.unknown");

   const trimmed = toolName.trim();
   if (!trimmed) return translate("chat", "toolNames.unknown");

   const normalized = normalizeToolName(trimmed);
   const overrideKey = TOOL_NAME_OVERRIDE_KEYS[normalized];
   if (overrideKey) return translate("chat", overrideKey);

   if (normalized === "unknown_tool") {
      return translate("chat", "toolNames.unknown");
   }

   // If it's already a readable label, keep it.
   if (trimmed.includes(" ") && /[A-Z]/.test(trimmed)) {
      return trimmed;
   }

   return toTitleCase(trimmed);
};

/**
 * Checks if a tool name is one of the externally-executed (HITL) Python tools.
 */
export const isExternalExecutionTool = (
   toolName: string | null | undefined
): boolean => {
   if (!toolName) return false;
   return ExternalExecutionToolNames.includes(normalizeToolName(toolName));
};
