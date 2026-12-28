> 仓内副本：本报告已发布至平台报告面（mission 35810）。数字全部由 spec.json 程序化注入。

# [锚点=W1P-AG-02S] SUBOFF 形状参数 AD 梯度门案例规格（FP32 参考量显式定义）

## ① 案例介绍

**物理背景**：DARPA SUBOFF 裸艇体（无附体）总阻力系数对 7 个 CAD 形状参数的端到端自动微分（AD）。
议程 AG-02（TensorPhysics HPC agenda 2026-12）假设：若 TensorPhysics 提供一个能穿过各求解器自身步函数做微分的
AD 入口，则 FP64 阻力梯度与中心有限差分在 1% 相对误差内一致、FP32 梯度在 1e-3 内一致，且参与阶梯的每个求解器
（LBM、FEM、FVM）至少有一条「梯度错了就失败」的回归测试。证伪：任一求解器缺可微路径，或 FP64 一致性超过 1%。

**几何**：SUBOFF mother geometry（与本仓既有 `suboff` 案例一致）：L = 4.356 m，B = 0.508 m，T = 0.254 m，
Cb = 0.556，L/B = 8.5748。

**参数表（7 个形状参数，来源 TensorLBM DiffParams / DIFF_PARAM_NAMES，默认值 = mother geometry）**：

| # | 参数 |
|---|------|
| 1 | `r_over_l` |
| 2 | `sail_scale` |
| 3 | `fin_scale` |
| 4 | `l_over_d_mult` |
| 5 | `nose_len_mult` |
| 6 | `stern_len_mult` |
| 7 | `sail_x_mult` |

**复核背景**：议程的独立复核（verdict FIX）判定 FP32 子判据「within 1e-3」缺参考量、不可机器判定；
`suggested_fix` 要求在案例规格与验收文本里显式定义 FP32 参考（方案 A：FP32 梯度 vs FP64 下计算的中心差分，
写明比较器与步长；FP64 判据不动）。本单把修复直接写进规格。

## ② 怎么做的

1. 读契约 `docs/BENCHMARK_SPEC.md`（含 Result 节）、当前 main 的校验规则（`tensorbench.runner.validate_spec`：
   `SPEC_STATUSES` 含 `pending`；scoped 指标；criteria 必须引用已声明的 metric/scope）与既有案例
   `tp_gemm_d3q19_step_ad`（AG-01 兄弟规格，pending 先例）。
2. 从兄弟仓只读核对：TensorPhysics `docs/research/hpc_agenda_2026-12.json` 条目 AG-02（假设/基线/验收/证伪原文）、
   `docs/research/review_hpc_agenda_2026-12.json` 条目 AG-02（suggested_fix 全文）、TensorLBM
   `docs/suboff_ad_fp32_gradient.md` 第 1 节（FP64 AD 与 FP32 中心差分 0.005%–0.3% 一致；FP32 AD 偏差 0.4%–18%）。
3. 新增 `benchmarks/cases/tp_ad_suboff_ct_geom_grad/{spec.json, README.md}`：5 个指标、10 条判据、
   status = `pending`（workload 待兄弟仓实现单，无 result.json，无 mock）。
4. 新增 `tests/test_tp_ad_suboff_ct_geom_grad_case.py`：6 条纯函数断言（规格可校验、7 参数清单、FP32 参考量机器可读
   字段、信息性指标无判据、前向场/几何门判据、无 result 文件）。
5. 仓内校验：`validate_spec` PASS；`pytest tests/test_tp_ad_suboff_ct_geom_grad_case.py` 6/6 通过。
6. 合入约束遵守：未改 `tensorbench/runner.py`、`cli.py`、`criteria.py`、`schemas/` 下任何文件；
   `benchmarks/cases/index.json` 在 main 上已陈旧（tp_gemm 合入遗留），重新生成会破坏另一条硬编码状态分布断言，
   按最小改动原则本单不动它（见 ⑤）。

## ③ 计算结果（指标定义表，全部由 spec.json 程序化注入）

