"""Authenticated Pocket Worlds adapter for the canonical ASTRIX Python Arcade engine.

Browser requests never supply a Discord identity, score, reward, answer key or
checkpoint. The Pocket Worlds Neon Function resolves the linked Discord ID and
forwards it over the private server-to-server bridge.
"""
from __future__ import annotations

import asyncio
import hmac
import json
import os
import re
from types import SimpleNamespace
from typing import Any

from aiohttp import web
import discord

from museum.arcade_discord import ArcadeAnswerModal, ArcadeSessionView, CipherKeyModal
from museum.health import bot_is_ready


_USER_ID_RE = re.compile(r"^\d{1,24}$")
_MAX_REQUEST_BYTES = 64 * 1024
_WEB_LOCKS: dict[int, asyncio.Lock] = {}
_PENDING_MODALS: dict[tuple[int, str], Any] = {}


class _FakeMessage:
    async def edit(self, **_kwargs):
        return self


class _FakeFollowup:
    def __init__(self, owner):
        self.owner = owner

    async def send(self, content=None, **kwargs):
        self.owner.notices.append({
            "content": str(content) if content is not None else "",
            "ephemeral": bool(kwargs.get("ephemeral", False)),
        })
        return self.owner.message


class _FakeResponse:
    def __init__(self, owner):
        self.owner = owner
        self._done = False

    def is_done(self):
        return self._done

    async def defer(self, **_kwargs):
        self._done = True

    async def send_message(self, content=None, **kwargs):
        self._done = True
        self.owner.notices.append({
            "content": str(content) if content is not None else "",
            "ephemeral": bool(kwargs.get("ephemeral", False)),
        })
        return self.owner.message

    async def send_modal(self, modal):
        self._done = True
        self.owner.pending_modal = modal
        return None

    async def edit_message(self, **kwargs):
        self._done = True
        self.owner.last_edit = kwargs
        return self.owner.message


class _FakeInteraction:
    """Small interaction surface used only to invoke existing validated View callbacks."""

    def __init__(self, owner_id: int, data=None):
        self.user = SimpleNamespace(id=int(owner_id))
        self.guild_id = None
        self.data = data or {}
        self.response = _FakeResponse(self)
        self.followup = _FakeFollowup(self)
        self.message = _FakeMessage()
        self.pending_modal = None
        self.notices: list[dict[str, Any]] = []
        self.last_edit: dict[str, Any] = {}

    async def edit_original_response(self, **kwargs):
        self.last_edit = kwargs
        return self.message

    async def original_response(self):
        return self.message

    async def delete_original_response(self):
        return None


def _json(payload, status=200):
    return web.json_response(payload, status=status, headers={"Cache-Control": "no-store"})


def _auth_user_id(request):
    configured = (os.getenv("POCKET_WORLDS_BRIDGE_TOKEN") or "").strip()
    supplied = request.headers.get("Authorization", "")
    expected = "Bearer " + configured if configured else ""
    if len(configured) < 32 or not hmac.compare_digest(supplied, expected):
        return None, _json({"error": "unauthorized", "code": "UNAUTHORIZED"}, 401)
    discord_user_id = (request.headers.get("X-ASTRIX-Discord-User") or "").strip()
    if not _USER_ID_RE.fullmatch(discord_user_id):
        return None, _json({"error": "invalid_account", "code": "INVALID_ACCOUNT"}, 400)
    return int(discord_user_id), None


async def _read_json(request):
    if request.content_length is not None and request.content_length > _MAX_REQUEST_BYTES:
        raise web.HTTPRequestEntityTooLarge(max_size=_MAX_REQUEST_BYTES, actual_size=request.content_length)
    raw = await request.read()
    if len(raw) > _MAX_REQUEST_BYTES:
        raise web.HTTPRequestEntityTooLarge(max_size=_MAX_REQUEST_BYTES, actual_size=len(raw))
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError, UnicodeDecodeError):
        raise web.HTTPBadRequest(text="invalid_json")
    if not isinstance(value, dict):
        raise web.HTTPBadRequest(text="invalid_body")
    return value


def _lock_for(owner_id):
    lock = _WEB_LOCKS.get(int(owner_id))
    if lock is None:
        lock = asyncio.Lock()
        _WEB_LOCKS[int(owner_id)] = lock
    return lock


