"""Session persistence and requested five-workbook export."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Mapping, Sequence

import pandas as pd

from .constants import (
    DEFAULT_WINDOW_SIZE,
    DEFAULT_WINDOW_STEP,
    GROUP_LABELS,
    SEGMENT_METRIC_FILES,
)
from .metrics import (
    compute_event_stage_metrics,
    compute_metrics,
    compute_sliding_window_metrics,
)
from .models import Participant, SessionContext

TRIAL_COLUMNS = [
    "trial_index",
    "segment",
    "segment_trial_index",
    "stimulus_type",
    "stimulus_kind",
    "stimulus_name",
    "stimulus_file",
    "response_key",
    "response_result",
    "responded",
    "rt_ms",
    "rt_s",
    "trial_start_time",
    "trial_end_time",
    "response_time",
    "correct",
    "error_type",
    "trial_duration_s",
    "app_event_id",
    "event_stage",
    "随机种子",
    "会话ID",
    "阶段",
    "组别",
    "编号",
    "姓名",
    "会话开始时间",
]


def safe_filename_part(value: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\\s]+', "_", str(value).strip())
    return cleaned or "unknown"


def make_session_id(
    participant_id: str,
    group: str,
    phase: str,
    now: datetime | None = None,
) -> str:
    timestamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S_%f")[:-3]
    return (
        f"{safe_filename_part(participant_id)}_{phase}_{group}_{timestamp}"
    )


def get_results_dir(data_dir: Path) -> Path:
    return data_dir / "results"


def get_raw_dir(data_dir: Path) -> Path:
    return data_dir / "raw_trials"


def ensure_data_dirs(data_dir: Path) -> tuple[Path, Path]:
    results_dir = get_results_dir(data_dir)
    raw_dir = get_raw_dir(data_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    return raw_dir, results_dir


def append_csv_rows(
    rows: Sequence[Mapping[str, object]],
    path: Path,
    unique_key: str | None = None,
) -> pd.DataFrame:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return _read_csv(path) if path.exists() and path.stat().st_size else pd.DataFrame()
    new_df = pd.DataFrame(rows)
    if path.exists():
        old_df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
        combined = pd.concat([old_df, new_df.astype(str)], ignore_index=True)
    else:
        combined = new_df
    if unique_key and unique_key in combined.columns:
        combined = combined.drop_duplicates(subset=[unique_key], keep="last")
    combined.to_csv(path, index=False, encoding="utf-8-sig")
    return combined


def session_summary(
    context: SessionContext,
    metrics: Mapping[str, object],
    configured_trials: int,
    started_at: str,
    completed: bool,
    raw_file: Path,
) -> dict[str, object]:
    return {
        "测试时间": started_at,
        "会话ID": context.session_id,
        "阶段": "练习" if context.phase == "practice" else "正式",
        "组别": GROUP_LABELS[context.group],
        "编号": context.participant.participant_id,
        "姓名": context.participant.name,
        "随机种子": context.random_seed,
        "试次数": metrics.get("total_trials", 0),
        "配置试次数": configured_trials,
        "完成状态": "完成" if completed else "中断",
        "正确率": metrics.get("accuracy", ""),
        "标准CPT正确率": metrics.get("primary_accuracy", ""),
        "击中Hit": metrics.get("hit", 0),
        "漏报Miss": metrics.get("miss", 0),
        "山地虚报FA": metrics.get("mountain_fa", 0),
        "山地正确拒绝CR": metrics.get("mountain_cr", 0),
        "App虚报FA": metrics.get("app_fa", 0),
        "App正确拒绝CR": metrics.get("app_cr", 0),
        "虚报率CER": metrics.get("cer", ""),
        "漏报率OER": metrics.get("oer", ""),
        "平均反应时MeanRT": metrics.get("mean_rt_ms", ""),
        "反应时标准差RTSD": metrics.get("rtsd_ms", ""),
        "反应时变异系数CV": metrics.get("rtcv", ""),
        "辨别力d'": metrics.get("d_prime", ""),
        "App错误按键率": metrics.get("app_false_alarm_rate", ""),
        "综合NoGo虚报率": metrics.get("combined_cer", ""),
        "综合辨别力d'": metrics.get("combined_d_prime", ""),
        "原始数据文件": str(raw_file),
    }


def window_summary_rows(
    context: SessionContext,
    rows: Sequence[Mapping[str, object]],
    started_at: str,
    window_size: int = DEFAULT_WINDOW_SIZE,
    window_step: int = DEFAULT_WINDOW_STEP,
) -> list[dict[str, object]]:
    summaries: list[dict[str, object]] = []
    for window_metrics in compute_sliding_window_metrics(
        rows,
        window_size=window_size,
        step=window_step,
    ):
        summaries.append(
            {
                "测试时间": started_at,
                "会话ID": context.session_id,
                "组别": GROUP_LABELS[context.group],
                "编号": context.participant.participant_id,
                "姓名": context.participant.name,
                "随机种子": context.random_seed,
                "窗口序号": window_metrics["window_index"],
                "窗口": window_metrics["window"],
                "窗口开始试次": window_metrics["window_start_trial"],
                "窗口结束试次": window_metrics["window_end_trial"],
                "窗口开始时间": window_metrics["window_start_time"],
                "窗口结束时间": window_metrics["window_end_time"],
                "试次数": window_metrics["total_trials"],
                "正确率": window_metrics["accuracy"],
                "标准CPT正确率": window_metrics["primary_accuracy"],
                "虚报率CER": window_metrics["cer"],
                "漏报率OER": window_metrics["oer"],
                "平均反应时MeanRT": window_metrics["mean_rt_ms"],
                "反应时标准差RTSD": window_metrics["rtsd_ms"],
                "反应时变异系数CV": window_metrics["rtcv"],
                "辨别力d'": window_metrics["d_prime"],
                "App错误按键率": window_metrics["app_false_alarm_rate"],
                "综合NoGo虚报率": window_metrics["combined_cer"],
                "综合辨别力d'": window_metrics["combined_d_prime"],
            }
        )
    return summaries


def event_stage_summary_rows(
    context: SessionContext,
    rows: Sequence[Mapping[str, object]],
    started_at: str,
) -> list[dict[str, object]]:
    if not any(row.get("event_stage") for row in rows):
        return []
    stage_labels = {
        "baseline": "基线",
        "early": "早期",
        "middle": "中期",
        "late": "晚期",
    }
    clue_label = "短视频" if context.group == "experiment" else "中性"

    def percent(value: object) -> float | str:
        if value in ("", None):
            return ""
        return round(float(value) * 100, 3)

    summaries: list[dict[str, object]] = []
    for stage_metrics in compute_event_stage_metrics(rows):
        summaries.append(
            {
                "测试时间": started_at,
                "会话ID": context.session_id,
                "线索": clue_label,
                "阶段": stage_labels[stage_metrics["阶段"]],
                "编号": context.participant.participant_id,
                "姓名": context.participant.name,
                "随机种子": context.random_seed,
                "Go数": stage_metrics["Go数"],
                "漏报数": stage_metrics["漏报数"],
                "有效正确Go": stage_metrics["有效正确Go"],
                "Mean RT": stage_metrics["Mean RT"],
                "RTSD": stage_metrics["RTSD"],
                "CV": stage_metrics["CV"],
                "OER": percent(stage_metrics["OER"]),
                "OER比例": stage_metrics["OER"],
                "ΔCV": stage_metrics["ΔCV"],
                "ΔMean RT": stage_metrics["ΔMean RT"],
                "ΔOER": percent(stage_metrics["ΔOER"]),
                "ΔOER比例": stage_metrics["ΔOER"],
            }
        )
    return summaries


def save_session(
    data_dir: Path,
    context: SessionContext,
    rows: Sequence[Mapping[str, object]],
    configured_trials: int,
    started_at: str,
    completed: bool,
) -> dict[str, Path]:
    raw_dir, results_dir = ensure_data_dirs(data_dir)
    raw_file = raw_dir / f"{context.session_id}_trials.csv"
    trial_df = pd.DataFrame(rows, columns=TRIAL_COLUMNS)
    trial_df.to_csv(raw_file, index=False, encoding="utf-8-sig")

    metrics = compute_metrics(rows)
    overall_row = session_summary(
        context,
        metrics,
        configured_trials,
        started_at,
        completed,
        raw_file,
    )
    if context.phase == "practice":
        practice_file = results_dir / "练习结果.csv"
        append_csv_rows([overall_row], practice_file, unique_key="会话ID")
        return {
            "raw": raw_file,
            "practice": practice_file,
        }

    overall_file = results_dir / "整体结果.csv"
    append_csv_rows([overall_row], overall_file, unique_key="会话ID")

    window_file = results_dir / "滑动窗口结果.csv"
    window_rows = window_summary_rows(context, rows, started_at)
    if window_rows:
        append_csv_rows(
            window_rows,
            window_file,
            unique_key=None,
        )

    event_file = results_dir / "事件锁定结果.csv"
    event_rows = event_stage_summary_rows(context, rows, started_at)
    if event_rows:
        append_csv_rows(
            event_rows,
            event_file,
            unique_key=None,
        )

    return {
        "raw": raw_file,
        "overall": overall_file,
        "windows": window_file,
        "event_locked": event_file,
    }


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"结果文件不存在: {path}")
    return pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)


def _metric_table(
    window_df: pd.DataFrame,
    metric_column: str,
    window_columns: list[str],
) -> pd.DataFrame:
    index_columns = ["编号", "姓名", "组别", "会话ID", "测试时间"]
    pivot = window_df.pivot_table(
        index=index_columns,
        columns="窗口",
        values=metric_column,
        aggfunc="last",
    ).reset_index()
    pivot.columns.name = None
    for column in window_columns:
        if column not in pivot.columns:
            pivot[column] = ""
    return pivot[index_columns + window_columns]


def export_five_metric_workbooks(
    data_dir: Path,
    export_dir: Path | None = None,
) -> list[Path]:
    """Export the five separately requested segment-metric Excel workbooks."""
    results_dir = get_results_dir(data_dir)
    window_df = _read_csv(results_dir / "滑动窗口结果.csv")
    window_df["_窗口序号"] = pd.to_numeric(
        window_df["窗口序号"],
        errors="coerce",
    )
    window_df = window_df.sort_values(
        ["测试时间", "编号", "_窗口序号"],
        ascending=[False, True, True],
    )
    window_columns = (
        window_df.drop_duplicates("窗口")
        .sort_values("_窗口序号")["窗口"]
        .tolist()
    )

    target = export_dir or results_dir / "Excel导出"
    target.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []

    for metric_key, filename in SEGMENT_METRIC_FILES.items():
        metric_column = {
            "mean_rt": "平均反应时MeanRT",
            "rtsd": "反应时标准差RTSD",
            "rtcv": "反应时变异系数CV",
            "cer": "虚报率CER",
            "oer": "漏报率OER",
        }[metric_key]
        table = _metric_table(window_df, metric_column, window_columns)
        output = target / filename
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            table.to_excel(writer, sheet_name="滑动窗口", index=False)
            if metric_key == "cer":
                app_table = _metric_table(
                    window_df,
                    "App错误按键率",
                    window_columns,
                )
                combined_table = _metric_table(
                    window_df,
                    "综合NoGo虚报率",
                    window_columns,
                )
                app_table.to_excel(writer, sheet_name="App干扰", index=False)
                combined_table.to_excel(writer, sheet_name="综合NoGo", index=False)
        outputs.append(output)
    return outputs
