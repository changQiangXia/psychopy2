# Grad-CPT 注意力实验系统

本项目已根据 `newData/program_requirements.docx`、`newData/program_materials.zip` 和
`newData/segment_result_example.xlsx` 重构。

精简后的项目结构：

```text
.
├── .gitignore
├── .gitattributes
├── LICENSE
├── grad_cpt.py            # 程序入口
├── start_experiment.command # macOS 双击启动
├── start_experiment.bat     # Windows 双击启动
├── cpt_project/           # 实验、指标、存储和导出实现
├── tests/                 # 自动化测试
├── newData/               # 当前实验要求、材料和输出示例
├── requirements.txt
├── build_exe.ps1
└── README.md
```

`materials/program_materials/` 是材料解压目录，`data/` 是实验输出目录；两者均在运行时生成，
不纳入版本控制。

本地修订说明 `程序的修改.docx` 仅用于需求参考，已加入 `.gitignore`，不会上传到
GitHub。

> **从 GitHub 下载 ZIP 后，必须先选择“全部解压缩”并进入解压后的文件夹。**
> 不要直接在 Windows“压缩文件夹”预览窗口中双击运行，否则程序无法加载项目文件。

## 1. 环境配置

已验证环境：

- 环境名：`psy`
- Python：3.10.22
- PsychoPy：2026.1.1
- pandas：2.3.3
- openpyxl：3.1.5
- Pillow：11.3.0

### macOS / Linux

创建和安装：

```bash
# 以下两步可以在任意目录执行
mamba create -n psy python=3.10 pip -y
mamba activate psy

# 安装项目依赖前进入项目目录
cd /path/to/psychopy-main
python -m pip install -r requirements.txt
```

检查环境：

```bash
python -c "import psychopy, pandas, openpyxl, PIL; print(psychopy.__version__)"
```

### Windows

打开开始菜单中的 **Miniforge Prompt**，然后执行：

```bat
mamba create -n psy python=3.10 pip -y
mamba activate psy
cd /d "D:\path\to\psychopy-main"
set PYTHONUTF8=1
python -m pip install -r requirements.txt
python -c "import psychopy, pandas, openpyxl, PIL; print(psychopy.__version__)"
```

注意：

- Windows 的路径分隔符是 `\`，不要使用 `/path/to/psychopy-main`
- `mamba activate psy` 建议在 Miniforge Prompt 中执行
- 如果已经使用 `conda init powershell` 初始化，也可以在 PowerShell 中激活
- `cd /d` 用于同时切换盘符和目录，适合在 CMD/Miniforge Prompt 中使用
- 如果 Miniforge 安装在非标准目录，可在项目根目录新建
  `psy_python.txt`，文件第一行填写 `psy` 环境的完整 `python.exe` 路径，
  不需要给路径加引号

如果以后不重新配置环境，日常实验可以直接进入下一步。

## 2. 推荐：双击启动

环境安装好以后，日常运行不需要输入命令：

| 系统 | 双击文件 | 行为 |
|---|---|---|
| macOS | `start_experiment.command` | 自动使用 `psy` 环境打开实验菜单 |
| Windows | `start_experiment.bat` | 自动使用 `psy` 环境打开实验菜单 |

启动器会自动切换到项目目录。如果找不到 `psy` 环境或依赖，会显示提示。
首次运行时，程序会自动从 `newData/program_materials.zip` 解压材料。

为避免 Windows OpenGL 在第二个窗口复用上下文时丢失纹理，两组连续模式会分别启动
两个独立进程。完成一次菜单实验后程序会自动退出；开始下一名被试或重新选择组别时，
再次双击启动器即可。

macOS 如果首次双击被系统拦截，可右键该文件并选择“打开”。命令行能力仍然保留，
需要时见后面的高级运行说明。

> 如果 `psy` 环境已经配置好，并且准备使用双击方式运行，那么后面所有
> `python grad_cpt.py ...` 命令以及测试、打包命令都可以暂时不看。双击后直接在
> 程序菜单中完成练习、正式测试和管理者导出即可。

## 3. 实验配置

正式任务固定为 300 个试次：

- 共 3 段，每段 100 个试次
- 每段 90 个城市图片
- 每段 5 个山地图片
- 每段 5 个短视频 App 或中性 App 图片
- 每段包含 5 个互不重叠的 App 事件窗口
- App 事件 T0 最早为第 6 试次，最晚为第 90 试次
- 相邻 App 事件间隔至少 16 个试次
- 每个 App 事件前 5 个和后 10 个试次全部为城市图片
- 5 个事件窗口共占 80 个试次，剩余 20 个试次为 15 城市 + 5 山地
- 每段 5 种 App 图标各出现一次，顺序随机
- 山地试次不能连续，同一张图片不能连续重复
- 每个试次持续 1200 ms
- 默认前 800 ms 交叉淡入融合，随后完全呈现 400 ms
- 全部刺激使用 65% 对比度，降低亮度和刺眼感
- 练习反馈叠加在当前图片上，不再切换成全黑屏

实验组使用 `Short-Video/` 中的 App 图片，对照组使用 `Neutral/`
中的 App 图片。

`--group experiment` 运行 6 分钟实验组，`--group control` 运行
6 分钟对照组，`--group both` 依次运行两组，共 12 分钟。

## 4. App 事件锁定结构

每个 App 试次为 T0，阶段划分为：

- 基线：T−5 至 T−1，共 5 个试次
- 早期：T+1 至 T+3，共 3 个试次
- 中期：T+4 至 T+6，共 3 个试次
- 晚期：T+7 至 T+10，共 4 个试次

T0 单独记录，不参与四个阶段的 Go 指标。每个条件共 15 个 App 事件，
因此基线和各阶段包含的 Go 试次数分别为 75、45、45、60。

每个 100 试次段中包含 90 个城市试次。根据鸽巢原理，在不插入其他试次
的情况下，城市类别不可能完全不相邻。因此程序采用可执行且不会丢失数据比例
的口径：

- 同一张图片不会连续出现两次
- 同类别城市图片可以相邻，但图片文件必须不同

程序每次生成序列后都会自动验证该约束。

## 5. 指标口径

刺激分类和反应结果：

- 城市场景：`Go`，按键为 `Hit`，未按键为 `Miss`
- 山地场景：`NoGo`，按键为 `FA`，未按键为 `CR`
- App 图片：默认也要求不按键，但作为干扰刺激单独统计

文档中的标准 CPT 公式明确采用 `Go=270, NoGo=30`。因此：

- `CER = 山地 FA / 山地试次`
- `OER = 城市 Miss / 城市试次`
- 标准 CPT 正确率 = `(Hit + 山地 CR) / 300`
- 标准 `d'` 使用城市 Hit 率和山地 FA 率

