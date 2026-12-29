# REPORT · W1-AG-03R — Mixed-precision VJP admission gate (TP-MIXED-VJP-GATE-L40L60) registration

## ① 目标与口径

本单（TensorBench 案例登记单 AG-03）把规格已合、实现已落 TensorPhysics 的
混合精度 VJP 准入门案例 **TP-MIXED-VJP-GATE-L40L60** 从 `pending` 登记为
带钉定轨迹工作负载与真实结果的 `experimental` 案例：bf16 在 L=40 的
1.79e-2 > 1e-2 如实记 FAIL，其余 11 条判据 PASS，整体 FAIL（门正确）。

- **规格票**：W1P-AG-03S（本仓 `benchmarks/cases/tp_mixed_vjp_gate_l40l60/spec.json`，
  原 status `pending`）。
- **实现票**：TensorPhysics PR #813（合并提交 `e493dc95356a355514a0d32821a589ff84702d45`），
  落 `src/tensorphysics/mixed_vjp.py`、`benchmarks/mixed_vjp_gate/`（workload /
  pinned / metrics / evidence）、`docs/research/REPORT_W1-AG-03.md`。
- **登记票**：W1-AG-03R（本单）。

登记产物：`pinned.json`（钉定 TensorPhysics 提交 + 三份轨迹文件 sha256）、
`workload.py`（分相并行工作负载）、`result.json`（仓内 runner 产出，schema 校验通过）、
`reference_artifact.json`（promoted 证据 vs 本次运行并排）、`README.md`、
`tests/test_tp_mixed_vjp_gate_l40l60_case.py`（契约测试）、`benchmarks/cases/index.json`
（重生成）、`docs/research/REPORT_W1-AG-03R.md`（本报告）。

## ② 方法

工作负载按规格 `protocol`（3 L × 5 重复，每 (L, 重复) 全新进程）在钉定提交上
只读调用 TensorPhysics `benchmarks/mixed_vjp_gate/workload.py`：

- 每 (L, 重复) 起 **fwd**（FP64 参考前向）、**fd**（float64 中心有限差分）、
  **vjp**（fp32/bf16 混合精度 VJP + 门判定）三个独立进程（3 L × 5 重复 × 3 相
  = 45 个全新进程）；fwd/fd 相互独立并行，vjp 在 fwd/fd 证据落盘后并行。
- 聚合按规格 metrics 段：梯度误差与 FP64 前向差 **5 次重复取最差**，
  负对照 **取最小**（`<metric>::<scope>` 平铺 12 键）。
- `result.json` 由仓内 runner（`python3 -m tensorbench run`，5 次重复）产出，
  经 `schemas/benchmark-result.schema.json` 校验。
- 临时检出（TensorPhysics 只读 worktree）跑完即删；兄弟仓一律只读。

**CPU bf16 路径**：CPU 上 bf16 VJP 走 `mixed_mm_bf16_cpu` 回退（FP64 前向 +
bf16 操作数反向 `a.T.bfloat16() @ g.bfloat16()`）；CUDA `out_dtype=float32`
累积在安装的 torch 上不可用于 CPU。FP64 前向在每种精度模式下保持固定
（故 `fp64_forward_diff` 全 L 恰为 0.0）。

## ③ 结果表

12 条判据逐格（本次登记运行 vs TensorPhysics 证据值 vs 基线 1.80e-2）：

| 判据 | scope | 本次登记值 | TensorPhysics 证据值 | 阈值 | 判定 |
|---|---|---|---|---|---|
| `bf16_grad_fd_l8`  | l8  | 5.716354e-4 | 5.716354e-4 | ≤ 1e-2 | PASS |
| `bf16_grad_fd_l40` | l40 | **1.786614e-2** | **1.786614e-2** | ≤ 1e-2 | **FAIL** |
| `bf16_grad_fd_l60` | l60 | 7.658077e-3 | 7.658077e-3 | ≤ 1e-2 | PASS |
| `fp32_grad_fd_l8`  | l8  | 4.423128e-8 | 4.423128e-8 | ≤ 1e-5 | PASS |
| `fp32_grad_fd_l40` | l40 | 3.276198e-7 | 3.276198e-7 | ≤ 1e-5 | PASS |
| `fp32_grad_fd_l60` | l60 | 3.403679e-7 | 3.403679e-7 | ≤ 1e-5 | PASS |
| `fp64_forward_l8`  | l8  | 0.0 | 0.0 | = 0.0 | PASS |
| `fp64_forward_l40` | l40 | 0.0 | 0.0 | = 0.0 | PASS |
| `fp64_forward_l60` | l60 | 0.0 | 0.0 | = 0.0 | PASS |
| `negctl_rejected_l8`  | l8  | 1.0 | 1.0 | ≥ 1.0 | PASS |
| `negctl_rejected_l40` | l40 | 1.0 | 1.0 | ≥ 1.0 | PASS |
| `negctl_rejected_l60` | l60 | 1.0 | 1.0 | ≥ 1.0 | PASS |

**整体：11/12 PASS，1 FAIL（`bf16_grad_fd_l40`），score 0.9167，overall FAIL。**

与基线对照：规格 `acceptance.baseline` 记 `known_failing = bf16 l40 1.80e-2`；
本次登记实测 **1.79e-2**（5/5 重复一致），同量级、同 FAIL 判定（> 1e-2）。
与 TensorPhysics 证据值（1.786789e-2）的相对差 < 1e-6（见
`reference_artifact.json` 并排表），两边的数字均照抄、不改写、不择优。

## ④ 与议程假设的对照

AG-03 议程假设：**门必须正确**——fp64 前向全 L 准入（`fp64_forward_diff == 0.0`）、
负对照全 L 拒绝（`negctl_rejected == 1.0`）、fp32 全 L 准入（< 1e-5）、
bf16 在 L=40 被正确拒绝（> 1e-2）。

登记结果与假设**完全一致**：门在 12/12 条判据上按预期工作，唯一 FAIL 是
`bf16_grad_fd_l40`（1.79e-2 > 1e-2，5/5 重复一致），即已知失败基线被门如实
拒绝。案例因此登记为 `experimental`（真实结果但判据未全过），而非 `passed`。

## ⑤ 注意点 / 未做

- **CPU bf16 路径**：本登记在 CPU 上运行，bf16 VJP 走 `mixed_mm_bf16_cpu`
  回退（非 CUDA `out_dtype` 累积）；README 已写明。
- **运行间差异**：bf16 量级 1e-2 处允许运行间差异（本次与证据值相对差
  < 1e-6），已写入 `reference_artifact.json` 并说明同判。
- **未做**：GPU 运行（无 GPU）、修复 bf16 L=40 精度（FAIL 是门的作用点，
  如实记录；修复不在本登记单范围）。
- **索引**：`benchmarks/cases/index.json` 经生成器重生成（12 案例，
  `{experimental: 11, pending: 1}`），`--check` 退出码 0；rebase 到最新
  `origin/main` 后最后一步重生成，status_counts 以当时 main 为准。

## ⑥ 结论

**DONE** — 登记工作本身完成：工作负载真实跑通（3 L × 5 重复 × 3 相 = 45 个
全新进程，全部成功），12 条判据逐格 PASS/FAIL（11 PASS / 1 FAIL），
`bf16_grad_fd_l40` 如实记 FAIL（1.79e-2 > 1e-2），索引新鲜（`--check` 退出码 0），
全量 pytest **359 passed / 5 skipped / 0 failed**（含新增契约测试），
既有测试断言未改。案例从 `pending` 登记为 `experimental`。
