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
 *
 * The map is drawn at state level: SA3 boundaries are dense enough that a
 * national view reads as shoreline noise at hero size. The SA3 rows still
 * drive the table and the Python block, so the notebook keeps the full
 * 340-region data set behind the simplification.
 */
export const MAP_CHAT_SESSION_ID = "5b7a4c21-9e3d-5f08-b6a2-7c1d9e0f2a34";
export const MAP_CHAT_SESSION_NAME = "Population by state and territory";
export const MAP_CHAT_QUESTION = [
   "Use the chinook.main.au_sa3_population table (ABS estimated resident population by SA3 at 30 June 2025) to show where Australians live.",
   "",
   // The notebook title names the level the hero charts, not the source grain:
   // the tab and header carry it through the whole clip.
   "Build one notebook titled \"Population by state and territory\" with four blocks:",
   "1. A SQL data table returning kv_id, kv_name, state_name and erp_2025 for every SA3, ordered by population descending.",
   "2. A Python block that runs on that result and prints the national total, the five largest SA3s with their share of the total, and population by state.",
   // The chart binds to the data table's column names, so the rollup has to
   // keep the source column's name; a bare sum() comes back as erp_2025_sum
   // and the map renders with no joined values.
   "3. A SQL data table that rolls the same table up to one row per state: a state_code column taken from the first character of kv_id, the state_name, and sum(erp_2025) aliased as erp_2025.",
   "4. A choropleth map chart built from that state rollup, titled \"Population by state and territory\", with source_code \"au\", level_code \"ste\", region_id_field \"state_code\" and value_field \"erp_2025\".",
   "",
   // The kernel ships without pandas and load_data hands back plain records.
   // Stating that up front keeps the run from spending its opening minute on a
   // failed import, which the hero clip would otherwise capture.
   "The notebook kernel has no pandas: write the Python block against the standard library. kontext.load_data returns a list of dicts, not a DataFrame.",
   "",
   // A run that probes the runtime first spends minutes in failed blocks, so the
   // clip opens on red errors. The blocks only bind when they are created in
   // order, top to bottom.
   "Create the blocks in this order, top to bottom: the SA3 data table, the Python block, the state rollup table, then the map chart. The Python block reads the data table above it as kontext.load_data(\"df_1\"), so do not build it first.",
   "Do not add exploratory or probe blocks: the notebook contains exactly these four blocks.",
   // The notebook agent can only attach an already-executed data table, so a
   // notebook built before the SQL has run stalls on a block it cannot create
   // and the run restarts from the top. Both queries execute once, up front.
   "Execute both SQL queries first and keep each result as a persisted data table; only then build the notebook and attach those two results as its data table blocks.",
   "",
   "Then explain in one short paragraph what the map shows."
].join("\n");

export const MAP_CHAT_ARTIFACTS = [
   {
      name: "population-by-state.kontext",
      artifactType: "Notebook",
      title: "Population by state and territory"
   }
];
