"use strict";
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const zlib = require("node:zlib");

const PORT = Number(process.env.PORT || 3000);
const ROOT = path.join(__dirname, "public");
const CLIENT_ID = process.env.DISCORD_CLIENT_ID || process.env.DISCORD_APPLICATION_ID || "";
const CLIENT_SECRET = process.env.DISCORD_CLIENT_SECRET || "";
const REDIRECT_URI = process.env.DISCORD_REDIRECT_URI || "";
const SESSION_SECRET = process.env.SESSION_SECRET || "";
const APP_ID = process.env.DISCORD_APPLICATION_ID || CLIENT_ID;
const BOT_TOKEN = process.env.DISCORD_BOT_TOKEN || "";
const SETUP_TOKEN = process.env.DISCORD_SETUP_TOKEN || "";
const PAGES_SITE_URL = "https://astrix2815.github.io/ASTRIX/";

const mime = { ".html":"text/html; charset=utf-8", ".css":"text/css; charset=utf-8", ".js":"text/javascript; charset=utf-8", ".svg":"image/svg+xml", ".png":"image/png", ".webp":"image/webp", ".ico":"image/x-icon", ".xml":"application/xml; charset=utf-8", ".txt":"text/plain; charset=utf-8", ".webmanifest":"application/manifest+json; charset=utf-8" };
const b64 = value => Buffer.from(value).toString("base64url");
const fromB64 = value => Buffer.from(value, "base64url");
function encrypt(value) {
  if (!SESSION_SECRET) throw new Error("SESSION_SECRET is not configured");
  const key = crypto.createHash("sha256").update(SESSION_SECRET).digest();
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv("aes-256-gcm", key, iv);
  const data = Buffer.concat([cipher.update(JSON.stringify(value)), cipher.final()]);
  return [b64(iv), b64(cipher.getAuthTag()), b64(data)].join(".");
}
function decrypt(value) {
  if (!SESSION_SECRET || !value) return null;
  try {
    const [iv, tag, data] = value.split(".").map(fromB64);
    const decipher = crypto.createDecipheriv("aes-256-gcm", crypto.createHash("sha256").update(SESSION_SECRET).digest(), iv);
    decipher.setAuthTag(tag);
    return JSON.parse(Buffer.concat([decipher.update(data), decipher.final()]).toString());
  } catch { return null; }
}
function sign(value) {
  return crypto.createHmac("sha256", SESSION_SECRET || "missing-session-secret").update(value).digest("base64url");
}
function cookie(req, name) {
  const raw = req.headers.cookie || "";
  const item = raw.split(";").map(x => x.trim()).find(x => x.startsWith(name + "="));
  if (!item) return "";
  try { return decodeURIComponent(item.slice(name.length + 1)); } catch { return ""; }
}
function appendCookie(res, value) {
  const current = res.getHeader("Set-Cookie");
  const values = current ? (Array.isArray(current) ? current : [current]) : [];
  res.setHeader("Set-Cookie", [...values, value]);
}
function setCookie(res, name, value, maxAge = 60 * 60 * 24 * 7) {
  appendCookie(res, `${name}=${encodeURIComponent(value)}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${maxAge}`);
}
function clearCookie(res, name) {
  appendCookie(res, `${name}=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0`);
}
function setSecurityHeaders(req, res) {
  res.setHeader("Content-Security-Policy", [
    "default-src 'self'", "base-uri 'self'", "object-src 'none'", "frame-ancestors 'none'",
    "form-action 'self'", "script-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com data:", "img-src 'self' data:",
    "connect-src 'self'", "upgrade-insecure-requests"
  ].join("; "));
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Referrer-Policy", "strict-origin-when-cross-origin");
  res.setHeader("X-Frame-Options", "DENY");
  res.setHeader("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
  res.setHeader("Cross-Origin-Resource-Policy", "same-origin");
  const proto = String(req.headers["x-forwarded-proto"] || "").split(",").map(value => value.trim().toLowerCase());
  if (proto.includes("https")) res.setHeader("Strict-Transport-Security", "max-age=31536000");
}
function json(res, status, data, head = false) {
  res.writeHead(status, { "Content-Type":"application/json; charset=utf-8", "Cache-Control":"no-store" });
  res.end(head ? undefined : JSON.stringify(data));
}
function redirect(res, location) {
  res.writeHead(302, { Location: location, "Cache-Control":"no-store" }); res.end();
}
function readBody(req) {
  return new Promise((resolve, reject) => {
    let body = ""; req.on("data", chunk => { body += chunk; if (body.length > 16_384) reject(new Error("Request too large")); });
    req.on("end", () => { try { resolve(body ? JSON.parse(body) : {}); } catch { reject(new Error("Invalid JSON")); } });
    req.on("error", reject);
  });
}
async function discord(pathname, options = {}) {
  const response = await fetch("https://discord.com/api/v10" + pathname, options);
  const text = await response.text();
  let data; try { data = text ? JSON.parse(text) : {}; } catch { data = { message: text }; }
  if (!response.ok) throw new Error(data.message || `Discord API returned ${response.status}`);
  return data;
}
async function registerRoleMetadata() {
  if (!BOT_TOKEN || !APP_ID) {
    console.warn("[linked-roles] metadata registration skipped: DISCORD_BOT_TOKEN or DISCORD_APPLICATION_ID is missing");
    return;
  }
  try {
    const result = await discord(`/applications/${APP_ID}/role-connections/metadata`, {
      method:"PUT",
      headers:{ Authorization:"Bot " + BOT_TOKEN, "Content-Type":"application/json" },
      body:JSON.stringify([{ key:"astrix_account", name:"ASTRIX Account", description:"Connected an ASTRIX account to Discord", type:7 }])
    });
    console.log("[linked-roles] metadata registered", JSON.stringify(result));
  } catch (error) {
    console.error("[linked-roles] metadata registration failed:", error.message);
  }
}
function safeOAuthReturnTo(value) {
  if (!value) return "/";
  try {
    const candidate = new URL(value);
    const allowed = new URL(PAGES_SITE_URL);
    if (candidate.origin === allowed.origin && candidate.pathname === allowed.pathname && !candidate.search && !candidate.hash) {
      return allowed.toString();
    }
  } catch {}
  return "/";
}
function oauthResultUrl(returnTo, status) {
  if (returnTo === "/") return "/?login=" + encodeURIComponent(status);
  const target = new URL(returnTo);
  target.searchParams.set("login", status);
  return target.toString();
}
function verifyOAuthState(req, state) {
  const saved = cookie(req, "__Host-astrix_oauth_state").split(".");
  if (saved.length === 2) {
    const signature = saved[1] || "";
    const expected = sign(state);
    if (!state || saved[0] !== state || signature.length !== expected.length || !crypto.timingSafeEqual(Buffer.from(signature), Buffer.from(expected))) return null;
    return "/";
  }
  const [savedState, encodedReturnTo, signature] = saved;
  if (!state || savedState !== state || !encodedReturnTo || !signature) return null;
  let returnTo;
  try { returnTo = fromB64(encodedReturnTo).toString("utf8"); } catch { return null; }
  if (safeOAuthReturnTo(returnTo) !== returnTo) return null;
  const expected = sign(state + "." + encodedReturnTo);
  if (signature.length !== expected.length || !crypto.timingSafeEqual(Buffer.from(signature), Buffer.from(expected))) return null;
  return returnTo;
}
function startOAuth(res, url) {
  if (!CLIENT_ID || !CLIENT_SECRET || !REDIRECT_URI || !SESSION_SECRET) return json(res, 503, { error:"Discord login is not configured. Check DISCORD_CLIENT_ID, DISCORD_CLIENT_SECRET, DISCORD_REDIRECT_URI and SESSION_SECRET on the ASTRIX Website service." });
  const state = crypto.randomBytes(24).toString("hex");
  const returnTo = safeOAuthReturnTo(url.searchParams.get("return_to"));
  const encodedReturnTo = b64(returnTo);
  setCookie(res, "__Host-astrix_oauth_state", state + "." + encodedReturnTo + "." + sign(state + "." + encodedReturnTo), 600);
  const params = new URLSearchParams({ client_id:CLIENT_ID, redirect_uri:REDIRECT_URI, response_type:"code", scope:"identify role_connections.write", state });
  redirect(res, "https://discord.com/oauth2/authorize?" + params.toString());
}
async function updateRoleConnection(accessToken, user) {
  if (!APP_ID) throw new Error("DISCORD_APPLICATION_ID is not configured");
  return discord(`/users/@me/applications/${APP_ID}/role-connection`, {
    method:"PUT",
    headers:{ Authorization:"Bearer " + accessToken, "Content-Type":"application/json" },
    body:JSON.stringify({
      platform_name:"ASTRIX",
      platform_username:user.global_name || user.username,
      metadata:{ astrix_account:1 }
    })
  });
}
async function handle(req, res) {
  setSecurityHeaders(req, res);
  const url = new URL(req.url, "http://localhost");
  let pathname;
  try { pathname = decodeURIComponent(url.pathname); }
  catch { return json(res, 400, { error:"Invalid request path." }); }
  if (req.method === "GET" && pathname === "/health") return json(res, 200, { ok:true, service:"astrix-website" });
  if (req.method === "GET" && pathname === "/auth/discord") return startOAuth(res, url);
  if (req.method === "GET" && pathname === "/discord/linked-roles") return startOAuth(res, url);
  if (req.method === "GET" && pathname === "/auth/discord/callback") {
    const state = url.searchParams.get("state") || "";
    const returnTo = verifyOAuthState(req, state);
    if (!returnTo) return json(res, 400, { error:"OAuth state check failed. Please try signing in again." });
    if (url.searchParams.has("error")) { clearCookie(res, "__Host-astrix_oauth_state"); return redirect(res, oauthResultUrl(returnTo, "cancelled")); }
    const code = url.searchParams.get("code");
    if (!code) { clearCookie(res, "__Host-astrix_oauth_state"); return json(res, 400, { error:"Missing OAuth authorization code." }); }
    try {
      const tokenResponse = await fetch("https://discord.com/api/v10/oauth2/token", {
        method:"POST", headers:{ "Content-Type":"application/x-www-form-urlencoded" },
        body:new URLSearchParams({ client_id:CLIENT_ID, client_secret:CLIENT_SECRET, grant_type:"authorization_code", code, redirect_uri:REDIRECT_URI })
      });
      const tokens = await tokenResponse.json();
      if (!tokenResponse.ok) { console.error("[oauth] token exchange rejected", tokenResponse.status, tokens.error || "unknown_error", tokens.error_description || ""); throw new Error(tokens.error_description || `Discord token exchange failed (${tokenResponse.status})`); }
      const user = await discord("/users/@me", { headers:{ Authorization:"Bearer " + tokens.access_token } });
      const session = { user:{ id:user.id, username:user.username, global_name:user.global_name, avatar:user.avatar }, access_token:tokens.access_token, refresh_token:tokens.refresh_token, expires_at:Date.now() + Number(tokens.expires_in || 604800) * 1000 };
      try { await updateRoleConnection(tokens.access_token, user); session.role_connection_updated = true; }
      catch (error) { session.role_connection_error = error.message; }
      const sessionMaxAge = Math.max(60, Math.min(60 * 60 * 24 * 7, Math.floor((session.expires_at - Date.now()) / 1000)));
      setCookie(res, "__Host-astrix_session", encrypt(session), sessionMaxAge);
      clearCookie(res, "__Host-astrix_oauth_state");
      return redirect(res, oauthResultUrl(returnTo, session.role_connection_updated ? "success" : "role-error"));
    } catch (error) {
      clearCookie(res, "__Host-astrix_oauth_state");
      console.error("[oauth]", error.message);
      return redirect(res, oauthResultUrl(returnTo, "error"));
    }
  }
  if (req.method === "GET" && pathname === "/api/me") {
    const sessionCookie = cookie(req, "__Host-astrix_session");
    const session = decrypt(sessionCookie);
    const validSession = !!session?.user && Number.isFinite(Number(session.expires_at)) && Number(session.expires_at) > Date.now();
    if (!validSession) {
      if (sessionCookie) clearCookie(res, "__Host-astrix_session");
      return json(res, 200, { authenticated:false, user:null, linkedRoleReady:false, roleConnectionError:null });
    }
    return json(res, 200, { authenticated:true, user:session.user, linkedRoleReady:!!session.role_connection_updated, roleConnectionError:session.role_connection_error || null });
  }
  if (req.method === "POST" && pathname === "/auth/logout") {
    clearCookie(res, "__Host-astrix_session"); return json(res, 200, { ok:true });
  }
  if (req.method === "POST" && pathname === "/api/discord/register-metadata") {
    if (!SETUP_TOKEN || req.headers.authorization !== "Bearer " + SETUP_TOKEN) return json(res, 401, { error:"Unauthorized" });
    if (!BOT_TOKEN || !APP_ID) return json(res, 503, { error:"Set DISCORD_BOT_TOKEN and DISCORD_APPLICATION_ID first." });
    try {
      const result = await discord(`/applications/${APP_ID}/role-connections/metadata`, {
        method:"PUT", headers:{ Authorization:"Bot " + BOT_TOKEN, "Content-Type":"application/json" },
        body:JSON.stringify([{ key:"astrix_account", name:"ASTRIX Account", description:"Connected an ASTRIX account to Discord", type:7 }])
      });
      return json(res, 200, { ok:true, metadata:result });
    } catch (error) { return json(res, 502, { error:error.message }); }
  }
  if (req.method === "GET" && pathname === "/api/discord/role-connection") {
    const auth = req.headers.authorization || "";
    if (!auth.startsWith("Bearer ")) return json(res, 401, { error:"Missing Discord bearer token" });
    try {
      const user = await discord("/users/@me", { headers:{ Authorization:auth } });
      return json(res, 200, { platform_name:"ASTRIX", platform_username:user.global_name || user.username, metadata:{ astrix_account:1 } });
    } catch (error) { return json(res, 401, { error:error.message }); }
  }
  const isReadRequest = req.method === "GET" || req.method === "HEAD";
  const headOnly = req.method === "HEAD";
  if (isReadRequest && (pathname === "/terms" || pathname === "/legal/terms-of-service")) return serveFile(res, "terms.html", 200, headOnly, req);
  if (isReadRequest && (pathname === "/privacy" || pathname === "/legal/privacy-policy")) return serveFile(res, "privacy.html", 200, headOnly, req);
  if (isReadRequest && pathname === "/guide") return serveFile(res, "guide.html", 200, headOnly, req);
  if (isReadRequest && pathname === "/contact") return serveFile(res, "contact.html", 200, headOnly, req);
  if (isReadRequest && pathname === "/") return serveFile(res, "index.html", 200, headOnly, req);
  if (isReadRequest) {
    const candidate = path.resolve(ROOT, "." + pathname);
    if (!candidate.startsWith(ROOT + path.sep)) return json(res, 403, { error:"Forbidden" });
    return servePath(res, candidate, 200, headOnly, req);
  }
  return json(res, 404, { error:"Not found" }, req.method === "HEAD");
}
function serveFile(res, name, status = 200, head = false, req = null) { return servePath(res, path.join(ROOT, name), status, head, req); }
function servePath(res, file, status = 200, head = false, req = null) {
  fs.readFile(file, (error, content) => {
    if (error) {
      if (!path.extname(file) && path.basename(file) !== "404.html") return serveFile(res, "404.html", 404, head, req);
      return json(res, 404, { error:"Not found" }, head);
    }
    const extension = path.extname(file).toLowerCase();
    const compressible = [".html", ".css", ".js", ".svg", ".xml", ".txt", ".webmanifest"].includes(extension);
    const acceptsGzip = String(req?.headers?.["accept-encoding"] || "").split(",").some(value => {
      const [coding, ...parameters] = value.trim().toLowerCase().split(";");
      const quality = parameters.find(parameter => parameter.trim().startsWith("q="));
      return coding === "gzip" && (!quality || Number(quality.trim().slice(2)) > 0);
    });
    const body = compressible && content.length >= 1024 && acceptsGzip
      ? zlib.gzipSync(content, { level:zlib.constants.Z_BEST_SPEED })
      : content;
    const etag = '"' + crypto.createHash("sha256").update(body).digest("base64url") + '"' ;
    const headers = {
      "Content-Type":mime[extension] || "application/octet-stream",
      "Cache-Control":extension===".html" ? "no-cache" : "public, max-age=3600, stale-while-revalidate=86400",
      "ETag":etag,
      "Content-Length":body.length,
      ...(compressible ? { "Vary":"Accept-Encoding" } : {}),
      ...(body !== content ? { "Content-Encoding":"gzip" } : {})
    };
    const clientEtags = String(req?.headers?.["if-none-match"] || "").split(",").map(value => value.trim());
    if (clientEtags.includes(etag) || clientEtags.includes("*")) { res.writeHead(304, headers); return res.end(); }
    res.writeHead(status, headers);
    res.end(head ? undefined : body);
  });
}
const server = http.createServer((req, res) => { handle(req, res).catch(error => { console.error("[server]", error.message); if (!res.headersSent) json(res, 500, { error:"Internal server error" }); else res.end(); }); });
server.listen(PORT, "0.0.0.0", () => { console.log(`ASTRIX website listening on ${PORT}`); registerRoleMetadata(); });
