# ASTRIX — Multiverse Museum Discord Game

ASTRIX là trò chơi Discord **Multiverse Museum**: khám phá archive, khai quật expedition, thu thập và phục hồi nhân vật/Armaments/Curios, trưng bày hiện vật, phát triển đội hình, quản lý tài nguyên và tham gia event.

`a museum` quản lý gallery Curios và Armaments đã phục hồi; nâng cấp Museum mở thêm pedestal, còn synergy phụ thuộc vào số game được trưng bày. Museum hiện tập trung vào sưu tập và triển lãm, không tạo passive Coin income.

Các lệnh `a hsr`, `a gi`, `a wuwa`, `a zzz`, `a ae` mở ảnh build nhân vật đã lưu riêng theo từng game. `a build` mở Build Archive có thể tìm kiếm trong kênh game được gán; `a build <character>` mở hướng dẫn nhân vật.

`a weapon <character>` mở trực tiếp phần Equipment của hồ sơ build và dùng pairing ASTRIX đã biên soạn khi có dữ liệu; với nhân vật chưa có pairing nội bộ, bot tạo liên kết đối chiếu build từ nhiều nguồn theo đúng game. `a recommend` chỉ đối chiếu các Armaments đang sở hữu với pairing nội bộ đã tuyển chọn. Các nguồn tra cứu hiện bao phủ 386 mục tên/dạng nhân vật trên 5 game.

Prefix: `a ` (hoặc `A `, hoặc @mention). Hầu hết lệnh cũng có dạng slash `/`.

## Official website and Discord Linked Roles

The ASTRIX web server also serves the public site and legal pages:

- `/` — ASTRIX landing page
- `/terms` — Terms of Service
- `/privacy` — Privacy Policy
- `/verify-user` — Discord Linked Roles OAuth verification entry point
- `/live` and `/health` — process liveness and bot readiness checks

To enable Linked Roles, configure these Railway Variables (never commit the secret):

- `DISCORD_CLIENT_ID` — ASTRIX Discord application ID
- `DISCORD_CLIENT_SECRET` — OAuth2 client secret from Discord Developer Portal
- `DISCORD_REDIRECT_URI` — exact public callback URL, ending in `/verify-user`
- `DISCORD_TOKEN` — existing bot token (or the supported `BOT_TOKEN` / `TOKEN` alias)

Add the exact same `DISCORD_REDIRECT_URI` in Discord Developer Portal → OAuth2 → Redirects. The service registers one boolean metadata field (`astrix_connected`) at startup and updates the user's Linked Role connection after OAuth consent. The metadata currently represents a successfully linked Discord account; it does not assert guild membership or a gameplay threshold. The OAuth state is short-lived and process-local, so keep the bot at one replica as required by the existing player-save concurrency model.

The legal pages describe the current documented storage and optional AI behavior. Review them whenever providers, retention practices or data collection change.

## Biến môi trường

