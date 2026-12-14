"""PsychoPy runtime for practice and formal Grad-CPT sessions."""

from __future__ import annotations

import random
import sys
import time
from argparse import Namespace
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from statistics import mean, pstdev
from typing import Sequence

import pyglet.canvas
from psychopy import core, event, gui, logging as psychopy_logging, visual
from psychopy.visual.textbox2 import allFonts

from .constants import (
    APP_CONTROL,
    APP_EXPERIMENT,
    GROUP_LABELS,
    STIMULUS_KIND_LABELS,
)
from .materials import load_stimulus_pools
from .metrics import compute_metrics, classify_response
from .models import (
    Participant,
    SessionContext,
    SessionResult,
    StimulusPools,
    TrialSpec,
)
from .sequence import build_practice_sequence, build_trial_sequence
from .storage import make_session_id, save_session

PRACTICE_FEEDBACK_DURATION = 0.35
STIMULUS_WIDTH_RATIO = 0.34
STIMULUS_HEIGHT_RATIO = 0.36
STIMULUS_CONTRAST = 0.65


class ExperimentAborted(Exception):
    """Raised when the participant presses Escape."""


def info_dialog(title: str, message: str) -> None:
    dialog = gui.Dlg(title=title)
    dialog.addText(message)
    dialog.show()


def error_dialog(message: str) -> None:
    info_dialog("错误", message)


@lru_cache(maxsize=1)
def ui_font_name() -> str:
    available = {
        name.casefold(): name
        for name in allFonts.getFontFamilyNames()
    }
    if sys.platform == "win32":
        candidates = (
            "Microsoft YaHei UI",
            "Microsoft YaHei",
            "SimHei",
            "Arial Unicode MS",
            "Noto Sans CJK SC",
        )
    elif sys.platform == "darwin":
        candidates = (
            "Hiragino Sans GB",
            "Heiti SC",
            "Heiti TC",
            "Songti SC",
            "Arial Unicode MS",
            "Noto Serif CJK SC",
        )
    else:
        candidates = (
            "Noto Sans CJK SC",
            "Noto Sans CJK JP",
            "WenQuanYi Zen Hei",
            "Arial Unicode MS",
            "Noto Serif CJK SC",
        )

    for candidate in candidates:
        matched = available.get(candidate.casefold())
        if matched:
            return matched
    return "Arial"


def wall_timestamp(seconds: float | None = None) -> str:
    if seconds is None:
        seconds = time.time()
    return datetime.fromtimestamp(seconds).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def get_screen_size(screen_index: int) -> tuple[int, int]:
    screens = pyglet.canvas.get_display().get_screens()
    if screen_index < 0 or screen_index >= len(screens):
        raise ValueError(
            f"显示器编号 {screen_index} 不存在；可用范围是 0 到 {len(screens) - 1}"
        )
    screen = screens[screen_index]
    return int(screen.width), int(screen.height)


def get_windowed_size(screen_index: int) -> list[int]:
    screen_width, screen_height = get_screen_size(screen_index)
    return [
        min(1280, max(1, screen_width - 80)),
        min(720, max(1, screen_height - 100)),
    ]


def get_text_wrap_width(win: visual.Window) -> float:
    window_width, window_height = [max(1, int(value)) for value in win.size]
    aspect_ratio = window_width / window_height
    return min(1.2, max(0.5, aspect_ratio * 0.90))


def create_window(windowed: bool, screen_index: int = 0) -> visual.Window:
    kwargs = {
        "size": (
            get_windowed_size(screen_index)
            if windowed
            else [1280, 720]
        ),
        "fullscr": not windowed,
        "screen": screen_index,
        "color": "black",
        "units": "height",
        "useFBO": False,
    }
    previous_level = psychopy_logging.console.level
    psychopy_logging.console.setLevel(psychopy_logging.ERROR)
    try:
        win = visual.Window(**kwargs)
    finally:
        psychopy_logging.console.setLevel(previous_level)
    return win


