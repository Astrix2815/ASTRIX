# ASTRIX Official Website

Independent Node.js website for ASTRIX. It can be deployed on Railway, Render, or any Node 20+ host without changing the Discord bot runtime.

## Local run

```sh
cd website
npm start
```

Health check: `GET /health`

The website sets a Content Security Policy and security response headers, including anti-framing and MIME-sniffing protections, a strict referrer policy, and a restrictive browser Permissions Policy. HSTS is emitted when the hosting proxy forwards an HTTPS request. OAuth/session cookies use the `__Host-` prefix with `Secure`, `HttpOnly`, `Path=/`, and `SameSite=Lax`. Public pages are listed in `/sitemap.xml`; `/robots.txt` excludes API and authentication routes from crawling. Static text assets are gzip-compressed when supported by the browser, served with ETags for conditional requests, and cached with a short revalidation window. The web manifest is served with its registered JSON MIME type.

## Hosting

- **Public website:** GitHub Pages publishes the static landing page, guide, contact page, terms and privacy pages from `website/public`. The project URL is `https://astrix2815.github.io/ASTRIX/`.
- **Discord OAuth / Linked Roles backend:** the small Node service remains on Railway at `https://astrix-website-production.up.railway.app` because GitHub Pages cannot run server-side OAuth, hold client secrets, or process Discord callbacks. The static site's Connect Discord buttons redirect to that backend; the backend only accepts the exact approved GitHub Pages return URL.
- The GitHub Pages workflow builds the site without adding a third-party hosting dependency. Do not remove the Railway auth service until OAuth and Linked Roles have been migrated and verified on a replacement backend (for example a Cloudflare Worker).
- No database is required for the public pages or initial OAuth/Linked Roles flow. The encrypted, secure, HTTP-only cookie holds the short-lived Discord session. Add durable storage only when account history or player dashboard features are introduced.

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

## Public routes

- `/` — landing page
- `/guide` — Explorer's Guide
- `/contact` — support contacts
- `/terms` and `/privacy` — legal page aliases
- `/health` — health check
- `/robots.txt` and `/sitemap.xml` — crawler discovery

## Authentication and Linked Roles routes

- `/auth/discord` — Discord OAuth entry point
- `/auth/discord/callback` — registered OAuth callback
- `/auth/logout` — clear the website session
- `/api/me` — current website-session status
- `/discord/linked-roles` — Discord Linked Roles verification entry
- `/api/discord/role-connection` — Linked Roles metadata endpoint
- `/api/discord/register-metadata` — setup-token-protected metadata registration

## Contact and support

- Email: astrixhelp1789@gmail.com
- Facebook: https://www.facebook.com/silver.763896

These are the public support channels linked from the website footer and legal pages.

## Portability

The app uses Node built-ins only and standard environment variables. It does not depend on Railway-specific APIs or filesystem persistence. Move the same repository and environment variables to Render at any time; update the OAuth redirect URI in Discord and the host environment after changing domains.