| Biến | Bắt buộc | Ý nghĩa |
|---|---|---|
| `DISCORD_TOKEN` (hoặc `BOT_TOKEN`/`TOKEN`) | Có | Token bot |
| `OWNER_ID` | Nên có | ID Discord của chủ bot, dùng lệnh `a owner`, `a admin_*` |
| `DATABASE_URL` | Khuyến nghị | Neon PostgreSQL connection string; khi sẵn sàng, Neon là backend lưu dữ liệu bền vững chính |
| `ASTRIX_DATA_DIR` | Khuyến nghị trên Railway | Đường dẫn mount của Persistent Volume cho JSON recovery và SQLite |
| `ASTRIX_LEGACY_DATA_DIR` | Không | Đường dẫn volume cũ nếu cần di chuyển dữ liệu an toàn sang volume mới |
| `GITHUB_TOKEN_data` / `GITHUB_TOKEN` | Để backup save | Fine-grained token có quyền Contents: Read and write trên private save repository |
| `GITHUB_REPO_data` / `GITHUB_REPO` | Để backup save | Dạng `owner/repo`, ví dụ `chillchill1825-png/astrix-player-data` |
| `GITHUB_BRANCH` | Không | Mặc định `main` |
| `EVENT_CHANNEL_ID` | Không | Kênh nhận thông báo event tự động |
| `ASTRIX_AI_PROVIDER` | Không | Mặc định `free`: chỉ chọn provider miễn phí đã cấu hình; `gemini` chỉ chạy khi được chọn rõ ràng; `ollama`/ `openai` là endpoint tự host |
| `ASTRIX_GROQ_API_KEY` | Không | API key Groq Free Tier; không bật billing, quota vẫn có giới hạn |
| `ASTRIX_OPENROUTER_API_KEY` | Không | API key OpenRouter để dùng model có nhãn `:free` hoặc router `openrouter/free`; quota miễn phí có giới hạn |
| `ASTRIX_AI_MODEL` | Không | Model ID; mặc định Groq `openai/gpt-oss-20b`, OpenRouter `openrouter/free` |
| `ASTRIX_AI_BASE_URL` | Không | Endpoint OpenAI-compatible tự host |
| `ASTRIX_AI_API_KEY` | Không | API key nếu endpoint tự host yêu cầu xác thực |
| `ASTRIX_GEMINI_API_KEY` | Không | Chỉ dùng khi chọn rõ `ASTRIX_AI_PROVIDER=gemini`; không dùng trong chế độ zero-cost |
| `ASTRIX_AI_TIMEOUT` | Không | Timeout mỗi lượt AI, mặc định 18 giây |
| `ASTRIX_AI_MAX_CONCURRENCY` | Không | Số request AI đồng thời trên mỗi tiến trình, mặc định 8 (1–128) |
| `ASTRIX_AI_MAX_QUEUE` | Không | Số request chờ tối đa trên mỗi tiến trình, mặc định 64 |
| `ASTRIX_AI_QUEUE_TIMEOUT` | Không | Thời gian chờ tối đa trong hàng đợi, mặc định 3 giây |
| `ASTRIX_AI_CACHE_TTL` | Không | Thời gian cache câu trả lời trùng khớp ngữ cảnh, mặc định 300 giây |
| `ASTRIX_AI_CACHE_MAX_ENTRIES` | Không | Số câu trả lời cache tối đa trong mỗi tiến trình, mặc định 2.000 |
| `ASTRIX_AI_SHARE_DIALOGUE_HISTORY` | Không | Mặc định `false`: không gửi các lượt chat trước tới provider; chỉ bật `true` khi chủ bot chủ động chấp thuận chia sẻ lịch sử hội thoại riêng của người dùng |
| `PORT` | Không | Cổng web giữ bot sống (mặc định 10000, Dockerfile đặt 7860) |

**Không bao giờ commit token vào repo.** Chỉ đặt trong phần Variables/Secrets của nơi deploy.

### Multilingual conversational AI (optional)

The community mention assistant now has two layers:

- A reviewed offline intent/knowledge layer remains available and is always the fallback.
- An optional generative layer can answer general questions, handle natural follow-ups, explain/compare ideas, and reply in the language used in the latest message (English, Vietnamese, Japanese, Simplified Chinese, Korean, or Hindi). Conversation context is limited to the recent turns for that user in that channel.
- Provider requests reuse one HTTP connection pool, use a configurable bounded concurrency/queue, share identical in-flight generations, and cache successful answers only when the full prompt context matches. The cache, queue, cooldown and counters are **per process**; they do not become global across Railway replicas.

Zero-cost mode is the default (`ASTRIX_AI_PROVIDER=free`). If `ASTRIX_GROQ_API_KEY` is configured, ASTRIX uses Groq's OpenAI-compatible endpoint with `openai/gpt-oss-20b`; otherwise it can use OpenRouter with `openrouter/free` when `ASTRIX_OPENROUTER_API_KEY` is configured. These providers may require creating a free account and API key, and their free quotas/rate limits can change. ASTRIX never enables billing or falls back to a paid model automatically. If no free provider key is configured, or the provider is unavailable or out of quota, the reviewed offline multilingual assistant remains active. Gemini is opt-in only and is not selected by default.

For a self-hosted model, set `ASTRIX_AI_PROVIDER=ollama`, `ASTRIX_AI_BASE_URL` to an OpenAI-compatible endpoint (for Ollama, typically `http://host:11434/v1`), and `ASTRIX_AI_MODEL` to an installed model name. The endpoint must be reachable from the machine/container running ASTRIX; `127.0.0.1` inside Railway refers to the Railway container, not your home PC.

