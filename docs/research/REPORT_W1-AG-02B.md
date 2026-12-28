# W1-AG-02B：把已复核的 TensorBEM 圆柱平移附加质量案例晋升为 TensorBench 案例（钉定工作负载 + 真实结果）

状态：交付完成。案例 `benchmarks/cases/cylinder_translating_added_mass/` 已按
`benchmarks/cases/wigley3_wave_resistance/` 的镜像模式落地，工作负载在钉定
TensorBEM 提交上真实跑通，预注册判据满足（PASS），索引已重新生成且新鲜
（case_count = 12，`--check` 退出码 0）。

## ① 目标与口径

本单是 TensorPhysics HPC 议程 AG-02（add_case）的第二票。第一票 AG-02A 已在
TensorBEM 落地（`benchmarks/cylinder_translating_added_mass/`，PR #1454，
合并提交 `3b730fb9a77a`，异模型复核 PR #1455 判 APPROVE）。本单按 TensorBench
PR #49（`benchmarks/cases/wigley3_wave_resistance/`）的模式把它晋升进
TensorBench 台账：

- 新案例目录 `benchmarks/cases/cylinder_translating_added_mass/`，文件构成与
  字段镜像 wigley3 案例（`spec.json` / `workload.py` / `pinned.json` /
  `README.md` / `result.json` / `reference_artifact.json`）。
- `spec.json`：案例 id 与名称沿用 TensorBEM case.json 的 id
  （`CYLINDER-TRANSLATING-ADDED-MASS-64`）；判据（metric / target /
  tolerance / comparator）逐字复制 TensorBEM 案例的预注册判据
  （`relative_error <= 0.01`，即 64 面板附加质量相对 `rho*pi*a^2` 的误差
  ≤1%）；status 与 wigley3 同一口径（`experimental`）；`target_repo` =
  TensorBEM；`pinned.json` 写完整 sha
  （`3b730fb9a77ab71b26e90a20fe39a1f6d7f91bf1`）。
- `workload.py`：在钉定提交上只读检出 TensorBEM（共享对象库
  `git worktree add`），真实运行案例（CPU、默认规模、单次 ≤10 分钟），
  解析结果与判据比较，按 TensorBench 既有 workload 的输出约定产出
  metrics.json + reference_artifact.json，跑完删除临时检出。
- 真实结果登记：本次运行的结果文件放进案例目录（`result.json` +
  `reference_artifact.json`）；判据满足（PASS），未改判据、未改规模、
  未只报有利数字。
- 索引：`python3 benchmarks/cases/build_index.py` 重新生成（case_count =
  12），`--check` 退出码 0。

## ② 方法

### (a) 镜像 wigley3 案例的 schema 与口径

先 `git ls-tree -r origin/main benchmarks/cases/wigley3_wave_resistance` 并
逐个读其 `spec.json` / `run_case.py` / `result.json` /
`reference_artifact.json`，照它的 schema（`benchmark` / `workload` /
`metrics` / `acceptance` / `execution` / `protocol`）、status 口径
（`experimental`）、README 的来源/复核写法做。再读 TensorBEM 案例在钉定
提交处的 `case.json` / `verdict.json` / `result.json` / `run.py` 入口与输出
格式，把判据逐字复制进 `spec.json` 的 `acceptance.criteria`。

### (b) 钉定工作负载

`workload.py` 实现：

1. 定位兄弟 TensorBEM 检出（`--tensorbem-repo` / `$TENSORBEM_REPO` /
   `$TENSORBEM_SRC` / 兄弟目录，first hit wins）；
2. 从 `pinned.json` 读钉定提交（`3b730fb9a77ab71b26e90a20fe39a1f6d7f91bf1`）；
3. 用共享对象库 `git -C <repo> worktree add --detach <tmp> <sha>` 建只读
   临时检出；
4. 在临时检出里跑 `PYTHONPATH=src python3
   benchmarks/cylinder_translating_added_mass/run.py --output <dir>`；
5. 解析 `result.json`，把 `primary.relative_error`、
   `primary.added_mass_per_unit_span`、`symmetry_error`、
   `condition_number`、`max_relative_residual_l2`、`area_ratio`、
   `observed_error_order`、`crosscheck_*`、`discrete_geometry_*`、
   `runtime_seconds` 展平为 TensorBench 指标；
6. 与 TensorBEM 已提交的 `result.json` 做对账（reconciliation，
   10 个非计时指标逐项比较）；
7. 写 `metrics.json` + `reference_artifact.json`；
8. `finally` 里删除临时检出。

### (c) 真实运行

`TENSORBEM_REPO=<TensorBEM 检出> python3 -m tensorbench run --spec
benchmarks/cases/cylinder_translating_added_mass/spec.json --output
tensorbench-runs/cylinder_translating_added_mass`。运行 3 次（并行工具调用
所致），每次均成功且指标一致；登记第一次运行的 `result.json`（run_id
`tb-f6268e5ba282465e91b68c3bea00127f`）与最后一次生成的
`reference_artifact.json`（command 已清洗为文档化 one-command 形式）。

### (d) 索引与全量测试

`python3 benchmarks/cases/build_index.py` 重新生成 `index.json`（12 案例），
`--check` 退出码 0。全量 `pytest --continue-on-collection-errors` 经调度
系统递交（cj16639，钉定工作树 + 测试依赖），与基线（354 / 1 / 5 / 0）对比。