def _control_payload(view):
    controls = []
    for index, item in enumerate(view.children):
        custom_id = getattr(item, "custom_id", None)
        if not custom_id:
            custom_id = "astrix-web:" + str(view.run_id) + ":" + str(index)
            item.custom_id = custom_id
        if isinstance(item, discord.ui.Select):
            controls.append({
                "id": custom_id,
                "type": "select",
                "placeholder": str(item.placeholder or "Choose"),
                "disabled": bool(item.disabled),
                "minValues": int(item.min_values),
                "maxValues": int(item.max_values),
                "options": [{
                    "label": str(option.label),
                    "value": str(option.value),
                    "description": str(option.description) if option.description else None,
                    "default": bool(option.default),
                } for option in item.options],
            })
        elif isinstance(item, discord.ui.Button):
            controls.append({
                "id": custom_id,
                "type": "button",
                "label": str(item.label or "Continue"),
                "style": int(item.style.value),
                "disabled": bool(item.disabled),
            })
    return controls


def _modal_payload(modal):
    if isinstance(modal, ArcadeAnswerModal):
        return {
            "type": "answer",
            "title": str(modal.title),
            "runId": modal.run_id,
            "encounterIndex": modal.encounter_index,
            "fields": [{"id": "answer", "label": "Your answer", "required": True, "maxLength": 200}],
        }
    if isinstance(modal, CipherKeyModal):
        fields = [{"id": "key", "label": "Candidate key", "required": True, "maxLength": 16}]
        if modal.route_count is not None:
            fields.append({"id": "routeCount", "label": "Candidate rail count", "required": True, "maxLength": 1})
        return {
            "type": "cipher-key",
            "title": str(modal.title),
            "runId": modal.run_id,
            "encounterIndex": modal.encounter_index,
            "fields": fields,
        }
    return None


def _view_payload(view, interaction=None):
    if view.finished:
        summary = view.session.summary()
        result = {
            "runId": view.run_id,
            "game": view.record_key,
            "difficulty": view.session.difficulty,
            "finished": True,
            "state": "completed" if summary.get("finished") else "abandoned",
            "summary": summary,
            "rewardEligible": bool(view.reward_eligible),
        }
        if interaction is not None:
            finished_embed = getattr(interaction.last_edit.get("embed"), "to_dict", None)
            if callable(finished_embed):
                payload = finished_embed()
                result["resultTitle"] = str(payload.get("title") or "Challenge complete")[:180]
                result["resultText"] = str(payload.get("description") or "")[:12000]
    else:
        embed = view._embed()
        done, total = view.session.progress
        current = view.session.current
        result = {
            "runId": view.run_id,
            "game": view.record_key,
            "difficulty": view.session.difficulty,
            "finished": False,
            "progress": {"completed": done, "total": total, "index": view.session.current_index},
            "title": str(embed.title or ""),
            "description": str(embed.description or (current.prompt if current else "")),
            "controls": _control_payload(view),
            "rewardEligible": bool(view.reward_eligible),
            "phoneMode": bool(view.phone_mode),
        }
    if interaction is not None:
        result["notices"] = list(interaction.notices[-6:])
        modal = _modal_payload(interaction.pending_modal)
        if modal is not None:
            result["modal"] = modal
    return result


