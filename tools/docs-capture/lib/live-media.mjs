/**
 * Record the site hero from a live agent run.
 *
 * Replay stories can show a finished notebook, but not the agent building one:
 * artifact events only stream into the panel while a run is in flight. This
 * command drives a real chat through the UI with Playwright's video recorder,
 * then saves the clip, its poster, and the conversation and notebook the run
 * produced so a later `docs:media` pass can replay the same screen.
 *
 * It is the only docs command besides `record` that needs a provider key.
 */
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { launchBrowser, settle } from "./browser.mjs";
import {
   chatScenario,
   createChatSession,
   ensureModelConnection,
   readSessionMessages,
   waitForSessionSettled,
   writeTranscript
} from "./chat.mjs";
import { readDocsEnv } from "./env.mjs";
import { seedFixtures } from "./fixtures.mjs";
import {
   encodeMp4Segments,
   installPointer,
   makeHelpers,
   probeVideo,
   requireFfmpeg,
   writePoster
} from "./media.mjs";
import { repoRoot, toolsDir } from "./paths.mjs";
import { startServer } from "./seed.mjs";

const SITE_MEDIA = path.join(repoRoot, "docs-site", "public", "media");
const NOTEBOOK_FIXTURE = path.join(
   toolsDir,
   "fixtures",
   "notebooks",
   "customers-by-state-notebook.json"
);
const VIEWPORT = { width: 1200, height: 900 };
// Playwright records at 25 fps; keeping that rate avoids duplicating frames in
// a clip the home page shows at full size.
const FPS = 25;
// The good takes reach a shaded map 15-25s after the notebook panel opens.
const WANDER_LIMIT_SECONDS = 120;
const COMPOSER_PLACEHOLDER = "Ask a question about your data…";

function secondsSince(start) {
   return (Date.now() - start) / 1000;
}

/**
 * Wait until the recording reports a duration covering the planned cut.
 *
 * Playwright resolves `video.path()` before the browser finishes flushing its
 * WebM. Encoded too soon, ffmpeg sees a file with no duration, seeks past
 * every frame and writes a header-only MP4 whose poster extraction then fails
 * with "Output file does not contain any stream". The probe is the signal that
 * the writer is done.
 */
async function waitForRecording(webm, { durationSeconds, timeoutMs = 60_000 }) {
   const deadline = Date.now() + timeoutMs;
   let last = null;
   while (Date.now() < deadline) {
      try {
         last = probeVideo(webm);
         if (last.width && last.durationSeconds >= durationSeconds) return last;
      } catch (error) {
         last = { error: String(error).slice(0, 200) };
      }
      await new Promise((resolve) => setTimeout(resolve, 500));
   }
   throw new Error(
      `The recording never reached ${durationSeconds.toFixed(1)}s; last probe: ` +
         `${JSON.stringify(last)}. Kept for inspection: ${webm}`
   );
}

async function typeQuestion(page, question) {
   const composer = page.getByPlaceholder(COMPOSER_PLACEHOLDER);
   await composer.waitFor({ state: "visible", timeout: 60_000 });
   const [first, ...rest] = question.split("\n");
   await composer.click();
   await page.keyboard.type(first, { delay: 12 });
   if (rest.length > 0) {
      // Long prompts arrive by paste, not keystroke.
      await page.keyboard.insertText(`\n${rest.join("\n")}`);
   }
   await page.waitForTimeout(700);
   await page.keyboard.press("Enter");
}

/**
 * Open the notebook artifact as soon as the agent creates it.
 *
 * The panel only fills in while the run is in flight, so the clip has to show
 * it from the first block on, not just at the end. Returns when the panel was
 * opened, in seconds since the recording started.
 *
 * The agent names the notebook from the prompt, so the tab match is loose and
 * the failure message reports what tabs are actually open.
 */
async function openNotebookPanel(page, { startedAt, timeoutMs }) {
   const showArtifacts = page.getByTitle("Show artifacts");
   if (await showArtifacts.isVisible().catch(() => false)) {
      await showArtifacts.click();
   }
   const notebook = page
      .getByRole("button", { name: /customer|state/i })
      .first();
   try {
      await notebook.waitFor({ state: "visible", timeout: timeoutMs });
   } catch {
      const titles = await page
         .locator("button[title]")
         .evaluateAll((buttons) => buttons.map((button) => button.title))
         .catch(() => []);
      throw new Error(
         `No notebook artifact matched /customer|state/. Artifacts: ${titles.join(", ") || "(none)"}`
      );
   }
   await notebook.click();
   // The artifact entry can appear before the notebook viewer paints; start the
   // intro segment when the editor and its streaming blocks are visible.
   await page
      .locator("#editorjs-container, .kontext-notebook-editor")
      .first()
      .waitFor({ state: "visible", timeout: timeoutMs });
   return secondsSince(startedAt);
}