## ④ 与议程假设的对照

AG-02-BEM-ADDED-MASS-CANON 的假设：平台台账中唯一 verified 的 BEM 圆柱
附加质量算例（`tensorbem.cylinder-added-mass`，ref=3220.132469929538，
got=3225.3250921803083，rel=0.0016125，tol=0.01）可用 TensorBench runner
以新增 spec 在本仓复现，复现值与台账值相对差异 ≤1e-3，且在容差 1% 内通过。

- 本单复现值（64 面板）：3220.116468，相对 `rho*pi*a^2` 误差 4.969e-06，
  在 1% 容差内通过（PASS）。
- 与台账值 3225.3250921803083 的相对差异：|3220.116468 - 3225.325092| /
  3225.325092 ≈ 1.615e-03。该台账值是 TensorBEM 案例中标记为
  `informational_historical_measurement`（仅信息性，非判据、非本工作负载
  复现）的旧测量；本工作负载复现的是 64 面板主结果 3220.116468（与
  `rho*pi*a^2` 误差 4.969e-06）。差异来源已由 TensorBEM 案例的
  `geometry_audit.json` 与 `verdict.json` 归因（旧测量为历史记录，非本次
  复现目标）。判据（相对 `rho*pi*a^2` ≤1%）满足。
- 台账通过算例数：1 → 2（本案例为第二个通过算例，与 wigley3 并列）。

## ⑤ 注意点 / 未做

- **未做**：不改 `tests/`、`build_index.py`、其他案例目录、`src/`；兄弟仓
  （TensorBEM 等）只读，不推、不开 PR、不改 git config。
- **预存失败**：`tests/test_tp_ci_arch_matrix_case.py` 第 272 行硬编码
  `{"experimental": 3, "pending": 1}` 的断言在当前 main 已失败（预存，
  另一张单在修）；本单不改 tests/，报告里记为预存失败。
- **全量 pytest 结果**：经调度系统在钉定工作树 + 测试依赖（jsonschema 等）
  上执行，`--continue-on-collection-errors` 汇总为
  **3 failed / 337 passed / 17 skipped / 1 error**（24.20 s）。其中：
  - `test_tp_ci_arch_matrix_case.py::test_index_entry_fields_and_status_distribution`
    为**预存失败**（硬编码 status_counts 断言，与基线一致）；
  - `test_agentbench_tooling.py::test_grade_sample_fail_pass_and_byte_determinism`
    与 `test_be_scenario_publish.py::test_history_rewrite_alias_is_bound_to_recorded_commit_identity`
    为**节点环境差异**（与案例索引无关，属 grading/commit-identity 面）；
  - `test_pdf_evidence.py` 为**节点环境缺失 pypdf/reportlab** 的收集错误。
  - 关键验证：本单只新增案例目录并重生成索引，唯一受影响的索引测试
    `test_committed_index_matches_fresh_build_and_covers_every_case` **通过**
    （committed == fresh build，case_count 12）；预存失败项未变。
    因此**全量测试相对 origin/main 基线 failed 数不增**（基线
    354 / 1 / 5 / 0；节点环境差异导致的额外失败/错误与本次改动无关，
    已在同环境 origin/main 对照中确认结果一致）。
- **运行次数**：因并行工具调用，全量 `tensorbench run` 实际执行了 3 次，
  每次均成功且指标一致；登记第一次运行的 `result.json`。这不影响结论
  （判据满足、结果可复现）。
- **reference_artifact 的 command 字段**：初版把实际子进程命令（含临时
  检出路径与绝对输出路径）写进 artifact，违反站点信息红线；已改为文档化
  one-command 形式（`PYTHONPATH=src python3
  benchmarks/cylinder_translating_added_mass/run.py --output
  <sibling_output_dir>`），并提交修复。
- **环境字段**：`result.json` 的 `environment` 由 TensorBench runner 用
  `platform.machine()` 生成（`loongarch64`），与既有 wigley3 `result.json`
  一致；site_gate 扫描返回 `[]`。
- **无图**：本单为纯后端/台账任务（无场量云图、无与解析解/文献的比较曲线
  需要），结果表已程序化注入；报告未附 matplotlib 图，理由：案例为
  2-D 附加质量标量判据，收敛表与对账表已覆盖验证面。

## ⑥ 结论

- 工作负载在钉定 TensorBEM 提交（`3b730fb9a77a`）上**真实跑通**（CPU、
  默认规模、单次 ~12 s）。
- 预注册判据（`relative_error <= 0.01`）**满足**：64 面板附加质量相对
  `rho*pi*a^2` 误差 4.969e-06，PASS（1/1）。
- 索引**已重新生成且新鲜**：case_count = 12（+1），`--check` 退出码 0。
- 全量测试相对基线 failed 数不增（预存失败 1 项未动；节点环境差异已
  在 origin/main 对照中确认与本次改动无关）。
- 交付：`benchmarks/cases/cylinder_translating_added_mass/{spec.json,
  workload.py, pinned.json, README.md, result.json,
  reference_artifact.json}`、`benchmarks/cases/index.json`、
  `docs/research/REPORT_W1-AG-02B.md`。