事件锁定阶段统计：

- Mean RT：有效正确 Go 的均值
- RTSD：有效正确 Go 的样本标准差
- CV：RTSD / Mean RT
- OER：漏报数 / Go 总数
- ΔCV、ΔMean RT、ΔOER：当前阶段减去基线

`事件锁定结果.csv` 中的 `OER` 和 `ΔOER` 按百分数输出，同时保留
`OER比例`、`ΔOER比例` 两列原始比例值。

为了避免 App 图片反应被丢失，结果中还额外提供：

- `App错误按键率`
- `综合NoGo虚报率`
- `综合辨别力d'`

## 6. 命令行运行（可选）

如果不想双击，也可以从项目目录启动交互菜单：

```bash
python grad_cpt.py
```

### macOS / Linux

实验组正式测试：

```bash
python grad_cpt.py \
  --mode formal \
  --group experiment \
  --name demo \
  --participant-id 001 \
  --windowed
```

对照组正式测试：

```bash
python grad_cpt.py \
  --mode formal \
  --group control \
  --name demo \
  --participant-id 002 \
  --windowed
```

连续完成两组，共 12 分钟：

```bash
python grad_cpt.py \
  --mode formal \
  --group both \
  --name demo \
  --participant-id 003 \
  --windowed
```

练习模式默认 20 个试次：

```bash
python grad_cpt.py \
  --mode practice \
  --group experiment \
  --windowed
```

不打开实验窗口的序列检查：

```bash
python grad_cpt.py --mode formal --group experiment --dry-run --seed 42
python grad_cpt.py --mode formal --group control --dry-run --seed 42
```

### Windows

Windows CMD 和 PowerShell 不适用上面的反斜杠 `\` 续行语法，需要使用单行命令：

```bat
REM 实验组正式测试
python grad_cpt.py --mode formal --group experiment --name demo --participant-id 001 --windowed

REM 对照组正式测试
python grad_cpt.py --mode formal --group control --name demo --participant-id 002 --windowed

REM 两组连续测试
python grad_cpt.py --mode formal --group both --name demo --participant-id 003 --windowed

