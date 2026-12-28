# REPORT — W1-FIX-CI：CI unit-tests 收集期 ImportError 的根因与修复

日期 2026-12-29；仓 TensorBench；锚点 W1-FIX-CI。

## ① 目标与口径

CI 作业 `unit-tests`（`.github/workflows/tests.yml`：`python -m pip install -e ".[test]"` 后 `python -m pytest -q`，runner 为 x86-64 CPU runner、Python 3.11、未安装 torch）自 `tests/test_adnum_wave1_case.py` 入库以来从未真正跑过套件：该文件第 10 行顶层 `import torch`，而 torch 不在 `pyproject.toml` 的 `[project.optional-dependencies].test` 中（该 extra 只有 `pytest>=8`、`jsonschema>=4`、`pypdf>=5`、`reportlab>=4`、`numpy>=1.24`），于是收集期抛 `ModuleNotFoundError`，pytest 以退出码 2 中断，整套用例一条没跑。

口径：
1. 屏蔽 torch 复现 CI 失败：退出码应为 2，并贴错误段。
2. 按仓内惯例（`pytest.importorskip`，见 `tests/test_collect_cli.py`、`tests/test_evidence_bundle.py`）修该用例；grep `tests/` 检查是否还有别的顶层导入 `.[test]` 之外依赖的用例。
3. workflow 的测试命令加 `--continue-on-collection-errors`，让单个模块的收集错误不再让整个作业一条用例都不跑。
4. 双组验证：(i) 屏蔽 torch → 退出码 0，被改用例为 skipped；(ii) 正常环境全量 → failed=0、被改用例运行通过（基线 355 passed / 0 failed / 5 skipped）。
5. 两组都满足才算 DONE。

不动的范围：`benchmarks/cases/index.json`、`benchmarks/cases/build_index.py`、任何案例目录与参考实现（另一张单在并行新增案例并重生成索引）；不在 CI 里安装 torch（改动最小、与仓内惯例一致）。

## ② 方法

1. **读 CI 定义与用例头部**：`tests.yml` 只在安装 `.[test]` 后跑 `python -m pytest -q`；`tests/test_adnum_wave1_case.py` 顶层为 `import json/os/sys/Path/numpy/torch`，随后把 `benchmarks/reference/adnum_wave1` 与 `benchmarks/cases/adnum_wave1` 插入 `sys.path` 并导入 `ad_local_jvp`、`benchmark`。这两个被导入模块顶层各自 `import torch` 与 `import scipy.sparse`，即该用例实际依赖 torch **与 scipy** 两个 `.[test]` 之外的第三方包。
2. **顶层第三方面依赖的 grep 审计**：用正则抽取 `tests/*.py` 中所有列 0 的 `import/from` 模块名，得
   `jsonschema, numpy, pytest, reportlab, torch` 及仓库内模块（`tensorbench`、`agentbench`、`ad_local_jvp`、`benchmark`）与标准库。其中 `jsonschema`、`numpy`、`pytest`、`reportlab` 均在 `.[test]` 内；**只有 `torch`（及经其传递的 `scipy`）不在 `.[test]` 内，且仅命中 `tests/test_adnum_wave1_case.py` 一处**。
   `tests/test_runner_environment.py` 虽大量出现 `torch` 字样，但它是用 `types.ModuleType` 构造的合成 stub 并通过 `monkeypatch.setitem(sys.modules, ...)` 注入，无顶层 torch 导入，保持不动。
3. **复现（修复前）**：屏蔽 torch 后以 `pytest.main(['-q','-p','no:cacheprovider','tests/'])` 跑全量，记录退出码与错误段。
4. **改动（最小）**：
   - `tests/test_adnum_wave1_case.py`：把顶层 `import torch` 改为
     `torch = pytest.importorskip("torch", reason=...)`，并补一条
     `pytest.importorskip("scipy.sparse", reason=...)`（CI 同一环境下 `ad_local_jvp`/`benchmark` 的 `import scipy.sparse` 同样会失败，不补则修不彻底）；新增 `import pytest`。`os.environ.setdefault("PYTORCH_JIT","0")`、`sys.path` 注入与各测试断言均未改。
   - `.github/workflows/tests.yml`：「Run unit tests」命令改为
     `python -m pytest -q --continue-on-collection-errors`。YAML 用
     `yaml.safe_load` 静态解析通过。
