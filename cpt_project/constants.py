"""Project-wide constants."""

from __future__ import annotations

CITIES = "city"
MOUNTAINS = "mountain"
APPS = "app"

APP_EXPERIMENT = "experiment"
APP_CONTROL = "control"

GROUP_LABELS = {
    APP_EXPERIMENT: "实验组",
    APP_CONTROL: "对照组",
}

STIMULUS_KIND_LABELS = {
    CITIES: "城市场景",
    MOUNTAINS: "山地场景",
    APP_EXPERIMENT: "短视频App",
    APP_CONTROL: "中性App",
}

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}

DEFAULT_TRIAL_DURATION = 1.2
DEFAULT_FADE_DURATION = 0.8
DEFAULT_FORMAL_TRIALS = 300
DEFAULT_SEGMENT_SIZE = 100
DEFAULT_WINDOW_SIZE = 100
DEFAULT_WINDOW_STEP = 1
DEFAULT_PRACTICE_TRIALS = 20
DEFAULT_RESPONSE_KEY = "space"

SEGMENT_METRIC_FILES = {
    "mean_rt": "平均反应时MeanRT.xlsx",
    "rtsd": "反应时标准差RTSD.xlsx",
    "rtcv": "反应时变异系数CV.xlsx",
    "cer": "虚报率CER.xlsx",
    "oer": "漏报率OER.xlsx",
}
