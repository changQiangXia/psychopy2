"""Print formal-session summaries and export the five metric workbooks."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .storage import export_five_metric_workbooks, get_results_dir


def manager_center(data_dir: Path, export: bool = False) -> list[Path]:
    """Show saved formal results and optionally write the five Excel files."""
    results_dir = get_results_dir(data_dir)
    overall_file = results_dir / "整体结果.csv"
    window_file = results_dir / "滑动窗口结果.csv"
    event_file = results_dir / "事件锁定结果.csv"

    if overall_file.exists():
        overall = pd.read_csv(overall_file, encoding="utf-8-sig")
        formal = overall[overall["阶段"] == "正式"] if "阶段" in overall else overall
        print(f"正式会话数: {len(formal)}")
        if not formal.empty:
            columns = [
                column
                for column in (
                    "编号",
                    "姓名",
                    "组别",
                    "完成状态",
                    "正确率",
                    "虚报率CER",
                    "漏报率OER",
                    "平均反应时MeanRT",
                )
                if column in formal.columns
            ]
            print(formal[columns].to_string(index=False))
    else:
        print(f"尚无正式结果: {overall_file}")

    if event_file.exists():
        events = pd.read_csv(event_file, encoding="utf-8-sig")
        print(f"事件锁定汇总行数: {len(events)}")
        columns = [
            column
            for column in (
                "编号",
                "线索",
                "阶段",
                "Go数",
                "漏报数",
                "Mean RT",
                "RTSD",
                "CV",
                "OER",
            )
            if column in events.columns
        ]
        if not events.empty:
            print(events[columns].to_string(index=False))

    outputs: list[Path] = []
    if export and window_file.exists():
        outputs = export_five_metric_workbooks(data_dir)
        print("已生成 5 个滑动窗口指标 Excel:")
        for path in outputs:
            print(f"- {path}")
        if event_file.exists():
            print(f"事件锁定结果: {event_file}")
    elif export:
        print(f"尚无滑动窗口结果，无法导出: {window_file}")
    return outputs
