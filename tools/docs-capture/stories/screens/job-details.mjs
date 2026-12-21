import { normalizeText } from "../../lib/browser.mjs";
import { blockIds } from "../../fixtures/notebooks.mjs";

/**
 * Screen: a completed job run's details, parameters, and logs.
 *
 * Opens the drawer from a notebook block's Run details link, matching how
 * users reach a run after the standalone Jobs page was removed.
 */
const drawer = (page) => page.locator(".ant-drawer-content-wrapper");
const codeBlock = (page) =>
   page.locator(`[data-id="${blockIds.pythonExecution.code}"]`);

const normalizeRun = async (page) => {
   await normalizeText(page, ".ant-drawer-content-wrapper", [
      [
         "\\b\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}(?:\\.\\d+)?\\b",
         "2026-02-16 09:00:00"
      ],
      ["\\blocal-worker@[^\\s]+", "local-worker"],
      ["\\b\\d{12,}\\b", "20260216090000"],
      ["\\b\\d+(?:\\.\\d+)?ms\\b", "95ms"],
      ['"ExecutionTimeMs": \\d+', '"ExecutionTimeMs": 1255'],
      ["\\b\\d+\\.\\d+s\\b", "0.1s"]
   ]);
};

export default {
   id: "screen:job-details",
   page: "14-jobs",
   stage: "configured",
   needsWorker: true,
   requires: ["screen:python-execution"],
   order: 141,
   slot: 2,
   collapseSidebar: true,
   goto: "/project/local/files",
   steps: [
      {
         id: "job-details",
         caption:
            "Select **Run details** on a notebook block to open **Job Run Details**. **Details** shows the status, timing, trigger, attempt count, execution id, and worker.",
         before: async (page) => {
            await page.getByText("python-execution.kontext").first().click();
            await page.waitForURL((url) => url.pathname.includes("/notebook/"));
            const block = codeBlock(page);
            await block.scrollIntoViewIfNeeded();
            await block.locator("button").first().click();
            const runDetails = block.getByText("Run details", { exact: true });
            await runDetails.waitFor({ timeout: 180_000 });
            await runDetails.click();
            await drawer(page).waitFor({ state: "visible" });
            await page.waitForTimeout(800);
         },
         afterSanitize: normalizeRun,
         screenshotTarget: drawer
      },
      {
         id: "job-parameters",
         caption:
            "**Parameters** shows the payload the run was queued with, so you can check what a run was asked to do.",
         before: async (page) => {
            await page.getByRole("tab", { name: "Parameters" }).click();
            await page.waitForTimeout(500);
         },
         afterSanitize: normalizeRun,
         screenshotTarget: drawer
      },
      {
         id: "job-logs",
         caption:
            "**Logs** shows the run's log lines, including the captured output and timing for a Python execution.",
         before: async (page) => {
            await page.getByRole("tab", { name: "Logs" }).click();
            await page.waitForTimeout(800);
         },
         afterSanitize: normalizeRun,
         screenshotTarget: drawer
      }
   ]
};
