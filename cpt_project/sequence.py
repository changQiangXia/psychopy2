"""Trial sequence generation and validation."""

from __future__ import annotations

import random
from pathlib import Path

from .constants import (
    APP_CONTROL,
    APP_EXPERIMENT,
    CITIES,
    DEFAULT_SEGMENT_SIZE,
    MOUNTAINS,
)
from .models import StimulusPools, TrialSpec

BLOCK_SIZE = 10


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
    if segment_size < 20:
        raise ValueError("每段至少需要 20 个试次，才能覆盖三类刺激")
    if segment_size % BLOCK_SIZE:
        raise ValueError("每段试次数必须是 10 的倍数")
    city, mountain, app = distributable_count(
        segment_size,
        (0.90, 0.05, 0.05),
    )
    return city, mountain, app


def _block_kinds(
    app_kind: str,
    block_count: int,
    mountain_blocks: int,
    app_blocks: int,
    rng: random.Random,
) -> list[str]:
    if mountain_blocks + app_blocks != block_count:
        raise ValueError("非 Go 块数量必须等于 10 试次块总数")
    non_go_kinds = [MOUNTAINS] * mountain_blocks + [app_kind] * app_blocks
    rng.shuffle(non_go_kinds)

    kinds: list[str] = []
    for non_go_kind in non_go_kinds:
        block = [CITIES] * (BLOCK_SIZE - 1) + [non_go_kind]
        rng.shuffle(block)
        kinds.extend(block)
    return kinds


def _cycle_images(
    candidates: tuple[Path, ...],
    count: int,
    last_image: Path | None,
    rng: random.Random,
) -> list[Path]:
    if count == 0:
        return []
    if len(candidates) == 1 and count > 1:
        raise ValueError(f"图片不足以避免连续重复: {candidates[0]}")

    selected: list[Path] = []
    for _ in range(count):
        valid = [path for path in candidates if path != last_image]
        image = rng.choice(valid)
        selected.append(image)
        last_image = image
    return selected


def build_trial_sequence(
    pools: StimulusPools,
    rng: random.Random,
    total_trials: int = 300,
    segment_size: int = DEFAULT_SEGMENT_SIZE,
) -> list[TrialSpec]:
    """Build exact 90/5/5 blocks and avoid repeating the same image twice."""
    if total_trials <= 0:
        raise ValueError("正式试次数必须大于 0")
    if segment_size <= 0:
        raise ValueError("分段大小必须大于 0")
    if total_trials % segment_size:
        raise ValueError("正式试次数必须能被分段大小整除")

    app_kind = (
        APP_EXPERIMENT if pools.app_group == APP_EXPERIMENT else APP_CONTROL
    )
    _, mountain_count, app_count = segment_counts(segment_size)
    trials: list[TrialSpec] = []
    last_image: Path | None = None
    trial_index = 0

    for segment in range(1, total_trials // segment_size + 1):
        kinds = _block_kinds(
            app_kind=app_kind,
            block_count=segment_size // BLOCK_SIZE,
            mountain_blocks=mountain_count,
            app_blocks=app_count,
            rng=rng,
        )

        for local_index, kind in enumerate(kinds, start=1):
            trial_index += 1
            if kind == CITIES:
                candidates = pools.city
                stimulus_type = "Go"
            elif kind == MOUNTAINS:
                candidates = pools.mountain
                stimulus_type = "NoGo"
            else:
                candidates = pools.app
                stimulus_type = "App"

            image = _cycle_images(candidates, 1, last_image, rng)[0]
            trials.append(
                TrialSpec(
                    trial_index=trial_index,
                    segment=segment,
                    segment_trial_index=local_index,
                    stimulus_kind=kind,
                    stimulus_type=stimulus_type,
                    stimulus_path=image,
                )
            )
            last_image = image

    validate_trial_sequence(trials, segment_size)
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
    if total_trials % BLOCK_SIZE == 0:
        block_count = total_trials // BLOCK_SIZE
        if total_trials >= 20:
            _, mountain_count, app_count = segment_counts(total_trials)
        else:
            mountain_count = 1
            app_count = 0
        kinds = _block_kinds(
            app_kind,
            block_count,
            mountain_count,
            app_count,
            rng,
        )
    else:
        city, mountain, app = distributable_count(
            total_trials,
            (0.90, 0.05, 0.05),
        )
        kinds = [CITIES] * city + [MOUNTAINS] * mountain + [app_kind] * app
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
        image = _cycle_images(candidates, 1, last_image, rng)[0]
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
        validate_distribution=(
            total_trials >= 20 and total_trials % BLOCK_SIZE == 0
        ),
    )
    return trials


def validate_trial_sequence(
    trials: list[TrialSpec],
    segment_size: int,
    validate_distribution: bool = True,
) -> None:
    if not trials:
        raise ValueError("试次序列为空")
    if any(trials[index].stimulus_path == trials[index - 1].stimulus_path for index in range(1, len(trials))):
        raise ValueError("检测到连续重复图片")

    if len(trials) % BLOCK_SIZE == 0:
        for block_start in range(0, len(trials), BLOCK_SIZE):
            block = trials[block_start : block_start + BLOCK_SIZE]
            non_go_count = sum(trial.stimulus_kind != CITIES for trial in block)
            if non_go_count != 1:
                raise ValueError(
                    f"第 {block_start // BLOCK_SIZE + 1} 个 10 试次块"
                    f"包含 {non_go_count} 个非 Go 刺激"
                )

    for segment in sorted({trial.segment for trial in trials}):
        segment_trials = [trial for trial in trials if trial.segment == segment]
        is_formal = validate_distribution and len(segment_trials) == segment_size
        counts = {
            kind: sum(trial.stimulus_kind == kind for trial in segment_trials)
            for kind in (CITIES, MOUNTAINS, "experiment", "control")
        }
        if is_formal:
            expected_city, expected_mountain, expected_app = segment_counts(segment_size)
            actual_app = counts["experiment"] + counts["control"]
            if (counts[CITIES], counts[MOUNTAINS], actual_app) != (
                expected_city,
                expected_mountain,
                expected_app,
            ):
                raise ValueError(
                    f"第 {segment} 段比例错误: "
                    f"city={counts[CITIES]}, mountain={counts[MOUNTAINS]}, app={actual_app}"
                )

        # A 90% city rate makes category-level alternation mathematically
        # impossible. Image-level repetition is enforced above instead.