async function waitForMap(page, { timeoutMs }) {
   await page.locator(".kontext-map-svg").first().waitFor({ timeout: timeoutMs });
   // Any published level draws at least the states and territories; the count
   // is only here to prove the topology finished loading, not to pin a level.
   await page.waitForFunction(
      () => document.querySelectorAll(".kontext-map-region").length >= 5,
      undefined,
      { timeout: 120_000 }
   );
   // The outline draws before the rows join, and an unjoined map is a blank
   // landmass. The legend only exists once a scale was built from real values,
   // so waiting for it cuts the clip on a shaded map. A run that wanders
   // instead of building the chart is not worth keeping, so this bound is
   // short: the good takes have the legend up in about twenty seconds.
   await page
      .locator(".kontext-map-legend")
      .first()
      .waitFor({ state: "visible", timeout: 120_000 });
}

/**
 * Switch the map's palette through the chart's own config modal.
 *
 * The hero shows the default Kontext ramp first, then the same map in Viridis:
 * the pencil on the chart card opens the block's chart builder, whose palette
 * select carries the swatch previews, and Save re-renders the map in place.
 * Waiting for the legend afterwards proves the new scale drew.
 */
async function switchPaletteToViridis(page) {
   // Scope to the innermost card that holds the map: the notebook header has
   // its own pencil. ChartFactory renders the edit control first, before the
   // export dropdown; the icon carries no accessible name to match on.
   const card = page
      .locator(".ant-card")
      .filter({ has: page.locator(".kontext-map-svg") })
      .last();
   const edit = card.locator("button").first();
   const modal = page.locator(".ant-modal").filter({ hasText: "Save Chart" }).first();
   for (let attempt = 0; attempt < 2; attempt += 1) {
      try {
         await edit.click({ timeout: 30_000 });
      } catch (error) {
         const html = await card.innerHTML().catch(() => "(card not found)");
         throw new Error(`No edit button on the map card. Markup: ${html.slice(0, 2_000)}`, {
            cause: error
         });
      }
      try {
         await modal.waitFor({ state: "visible", timeout: 15_000 });
         break;
      } catch (error) {
         if (attempt === 1) throw error;
      }
   }

   const palette = modal
      .locator(".ant-select")
      .filter({ hasText: "Kontext (Default)" })
      .first();
   await palette.waitFor({ state: "visible", timeout: 30_000 });
   await palette.click();

   // There are more palettes than the dropdown shows at once, and the list is
   // virtualised: Viridis does not exist in the DOM until the list is scrolled
   // down to it. Wheel over the open dropdown the way a user would, so the
   // clip shows the list moving and no internal list class name is relied on.
   const dropdown = page.locator(".ant-select-dropdown:visible").last();
   await dropdown.waitFor({ state: "visible", timeout: 30_000 });
   const box = await dropdown.boundingBox();
   await page.mouse.move(
      box.x + box.width / 2,
      box.y + Math.min(120, box.height / 2)
   );
   const target = page
      .locator(".ant-select-item-option")
      .filter({ hasText: "Viridis" })
      .first();
   for (let attempt = 0; attempt < 40 && (await target.count()) === 0; attempt += 1) {
      await page.mouse.wheel(0, 160);
      await page.waitForTimeout(100);
   }
   if ((await target.count()) === 0) {
      const seen = await page
         .locator(".ant-select-item-option")
         .allTextContents()
         .catch(() => []);
      throw new Error(
         `Viridis never entered the palette dropdown. Options currently rendered: ${seen.join(", ") || "(none)"}`
      );
   }
   await target.click();

   await modal.getByRole("button", { name: "Save Chart" }).click();
   await modal.waitFor({ state: "hidden", timeout: 60_000 });
   await page.locator(".kontext-map-legend").first().waitFor({ state: "visible", timeout: 60_000 });
}

/**
 * Let the turn finish before the browser closes.
 *
 * The map appears before the coordinator stops talking, and closing the context
 * ends the stream: the run is abandoned and the assistant's message is saved as
 * it stood, which leaves the transcript short of the calls the clip shows. The
 * page's "Working..." indicator tracks the real turn, so it is the signal to
 * wait on; text quiet is not, because a model pause reads the same as a handled
 * turn. Absence has to hold for a few seconds so a gap between steps, where the
 * indicator briefly unmounts, does not end the wait early. The clip is already
 * cut, so this costs nothing but keeps the page open.
 */