def show_text(
    win: visual.Window,
    message: str,
    wait_keys: Sequence[str] = ("space",),
) -> None:
    visual.TextStim(
        win=win,
        text=message,
        color="white",
        font=ui_font_name(),
        height=0.035,
        wrapWidth=get_text_wrap_width(win),
        alignText="left",
        pos=(0, 0),
    ).draw()
    win.flip()
    keys = event.waitKeys(keyList=list(wait_keys) + ["escape"])
    if keys and keys[0] == "escape":
        raise ExperimentAborted("被试按下 ESC")


def image_size(win: visual.Window, _path: Path) -> tuple[int, int]:
    """Return one fixed display size for every stimulus class."""
    window_width, window_height = [max(1, int(value)) for value in win.size]
    diameter = max(
        1,
        round(
            min(
                window_width * STIMULUS_WIDTH_RATIO,
                window_height * STIMULUS_HEIGHT_RATIO,
            )
        ),
    )
    return diameter, diameter


def preload_stimuli(
    win: visual.Window,
    pools: StimulusPools,
) -> dict[Path, visual.ImageStim]:
    stimulus_cache: dict[Path, visual.ImageStim] = {}
    for path in sorted({*pools.city, *pools.mountain, *pools.app}):
        stimulus_cache[path] = visual.ImageStim(
            win=win,
            image=str(path),
            units="pix",
            size=image_size(win, path),
            mask="raisedCos",
            maskParams={"fringeWidth": 0.02},
            texRes=512,
            interpolate=True,
            contrast=STIMULUS_CONTRAST,
        )
    return stimulus_cache


def show_feedback(
    win: visual.Window,
    correct: int,
    background_image: visual.ImageStim,
    duration: float = PRACTICE_FEEDBACK_DURATION,
) -> None:
    font_name = ui_font_name()
    if font_name == "Arial":
        label = "CORRECT" if correct else "WRONG"
    else:
        label = "正确" if correct else "错误"
    feedback = visual.TextStim(
        win=win,
        text=label,
        color="lime" if correct else "red",
        font=font_name,
        height=0.05,
        pos=(0, -0.4),
        alignText="center",
    )
    clock = core.Clock()
    background_image.opacity = 0.35
    while clock.getTime() < duration:
        background_image.draw()
        feedback.draw()
        win.flip()
        if "escape" in (event.getKeys(keyList=["escape"]) or []):
            raise ExperimentAborted("被试按下 ESC")


def run_trial(
    win: visual.Window,
    previous_image: visual.ImageStim | None,
    current_image: visual.ImageStim,
    trial: TrialSpec,
    response_key: str,
    trial_duration: float,
    fade_duration: float,
    show_practice_feedback: bool = False,
) -> dict[str, object]:
    event.clearEvents(eventType="keyboard")
    trial_clock = core.Clock()
    responded = False
    response_key_name = ""
    rt_s: float | None = None
    response_abs: float | None = None
    trial_start_abs: dict[str, float | None] = {"value": None}

    def mark_start() -> None:
        trial_start_abs["value"] = time.time()

    first_frame = True
    while True:
        elapsed = 0.0 if first_frame else trial_clock.getTime()
        if not first_frame and elapsed >= trial_duration:
            break

        if elapsed <= fade_duration:
            alpha = min(
                1.0,
                max(0.0, elapsed / fade_duration if fade_duration else 1.0),
            )
            if previous_image is not None:
                previous_image.opacity = 1.0 - alpha
                previous_image.draw()
            current_image.opacity = alpha
        else:
            current_image.opacity = 1.0

        current_image.draw()
        if first_frame:
            win.callOnFlip(trial_clock.reset)
            win.callOnFlip(mark_start)
            first_frame = False
        win.flip()

        keys = event.getKeys(
            keyList=[response_key, "escape"],
            timeStamped=trial_clock,
        )
        for key_name, key_time in keys:
            if key_name == "escape":
                raise ExperimentAborted("被试按下 ESC")
            if not responded and key_name == response_key:
                responded = True
                response_key_name = "Space" if key_name == "space" else key_name
                rt_s = float(key_time)
                if trial_start_abs["value"] is not None:
                    response_abs = trial_start_abs["value"] + rt_s

    response_result, correct, error_type = classify_response(
        trial.stimulus_kind,
        responded,
    )
    trial_start_abs_value = trial_start_abs["value"]
    trial_end_abs = (
        None
        if trial_start_abs_value is None
        else trial_start_abs_value + trial_clock.getTime()
    )

    if show_practice_feedback:
        show_feedback(win, correct, current_image)

    return {
        "trial_index": trial.trial_index,
        "segment": trial.segment,
        "segment_trial_index": trial.segment_trial_index,
        "stimulus_type": trial.stimulus_type,
        "stimulus_kind": trial.stimulus_kind,
        "stimulus_name": STIMULUS_KIND_LABELS.get(
            trial.stimulus_kind,
            trial.stimulus_kind,
        ),
        "stimulus_file": trial.stimulus_path.name,
        "response_key": response_key_name,
        "response_result": response_result,
        "responded": int(responded),
        "rt_ms": "" if rt_s is None else round(rt_s * 1000, 3),
        "rt_s": "" if rt_s is None else round(rt_s, 6),
        "trial_start_time": (
            "" if trial_start_abs_value is None else wall_timestamp(trial_start_abs_value)
        ),
        "trial_end_time": (
            "" if trial_end_abs is None else wall_timestamp(trial_end_abs)
        ),
        "response_time": (
            "" if response_abs is None else wall_timestamp(response_abs)
        ),
        "correct": correct,
        "error_type": error_type,
        "trial_duration_s": trial_duration,
        "app_event_id": trial.app_event_id,
        "event_stage": trial.event_stage,
    }


def run_session(
    material_root: Path,
    participant: Participant,
    group: str,
    phase: str,
    args: Namespace,
    rng: random.Random,
    seed: int | None = None,
) -> SessionResult:
    pools = load_stimulus_pools(material_root, group)
    if phase == "practice":
        trials = build_practice_sequence(pools, rng, args.practice_trials)
        configured_trials = args.practice_trials
        title = "练习模式"
    else:
        trials = build_trial_sequence(
            pools,
            rng,
            args.formal_trials,
            args.segment_size,
        )
        configured_trials = args.formal_trials
        title = "正式测试"

    session_id = make_session_id(participant.participant_id, group, phase)
    context = SessionContext(
        participant=participant,
        group=group,
        session_id=session_id,
        phase=phase,
        random_seed=seed,
    )
    win = create_window(args.windowed, getattr(args, "screen", 0))
    stimulus_cache: dict[Path, visual.ImageStim] = {}
    rows: list[dict[str, object]] = []
    previous_image: visual.ImageStim | None = None
    completed = True
    started_at = wall_timestamp()
    try:
        # Present the window immediately while textures are initialized.
        win.flip()
        window_handle = getattr(win, "winHandle", None)
        activate = getattr(window_handle, "activate", None)
        if callable(activate):
            activate()
        visual.TextStim(
            win=win,
            text="Loading...",
            color="white",
            font="Arial",
            height=0.025,
        ).draw()
        win.flip()
        stimulus_cache = preload_stimuli(win, pools)
        phase_title_en = "Practice" if phase == "practice" else "Formal test"
        if ui_font_name() == "Arial":
            intro = (
                f"{phase_title_en} ({group})\n\n"
                f"Trials: {len(trials)}; duration: {args.trial_duration:.2f} s.\n"
                f"Press {args.response_key.upper()} for city images.\n"
                "Do not respond to mountain or App images.\n\n"
                "Press Space to start; press ESC to stop."
            )
        else:
            intro = (
                f"{title}（{GROUP_LABELS[group]}）\n\n"
                f"共 {len(trials)} 个试次，每试次 {args.trial_duration:.2f} 秒。\n"
                f"城市图片按 {args.response_key.upper()}；"
                "山地图片和 App 图片均不按键。\n\n"
                "按空格开始，按 ESC 可中止。"
            )
        show_text(win, intro)

        for trial in trials:
            row = run_trial(
                win=win,
                previous_image=previous_image,
                current_image=stimulus_cache[trial.stimulus_path],
                trial=trial,
                response_key=args.response_key,
                trial_duration=args.trial_duration,
                fade_duration=args.fade_duration,
                show_practice_feedback=phase == "practice",
            )
            row.update(
                {
                    "会话ID": session_id,
                    "阶段": title,
                    "组别": GROUP_LABELS[group],
                    "编号": participant.participant_id,
                    "姓名": participant.name,
                    "会话开始时间": started_at,
                    "随机种子": seed,
                }
            )
            rows.append(row)
            previous_image = stimulus_cache[trial.stimulus_path]
    except ExperimentAborted:
        completed = False
    except Exception:
        completed = False
        raise
    finally:
        metrics = compute_metrics(rows)
        try:
            paths = save_session(
                data_dir=Path(args.data_dir),
                context=context,
                rows=rows,
                configured_trials=configured_trials,
                started_at=started_at,
                completed=completed,
            )
            if completed and rows:
                rt_values = [
                    float(row["rt_ms"])
                    for row in rows
                    if row["stimulus_type"] == "Go"
                    and row["rt_ms"] not in ("", None)
                ]
                rt_summary_cn = (
                    f"平均 RT {mean(rt_values):.1f} ms，"
                    f"RTSD {pstdev(rt_values) if len(rt_values) > 1 else 0:.1f} ms"
                    if rt_values
                    else "没有可计算的反应时"
                )
                rt_summary_en = (
                    f"Mean RT {mean(rt_values):.1f} ms; "
                    f"RTSD {pstdev(rt_values) if len(rt_values) > 1 else 0:.1f} ms"
                    if rt_values
                    else "No valid response times"
                )
                try:
                    if ui_font_name() == "Arial":
                        result_text = (
                            f"{phase_title_en} complete.\n\n"
                            f"Accuracy: {float(metrics['accuracy']):.1%}; "
                            f"primary CPT accuracy: "
                            f"{float(metrics['primary_accuracy']):.1%}\n"
                            f"CER {metrics['cer']}; OER {metrics['oer']}\n"
                            f"{rt_summary_en}\n\nPress Space to exit."
                        )
                    else:
                        result_text = (
                            f"{title}结束。\n\n"
                            f"正确率 {float(metrics['accuracy']):.1%}，"
                            f"标准 CPT 正确率 "
                            f"{float(metrics['primary_accuracy']):.1%}\n"
                            f"CER {metrics['cer']}，OER {metrics['oer']}\n"
                            f"{rt_summary_cn}\n\n按空格退出。"
                        )
                    show_text(win, result_text)
                except ExperimentAborted:
                    pass
        finally:
            for stimulus in stimulus_cache.values():
                try:
                    stimulus.clearTextures()
                except Exception:
                    pass
            try:
                win.close()
            except Exception:
                pass
            core.wait(0.1)
    return SessionResult(paths=paths, completed=completed)


def prompt_participant() -> Participant | None:
    dialog = gui.Dlg(title="Grad-CPT 被试信息")
    dialog.addField("姓名:")
    dialog.addField("编号:")
    values = dialog.show()
    if values is None:
        return None
    try:
        return Participant(
            participant_id=str(values[1]).strip(),
            name=str(values[0]).strip(),
        )
    except ValueError as exc:
        error_dialog(str(exc))
        return None


def prompt_group(allow_both: bool = True) -> list[str] | None:
    choices = ["实验组（6分钟）", "对照组（6分钟）"]
    if allow_both:
        choices.append("两组连续（12分钟）")
    dialog = gui.Dlg(title="选择实验组别")
    dialog.addField("组别:", choices=choices)
    values = dialog.show()
    if values is None:
        return None
    if values[0].startswith("实验"):
        return [APP_EXPERIMENT]
    if values[0].startswith("对照"):
        return [APP_CONTROL]
    return [APP_EXPERIMENT, APP_CONTROL]