**Privacy:** when a provider is configured, the current message, compact structured context frame, any matching verified ASTRIX answer, and the current offline draft may be sent to that provider. Prior raw dialogue turns are **not sent by default**; the operator must explicitly set `ASTRIX_AI_SHARE_DIALOGUE_HISTORY=true` to opt in. Raw channel history and player save data are never sent. Successful responses may be kept in a bounded in-memory cache for the configured TTL; cache keys include the complete prompt context, and cache content is never written to the player save file. Google's Free Tier terms state that submitted content may be used to improve Google products; review each provider's data terms before enabling it for real users. No chat content is sent to an AI provider when no provider is configured.

**Capacity note:** these controls protect a single bot process from bursts and avoid repeated identical generations. They are not proof of one million AI generations/day and are not shared between replicas. That target requires a shared Redis-compatible cache/rate-limit store, a durable queue, Discord shard-aware workers, provider quota capacity, and a staged load test. Gemini Free Tier quotas remain provider-enforced.

### Railway quick setup

1. Open the Railway project and select the service that runs ASTRIX.
2. Open **Variables** and add `DISCORD_TOKEN` with your bot token as its value.
3. Apply the pending changes / redeploy the service.
4. In the deployment logs, look for `[ASTRIX] Discord token loaded from DISCORD_TOKEN.`

The application checks `DISCORD_TOKEN`, `BOT_TOKEN`, then `TOKEN`. Variable names are case-sensitive. A token stored in a different Railway service, a different environment, or only in a local `.env` file is not available to this process. The bot never prints the token value.

## Cấu trúc

```
bot.py            # khởi động bot, Help Center Museum, panel owner, xử lý lỗi
museum/
  cog.py          # lệnh game chính, admin_*
  extra_cog.py    # team, cooldowns, stats
  views.py        # các menu/nút (embed tương tác)
  phone_mode.py    # Phone Mode: giao diện gọn, phân trang cho điện thoại
  catalog.py      # danh sách nhân vật/vũ khí/relic và quét ảnh
  config.py       # tỉ lệ gacha, pity, giá shop, thành tựu
  pity.py         # logic pity (thuần Python, có test)
  community_ai.py # lớp sinh hội thoại đa ngôn ngữ tùy chọn, fallback offline
  storage.py      # đọc/ghi save, backup lên GitHub
tests/            # python -m unittest discover -s tests (bao gồm test ngôn ngữ/AI offline)
hsr/ gi/ wuwa/ zzz/ ae/   # ảnh build nhân vật, dùng bởi a hsr / a gi / a wuwa / a zzz / a ae
images/<game>/character|lightcone/   # artwork nhân vật và Armaments của Museum
```

## Thêm nhân vật / ảnh

- Ảnh build nhân vật: thả vào `hsr/`, `gi/`, `wuwa/`, `zzz/`, `ae/` (png/webp/jpg), tên file là tên tra cứu.
- Artwork Museum: nhân vật vào `images/<game>/character/`, vũ khí vào
  `images/<game>/lightcone/` (hoặc `weapon`, `wengine`, `armaments`).
  Dùng `_` hoặc `-` giữa các từ (`hu_tao.png` → "Hu Tao").
- Sau khi upload cần **deploy lại** bot (ảnh nằm trong image Docker).

## Gacha

Tỉ lệ và pity nằm trong `museum/config.py` (`PULL_CONFIG`). Pity là *hard pity* theo
từng hạng, đếm riêng: Epic 10 • Legendary 50 • Mythic 100. Trúng một hạng sẽ reset
các bộ đếm mà hạng đó thỏa mãn (Mythic reset cả ba).

Tỉ lệ Coins: Common 55 • Rare 28 • Epic 12 • Legendary 4 • Mythic 1 (%).
Tỉ lệ Shards (tách riêng, giữ nguyên): 42 • 27 • 17.5 • 9.8 • 3.7 (%).
Giá pull: Coins 500 / 4.500 / 21.000, Shards 6 / 54 / 260 (x1 / x10 / x50). Mặc định là Coins; ví dụ `a pull 50 shards` hoặc `a pull 50 coins`.

**Soft pity Mythic** (`soft_pity` trong config): pull 80 = 3%, mỗi pull sau
+3 điểm % (pull 99 = 60%), pull 100 chắc chắn Mythic.
Chỉnh `start`/`step` trong `PULL_CONFIG` để cân lại; đặt `soft_pity` rỗng để tắt.

