/**
 * Assemble the published docs site from `docs/`.
 *
 * The Markdown under `docs/` is the source of truth. This script generates the
 * Starlight content collection:
 *
 * - user-guide pages from the capture registry, with numeric filename prefixes
 *   removed from public URLs
 * - approved developer reference pages from `site-manifest.mjs`
 * - frontmatter, clean titles, and links rewritten to site routes or GitHub
 * - screenshots copied beside the user-guide pages
 *
 * Generated content is gitignored; run `pnpm docs:site:build` to regenerate it.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { homeStrings } from "../i18n.mjs";
import {
   cleanUserGuideSlug,
   developerDocs,
   developerPagesByGroup,
   docsPreview,
   guideIndexMeta,
   publishedUserGuidePages,
   repoUrl,
   userGuidePageMeta
} from "../site-manifest.mjs";
import {
   DEFAULT_GUIDE_LOCALE,
   GUIDE_LOCALES
} from "../../tools/docs-capture/locales.mjs";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const siteRoot = path.resolve(scriptDir, "..");
const repoRoot = path.resolve(siteRoot, "..");
const docsRoot = path.join(repoRoot, "docs");
const contentRoot = path.join(siteRoot, "src", "content", "docs");

function guideDirFor(locale) {
   return path.join(docsRoot, ...locale.sourceDir.split("/"));
}

function buildEntries() {
   const entries = [];
   const englishGuideDir = guideDirFor(DEFAULT_GUIDE_LOCALE);
   const englishIndex = guideIndexMeta(DEFAULT_GUIDE_LOCALE);

   entries.push({
      locale: DEFAULT_GUIDE_LOCALE,
      source: path.join(englishGuideDir, "README.md"),
      route: DEFAULT_GUIDE_LOCALE.routePrefix,
      index: true,
      title: englishIndex.title,
      description: englishIndex.description
   });

   for (const page of publishedUserGuidePages) {
      entries.push({
         locale: DEFAULT_GUIDE_LOCALE,
         source: path.join(englishGuideDir, `${page.slug}.md`),
         route: `${DEFAULT_GUIDE_LOCALE.routePrefix}/${cleanUserGuideSlug(page.slug)}`,
         title: page.title,
         description: page.summary
      });
   }

   for (const doc of developerDocs) {
      entries.push({
         locale: DEFAULT_GUIDE_LOCALE,
         source: path.join(docsRoot, doc.source),
         route: doc.route,
         title: doc.title,
         description: doc.description
      });
   }

   for (const locale of GUIDE_LOCALES) {
      if (locale.id === DEFAULT_GUIDE_LOCALE.id) {
         continue;
      }

      const localeGuideDir = guideDirFor(locale);
      const localeIndex = guideIndexMeta(locale);
      const indexSource = path.join(localeGuideDir, "README.md");
      if (fs.existsSync(indexSource)) {
         entries.push({
            locale,
            source: indexSource,
            route: locale.routePrefix,
            index: true,
            title: localeIndex.title,
            description: localeIndex.description
         });
      }

      for (const page of publishedUserGuidePages) {
         const source = path.join(localeGuideDir, `${page.slug}.md`);
         if (!fs.existsSync(source)) {
            continue;
         }
         const meta = userGuidePageMeta(page, locale);
         entries.push({
            locale,
            source,
            route: `${locale.routePrefix}/${cleanUserGuideSlug(page.slug)}`,
            title: meta.title,
            description: meta.summary
         });
      }
   }

   return entries;
}

const entries = buildEntries();

const routeBySource = new Map(
   entries.map((entry) => [path.resolve(entry.source), entry.route])
);

const warnings = [];

function stripLeadingTitle(body) {
   const lines = body.split("\n");
   const first = lines.findIndex((line) => line.trim() !== "");
   if (first >= 0 && /^#\s+/.test(lines[first])) {
      lines.splice(first, 1);
   }
   return lines.join("\n").replace(/^\n+/, "");
}

function stripCaptureMarkers(body) {
   return body.replace(
      /^\s*<!--\s*\/?docs:capture\b[^>]*-->\s*$/gm,
      ""
   );
}

function escapeHtml(value) {
   return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
}

const HOME_TOPIC_SLUGS = [
   "01-install-and-start",
   "03-connect-a-data-source",
   "05-work-with-notebooks",
   "08-chat-with-an-agent"
];

function relativeRoute(fromRoute, toRoute) {
   // Starlight serves pages at trailing-slash URLs, so a page route is also
   // the directory relative links resolve from.
   const relative = path.posix.relative(fromRoute, toRoute);
   const url =
      relative === "" ? "./" : relative.startsWith(".") ? relative : `./${relative}`;
   return url.endsWith("/") ? url : `${url}/`;
}

function fallbackLocalizedRoute(target, locale) {
   if (locale.id === DEFAULT_GUIDE_LOCALE.id) {
      return undefined;
   }

   const localeGuideDir = guideDirFor(locale);
   const englishGuideDir = guideDirFor(DEFAULT_GUIDE_LOCALE);
   const relativeTarget = path.relative(localeGuideDir, target);
   if (
      relativeTarget.startsWith("..") ||
      path.isAbsolute(relativeTarget)
   ) {
      return undefined;
   }

   return routeBySource.get(path.resolve(englishGuideDir, relativeTarget));
}

function rewriteTarget(sourceFile, sourceRoute, href, locale) {
   if (
      href.startsWith("http://") ||
      href.startsWith("https://") ||
      href.startsWith("mailto:")
   ) {
      return href;
   }

   const hashIndex = href.indexOf("#");
   const pathname = hashIndex >= 0 ? href.slice(0, hashIndex) : href;
   const hash = hashIndex >= 0 ? href.slice(hashIndex) : "";

   if (pathname === "") {
      return href;
   }

   const target = path.resolve(path.dirname(sourceFile), pathname);
   const route =
      routeBySource.get(target) ?? fallbackLocalizedRoute(target, locale);
   if (route) {
      return `${relativeRoute(sourceRoute, route)}${hash}`;
   }

   if (fs.existsSync(target)) {
      if (docsPreview) {
         return null;
      }
      const repoPath = path.relative(repoRoot, target).split(path.sep).join("/");
      return `${repoUrl}/blob/main/${repoPath}${hash}`;
   }

   if (pathname.endsWith(".md")) {
      warnings.push(
         `${path.relative(repoRoot, sourceFile)} links to unpublished ${pathname}`
      );
      return null;
   }

   warnings.push(
      `${path.relative(repoRoot, sourceFile)} links to missing ${pathname}`
   );
   return href;
}

function rewriteLinks(sourceFile, sourceRoute, body, locale) {
   return body.replace(
      /(?<!!)\[([^\]]*)\]\(([^)\s]+)(\s+"[^"]*")?\)/g,
      (match, text, href, title = "") => {
         const rewritten = rewriteTarget(
            sourceFile,
            sourceRoute,
            href,
            locale
         );
         if (rewritten === null) {
            return text;
         }
         return `[${text}](${rewritten}${title})`;
      }
   );
}

function frontmatter({ title, description }) {
   return [
      "---",
      `title: ${JSON.stringify(title)}`,
      `description: ${JSON.stringify(description)}`,
      ...(docsPreview
         ? ["banner:", `  content: ${JSON.stringify(PREVIEW_BANNER)}`]
         : []),
      "---",
      ""
   ].join("\n");
}

function writeEntry(entry) {
   const raw = fs.readFileSync(entry.source, "utf8");
   const body = rewriteLinks(
      entry.source,
      entry.route,
      stripCaptureMarkers(stripLeadingTitle(raw)),
      entry.locale
   );
   const target = path.join(
      contentRoot,
      `${entry.route}${entry.index ? "/index" : ""}.md`
   );
   fs.mkdirSync(path.dirname(target), { recursive: true });
   fs.writeFileSync(target, `${frontmatter(entry)}${body.trimEnd()}\n`);
}

function writeHomePage(locale) {
   const strings = homeStrings(locale);
   const actions = docsPreview
      ? [
           {
              text: strings.readUserGuide,
              link: "user-guide/",
              icon: "right-arrow",
              variant: "primary"
           }
        ]
      : [
           {
              text: strings.getStarted,
              link: "user-guide/install-and-start/",
              icon: "right-arrow",
              variant: "primary"
           },
           {
              text: strings.userGuide,
              link: "user-guide/",
              icon: "open-book",
              variant: "secondary"
           }
        ];
   const actionsYaml = actions
      .map(
         (action) =>
            `    - text: ${JSON.stringify(action.text)}\n      link: ${action.link}\n      icon: ${action.icon}\n      variant: ${action.variant}`
      )
      .join("\n");
   const connectHref = docsPreview
      ? "user-guide/"
      : "user-guide/install-and-start/";
   const banner = docsPreview
      ? `banner:\n  content: ${JSON.stringify(strings.previewBanner)}\n`
      : "";

   const topics = HOME_TOPIC_SLUGS.map((slug) =>
      publishedUserGuidePages.find((page) => page.slug === slug)
   ).filter(Boolean);
   const topicLinks = topics
      .map((page) => {
         const meta = userGuidePageMeta(page, locale);
         return `      <a class="home-topic" href="user-guide/${cleanUserGuideSlug(page.slug)}/">
         <strong>${escapeHtml(meta.title)}</strong>
         <span>${escapeHtml(meta.summary)}</span>
      </a>`;
      })
      .join("\n");

   const body = `---
title: ${JSON.stringify(strings.pageTitle)}
description: ${JSON.stringify(strings.description)}
${banner}template: splash
hero:
  title: ${JSON.stringify(strings.heroTitle)}
  tagline: ${JSON.stringify(strings.tagline)}
  actions:
${actionsYaml}
---

<div class="home-shell">
  <div class="home-start">
    <section class="home-quickstart" aria-labelledby="home-quickstart-title">
      <h2 id="home-quickstart-title">${escapeHtml(strings.quickstartTitle)}</h2>
      <p>${escapeHtml(strings.quickstartBody)}</p>
      <div class="home-terminal" aria-label=${JSON.stringify(strings.terminalAria)}>
        <div class="home-terminal-bar" aria-hidden="true">
          <span></span><span></span><span></span>
        </div>
        <pre><code><span class="home-terminal-prompt">$</span> uv tool install kontext-studio
<span class="home-terminal-prompt">$</span> kontext serve</code></pre>
      </div>
      <a class="home-button" href="${connectHref}">${escapeHtml(strings.installGuide)}</a>
    </section>
    <section class="home-paths" aria-labelledby="home-paths-title">
      <h2 id="home-paths-title">${escapeHtml(strings.docsTitle)}</h2>
      <div class="home-path-list">
        <a class="home-path" href="user-guide/">
          <strong>${escapeHtml(strings.userGuide)}</strong>
          <span>${escapeHtml(strings.userGuideDesc)}</span>
        </a>
        <a class="home-path" href="develop/">
          <strong>${escapeHtml(strings.developerGuide)}</strong>
          <span>${escapeHtml(strings.developerGuideDesc)}</span>
        </a>
        <a class="home-path" href="${escapeHtml(strings.productOverviewUrl)}">
          <strong>${escapeHtml(strings.productOverview)}</strong>
          <span>${escapeHtml(strings.productOverviewDesc)}</span>
        </a>
      </div>
    </section>
  </div>
  <section class="home-topics" aria-labelledby="home-topics-title">
    <div class="home-section-head">
      <h2 id="home-topics-title">${escapeHtml(strings.topicsTitle)}</h2>
      <p>${escapeHtml(strings.topicsDescription)}</p>
    </div>
    <div class="home-topic-grid">
${topicLinks}
    </div>
  </section>
  <section class="home-demo" aria-labelledby="home-demo-title">
    <div class="home-section-head">
      <h2 id="home-demo-title">${escapeHtml(strings.demoTitle)}</h2>
      <p>${escapeHtml(strings.demoDescription)}</p>
    </div>
    <figure>
      <div class="home-demo-frame">
        <div class="home-demo-chrome" aria-hidden="true">
          <span class="home-demo-dot"></span>
          <span class="home-demo-dot"></span>
          <span class="home-demo-dot"></span>
          <span class="home-demo-address"></span>
        </div>
        <video
          id="home-demo-video"
          src="/media/map-notebook-light.mp4"
          poster="/media/map-notebook-light-poster.png"
          data-light-src="/media/map-notebook-light.mp4"
          data-dark-src="/media/map-notebook-dark.mp4"
          data-light-poster="/media/map-notebook-light-poster.png"
          data-dark-poster="/media/map-notebook-dark-poster.png"
          width="1200"
          height="900"
          autoplay
          loop
          muted
          playsinline
          aria-label=${JSON.stringify(strings.videoAlt)}
        ></video>
        <img
          id="home-demo-poster"
          src="/media/map-notebook-light-poster.png"
          data-light-src="/media/map-notebook-light-poster.png"
          data-dark-src="/media/map-notebook-dark-poster.png"
          alt=${JSON.stringify(strings.videoAlt)}
          class="home-demo-poster"
          width="1200"
          height="900"
        />
      </div>
      <figcaption>${escapeHtml(strings.demoCaption)}</figcaption>
    </figure>
  </section>
</div>

<script>
  document.addEventListener("DOMContentLoaded", () => {
    const video = document.getElementById("home-demo-video");
    const poster = document.getElementById("home-demo-poster");
    if (!video || !poster) return;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduceMotion) {
      video.style.display = "none";
    }
    const applyTheme = () => {
      const dark = document.documentElement.dataset.theme === "dark";
      const videoSrc = video.dataset[dark ? "darkSrc" : "lightSrc"];
      const posterSrc = video.dataset[dark ? "darkPoster" : "lightPoster"];
      const stillSrc = poster.dataset[dark ? "darkSrc" : "lightSrc"];
      if (!reduceMotion) {
        poster.style.display = "none";
        if (videoSrc && video.getAttribute("src") !== videoSrc) {
          video.src = videoSrc;
          video.poster = posterSrc;
          video.load();
          void video.play().catch(() => {});
        }
        return;
      }
      video.style.display = "none";
      poster.style.display = "block";
      if (stillSrc && poster.getAttribute("src") !== stillSrc) {
        poster.src = stillSrc;
      }
    };
    applyTheme();
    new MutationObserver(applyTheme).observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"]
    });
  });
</script>
`;

   const targetDir =
      locale.id === DEFAULT_GUIDE_LOCALE.id
         ? contentRoot
         : path.join(contentRoot, locale.starlightKey);
   fs.mkdirSync(targetDir, { recursive: true });
   fs.writeFileSync(path.join(targetDir, "index.md"), body);
}

function writeDeveloperIndex() {
   // Preview builds do not link out to GitHub while the repository is private.
   const repoLink = (label, file) =>
      docsPreview
         ? `\`${file}\``
         : `[${label}](${repoUrl}/blob/main/${file})`;
   const lines = [
      "---",
      'title: "Developer guide"',
      'description: "Architecture and repository workflows for people contributing to Kontext."',
      ...(docsPreview
         ? ["banner:", `  content: ${JSON.stringify(PREVIEW_BANNER)}`]
         : []),
      "---",
      "",
      "These pages explain how Kontext is put together and how to work in this",
      "repository. They assume a checkout.",
      "",
      "## Getting started",
      "",
      `- ${repoLink("Contributing guide", "CONTRIBUTING.md")} — prerequisites, local setup, common commands, and the pull request process.`,
      `- ${repoLink("Agent guide", "AGENTS.md")} — the canonical architecture and conventions reference.`,
      ""
   ];

   for (const group of developerPagesByGroup) {
      lines.push(`## ${group.label}`, "");
      for (const doc of group.docs) {
         lines.push(
            `- [${doc.title}](${relativeRoute("develop", doc.route)}) — ${doc.description}`
         );
      }
      lines.push("");
   }

   fs.writeFileSync(path.join(contentRoot, "develop", "index.md"), lines.join("\n"));
}

function copyAssets() {
   const englishAssets = path.join(
      guideDirFor(DEFAULT_GUIDE_LOCALE),
      "assets"
   );

   for (const locale of GUIDE_LOCALES) {
      const target = path.join(
         contentRoot,
         ...locale.routePrefix.split("/"),
         "assets"
      );
      // Localized pages reuse the English screenshots until localized assets
      // are captured; per-locale assets overlay the fallback copies.
      fs.cpSync(englishAssets, target, { recursive: true });
      if (locale.id === DEFAULT_GUIDE_LOCALE.id) {
         continue;
      }
      const localizedAssets = path.join(guideDirFor(locale), "assets");
      if (fs.existsSync(localizedAssets)) {
         fs.cpSync(localizedAssets, target, { recursive: true });
      }
   }
}

fs.rmSync(contentRoot, { recursive: true, force: true });
fs.mkdirSync(contentRoot, { recursive: true });

for (const entry of entries) {
   if (!fs.existsSync(entry.source)) {
      throw new Error(
         `Missing source document: ${path.relative(repoRoot, entry.source)}`
      );
   }
   writeEntry(entry);
}

for (const locale of GUIDE_LOCALES) {
   writeHomePage(locale);
}
writeDeveloperIndex();
copyAssets();

if (warnings.length > 0) {
   console.warn(
      `[docs-site] rewrote ${warnings.length} link${warnings.length === 1 ? "" : "s"} without a published target:`
   );
   for (const warning of warnings) {
      console.warn(`  ${warning}`);
   }
}

console.log(
   `[docs-site] synced ${entries.length} pages and ${
      fs.readdirSync(path.join(contentRoot, "user-guide", "assets")).length
   } asset directories into ${path.relative(repoRoot, contentRoot)}.`
);
