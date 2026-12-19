"""Public ASTRIX website, legal pages, and Discord Linked Roles OAuth flow."""
from __future__ import annotations

import asyncio
import html
import os
import secrets
import time
from urllib.parse import urlencode

from aiohttp import ClientSession, web

DISCORD_API = "https://discord.com/api/v10"
OAUTH_STATES: dict[str, float] = {}
META_KEY = "astrix_connected"


def _layout(title: str, body: str) -> str:
    safe_title = html.escape(title)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#10111b"><meta name="description" content="ASTRIX — a multiverse collection and exploration game for Discord.">
<title>{safe_title} · ASTRIX</title><style>
:root{{--bg:#10111b;--panel:#191b2b;--panel2:#202238;--ink:#f3f1ff;--muted:#a7a9c2;--violet:#9b7bff;--cyan:#55c8e8;--line:#343650}}
*{{box-sizing:border-box}}body{{margin:0;background:radial-gradient(ellipse at 75% 0%,#29234a 0,transparent 42%),var(--bg);color:var(--ink);font:16px/1.7 Inter,ui-sans-serif,system-ui,sans-serif}}
a{{color:var(--cyan);text-decoration:none}}a:hover{{text-decoration:underline}}.wrap{{width:min(1040px,calc(100% - 36px));margin:auto}}
header{{border-bottom:1px solid var(--line);background:#10111bdc;backdrop-filter:blur(14px)}}.nav{{height:76px;display:flex;align-items:center;justify-content:space-between;gap:20px}}
.brand{{font-weight:800;letter-spacing:.22em;color:var(--ink)}}.brand span{{color:var(--violet)}}nav{{display:flex;gap:22px;flex-wrap:wrap;font-size:14px}}
main{{padding:64px 0 90px}}.eyebrow{{color:var(--cyan);letter-spacing:.2em;text-transform:uppercase;font-size:12px;font-weight:700}}
h1{{font-size:clamp(38px,7vw,68px);line-height:1.08;letter-spacing:-.04em;margin:14px 0 20px}}h2{{font-size:22px;margin:34px 0 8px}}p,li{{color:#d1d1e2}}.lead{{font-size:19px;color:var(--muted);max-width:720px}}
.hero{{padding:42px;border:1px solid #454064;border-radius:24px;background:linear-gradient(135deg,#201d36e8,#171a2be8);box-shadow:0 24px 90px #0005}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px;margin-top:28px}}.tile{{padding:22px;border:1px solid var(--line);border-radius:16px;background:var(--panel)}}.tile h3{{margin:0 0 8px}}.tile p{{margin:0;color:var(--muted)}}
.actions{{display:flex;gap:12px;flex-wrap:wrap;margin-top:26px}}.btn{{display:inline-block;padding:11px 18px;border-radius:999px;background:var(--violet);color:#100e1b;font-weight:750}}.btn.secondary{{background:var(--panel2);color:var(--ink);border:1px solid var(--line)}}
article{{max-width:820px}}article h1{{font-size:clamp(34px,5vw,52px)}}article h2{{color:var(--ink);font-size:20px}}article p,article li{{color:#c5c6d8}}.notice{{border-left:3px solid var(--violet);padding:12px 18px;background:var(--panel);border-radius:0 12px 12px 0}}
footer{{border-top:1px solid var(--line);padding:24px 0 38px;color:var(--muted);font-size:13px}}.foot{{display:flex;justify-content:space-between;gap:18px;flex-wrap:wrap}}
@media(max-width:620px){{.nav{{height:auto;padding:18px 0;align-items:flex-start;flex-direction:column}}nav{{gap:14px}}main{{padding:34px 0 58px}}.hero{{padding:25px}}}}
</style></head><body><header><div class="wrap nav"><a class="brand" href="/">ASTRIX<span> ✦</span></a><nav><a href="/">Explore</a><a href="/terms">Terms</a><a href="/privacy">Privacy</a><a href="https://discord.gg/6rAhmgzhH" target="_blank" rel="noopener">Discord</a></nav></div></header>
<main class="wrap">{body}</main><footer><div class="wrap foot"><span>© 2026 ASTRIX · Multiverse Museum</span><span><a href="/terms">Terms of Service</a> · <a href="/privacy">Privacy Policy</a> · <a href="https://discord.gg/6rAhmgzhH">Community support</a></span></div></footer></body></html>"""


def _home(_request: web.Request) -> web.Response:
    body = """<section class="hero"><div class="eyebrow">A MULTIVERSE COLLECTION GAME</div>
<h1>Discover beyond<br>the known universe.</h1>
<p class="lead">ASTRIX is a Discord collection and exploration experience. Explore the archive, recover relics and armaments, build your team, and uncover new corners of the multiverse.</p>
<div class="actions"><a class="btn" href="https://discord.gg/6rAhmgzhH" target="_blank" rel="noopener">Enter the ASTRIX server ↗</a><a class="btn secondary" href="/privacy">How your data is handled</a></div></section>
<section class="grid"><div class="tile"><h3>Explore</h3><p>Discover characters, armaments, curios and worlds across five game universes.</p></div>
<div class="tile"><h3>Collect</h3><p>Recover items, expand your collection and curate your Multiverse Museum.</p></div>
<div class="tile"><h3>Build</h3><p>Develop teams, compare equipment and experiment with combinations.</p></div></section>"""
    return web.Response(text=_layout("Multiverse Museum", body), content_type="text/html")


def _terms(_request: web.Request) -> web.Response:
    body = """<article><div class="eyebrow">ASTRIX · LEGAL</div><h1>Terms of Service</h1>
<p class="lead">Effective date: December 19, 2026</p>
<p>These Terms govern your use of the ASTRIX Discord bot, its game features, community tools and this website (together, the “Service”). By using the Service, you agree to these Terms. If you do not agree, do not use the Service.</p>
<h2>1. Eligibility and Discord</h2><p>You must be permitted to use Discord and comply with Discord’s applicable terms and community guidelines. You are responsible for activity carried out through your Discord account. ASTRIX is an independent community project and is not affiliated with or endorsed by Discord or the game publishers whose titles may be referenced.</p>
<h2>2. Acceptable use</h2><p>Do not exploit bugs, interfere with the Service, attempt unauthorized access, automate abusive activity, harass other members, or use the Service in violation of applicable law or Discord rules. Do not attempt to access another user’s data or disrupt game systems.</p>
<h2>3. Virtual progress and content</h2><p>Game progress, currencies, collections, equipment and cosmetic unlocks are virtual features with no cash value. They are not real-world property, cannot be redeemed for money, and may not be sold or transferred unless a feature expressly permits it. We may rebalance, modify, reset or discontinue game features to maintain or improve the Service.</p>
<h2>4. Availability and changes</h2><p>The Service is provided on an evolving, best-effort basis. Features may be changed, interrupted or discontinued. We do not guarantee uninterrupted availability, error-free operation, or permanent preservation of virtual progress.</p>
<h2>5. Intellectual property</h2><p>ASTRIX names, original systems, text, artwork and branding created for the project remain with their respective rights holders. Third-party game names, characters and related marks belong to their respective owners and are referenced for identification and fan-community purposes. You must not misuse or redistribute content in a way that infringes another party’s rights.</p>
<h2>6. Suspension</h2><p>We may restrict or suspend access where we reasonably believe an account has violated these Terms, abused the Service, threatened security, or created harm for the community. Where practical, we will provide an explanation through the community support channel.</p>
<h2>7. Disclaimers and limitation</h2><p>To the extent permitted by law, the Service is provided “as is” and “as available”, without warranties that cannot legally be excluded. To the extent permitted by law, ASTRIX project operators are not liable for indirect or consequential loss arising from use of the Service. Nothing in these Terms excludes liability that cannot be excluded under applicable law.</p>
<h2>8. Changes to these Terms</h2><p>We may update these Terms as the Service changes. The effective date above will be revised when material changes are published. Continued use after an update means you accept the revised Terms.</p>
<h2>9. Contact</h2><p>For questions or support, contact the ASTRIX team through the <a href="https://discord.gg/6rAhmgzhH">official Discord server</a>.</p></article>"""
    return web.Response(text=_layout("Terms of Service", body), content_type="text/html")


def _privacy(_request: web.Request) -> web.Response:
    body = """<article><div class="eyebrow">ASTRIX · LEGAL</div><h1>Privacy Policy</h1>
<p class="lead">Effective date: December 19, 2026</p>
<p>This Policy explains what information ASTRIX processes, why it is used, and the choices available to you when you use the ASTRIX Discord bot and website.</p>
<h2>1. Information processed</h2><ul><li><b>Discord account identifiers:</b> Discord user IDs and, where needed to display or operate features, usernames and server context.</li><li><b>Game data:</b> progress, collections, currencies, equipment, achievements, preferences, language and other state needed to provide game features.</li><li><b>Interaction data:</b> commands, button or menu selections, and message content when needed to respond to a command or a message that invokes the bot.</li><li><b>Operational data:</b> limited diagnostic information needed to troubleshoot errors, protect the Service and maintain reliability.</li></ul>
<h2>2. How information is used</h2><p>Information is used to operate the bot, save and restore player progress, personalize language and interface settings, respond to interactions, prevent abuse, troubleshoot faults and improve game reliability. The website’s public pages do not require an account.</p>
<h2>3. Storage and service providers</h2><p>Depending on the deployment configuration, player data may be stored in Neon PostgreSQL, a Railway persistent volume, and a private GitHub repository used for recovery backups. Discord processes the interactions and account information required by the bot. These providers process information under their own terms and privacy policies.</p>
<h2>4. Optional AI features</h2><p>If an external AI provider is explicitly configured by the ASTRIX operator, the current message, a compact structured context frame, a matching verified ASTRIX answer and an offline draft may be sent to that provider to generate a response. Previous raw dialogue is not sent by default. It is only shared if the operator explicitly enables the dialogue-history setting. Depending on configuration, providers may include Groq, OpenRouter or Google Gemini. If no provider is configured, the offline assistant is used and no chat content is sent to an AI provider.</p>
<h2>5. Sharing</h2><p>ASTRIX does not sell personal information. Information is shared with the infrastructure and platform providers described above only as needed to operate, secure, back up or support the Service, or where disclosure is required by law. AI providers receive information only when the optional AI feature is configured and used.</p>
<h2>6. Retention and deletion requests</h2><p>Player records are retained while needed to provide the game and maintain recovery backups. Backup copies may persist for a limited period after a record is changed or deleted. To ask about or request deletion of your ASTRIX player data, contact the team through the <a href="https://discord.gg/6rAhmgzhH">official Discord server</a> and identify your Discord account. We may need to verify account ownership before acting.</p>
<h2>7. Security</h2><p>We use reasonable safeguards appropriate to a community project, including restricted access to private backups and keeping service credentials out of public source code. No online service can guarantee absolute security.</p>
<h2>8. Children</h2><p>ASTRIX is accessed through Discord. You must meet Discord’s minimum age requirements and any higher minimum age that applies in your location. ASTRIX does not knowingly ask users to submit sensitive personal information.</p>
<h2>9. Changes and contact</h2><p>This Policy may be updated as features and infrastructure change. The effective date above indicates the latest revision. For privacy questions or requests, contact the ASTRIX team through the <a href="https://discord.gg/6rAhmgzhH">official Discord server</a>.</p></article>"""
    return web.Response(text=_layout("Privacy Policy", body), content_type="text/html")


def _oauth_configured() -> bool:
    token = os.getenv("DISCORD_TOKEN") or os.getenv("BOT_TOKEN") or os.getenv("TOKEN")
    return all((os.getenv(key) or "").strip() for key in (
        "DISCORD_CLIENT_ID", "DISCORD_CLIENT_SECRET", "DISCORD_REDIRECT_URI",
    )) and bool(token.strip() if token else False)


async def _register_linked_role_metadata(app: web.Application) -> None:
    if not _oauth_configured():
        app["linked_roles_ready"] = False
        return
    client_id = os.environ["DISCORD_CLIENT_ID"].strip()
    token = (os.getenv("DISCORD_TOKEN") or os.getenv("BOT_TOKEN") or os.getenv("TOKEN") or "").strip()
    payload = [{
        "type": 7,
        "key": META_KEY,
        "name": "ASTRIX account connected",
        "description": "The user has securely connected their Discord account to ASTRIX.",
    }]
    try:
        async with ClientSession() as session:
            async with session.put(
                f"{DISCORD_API}/applications/{client_id}/role-connections/metadata",
                headers={"Authorization": f"Bot {token}"},
                json=payload,
                timeout=12,
            ) as response:
                app["linked_roles_ready"] = response.status in (200, 201, 204)
                if not app["linked_roles_ready"]:
                    print(f"[ASTRIX] Linked Role metadata registration returned HTTP {response.status}.")
    except Exception as exc:
        app["linked_roles_ready"] = False
        print(f"[ASTRIX] Linked Role metadata registration failed: {type(exc).__name__}.")


async def _verify_user(request: web.Request) -> web.Response:
    if not _oauth_configured():
        body = '<section class="hero"><div class="eyebrow">DISCORD LINKED ROLES</div><h1>Verification is being configured.</h1><p class="lead">ASTRIX account linking is not available yet. Please try again later.</p><a class="btn secondary" href="/">Return to ASTRIX</a></section>'
        return web.Response(text=_layout("Linked Roles", body), status=503, content_type="text/html")
    if not request.app.get("linked_roles_ready", False):
        await _register_linked_role_metadata(request.app)
        if not request.app.get("linked_roles_ready", False):
            return web.Response(text="ASTRIX Linked Roles metadata is not ready. Please contact the server team.", status=503)

    code = request.query.get("code")
    state = request.query.get("state")
    if not code:
        state = secrets.token_urlsafe(32)
        OAUTH_STATES[state] = time.time() + 600
        # Bound process-local state storage and discard expired entries.
        now = time.time()
        for old_state, expiry in list(OAUTH_STATES.items()):
            if expiry < now:
                OAUTH_STATES.pop(old_state, None)
        while len(OAUTH_STATES) > 1000:
            OAUTH_STATES.pop(next(iter(OAUTH_STATES)))
        params = {
            "client_id": os.environ["DISCORD_CLIENT_ID"].strip(),
            "redirect_uri": os.environ["DISCORD_REDIRECT_URI"].strip(),
            "response_type": "code",
            "scope": "identify role_connections.write",
            "state": state,
            "prompt": "consent",
        }
        raise web.HTTPFound("https://discord.com/oauth2/authorize?" + urlencode(params))

    expiry = OAUTH_STATES.pop(state or "", 0)
    if not expiry or expiry < time.time():
        return web.Response(text="This verification session expired. Return to Discord and try again.", status=400)
    token_data = {
        "client_id": os.environ["DISCORD_CLIENT_ID"].strip(),
        "client_secret": os.environ["DISCORD_CLIENT_SECRET"].strip(),
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": os.environ["DISCORD_REDIRECT_URI"].strip(),
    }
    try:
        async with ClientSession() as session:
            async with session.post(f"{DISCORD_API}/oauth2/token", data=token_data, timeout=12) as response:
                if response.status != 200:
                    return web.Response(text="Discord authorization could not be completed. Please retry.", status=400)
                token_json = await response.json()
            access_token = token_json.get("access_token")
            if not access_token:
                return web.Response(text="Discord did not return an access token.", status=400)
            async with session.get(
                f"{DISCORD_API}/users/@me",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=12,
            ) as response:
                if response.status != 200:
                    return web.Response(text="Could not read your Discord profile. Please retry.", status=400)
                user = await response.json()
            connection = {
                "platform_name": "ASTRIX",
                "platform_username": str(user.get("username", "Discord user"))[:100],
                "metadata": {META_KEY: "true"},
            }
            async with session.put(
                f"{DISCORD_API}/users/@me/applications/{os.environ['DISCORD_CLIENT_ID'].strip()}/role-connection",
                headers={"Authorization": f"Bearer {access_token}"},
                json=connection,
                timeout=12,
            ) as response:
                if response.status not in (200, 201, 204):
                    return web.Response(text="Your ASTRIX connection could not be saved. Please retry.", status=502)
    except Exception as exc:
        print(f"[ASTRIX] Linked Role verification failed: {type(exc).__name__}.")
        return web.Response(text="A temporary verification error occurred. Please retry.", status=502)

    body = '<section class="hero"><div class="eyebrow">DISCORD LINKED ROLES</div><h1>Connection complete.</h1><p class="lead">Your Discord account is now connected to ASTRIX. Return to Discord to refresh the Linked Role requirements.</p><a class="btn" href="https://discord.com/channels/@me">Return to Discord ↗</a></section>'
    return web.Response(text=_layout("Connection complete", body), content_type="text/html")


def register_routes(app: web.Application) -> None:
    app.router.add_get("/", _home)
    app.router.add_get("/terms", _terms)
    app.router.add_get("/privacy", _privacy)
    app.router.add_get("/verify-user", _verify_user)
    app.on_startup.append(_register_linked_role_metadata)
