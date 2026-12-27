import { cp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import path from "node:path";

const root = process.cwd();
const source = path.join(root, "public");
const output = path.resolve(root, process.argv[2] || "_site");
const pagesUrl = "https://astrix2815.github.io/ASTRIX/";
const pagesPath = "/ASTRIX";
const authOrigin = "https://astrix-website-production.up.railway.app";
const returnTo = encodeURIComponent(pagesUrl);

await rm(output, { recursive: true, force: true });
await mkdir(output, { recursive: true });
await cp(source, output, { recursive: true });

const routes = new Map([
  ["/", "/"],
  ["/guide", "/guide/"],
  ["/contact", "/contact/"],
  ["/terms", "/terms/"],
  ["/privacy", "/privacy/"],
  ["/legal/terms-of-service", "/legal/terms-of-service/"],
  ["/legal/privacy-policy", "/legal/privacy-policy/"]
]);

function rewritePath(value) {
  if (value.startsWith("http:") || value.startsWith("https:") || value.startsWith("//") || value.startsWith("#") || value.startsWith("mailto:") || value.startsWith("tel:") || value.startsWith("data:")) return value;
  const clean = value.split(/[?#]/, 1)[0] || "/";
  const suffix = value.slice(clean.length);
  if (clean === "/auth/discord" || clean === "/discord/linked-roles") {
    return authOrigin + clean + "?return_to=" + returnTo;
  }
  if (routes.has(clean)) return pagesPath + routes.get(clean) + suffix;
  if (clean.startsWith(pagesPath + "/") || clean === pagesPath) return value;
  return pagesPath + (clean.startsWith("/") ? clean : "/" + clean) + suffix;
}

async function writePage(sourceName, destinationName, route) {
  let html = await readFile(path.join(source, sourceName), "utf8");
  const canonical = new URL(route, pagesUrl).toString();
  html = html.replace(/https:\/\/astrix-website-production\.up\.railway\.app[^"']*/g, canonical);
  html = html.replace(/\b(href|src)=(["'])\/([^"']*)\2/g, (_match, attribute, quote, value) => {
    const rewritten = rewritePath("/" + value);
    return attribute + "=" + quote + rewritten + quote;
  });
  const destination = path.join(output, destinationName);
  await mkdir(path.dirname(destination), { recursive: true });
  await writeFile(destination, html);
}

const pageRoutes = [
  ["index.html", "index.html", ""],
  ["guide.html", "guide/index.html", "guide/"],
  ["contact.html", "contact/index.html", "contact/"],
  ["terms.html", "terms/index.html", "terms/"],
  ["privacy.html", "privacy/index.html", "privacy/"],
  ["terms.html", "legal/terms-of-service/index.html", "legal/terms-of-service/"],
  ["privacy.html", "legal/privacy-policy/index.html", "legal/privacy-policy/"],
  ["404.html", "404.html", ""]
];
for (const [sourceName, destinationName, route] of pageRoutes) {
  await writePage(sourceName, destinationName, route);
}

const staticApp = `"use strict";
const AUTH_ORIGIN = "${authOrigin}";
const PAGES_URL = "${pagesUrl}";
const loginButton = document.getElementById("login-button");
const joinLogin = document.getElementById("join-login");
const notice = document.getElementById("site-notice");
const menuToggle = document.querySelector(".menu-toggle");
const primaryNavigation = document.getElementById("primary-navigation");

document.querySelectorAll(".site-year, #year").forEach(node => {
  node.textContent = String(new Date().getFullYear());
});
function setMenuOpen(open) {
  if (!menuToggle || !primaryNavigation) return;
  primaryNavigation.classList.toggle("open", open);
  menuToggle.setAttribute("aria-expanded", String(open));
  menuToggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
}
if (menuToggle && primaryNavigation) {
  menuToggle.addEventListener("click", () => setMenuOpen(menuToggle.getAttribute("aria-expanded") !== "true"));
  primaryNavigation.querySelectorAll("a").forEach(link => link.addEventListener("click", () => setMenuOpen(false)));
  document.addEventListener("keydown", event => { if (event.key === "Escape") setMenuOpen(false); });
}
function login() {
  const url = new URL("/auth/discord", AUTH_ORIGIN);
  url.searchParams.set("return_to", PAGES_URL);
  window.location.assign(url.toString());
}
[loginButton, joinLogin].filter(Boolean).forEach(button => button.addEventListener("click", login));
function announce(message) {
  if (!notice) return;
  notice.textContent = message;
  notice.hidden = false;
}
const params = new URLSearchParams(location.search);
if (params.has("login")) {
  const status = params.get("login");
  if (status === "success") announce("Your Discord account is connected to ASTRIX. You can close this page and return to Discord.");
  else if (status === "error") announce("Discord sign-in failed. Please try again.");
  else if (status === "role-error") announce("Your Discord account connected, but the Linked Role update failed. Please reconnect or contact support.");
  else if (status === "cancelled") announce("Discord sign-in was cancelled.");
  history.replaceState({}, "", location.pathname + location.hash);
}
`;
await writeFile(path.join(output, "app.js"), staticApp);

const manifestPath = path.join(output, "site.webmanifest");
const manifest = JSON.parse(await readFile(manifestPath, "utf8"));
manifest.start_url = pagesPath + "/";
manifest.scope = pagesPath + "/";
manifest.icons = (manifest.icons || []).map(icon => ({ ...icon, src: rewritePath(icon.src) }));
await writeFile(manifestPath, JSON.stringify(manifest, null, 2) + "\n");

await writeFile(path.join(output, "robots.txt"), [
  "User-agent: *",
  "Allow: /",
  "",
  "Sitemap: " + new URL("sitemap.xml", pagesUrl).toString(),
  ""
].join("\n"));
const sitemapRoutes = ["", "guide/", "contact/", "terms/", "privacy/", "legal/terms-of-service/", "legal/privacy-policy/"];
const sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n' +
  '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
  sitemapRoutes.map(route => "  <url><loc>" + new URL(route, pagesUrl).toString() + "</loc></url>").join("\n") +
  "\n</urlset>\n";
await writeFile(path.join(output, "sitemap.xml"), sitemap);
console.log("ASTRIX_PAGES_BUILD_OK " + JSON.stringify({ output, routes: pageRoutes.length, pagesUrl }));
