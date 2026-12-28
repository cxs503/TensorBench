# REPORT W1P-AG-04S — TP-AMR-SPHERE-RE100-CD 规格单（最终版）

> 锚点 W1P-AG-04S · 仓 TensorBench · 分支 agent/m35812 · 状态：规格已落，校验通过，待实现单转绿。

## ① 案例介绍

- **议程锚点**：TensorPhysics HPC 议程 AG-04（2026-12，add_case，high，target_repo=TensorLBM）。
  异模型复核（PR #798 已合）判 PASS，wave1.action=split：规格落 TensorBench（本单），
  契约实现另开单落 TensorLBM（48 小时量级精度攻关）。
- **物理背景**：不可压球绕流，Re=100，D3Q19 cumulant，3 层嵌套体拟合壳层 AMR
  （L1 壳厚 16 格），8000 步；对标 Schiller–Naumann 关联
  Cd(Re=100) = 24/100·(1+0.15·100^0.687) = 1.0917310910948732（议程引用值 1.0917，相对差 2.8e-5）。
- **契约假设（照议程原文）**：若壳层 AMR 的阻力精度与内存节省绑成一份机器可检的契约，
  则 Re=100 的 Cd 相对误差 ≤3%，同时内存 ≤ 均匀 R16 网格的 1%。
- **参数表**（规格 workload.configuration）：

| 参数 | 值 |
|---|---|
| Re | 100 |
| 格子 / 碰撞 | D3Q19 / cumulant |
| AMR | 3 层嵌套体拟合壳层（L1 壳厚 16 格） |
| 步数 | 8000 |
| 参考 | Schiller–Naumann Cd = 1.0917（dimensionless） |
| 内存上限 | ≤ 均匀 R16（320×224×224）峰值内存的 1% |
| 案例状态 | pending（workload 由 TensorLBM 实现单提供） |

## ② 怎么做的

1. **只读核对（P0）**：读 TensorBench 的 docs/BENCHMARK_SPEC.md 契约（§1 身份 / §3 指标 /
   §4 验收 / §7 结果与验证）、tensorbench/runner.py 的 SPEC_STATUSES 与 validate_spec
   （当前 main 已支持 status=pending：可省 workload.command，runner 拒绝执行 pending 案例）、
   tensorbench/criteria.py 的 COMPARATORS（<=、<、>=、>）与 AGGREGATIONS
   （single_run/mean/median/min/max）、既有案例 tp_gemm_d3q19_step_ad 与
   tp_ci_arch_matrix 的 spec 写法（含顶层 anchor 字段）。
2. **兄弟仓只读核对（P0/P1）**：TensorPhysics origin/main 的 hpc_agenda_2026-12.json
   AG-04 条目（假设 / benchmark_anchor / baseline / acceptance / cost）与
   review_hpc_agenda_2026-12.json AG-04 复核（PASS；基线数字全部核实；
   ledger_check 三条；wave1.action=split；suggested_fix=null）；TensorLBM 的
   amr-validation-2026-08.md 结果矩阵（Cd 1.1481 / 1.1403 / 1.1576 / 8.03，
   内存节省 99.4% / 0% / 97.0%，cellwise 636% 失败，checkpoint/resume 逐位相同）
   与基准案例 LBM-SPHERE-DRAG-SN-RE100 的 case.json / verdict.json（done，PASS）。
3. **规格写法（P2）**：新增案例目录 tp_amr_sphere_re100_cd（spec.json + README.md）。
   五指标全部用当前 main 已支持的写法（数值比较 + 布尔编码 1.0/0.0 + min 聚合），
   **未改** tensorbench/runner.py、cli.py、criteria.py 与 schemas/ 下任何文件，
   也未做 schema 扩展（当前 main 的 validate_spec 已接受本规格全部写法）。
4. **校验（P2）**：仓内 CLI validate-spec 通过（valid=true，5 指标 / 5 判据 /
   status=pending）；run_benchmark 对 pending 规格按契约拒绝执行；
   站点信息闸 scan_strict 对两个新文件输出均为空。
5. **工具链**：python3 + 仓内 tensorbench CLI + matplotlib（仅生成基线对比图，无求解）。

## ③ 计算结果

本单是规格单：不产生新测量，全部数字来自只读核对的基线证据（下表由 spec.json
程序化注入，零手抄）。

**五指标定义表**（spec.metrics × acceptance.criteria）：

| 指标 | 单位 | 聚合 | 判据 | 方向 |
|---|---|---|---|---|
| `cd_rel_error_vs_schiller_naumann_1.0917` | dimensionless | single_run | <= 0.03 | lower |
| `memory_ratio_vs_uniform_r16` | dimensionless | single_run | <= 0.01 | lower |
| `checkpoint_resume_bit_identical` | boolean (1.0 = true, 0.0 = false) | single_run | >= 1.0 | higher |
| `conservation_checks_per_interface` | count (conservation checks per refinement interface) | min | >= 1 | higher |
| `withheld_metadata_refused` | boolean (1.0 = true, 0.0 = false) | single_run | >= 1.0 | higher |

**基线数字对账**（出处：TensorLBM amr-validation-2026-08.md 结果矩阵，
Schiller–Naumann Cd = 1.0917，8000 步）：