async def _get_cog_and_view(bot, owner_id):
    cog = bot.get_cog("AstralActivities")
    if cog is None or cog._game() is None:
        return None, None, _json({"error": "arcade_unavailable", "code": "ARCADE_UNAVAILABLE"}, 503)
    active = cog._active_arcade_view(owner_id)
    if active is not None:
        return cog, active, None

    game = cog._game()
    async with game._user_lock(owner_id):
        import asyncio
        data = await asyncio.to_thread(game._load_saves)
        player = game._get_player(str(owner_id), data)
        checkpoint = player.get("astral_arcade_active_session")
        from museum.activities import (
            ARCADE_RESUME_PROCESS_ID,
            _arcade_checkpoint_can_resume,
            _arcade_checkpoint_is_live,
            _claim_arcade_resume,
        )
        if not _arcade_checkpoint_is_live(checkpoint):
            return cog, None, _json({"error": "no_active_session", "code": "NO_ACTIVE_SESSION"}, 404)
        if not _arcade_checkpoint_can_resume(checkpoint, ARCADE_RESUME_PROCESS_ID):
            return cog, None, _json({"error": "session_is_already_open", "code": "SESSION_ALREADY_OPEN"}, 409)
        if not _claim_arcade_resume(checkpoint, ARCADE_RESUME_PROCESS_ID):
            return cog, None, _json({"error": "session_is_already_open", "code": "SESSION_ALREADY_OPEN"}, 409)
        await game._save_data(data)
    try:
        view = ArcadeSessionView.from_checkpoint(cog, checkpoint)
        cog.register_arcade_view(view)
        return cog, view, None
    except Exception as exc:
        print("[Pocket Worlds Arcade] checkpoint restore failed: " + type(exc).__name__, flush=True)
        return cog, None, _json({"error": "session_restore_failed", "code": "SESSION_RESTORE_FAILED"}, 409)


async def create_arcade_session(request, bot):
    owner_id, error = _auth_user_id(request)
    if error:
        return error
    try:
        body = await _read_json(request)
    except web.HTTPException as exc:
        return _json({"error": str(exc.text or "invalid_request"), "code": "INVALID_REQUEST"}, exc.status)

    key = str(body.get("game") or "")
    if key not in {"memory", "cipher", "expedition", "raid"}:
        return _json({"error": "Choose a valid ASTRIX Arcade game.", "code": "INVALID_GAME"}, 400)
    difficulty = str(body.get("difficulty") or "adept").lower()
    difficulty = {"easy": "initiate", "medium": "adept", "hard": "expert"}.get(difficulty, difficulty)
    if difficulty not in {"initiate", "adept", "expert", "master", "nightmare", "impossible"}:
        return _json({"error": "Choose a valid Arcade difficulty.", "code": "INVALID_DIFFICULTY"}, 400)

    cog = bot.get_cog("AstralActivities")
    if cog is None or cog._game() is None:
        return _json({"error": "ASTRIX Arcade is not ready.", "code": "ARCADE_UNAVAILABLE"}, 503)

    async with _lock_for(owner_id):
        try:
            existing_cog, existing_view, existing_error = await _get_cog_and_view(bot, owner_id)
            if existing_view is not None:
                return _json({"error": "Finish or resume your current Arcade run before starting another.", "code": "ACTIVE_SESSION", "session": _view_payload(existing_view)}, 409)
            # No checkpoint is required for a new session; only a 404 is an expected empty state.
            if existing_error is not None and existing_error.status not in {404}:
                return existing_error

            import asyncio
            from museum.activities import _difficulty_reward, _reward_eligible
            from museum.arcade_discord import ArcadeSessionView
            from museum.phone_mode import is_phone_mode

            language = await cog._language(owner_id)
            _, player = await cog._load_player(owner_id)
            record = await cog._record(owner_id, None)
            reward_eligible = _reward_eligible(record, key)
            reward = _difficulty_reward(key, difficulty)
            game_id = {"memory": "paradox", "expedition": "fracture"}.get(key, key)
            session = await cog._build_unique_arcade_session(
                owner_id, game_id, difficulty, language, key,
                is_phone_mode(player), reward_eligible,
            )
            view = ArcadeSessionView(
                cog, owner_id, language, key, session,
                reward=reward, reward_eligible=reward_eligible,
                phone_mode=is_phone_mode(player),
            )
            if not await view._persist_checkpoint():
                await cog.record_activity_error(owner_id, key)
                return _json({"error": "Arcade session checkpoint could not be saved.", "code": "CHECKPOINT_FAILED"}, 503)
            cog.register_arcade_view(view)
            return _json(_view_payload(view))
        except Exception as exc:
            print("[Pocket Worlds Arcade] session create failed: " + type(exc).__name__, flush=True)
            return _json({"error": "Arcade session could not be started.", "code": "SESSION_CREATE_FAILED"}, 503)


async def get_arcade_session(request, bot):
    owner_id, error = _auth_user_id(request)
    if error:
        return error
    async with _lock_for(owner_id):
        cog, view, error = await _get_cog_and_view(bot, owner_id)
        if error:
            return error
        return _json(_view_payload(view))


