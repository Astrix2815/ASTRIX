"""Deterministic multi-encounter session primitives for ASTRAL ARCADE.

This module is deliberately independent from Discord so generators, uniqueness
checks and session transitions can be tested without a live interaction.
Discord views are adapters around this state machine; they must never duplicate
its scoring or progression rules.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import random
import unicodedata
from typing import Callable, Iterable

DIFFICULTY_ENCOUNTERS = {
    "initiate": 3,
    "adept": 4,
    "expert": 5,
    "master": 6,
    "nightmare": 7,
    "impossible": 8,
}
LEGACY_DIFFICULTIES = {
    "easy": "initiate",
    "medium": "adept",
    "hard": "expert",
}
DIFFICULTY_ALIASES = {**LEGACY_DIFFICULTIES, **{key: key for key in DIFFICULTY_ENCOUNTERS}}


def normalize_difficulty(value: str | None) -> str:
    """Return a canonical tier while accepting legacy saved/API values."""
    return DIFFICULTY_ALIASES.get(str(value or "adept").strip().lower(), "adept")


def encounter_count(difficulty: str | None) -> int:
    return DIFFICULTY_ENCOUNTERS[normalize_difficulty(difficulty)]


def normalize_answer(value: object) -> str:
    """Normalize harmless Unicode, case and whitespace differences."""
    text = unicodedata.normalize("NFKC", str(value or "")).strip().casefold()
    return " ".join(text.split())


@dataclass(frozen=True)
class Encounter:
    encounter_id: str
    game: str
    prompt: str
    answer: str
    options: tuple[str, ...]
    explanation: str
    observation_hint: str
    reasoning_hint: str
    guidance_hint: str
    mechanic: str
    metadata: dict = field(default_factory=dict)

    def validate(self) -> None:
        if not all((self.encounter_id, self.game, self.prompt, self.answer,
                    self.explanation, self.observation_hint,
                    self.reasoning_hint, self.guidance_hint, self.mechanic)):
            raise ValueError("Encounter is missing required content")
        if not self.options or len(self.options) != len(set(self.options)):
            raise ValueError("Encounter options must be non-empty and unique")
        if sum(normalize_answer(item) == normalize_answer(self.answer)
               for item in self.options) != 1:
            raise ValueError("Encounter must contain exactly one matching answer")


def _stable_rng(seed: int | str, game: str, index: int) -> random.Random:
    material = f"astral-arcade:v1:{seed}:{game}:{index}".encode("utf-8")
    digest = hashlib.sha256(material).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def generate_paradox_encounter(seed: int | str, index: int = 0) -> Encounter:
    """Build a temporal-order puzzle with exactly one contradictory archive record."""
    rng = _stable_rng(seed, "paradox", index)
    events = [f"E-{number:02d}" for number in rng.sample(range(1, 10), 4)]
    order = list(events)
    rng.shuffle(order)
    true_pairs = [(order[pos], order[pos + 1]) for pos in range(3)]
    false_pair = (order[1], order[0])
    false_statement = f"{false_pair[0]} occurred before {false_pair[1]}"
    statements = [
        f"{left} occurred before {right}"
        for left, right in true_pairs
    ] + [false_statement]
    rng.shuffle(statements)
    answer = false_statement
    options = tuple(statements)
    constraints = "\n".join(
        f"• {left} precedes {right}" for left, right in true_pairs
    )
    encounter = Encounter(
        encounter_id=f"PAR-{index + 1:02d}",
        game="paradox",
        prompt=(
            "TEMPORAL ORDER AUDIT\n"
            "The following causal constraints are verified:\n"
            f"{constraints}\n\n"
            "Which archive record contradicts the verified order?\n"
            + "\n".join(f"{chr(65 + pos)}. {value}" for pos, value in enumerate(options))
        ),
        answer=answer,
        options=options,
        explanation=f"The verified chain establishes the opposite ordering: {answer}.",
        observation_hint="Read the direction of each verified precedence relation.",
        reasoning_hint="A valid record must agree with the direction of the causal chain.",
        guidance_hint="The contradictory record reverses the first verified event pair.",
        mechanic="temporal_constraint_audit",
        metadata={"events": events, "verified_pairs": true_pairs},
    )
    encounter.validate()
    return encounter


def generate_fracture_encounter(seed: int | str, index: int = 0) -> Encounter:
    """Build an energy-routing puzzle with one uniquely overloaded crystal link."""
    rng = _stable_rng(seed, "fracture", index)
    limit = rng.randint(84, 112)
    loads = [rng.randint(max(20, limit - 42), limit - 1) for _ in range(3)]
    overloaded = rng.randint(limit + 4, limit + 35)
    values = loads + [overloaded]
    rng.shuffle(values)
    options = tuple(
        f"LINK {chr(65 + pos)} → {chr(70 + pos)} · LOAD {load} / LIMIT {limit}"
        for pos, load in enumerate(values)
    )
    answer_index = next(pos for pos, load in enumerate(values) if load == overloaded)
    answer = options[answer_index]
    rotate_index = next(pos for pos in range(4) if pos != answer_index)
    initial_angles = [120, 120, 120, 120]
    initial_angles[rotate_index] = 90
    encounter = Encounter(
        encounter_id=f"FRA-{index + 1:02d}",
        game="fracture",
        prompt=(
            "FRACTURE / ENERGY ROUTING\n"
            f"Reactor limit: {limit} units per link.\n"
            "Inspect the four active connections and isolate the only link "
            "that exceeds the reactor limit.\n"
            + "\n".join(f"{chr(65 + pos)}. {value}" for pos, value in enumerate(options))
        ),
        answer=answer,
        options=options,
        explanation=(
            f"{answer} exceeds the permitted load of {limit}; the other three "
            "connections remain within tolerance."
        ),
        observation_hint="Compare every link's load with the reactor limit.",
        reasoning_hint="A stable connection must not exceed the stated capacity.",
        guidance_hint="Find the single load greater than the limit; equality would still be valid.",
        mechanic="energy_capacity_isolation",
        metadata={"capacity": limit, "loads": values, "overloaded_index": answer_index, "rotate_index": rotate_index, "initial_angles": initial_angles, "target_angle": 120},
    )
    encounter.validate()
    return encounter


def adapt_legacy_encounter(game: str, payload: Iterable, index: int = 0) -> Encounter:
    """Wrap a legacy (prompt, answer, options, explanation) puzzle safely."""
    prompt, answer, options, explanation = payload
    options = tuple(str(value) for value in options)
    encounter = Encounter(
        encounter_id=f"{game.upper()}-{index + 1:02d}",
        game=game,
        prompt=str(prompt),
        answer=str(answer),
        options=options,
        explanation=str(explanation),
        observation_hint="Inspect the visible clues before choosing.",
        reasoning_hint="Compare the available choices against every stated rule.",
        guidance_hint="Eliminate choices that violate a stated constraint.",
        mechanic=f"{game}_legacy_adapter",
    )
    encounter.validate()
    return encounter


@dataclass
class ArcadeSession:
    """Single-owner encounter sequence with retry-safe state transitions."""

    game: str
    difficulty: str
    seed: str
    encounters: tuple[Encounter, ...]
    current_index: int = 0
    attempts: int = 0
    wrong_answers: int = 0
    correct_answers: int = 0
    hint_usage: dict[int, list[str]] = field(default_factory=dict)
    action_count: int = 0
    results: list[bool] = field(default_factory=list)
    finished: bool = False

    def __post_init__(self) -> None:
        self.difficulty = normalize_difficulty(self.difficulty)
        if len(self.encounters) != encounter_count(self.difficulty):
            raise ValueError("Session encounter count does not match its difficulty")
        if not self.encounters:
            raise ValueError("A session must contain at least one encounter")
        for encounter in self.encounters:
            encounter.validate()
            if encounter.game != self.game:
                raise ValueError("Session contains an encounter for another game")

    @property
    def current(self) -> Encounter | None:
        if self.finished or self.current_index >= len(self.encounters):
            return None
        return self.encounters[self.current_index]

    @property
    def progress(self) -> tuple[int, int]:
        return (self.current_index, len(self.encounters))

    def submit(self, answer: object) -> dict:
        """Record one attempt; incorrect answers preserve the current encounter."""
        if self.finished or self.current is None:
            return {"accepted": False, "reason": "session_finished", "finished": True}
        self.action_count += 1
        self.attempts += 1
        correct = normalize_answer(answer) == normalize_answer(self.current.answer)
        if not correct:
            self.wrong_answers += 1
            return {
                "accepted": True, "correct": False, "finished": False,
                "encounter_index": self.current_index,
                "progress": self.progress,
            }
        self.correct_answers += 1
        self.results.append(True)
        self.current_index += 1
        if self.current_index >= len(self.encounters):
            self.finished = True
        return {
            "accepted": True, "correct": True, "finished": self.finished,
            "encounter_index": self.current_index,
            "progress": self.progress,
        }

    def use_hint(self, tier: str) -> dict:
        tier = str(tier or "").strip().lower()
        if self.finished or self.current is None:
            return {"accepted": False, "reason": "session_finished"}
        if tier not in {"observation", "reasoning", "guidance"}:
            return {"accepted": False, "reason": "invalid_hint"}
        used = self.hint_usage.setdefault(self.current_index, [])
        if tier in used:
            return {"accepted": False, "reason": "hint_already_used"}
        used.append(tier)
        self.action_count += 1
        return {
            "accepted": True,
            "tier": tier,
            "text": getattr(self.current, f"{tier}_hint"),
            "hints_used": tuple(used),
        }

    def summary(self) -> dict:
        return {
            "game": self.game,
            "difficulty": self.difficulty,
            "seed": self.seed,
            "encounters_total": len(self.encounters),
            "encounters_completed": self.current_index,
            "attempts": self.attempts,
            "wrong_answers": self.wrong_answers,
            "correct_answers": self.correct_answers,
            "hints_used": sum(len(items) for items in self.hint_usage.values()),
            "hint_tiers": {index: tuple(items) for index, items in self.hint_usage.items()},
            "action_count": self.action_count,
            "finished": self.finished,
            "accuracy": (
                self.correct_answers / self.attempts if self.attempts else 0.0
            ),
        }


def build_session(game: str, difficulty: str, seed: int | str,
                  legacy_generators: dict[str, Callable] | None = None,
                  language: str = "en") -> ArcadeSession:
    """Build and validate a complete session before publishing it to Discord."""
    game = str(game or "").strip().lower()
    tier = normalize_difficulty(difficulty)
    count = encounter_count(tier)
    encounters = []
    for index in range(count):
        if game == "paradox":
            encounter = generate_paradox_encounter(seed, index)
        elif game == "fracture":
            encounter = generate_fracture_encounter(seed, index)
        elif game in {"cipher", "raid"}:
            generator = (legacy_generators or {}).get(game)
            if generator is None:
                raise ValueError(f"Missing legacy generator for {game}")
            legacy_tier = {
                "initiate": "easy", "adept": "medium", "expert": "hard",
                "master": "hard", "nightmare": "impossible",
                "impossible": "impossible",
            }[tier]
            encounter = adapt_legacy_encounter(
                game, generator(language, legacy_tier), index,
            )
        else:
            raise ValueError(f"Unknown Arcade game: {game}")
        encounters.append(encounter)
    return ArcadeSession(
        game=game, difficulty=tier, seed=str(seed),
        encounters=tuple(encounters),
    )
