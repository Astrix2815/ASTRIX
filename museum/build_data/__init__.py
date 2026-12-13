"""Per-game Build Archive routing metadata."""
from .hsr import GAME_CODE as HSR_CODE, CHANNEL_ID as HSR_CHANNEL_ID
from .zzz import GAME_CODE as ZZZ_CODE, CHANNEL_ID as ZZZ_CHANNEL_ID
from .genshin import GAME_CODE as GI_CODE, CHANNEL_ID as GI_CHANNEL_ID
from .endfield import GAME_CODE as AE_CODE, CHANNEL_ID as AE_CHANNEL_ID
from .wuwa import GAME_CODE as WUWA_CODE, CHANNEL_ID as WUWA_CHANNEL_ID

GAME_CHANNELS = {
    HSR_CODE: HSR_CHANNEL_ID,
    ZZZ_CODE: ZZZ_CHANNEL_ID,
    GI_CODE: GI_CHANNEL_ID,
    AE_CODE: AE_CHANNEL_ID,
    WUWA_CODE: WUWA_CHANNEL_ID,
}
BUILD_CHANNELS = {channel_id: game_code for game_code, channel_id in GAME_CHANNELS.items()}
