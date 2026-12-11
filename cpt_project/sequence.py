"""Trial sequence generation for event-locked App CPT blocks."""

from __future__ import annotations

import random
from pathlib import Path

from .constants import APP_CONTROL, APP_EXPERIMENT, CITIES, MOUNTAINS
from .models import StimulusPools, TrialSpec

SEGMENT_SIZE = 100
APP_EVENT_BEFORE = 5
APP_EVENT_AFTER = 10
APP_EVENT_SPAN = APP_EVENT_BEFORE + 1 + APP_EVENT_AFTER
APP_EVENTS_PER_SEGMENT = 5
EVENT_OCCUPIED_TRIALS = APP_EVENTS_PER_SEGMENT * APP_EVENT_SPAN

STAGE_OFFSETS = {
    "baseline": range(-APP_EVENT_BEFORE, 0),
    "early": range(1, 4),
    "middle": range(4, 7),
    "late": range(7, APP_EVENT_AFTER + 1),
}


def distributable_count(total: int, weights: tuple[float, float, float]) -> list[int]:
    """Allocate an integer total using weights while preserving the requested total."""
    if total < 0:
        raise ValueError("total 不能为负数")
    raw = [total * weight for weight in weights]
    counts = [int(value) for value in raw]
    remainder = total - sum(counts)
    order = sorted(
        range(len(raw)),
        key=lambda index: (raw[index] - counts[index], -index),
        reverse=True,
    )
    for index in order[:remainder]:
        counts[index] += 1
    return counts


def segment_counts(segment_size: int) -> tuple[int, int, int]:
    if segment_size != SEGMENT_SIZE:
        raise ValueError("正式实验必须使用每段 100 个试次")
    return 90, 5, 5


def _cycle_image(
    candidates: tuple[Path, ...],
    last_image: Path | None,
    rng: random.Random,
) -> Path:
    valid = [path for path in candidates if path != last_image]
    if not valid:
        raise ValueError(f"图片不足以避免连续重复: {candidates[0]}")
    return rng.choice(valid)


def _random_composition(
    total: int,
    parts: int,
    rng: random.Random,
) -> list[int]:
    cuts = sorted(rng.randrange(parts) for _ in range(total))
    return [cuts.count(index) for index in range(parts)]


def _app_positions(rng: random.Random) -> tuple[list[int], list[int]]:
    # Six free regions: before the first event, four gaps, and after the last.
    free_chunks = _random_composition(
        SEGMENT_SIZE - EVENT_OCCUPIED_TRIALS,
        APP_EVENTS_PER_SEGMENT + 1,
        rng,
    )
    positions = [6 + free_chunks[0]]
    for index in range(1, APP_EVENTS_PER_SEGMENT):
        positions.append(positions[-1] + APP_EVENT_SPAN + free_chunks[index])

    occupied: set[int] = set()
    for position in positions:
        occupied.update(
            range(position - APP_EVENT_BEFORE, position + APP_EVENT_AFTER + 1)
        )
    free_positions = [
        trial_number
        for trial_number in range(1, SEGMENT_SIZE + 1)
        if trial_number not in occupied
    ]
    if len(free_positions) != SEGMENT_SIZE - EVENT_OCCUPIED_TRIALS:
        raise RuntimeError("App 事件窗口未正确占用 80 个试次")
    return positions, free_positions


def _choose_mountains(
    free_positions: list[int],
    rng: random.Random,
    previous_kind: str | None,
) -> list[int]:
    for _ in range(1000):
        selected = sorted(rng.sample(free_positions, 5))
        if any(right - left == 1 for left, right in zip(selected, selected[1:])):
            continue
        if previous_kind == MOUNTAINS and selected[0] == 1:
            continue
        return selected
    raise RuntimeError("无法在剩余试次中安排 5 个非连续山地试次")


