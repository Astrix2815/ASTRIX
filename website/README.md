# ASTRIX Official Website

Independent Node.js website for ASTRIX. It can be deployed on Railway, Render, or any Node 20+ host without changing the Discord bot runtime.

## Local run

```sh
cd website
npm start
``

Health check: `GET /health`\n\nThe website sets a restrictive Content Security Policy, HTTPS-only HSTS when the host forwards HTTPS, anti-framing and MIME-sniffing protections, a strict referrer policy, and a restrictive browser Permissions Policy. OAuth/session cookies use the `__Host-` prefix with `Secure`, `HttpOnly`, and `SameSite=Lax`. Public crawlable pages are listed in `/sitemap.xml`; `/robots.txt` excludes API and authentication routes.

## Hosting

- Railway: create a separate service from this repository, set root directory to `/website`, start command `npm start`, healthcheck `/health`.
- Render: create a Web Service from this repository, root directory `website`, runtime Node, build command `npm install` (no dependencies required), start command `npm start`, health check path `/health`.
- No database is required for the public pages or the initial OAuth/Linked Roles flow. The encrypted, secure, HTTP-only cookie holds the short-lived Discord session. Add durable storage only when account history or player dashboard features are introduced.

## Environment variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `PORT` | Host-provided | HTTP port |
| `DISCORD_CLIENT_ID` | Yes for login | Discord application/client ID |
| `DISCORD_CLIENT_SECRET` | Yes for login | OAuth2 client secret |
| `DISCORD_REDIRECT_URI` | Yes for login | Exact callback URL: `https://YOUR-HOST/auth/discord/callback` |
| `SESSION_SECRET` | Yes for login | Random secret, at least 32 bytes |
| `DISCORD_APPLICATION_ID` | Yes for Linked Roles | Discord application ID |
| `DISCORD_BOT_TOKEN` | Yes for metadata registration | Bot token; server-side only |
| `DISCORD_SETUP_TOKEN` | Optional | Protects one-time metadata registration endpoint |

Never expose secrets in frontend code, commit them, or paste them into public issues.

## Discord setup

1. In Discord Developer Portal > OAuth2, add the exact redirect URI above.
2. Set the environment variables in the hosting dashboard.
3. On startup, the website registers the `ASTRIX Account` Boolean Equal metadata field (`astrix_account`, type `7`) with Discord using the bot token. Check Railway runtime logs for `[linked-roles] metadata registered`; the protected `POST /api/discord/register-metadata` endpoint is also available when `DISCORD_SETUP_TOKEN` is configured.
4. Set the Discord Linked Roles Verification URL to `https://YOUR-HOST/discord/linked-roles`. This is the only Linked Roles URL that needs to be entered in General Information.
5. In Server Settings → Roles, create a new role with no members, open Links, add the `ASTRIX Account` requirement, and choose `is true`.

The initial metadata key confirms that a user has connected their Discord account to the ASTRIX website. It does not claim that the person owns game progress or is a member of a particular server. Future integration with verified game records can add genuine progression metadata.

## Routes

- `/`, `/terms`, `/privacy`, `/contact`\n\n## Contact and support\n\n- Email: astrixhelp1789@gmail.com\n- Facebook: https://www.facebook.com/silver.763896\n\nThese are the public support channels linked from the website footer and legal pages.
- `/auth/discord`, `/auth/discord/callback`, `/auth/logout`, `/api/me`
- `/discord/linked-roles`, `/api/discord/role-connection`
- `/api/discord/register-metadata` (setup-token protected)
- `/health`

## Portability

The app uses Node built-ins only and standard environment variables. It does not depend on Railway-specific APIs or filesystem persistence. Move the same repository and environment variables to Render at any time; update the OAuth redirect URI in Discord and the host environment after changing domains.