5. **验证**：
   - (i) 屏蔽 torch 全量：`python3 -c "import sys; sys.modules['torch']=None; import pytest; sys.exit(pytest.main(['-q','-p','no:cacheprovider','--continue-on-collection-errors','tests/']))"`；
   - (i') 屏蔽 torch 单跑该文件（`-rs` 看 skip 原因），以及同时屏蔽 torch 与 scipy 的单跑；
   - (ii) 正常环境全量：`python3 -c "import pytest; sys.exit(pytest.main(['-q','-p','no:cacheprovider','--continue-on-collection-errors','tests/']))"`；单跑 `tests/test_adnum_wave1_case.py` 确认 5 条用例真实运行通过；
   - 对照控制：在临时目录用两个合成用例（一个导入不存在的模块、一个恒真断言）验证 `--continue-on-collection-errors` 的效果，证明该 flag 的作用与预期一致。
   全量运行在单进程本地 x86-64 CPU runner 上 <1 分钟，属允许的短测试范围。
6. 每一步即时提交；改动的三个文件提交前均过站点信息扫描（严格模式回执为空列表）。

## ③ 结果表

| 项 | 修复前（main） | 本分支 |
|---|---|---|
| 屏蔽 torch 全量退出码 | **2**（`ERROR collecting tests/test_adnum_wave1_case.py`，1 error） | **0** |
| 屏蔽 torch 全量计数 | 一条未跑（Interrupted: 1 error during collection） | **350 passed, 6 skipped**（6 = 5 基线 skipped + 1 模块级 skip） |
| 屏蔽 torch 单跑该文件（`-rs`） | 收集错误 | `1 skipped`，原因：`adnum_wave1 case needs torch (optional dependency)` |
| 同时屏蔽 torch 与 scipy 单跑该文件 | — | `1 skipped`（同一 skip 原因，说明不补 scipy 守卫会被 scipy 阻断） |
| 正常环境全量 | 355 passed / 0 failed / 5 skipped（基线） | **355 passed / 0 failed / 5 skipped**，退出码 0 |
| 正常环境单跑该文件 | 5 passed | **5 passed**（用例仍真实运行，未变成 skip） |
| `--continue-on-collection-errors` 合成对照 | 无 flag：exit 2 / 健康用例 0 条运行 | 有 flag：exit 1 / 健康用例 1 passed + 1 error |
| tests/ 顶层非 `.[test]` 依赖命中 | 1 处（`tests/test_adnum_wave1_case.py` 的 `torch`，传递出 `scipy`） | 0 处 |
| YAML 静态解析 | — | `yaml.safe_load` 通过 |

复现错误段（修复前，屏蔽 torch）：

```
==================================== ERRORS ====================================
_______________ ERROR collecting tests/test_adnum_wave1_case.py ________________
ImportError while importing test module '.../tests/test_adnum_wave1_case.py'.
Traceback:
tests/test_adnum_wave1_case.py:10: in <module>
    import torch
E   ModuleNotFoundError: import of torch halted; None in sys.modules
=========================== short test summary info ============================
ERROR tests/test_adnum_wave1_case.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 warning, 1 error in 1.05s
EXIT=2
```

修复后屏蔽 torch 全量尾部：`350 passed, 6 skipped, 1 warning in 24.74s`（EXIT=0）。
正常环境全量尾部：`355 passed, 5 skipped, 1 warning in 28.77s`（EXIT=0）。
正常环境该文件：`5 passed, 1 warning in 3.72s`（EXIT=0）。

## ④ 与议程假设的对照

议程文档 `docs/research/agenda_2026-12.json` 中无 W1-FIX-CI 条目（属 W1 收口测试/CI 修复线，非案例项），故本单对照的是协调官给出的三条前提假说：

| 假说 | 检验 | 结论 |
|---|---|---|
| H1：CI 红灯的真因是 `tests/test_adnum_wave1_case.py` 顶层 `import torch` 引发的收集期 ImportError，导致套件一条未跑 | 屏蔽 torch 复现 → exit 2 且错误精确指向该文件第 10 行；改为 `importorskip` 后 exit 0 | **证实** |
| H2：只有 torch 一个缺失依赖 | grep 审计 + 被导入模块读码 → `ad_local_jvp`/`benchmark` 顶层还 `import scipy.sparse`，scipy 同样不在 `.[test]` | **部分证伪**：只加 torch 守卫，CI 仍会在 `import ad_local_jvp` 处因 scipy 收集失败；故一并加 scipy 守卫 |
| H3：仅改用例即可让 CI 恢复 | 合成对照：无 `--continue-on-collection-errors` 时任一模块收集错误仍会以 exit 2 中断整套用例 | **证伪**：workflow 需同时加该 flag 才"不再一条用例都不跑" |

## ⑤ 注意点 / 未做

- **未在 CI 安装 torch/scipy**：`.[test]` extra 未改，与仓内 `pytest.importorskip` 惯例一致；代价是 CI 上该模块 5 条用例为 skipped（不覆盖 adnum_wave1 的数值断言）。是否增加带 torch 的独立作业留给后续议。
- 模块级 `importorskip` 的计数语义：pytest 把整个模块记作 1 条 skip，因此屏蔽 torch 全量为 350 passed / 6 skipped（而非 350 / 10）。
- 屏蔽 torch 后单跑该文件退出码为 5（"no tests collected"，仅跳过），这是单文件场景下的预期行为；全量场景退出码 0。
- 未改任何既有断言、未改案例/参考实现、未碰 `benchmarks/cases/index.json` 与 `build_index.py`（并行单在改）。
- 议程自检 `python3 docs/research/check_agenda_2026-12.py` 当前以退出码 1 报 `AG-08-BEM-WIGLEY-MICHELL: type=add_case but case_id ... already exists`，属与本单无关的既有失败（并行新增案例已落地对应目录），本单未触碰议程文件与案例目录。
- 本地未实测当归档的 CI runner 的完整 pip 安装流程（无网络安装需求，仅用模块屏蔽近似 `.[test]` 环境）；近似方式是 `sys.modules[...] = None`，与 CI 真实 ImportError 等价。

## ⑥ 结论

DONE。修复前屏蔽 torch 全量退出码 2（1 error，套件一条未跑）；修复后屏蔽 torch 全量退出码 0（350 passed / 6 skipped，被改用例为 skipped）；正常环境全量 355 passed / 0 failed / 5 skipped（与该文件入库前基线一致），且 `tests/test_adnum_wave1_case.py` 单跑 5 passed，用例仍真实运行。附带发现并修复：同文件的传递依赖 `scipy` 亦不在 `.[test]` 内，已一并加 `pytest.importorskip("scipy.sparse", ...)`；workflow 增加 `--continue-on-collection-errors` 并经合成对照验证有效。
