# LSC Analyzer 复现记录

供投稿时的软件可用性声明与附录引用。本文件只记录「同一套算法在不同平台上是否算出同一组数」，不包含字表内容与未发表的逐篇结果。

## 1. 被测对象

| 项 | 值 |
|---|---|
| 软件 | LSC Analyzer |
| 算法规格版本 | `SPEC_VERSION = 1.0.2`（`core/lsc.py`） |
| 源码版本 | 提交 `28e7957`（私有仓库 `LSC-Analyzer-archive`） |
| 发布版本 | v1.0.0 |
| 独立实现 | 三套：Python 桌面核心（Windows）、Python 桌面核心（macOS）、JavaScript 浏览器核心 |

三套实现各自从同一份规格出发独立写成，不是同一份代码的编译产物。

## 2. 运行环境

| 平台 | 产物 | 运行时 | 关键依赖 | 构建方式 | 82 首回归 |
|---|---|---|---|---|---|
| Windows 11（x86-64） | `LSC-Analyzer.exe` | Python 3.13.12（MSC v.1944, 64 bit） | PySide6 6.11.2、PyInstaller 6.22.3 | `build_windows.bat` | PASS 82 / 82 |
| macOS 26.6.2（arm64，Apple silicon） | `LSC-Analyzer.app` | Python 3.12.14（Clang 22.1.3） | PySide6 6.11.2 | `build_macos.sh` | PASS 82 / 82 |
| 浏览器（Windows / macOS / Android / iOS） | 单文件 HTML | Chrome / Edge / Safari；校验用 Node v22.22.2 | 无外部依赖 | `tools/build_web.py` | 82 首 0 差异 |

Python 不做交叉编译，所以 macOS 的 `.app` 只能在 Mac 上现场构建，Windows 上产不出它；Intel 机型需在 Mac 上另构建一次，产物名自动带 `-x86_64` 加以区分。

两个桌面平台用的不是同一个 Python 版本（3.12.14 与 3.13.12），也不是同一个编译器（Clang 与 MSC）。两者都通过同一套判定，等于顺带说明结果不依赖具体的解释器版本。

## 3. 判定口径

- **语料**：参照语料 82 首，合计 3,097 个汉字 token。
- **复算方式**：从 `poems_82_text.csv` 的正文重新走完整管线——字形规范化 → 逐字定级 → 四项分量 → 合成指数，不读任何冻结的中间结果。
- **比对项**：`N`、ACD\*、HDCR、OOVR、TL\*、LSC_char、LSC，共 7 项，逐首对照 `corpus_frozen.csv`。
- **容差**：`N` 为 0.5；四个比率与 TL\* 为 0.002；LSC 与 LSC_char 为 0.05。后一项放得宽，是因为冻结值按论文口径保留两位小数，0.05 足以覆盖舍入。
- **实测最大绝对残差**（Windows，2026-10-05）：`N`、ACD\*、HDCR、OOVR、TL\* 均为 0.000000；LSC_char 0.008；LSC 0.010。
- **通过条件**：82 首全部落在容差内，即 `PASS 82 / 82  FAIL 0`。

## 4. 跨实现一致性

- JS 核与 Python 核：82 首逐项 **0 差异**。
- 补跑 **12,048 项** `round()` 对照。两种语言的取整规则不同（Python 是四舍六入五取偶，JavaScript 是四舍五入），这一处已在 JS 侧单独处理，不是误差被容差吃掉。
- 字表的压缩打包路径与明文字表路径：82 首 **0 差异**（防止打包环节悄悄改结果）。
- 校验对象是**构建出来的 HTML 产物本身**，不是源文件。
- 分档一致性：`tests/test_bands.py` 复算 82 首的档位归属，与冻结档位 **0 失配**。切点与档位由运行时从冻结语料派生，不写死在代码里。

## 5. 复现步骤

```bash
python tests/regression_82.py        # 期望 PASS 82 / 82  FAIL 0
python tests/test_bands.py           # 期望 RESULT: ALL 82 BANDS REPRODUCED
python tests/test_coefficients.py    # 权重与规格一致
python tests/test_inventory_pack.py  # 打包字表与明文字表同结果

NODE=<node 路径> python tools/verify_web.py   # 期望 RESULT: OK
```

项目虚拟环境里没有装 pytest，测试需逐文件运行。浏览器核心的校验需要 Node 参与，`NODE` 指向 `node` 可执行文件即可。

## 6. 已知边界

- 字表不随公开产物分发。公开版启动后需手动加载，未加载时数值指标不可用（界面置灰，程序不报错退出）。
- 论文中基于 100 篇文本的那一处五分位分析未纳入本复现：其中 16 篇散文的正文不在语料包内。
- 参照语料本身（82 首正文及其冻结指标）不随软件发布，因此外部使用者无法自行跑第 3 节的对照；可复现的范围限于「给定正文，三套实现给出同一组指标值」。

## 7. 可直接引用的表述

**英文**

> The scoring procedure is implemented in three independent code bases: a Python core packaged as a desktop application for Windows and macOS, and a JavaScript core running in a standard web browser. All three were run against the 82-text reference corpus (3,097 character tokens). Token counts and the four component ratios reproduce exactly; the two composite indices agree to within 0.01, which reflects the rounding of the reported values. Band assignment is reproduced for all 82 texts. The implementations follow algorithm specification version 1.0.2. The graded character inventory is not distributed with the public build; the software is available from the authors on reasonable request.

**中文**

> 该计量流程有三套彼此独立的实现：打包为 Windows 与 macOS 桌面应用的 Python 核心，以及运行于标准浏览器的 JavaScript 核心。三者在 82 篇参照语料（合计 3,097 个汉字 token）上分别运行，字数与四项分量指标完全一致，两个合成指数的差异不超过 0.01（源于报告值的舍入），82 篇的等级归属全部复现。三套实现均遵循算法规格 1.0.2 版。分级字表不随公开版本分发，软件可向作者索取。
