/**
 * Documentation coverage manifest.
 *
 * Every entry in this object is a decision about a route. A route that is not
 * mentioned here fails `pnpm docs:check`, which is how a new screen is prevented
 * from shipping undocumented by accident.
 *
 * Excluded routes must carry a reason from EXCLUSION_REASONS. Documented routes
 * must point at a page declared in pages.mjs.
 */
export const EXCLUSION_REASONS = [
   "admin-only",
   "internal-redirect",
   "not-found"
];

export const manifest = {
   LOCAL_SETUP: { kind: "documented", page: "01-install-and-start" },
   // /login bootstraps a local session and immediately redirects to HOME or
   // /setup. It has no stable screen of its own, so it is not a documented step.
   LOGIN: { kind: "excluded", reason: "internal-redirect" },

   HOME: { kind: "documented", page: "02-create-a-project" },
   PROJECT: { kind: "documented", page: "08-chat-with-an-agent" },

   PROJECT_CATALOGS: { kind: "documented", page: "03-connect-a-data-source" },
   PROJECT_FILES: { kind: "documented", page: "04-browse-and-open-files" },
   PROJECT_FILE_DETAIL: {
      kind: "documented",
      page: "04-browse-and-open-files"
   },

   PROJECT_NOTEBOOK_DETAIL: {
      kind: "documented",
      page: "05-work-with-notebooks"
   },

   PROJECT_CHAT_SESSIONS: { kind: "documented", page: "08-chat-with-an-agent" },
   PROJECT_CHAT_SESSION_DETAIL: {
      kind: "documented",
      page: "08-chat-with-an-agent"
   },

   PROJECT_KNOWLEDGE: {
      kind: "documented",
      page: "09-ground-an-agent-in-knowledge"
   },
   PROJECT_KNOWLEDGE_DETAIL: {
      kind: "documented",
      page: "09-ground-an-agent-in-knowledge"
   },

   USER_SETTINGS: {
      kind: "documented",
      page: "15-settings"
   },

   USER_SETTINGS_APPEARANCE: {
      kind: "documented",
      page: "15-settings"
   },

   USER_MODEL_CONNECTIONS: {
      kind: "documented",
      page: "10-connect-a-model-provider"
   },

   USER_PYTHON_ENVIRONMENT: {
      kind: "documented",
      page: "12-python-environment"
   },

   USER_SETTINGS_FILE_ACCESS: {
      kind: "documented",
      page: "15-settings"
   },
   USER_SETTINGS_SAMPLE_DATA: {
      kind: "documented",
      page: "15-settings"
   },
   NOT_FOUND: { kind: "excluded", reason: "not-found" }
};
