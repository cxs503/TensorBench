# REPORT — W1P-AG-10S：TP-CI-ARCH-MATRIX 案例规格与生成式案例索引

日期 2026-12-28；仓 TensorBench；锚点 W1P-AG-10S（议程 AG-10 拆分单）；交付：案例规格 + CI 证据契约 + 生成式案例索引。

本单交付物是**规格、契约与索引**，不是 CI 结果：`ci_evidence.json` 由兄弟仓 CI 矩阵实现单产出，本仓未提交任何证据文件，也未写任何指标数值结果，案例状态为 `pending`。

## 1. 案例介绍

对象不是物理场量，而是一条工程可验证性命题（议程 AG-10 假设原文）：

> If the three core repositories run their core test suites on a single commit under at least two instruction-set architectures and assert that a vectorised or hand-written kernel path is actually taken on the target ISA (not a silent scalar fallback), then a compile-time regression on the non-x86 path is caught by CI rather than by a timing anomaly.

背景：兄弟仓 TensorPhysics 的 CI 普查基线为 **1 种指令集架构**（1 architecture (x86-64 hosted runners) across 12 workflows），即单架构 CI；静默回落到标量路径无法靠计时发现，因为回落只会让性能变差而不报错。

验收原文（议程 AG-10）：

- pass: Core tests of at least three repositories green on the same commit under >= 2 architectures, a compile-time probe asserts the intended kernel path per architecture, and the case index lists every anchor case with its status
- fail: Only compilation is checked (no execution), the kernel-path assertion passes on the fallback, or CI stays single-architecture

参考出处（议程 AG-10 `benchmark_anchor.source`）：12 个工作流文件全部 `runs-on ubuntu-latest`、Python 矩阵 3.10/3.11/3.12 的普查。参考值 2，比较符 `>=`，容差 0。

## 2. 怎么做的

1. **读契约**：`docs/BENCHMARK_SPEC.md`（身份/工作负载/指标/验收/环境/结果六节）、既有案例 `benchmarks/cases/suboff/spec.json`、`schemas/` 目录清单、`tensorbench/runner.py` 的 `_validate_spec` 与 `tensorbench/criteria.py` 的比较符/聚合白名单。
2. **只读取议程与复核**：从兄弟仓 TensorPhysics 的 `docs/research/hpc_agenda_2026-12.json` 与 `docs/research/review_hpc_agenda_2026-12.json` 各取 AG-10 一条（复核 verdict=PASS，建议 `wave1.action=split`：先在本仓落案例规格，再做兄弟仓 CI 矩阵）。未修改兄弟仓任何文件。
3. **写规格** `benchmarks/cases/tp_ci_arch_matrix/spec.json`：3 个任务指定指标 + 1 个议程要求的 `repositories_green`（议程 pass 条件写明「至少三个仓」）；4 条判据全部为数值阈值比较；`evidence_contract` 定义证据文件字段与三条规则；硬件仅写 `x86-64`／`arm64` 指令集名。用 runner 的 spec 校验函数验证通过。
4. **写契约校验脚本** `benchmarks/cases/tp_ci_arch_matrix/workload.py`：结构校验证据（缺字段/非法 commit/重复腿/标签非法）→ 失败退出码 2；缺证据文件 → 打印 `NOT-RUNNABLE (pending sibling CI implementation mission)` 并以退出码 3 结束，**不写任何输出**；有合法证据时推导四个指标、按 `tensorbench.criteria` 评估判据，并写出 `metrics.json` 与符合 `schemas/benchmark-result.schema.json` 的 `result.json`（落盘前自行做 schema 校验）。
5. **写索引生成器** `benchmarks/cases/build_index.py`：扫描 `benchmarks/cases/*/spec.json`，为每个案例输出 id／anchor／status／指标名，确定性写出 `benchmarks/cases/index.json`；`--check` 模式在索引过期时返回 1。
6. **测试** `tests/test_tp_ci_arch_matrix_case.py`：19 条单测覆盖合法两架构证据通过、缺证据 NOT-RUNNABLE、单架构不达标、回落路径探针不通过、compile-only 腿不计绿、测试失败腿不计绿、单仓多提交不计绿、结构非法证据、索引覆盖与过期检测、重复案例 id 报错。

## 3. 结果

### 3.1 CI 证据契约字段表（`spec.json#evidence_contract`）

| 字段 | 类型 | 约束 |
|---|---|---|
| `repo` | — | string, repository name as listed in workload.configuration.required_repositories |
| `commit` | — | string, hexadecimal revision of that repository, identical for every architecture leg of the same repository |
| `arch` | — | string, instruction-set family (for example x86-64 or arm64) |
| `tests_green` | — | boolean, true only when the repository core test suite actually ran and passed |
| `label` | — | string, one of run (tests executed) or compile-only (build/emulation leg that proves compilation only) |
| `kernel_path_probe` | — | object mapping kernel name to non-empty string naming the kernel path actually taken at run time |
| `kernel_path_expected` | — | object with the same kernel names giving the non-empty string path that must be taken on this architecture |
| `workflow` | — | optional string, CI workflow file that produced the leg |

规则：

- A record with label compile-only never counts towards architectures_green or repositories_green; it must be labelled honestly.
- kernel_path_probe[k] must equal kernel_path_expected[k] for every kernel k, and neither value may contain a fallback path token, otherwise kernel_path_asserted is 0.
- Each repository carries exactly one pinned commit value; a repository whose legs report more than one commit contributes no green leg.