async function waitForTurnEnd(page, { idleMs = 8_000, timeoutMs = 180_000 } = {}) {
   const working = page.getByText("Working...", { exact: true });
   const deadline = Date.now() + timeoutMs;
   let idleSince = null;
   while (Date.now() < deadline) {
      const busy = await working
         .first()
         .isVisible()
         .catch(() => false);
      if (busy) {
         idleSince = null;
      } else {
         idleSince ??= Date.now();
         if (Date.now() - idleSince >= idleMs) return;
      }
      await page.waitForTimeout(1_000);
   }
}

async function exportNotebook(server) {
   const script = [
      "import json, os, shutil, sqlite3",
      "connection = sqlite3.connect(os.environ['DOCS_DB'])",
      "row = connection.execute(",
      "    \"select name, uri from files where name like '%.kontext' and is_deleted = 0 order by date_created desc limit 1\"",
      ").fetchone()",
      "connection.close()",
      "if not row:",
      "    raise SystemExit('No .kontext file was written by the run.')",
      "name, uri = row",
      "source = uri[len('file://'):] if uri.startswith('file://') else uri",
      "shutil.copyfile(source, os.environ['DOCS_OUT'])",
      "print(json.dumps(name))"
   ].join("\n");

   fs.mkdirSync(path.dirname(NOTEBOOK_FIXTURE), { recursive: true });
   const output = execFileSync("uv", ["run", "--package", "kontext-studio", "python", "-"], {
      cwd: repoRoot,
      input: script,
      env: {
         ...process.env,
         DOCS_DB: server.dbFile,
         DOCS_OUT: NOTEBOOK_FIXTURE
      },
      encoding: "utf8",
      stdio: ["pipe", "pipe", "inherit"]
   });
   return JSON.parse(output.trim());
}

/**
 * Scroll the artifact notebook so a numbered block sits near the top of the
 * visible editor, used to hold the SQL and Python blocks on screen.
 */
async function scrollNotebookToBlock(page, index, margin = 20) {
   const content = page
      .locator(".ant-layout-content")
      .filter({ has: page.locator("#editorjs-container") })
      .last();
   await content.evaluate(
      (element, { index, margin }) => {
         const blocks = element.querySelectorAll("#editorjs-container [data-id]");
         const target = blocks[index];
         if (!target) return;
         const top =
            target.getBoundingClientRect().top -
            element.getBoundingClientRect().top +
            element.scrollTop -
            margin;
         element.scrollTop = Math.max(0, top);
      },
      { index, margin }
   );
}

/**
 * Record one theme. Returns the clip metadata and the session it recorded.
 */
