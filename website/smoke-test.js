"use strict";
const { spawn } = require("node:child_process");
const assert = require("node:assert/strict");

async function startServer(extraEnv = {}) {
  const port = 34000 + Math.floor(Math.random() * 1000);
  const child = spawn(process.execPath, ["server.js"], {
    cwd: __dirname,
    env: { ...process.env, PORT: String(port), DISCORD_CLIENT_ID: "", DISCORD_CLIENT_SECRET: "", DISCORD_REDIRECT_URI: "", SESSION_SECRET: "", ...extraEnv },
    stdio: "ignore"
  });
  const base = `http://127.0.0.1:${port}`;
  try {
    let ready = false;
    for (let i = 0; i < 40; i++) {
      try { const response = await fetch(base + "/health"); if (response.ok) { ready = true; break; } } catch {}
      await new Promise(resolve => setTimeout(resolve, 150));
    }
    assert.equal(ready, true, "server should become healthy");
    return { child, base };
  } catch (error) { child.kill("SIGTERM"); throw error; }
}

(async () => {
  const first = await startServer();
  try {
    const health = await fetch(first.base + "/health", { headers: { "x-forwarded-proto": "https" } });
    assert.equal(health.status, 200);
    const csp = health.headers.get("content-security-policy") || "";
    assert.match(csp, /default-src 'self'/);
    assert.match(csp, /frame-ancestors 'none'/);
    assert.match(csp, /script-src 'self'/);
    assert.equal(health.headers.get("x-content-type-options"), "nosniff");
    assert.equal(health.headers.get("x-frame-options"), "DENY");
    assert.equal(health.headers.get("referrer-policy"), "strict-origin-when-cross-origin");
    assert.match(health.headers.get("permissions-policy") || "", /camera=\(\)/);
    assert.match(health.headers.get("strict-transport-security") || "", /max-age=31536000/);

    const landing = await (await fetch(first.base + "/")).text();
    assert.match(landing, /rel="manifest" href="\/site\.webmanifest"/);
    assert.match(landing, /property="og:title"/);
    assert.match(landing, /class="skip-link"/);
        for (const route of ["/", "/guide", "/terms", "/privacy", "/legal/terms-of-service", "/legal/privacy-policy", "/contact"]) {
      const response = await fetch(first.base + route);
      assert.equal(response.status, 200, `${route} should be served`);
      assert.match(response.headers.get("content-type") || "", /text\/html/);
      assert.match(response.headers.get("content-security-policy") || "", /script-src 'self'/);
      const body = await response.text();
      assert.ok(body.length > 500, `${route} should contain page content`);
    }

    const head = await fetch(first.base + "/", { method: "HEAD" });
    assert.equal(head.status, 200);
    assert.equal(await head.text(), "", "HEAD responses must not include a body");

    const me = await fetch(first.base + "/api/me");
    assert.equal(me.status, 200);
    assert.equal(me.headers.get("cache-control"), "no-store");
    assert.deepEqual(await me.json(), { authenticated: false, user: null, linkedRoleReady: false, roleConnectionError: null });

    const oauthMissing = await fetch(first.base + "/auth/discord", { redirect: "manual" });
    assert.equal(oauthMissing.status, 503, "OAuth must fail clearly when required credentials are absent");

    const logout = await fetch(first.base + "/auth/logout", { method: "POST" });
    assert.equal(logout.status, 200);
    const logoutCookie = logout.headers.get("set-cookie") || "";
    assert.match(logoutCookie, /__Host-astrix_session=/);
    assert.match(logoutCookie, /Secure/);
    assert.match(logoutCookie, /HttpOnly/);
    assert.match(logoutCookie, /SameSite=Lax/);

    const robots = await fetch(first.base + "/robots.txt");
    assert.equal(robots.status, 200);
    assert.match(await robots.text(), /Sitemap:/);
    const sitemap = await fetch(first.base + "/sitemap.xml");
    assert.equal(sitemap.status, 200);
    assert.match(await sitemap.text(), /<urlset/);
    const favicon = await fetch(first.base + "/favicon.svg");
    assert.equal(favicon.status, 200);
    assert.match(favicon.headers.get("content-type") || "", /image\/svg\+xml/);
    const manifest = await fetch(first.base + "/site.webmanifest");
    assert.equal(manifest.status, 200);
    assert.ok((manifest.headers.get("content-type") || "").includes("application/manifest+json"));
    assert.match(await manifest.text(), /"name": "ASTRIX/);

    const css = await fetch(first.base + "/styles.css");
    assert.equal(css.headers.get("content-encoding"), "gzip", "large text assets should be compressed");
    assert.match(css.headers.get("vary") || "", /Accept-Encoding/i);
    assert.equal(css.status, 200);
    const etag = css.headers.get("etag");
    assert.ok(etag, "static assets should expose an ETag");
    const cachedCss = await fetch(first.base + "/styles.css", { headers: { "if-none-match": etag } });
    assert.equal(cachedCss.status, 304, "matching ETag should return Not Modified");
    assert.equal(await cachedCss.text(), "", "304 responses must not include a body");
    assert.doesNotMatch(await (await fetch(first.base + "/sitemap.xml")).text(), /security\.txt/);

    const notFound = await fetch(first.base + "/this-page-does-not-exist");
    assert.equal(notFound.status, 404);
    assert.match(notFound.headers.get("content-type") || "", /text\/html/);
    assert.match(await notFound.text(), /Page not/);
  } finally { first.child.kill("SIGTERM"); }

  const configured = await startServer({
    DISCORD_CLIENT_ID: "123456789012345678",
    DISCORD_CLIENT_SECRET: "test-discord-client-secret",
    DISCORD_REDIRECT_URI: "https://example.test/auth/discord/callback",
    SESSION_SECRET: "local-test-session-secret-with-more-than-32-bytes"
  });
  try {
    const approvedReturnTo = "https://astrix2815.github.io/ASTRIX/";
    const oauth = await fetch(configured.base + "/auth/discord?return_to=" + encodeURIComponent(approvedReturnTo), { redirect: "manual" });
    assert.equal(oauth.status, 302);
    const location = new URL(oauth.headers.get("location"));
    assert.equal(location.origin, "https://discord.com");
    assert.equal(location.pathname, "/oauth2/authorize");
    assert.match(location.searchParams.get("scope") || "", /identify/);
    assert.match(location.searchParams.get("scope") || "", /role_connections\.write/);
    const stateCookie = oauth.headers.get("set-cookie") || "";
    assert.match(stateCookie, /__Host-astrix_oauth_state=/);
    assert.match(stateCookie, /Secure/);
    assert.match(stateCookie, /HttpOnly/);
    assert.match(stateCookie, /SameSite=Lax/);
    const cookieValue = stateCookie.match(/__Host-astrix_oauth_state=([^;]+)/)?.[1] || "";
    const cookieParts = cookieValue.split(".");
    assert.equal(cookieParts.length, 3, "OAuth state cookie should bind the approved static return URL");
    assert.equal(Buffer.from(cookieParts[1], "base64url").toString("utf8"), "https://astrix2815.github.io/ASTRIX/");
    const rejectedReturn = await fetch(configured.base + "/auth/discord?return_to=https%3A%2F%2Fevil.example%2F", { redirect: "manual" });
    const rejectedCookie = rejectedReturn.headers.get("set-cookie") || "";
    const rejectedValue = rejectedCookie.match(/__Host-astrix_oauth_state=([^;]+)/)?.[1] || "";
    assert.equal(Buffer.from(rejectedValue.split(".")[1], "base64url").toString("utf8"), "/", "OAuth must reject unapproved external return URLs");
  } finally { configured.child.kill("SIGTERM"); }

  console.log("ASTRIX website smoke tests passed");
})().catch(error => { console.error(error); process.exitCode = 1; });
