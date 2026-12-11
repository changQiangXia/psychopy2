"""Data models shared by the experiment, metrics and storage layers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Participant:
    participant_id: str
    name: str

    def __post_init__(self) -> None:
        if not str(self.participant_id).strip():
            raise ValueError("participant_id 不能为空")
        if not str(self.name).strip():
            raise ValueError("name 不能为空")


@dataclass(frozen=True)
class StimulusPools:
    city: tuple[Path, ...]
    mountain: tuple[Path, ...]
    app: tuple[Path, ...]
    app_group: str


@dataclass(frozen=True)
class TrialSpec:
    trial_index: int
    segment: int
    segment_trial_index: int
    stimulus_kind: str
    stimulus_type: str
    stimulus_path: Path
    app_event_id: int | None = None
    event_stage: str = ""


@dataclass(frozen=True)
class SessionContext:
    participant: Participant
    group: str
    session_id: str
    phase: str = "formal"
    random_seed: int | None = None


@dataclass(frozen=True)
class SessionResult:
    paths: dict[str, Path]
    completed: bool
