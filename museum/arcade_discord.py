"""Discord-native view adapter for multi-encounter ASTRAL ARCADE sessions."""
from __future__ import annotations

import asyncio
import os
import re
import secrets
import threading
import time
from collections import deque

import discord

from museum.arcade_session import ArcadeSession, decrypt_cipher_signal, resolve_raid_turn
from museum.arcade_adaptation import adaptive_guidance_line
from museum.arcade_i18n import (
    arcade_action_guide, arcade_button_label, arcade_hint_label,
    localize_arcade_text, normalize_localized_arcade_answer, question_type_summary,
)
from museum.i18n import localize_view, normalize_language, ui_text
from museum.ui_policy import (
    disable_view, defer_interaction, interaction_is_done, single_flight_callback,
)


_ARCADE_AI_HINT_CALLS = deque()
_ARCADE_AI_HINT_LOCK = threading.Lock()
_ARCADE_AI_HINT_MAX_PER_HOUR = 12


def _claim_arcade_ai_hint_global_budget(now: float | None = None) -> bool:
    """Keep optional free-provider hint polishing below a small process-wide budget."""
    current = time.monotonic() if now is None else float(now)
    with _ARCADE_AI_HINT_LOCK:
        while _ARCADE_AI_HINT_CALLS and current - _ARCADE_AI_HINT_CALLS[0] >= 3600:
            _ARCADE_AI_HINT_CALLS.popleft()
        if len(_ARCADE_AI_HINT_CALLS) >= _ARCADE_AI_HINT_MAX_PER_HOUR:
            return False
        _ARCADE_AI_HINT_CALLS.append(current)
        return True


_PARADOX_DIRECT_ANSWER_ARCHETYPES = frozenset({
    "causal_intervention",
    "origin_node_identification",
})



class ArcadeAnswerModal(discord.ui.Modal):
    def __init__(self, view: "ArcadeSessionView"):
        super().__init__(
            title=ui_text(view.language, "Submit Answer")[:45],
            custom_id=f"arcade-answer:{view.run_id}:{view.session.current_index}",
            timeout=900,
        )
        self.session_view = view
        self.run_id = view.run_id
        self.encounter_index = view.session.current_index
        self.answer = discord.ui.TextInput(
            placeholder=localize_arcade_text(view.language, "Enter the answer only.")[:100],
            required=True,
            min_length=1,
            max_length=200,
            style=discord.TextStyle.short,
        )
        self.add_item(discord.ui.Label(
            text=ui_text(view.language, "Your answer")[:45],
            component=self.answer,
        ))

    async def submit_value(self, interaction: discord.Interaction, value: str):
        await self.session_view.submit_answer(
            interaction,
            str(value),
            modal_submit=True,
            run_id=self.run_id,
            expected_index=self.encounter_index,
        )

    async def on_submit(self, interaction: discord.Interaction):
        await self.submit_value(interaction, str(self.answer.value))


class CipherKeyModal(discord.ui.Modal):
    def __init__(self, view: "ArcadeSessionView"):
        super().__init__(
            title=ui_text(view.language, "Cipher Key Lab")[:45],
            custom_id=f"arcade-key:{view.run_id}:{view.session.current_index}",
            timeout=900,
        )
        self.session_view = view
        self.run_id = view.run_id
        self.encounter_index = view.session.current_index
        expected_key = str(
            view.session.current.metadata.get("key", "")
            if view.session.current is not None else ""
        )
        self.key = discord.ui.TextInput(
            placeholder=ui_text(view.language, "Enter the recovered key")[:100],
            required=True,
            # Defensive fallback; single-layer Initiate is normally keyless.
            min_length=1 if len(expected_key) == 1 else 2,
            max_length=16,
        )
        self.add_item(discord.ui.Label(
            text=ui_text(view.language, "Candidate key")[:45],
            component=self.key,
        ))
        self.route_count = None
        if (
            view.session.current is not None
            and view.session.current.metadata.get("reasoning_archetype") == "rail_fence_route_recovery"
        ):
            self.route_count = discord.ui.TextInput(
                placeholder=ui_text(view.language, "Enter 2, 3, or 4")[:100],
                required=True,
                min_length=1,
                max_length=1,
            )
            self.add_item(discord.ui.Label(
                text=ui_text(view.language, "Candidate rail count")[:45],
                component=self.route_count,
            ))

    async def submit_values(self, interaction: discord.Interaction, key_value: str, route_count_value: str | None = None):
        view = self.session_view
        if not await view._authorized(interaction):
            return
        if self.run_id != view.run_id or self.encounter_index != view.session.current_index:
            return await interaction.response.send_message(
                ui_text(view.language, "This Key Lab has expired. Reopen it from the current encounter."),
                ephemeral=True,
            )
        candidate = "".join(char for char in str(key_value).upper() if char.isalpha())
        view.cipher_candidate_key = candidate
        metadata = view.session.current.metadata
        expected = metadata["key"]
        route_recovery = metadata.get("reasoning_archetype") == "rail_fence_route_recovery"
        candidate_rails = None
        if route_recovery:
            raw_rails = str(route_count_value or "").strip()
            candidate_rails = int(raw_rails) if raw_rails in {"2", "3", "4"} else None
        view.cipher_candidate_rails = candidate_rails
        key_correct = candidate == expected
        route_correct = (
            not route_recovery
            or candidate_rails == int(metadata.get("rail_fence_rails", 0) or 0)
        )
        if key_correct and route_correct and view.phone_mode:
            rail_count = (
                candidate_rails if route_recovery
                else metadata.get("rail_fence_rails", 0)
            )
            view.cipher_transformed_text = decrypt_cipher_signal(
                metadata["ciphertext"], candidate, metadata["caesar_shift"],
                metadata.get("key_offset", 0), rail_count,
            )
            view.cipher_transform_ready = True
        await defer_interaction(interaction, update_source=True)
        view._build_controls()
        status = (
            "KEY REJECTED" if not key_correct
            else "ROUTE REJECTED" if not route_correct
            else "KEY AND ROUTE ACCEPTED" if route_recovery
            else "KEY ACCEPTED"
        )
        await view._refresh_message(interaction, status)
        if key_correct and route_correct and view.phone_mode:
            await interaction.followup.send(
                view._cipher_output_message(),
                ephemeral=True,
            )

    async def on_submit(self, interaction: discord.Interaction):
        await self.submit_values(
            interaction,
            str(self.key.value),
            str(self.route_count.value) if self.route_count is not None else None,
        )


