/**
 * Chat fixture coordinates.
 *
 * The recorded conversation is replayed by inserting the exact rows a real run
 * wrote, so capture never needs a model credential.
 */
export const CHAT_SESSION_ID = "9c2f5a3e-7f41-5d6b-9c1a-2b3d4e5f6a7b";
export const CHAT_SESSION_NAME = "Which states lead card spend?";
export const CHAT_QUESTION =
   "Which states generate the most card spend in the banking dataset, and what should I look at next?";

/**
 * Artifacts the recorded run produced, linked by fixture file name. The replay
 * seed resolves each name to the uploaded file's id so the panel can render the
 * same chart and data table as a live run.
 */
export const CHAT_ARTIFACTS = [
   {
      name: "spend-by-state.chart",
      artifactType: "Chart",
      title: "Spend by state"
   },
   {
      name: "monthly-spend.dt",
      artifactType: "DataTable",
      title: "Monthly card spend"
   },
   {
      name: "spend-by-state-notebook.kontext",
      artifactType: "Notebook",
      title: "Spend by state notebook"
   }
];

/**
 * The map capture: an agent builds a notebook over the banking dataset's
 * customer addresses and charts customers by state as a choropleth. Recorded
 * live once, then replayed from the committed transcript and the notebook
 * fixture the run produced.
 *
 * The map is drawn at state level: SA3 boundaries are dense enough that a
 * national view reads as shoreline noise at hero size. The customer rows still
 * drive the table and the Python block, so the notebook keeps the full
 * customer base behind the simplification.
 */
export const MAP_CHAT_SESSION_ID = "5b7a4c21-9e3d-5f08-b6a2-7c1d9e0f2a34";
export const MAP_CHAT_SESSION_NAME = "Customers by state and territory";
export const MAP_CHAT_QUESTION = [
   "Use the banking dataset to show how many customers live in each Australian state and territory, based on each customer's primary address.",
   "",
   // The notebook title names the level the hero charts, not the source grain:
   // the tab and header carry it through the whole clip.
   "Build one notebook titled \"Customers by state and territory\" with four blocks:",
   "1. A SQL data table returning customer_id, state_code and state_name for every customer: join customer.party_id = party_address.party_id with party_address.is_primary, join party_address.address_id = address.address_id, and map address.state_code to the distinct state_code, state_name pairs in geo_sa3. Order by customer_id.",
   "2. A Python block that runs on that result and prints the total number of customers, the five largest states with their share of the total, and the customer count for every state.",
   // The chart binds to the data table's column names, so the rollup has to
   // keep the source column's name; a bare count(*) comes back as count_star()
   // and the map renders with no joined values.
   "3. A SQL data table that rolls the same result up to one row per state: the state_code, the state_name, and count(*) aliased as customers, ordered by customers descending.",
   "4. A choropleth map chart built from that state rollup, titled \"Customers by state and territory\", with source_code \"au\", level_code \"ste\", region_id_field \"state_code\" and value_field \"customers\".",
   "",
   // The kernel ships without pandas and load_data hands back plain records.
   // Stating that up front keeps the run from spending its opening minute on a
   // failed import, which the hero clip would otherwise capture.
   "The notebook kernel has no pandas: write the Python block against the standard library. kontext.load_data returns a list of dicts, not a DataFrame.",
   "",
   // A run that probes the runtime first spends minutes in failed blocks, so the
   // clip opens on red errors. The blocks only bind when they are created in
   // order, top to bottom.
   "Create the blocks in this order, top to bottom: the customer address data table, the Python block, the state rollup table, then the map chart. The Python block reads the data table above it as kontext.load_data(\"df_1\"), so do not build it first.",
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
      name: "customers-by-state.kontext",
      artifactType: "Notebook",
      title: "Customers by state and territory"
   }
];