async def act_on_arcade_session(request, bot):
    owner_id, error = _auth_user_id(request)
    if error:
        return error
    try:
        body = await _read_json(request)
    except web.HTTPException as exc:
        return _json({"error": str(exc.text or "invalid_request"), "code": "INVALID_REQUEST"}, exc.status)

    run_id = str(body.get("runId") or "")
    if not re.fullmatch(r"[a-f0-9]{8,32}", run_id):
        return _json({"error": "Arcade run identifier is invalid.", "code": "INVALID_RUN"}, 400)

    async with _lock_for(owner_id):
        cog, view, error = await _get_cog_and_view(bot, owner_id)
        if error:
            return error
        if view.owner_id != owner_id or view.run_id != run_id:
            return _json({"error": "This Arcade run is not active for this account.", "code": "RUN_MISMATCH"}, 409)

        from museum.arcade_discord import ArcadeAnswerModal, CipherKeyModal
        fake = _FakeInteraction(owner_id)
        action_type = str(body.get("type") or "control")

        try:
            if action_type == "modal-submit":
                modal = _PENDING_MODALS.get((owner_id, run_id))
                values = body.get("values")
                if not isinstance(values, dict):
                    return _json({"error": "Modal values are required.", "code": "INVALID_MODAL"}, 400)
                if isinstance(modal, ArcadeAnswerModal):
                    answer = str(values.get("answer") or "")[:200]
                    await modal.submit_value(fake, answer)
                elif isinstance(modal, CipherKeyModal):
                    key = str(values.get("key") or "")[:16]
                    rails = str(values.get("routeCount") or "")[:1]
                    await modal.submit_values(fake, key, rails or None)
                else:
                    return _json({"error": "This Arcade form has expired.", "code": "MODAL_EXPIRED"}, 409)
                _PENDING_MODALS.pop((owner_id, run_id), None)
            else:
                action_id = str(body.get("actionId") or "")
                item = next((child for child in view.children if getattr(child, "custom_id", None) == action_id), None)
                if item is None or item.disabled:
                    return _json({"error": "This Arcade control is no longer available.", "code": "CONTROL_EXPIRED"}, 409)
                values = body.get("values", [])
                if isinstance(item, discord.ui.Select):
                    if not isinstance(values, list) or not values or len(values) > int(item.max_values):
                        return _json({"error": "Select a valid option.", "code": "INVALID_SELECTION"}, 400)
                    allowed = {str(option.value) for option in item.options}
                    if any(str(value) not in allowed for value in values):
                        return _json({"error": "The selected option is not available.", "code": "INVALID_SELECTION"}, 400)
                    fake.data = {"values": [str(value) for value in values]}
                await item.callback(fake)
                if fake.pending_modal is not None:
                    _PENDING_MODALS[(owner_id, run_id)] = fake.pending_modal
        except Exception as exc:
            print("[Pocket Worlds Arcade] action failed: " + type(exc).__name__, flush=True)
            return _json({"error": "Arcade action could not be processed.", "code": "ACTION_FAILED"}, 503)

        if view.finished:
            _PENDING_MODALS.pop((owner_id, run_id), None)
        return _json(_view_payload(view, fake))


def register_arcade_web_routes(app, bot):
    """Register each private Arcade route once and enforce Bot readiness."""

    async def create(request):
        if not bot_is_ready(bot):
            return _json({"error": "arcade_unavailable", "code": "ARCADE_UNAVAILABLE"}, 503)
        return await create_arcade_session(request, bot)

    async def resume(request):
        if not bot_is_ready(bot):
            return _json({"error": "arcade_unavailable", "code": "ARCADE_UNAVAILABLE"}, 503)
        return await get_arcade_session(request, bot)

    async def action(request):
        if not bot_is_ready(bot):
            return _json({"error": "arcade_unavailable", "code": "ARCADE_UNAVAILABLE"}, 503)
        return await act_on_arcade_session(request, bot)

    app.router.add_post("/v1/pocket-worlds/arcade/session", create)
    app.router.add_get("/v1/pocket-worlds/arcade/session", resume)
    app.router.add_post("/v1/pocket-worlds/arcade/action", action)
