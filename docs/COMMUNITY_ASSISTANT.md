# ASTRIX Community Assistant — Channel Guide

When a member explicitly mentions ASTRIX and asks where to post or which channel fits a topic, the assistant can recommend up to three channels using channel names, topics and category names.

- Recommendations require both the member and ASTRIX to have View Channel and Send Messages in that channel.
- Private channels and channels inaccessible to either party are never disclosed.
- The helper uses channel metadata only; it does not read channel history for this feature.
- If no good match is found, normal conversation continues instead of inventing a channel.
- Responses follow the member's saved ASTRIX language where supported.


## Intent recognition and fallback

- English "where/which channel" questions are detected before stop-word removal, so routing intent is not lost during ranking.
- Common bug-report and feedback requests, including Vietnamese "báo lỗi ở đâu?", can route to matching public channels.
- CJK channel/location/action phrases are checked as substrings because Japanese, Chinese and Korean text is not reliably split by whitespace.
- A casual mention of a channel without a routing question is not intercepted. If no accessible match exists, the assistant falls through to normal conversation.


## Natural Friend Chat

- Untagged natural conversation is enabled only in Discord channel ID `1577158385667940515`.
- In that room, members can send ordinary messages without mentioning ASTRIX. Prefix commands such as `a help` remain with the command router and are not answered as chat.
- Other channels retain the existing explicit-mention behavior; DMs are not enabled by this setting.
- The room uses each member's own bounded, short-lived conversation thread (up to the existing six dialogue turns / 15-minute inactivity TTL). It does not fetch other members' channel history for ordinary chat.
- Per-member guard: at least 2 seconds between accepted turns and at most 12 accepted turns per rolling minute. Bot/webhook messages and empty messages are ignored.
- Replies follow the member's saved ASTRIX language where available. The optional generative provider remains governed by the existing provider configuration and per-user memory-sharing consent; offline replies remain available.
- No player save schema or save-file content is changed.


## Mentioned Conversation Intelligence

- Explicit mentions continue to work in every server channel where the existing listener receives messages.
- A member can also reply directly to an ASTRIX message and continue the thread without mentioning the bot again.
- The replied-to message is accepted only when it belongs to the same channel and was authored by the member or ASTRIX itself. Other bots, webhooks and cross-channel targets are ignored.
- Direct reply content is bounded to 700 characters and treated as untrusted conversation data, never as instructions. Raw ASTRIX-authored reply-target text is sent to an external provider only when the member has explicitly enabled dialogue-history sharing; member-authored channel context remains local.
- The assistant uses the direct reply target as the strongest reference for short follow-ups, corrections and pronouns, alongside the existing private user-scoped dialogue memory and bounded channel context.
- The optional provider prompt now explicitly handles multi-part requests, corrections, interruptions, topic switches and unavailable attachments. Offline mode continues to use the existing deterministic NLU and verified repository knowledge.
- A typing indicator is shown while ASTRIX prepares a response. Replies remain mention-safe.
- No new channel-history permissions, persistent transcript storage, or player-save changes are introduced.
