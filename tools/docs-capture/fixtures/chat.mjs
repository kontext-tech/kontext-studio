/**
 * Chat fixture coordinates.
 *
 * The recorded conversation is replayed by inserting the exact rows a real run
 * wrote, so capture never needs a model credential.
 */
export const CHAT_SESSION_ID = "9c2f5a3e-7f41-5d6b-9c1a-2b3d4e5f6a7b";
export const CHAT_SESSION_NAME = "Which markets lead revenue?";
export const CHAT_QUESTION =
   "Which countries generate the most revenue in the music store, and what should I look at next?";

/**
 * Artifacts the recorded run produced, linked by fixture file name. The replay
 * seed resolves each name to the uploaded file's id so the panel can render the
 * same chart and data table as a live run.
 */
export const CHAT_ARTIFACTS = [
   {
      name: "revenue-by-country.chart",
      artifactType: "Chart",
      title: "Revenue by country"
   },
   {
      name: "monthly-revenue.dt",
      artifactType: "DataTable",
      title: "Monthly revenue"
   },
   {
      name: "revenue-notebook.kontext",
      artifactType: "Notebook",
      title: "Revenue by country notebook"
   }
];

/**
 * The map capture: an agent builds a notebook over the ABS SA3 population
 * table and charts it as a choropleth. Recorded live once, then replayed from
 * the committed transcript and the notebook fixture the run produced.
 */
export const MAP_CHAT_SESSION_ID = "5b7a4c21-9e3d-5f08-b6a2-7c1d9e0f2a34";
export const MAP_CHAT_SESSION_NAME = "Population by SA3";
export const MAP_CHAT_QUESTION = [
   "Use the au_sa3_population table (ABS estimated resident population by SA3 at 30 June 2025) to show where Australians live.",
   "",
   "Build one notebook titled \"Population by SA3\" with three blocks:",
   "1. A SQL data table returning kv_id, kv_name, state_name and erp_2025 for every SA3, ordered by population descending.",
   "2. A Python block that runs on that result and prints the national total, the five largest SA3s with their share of the total, and population by state.",
   "3. A choropleth map chart built from the SQL result, titled \"Estimated resident population by SA3\", with source_code \"au\", level_code \"sa3\", region_id_field \"kv_id\" and value_field \"erp_2025\".",
   "",
   "Then explain in one short paragraph what the map shows."
].join("\n");

export const MAP_CHAT_ARTIFACTS = [
   {
      name: "population-by-sa3.kontext",
      artifactType: "Notebook",
      title: "Population by SA3"
   }
];