class ArcadeSessionView(discord.ui.View):
    """One Discord message, one owner, many validated encounters."""

    def __init__(
        self,
        cog,
        owner_id: int,
        language: str,
        record_key: str,
        session: ArcadeSession,
        reward: int,
        reward_eligible: bool = True,
        phone_mode: bool = False,
    ):
        # Keep long-running score runs usable; each button click receives a fresh
        # Discord interaction token, so this is the in-process view lifetime only.
        super().__init__(timeout=3600)
        self.cog = cog
        self.owner_id = int(owner_id)
        self.language = normalize_language(language)
        self.record_key = str(record_key)
        self.session = session
        self.reward = int(reward)
        self.reward_eligible = bool(reward_eligible)
        self.phone_mode = bool(phone_mode)
        self.run_id = secrets.token_hex(8)
        self.message = None
        self.finished = False
        self._resolving = False
        self._ai_hint_lock = asyncio.Lock()
        self._reset_encounter_state()
        self._build_controls()

    def _reset_encounter_state(self):
        encounter = self.session.current
        self.selected_option_index = None
        self.pinned_indices = []
        self.paradox_compared = False
        self.fracture_selected_index = None
        self.fracture_connected = set()
        self.fracture_isolated_index = None
        self.fracture_angles = list(encounter.metadata.get("initial_angles", [])) if encounter else []
        self.fracture_history = []
        self.fracture_simulation_passed = False
        self.fracture_stabilized = False
        self.cipher_candidate_key = ""
        self.cipher_candidate_rails = None
        self.cipher_transform_ready = False
        self.cipher_validated = False
        self.cipher_transformed_text = ""
        self.raid_turn = 0
        self.raid_boss_hp = int(encounter.metadata.get("boss_hp", 0)) if encounter else 0
        self.raid_player_hp = int(encounter.metadata.get("player_hp", 0)) if encounter else 0
        self.raid_energy = int(encounter.metadata.get("energy", 0)) if encounter else 0
        self.raid_pending_damage = 0
        self.raid_action = None
        self.raid_targeted = False
        self.raid_coordinate_bonus = False
        self.raid_log = []

    def to_checkpoint(self) -> dict:
        """Serialize every mutable control state needed to resume this run."""
        return {
            "version": 1,
            "owner_id": self.owner_id,
            "language": self.language,
            "record_key": self.record_key,
            "difficulty": self.session.difficulty,
            "generator_version": self.session.generator_version,
            "answer_contract_version": self.session.answer_contract_version,
            "reward": self.reward,
            "reward_eligible": self.reward_eligible,
            "phone_mode": self.phone_mode,
            "run_id": self.run_id,
            "updated_at": time.time(),
            "session": self.session.to_checkpoint(),
            "view_state": {
                "selected_option_index": self.selected_option_index,
                "pinned_indices": list(self.pinned_indices),
                "paradox_compared": self.paradox_compared,
                "fracture_selected_index": self.fracture_selected_index,
                "fracture_connected": sorted(self.fracture_connected),
                "fracture_isolated_index": self.fracture_isolated_index,
                "fracture_angles": list(self.fracture_angles),
                "fracture_history": [
                    {
                        "connected": sorted(item.get("connected", set())),
                        "isolated": item.get("isolated"),
                        "angles": list(item.get("angles", [])),
                        "passed": bool(item.get("passed")),
                        "stabilized": bool(item.get("stabilized")),
                    }
                    for item in self.fracture_history
                ],
                "fracture_simulation_passed": self.fracture_simulation_passed,
                "fracture_stabilized": self.fracture_stabilized,
                "cipher_candidate_key": self.cipher_candidate_key,
                "cipher_candidate_rails": self.cipher_candidate_rails,
                "cipher_transform_ready": self.cipher_transform_ready,
                "cipher_validated": self.cipher_validated,
                "cipher_transformed_text": self.cipher_transformed_text,
                "raid_turn": self.raid_turn,
                "raid_boss_hp": self.raid_boss_hp,
                "raid_player_hp": self.raid_player_hp,
                "raid_energy": self.raid_energy,
                "raid_pending_damage": self.raid_pending_damage,
                "raid_action": self.raid_action,
                "raid_targeted": self.raid_targeted,
                "raid_coordinate_bonus": self.raid_coordinate_bonus,
                "raid_log": list(self.raid_log),
            },
        }

    @classmethod
    def from_checkpoint(cls, cog, payload: dict) -> "ArcadeSessionView":
        """Reconstruct a fresh Discord View around a validated saved game state."""
        if not isinstance(payload, dict) or int(payload.get("version", 0)) != 1:
            raise ValueError("Unsupported Arcade view checkpoint")
        session = ArcadeSession.from_checkpoint(payload.get("session"))
        for key, actual in (
            ("generator_version", session.generator_version),
            ("answer_contract_version", session.answer_contract_version),
        ):
            declared = payload.get(key)
            if declared is not None and int(declared) != actual:
                raise ValueError(f"Arcade view/session {key} mismatch")
        view = cls(
            cog,
            int(payload.get("owner_id", 0)),
            str(payload.get("language", "en")),
            str(payload.get("record_key", "")),
            session,
            reward=int(payload.get("reward", 0)),
            reward_eligible=bool(payload.get("reward_eligible", False)),
            phone_mode=bool(payload.get("phone_mode", False)),
        )
        if view.record_key not in {"memory", "expedition", "cipher", "raid"}:
            raise ValueError("Unknown Arcade game key in checkpoint")
        expected_game = {"memory": "paradox", "expedition": "fracture"}.get(view.record_key, view.record_key)
        if session.game != expected_game:
            raise ValueError("Arcade checkpoint game does not match its view")
        view.run_id = str(payload.get("run_id") or secrets.token_hex(8))
        state = payload.get("view_state") if isinstance(payload.get("view_state"), dict) else {}
        view.selected_option_index = state.get("selected_option_index")
        view.pinned_indices = [int(value) for value in state.get("pinned_indices", [])]
        view.paradox_compared = bool(state.get("paradox_compared", False))
        view.fracture_selected_index = state.get("fracture_selected_index")
        view.fracture_connected = {int(value) for value in state.get("fracture_connected", [])}
        view.fracture_isolated_index = state.get("fracture_isolated_index")
        view.fracture_angles = [int(value) for value in state.get("fracture_angles", [])]
        view.fracture_history = [
            {
                "connected": {int(value) for value in item.get("connected", [])},
                "isolated": item.get("isolated"),
                "angles": [int(value) for value in item.get("angles", [])],
                "passed": bool(item.get("passed")),
                "stabilized": bool(item.get("stabilized")),
            }
            for item in state.get("fracture_history", []) if isinstance(item, dict)
        ]
        view.fracture_simulation_passed = bool(state.get("fracture_simulation_passed", False))
        view.fracture_stabilized = bool(state.get("fracture_stabilized", False))
        view.cipher_candidate_key = str(state.get("cipher_candidate_key", ""))
        raw_candidate_rails = state.get("cipher_candidate_rails")
        view.cipher_candidate_rails = (
            int(raw_candidate_rails) if str(raw_candidate_rails) in {"2", "3", "4"} else None
        )
        view.cipher_transform_ready = bool(state.get("cipher_transform_ready", False))
        view.cipher_validated = bool(state.get("cipher_validated", False))
        view.cipher_transformed_text = str(state.get("cipher_transformed_text", ""))
        view.raid_turn = max(0, min(3, int(state.get("raid_turn", 0))))
        view.raid_boss_hp = max(0, int(state.get("raid_boss_hp", 0)))
        view.raid_player_hp = max(0, int(state.get("raid_player_hp", 0)))
        view.raid_energy = max(0, int(state.get("raid_energy", 0)))
        view.raid_pending_damage = max(0, int(state.get("raid_pending_damage", 0)))
        view.raid_action = state.get("raid_action")
        if view.raid_action not in {None, "attack", "defend", "skill", "interrupt"}:
            view.raid_action = None
        view.raid_targeted = bool(state.get("raid_targeted", False))
        view.raid_coordinate_bonus = bool(state.get("raid_coordinate_bonus", False))
        view.raid_log = [str(value) for value in state.get("raid_log", [])][-30:]
        view.finished = False
        view._resolving = False
        view._build_controls()
        return view

    async def _persist_checkpoint(self):
        saver = getattr(self.cog, "save_arcade_checkpoint", None)
        if saver is None:
            return True
        try:
            result = await saver(self)
            return result is not False
        except Exception as exc:
            print(f"[ASTRIX] Arcade checkpoint save failed: {type(exc).__name__}: {exc}", flush=True)
            return False

    async def _pause_after_checkpoint_failure(self, interaction):
        """Stop gameplay when the latest state cannot be durably checkpointed."""
        self.finished = True
        self._resolving = False
        self.stop()
        disable_view(self)
        releaser_view = getattr(self.cog, "release_arcade_view", None)
        if callable(releaser_view):
            releaser_view(self)

        # If this was a resumed run, release this process's view claim so the
        # saved, last-confirmed checkpoint can be resumed from the hub again.
        releaser = getattr(self.cog, "release_arcade_resume_claim", None)
        if releaser is not None:
            try:
                await releaser(self)
            except Exception as exc:
                print(
                    f"[ASTRIX] Arcade resume claim release after save failure failed: "
                    f"{type(exc).__name__}: {exc}",
                    flush=True,
                )

        notice = ui_text(
            self.language,
            "Arcade progress could not be saved. This challenge has been paused; "
            "return to the hub to resume if a checkpoint is available, or start a new challenge.",
        )
        message = getattr(self, "message", None)
        if message is not None:
            try:
                await message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass
            try:
                await interaction.followup.send(notice, ephemeral=True)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException, AttributeError):
                pass
            return

        try:
            await interaction.edit_original_response(
                content=notice, embed=None, view=None, attachments=[],
            )
        except (discord.NotFound, discord.Forbidden, discord.HTTPException, AttributeError):
            try:
                await interaction.followup.send(notice, ephemeral=True)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException, AttributeError):
                pass

    def _build_controls(self):
        self.clear_items()
        encounter = self.session.current
        if encounter is None:
            return

        archetype = encounter.metadata.get("reasoning_archetype")
        if self.record_key == "memory":
            if archetype in _PARADOX_DIRECT_ANSWER_ARCHETYPES:
                self._add_button("Written Answer", self._open_answer_modal, row=0, style=discord.ButtonStyle.primary)
            else:
                selector = discord.ui.Select(
                    placeholder=ui_text(self.language, "Select Disputed Claim"),
                    min_values=1, max_values=1,
                    options=[
                        discord.SelectOption(label=ui_text(self.language, option)[:100], value=str(index))
                        for index, option in enumerate(encounter.options)
                    ],
                    row=0,
                )
                selector.callback = single_flight_callback(self, self._select_answer)
                self.add_item(selector)
                self._add_button("Timeline", self._show_timeline, row=1)
                self._add_button(
                    "Inspect Claim", self._inspect_selected, row=1,
                    disabled=self.selected_option_index is None,
                )
                self._add_button(
                    "Pin Claim", self._pin_fact, row=2,
                    disabled=self.selected_option_index is None,
                )
                self._add_button(
                    "Compare Pinned", self._compare_facts, row=2,
                    disabled=len(self.pinned_indices) != 2,
                )
                self._add_button(
                    "Written Answer", self._open_answer_modal, row=2,
                    disabled=not self.paradox_compared,
                    style=discord.ButtonStyle.primary,
                )
        elif self.record_key == "expedition":
            if archetype == "minimum_cut" or int(encounter.metadata.get("tier_rank", 0)) == 0:
                self._add_button("Written Diagnosis", self._open_answer_modal, row=0, style=discord.ButtonStyle.primary)
            else:
                selector = discord.ui.Select(
                    placeholder=ui_text(self.language, "Select Crystal Link"),
                    min_values=1, max_values=1,
                    options=[
                        discord.SelectOption(label=ui_text(self.language, option)[:100], value=str(index))
                        for index, option in enumerate(encounter.options)
                    ],
                    row=0,
                )
                selector.callback = single_flight_callback(self, self._select_answer)
                self.add_item(selector)
                self._add_button(
                    "Inspect Crystal", self._inspect_selected, row=1,
                    disabled=self.fracture_selected_index is None,
                )
                if not self.phone_mode:
                    self._add_button("Undo", self._undo_fracture, row=1, disabled=not self.fracture_history)
                self._add_button("Rotate", self._rotate_crystal, row=1, disabled=self.fracture_selected_index is None)
                self._add_button("Connect", self._connect_crystal, row=1, disabled=self.fracture_selected_index is None)
                self._add_button("Isolate", self._isolate_crystal, row=1, disabled=self.fracture_selected_index is None)
                if self.phone_mode:
                    self._add_button("Simulate", self._simulate_fracture, row=2)
                else:
                    self._add_button("Stabilize", self._stabilize_crystal, row=2)
                    self._add_button("Simulate", self._simulate_fracture, row=2)
                self._add_button(
                    "Written Diagnosis", self._open_answer_modal, row=2,
                    disabled=(
                        not self.fracture_simulation_passed
                        and int(encounter.metadata.get("tier_rank", 0)) > 0
                    ),
                    style=discord.ButtonStyle.primary,
                )
        elif self.record_key == "cipher":
            cipher_mode = str(encounter.metadata.get("cipher_mode") or "")
            tier_rank = int(encounter.metadata.get("tier_rank", 0) or 0)
            key_disclosed = bool(encounter.metadata.get("key_disclosed"))
            uses_disclosed_single_layer = (
                cipher_mode in {"caesar_only", "rail_fence_only"}
                or (cipher_mode == "vigenere_only" and tier_rank == 0 and key_disclosed)
            )
            needs_key_lab = not uses_disclosed_single_layer
            if needs_key_lab:
                self._add_button("Key Lab", self._open_cipher_key_lab, row=0, style=discord.ButtonStyle.primary)
            if not self.phone_mode:
                self._add_button("Frequency", self._cipher_frequency, row=0)
                self._add_button("Pattern", self._cipher_pattern, row=0)
                self._add_button("Transform", self._cipher_transform, row=0)
                self._add_button("Compare", self._cipher_compare, row=0)
            elif not needs_key_lab:
                self._add_button("Transform", self._cipher_transform, row=0, style=discord.ButtonStyle.primary)
            self._add_button("Validate", self._cipher_validate, row=1 if not self.phone_mode else 0,
                             disabled=not self.cipher_transform_ready)
            self._add_button("Submit", self._open_answer_modal, row=1 if not self.phone_mode else 0,
                             disabled=not self.cipher_validated, style=discord.ButtonStyle.success)
        elif self.record_key == "raid":
            intent = ui_text(self.language, encounter.metadata["intents"][min(self.raid_turn, 2)])
            if not self.phone_mode:
                if self.raid_turn == 0 and self.session.difficulty != "impossible":
                    self._add_button("Scout", self._raid_scout, row=0)
                if intent == "GUARD":
                    self._add_button("Target", self._raid_target, row=0)
                self._add_button("Attack", self._raid_action_callback("attack"), row=1, disabled=intent != "GUARD")
                self._add_button("Defend", self._raid_action_callback("defend"), row=1)
                self._add_button("Skill", self._raid_action_callback("skill"), row=1)
                self._add_button("Interrupt", self._raid_action_callback("interrupt"), row=2)
                self._add_button("Coordinate", self._raid_coordinate, row=2, disabled=self.raid_coordinate_bonus)
                self._add_button("Confirm Turn", self._raid_confirm_turn, row=2,
                                 disabled=self.raid_action is None, style=discord.ButtonStyle.primary)
            else:
                for label, action in (
                    ("Attack", "attack"), ("Defend", "defend"),
                    ("Skill", "skill"), ("Interrupt", "interrupt"),
                ):
                    self._add_button(
                        label, self._raid_action_callback(action), row=0,
                        disabled=(action == "attack" and intent != "GUARD"),
                    )
                if intent == "GUARD":
                    self._add_button("Target", self._raid_target, row=1)
                self._add_button("Coordinate", self._raid_coordinate, row=1, disabled=self.raid_coordinate_bonus)
                self._add_button("Confirm Turn", self._raid_confirm_turn, row=1,
                                 disabled=self.raid_action is None, style=discord.ButtonStyle.primary)
        utility_row = (
            3 if self.record_key in {"memory", "expedition"}
            or (self.record_key == "raid" and not self.phone_mode)
            else 2
        )
        used_hints = set(self.session.hint_usage.get(self.session.current_index, []))
        if self.session.difficulty != "impossible" and not {"observation", "reasoning", "guidance"}.issubset(used_hints):
            self._add_button("Hint", self._show_hint, row=utility_row)
        self._add_button("Rules", self._show_rules, row=utility_row)
        self._add_button("Back to Hub", self._back_to_hub, row=utility_row)
        localize_view(self, self.language)

    def _add_button(self, label, callback, *, row, disabled=False, style=discord.ButtonStyle.secondary):
        button = discord.ui.Button(
            label=arcade_button_label(self.language, label),
            style=style,
            row=row,
            disabled=disabled,
        )
        button.callback = single_flight_callback(self, callback)
        self.add_item(button)

    async def _authorized(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return False
        if interaction.user.id != self.owner_id:
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    ui_text(self.language, "This challenge belongs to another player."),
                    ephemeral=True,
                )
            return False
        return True

    async def _select_answer(self, interaction: discord.Interaction):
        if not await self._authorized(interaction):
            return
        values = (interaction.data or {}).get("values") or []
        if not values:
            return
        try:
            index = int(values[0])
            choice = self.session.current.options[index]
        except (ValueError, IndexError, AttributeError):
            return await interaction.response.send_message(
                ui_text(self.language, "Invalid selection. Please choose again."),
                ephemeral=True,
            )
        if self.record_key == "memory":
            if self.selected_option_index != index:
                self.paradox_compared = False
            self.selected_option_index = index
            await defer_interaction(interaction, update_source=True)
            self._build_controls()
            await self._refresh_message(interaction, "EVIDENCE SELECTED")
        elif self.record_key == "expedition":
            self.fracture_selected_index = index
            self.selected_option_index = index
            await defer_interaction(interaction, update_source=True)
            self._build_controls()
            await self._refresh_message(interaction, "CRYSTAL NODE SELECTED")
        else:
            await self.submit_answer(interaction, choice)

    async def _refresh_message(self, interaction, state_label=None):
        if not await self._persist_checkpoint():
            await self._pause_after_checkpoint_failure(interaction)
            return
        embed = self._embed(state_label)
        visual = await self._visual(state_label)
        self._attach_visual(embed, visual)
        await interaction.edit_original_response(
            embed=embed,
            view=self,
            attachments=[visual] if visual is not None else [],
        )

    async def _show_timeline(self, interaction):
        if not await self._authorized(interaction):
            return
        encounter = self.session.current
        if encounter is None:
            return await interaction.response.send_message(
                ui_text(self.language, "This encounter has ended."), ephemeral=True,
            )
        body = encounter.prompt.split("\n\n", 1)[0]
        await interaction.response.send_message(
            localize_arcade_text(self.language, body),
            ephemeral=True,
        )

    async def _inspect_selected(self, interaction):
        if not await self._authorized(interaction):
            return
        encounter = self.session.current
        if encounter is None:
            return await interaction.response.send_message(
                ui_text(self.language, "This encounter has ended."), ephemeral=True,
            )
        if self.record_key == "memory":
            index = self.selected_option_index
            if index is None:
                return await interaction.response.send_message(
                    ui_text(self.language, "Select a disputed claim first."),
                    ephemeral=True,
                )
            detail = encounter.options[index]
            message = f"**{ui_text(self.language, 'DISPUTED CLAIM')} {index + 1}**\n{detail}"
        elif self.record_key == "expedition":
            index = self.fracture_selected_index
            if index is None:
                return await interaction.response.send_message(
                    ui_text(self.language, "Select a crystal link first."),
                    ephemeral=True,
                )
            metadata = encounter.metadata
            load = metadata["loads"][index]
            capacity = metadata["capacity"]
            bus_caps = metadata.get("bus_caps", [capacity] * len(metadata["loads"]))
            bus_cap = int(bus_caps[index])
            governing_limit = min(int(capacity), bus_cap)
            angle = self.fracture_angles[index]
            status = "ISOLATED" if self.fracture_isolated_index == index else (
                "CONNECTED" if index in self.fracture_connected else "UNCONNECTED"
            )
            if int(metadata.get("phase_surcharge", 0)):
                link_phase = metadata.get("phases", [None] * len(metadata["loads"]))[index]
                active_phase = metadata.get("active_phase")
                surcharge = (
                    int(metadata["phase_surcharge"])
                    if link_phase == active_phase else 0
                )
                effective_load = int(metadata.get("effective_loads", metadata["loads"])[index])
                load_detail = (
                    f"Raw load: {load}\n"
                    f"Active phase: {active_phase}\n"
                    f"Link phase: {link_phase}\n"
                    f"Phase surcharge: {surcharge}\n"
                    f"Effective load: {effective_load}\n"
                )
            else:
                load_detail = f"Load: {load}\n"
            message = (
                f"**LINK {index + 1} DIAGNOSTIC**\n"
                f"{load_detail}"
                f"Global reactor limit: {capacity}\n"
                f"Local bus cap: {bus_cap}\n"
                f"Governing threshold: {governing_limit}\n"
                f"Orientation: {angle}° / {metadata['target_angle']}°\n"
                f"Connection: {status}"
            )
        else:
            return await interaction.response.send_message(
                ui_text(self.language, "Inspect is not available here."),
                ephemeral=True,
            )
        await interaction.response.send_message(localize_arcade_text(self.language, message), ephemeral=True)

    async def _pin_fact(self, interaction):
        if not await self._authorized(interaction):
            return
        index = self.selected_option_index
        if index is None:
            return await interaction.response.send_message(
                ui_text(self.language, "Select an event record first."),
                ephemeral=True,
            )
        if index in self.pinned_indices:
            self.pinned_indices.remove(index)
            state = "FACT UNPINNED"
        else:
            if len(self.pinned_indices) >= 2:
                return await interaction.response.send_message(
                    ui_text(self.language, "Only two claims can be pinned for comparison."),
                    ephemeral=True,
                )
            self.pinned_indices.append(index)
            state = "FACT PINNED"
        self.paradox_compared = False
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(interaction, state)

    async def _compare_facts(self, interaction):
        if not await self._authorized(interaction):
            return
        if len(self.pinned_indices) != 2:
            return await interaction.response.send_message(
                ui_text(self.language, "Pin two claims before comparing them."),
                ephemeral=True,
            )
        options = self.session.current.options
        first, second = (options[index] for index in self.pinned_indices)
        if self.phone_mode:
            if self.session.current.answer not in {first, second}:
                message = "Neither pinned record resolves the contradiction. Unpin one and inspect another record."
                await interaction.response.send_message(localize_arcade_text(self.language, message), ephemeral=True)
                return
            self.paradox_compared = True
            if not await self._persist_checkpoint():
                await self._pause_after_checkpoint_failure(interaction)
                return
            return await self._open_answer_modal(interaction)

        self.paradox_compared = self.session.current.answer in {first, second}
        if not self.paradox_compared:
            await interaction.response.send_message(
                localize_arcade_text(
                    self.language,
                    "Neither pinned record resolves the contradiction. Unpin one and inspect another record.",
                ),
                ephemeral=True,
            )
            return
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(interaction, "CAUSAL COMPARISON VERIFIED")
        await interaction.followup.send(
            localize_arcade_text(self.language, f"**CAUSAL COMPARISON**\nA. {first}\nB. {second}"),
            ephemeral=True,
        )

    async def _submit_selected(self, interaction):
        if not await self._authorized(interaction):
            return
        index = self.selected_option_index
        if (
            self.record_key == "memory"
            and self.session.current.metadata.get("reasoning_archetype")
            not in _PARADOX_DIRECT_ANSWER_ARCHETYPES
            and not self.paradox_compared
        ):
            return await interaction.response.send_message(
                ui_text(self.language, "Compare two pinned claims before submitting."),
                ephemeral=True,
            )
        if index is None or self.session.current is None:
            return await interaction.response.send_message(
                ui_text(self.language, "Select an event record before submitting."),
                ephemeral=True,
            )
        if self.record_key == "memory":
            return await self._open_answer_modal(interaction)
        if self.record_key == "expedition":
            return await self._open_answer_modal(interaction)
        await self.submit_answer(interaction, self.session.current.options[index])

    async def _open_cipher_key_lab(self, interaction):
        if not await self._authorized(interaction):
            return
        metadata = self.session.current.metadata if self.session.current else {}
        mode = str(metadata.get("cipher_mode") or "")
        beginner_vigenere = (
            mode == "vigenere_only"
            and int(metadata.get("tier_rank", 0) or 0) == 0
            and bool(metadata.get("key_disclosed"))
        )
        if mode in {"caesar_only", "rail_fence_only"} or beginner_vigenere:
            # Initiate displays its only key directly; do not ask the player to
            # re-enter information already shown in the prompt.
            self.cipher_candidate_key = str(metadata.get("key") or "A")
            self.cipher_candidate_rails = None
            return await self._cipher_transform(interaction, authorized=True)
        await interaction.response.send_modal(CipherKeyModal(self))

    async def _cipher_frequency(self, interaction):
        if not await self._authorized(interaction):
            return
        from collections import Counter
        ciphertext = self.session.current.metadata["ciphertext"].replace(" ", "")
        counts = Counter(char for char in ciphertext if char.isalpha())
        report = " · ".join(f"{letter}: {count}" for letter, count in counts.most_common(8))
        await interaction.response.send_message(localize_arcade_text(self.language, f"**SIGNAL FREQUENCY**\n{report}"), ephemeral=True)

    async def _cipher_pattern(self, interaction):
        if not await self._authorized(interaction):
            return
        text = "".join(char for char in self.session.current.metadata["ciphertext"] if char.isalpha())
        seen = {}
        pattern = []
        for char in text:
            if char not in seen:
                seen[char] = len(seen) + 1
            pattern.append(str(seen[char]))
        grouped = " ".join(" ".join(pattern[pos:pos + 5]) for pos in range(0, len(pattern), 5))
        await interaction.response.send_message(localize_arcade_text(self.language, f"**REPEATING-LETTER MAP**\n{grouped}"), ephemeral=True)

    def _cipher_output_message(self, *, include_checksum: bool = False) -> str:
        metadata = self.session.current.metadata
        intermediate = metadata.get("intermediate", "")
        plaintext = self.cipher_transformed_text
        lines = [f"**{ui_text(self.language, 'CIPHER TRANSFORM OUTPUT')}**"]
        # The intermediate is meaningful only when Vigenere is one of multiple
        # layers. On one-layer Initiate methods it is either the final phrase or
        # the same Caesar ciphertext, so the old label was misleading.
        if metadata.get("cipher_mode") in {None, "classic_layers"}:
            lines.append(
                f"**{ui_text(self.language, 'Vigenere intermediate')}:** {intermediate}"
            )
        lines.append(f"**{ui_text(self.language, 'Recovered phrase')}:** {plaintext}")
        if include_checksum:
            checksum = sum((position + 1) * ord(char) for position, char in enumerate(plaintext)) % 997
            expected_checksum = metadata.get("integrity_checksum")
            matched = plaintext == metadata.get("plaintext") and (
                expected_checksum is None or checksum == int(expected_checksum)
            )
            status = ui_text(self.language, "MATCH" if matched else "MISMATCH")
            lines.extend((
                f"**{ui_text(self.language, 'Word pattern')}:** "
                f"{len(plaintext.split())} · {sum(map(len, plaintext.split()))}",
                f"**{ui_text(self.language, 'Checksum')}:** {checksum:03d} · {status}",
            ))
        lines.append(ui_text(self.language, "Use Validate to check the recovered phrase."))
        return "\n".join(lines)

    async def _cipher_transform(self, interaction, *, authorized: bool = False):
        if not authorized and not await self._authorized(interaction):
            return
        metadata = self.session.current.metadata
        cipher_mode = str(metadata.get("cipher_mode") or "")
        beginner_vigenere = (
            cipher_mode == "vigenere_only"
            and int(metadata.get("tier_rank", 0) or 0) == 0
            and bool(metadata.get("key_disclosed"))
        )
        if cipher_mode in {"caesar_only", "rail_fence_only"} or beginner_vigenere:
            # Initiate's disclosed one-layer key is already supplied; no manual
            # Key Lab input is needed for this beginner-only path.
            candidate = str(metadata.get("key") or "A")
        else:
            candidate = "".join(char for char in self.cipher_candidate_key.upper() if char.isalpha())
        if candidate != metadata["key"]:
            return await interaction.response.send_message(
                ui_text(self.language, "Recover and enter the correct key in Key Lab first."),
                ephemeral=True,
            )
        route_recovery = metadata.get("reasoning_archetype") == "rail_fence_route_recovery"
        if route_recovery:
            if self.cipher_candidate_rails not in metadata.get("route_candidates", ()):
                return await interaction.response.send_message(
                    ui_text(self.language, "Enter the correct route count in Key Lab first."),
                    ephemeral=True,
                )
            if self.cipher_candidate_rails != int(metadata.get("rail_fence_rails", 0) or 0):
                return await interaction.response.send_message(
                    ui_text(self.language, "The selected route does not restore the crib. Try another route count."),
                    ephemeral=True,
                )
        rail_count = (
            self.cipher_candidate_rails if route_recovery
            else metadata.get("rail_fence_rails", 0)
        )
        self.cipher_transformed_text = decrypt_cipher_signal(
            metadata["ciphertext"], candidate, metadata["caesar_shift"],
            metadata.get("key_offset", 0), rail_count,
        )
        self.cipher_transform_ready = True
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(interaction, "SIGNAL TRANSFORMED")
        await interaction.followup.send(
            self._cipher_output_message(),
            ephemeral=True,
        )

    async def _cipher_compare(self, interaction):
        if not await self._authorized(interaction):
            return
        if not self.cipher_transform_ready:
            return await interaction.response.send_message(
                ui_text(self.language, "Transform the signal before comparing layers."),
                ephemeral=True,
            )
        await interaction.response.send_message(
            self._cipher_output_message(include_checksum=True),
            ephemeral=True,
        )

    async def _cipher_validate(self, interaction):
        if not await self._authorized(interaction):
            return
        if not self.cipher_transform_ready:
            return await interaction.response.send_message(
                ui_text(self.language, "Transform the signal before validation."),
                ephemeral=True,
            )
        expected_checksum = self.session.current.metadata.get("integrity_checksum")
        actual_checksum = sum((position + 1) * ord(char) for position, char in enumerate(self.cipher_transformed_text)) % 997
        self.cipher_validated = (
            self.cipher_transformed_text == self.session.current.metadata["plaintext"]
            and (expected_checksum is None or actual_checksum == int(expected_checksum))
        )
        if not self.cipher_validated:
            return await interaction.response.send_message(
                ui_text(self.language, "Checksum mismatch. Revisit the key and layer order."),
                ephemeral=True,
            )
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(interaction, "CHECKSUM VERIFIED")

    async def _raid_scout(self, interaction):
        if not await self._authorized(interaction):
            return
        metadata = self.session.current.metadata
        intent = metadata["intents"][min(self.raid_turn, 2)]
        await interaction.response.send_message(
            localize_arcade_text(
                self.language,
                f"**WARDEN TELEGRAPH · TURN {self.raid_turn + 1}**\n"
                f"Next intent: **{intent}**\n"
                f"Doctrine: **{metadata['doctrine']}**\n"
                "Apply the doctrine directive from the briefing. The response mapping is doctrine-specific.",
            ),
            ephemeral=True,
        )

    async def _raid_coordinate(self, interaction):
        if not await self._authorized(interaction):
            return
        if self.raid_coordinate_bonus:
            return await interaction.response.send_message(
                ui_text(self.language, "Coordination is already prepared for this turn."),
                ephemeral=True,
            )
        self.raid_coordinate_bonus = True
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(interaction, "COORDINATION READY")

    async def _raid_target(self, interaction):
        if not await self._authorized(interaction):
            return
        if self.session.current is None or self.session.current.metadata["intents"][min(self.raid_turn, 2)] != "GUARD":
            return await interaction.response.send_message(
                ui_text(self.language, "Target the Warden only during GUARD."),
                ephemeral=True,
            )
        self.raid_targeted = True
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(interaction, "WARDEN CORE TARGETED")

    def _raid_action_callback(self, action):
        async def callback(interaction):
            if not await self._authorized(interaction):
                return
            self.raid_action = action
            await defer_interaction(interaction, update_source=True)
            self._build_controls()
            await self._refresh_message(
                interaction,
                f"{ui_text(self.language, 'Tactical Order')}: "
                f"{ui_text(self.language, action.title()).upper()}",
            )
        return callback

    async def _raid_confirm_turn(self, interaction):
        if not await self._authorized(interaction):
            return
        if self.raid_action is None:
            return await interaction.response.send_message(
                ui_text(self.language, "Choose a tactical action first."), ephemeral=True,
            )
        encounter = self.session.current
        action = self.raid_action
        try:
            state = resolve_raid_turn(
                encounter,
                {
                    "boss_hp": self.raid_boss_hp,
                    "player_hp": self.raid_player_hp,
                    "energy": self.raid_energy,
                    "pending_damage": self.raid_pending_damage,
                    "turn": self.raid_turn,
                    "coordinate_bonus": self.raid_coordinate_bonus,
                    "log": self.raid_log,
                },
                action,
                targeted=self.raid_targeted,
            )
        except ValueError as exc:
            return await interaction.response.send_message(
                ui_text(self.language, str(exc)), ephemeral=True,
            )
        self.raid_boss_hp = state["boss_hp"]
        self.raid_player_hp = state["player_hp"]
        self.raid_energy = state["energy"]
        self.raid_pending_damage = state.get("pending_damage", 0)
        self.raid_turn = state["turn"]
        self.raid_coordinate_bonus = state["coordinate_bonus"]
        self.raid_log = state["log"]
        self.session.action_count += 1
        self.raid_action = None
        self.raid_targeted = False
        won = state["victory"]
        lost = state["defeat"]
        if won or lost:
            await self.submit_answer(interaction, "TACTICAL VICTORY" if won else "TACTICAL FAILURE")
            return
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(
            interaction,
            f"{ui_text(self.language, 'Warden Phase')} · "
            f"{ui_text(self.language, 'Phase')} {self.raid_turn + 1}",
        )

    def _snapshot_fracture(self):
        self.fracture_history.append({
            "connected": set(self.fracture_connected),
            "isolated": self.fracture_isolated_index,
            "angles": list(self.fracture_angles),
            "passed": self.fracture_simulation_passed,
            "stabilized": self.fracture_stabilized,
        })

    async def _rotate_crystal(self, interaction):
        if not await self._authorized(interaction):
            return
        index = self.fracture_selected_index
        if index is None:
            return await interaction.response.send_message(
                ui_text(self.language, "Select a crystal node first."), ephemeral=True,
            )
        self._snapshot_fracture()
        self.fracture_angles[index] = (self.fracture_angles[index] + 30) % 360
        self.fracture_simulation_passed = False
        self.fracture_stabilized = False
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(interaction, "STRUCTURAL EDITING")

    async def _connect_crystal(self, interaction):
        if not await self._authorized(interaction):
            return
        index = self.fracture_selected_index
        if index is None:
            return await interaction.response.send_message(
                ui_text(self.language, "Select a crystal node first."), ephemeral=True,
            )
        self._snapshot_fracture()
        self.fracture_connected.add(index)
        self.fracture_simulation_passed = False
        self.fracture_stabilized = False
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(interaction, "LINK CONNECTED")

    async def _isolate_crystal(self, interaction):
        if not await self._authorized(interaction):
            return
        index = self.fracture_selected_index
        if index is None:
            return await interaction.response.send_message(
                ui_text(self.language, "Select a crystal node first."), ephemeral=True,
            )
        self._snapshot_fracture()
        self.fracture_isolated_index = index
        self.fracture_connected.discard(index)
        self.fracture_simulation_passed = False
        self.fracture_stabilized = False
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(interaction, "LINK ISOLATED")

    async def _undo_fracture(self, interaction):
        if not await self._authorized(interaction):
            return
        if not self.fracture_history:
            return await interaction.response.send_message(
                ui_text(self.language, "There is no structural action to undo."),
                ephemeral=True,
            )
        snapshot = self.fracture_history.pop()
        self.fracture_connected = set(snapshot["connected"])
        self.fracture_isolated_index = snapshot["isolated"]
        self.fracture_angles = list(snapshot["angles"])
        self.fracture_simulation_passed = bool(snapshot["passed"])
        self.fracture_stabilized = bool(snapshot["stabilized"])
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(interaction, "LAST ACTION UNDONE")

    async def _stabilize_crystal(self, interaction):
        if not await self._authorized(interaction):
            return
        metadata = self.session.current.metadata
        overloaded = metadata["overloaded_index"]
        rotate_index = metadata["rotate_index"]
        required_connections = set(range(len(metadata["loads"]))) - {overloaded}
        self._snapshot_fracture()
        self.fracture_stabilized = (
            self.fracture_isolated_index == overloaded
            and self.fracture_connected == required_connections
            and self.fracture_angles[rotate_index] == metadata["target_angle"]
        )
        self.fracture_simulation_passed = False
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(
            interaction,
            "RESONANCE STABILIZED" if self.fracture_stabilized else "STABILIZATION FAILED",
        )

    async def _simulate_fracture(self, interaction):
        if not await self._authorized(interaction):
            return
        encounter = self.session.current
        metadata = encounter.metadata
        overloaded = metadata["overloaded_index"]
        rotate_index = metadata["rotate_index"]
        required_connections = set(range(len(metadata["loads"]))) - {overloaded}
        configuration_valid = (
            self.fracture_isolated_index == overloaded
            and self.fracture_connected == required_connections
            and self.fracture_angles[rotate_index] == metadata["target_angle"]
        )
        if self.phone_mode:
            self.fracture_stabilized = configuration_valid
            self.fracture_simulation_passed = configuration_valid
        else:
            self.fracture_simulation_passed = configuration_valid and self.fracture_stabilized
        await defer_interaction(interaction, update_source=True)
        self._build_controls()
        await self._refresh_message(
            interaction,
            "SIMULATION PASSED" if self.fracture_simulation_passed else "FAILURE RECOVERY",
        )

    async def _execute_fracture(self, interaction):
        if not await self._authorized(interaction):
            return
        if not self.fracture_simulation_passed or self.session.current is None:
            return await interaction.response.send_message(
                ui_text(self.language, "Execute unlocks only after a successful simulation."),
                ephemeral=True,
            )
        return await self._open_answer_modal(interaction)


    async def _open_answer_modal(self, interaction: discord.Interaction):
        if not await self._authorized(interaction):
            return
        if self.finished or self.session.current is None:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge has already ended."),
                ephemeral=True,
            )
        if (
            self.record_key == "memory"
            and self.session.current.metadata.get("reasoning_archetype") not in _PARADOX_DIRECT_ANSWER_ARCHETYPES
            and not self.paradox_compared
        ):
            return await interaction.response.send_message(
                ui_text(self.language, "Compare two pinned claims before submitting."),
                ephemeral=True,
            )
        if self.record_key == "cipher" and not self.cipher_validated:
            return await interaction.response.send_message(
                ui_text(self.language, "Validate the decoded phrase before submitting it."),
                ephemeral=True,
            )
        if (
            self.record_key == "expedition"
            and self.session.current.metadata.get("reasoning_archetype") != "minimum_cut"
            and int(self.session.current.metadata.get("tier_rank", 0)) > 0
            and not self.fracture_simulation_passed
        ):
            return await interaction.response.send_message(
                ui_text(self.language, "Run a successful crystal simulation before submitting the written diagnosis."),
                ephemeral=True,
            )
        await interaction.response.send_modal(ArcadeAnswerModal(self))

    def _game_title(self):
        from museum.activities import _activity_label
        return _activity_label(self.language, self.record_key)

    def _difficulty_title(self):
        from museum.activities import _activity_text
        return _activity_text(self.language, self.session.difficulty.title())

    def _state_detail(self, encounter):
        if encounter is None:
            return ""
        tr = lambda key: ui_text(self.language, key)
        game_state = ""
        if self.record_key == "memory":
            evidence_count = len(encounter.metadata.get("verified_pairs", ()))
            game_state = (
                f"{tr('Verified evidence')}: {evidence_count} · "
                f"{tr('Mode')}: {tr('Written investigation')}"
            )
        elif self.record_key == "expedition":
            if int(encounter.metadata.get("tier_rank", 0)) == 0:
                game_state = ""
            elif encounter.metadata.get("reasoning_archetype") == "minimum_cut":
                game_state = (
                    f"{tr('Network')}: S → T · "
                    f"{tr('Links')}: {len(encounter.metadata.get('minimum_cut_network', ())) } · "
                    f"{tr('Minimum cut')}: {tr('Pending')}"
                )
            else:
                selected = (
                    f"{tr('Link')} {self.fracture_selected_index + 1}"
                    if self.fracture_selected_index is not None else tr("None")
                )
                game_state = (
                    f"{tr('Selected node')}: {selected} · "
                    f"{tr('Connected')}: {len(self.fracture_connected)}/{max(0, len(encounter.metadata['loads']) - 1)} · "
                    f"{tr('Isolated')}: {tr('Yes') if self.fracture_isolated_index is not None else tr('No')} · "
                    f"{tr('Simulation')}: {tr('Passed') if self.fracture_simulation_passed else tr('Pending')}"
                )
        elif self.record_key == "cipher":
            game_state = (
                f"{tr('Key Lab')}: {tr('Accepted') if self.cipher_candidate_key == encounter.metadata['key'] else tr('Pending')} · "
                f"{tr('Transform')}: {tr('Ready') if self.cipher_transform_ready else tr('Pending')} · "
                f"{tr('Checksum')}: {tr('Verified') if self.cipher_validated else tr('Pending')}"
            )
        elif self.record_key == "raid":
            intent = encounter.metadata["intents"][min(self.raid_turn, 2)]
            order = arcade_button_label(self.language, self.raid_action.title()) if self.raid_action else tr("Unselected")
            game_state = (
                f"{tr('Warden')}: {max(0, self.raid_boss_hp)} · {tr('Party')}: {max(0, self.raid_player_hp)} · "
                f"{tr('Energy')}: {self.raid_energy} · {tr('Phase')}: {min(self.raid_turn + 1, 3)}/3 · "
                f"{tr('Intent')}: {intent} · {tr('Order')}: {order} · "
                f"{tr('Coordinate')}: {tr('Ready') if self.raid_coordinate_bonus else tr('Off')} · "
                f"{tr('Carry-over')}: {self.raid_pending_damage}"
            )
            game_state = localize_arcade_text(self.language, game_state)
        type_detail = question_type_summary(self.language, encounter.metadata)
        adaptive_detail = adaptive_guidance_line(
            self.language,
            self.session.adaptive_mode,
            localize_arcade_text(self.language, encounter.observation_hint),
        )
        return "\n".join(
            value for value in (type_detail, adaptive_detail, game_state) if value
        ).strip()

    def _embed(self, state_label: str | None = None):
        encounter = self.session.current
        current, total = self.session.progress
        if encounter is None:
            prompt = ui_text(self.language, "All encounters completed.")
            title = ui_text(self.language, "MISSION COMPLETE")
        else:
            prompt = localize_arcade_text(self.language, encounter.prompt)
            title = f"✦ {self._game_title().upper()} ✦"
        summary = self.session.summary()
        state_detail = self._state_detail(encounter)
        action_guide = arcade_action_guide(
            self.language, self.record_key,
            encounter.metadata if encounter is not None else None,
            phone_mode=self.phone_mode, compact=True,
        )
        status = state_label or ("PRACTICE" if not self.reward_eligible else "SCORE RUN")
        # Keep the controls and progress visible while budgeting the question
        # against the complete embed, not against the prompt in isolation.
        header = (
            f"**{self._difficulty_title().upper()}** · "
            f"**{min(current + 1, total)}/{total} {ui_text(self.language, 'Encounters').upper()}**"
        )
        stats = (
            f"**{ui_text(self.language, 'Attempts')}:** {summary['attempts']} · "
            f"**{ui_text(self.language, 'Hints used')}:** {summary['hints_used']} · "
            f"**{ui_text(self.language, 'Correct answers')}:** {summary['correct_answers']}"
        )
        fixed_parts = [header, action_guide, state_detail, stats]
        fixed_parts = [part for part in fixed_parts if part]
        fixed_length = sum(len(part) for part in fixed_parts) + max(0, len(fixed_parts) - 1) * 2
        # Keep the full embed under 2,900 characters so the visible prompt can
        # end with an ellipsis even when guidance and state details are present.
        prompt_limit = max(160, 2900 - fixed_length - (2 if fixed_parts else 0))
        fallback_prompt = prompt.strip()
        if len(fallback_prompt) > prompt_limit:
            fallback_prompt = fallback_prompt[:max(1, prompt_limit - 1)].rstrip() + "…"
        description_parts = [*fixed_parts, fallback_prompt]
        embed = discord.Embed(
            title=title,
            description="\n\n".join(part for part in description_parts if part),
            color=discord.Color.from_rgb(155, 123, 255),
        )
        embed.set_footer(text=localize_arcade_text(self.language, status))
        return embed

    @staticmethod
    def _attach_visual(embed, visual):
        """Use the image banner as the primary UI without duplicating its text."""
        if visual is not None:
            embed.description = None
            embed.set_image(url="attachment://astral_arcade.png")
        return embed

    async def _visual(self, state_label: str | None = None):
        encounter = self.session.current
        current, total = self.session.progress
        prompt = localize_arcade_text(self.language, encounter.prompt) if encounter is not None else ui_text(self.language, "Mission complete")
        detail = (
            f"{ui_text(self.language, 'Encounter')} {min(current + 1, total)}/{total} · "
            f"{ui_text(self.language, 'Attempts')} {self.session.attempts} · "
            f"{ui_text(self.language, 'Correct answers')} {self.session.correct_answers} · "
            f"{ui_text(self.language, 'Hints used')} {sum(len(items) for items in self.session.hint_usage.values())}"
        )
        action_guide = arcade_action_guide(
            self.language, self.record_key,
            encounter.metadata if encounter is not None else None,
            phone_mode=self.phone_mode, compact=True,
        )
        if action_guide:
            detail += f"\n{action_guide}"
        state_detail = self._state_detail(encounter)
        if state_detail:
            detail += f"\n{state_detail}"
        return await self.cog._activity_file_async(
            self.record_key,
            self._difficulty_title().upper(),
            state_label or (
                ui_text(self.language, "Practice")
                if not self.reward_eligible else ui_text(self.language, "Encounter")
            ),
            self._game_title(),
            ui_text(self.language, "Private challenge · Only you can see this"),
            prompt,
            detail,
            [
                f"{min(current + 1, total)}/{total} {ui_text(self.language, 'Encounters')}",
                f"{self.session.attempts} {ui_text(self.language, 'Attempts')}",
                ui_text(self.language, "Practice") if not self.reward_eligible else f"{self.reward} AP",
            ],
            self.phone_mode,
            self.language,
        )

    async def start(self, interaction: discord.Interaction):
        # The in-memory registry exposes this View to Resume while it is being
        # rendered, so mark the transition busy until its controls are live.
        self._astrix_interaction_processing = True
        try:
            if not await self._persist_checkpoint():
                await self._pause_after_checkpoint_failure(interaction)
                return
            register = getattr(self.cog, "register_arcade_view", None)
            if callable(register):
                register(self)
            embed = self._embed()
            visual = await self._visual()
            self._attach_visual(embed, visual)
            await interaction.edit_original_response(
                embed=embed,
                view=self,
                attachments=[visual] if visual is not None else [],
            )
            try:
                self.message = await interaction.original_response()
            except (discord.NotFound, discord.HTTPException, AttributeError):
                pass
        finally:
            self._astrix_interaction_processing = False

    async def submit_answer(
        self,
        interaction: discord.Interaction,
        answer: str,
        *,
        modal_submit: bool = False,
        run_id: str | None = None,
        expected_index: int | None = None,
    ):
        if self._resolving:
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    ui_text(self.language, "This action is already being processed."),
                    ephemeral=True,
                )
            return
        if (
            (run_id is not None and run_id != self.run_id)
            or (expected_index is not None and expected_index != self.session.current_index)
            or self.finished
            or self.session.current is None
        ):
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    ui_text(self.language, "This challenge has already ended."),
                    ephemeral=True,
                )
            return
        if not await self._authorized(interaction):
            return
        if (
            self.record_key == "memory"
            and self.session.current.metadata.get("reasoning_archetype")
            not in _PARADOX_DIRECT_ANSWER_ARCHETYPES
            and not self.paradox_compared
        ):
            return await interaction.response.send_message(
                ui_text(self.language, "Compare two pinned claims before submitting."),
                ephemeral=True,
            )
        if self.record_key == "expedition" and self.session.current.metadata.get("reasoning_archetype") != "minimum_cut" and not self.fracture_simulation_passed:
            return await interaction.response.send_message(
                ui_text(self.language, "Run a successful crystal simulation before submitting the written diagnosis."),
                ephemeral=True,
            )

        self._resolving = True
        try:
            await defer_interaction(interaction, update_source=True)
            canonical_answer = normalize_localized_arcade_answer(self.language, answer)
            result = self.session.submit(
                canonical_answer, require_explanation=modal_submit, proof_locale=self.language,
            )
            if not result.get("accepted"):
                return
            if result.get("finished"):
                await self._finish(interaction)
                return
            if result.get("correct") or self.record_key == "raid":
                self._reset_encounter_state()
            self._build_controls()
            if not await self._persist_checkpoint():
                await self._pause_after_checkpoint_failure(interaction)
                return
            label = ui_text(
                self.language,
                "CORRECT · NEXT ENCOUNTER" if result.get("correct")
                else "INCORRECT · RETRY AVAILABLE",
            )
            embed = self._embed(label)
            visual = await self._visual(label)
            if visual is not None:
                embed.set_image(url="attachment://astral_arcade.png")
            await interaction.edit_original_response(
                embed=embed,
                view=self,
                attachments=[visual] if visual is not None else [],
            )
        finally:
            self._resolving = self.finished

    async def _finish(self, interaction):
        self.finished = True
        self.stop()
        releaser_view = getattr(self.cog, "release_arcade_view", None)
        if callable(releaser_view):
            releaser_view(self)
        for item in self.children:
            item.disabled = True
        summary = self.session.summary()
        perfect = summary["correct_answers"] == summary["encounters_total"]
        ap_reward = (
            round(self.reward * summary["correct_answers"] / summary["encounters_total"])
            if self.reward_eligible else 0
        )
        if self.reward_eligible:
            result_text = await self.cog.record_result(
                interaction.user.id,
                self.record_key,
                ap_reward,
                perfect,
                guild_id=getattr(interaction, "guild_id", None),
                season_points=summary["performance_score"],
            )
        else:
            if hasattr(self.cog, "record_practice_result"):
                await self.cog.record_practice_result(
                    interaction.user.id, self.record_key, perfect,
                )
            result_text = ui_text(
                self.language,
                "Practice run complete — no Astral Points, Coins or resources were awarded. Your daily reward eligibility is unchanged.",
            )

        detail = (
            f"**{ui_text(self.language, 'Encounters completed')}:** "
            f"{summary['encounters_completed']}/{summary['encounters_total']}\n"
            f"**{ui_text(self.language, 'Correct answers')}:** {summary['correct_answers']}\n"
            f"**{ui_text(self.language, 'Attempts')}:** {summary['attempts']}\n"
            f"**{ui_text(self.language, 'Wrong answers')}:** {summary['wrong_answers']}\n"
            f"**{ui_text(self.language, 'Hints used')}:** {summary['hints_used']}\n"
            f"**{ui_text(self.language, 'Hint Penalty')}:** -{summary['hint_penalty']}\n"
            f"**{ui_text(self.language, 'Performance Score')}:** {summary['performance_score']:,}\n"
            f"**{ui_text(self.language, 'Accuracy')}:** {summary['accuracy']:.0%}\n"
            f"{ui_text(self.language, 'Hints reduce performance score; AP rewards are unchanged.')}\n\n"
            f"{result_text}"
        )
        embed = discord.Embed(
            title=ui_text(self.language, "✦ MISSION COMPLETE"),
            description=detail,
            color=discord.Color.from_rgb(52, 211, 153) if perfect else discord.Color.from_rgb(155, 123, 255),
        )
        embed.set_footer(text=ui_text(self.language, "SESSION RESULTS"))
        from museum.activities import ActivityResultView
        result_view = ActivityResultView(
            self.cog,
            self.owner_id,
            self.language,
            self.record_key,
            self.session.difficulty,
            self.phone_mode,
        )
        visual = await self.cog._activity_file_async(
            "results",
            self.session.difficulty.upper(),
            "RESULT",
            ui_text(self.language, "Mission Complete"),
            ui_text(self.language, "Private challenge · Only you can see this"),
            detail,
            result_text,
            [
                f"{summary['correct_answers']}/{summary['encounters_total']}",
                f"{summary['attempts']} {ui_text(self.language, 'Attempts').upper()}",
                f"{summary['performance_score']:,} {ui_text(self.language, 'Score').upper()}",
                ui_text(self.language, "Practice").upper()
                if not self.reward_eligible else f"{ap_reward} AP",
            ],
            self.phone_mode,
            self.language,
        )
        self._attach_visual(embed, visual)
        await interaction.edit_original_response(
            embed=embed,
            view=result_view,
            attachments=[visual] if visual is not None else [],
        )
        try:
            result_view.message = await interaction.original_response()
        except (discord.NotFound, discord.HTTPException, AttributeError):
            pass

    def _arcade_ai_hint_engine(self):
        """Return only an already-configured free-tier assistant when explicitly enabled."""
        enabled = str(os.getenv("ASTRIX_ARCADE_AI_HINT_POLISH", "false")).strip().casefold()
        if enabled not in {"1", "true", "yes", "on"} or self.language != "en":
            # Keep non-English hint sessions fully offline and deterministic;
            # an external model can otherwise answer in a different language.
            return None
        bot = getattr(self.cog, "bot", None)
        community = bot.get_cog("CommunityCog") if bot and hasattr(bot, "get_cog") else None
        assistant = getattr(community, "assistant", None)
        engine = getattr(assistant, "chat_engine", None)
        if engine is None or not getattr(engine, "enabled", False):
            return None
        provider = str(getattr(engine, "provider", "off")).casefold()
        # CommunityAI now permits only the explicitly configured Groq and
        # Cloudflare Workers AI chain; OpenRouter is no longer an eligible provider.
        is_free_provider = provider in {"groq", "cloudflare"}
        return engine if is_free_provider else None

    async def _polish_hint_with_ai(self, engine, hint_text: str) -> str | None:
        """Rephrase a deterministic hint; AI never sees the answer key or scores the attempt."""
        safe_hint = str(hint_text or "").strip()
        if not safe_hint:
            return None
        async with self._ai_hint_lock:
            if (
                self.session.ai_assist_count >= 2
                or self.session.current_index in self.session.ai_assist_encounters
            ):
                return None
            if not _claim_arcade_ai_hint_global_budget():
                return None
            if not self.session.claim_ai_assist():
                return None
        request = (
            "Rewrite the authoritative hint below in one or two short, clear sentences "
            "for a player. Preserve its meaning, every identifier and every number. "
            "Do not reveal the final answer, solve the puzzle, add facts, or invent rules. "
            "Return only the rewritten hint.\n\nHINT:\n" + safe_hint
        )
        try:
            generated = await engine.reply(
                user_text=request,
                language=self.language,
                game=self.record_key,
                grounded_context="Authoritative offline hint; do not add facts:\n" + safe_hint,
                fallback_answer=safe_hint,
                context_frame="ASTRAL ARCADE hint phrasing only. Deterministic scoring remains authoritative.",
            )
        except Exception:
            return None
        generated = str(generated or "").strip()
        if not generated or len(generated) > 600 or generated.casefold() == safe_hint.casefold():
            return None
        # Keep the exact offline hint whenever the response appears to leak
        # solution metadata or rewrites a technical identifier.
        current = self.session.current
        if current is not None:
            answer_tokens = {
                token.casefold() for token in re.findall(r"[A-Z0-9-]{2,}", current.answer, re.IGNORECASE)
            }
            generated_tokens = {
                token.casefold() for token in re.findall(r"[A-Z0-9-]{2,}", generated, re.IGNORECASE)
            }
            if answer_tokens and answer_tokens.issubset(generated_tokens):
                return None
        return generated

    async def _show_hint(self, interaction: discord.Interaction):
        if not await self._authorized(interaction):
            return
        if self.finished or self.session.current is None:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge has already ended."),
                ephemeral=True,
            )
        current = self.session.current_index
        used = self.session.hint_usage.get(current, [])
        tier = next(
            (value for value in ("observation", "reasoning", "guidance") if value not in used),
            None,
        )
        if tier is None:
            return await interaction.response.send_message(
                ui_text(self.language, "All hints for this encounter have been used."),
                ephemeral=True,
            )
        result = self.session.use_hint(tier)
        if not result.get("accepted"):
            return await interaction.response.send_message(
                ui_text(self.language, "This hint is not available."),
                ephemeral=True,
            )
        # AI phrasing is strictly optional, free-provider-only and player-triggered
        # through the Hint button. The existing deterministic hint remains fallback.
        display_hint = localize_arcade_text(self.language, result["text"])
        engine = self._arcade_ai_hint_engine() if tier == "observation" else None
        if engine is not None and self.session.ai_assist_count < 2:
            await defer_interaction(interaction, ephemeral=True, thinking=True)
            polished = await self._polish_hint_with_ai(engine, result["text"])
            if polished:
                display_hint = polished
            await interaction.followup.send(
                f"**{arcade_hint_label(self.language, tier)}**\n{display_hint}",
                ephemeral=True,
            )
        else:
            # Acknowledge before player-save writes to protect the interaction.
            await interaction.response.send_message(
                f"**{arcade_hint_label(self.language, tier)}**\n{display_hint}",
                ephemeral=True,
            )
        if not await self._persist_checkpoint():
            await self._pause_after_checkpoint_failure(interaction)
            return
        if len(self.session.hint_usage.get(current, [])) >= 3:
            self._build_controls()
            source_message = getattr(interaction, "message", None)
            if source_message is not None:
                try:
                    await source_message.edit(view=self)
                except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                    pass

    async def _show_rules(self, interaction: discord.Interaction):
        if not await self._authorized(interaction):
            return
        guide = arcade_action_guide(
            self.language, self.record_key,
            self.session.current.metadata if self.session.current is not None else None,
            phone_mode=self.phone_mode,
        )
        await interaction.response.send_message(guide, ephemeral=True)

    async def _back_to_hub(self, interaction: discord.Interaction):
        if not await self._authorized(interaction):
            return
        if self.finished or self._resolving:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge is already being processed."),
                ephemeral=True,
            )
        self.finished = True
        self.stop()
        releaser_view = getattr(self.cog, "release_arcade_view", None)
        if callable(releaser_view):
            releaser_view(self)
        await defer_interaction(interaction, update_source=True)
        if hasattr(self.cog, "record_activity_abandon"):
            await self.cog.record_activity_abandon(self.owner_id, self.record_key)
        clearer = getattr(self.cog, "clear_arcade_checkpoint", None)
        if clearer is not None:
            await clearer(self.owner_id)
        await self.cog.open_hub(interaction)

    async def on_error(self, interaction, error, item):
        message = ui_text(
            self.language,
            "This activity hit an error. Your reward eligibility is unchanged; return to the hub and try again.",
        )
        try:
            if interaction_is_done(interaction):
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            pass

    async def on_timeout(self):
        # A Discord View timeout is not an abandoned game. The last checkpoint
        # remains resumable from the next Arcade hub after a bot/view restart.
        self.finished = True
        self.stop()
        releaser_view = getattr(self.cog, "release_arcade_view", None)
        if callable(releaser_view):
            releaser_view(self)
        releaser = getattr(self.cog, "release_arcade_resume_claim", None)
        if releaser is not None:
            try:
                await releaser(self)
            except Exception as exc:
                print(
                    f"[ASTRIX] Arcade resume claim release failed: {type(exc).__name__}: {exc}",
                    flush=True,
                )
        disable_view(self)
        message = getattr(self, "message", None)
        if message is not None:
            try:
                await message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass
