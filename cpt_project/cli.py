"""Command-line entry point."""

from __future__ import annotations

import argparse
import os
import random
import secrets
import subprocess
import sys
from math import isfinite
from pathlib import Path

from .constants import (
    APP_CONTROL,
    APP_EXPERIMENT,
    DEFAULT_FADE_DURATION,
    DEFAULT_FORMAL_TRIALS,
    DEFAULT_PRACTICE_TRIALS,
    DEFAULT_RESPONSE_KEY,
    DEFAULT_SEGMENT_SIZE,
    DEFAULT_TRIAL_DURATION,
    GROUP_LABELS,
)
from .manager import manager_center
from .materials import load_stimulus_pools, prepare_materials
from .models import Participant
from .sequence import build_practice_sequence, build_trial_sequence

SESSION_ABORTED_EXIT_CODE = 3
ISOLATED_CHILD_ENV = "CPT_ISOLATED_CHILD"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Grad-CPT 注意实验")
    parser.add_argument(
        "--mode",
        choices=["menu", "practice", "formal", "manager", "export", "prepare"],
        default="menu",
    )
    parser.add_argument(
        "--group",
        choices=[APP_EXPERIMENT, APP_CONTROL, "both"],
        default=APP_EXPERIMENT,
    )
    parser.add_argument("--name", default="")
    parser.add_argument("--participant-id", "--participant", dest="participant_id", default="")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--materials-root", default="")
    parser.add_argument("--materials-zip", default="")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--formal-trials", type=int, default=DEFAULT_FORMAL_TRIALS)
    parser.add_argument("--segment-size", type=int, default=DEFAULT_SEGMENT_SIZE)
    parser.add_argument("--practice-trials", type=int, default=DEFAULT_PRACTICE_TRIALS)
    parser.add_argument(
        "--trial-duration",
        type=float,
        default=DEFAULT_TRIAL_DURATION,
    )
    parser.add_argument(
        "--fade-duration",
        type=float,
        default=DEFAULT_FADE_DURATION,
    )
    parser.add_argument("--response-key", default=DEFAULT_RESPONSE_KEY)
    parser.add_argument("--windowed", action="store_true")
    parser.add_argument(
        "--screen",
        type=int,
        default=0,
        help="Display index (0 is the primary display).",
    )
    parser.add_argument("--dry-run", action="store_true")
    return parser


def _validate_args(args: argparse.Namespace) -> None:
    if not isfinite(args.trial_duration) or args.trial_duration <= 0:
        raise ValueError("--trial-duration 必须是大于 0 的有限数值")
    if (
        not isfinite(args.fade_duration)
        or args.fade_duration < 0
        or args.fade_duration > args.trial_duration
    ):
        raise ValueError("--fade-duration 必须在 0 和 --trial-duration 之间")
    if args.segment_size != 100:
        raise ValueError("--segment-size 必须为 100")
    if args.formal_trials <= 0 or args.formal_trials % args.segment_size:
        raise ValueError("--formal-trials 必须能被 --segment-size 整除")
    if args.practice_trials < 10 or args.practice_trials % 10:
        raise ValueError("--practice-trials 至少为 10 且必须是 10 的倍数")
    if args.screen < 0:
        raise ValueError("--screen 不能为负数")
    if not str(args.response_key).strip():
        raise ValueError("--response-key 不能为空")


def _groups_from_arg(value: str) -> list[str]:
    return [APP_EXPERIMENT, APP_CONTROL] if value == "both" else [value]


def _participant_from_args(args: argparse.Namespace) -> Participant:
    return Participant(
        participant_id=str(args.participant_id).strip(),
        name=str(args.name).strip(),
    )


def _derive_group_seed(base_seed: int, phase: str, group: str) -> int:
    return random.Random(f"{base_seed}|{phase}|{group}").randrange(2**32)


def _dry_run(
    args: argparse.Namespace,
    base_dir: Path,
    groups: list[str],
) -> None:
    material_zip = Path(args.materials_zip) if args.materials_zip else None
    materials_root = Path(args.materials_root) if args.materials_root else None
    root = prepare_materials(base_dir, material_zip, materials_root)
    print(f"素材目录: {root}")
    base_seed = args.seed if args.seed is not None else secrets.randbits(31)
    for group in groups:
        pools = load_stimulus_pools(root, group)
        group_seed = _derive_group_seed(base_seed, args.mode, group)
        rng = random.Random(group_seed)
        print(f"随机种子: {group_seed}")
        if args.mode == "practice":
            trials = build_practice_sequence(pools, rng, args.practice_trials)
            counts = {
                kind: sum(trial.stimulus_kind == kind for trial in trials)
                for kind in ("city", "mountain", group)
            }
            print(
                f"[dry-run] 练习/{GROUP_LABELS[group]} "
                f"trials={len(trials)} counts={counts}"
            )
        else:
            trials = build_trial_sequence(
                pools,
                rng,
                args.formal_trials,
                args.segment_size,
            )
            for segment in sorted({trial.segment for trial in trials}):
                segment_trials = [
                    trial for trial in trials if trial.segment == segment
                ]
                counts = {
                    kind: sum(
                        trial.stimulus_kind == kind
                        for trial in segment_trials
                    )
                    for kind in ("city", "mountain", group)
                }
                print(
                    f"[dry-run] 正式/{GROUP_LABELS[group]} "
                    f"segment={segment} trials={len(segment_trials)} counts={counts}"
                )


