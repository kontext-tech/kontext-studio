/**
 * Fixture data for the user guide.
 *
 * The dataset is the Synthetic Banking Test Dataset: a deterministic DuckDB
 * database generated from the committed reference extracts, used as the single
 * catalog connection for Files, Data Sources, notebooks, charts, and chats.
 *
 * Files whose content is generated at seed time declare an `sql` query run
 * against that DuckDB; the others carry `content` directly.
 */
import { readFileSync } from "node:fs";

import {
   chartDocument,
   chartsGalleryNotebook,
   dataTableDocument,
   featureTourNotebook,
   FIXTURE_EPOCH,
   pythonExecutionNotebook,
   pythonWorkflowNotebook,
   spendNotebook
} from "./fixtures/notebooks.mjs";

export { FIXTURE_EPOCH };

// Written by `pnpm docs:live` from the run it records, so the map conversation
// has its notebook to point at when the transcript is replayed.
const customersNotebook = JSON.parse(
   readFileSync(
      new URL("./fixtures/notebooks/customers-by-state-notebook.json", import.meta.url),
      "utf8"
   )
);

export const FIXTURE_PROJECT_CODE = "local";

export const catalogFixture = {
   displayName: "Synthetic Banking Test Dataset",
   description:
      "Deterministic synthetic banking test dataset for documentation and evaluation, stored as DuckDB.",
   providerKind: "duckdb_external",
   connectionKind: "external",
   sourceCategory: "sql",
   authType: "none",
   executionMode: "duckdb_federated",
   defaultNamespace: "main",
   databaseFile: "banking.duckdb"
};

export const catalogEntities = [
   "customer",
   "account",
   "transaction",
   "merchant",
   "branch",
   "geo_sa3",
   "payment",
   "account_balance_daily",
   "account_balance_monthly"
];

const CONCEPT_VERIFIED_AT = "2026-02-16T09:00:00Z";

export const knowledgeConcepts = [
   {
      id: "metrics/card-spend",
      type: "Metric",
      title: "Card spend",
      description:
         "Posted card purchase value, reported as a positive amount in AUD.",
      tags: ["finance", "banking"],
      status: "stable",
      body:
         "Card spend is `SUM(-transaction.amount_cents) / 100` over rows where " +
         "`transaction.type_code = 'CARD_PURCHASE'` and `transaction.status = 'POSTED'`. " +
         "Debit amounts are stored as negative cents on the funding account, so negate before " +
         "summing. Group by `merchant.category_name` for category spend, or join " +
         "`account.branch_id → branch.sa3_code → geo_sa3` to report spend by state. Use " +
         "`transaction.posting_date` for time trends.",
      attestation: {
         generated: { by: "human:raymond", at: CONCEPT_VERIFIED_AT },
         verified: [{ by: "human:raymond", at: CONCEPT_VERIFIED_AT }]
      }
   },
   {
      id: "entities/customer",
      type: "Entity",
      title: "Customer",
      description:
         "A retail, premier, or business bank customer; accounts and roles hang off it.",
      tags: ["banking", "entity"],
      status: "stable",
      body:
         "`customer` has one row per customer and links to its party in `party` through " +
         "`party_id`. `customer.segment` is one of `RETAIL`, `PREMIER`, `SMALL_BUSINESS`, or " +
         "`COMMERCIAL`. Account owners live in `account_party_role`, keyed by `account_id` and " +
         "`party_id`; filter on `is_primary` for the primary holder, and check the validity window " +
         "against `transaction.posting_date` because a joint account has more than one role row.",
      attestation: {
         verified: [{ by: "human:raymond", at: CONCEPT_VERIFIED_AT }]
      }
   },
   {
      id: "joins/transaction-account",
      type: "Join",
      title: "Transaction to Account",
      description:
         "How to attach account, branch, and customer attributes to transactions without duplicating rows.",
      tags: ["banking", "join"],
      status: "draft",
      body:
         "Join `transaction.account_id` to `account.account_id`; every transaction belongs to " +
         "exactly one account, so this join does not fan out. Reach geography through " +
         "`account.branch_id → branch.sa3_code → geo_sa3.sa3_code`. Reach the customer through " +
         "`account_party_role`, filtering `is_primary` for the main holder.",
      attestation: {
         generated: { by: "human:raymond", at: CONCEPT_VERIFIED_AT }
      }
   }
];