def _segment_layout(
    segment_number: int,
    rng: random.Random,
    previous_kind: str | None,
) -> tuple[list[str], list[int | None], list[str]]:
    positions, free_positions = _app_positions(rng)
    mountains = _choose_mountains(free_positions, rng, previous_kind)
    kinds = [CITIES] * SEGMENT_SIZE
    event_ids: list[int | None] = [None] * SEGMENT_SIZE
    event_stages = [""] * SEGMENT_SIZE
    for event_index, position in enumerate(positions, start=1):
        event_id = (segment_number - 1) * APP_EVENTS_PER_SEGMENT + event_index
        event_ids[position - 1] = event_id
        event_stages[position - 1] = "t0"
        for stage, offsets in STAGE_OFFSETS.items():
            for offset in offsets:
                event_stages[position - 1 + offset] = stage
    if previous_kind == MOUNTAINS and mountains and mountains[0] == 1:
        raise RuntimeError("跨段山地连续")
    for position in mountains:
        kinds[position - 1] = MOUNTAINS
    return kinds, event_ids, event_stages


def build_trial_sequence(
    pools: StimulusPools,
    rng: random.Random,
    total_trials: int = 300,
    segment_size: int = SEGMENT_SIZE,
) -> list[TrialSpec]:
    """Build event-locked 100-trial blocks with five App events each."""
    if total_trials <= 0 or total_trials % SEGMENT_SIZE:
        raise ValueError("正式试次数必须是 100 的正整数倍")
    segment_counts(segment_size)
    if len(pools.app) < APP_EVENTS_PER_SEGMENT:
        raise ValueError("App 图片至少需要 5 张")

    app_kind = (
        APP_EXPERIMENT if pools.app_group == APP_EXPERIMENT else APP_CONTROL
    )
    trials: list[TrialSpec] = []
    last_image: Path | None = None
    previous_kind: str | None = None

    for segment in range(1, total_trials // SEGMENT_SIZE + 1):
        kinds, event_ids, event_stages = _segment_layout(
            segment,
            rng,
            previous_kind,
        )
        app_images = rng.sample(list(pools.app), APP_EVENTS_PER_SEGMENT)
        app_by_event = {
            event_index + 1: image
            for event_index, image in enumerate(app_images)
        }

        for local_index, (kind, event_id, stage) in enumerate(
            zip(kinds, event_ids, event_stages),
            start=1,
        ):
            if event_id is not None:
                kind = app_kind

            if kind == CITIES:
                candidates = pools.city
                stimulus_type = "Go"
                image = _cycle_image(candidates, last_image, rng)
            elif kind == MOUNTAINS:
                candidates = pools.mountain
                stimulus_type = "NoGo"
                image = _cycle_image(candidates, last_image, rng)
            else:
                stimulus_type = "App"
                local_event_id = (
                    event_id - (segment - 1) * APP_EVENTS_PER_SEGMENT
                    if event_id is not None
                    else None
                )
                if local_event_id is None:
                    raise RuntimeError("App 试次缺少事件编号")
                image = app_by_event[local_event_id]

            trial_index = (segment - 1) * SEGMENT_SIZE + local_index
            trials.append(
                TrialSpec(
                    trial_index=trial_index,
                    segment=segment,
                    segment_trial_index=local_index,
                    stimulus_kind=kind,
                    stimulus_type=stimulus_type,
                    stimulus_path=image,
                    app_event_id=event_id,
                    event_stage=stage,
                )
            )
            last_image = image
            previous_kind = kind

    validate_trial_sequence(
        trials,
        SEGMENT_SIZE,
        validate_distribution=True,
        validate_events=True,
    )
    return trials


def build_practice_sequence(
    pools: StimulusPools,
    rng: random.Random,
    total_trials: int = 20,
) -> list[TrialSpec]:
    if total_trials < 3:
        raise ValueError("练习模式至少需要 3 个试次")
    app_kind = (
        APP_EXPERIMENT if pools.app_group == APP_EXPERIMENT else APP_CONTROL
    )
    city_count, mountain_count, app_count = distributable_count(
        total_trials,
        (0.90, 0.05, 0.05),
    )
    kinds = (
        [CITIES] * city_count
        + [MOUNTAINS] * mountain_count
        + [app_kind] * app_count
    )
    rng.shuffle(kinds)

    trials: list[TrialSpec] = []
    last_image: Path | None = None
    for index, kind in enumerate(kinds, start=1):
        if kind == CITIES:
            candidates = pools.city
            stimulus_type = "Go"
        elif kind == MOUNTAINS:
            candidates = pools.mountain
            stimulus_type = "NoGo"
        else:
            candidates = pools.app
            stimulus_type = "App"
        image = _cycle_image(candidates, last_image, rng)
        trials.append(
            TrialSpec(
                trial_index=index,
                segment=1,
                segment_trial_index=index,
                stimulus_kind=kind,
                stimulus_type=stimulus_type,
                stimulus_path=image,
            )
        )
        last_image = image

    validate_trial_sequence(
        trials,
        len(trials),
        validate_distribution=False,
        validate_events=False,
    )
    return trials


def validate_trial_sequence(
    trials: list[TrialSpec],
    segment_size: int,
    validate_distribution: bool = True,
    validate_events: bool = True,
) -> None:
    if not trials:
        raise ValueError("试次序列为空")
    if any(
        trials[index].stimulus_path == trials[index - 1].stimulus_path
        for index in range(1, len(trials))
    ):
        raise ValueError("检测到连续重复图片")
    if any(
        trials[index].stimulus_kind == MOUNTAINS
        and trials[index - 1].stimulus_kind == MOUNTAINS
        for index in range(1, len(trials))
    ):
        raise ValueError("检测到连续山地试次")

    if not validate_distribution:
        return

    for segment in sorted({trial.segment for trial in trials}):
        segment_trials = [trial for trial in trials if trial.segment == segment]
        if len(segment_trials) != segment_size:
            continue
        counts = {
            kind: sum(trial.stimulus_kind == kind for trial in segment_trials)
            for kind in (CITIES, MOUNTAINS, "experiment", "control")
        }
        actual_app = counts["experiment"] + counts["control"]
        if (counts[CITIES], counts[MOUNTAINS], actual_app) != (90, 5, 5):
            raise ValueError(
                f"第 {segment} 段比例错误: "
                f"city={counts[CITIES]}, mountain={counts[MOUNTAINS]}, app={actual_app}"
            )
        if not validate_events:
            continue

        app_trials = [
            trial for trial in segment_trials if trial.stimulus_type == "App"
        ]
        positions = [trial.segment_trial_index for trial in app_trials]
        if len(positions) != 5:
            raise ValueError(f"第 {segment} 段 App 事件数不是 5")
        if positions[0] < 6 or positions[-1] > 90:
            raise ValueError(f"第 {segment} 段 App 出现位置越界")
        if any(right - left < APP_EVENT_SPAN for left, right in zip(positions, positions[1:])):
            raise ValueError(f"第 {segment} 段 App 事件间距或窗口重叠")
        if len({trial.stimulus_path for trial in app_trials}) != 5:
            raise ValueError(f"第 {segment} 段 App 图标未各出现一次")

        occupied = 0
        for position in positions:
            before = segment_trials[position - 6 : position - 1]
            after = segment_trials[position : position + 10]
            if any(trial.stimulus_kind != CITIES for trial in before + after):
                raise ValueError(f"第 {segment} 段 App 事件窗口包含非城市试次")
            occupied += APP_EVENT_SPAN
        if occupied != EVENT_OCCUPIED_TRIALS:
            raise ValueError(f"第 {segment} 段 App 事件窗口占用错误")

        free_trials = [
            trial
            for trial in segment_trials
            if not trial.event_stage
        ]
        free_city = sum(trial.stimulus_kind == CITIES for trial in free_trials)
        free_mountain = sum(
            trial.stimulus_kind == MOUNTAINS for trial in free_trials
        )
        if (len(free_trials), free_city, free_mountain) != (20, 15, 5):
            raise ValueError(
                f"第 {segment} 段剩余试次错误: "
                f"total={len(free_trials)}, city={free_city}, mountain={free_mountain}"
            )
