#!/bin/zsh

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

show_error() {
    message="$1"
    echo "$message" >&2
    if command -v osascript >/dev/null 2>&1; then
        osascript -e "display dialog \"${message//\"/\\\"}\" with title \"Grad-CPT\" buttons {\"确定\"} default button \"确定\""
    fi
}

PYTHON_CANDIDATES=(
    "$HOME/miniforge3/envs/psy/bin/python"
    "$HOME/miniconda3/envs/psy/bin/python"
    "$HOME/anaconda3/envs/psy/bin/python"
)

PYTHON_BIN=""
for candidate in "${PYTHON_CANDIDATES[@]}"; do
    if [[ -x "$candidate" ]]; then
        PYTHON_BIN="$candidate"
        break
    fi
done

if [[ -z "$PYTHON_BIN" ]]; then
    if command -v mamba >/dev/null 2>&1; then
        if ! mamba run -n psy python -c "import psychopy" >/dev/null 2>&1; then
            show_error "psy 环境不可用。请先创建环境并安装 requirements.txt。"
            exit 1
        fi
        exec mamba run -n psy python "$PROJECT_DIR/grad_cpt.py" "$@"
    fi
    show_error "未找到 psy 环境。请先运行：mamba create -n psy python=3.10 pip -y"
    exit 1
fi

if ! "$PYTHON_BIN" -c "import psychopy" >/dev/null 2>&1; then
    show_error "psy 环境缺少依赖。请在项目目录运行：$PYTHON_BIN -m pip install -r requirements.txt"
    exit 1
fi

exec "$PYTHON_BIN" "$PROJECT_DIR/grad_cpt.py" "$@"