### 3.2 指标与判据（规格冻结，测试后不复调）

| 指标 | 单位 | 判据 | 阈值 | 说明 |
|---|---|---|---|---|
| `architectures_green` | count | `>=` | 2 | Number of distinct instruction-set architectures on which every required repository has a record with tests_green=true, label=run, a passing kernel-path probe, and the single commit pinned for that repository. |
| `kernel_path_asserted` | bool_as_1_or_0 | `>=` | 1 | 1. |
| `repositories_green` | count | `>=` | 3 | Number of required repositories that have a green run record on at least min_architectures distinct architectures at one pinned commit with passing kernel-path probes. |
| `case_index_complete` | bool_as_1_or_0 | `>=` | 1 | 1. |

### 3.3 案例索引统计（`benchmarks/cases/index.json`）

案例数 **4**；status 分布：experimental=3、pending=1。

| id | 锚点 | status | 指标数 |
|---|---|---|---|
| `dtmb5415_fr028` | — | `experimental` | 5 |
| `kvlcc2_fr0142` | — | `experimental` | 5 |
| `suboff_fr02` | — | `experimental` | 5 |
| `TP-CI-ARCH-MATRIX` | W1P-AG-10S / AG-10 | `pending` | 4 |

### 3.4 实测验证（本机，全部 CPU、秒级）

| 检查 | 命令 | 结果 |
|---|---|---|
| 规格校验 | `python3 -c` 调 `tensorbench.runner._validate_spec` + `criteria.metric_contracts` | 通过；声明指标 4 个与 workload 产出一致 |
| 案例单测 | `python3 -m pytest tests/test_tp_ci_arch_matrix_case.py -q` | 19 passed |
| 既存测试回归 | `python3 -m pytest tests/ -q` | 299 passed, 5 skipped |
| 索引一致性 | `python3 benchmarks/cases/build_index.py --check` | 通过（4 案例，experimental 3 / pending 1） |
| 缺证据行为 | 以不存在的证据路径跑 `workload.py` | 退出码 3，stderr 含 `NOT-RUNNABLE`，未生成 metrics/result |
| 站点信息闸门 | `site_gate.scan_strict` 扫描 6 个新增文件 | 全部 `[]` |

证据状态：`benchmarks/cases/tp_ci_arch_matrix/ci_evidence.json` **不存在**（由兄弟仓实现单产出），因此没有任何指标数值可报；案例 status=`pending`。

## 4. 结果图

无图。理由：本单交付物是规格文件、证据契约校验脚本与生成式索引，不产生任何物理场量或测量序列；唯一的数值是计数与布尔标志，且其取值依赖尚未产出的 CI 证据（当前按 NOT-RUNNABLE 退出），绘图会给出无证据支撑的视觉暗示。

## 5. 注意点

- **双状态字段的语义**：`benchmark.status=proposed` 遵循 `docs/BENCHMARK_SPEC.md` §1 的枚举（proposed/experimental/validated/deprecated）；顶层 `status=pending` 是索引读取的案例生命周期状态，表示证据未产出。`build_index.py` 优先读顶层字段并记录 `status_source`。
- **回落路径判定**：探针要求实际路径等于期望路径，且两者都不得含 `scalar/generic/portable/fallback` 等回落词；即使证据把回落路径写成「期望路径」也不通过——这正是议程的证伪条件「内核路径断言在回落路径上也能通过」。
- **compile-only 不计绿**：仅编译或仿真构建的架构腿不得计入 `architectures_green`／`repositories_green`，避免把「只编译」冒充「测试全绿」。
- **单仓多提交不计绿**：同一仓的两个架构腿提交不一致时整仓不计绿，防止拼凑不同提交得到假的两架构全绿。
- **未伪造结果**：仓内没有 `ci_evidence.json`，也没有任何案例目录下的 `metrics.json`／`result.json`；缺证据时 workload 退出码 3，不写文件。经 `tensorbench.cli run` 调用时，这次执行会以无指标的失败执行留痕（诚实记录，而非伪造指标）。
- **范围**：未改 `.github/`（含本仓自己的工作流）、未改其它三个案例、未改兄弟仓任何文件；未改 `docs/research/` 下既有议程/复核/愿景/报告文件。
- **索引 id 来源**：优先 `anchor.case_id`，其次 `workload.configuration.case_id`，再次命令参数 `--case_id`，最后目录名；因此既有三个阻力案例的 id 与议程 `existing_tensorbench_case_ids` 一致（dtmb5415_fr028 / kvlcc2_fr0142 / suboff_fr02）。

## 6. 误差判定

- 本单没有物理量的基准值，不存在相对误差可比；判据是布尔/阈值比较：`architectures_green >= 2`（参考值 2，容差 0）、`kernel_path_asserted >= 1`、`repositories_green >= 3`、`case_index_complete >= 1`。
- 是否 <3%：**不适用**。本单不产出任何测量指标值（CI 证据待兄弟仓实现单产出），因此不宣称任何测量达标；可机器判定且已实测的只有两项：索引完整（`build_index.py --check` 通过）与缺证据路径返回 NOT-RUNNABLE（退出码 3）。
- 诚实结论：案例当前为 `pending`，尚未运行到判据评估；若证据落地后只有一种架构测试全绿，或探针在回落路径上仍为真，则该案例按预声明判据失败（对应议程证伪条件），不得改写阈值。
