# ASTRIX — Multiverse Museum Discord Game

ASTRIX là trò chơi Discord **Multiverse Museum**: khám phá archive, khai quật expedition, thu thập và phục hồi nhân vật/Armaments/Curios, trưng bày hiện vật, phát triển đội hình, quản lý tài nguyên và tham gia event.

Các lệnh `a hsr`, `a gi`, `a wuwa`, `a zzz`, `a ae` mở ảnh build nhân vật đã lưu riêng theo từng game. `a build` là lệnh tra cứu tổng hợp dư thừa nên đã được bỏ; các dữ liệu và ảnh gốc vẫn được giữ nguyên.

`a weapon <character>` dùng pairing ASTRIX đã biên soạn khi có dữ liệu; với nhân vật chưa có pairing nội bộ, bot tạo liên kết đối chiếu build từ nhiều nguồn theo đúng game. `a recommend` chỉ đối chiếu các Armaments đang sở hữu với pairing nội bộ đã tuyển chọn. Các nguồn tra cứu hiện bao phủ 386 mục tên/dạng nhân vật trên 5 game.

Prefix: `a ` (hoặc `A `, hoặc @mention). Hầu hết lệnh cũng có dạng slash `/`.

## Biến môi trường

| Biến | Bắt buộc | Ý nghĩa |
|---|---|---|
| `DISCORD_TOKEN` (hoặc `BOT_TOKEN`/`TOKEN`) | Có | Token bot |
| `OWNER_ID` | Nên có | ID Discord của chủ bot, dùng lệnh `a owner`, `a admin_*` |
| `GITHUB_TOKEN_data` | Để backup save | Fine-grained token có quyền Contents: Read and write trên private save repository |
| `GITHUB_REPO_data` | Để backup save | Dạng `owner/repo`, ví dụ `chillchill1825-png/astrix-player-data` |
| `GITHUB_BRANCH` | Không | Mặc định `main` |
| `EVENT_CHANNEL_ID` | Không | Kênh nhận thông báo event tự động |
| `PORT` | Không | Cổng web giữ bot sống (mặc định 10000, Dockerfile đặt 7860) |

**Không bao giờ commit token vào repo.** Chỉ đặt trong phần Variables/Secrets của nơi deploy.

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
  accessibility.py # Phone Mode: giao diện gọn, phân trang cho điện thoại
  catalog.py      # danh sách nhân vật/vũ khí/relic và quét ảnh
  config.py       # tỉ lệ gacha, pity, giá shop, thành tựu
  pity.py         # logic pity (thuần Python, có test)
  storage.py      # đọc/ghi save, backup lên GitHub
tests/            # python -m unittest discover -s tests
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

- Save: `museum_saves.json` (có bản `.bak`), ghi nguyên tử rồi đẩy backup lên GitHub.
- Khi lưu, bot **gộp theo từng người chơi** với bản mới nhất trên đĩa, nên lệnh của
  người này không ghi đè thay đổi của người khác.
- Khi khởi động, bot kéo save mới nhất từ GitHub (nếu có `GITHUB_TOKEN_data` + `GITHUB_REPO_data` (tên cũ vẫn được hỗ trợ)).
- Nên để repo ở chế độ **private** vì file save chứa ID người chơi.

## Chạy 2 bản cùng lúc = trả lời bị lặp

Nếu mọi lệnh được trả lời 2 lần, rất có thể có 2 bản bot chạy chung một token
(ví dụ bản cũ ở Render/Hugging Face + bản mới ở Railway). Chủ bot gõ `a admin_instance`:
nếu thấy 2 `Instance` id khác nhau thì tắt bản không dùng (hoặc Reset Token).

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
