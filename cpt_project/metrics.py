"""Behavioral metrics for Grad-CPT sessions."""

from __future__ import annotations

from collections import defaultdict
from statistics import NormalDist, mean, pstdev, stdev
from typing import Iterable, Mapping, Sequence

from .constants import CITIES, MOUNTAINS


def classify_response(stimulus_kind: str, responded: bool) -> tuple[str, int, str]:
    if stimulus_kind == CITIES:
        if responded:
            return "Hit", 1, ""
        return "Miss", 0, "omission"
    if responded:
        return "FA", 0, "commission"
    return "CR", 1, ""


def _as_int(value: object, default: int = 0) -> int:
    if value in ("", None):
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _extract_rt_ms(row: Mapping[str, object]) -> float | None:
    rt_ms = row.get("rt_ms", "")
    if rt_ms not in ("", None):
        try:
            return float(rt_ms)
        except (TypeError, ValueError):
            return None
    rt_s = row.get("rt_s", "")
    if rt_s in ("", None):
        return None
    try:
        return float(rt_s) * 1000.0
    except (TypeError, ValueError):
        return None


def _rate(numerator: int, denominator: int) -> float | None:
    return None if denominator == 0 else round(numerator / denominator, 6)


def _clamp_rate(rate: float | None, trials: int) -> float | None:
    if trials <= 0 or rate is None:
        return None
    epsilon = 0.5 / trials
    return min(max(rate, epsilon), 1.0 - epsilon)


def _d_prime(hit_rate: float | None, false_alarm_rate: float | None) -> float | None:
    if hit_rate is None or false_alarm_rate is None:
        return None
    normal = NormalDist()
    return round(normal.inv_cdf(hit_rate) - normal.inv_cdf(false_alarm_rate), 6)


def _round_or_blank(value: float | None, digits: int = 6) -> float | str:
    return "" if value is None else round(value, digits)


def compute_metrics(rows: Sequence[Mapping[str, object]]) -> dict[str, object]:
    """Compute primary city-vs-mountain CPT metrics plus app-distractor metrics."""
    if not rows:
        return {
            "total_trials": 0,
            "correct_trials": 0,
            "accuracy": "",
            "primary_accuracy": "",
            "hit": 0,
            "miss": 0,
            "mountain_fa": 0,
            "mountain_cr": 0,
            "app_fa": 0,
            "app_cr": 0,
            "cer": "",
            "oer": "",
            "mean_rt_ms": "",
            "rtsd_ms": "",
            "rtcv": "",
            "d_prime": "",
            "app_false_alarm_rate": "",
            "combined_cer": "",
            "combined_d_prime": "",
        }

    city_rows = [row for row in rows if row.get("stimulus_kind") == CITIES]
    mountain_rows = [row for row in rows if row.get("stimulus_kind") == MOUNTAINS]
    app_rows = [
        row
        for row in rows
        if row.get("stimulus_kind") not in (CITIES, MOUNTAINS)
    ]

    hit = sum(_as_int(row.get("responded")) == 1 for row in city_rows)
    miss = len(city_rows) - hit
    mountain_fa = sum(_as_int(row.get("responded")) == 1 for row in mountain_rows)
    mountain_cr = len(mountain_rows) - mountain_fa
    app_fa = sum(_as_int(row.get("responded")) == 1 for row in app_rows)
    app_cr = len(app_rows) - app_fa

    correct_trials = hit + mountain_cr + app_cr
    primary_total = len(city_rows) + len(mountain_rows)
    primary_correct = hit + mountain_cr
    accuracy = _rate(correct_trials, len(rows))
    primary_accuracy = _rate(primary_correct, primary_total)

    cer = _rate(mountain_fa, len(mountain_rows))
    oer = _rate(miss, len(city_rows))
    app_false_alarm_rate = _rate(app_fa, len(app_rows))
    combined_fa = mountain_fa + app_fa
    combined_nogo = len(mountain_rows) + len(app_rows)
    combined_cer = _rate(combined_fa, combined_nogo)

    hit_rate = _rate(hit, len(city_rows))
    mountain_fa_rate = _rate(mountain_fa, len(mountain_rows))
    combined_fa_rate = _rate(combined_fa, combined_nogo)
    d_prime = _d_prime(
        _clamp_rate(hit_rate, len(city_rows)),
        _clamp_rate(mountain_fa_rate, len(mountain_rows)),
    )
    combined_d_prime = _d_prime(
        _clamp_rate(hit_rate, len(city_rows)),
        _clamp_rate(combined_fa_rate, combined_nogo),
    )

    correct_rt_ms = [
        rt_ms
        for row in city_rows
        if _as_int(row.get("responded")) == 1
        for rt_ms in [_extract_rt_ms(row)]
        if rt_ms is not None
    ]
    mean_rt_ms = mean(correct_rt_ms) if correct_rt_ms else None
    rtsd_ms = (
        pstdev(correct_rt_ms)
        if len(correct_rt_ms) >= 2
        else (0.0 if len(correct_rt_ms) == 1 else None)
    )
    rtcv = (
        rtsd_ms / mean_rt_ms
        if rtsd_ms is not None and mean_rt_ms not in (None, 0)
        else None
    )

    return {
        "total_trials": len(rows),
        "correct_trials": correct_trials,
        "accuracy": _round_or_blank(accuracy),
        "primary_accuracy": _round_or_blank(primary_accuracy),
        "hit": hit,
        "miss": miss,
        "mountain_fa": mountain_fa,
        "mountain_cr": mountain_cr,
        "app_fa": app_fa,
        "app_cr": app_cr,
        "cer": _round_or_blank(cer),
        "oer": _round_or_blank(oer),
        "mean_rt_ms": _round_or_blank(mean_rt_ms, 3),
        "rtsd_ms": _round_or_blank(rtsd_ms, 3),
        "rtcv": _round_or_blank(rtcv),
        "d_prime": _round_or_blank(d_prime),
        "app_false_alarm_rate": _round_or_blank(app_false_alarm_rate),
        "combined_cer": _round_or_blank(combined_cer),
        "combined_d_prime": _round_or_blank(combined_d_prime),
    }