async function recordTheme({
   server,
   browser,
   project,
   scenario,
   theme,
   apiKey,
   baseUrl
}) {
   const token = await server.getToken();
   const modelConnection = await ensureModelConnection(server, { token, apiKey, baseUrl });
   // Every chat session sees all project data sources, so the fixture table is
   // available without binding a catalog. Creating the session up front also
   // pins auto approval, so the Python block runs without a pause the recording
   // cannot answer.
   const session = await createChatSession(server, {
      token,
      projectId: project.id,
      modelSelectionId: modelConnection.id,
      pythonExecutionApprovalMode: "auto_approve",
      sessionName: scenario.sessionName
   });
   const videoDir = fs.mkdtempSync(path.join(os.tmpdir(), "kontext-live-"));
   const context = await browser.newContext({
      viewport: VIEWPORT,
      deviceScaleFactor: 1,
      colorScheme: theme,
      locale: "en-US",
      timezoneId: "UTC",
      reducedMotion: "no-preference",
      recordVideo: { dir: videoDir, size: VIEWPORT }
   });
   await context.addInitScript((token) => {
      try {
         window.sessionStorage.setItem("kontext.launch.token", token);
      } catch {
         // Storage can be unavailable; the page will show the login state.
      }
   }, server.launchToken);

   const page = await context.newPage();
   page.setDefaultTimeout(120_000);
   await installPointer(page);
   const video = page.video();
   const helpers = makeHelpers(page);

   let clipSegments = [];
   let recordingEndAt = 0;
   try {
      const startedAt = Date.now();
      await page.goto(
         new URL(`/project/${project.projectCode}/chat/${session.id}`, server.baseUrl).href,
         { waitUntil: "domcontentloaded" }
      );
      await settle(page);
      await page
         .getByPlaceholder(COMPOSER_PLACEHOLDER)
         .waitFor({ state: "visible", timeout: 60_000 });
      const collapse = page.getByRole("button", { name: "Collapse sidebar" });
      if (await collapse.isVisible().catch(() => false)) {
         await collapse.click();
         await page.waitForTimeout(500);
      }

      await typeQuestion(page, scenario.question);
      // From here the clip is the agent building the notebook: open the
      // artifact as soon as it exists and let the blocks stream into it.
      const panelOpenedAt = await openNotebookPanel(page, {
         startedAt,
         timeoutMs: 300_000
      });
      // Start the intro when the first block appears rather than when the
      // editor paints empty, so no frames wait on an empty notebook.
      await page
         .locator("#editorjs-container [data-id]")
         .first()
         .waitFor({ state: "visible", timeout: 300_000 });
      const blocksVisibleAt = secondsSince(startedAt);
      const introStart = Math.max(0, blocksVisibleAt - 0.3);
      const introLimit = introStart + 3.5;
      // The wander guard rejects anything slower than this once the map is up,
      // so a run that has not drawn one by now cannot become a clip worth
      // keeping: stop waiting instead of letting it spend more model time.
      const mapBudgetMs = Math.max(
         30_000,
         (WANDER_LIMIT_SECONDS - (blocksVisibleAt - introStart)) * 1_000
      );
      await waitForMap(page, { timeoutMs: mapBudgetMs });
      const mapReadyAt = secondsSince(startedAt);
      await page.waitForTimeout(600);
      await helpers.moveTo(page.locator(".kontext-map-svg").first()).catch(() => {});
      // Hold on the default ramp long enough to read as the starting state
      // before the clip shows the palette being changed.
      await page.waitForTimeout(2_500);
      const mapHoldEndAt = secondsSince(startedAt);
      // Let the turn settle before recording the review frames: a late
      // artifact update can remount blocks or close the chart modal.
      await waitForTurnEnd(page, { timeoutMs: 60_000 });
      await page
         .waitForFunction(
            () =>
               document.querySelectorAll("#editorjs-container [data-id]").length >= 2,
            { timeout: 15_000 }
         )
         .catch(() => {
            console.log(
               `  ${theme}: fewer than two notebook blocks rendered; skipping the block review frames`
            );
         });
      const blockCount = await page.evaluate(
         () => document.querySelectorAll("#editorjs-container [data-id]").length
      );

      // Hold the finished SQL and Python blocks separately so the code and
      // outputs behind the map are readable; the scroll moves are cut out.
      const reviewSegments = [];
      if (blockCount >= 1) {
         await scrollNotebookToBlock(page, 0);
         await page.waitForTimeout(350);
         const start = secondsSince(startedAt);
         await page.waitForTimeout(2_200);
         reviewSegments.push({ start, end: secondsSince(startedAt) });
      }
      if (blockCount >= 2) {
         await scrollNotebookToBlock(page, 1);
         await page.waitForTimeout(350);
         const start = secondsSince(startedAt);
         await page.waitForTimeout(2_400);
         reviewSegments.push({ start, end: secondsSince(startedAt) });
      }

      // Bring the map back into view before the palette segment starts so the
      // edit click is included and the scroll move is cut out.
      await page.locator(".kontext-map-svg").first().scrollIntoViewIfNeeded();
      await page.waitForTimeout(700);
      const paletteStartAt = Math.max(0, secondsSince(startedAt) - 0.5);
      await switchPaletteToViridis(page);
      await page.waitForTimeout(3_500);
      const paletteEndAt = secondsSince(startedAt);
      recordingEndAt = paletteEndAt;

      // Key moments joined at real speed: the notebook streaming in, the SQL
      // block, the Python block, the finished map on the default ramp, and
      // the palette switch through to the final map.
      const introEnd = Math.min(
         introLimit,
         Math.max(introStart + 2, mapReadyAt - 0.3)
      );
      const mapStart = Math.max(introEnd, mapReadyAt - 0.5);
      const mapEnd = Math.max(mapStart + 2, mapHoldEndAt + 0.2);
      clipSegments = [
         { start: introStart, end: introEnd },
         ...reviewSegments,
         { start: mapStart, end: mapEnd },
         { start: paletteStartAt, end: paletteEndAt }
      ].filter((segment) => segment.end - segment.start >= 0.3);
      console.log(
         `  ${theme} clip segments: ` +
            clipSegments
               .map((segment) => `${(segment.end - segment.start).toFixed(1)}s`)
               .join(" + ")
      );

      await waitForTurnEnd(page);
   } finally {
      await context.close();
   }

   const webm = await video.path();
   if (!webm) throw new Error(`Playwright produced no video for the ${theme} take.`);
   const totalSeconds = clipSegments.reduce(
      (total, segment) => total + Math.max(0.2, segment.end - segment.start),
      0
   );
   // A clean run reaches the map in well under a minute; a run this long spent
   // its time on failed blocks and retries, and no cut makes that a hero clip.
   if (totalSeconds > WANDER_LIMIT_SECONDS) {
      throw new Error(
         `The ${theme} take wandered for ${Math.round(totalSeconds)}s of clip before the map. ` +
            `Recording kept for inspection: ${webm}`
      );
   }
   await waitForRecording(webm, { durationSeconds: recordingEndAt });

   fs.mkdirSync(SITE_MEDIA, { recursive: true });
   const mp4 = path.join(SITE_MEDIA, `map-notebook-${theme}.mp4`);
   const poster = path.join(SITE_MEDIA, `map-notebook-${theme}-poster.png`);
   encodeMp4Segments(webm, mp4, {
      fps: FPS,
      width: VIEWPORT.width,
      segments: clipSegments
   });
   const info = probeVideo(mp4);
   if (!info.width) {
      throw new Error(`Encoding wrote no video stream for the ${theme} take: ${mp4}`);
   }
   // The poster is the finished map, a moment before the clip ends.
   writePoster(mp4, poster, Math.max(0, info.durationSeconds - 1));
   if (process.env.DOCS_KEEP_MEDIA === "1") {
      console.log(`Kept recording: ${webm}`);
   } else {
      fs.rmSync(videoDir, { recursive: true, force: true });
   }

   return {
      theme,
      mp4,
      poster,
      sessionId: session.id,
      durationSeconds: Number(info.durationSeconds.toFixed(2)),
      width: info.width,
      height: info.height
   };
}