## Lưu dữ liệu

ASTRIX dùng các lớp lưu trữ độc lập để tránh phụ thuộc vào một bản sao duy nhất:

1. **Neon PostgreSQL** — backend dữ liệu bền vững chính khi `DATABASE_URL` được cấu hình và PostgreSQL khởi tạo thành công.
2. **JSON trên Railway Persistent Volume** — bản recovery cục bộ; đặt `ASTRIX_DATA_DIR` đúng với mount path của Volume.
3. **Private GitHub backup** — bản sao khôi phục độc lập; cần `GITHUB_TOKEN_data` + `GITHUB_REPO_data` (hoặc các tên tương thích cũ `GITHUB_TOKEN` + `GITHUB_REPO`). Repository phải ở chế độ private.

- Nếu Neon chưa sẵn sàng, ASTRIX giữ JSON làm backend hoạt động; không tự xóa hoặc thay thế dữ liệu đang dùng.
- Khi phát hiện bản sao khác nhau, quá trình chuyển đổi sẽ lưu trữ các snapshot xung đột trước khi đổi dữ liệu chuẩn. Nếu không xác minh được nguồn, quá trình migration sẽ dừng an toàn.
- Mỗi lần ghi JSON được merge theo từng người chơi và ghi nguyên tử; Neon dùng transaction lock để tránh ghi đè giữa các tiến trình.
- Không commit `DATABASE_URL`, token hoặc file save. Chỉ đặt secrets trong Railway Variables.

**Owner diagnostics:** dùng `a admin_health` để xem trạng thái Gateway, Neon, local recovery và lần backup được xác minh trong tiến trình hiện tại (các bộ đếm này khởi tạo lại sau mỗi lần restart); dùng `a admin_maintenance` để chạy kiểm tra bảo trì chỉ đọc. Hai lệnh này chỉ dành cho Owner.

## Chạy 2 bản cùng lúc = trả lời bị lặp

Nếu mọi lệnh được trả lời 2 lần, rất có thể có 2 bản bot chạy chung một token
(ví dụ bản cũ ở Render/Hugging Face + bản mới ở Railway). Chủ bot gõ `a admin_instance`:
nếu thấy 2 `Instance` id khác nhau thì tắt bản không dùng (hoặc Reset Token).

**Chưa scale nhiều replica cho cùng một bot token:** khóa người chơi hiện hoạt động trong từng tiến trình, không phải distributed lock. PostgreSQL có transaction lock và merge các record khác nhau, nhưng hai replica cùng sửa một người chơi có thể tạo last-write-wins ở những trường trùng nhau. Chỉ chạy một replica cho đến khi có cơ chế khóa/optimistic concurrency dùng chung.

## Lệnh owner

`a owner` (qua DM) mở panel đầy đủ: `admin_give/take/set/info/ach/resetcd/backup/skip/event/reset/unlock_all/instance`.

## Test

```
python -m unittest discover -s tests -v
```


## Gameplay quick reference

- Pulls default to Coins: `a pull 10`; choose currency explicitly with `a pull 50 shards` or `a pull 50 coins`. `a summon` is an alias.
- Pull results are ordered from highest rarity to lowest (Mythic → Common).
- Shortcuts: `a exc` (dig), `a collect` (claim), `a m` (museum), `a store` (shop), `a dex` (index), `a ev` (event), `a open` (crack).
- Toggle owned passes with `a shop toggle <item_id>`, for example `a shop toggle auto_upgrade`. This applies to all toggleable passes.
- After claiming an expedition, the crew has a **12-hour recovery period** before the next `a dig`. Check `a cd` for remaining time.


## ASTRIX command guide

- Run `a guide` or `/guide` for the in-bot quick-start.
- Use `a team equip <character> | <armament>` and `a team unequip <character>` for equipment.
- The Museum exhibits Curios and Armaments; Characters are browsed in Index and managed in Team.


## Phone Mode

Dùng `a phone` để mở bảng điều khiển Phone Mode, `a phone on` để bật hoặc `a phone off` để tắt. Phone Mode ưu tiên nội dung ngắn, phân trang và nút điều hướng trái/phải để giảm thao tác cuộn trên điện thoại. Tuỳ chọn được lưu riêng theo tài khoản.
