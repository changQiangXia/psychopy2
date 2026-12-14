"""Material extraction and discovery."""

from __future__ import annotations

import shutil
import sys
import zipfile
from pathlib import Path

from PIL import Image

from .constants import APP_CONTROL, APP_EXPERIMENT, CITIES, IMAGE_EXTENSIONS, MOUNTAINS
from .models import StimulusPools

APP_FOLDER_BY_GROUP = {
    APP_EXPERIMENT: "Short-Video",
    APP_CONTROL: "Neutral",
}


def decode_zip_name(name: str) -> str:
    """Decode legacy ZIP names created on Chinese Windows."""
    try:
        raw = name.encode("cp437")
    except UnicodeEncodeError:
        return name
    for encoding in ("utf-8", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return name


def extract_zip_safe(zip_path: Path, destination: Path) -> None:
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            decoded_name = decode_zip_name(info.filename)
            target = (destination / decoded_name).resolve()
            if not target.is_relative_to(destination):
                raise ValueError(f"压缩包包含不安全路径: {decoded_name}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)


def default_material_zip(base_dir: Path) -> Path:
    candidates = (
        base_dir / "newData" / "program_materials.zip",
        base_dir / "newData" / "程序材料.zip",
        base_dir / "program_materials.zip",
        base_dir / "程序材料.zip",
        Path(sys.argv[0]).resolve().parent / "program_materials.zip",
        Path(sys.argv[0]).resolve().parent / "程序材料.zip",
        Path.cwd() / "newData" / "program_materials.zip",
        Path.cwd() / "newData" / "程序材料.zip",
        Path.cwd() / "program_materials.zip",
        Path.cwd() / "程序材料.zip",
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError("未找到程序材料压缩包")


def prepare_materials(
    base_dir: Path,
    material_zip: Path | None = None,
    materials_root: Path | None = None,
) -> Path:
    """Extract newData material ZIP and return the directory containing city/mountain."""
    if materials_root is not None:
        root = materials_root.expanduser().resolve()
        if not root.exists():
            raise FileNotFoundError(f"指定素材路径不存在: {root}")
        return root

    base_dir = base_dir.resolve()
    runtime_dir = Path.cwd().resolve()
    extracted = runtime_dir / "materials" / "program_materials"
    if (extracted / CITIES).is_dir() and (extracted / MOUNTAINS).is_dir():
        return extracted

    source = (material_zip or default_material_zip(base_dir)).expanduser().resolve()
    if not source.exists():
        raise FileNotFoundError(f"程序材料不存在: {source}")

    staging = runtime_dir / "materials" / "_program_materials_source"
    if staging.exists():
        shutil.rmtree(staging)
    extract_zip_safe(source, staging)
    candidates = [
        path
        for path in staging.rglob(CITIES)
        if path.is_dir() and (path.parent / MOUNTAINS).is_dir()
    ]
    if not candidates:
        shutil.rmtree(staging, ignore_errors=True)
        raise FileNotFoundError("材料包中未找到 city 和 mountain 目录")

    shutil.copytree(candidates[0].parent, extracted, dirs_exist_ok=True)
    shutil.rmtree(staging, ignore_errors=True)
    return extracted


def _list_images(directory: Path) -> tuple[Path, ...]:
    files = tuple(
        sorted(
            path
            for path in directory.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
        )
    )
    if not files:
        raise FileNotFoundError(f"目录中没有可用图片: {directory}")
    return files


def load_stimulus_pools(material_root: Path, group: str) -> StimulusPools:
    if group not in APP_FOLDER_BY_GROUP:
        raise ValueError(f"未知组别: {group}")

    app_folder = material_root / APP_FOLDER_BY_GROUP[group]
    pools = StimulusPools(
        city=_list_images(material_root / CITIES),
        mountain=_list_images(material_root / MOUNTAINS),
        app=_list_images(app_folder),
        app_group=group,
    )
    validate_image_readability(pools)
    return pools


def validate_image_readability(pools: StimulusPools) -> None:
    for path in (*pools.city, *pools.mountain, *pools.app):
        try:
            with Image.open(path) as image:
                image.verify()
        except Exception as exc:
            raise ValueError(f"无法读取图片: {path}") from exc