export async function captureLive({ theme = "light", scenarioName = "au-map" } = {}) {
   requireFfmpeg();
   const env = readDocsEnv();
   const apiKey = env.OLLAMA_CLOUD_API_KEY;
   if (!apiKey) {
      throw new Error(
         "OLLAMA_CLOUD_API_KEY is not set. Copy .env.docs.example to .env.docs.local and add the key."
      );
   }

   const scenario = chatScenario(scenarioName);
   const themes = theme === "both" ? ["light", "dark"] : [theme];
   const server = await startServer();
   let browser;
   const records = [];

   try {
      await server.completeSetup();
      const token = await server.getToken();
      const { project } = await seedFixtures({
         server,
         token,
         // The recorded notebook is a replay fixture: seeding it here leaves a
         // stale notebook in the project that the agent treats as a starting
         // point, and its dead data-table ids derail the run.
         omit: scenario.artifacts.map((artifact) => artifact.name)
      });
      // SQL, Python, and map rendering all run as queued jobs.
      await server.startWorker();
      await server.waitForIdleJobs();
      browser = await launchBrowser();

      for (const current of themes) {
         console.log(`Recording the ${current} hero from a live run...`);
         const record = await recordTheme({
            server,
            browser,
            project,
            scenario,
            theme: current,
            apiKey,
            baseUrl: env.OLLAMA_CLOUD_BASE_URL || undefined
         });
         records.push(record);

         // The map is drawn while the coordinator's turn is still closing, and
         // a delegated result can land after that; wait for the session to stop
         // changing before the transcript is read.
         await waitForSessionSettled(server, { sessionId: record.sessionId });
         const messages = await readSessionMessages(server, record.sessionId);
         if (messages.length === 0) {
            throw new Error("The live run wrote no messages; refusing to save an empty transcript.");
         }
         writeTranscript({
            messages,
            apiKey,
            homeDir: server.homeDir,
            scenario
         });
      }

      const notebook = await exportNotebook(server);
      for (const record of records) {
         console.log(
            `  map-notebook-${record.theme}: ${record.durationSeconds}s, ` +
               `${record.width}x${record.height}`
         );
      }
      console.log(`Notebook fixture: ${notebook} -> ${NOTEBOOK_FIXTURE}`);
   } finally {
      await browser?.close();
      await server.stop();
   }

   return { records };
}
