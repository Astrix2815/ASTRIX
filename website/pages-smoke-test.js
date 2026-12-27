"use strict";
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

const root = __dirname;
execFileSync(process.execPath, ["scripts/prepare-pages.mjs"], { cwd: root, stdio: "inherit" });
const site = path.join(root, "_site");
for (const file of [
  "index.html", "guide/index.html", "contact/index.html", "terms/index.html",
  "privacy/index.html", "legal/terms-of-service/index.html",
  "legal/privacy-policy/index.html", "404.html", "styles.css", "app.js",
  "accessibility.css", "favicon.svg", "site.webmanifest", "robots.txt", "sitemap.xml"
]) assert.ok(fs.existsSync(path.join(site, file)), "Pages output should contain " + file);

const home = fs.readFileSync(path.join(site, "index.html"), "utf8");
assert.match(home, /https:\/\/astrix2815\.github\.io\/ASTRIX\//);
assert.match(home, /href="\/ASTRIX\/guide\//);
assert.match(home, /src="\/ASTRIX\/app\.js"/);
const guide = fs.readFileSync(path.join(site, "guide/index.html"), "utf8");
assert.match(guide, /astrix-website-production\.up\.railway\.app\/auth\/discord\?return_to=/);
for (const file of ["index.html", "guide/index.html", "contact/index.html", "terms/index.html", "privacy/index.html"]) {
  const html = fs.readFileSync(path.join(site, file), "utf8");
  assert.doesNotMatch(html, /(?:href|src)="\/(?!ASTRIX\/)/, file + " should not contain root-relative paths outside the Pages project base");
}
const app = fs.readFileSync(path.join(site, "app.js"), "utf8");
assert.match(app, /astrix-website-production\.up\.railway\.app/);
assert.doesNotMatch(app, /fetch\(["']\/(?:api|auth)/, "static Pages must not attempt same-origin API/session calls");
const manifest = JSON.parse(fs.readFileSync(path.join(site, "site.webmanifest"), "utf8"));
assert.equal(manifest.start_url, "/ASTRIX/");
assert.equal(manifest.scope, "/ASTRIX/");
assert.match(fs.readFileSync(path.join(site, "robots.txt"), "utf8"), /astrix2815\.github\.io\/ASTRIX\/sitemap\.xml/);
assert.match(fs.readFileSync(path.join(site, "sitemap.xml"), "utf8"), /astrix2815\.github\.io\/ASTRIX\/guide\//);
console.log("ASTRIX GitHub Pages smoke tests passed");
