# REPORT — W1-FIX-CI2：无 torch 的 CI 单元测试作业转绿

日期 2026-12-29；仓 TensorBench；锚点 W1-FIX-CI2。交付：`tests/test_stencil_case.py`（主修复）、`tests/test_adnum_wave1_case.py`（同类可选依赖导入健壮性）、本报告。

## 1. 目标与口径

**决策**：在 CI 单元测试作业不安装 torch 的既定条件下（`.github/workflows/tests.yml`：`pip install -e ".[test]"` 后运行完整 pytest），让必须真跑 torch 工作负载的用例按仓内惯例 skip，而其余不需要 torch 的用例继续运行；不改 CI、不在 CI 装 torch、不改既有断言。

**备选方案**：
1. 在 CI 安装 torch —— 拒绝：超出本单范围，显著增加作业时间与体积，且与「torch 是可选依赖」的仓内约定冲突。
2. 在模块顶层整体 `importorskip("torch")` —— 拒绝：会把同模块中不依赖 torch 的 spec 契约测试与已提交记录健全性测试一并跳过，削弱覆盖。
3. 仅在真正执行工作负载的入口处检查 torch 可导入性 —— **采用**：`_metrics()` 是本模块中唯一触发子进程运行工作负载的地方，只影响两条调用它的用例。

**假设**：两条失败源于无 torch 时子进程导入工作负载脚本失败（退出码 1），而非基准算法或已提交记录有问题；把跳过范围限定在 `_metrics()` 后，同模块其余用例应继续通过，且在有 torch 的环境里两条用例应照常真实执行并通过。

**判据（先于改动确定）**：
- 假 torch 条件（用 `PYTHONPATH` 注入一个顶层 `raise ImportError` 的 `torch` 模块，对 pytest 进程及其子进程同时生效）：全量 `tests/` 退出码 0、failed=0；被改的两条用例为 skipped；同模块其余 4 条 passed。
- 正常 torch 环境：全量 `tests/` failed=0；被改的两条用例运行并通过（不是 skip）。
- `.github/workflows/tests.yml` 仍为合法 YAML；CI 配置不需要改动。

**指标与基线**：全量 passed/skipped/failed/error 计数与退出码；目标模块 `tests/test_stencil_case.py` 的逐用例结果；基线为合并提交 3e835865c55a（其 CI 记录为 2 failed / 345 passed / 9 skipped / 356 collected）。

## 2. 方法

1. **复现**：在 `PYTHONPATH` 注入仅含一行 `raise ImportError("No module named 'torch'")` 的假 `torch.py`，使 pytest 进程与 `subprocess.run([sys.executable, ...])` 启动的子进程都看到「torch 存在但导入失败」，与 CI 的真实缺失条件等价地对工作负载脚本施压。不用 `sys.modules` 屏蔽（那不影响子进程）。
2. **定位**：直接运行工作负载脚本确认退出码 1 与 traceback；再在基线提交上运行目标模块与全量套件，记录失败段与计数。
3. **修复**：在 `tests/test_stencil_case.py` 的 `_metrics()` 开头做一次真实导入尝试，捕获 `ImportError` 后 `pytest.skip("stencil2d5pt workload needs torch (optional dependency)")`；不使用 `find_spec`/`which` 等存在性探测（假 torch 下会误判为存在）。
4. **同类排查**：用同一假 torch 跑全量 `tests/`。发现 `tests/test_adnum_wave1_case.py` 在 pytest 9.2 下发生收集期 ERROR：该版本 `pytest.importorskip` 的默认 `exc_type` 已改为 `ModuleNotFoundError`，而假 torch 抛出的 `ImportError` 不是 `ModuleNotFoundError`；CI 的真实缺失抛 `ModuleNotFoundError` 时该模块原本会 skip。将其顶层可选依赖导入改为真实 import + 捕获 `ImportError` 后模块级 skip，保留原有 skip 原因；不改任何断言。其余失败无。
5. **验证**：假 torch 全量与正常环境全量各跑一次；目标模块在两种条件下各跑一次；检查 YAML；对改动文件与报告执行站点信息扫描；`build_index.py --check` 确认索引未被触碰且一致。
6. **环境控制**：同一 Python 3.11 与 pytest 9.2.0，同一工作树，仅切换 `torch` 的可导入性；未改动 `benchmarks/cases/` 任何内容、未改动 `.github/workflows/`、未在 CI 安装 torch。单进程短测试，无 GPU、无远端算力。

## 3. 结果表

### 3.1 基线复现（原始代码，假 torch）

目标模块 `tests/test_stencil_case.py`：**2 failed, 4 passed**。
失败段中两处异常均为：

```text
subprocess.CalledProcessError: Command '['python3', '<checkout>/benchmarks/cases/stencil2d5pt/stencil2d5pt_torch.py', '--backend', 'cpu', '--warmup-sweeps', '2', '--out', '<out>']' returned non-zero exit status 1.
subprocess.CalledProcessError: Command '['python3', '<checkout>/benchmarks/cases/stencil2d5pt/stencil2d5pt_torch.py', '--backend', 'cpu', '--warmup-sweeps', '2', '--out', '<out>', '--warmup-sweeps', '5']' returned non-zero exit status 1.
```