const handbook = `# Banking handbook

## About the dataset

The Synthetic Banking Test Dataset is a deterministic synthetic Australian retail and business
bank. It is not real customer data. Amounts are stored as integer cents, and debits on a
customer account are negative.

## Reporting rules

- Card spend is posted \`CARD_PURCHASE\` transactions, reported as a positive AUD amount.
- Customer segment comes from \`customer.segment\`.
- A transaction's geography follows its account's branch: \`account.branch_id\` →
  \`branch.sa3_code\` → \`geo_sa3\`.

## Open questions

1. Which merchant categories grow fastest outside New South Wales?
2. Do premier customers spend more per card purchase than retail customers?
`;

export const seedFiles = [
   {
      name: "customers.csv",
      contentType: "text/csv",
      sql:
         "select c.customer_number, p.display_name, c.segment, c.status, c.customer_since " +
         "from customer c join party p on p.party_id = c.party_id " +
         "order by c.customer_number limit 12"
   },
   {
      name: "transactions.csv",
      contentType: "text/csv",
      sql:
         "select transaction_id, account_id, type_code, status, " +
         "round(amount_cents / 100.0, 2) as amount_aud, posting_date, description " +
         "from transaction order by posting_date desc, transaction_id desc limit 12"
   },
   {
      name: "card-purchases.csv",
      contentType: "text/csv",
      sql:
         "select t.transaction_id, t.posting_date, m.merchant_name, m.category_name, " +
         "round(-t.amount_cents / 100.0, 2) as amount_aud " +
         "from transaction t join merchant m on m.merchant_id = t.merchant_id " +
         "where t.type_code = 'CARD_PURCHASE' and t.status = 'POSTED' " +
         "order by t.posting_date desc, t.transaction_id desc limit 20"
   },
   {
      name: "banking-handbook.md",
      contentType: "text/markdown",
      content: handbook
   },
   {
      name: "notebook-block-types.kontext",
      contentType: "application/json",
      content: `${JSON.stringify(featureTourNotebook, null, 3)}\n`
   },
   {
      name: "chart-gallery.kontext",
      contentType: "application/json",
      content: `${JSON.stringify(chartsGalleryNotebook, null, 3)}\n`
   },
   {
      name: "sql-and-python.kontext",
      contentType: "application/json",
      content: `${JSON.stringify(pythonWorkflowNotebook, null, 3)}\n`
   },
   {
      name: "python-execution.kontext",
      contentType: "application/json",
      content: `${JSON.stringify(pythonExecutionNotebook, null, 3)}\n`
   },
   {
      name: "spend-by-state-notebook.kontext",
      contentType: "application/json",
      content: `${JSON.stringify(spendNotebook, null, 3)}\n`
   },
   {
      name: "customers-by-state.kontext",
      contentType: "application/json",
      content: `${JSON.stringify(customersNotebook, null, 3)}\n`
   },
   {
      name: "spend-by-state.chart",
      contentType: "application/json",
      content: `${JSON.stringify(chartDocument, null, 3)}\n`
   },
   {
      name: "monthly-spend.dt",
      contentType: "application/json",
      content: `${JSON.stringify(dataTableDocument, null, 3)}\n`
   },
   {
      // A file inside a folder makes the Files page show breadcrumb navigation
      // and the "reports/" entry instead of a flat list.
      name: "monthly-spend.csv",
      contentType: "text/csv",
      prefix: "reports",
      sql:
         "select strftime(posting_date, '%Y-%m') as month, " +
         "round(sum(-amount_cents) / 100.0, 2) as card_spend " +
         "from transaction where type_code = 'CARD_PURCHASE' and status = 'POSTED' " +
         "group by 1 order by 1"
   }
];

export const fixtureExpectations = {
   files: seedFiles.map((file) => file.name),
   catalogEntities
};