| 方案 | Cd (dimensionless) | Cd 相对误差 | 内存节省 |
|---|---|---|---|
| 均匀 R16（320×224×224） | 1.1403 | 4.452% | 0.0% |
| **3 层壳层（D3Q19）** | **1.1481** | **5.166%** | **99.4%**（即均匀内存的 0.6%） |
| L2 组合壳层（cumulant） | 1.1576 | 6.03% | 97.0% |
| cellwise 自适应 | 8.03 | 636.0% | —（设备上失败，契约须防其复现） |

checkpoint/resume 基线：与不间断运行逐位相同（分段 8000 步 == 单次，Cd 均为 1.1481）。

**与基准案例的关系**：引用台账案例 LBM-SPHERE-DRAG-SN-RE100（TensorLBM，done (verdict PASS, mission 30330 round 3)；
同一物理的均匀网格基准：Re=100，D=40/D=60 两档，D3Q19 BGK + BFL 光滑壁，
参考 1.0917310910948732；实测 Cd 1.1219804015117896（+2.7708%）
与 1.119462001144486（+2.5401%））。
本案例相对它的增量恰为三件事：**AMR 分层**（3 层嵌套壳层取代均匀网格）+
**内存上限**（≤ 均匀 R16 峰值内存的 1%）+ **机器可检守恒契约**
（checkpoint/resume 逐位相同、每加密界面 ≥1 次守恒检查、扣元数据路径拒绝认证）。
基准物理**复用不重算**。台账另两条不重叠：LBM-SPHERE-DRAG-RE100（TensorLBM，
parked，不同案例 id 且非 Schiller–Naumann 锚定的 done 案例，兄弟仓 main 无案例目录）；
FVM-SPHERE-RE100-DRAG（TensorFVM，parked，不同求解器族）。

**首跑预期**：内存判据基线已满足（0.6% ≤ 1%），
精度判据不满足（5.166% > 3%）→ 首跑预期红在
cd_rel_error_vs_schiller_naumann_1.0917；实现单改进后转绿有据可查。

## ④ 结果图

纯规格单，无求解、无场量云图。附一张基线对比图（matplotlib 由 spec.json 基线节
程序化生成）：左=三方案 Cd 相对误差 vs 3% 契约门（cellwise 636% 超量程不入图，
见表）；右=3 层壳层内存占比 vs 1% 上限。图文件 amr_sphere_baseline.png
（随本报告 API 版内嵌）。

## ⑤ 注意点

- **不改 runner/schema**：当前 main 的 validate_spec 已接受 status=pending 与全部
  五指标写法，故未做任何 schema 扩展；若后续 runner 对 pending 语义再演进
  （如 scoped 指标支持合入后的写法统一），本规格只需按新写法平移，判据不变。
- **参考值双口径**：议程引用 1.0917（全精度 1.0917310910948732，相对差 2.8e-5）；
  基线误差 5.166% / 4.452% 按引用值 1.0917 复算（与复核 numeric_check 一致）。
- **硬件口径**：基线证据原文含具体 GPU 型号与站点名，本单文件一律不复制，
  只引用文档出处；实现单跑 CPU 回归路径（议程成本估计 8 CPU 节点时）。
- **布尔指标编码**：metrics 文件只收数值，布尔判据以 1.0/0.0 编码并在
  unit 字段写明，判据用 >= 1.0。
- **index.json 未重建**：benchmarks/cases/index.json 为生成物且当前已陈旧
  （4 条 vs 8 个案例目录），本单按范围约束不触碰；由后续维护单统一重建。
- **pytest（三测试文件）**：本地短测 37 passed / 2 failed；两个失败
  （test_tp_ci_arch_matrix_case 的 two-arch evidence 与 index 新鲜度两条）在
  main 基线提交上复验同样失败，属既有问题，与本单改动无关；本单新增文件
  未引入任何新失败。集群作业 cj16536 / cj16553 / cj16554 因节点环境
  jsonschema 版本过旧（缺 Draft202012Validator）收集失败，以本地运行为准。

## ⑥ 误差判定

本单不产生新测量，逐项对基线（是否 <3% 显式回答）：

| 关键量 | 基线值 | 契约门 | 是否 <3% |
|---|---|---|---|
| 3 层壳层 Cd 相对误差（vs 1.0917） | 5.166% | ≤3% | **否（5.166% > 3%，已知红项）** |
| 均匀 R16 Cd 相对误差（vs 1.0917） | 4.452% | （精度基线，非判据） | 否（4.452% > 3%） |
| 3 层壳层内存占比（vs 均匀 R16） | 0.6% | ≤1% | 是（0.6% ≤ 1%） |
| checkpoint/resume 逐位相同 | 基线已逐位相同（Cd 均 1.1481） | 必须为真 | 基线满足 |
| 每界面守恒检查 | 契约要求 ≥1 | ≥1 | 待实现单首跑 |
| 扣元数据拒绝认证 | 契约 fail-closed | 必须为真 | 待实现单首跑 |

结论：≤3% 目前**不满足**（5.166%），故案例 status=pending、首跑预期红；
这正是契约要绑定的改进方向，证伪条件=五判据任一不成立。