直接执行该工作负载脚本同样得到退出码 1，根因为 `import torch` 失败。

*基线全量（同环境、同假 torch）*：**2 failed, 348 passed, 5 skipped, 1 error**，退出码 1；其中 1 error 是 `test_adnum_wave1_case.py` 的收集期 ERROR（见 2.4），5 skipped 来自发布类用例的本地环境条件跳过。CI 记录（3e835865c55a）为 2 failed / 345 passed / 9 skipped / 356 collected；其 skipped 数多于本地是因为发布类用例在 CI 环境下的条件跳过更多，与本次改动无关。

### 3.2 修复后对照

| 条件 | 套件范围 | passed | skipped | failed | error | 退出码 |
|---|---|---:|---:|---:|---:|---:|
| 假 torch（修复前基线） | 全量 | 348 | 5 | 2 | 1 | 1 |
| 假 torch（修复后） | 全量 | 348 | 8 | 0 | 0 | 0 |
| 正常 torch（修复后） | 全量 | 355 | 5 | 0 | 0 | 0 |
| 假 torch（修复前基线） | 目标模块 | 4 | 0 | 2 | 0 | 1 |
| 假 torch（修复后） | 目标模块 | 4 | 2 | 0 | 0 | 0 |
| 正常 torch（修复后） | 目标模块 | 6 | 0 | 0 | 0 | 0 |

- 目标模块在假 torch 下：两条依赖工作负载的用例（`test_workload_reproduces_reference_error`、`test_warmup_sweeps_do_not_contaminate_the_measured_field`）恰好变为 skipped，**相对基线新增 skipped = 2**；spec 契约（1 条）与已提交记录检查（3 条，含参数化）继续 passed。
- 全量在假 torch 下相对基线 skipped 增加 3：除目标模块 +2 外，`test_adnum_wave1_case.py` 由收集期 ERROR 变为 skip（+1），这是 pytest 9.2 的 `importorskip` 默认异常类型所致，属于同类可选依赖健壮性修复。
- 正常 torch 下目标模块 6 passed、全量 355 passed / 5 skipped / 0 failed，说明未把真实执行路径跳过。
- `.github/workflows/tests.yml` 仍通过 `yaml.safe_load` 校验；`benchmarks/cases/build_index.py --check` 输出 `index OK: 12 cases`；索引文件未改动。

## 4. 与预期的对照

| 预期 | 实测 | 判定 |
|---|---|---|
| 假 torch 下基线出现 2 条 stencil 失败，异常含 CalledProcessError 命令行 | 目标模块 2 failed，两处 CalledProcessError 命令行已记录 | 符合 |
| 假 torch 全量退出码 0、failed=0 | 348 passed / 8 skipped / 0 failed / 0 error，退出码 0 | 符合 |
| 被改用例在无 torch 时 skipped，且相对基线新增 skipped 恰为 2 | 目标模块 2 skipped（新增恰为 2）；全量因同类 adnum 收集错误修复额外 +1 skipped | 符合（全量 +1 为可归因的同类修复） |
| 正常 torch 全量 failed=0，被改用例运行通过 | 355 passed / 5 skipped / 0 failed；目标模块 6 passed | 符合 |
| 不改 CI、不改 index、不改断言 | 仅改两个测试文件和本报告；YAML 合法；index --check 通过 | 符合 |

## 5. 注意点 / 未做

- **pytest 版本语义**：在 pytest 9.2.0 中 `pytest.importorskip` 默认只捕获 `ModuleNotFoundError`；假 torch 以 `ImportError` 形式失败时不会触发 skip，而是传播。因此本单使用真实 `import` + 捕获 `ImportError`，在 pytest 8 与 9 上都可同时覆盖「模块缺失」与「模块导入异常」两种情况。CI 的真实缺失（`ModuleNotFoundError`）原本即可被原有写法覆盖，此项修改是为验证条件与健壮性服务的同类修复。
- **环境差异**：本地全量 skipped 计数少于 CI 记录，来自发布类用例对本地检出/数据库等条件的跳过；不属于本单改动范围，已按同一环境基线对照。
- **未做**：未在 CI 安装 torch；未改动工作流、基准案例、索引及其生成器；未改动既有断言；未处理与 torch 无关的发布类条件跳过；未进行远端算力执行或 GPU 运行。

## 6. 结论

本单为测试基础设施修复，无物理场量云图或数值对比曲线，故不附 figures（结果均以计数表呈现）。


**DONE**。在模拟无 torch 的条件下，全量单元测试由基线 2 failed（目标模块）转为 0 failed、退出码 0；目标模块中两条真实执行 torch 工作负载的用例被跳过（相对基线新增 skipped 恰为 2），同模块其余 4 条继续通过。正常 torch 环境下全量 0 failed，目标模块 6 条用例全部真实执行并通过。CI 配置与案例索引未改动且自检通过。