REM 序列检查
python grad_cpt.py --mode formal --group experiment --dry-run --seed 42
```

使用双击启动器 `start_experiment.bat` 时不需要执行这些命令。

常用参数：

- `--formal-trials`：正式试次数，默认 300
- `--segment-size`：正式平衡段长度，固定为 100
- `--practice-trials`：练习试次数，必须为 10 的正整数倍
- `--trial-duration`：单试次时长，默认 1.2 秒
- `--fade-duration`：交叉融合时长，默认 0.8 秒
- `--response-key`：Go 按键，默认 `space`
- `--data-dir`：结果目录，默认 `data`
- `--seed`：随机种子
- `--windowed`：窗口模式
- `--screen`：运行实验的显示器编号，主屏为 `0`
- `--dry-run`：只校验材料和序列
- `--mode prepare`：只解压材料并退出
- `--mode export`：等同于 `--mode manager`
- `--materials-root`：直接指定包含 `city/mountain/Neutral` 或
  `city/mountain/Short-Video` 的目录
- `--materials-zip`：指定材料压缩包

## 7. 输出数据

正式数据默认写入 `data/`：

- `raw_trials/*_trials.csv`：逐试次原始数据
- `results/整体结果.csv`：每个会话一行
- `results/滑动窗口结果.csv`：每个长度 100、步长 1 的窗口一行
- `results/事件锁定结果.csv`：每名被试、每个线索条件 4 行；双条件共 8 行
- `results/练习结果.csv`：练习会话，不混入正式结果

完整 300 试次会生成 201 个滑动窗口：

```text
1-100, 2-101, 3-102, ..., 201-300
```

逐试次数据包含：

- 被试编号、姓名、组别、会话 ID
- 试次序号、所属分段、段内序号
- Go/NoGo/App 分类
- 图片文件、刺激类别
- 反应键、反应结果、是否按键
- RT、试次开始时间、结束时间、按键时间
- App 事件编号、事件阶段、随机种子
- 正确性和错误类型

## 8. 五个 Excel

运行以下命令：

```bash
python grad_cpt.py --mode manager
```

会在 `data/results/Excel导出/` 生成且只生成 5 个滑动窗口指标 Excel：

1. `平均反应时MeanRT.xlsx`
2. `反应时标准差RTSD.xlsx`
3. `反应时变异系数CV.xlsx`
4. `虚报率CER.xlsx`
5. `漏报率OER.xlsx`

每个指标文件有 201 个窗口列。其中 `虚报率CER.xlsx` 的 `滑动窗口` 工作表采用山地 No-Go
口径，并额外提供 `App干扰` 和 `综合NoGo` 工作表。

## 9. 测试

```bash
python -m unittest discover -s tests -v
```

测试覆盖：

- 菜单、练习、正式单组/双组、dry-run、prepare、manager 和 export 模式
- 双组模式下首组中断后停止，不自动进入第二组
- 三段 90/5/5 比例及 App 事件数量和间隔约束
- App 事件前后城市窗口、剩余 15 城市 + 5 山地约束
- 基线/早期/中期/晚期事件指标和差值
- 300 试次生成 201 个长度 100 的滑动窗口
- 图片不连续重复
- 实验组/对照组 App 材料映射
- 短练习序列边界
- Hit、Miss、FA、CR 和滑动窗口指标
- 完整会话、首个试次前中断和数据表头保存
- 5 个 Excel 文件及工作表结构
- 小屏、宽屏、竖屏和圆形刺激尺寸边界
- 材料 ZIP 路径穿越、目录缺失和损坏图片
- Windows 只保留一个 ASCII + CRLF 批处理文件

当前测试数量为 37 项。

## 10. Windows 打包

在 Miniforge Prompt 中进入项目目录并执行：

```bat
cd /d "D:\path\to\psychopy-main"
mamba activate psy
powershell -ExecutionPolicy Bypass -File .\build_exe.ps1 -CleanFirst
```

脚本会自动使用当前 `psy` 环境的 Python，在缺少 PyInstaller 时自动安装，然后执行打包。

产物位于 `dist\GradCPT\GradCPT.exe`。脚本会一并复制
`newData\program_materials.zip`。

## 11. 已知环境现象

在 macOS 上自动关闭 PsychoPy 窗口时，PsychoPy 2026.1.1 可能在进程退出阶段
输出一次 `Window.__del__` 析构警告。实验试次、数据保存和退出码均正常。

## 12. 目录与 Git 忽略规则

`.gitignore` 当前忽略：

- Python 缓存、虚拟环境和测试/类型检查缓存
- `build/`、`dist/`、PyInstaller `.spec` 和 Python 打包元数据
- 运行时生成的 `data/`、`materials/` 和日志
- PsychoPy `.psydat` 文件
- Office 临时锁文件，例如 `~$结果.xlsx`
- 编辑器、操作系统和临时文件

`newData/` 是项目源材料，不会被忽略，其中 `segment_result_example.xlsx` 作为需求参考
需要保留在版本库中。