| 指标 | 参考量（reference） | 比较器 | 步长（相对） | 判据（每求解器 scope） |
|------|--------------------|--------|--------------|------------------------|
| `grad_rel_error_fp64_vs_centred_fd` | 0 (the centred finite difference of the drag functional computed in FP64 is the reference) | `abs_rel_diff<=` | 0.01, 0.001 | lbm: <= 0.01; fem: <= 0.01; fvm: <= 0.01 |
| `grad_rel_error_fp32_vs_centred_fd_fp64` | 0 (the centred finite difference of the drag functional computed in FP64 is the reference; review option A: the FP32 gradient is compared against the FP64-computed centred finite difference, not against an FP32 finite difference) | `abs_rel_diff<=` | 0.01, 0.001 | lbm: <= 0.001; fem: <= 0.001; fvm: <= 0.001 |
| `grad_rel_diff_fp32_vs_fp64_same_run` | — | `—` | — | informational only (no criterion) |
| `forward_field_rel_diff` | 0 (the solver-native forward field is the reference) | `—` | — | lbm: <= 1e-12; fem: <= 1e-12; fvm: <= 1e-12 |
| `geometry_gate_pass` | 1 (the mother-geometry Cb, L/B and volume are the references) | `—` | — | —: >= 1 |

**FP32 参考量定义（本单核心，复核方案 A）**：指标 `grad_rel_error_fp32_vs_centred_fd_fp64` 的参考量是
**在 FP64 下计算的中心有限差分**（参考值 0），比较器 `abs_rel_diff <= 1e-3`，步长与 FP64 判据相同
（相对 0.01 与 0.001）；metric/reference/comparator/step_sizes 均为机器可读字段。
另记信息性对照（不作判据）：`grad_rel_diff_fp32_vs_fp64_same_run` = FP32 梯度与同次运行 FP64 AD 梯度的相对差。
FP64 判据不动：参考 0（FP64 中心差分），`<= 0.01`，两步长，7 参数取 max。
前向场不变：`<= 1e-12`（参考 = 求解器原生前向场）。几何门（Cb、L/B、体积，体素化艇体对 mother
geometry，2% 相对子判据）为前置条件：`>= 1`，门不过则整次运行无效。
求解器 scope：lbm / fem / fvm；检查须在 CI 的 CPU 上可跑。

## ④ 结果图

无图。理由：本单是纯规格/文档任务，未做任何数值运行（案例 status = pending，workload 待兄弟仓实现单交付），
不存在可绘制的场量或比较曲线；待实现单落地并产出 result.json 后，由该单补场量云图与梯度-步长收敛曲线。

## ⑤ 注意点

- **案例 pending**：无 result.json、无 mock；workload（AD 入口 + 三求解器 workload + 每求解器回归测试）由
  TensorPhysics 实现单交付，届时案例状态随实现单切换。
- **index.json 陈旧（既有问题）**：main 上 `benchmarks/cases/index.json` 未含 tp_gemm 案例（其合入单未重新生成），
  `test_committed_index_matches_fresh_build_and_covers_every_case` 在 main 上已失败；本单若重新生成 index 会同时
  破坏 `test_index_entry_fields_and_status_distribution` 的硬编码状态分布断言。按最小改动原则本单不动 index 与
  该测试，建议后续专单一并修复（重新生成 index + 更新分布断言）。
- **几何门 2% 子判据容差**为规格级声明（议程未固定具体值）：实现单可收紧、不可放宽；放宽需 spec 版本升级。
- **指标命名**：议程 `benchmark_anchor.metric` 写作 `grad_rel_error_vs_centred_fd_fp64`，本规格采用规范名
  `grad_rel_error_fp64_vs_centred_fd`（同一物理量，README 已注明对应关系）。
- **既有失败**：`test_valid_two_arch_evidence_passes_all_criteria` 在 main 上已失败，与本单无关（本单未触碰其依赖）。
- 体素化几何非光滑（mask 谓词）使梯度仅分段有效；单方向测试弱于全 Jacobian 检查——此局限已在规格 falsification
  与 README 中如实声明（承自议程 risk 节）。

## ⑥ 误差判定

本单不产生数值结果（案例 pending，workload 未实现），故无「关键量 vs 基准」的数值误差可算；无基准的原因即
workload 未实现，属规格单的设计约束，如实声明、不粉饰。显式回答「是否 <3%」：本单无数值运行，该问不适用；
规格预声明的验收阈值为 FP64 梯度 ≤ 1%（< 3%）、FP32 梯度 ≤ 1e-3（< 3%）、前向场 ≤ 1e-12、几何门 ≥ 1，
均不宽于议程原文，且 FP32 判据已按复核方案 A 变为机器可判定。