def _run_with_gui(
    args: argparse.Namespace,
    base_dir: Path,
    participant: Participant,
    groups: list[str],
    phase: str,
) -> bool:
    if len(groups) > 1:
        return _run_isolated_groups(
            args=args,
            base_dir=base_dir,
            participant=participant,
            groups=groups,
            phase=phase,
        )

    from .experiment import run_session

    materials_root = (
        Path(args.materials_root) if args.materials_root else None
    )
    material_zip = Path(args.materials_zip) if args.materials_zip else None
    root = prepare_materials(base_dir, material_zip, materials_root)
    base_seed = args.seed if args.seed is not None else secrets.randbits(31)
    group = groups[0]
    group_seed = _derive_group_seed(base_seed, phase, group)
    result = run_session(
        material_root=root,
        participant=participant,
        group=group,
        phase=phase,
        args=args,
        rng=random.Random(group_seed),
        seed=group_seed,
    )
    return result.completed


def _run_isolated_groups(
    args: argparse.Namespace,
    base_dir: Path,
    participant: Participant,
    groups: list[str],
    phase: str,
) -> bool:
    """Run each condition in a fresh process so OpenGL state cannot leak."""
    base_seed = args.seed if args.seed is not None else secrets.randbits(31)
    env = os.environ.copy()
    env[ISOLATED_CHILD_ENV] = "1"

    for group in groups:
        child_seed = _derive_group_seed(base_seed, phase, group)
        command = [sys.executable]
        if not getattr(sys, "frozen", False):
            command.append(str(base_dir / "grad_cpt.py"))
        command.extend([
            "--mode",
            phase,
            "--group",
            group,
            "--name",
            participant.name,
            "--participant-id",
            participant.participant_id,
            "--data-dir",
            str(args.data_dir),
            "--seed",
            str(child_seed),
            "--formal-trials",
            str(args.formal_trials),
            "--segment-size",
            str(args.segment_size),
            "--practice-trials",
            str(args.practice_trials),
            "--trial-duration",
            str(args.trial_duration),
            "--fade-duration",
            str(args.fade_duration),
            "--response-key",
            str(args.response_key),
            "--screen",
            str(args.screen),
        ])
        if args.windowed:
            command.append("--windowed")
        if args.materials_root:
            command.extend(["--materials-root", str(args.materials_root)])
        if args.materials_zip:
            command.extend(["--materials-zip", str(args.materials_zip)])

        result = subprocess.run(command, env=env, check=False)
        if result.returncode == SESSION_ABORTED_EXIT_CODE:
            return False
        if result.returncode != 0:
            raise RuntimeError(
                f"{group} 条件运行失败，退出码 {result.returncode}"
            )
    return True


def _interactive_menu(args: argparse.Namespace, base_dir: Path) -> None:
    from .experiment import (
        error_dialog,
        prompt_group,
        prompt_participant,
    )

    while True:
        from psychopy import gui

        menu = gui.Dlg(title="Grad-CPT")
        menu.addField("选择模式:", choices=["练习模式", "正式测试", "管理者中心", "退出"])
        values = menu.show()
        if values is None or values[0] == "退出":
            return
        if values[0] == "管理者中心":
            try:
                manager_center(Path(args.data_dir), export=True)
            except Exception as exc:
                error_dialog(f"结果查看或导出失败：{exc}")
            continue

        participant = prompt_participant()
        if participant is None:
            continue
        groups = prompt_group(allow_both=True)
        if groups is None:
            continue
        try:
            _run_with_gui(
                args,
                base_dir,
                participant,
                groups,
                "practice" if values[0] == "练习模式" else "formal",
            )
            return
        except Exception as exc:
            error_dialog(str(exc))
            return


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    base_dir = Path(__file__).resolve().parent.parent
    try:
        _validate_args(args)
    except ValueError as exc:
        parser.error(str(exc))

    if args.mode == "prepare":
        material_zip = Path(args.materials_zip) if args.materials_zip else None
        materials_root = Path(args.materials_root) if args.materials_root else None
        try:
            print(prepare_materials(base_dir, material_zip, materials_root))
        except Exception as exc:
            print(f"错误: {exc}", file=sys.stderr)
            return 1
        return 0

    if args.mode in ("manager", "export"):
        try:
            manager_center(Path(args.data_dir), export=True)
        except Exception as exc:
            print(f"错误: {exc}", file=sys.stderr)
            return 1
        return 0

    groups = _groups_from_arg(args.group)
    if args.dry_run:
        _dry_run(args, base_dir, groups)
        return 0

    if args.mode == "menu":
        _interactive_menu(args, base_dir)
        return 0

    try:
        participant = _participant_from_args(args)
    except ValueError as exc:
        parser.error(f"{exc}；请提供 --name 和 --participant-id")
    try:
        completed = _run_with_gui(
            args,
            base_dir,
            participant,
            groups,
            "practice" if args.mode == "practice" else "formal",
        )
    except Exception as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1
    if not completed and os.environ.get(ISOLATED_CHILD_ENV) == "1":
        return SESSION_ABORTED_EXIT_CODE
    return 0