def compute_segment_metrics(
    rows: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    grouped: dict[int, list[Mapping[str, object]]] = defaultdict(list)
    for row in rows:
        grouped[_as_int(row.get("segment"), 1)].append(row)

    results: list[dict[str, object]] = []
    for segment in sorted(grouped):
        segment_rows = grouped[segment]
        metrics = compute_metrics(segment_rows)
        segment_start = min(
            (
                str(row["trial_start_time"])
                for row in segment_rows
                if row.get("trial_start_time")
            ),
            default="",
        )
        segment_end = max(
            (
                str(row["trial_end_time"])
                for row in segment_rows
                if row.get("trial_end_time")
            ),
            default="",
        )
        results.append(
            {
                "segment": segment,
                "segment_start_time": segment_start,
                "segment_end_time": segment_end,
                **metrics,
            }
        )
    return results


def compute_sliding_window_metrics(
    rows: Sequence[Mapping[str, object]],
    window_size: int = 100,
    step: int = 1,
) -> list[dict[str, object]]:
    """Compute overlapping windows such as 1-100, 2-101, ... 201-300."""
    if window_size <= 0 or step <= 0:
        raise ValueError("window_size 和 step 必须大于 0")
    if len(rows) < window_size:
        return []

    ordered_rows = sorted(
        rows,
        key=lambda row: _as_int(row.get("trial_index"), 1),
    )
    results: list[dict[str, object]] = []
    last_start = len(ordered_rows) - window_size
    for start_index in range(0, last_start + 1, step):
        window_rows = ordered_rows[start_index : start_index + window_size]
        start_trial = _as_int(window_rows[0].get("trial_index"), start_index + 1)
        end_trial = _as_int(
            window_rows[-1].get("trial_index"),
            start_index + window_size,
        )
        metrics = compute_metrics(window_rows)
        results.append(
            {
                "window_index": len(results) + 1,
                "window": f"{start_trial}-{end_trial}",
                "window_start_trial": start_trial,
                "window_end_trial": end_trial,
                "window_start_time": str(
                    window_rows[0].get("trial_start_time", "")
                ),
                "window_end_time": str(
                    window_rows[-1].get("trial_end_time", "")
                ),
                **metrics,
            }
        )
    return results


def compute_event_stage_metrics(
    rows: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    """Aggregate city Go outcomes for event-locked baseline/early/middle/late."""
    stage_order = ("baseline", "early", "middle", "late")
    results: list[dict[str, object]] = []
    baseline_cv: float | None = None
    baseline_rt: float | None = None
    baseline_oer: float | None = None

    for stage in stage_order:
        stage_rows = [
            row
            for row in rows
            if row.get("event_stage") == stage
            and row.get("stimulus_kind") == CITIES
        ]
        go_count = len(stage_rows)
        miss_count = sum(
            _as_int(row.get("responded")) == 0 for row in stage_rows
        )
        correct_rts_ms = [
            rt_ms
            for row in stage_rows
            if _as_int(row.get("responded")) == 1
            for rt_ms in [_extract_rt_ms(row)]
            if rt_ms is not None
        ]
        mean_rt_ms = mean(correct_rts_ms) if correct_rts_ms else None
        rtsd_ms = (
            stdev(correct_rts_ms)
            if len(correct_rts_ms) >= 2
            else (0.0 if len(correct_rts_ms) == 1 else None)
        )
        cv = (
            rtsd_ms / mean_rt_ms
            if mean_rt_ms not in (None, 0) and rtsd_ms is not None
            else None
        )
        oer = _rate(miss_count, go_count)

        if stage == "baseline":
            baseline_cv = cv
            baseline_rt = mean_rt_ms
            baseline_oer = oer

        results.append(
            {
                "阶段": stage,
                "Go数": go_count,
                "漏报数": miss_count,
                "有效正确Go": len(correct_rts_ms),
                "Mean RT": _round_or_blank(mean_rt_ms, 3),
                "RTSD": _round_or_blank(rtsd_ms, 3),
                "CV": _round_or_blank(cv),
                "OER": _round_or_blank(oer),
                "ΔCV": _round_or_blank(
                    cv - baseline_cv
                    if cv is not None and baseline_cv is not None
                    else None
                ),
                "ΔMean RT": _round_or_blank(
                    mean_rt_ms - baseline_rt
                    if mean_rt_ms is not None and baseline_rt is not None
                    else None,
                    3,
                ),
                "ΔOER": _round_or_blank(
                    oer - baseline_oer
                    if oer is not None and baseline_oer is not None
                    else None
                ),
            }
        )
    return results
