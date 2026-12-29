# [锚点=W1-AG-01R2] TensorBench 案例再登记：共享 GEMM/VJP 步级案例（tp_gemm_d3q19_step_ad）在优化后模块上的全新九判据真实运行

状态：**登记完成（DONE）**。案例 `benchmarks/cases/tp_gemm_d3q19_step_ad/` 由 W1-AG-01R
在 TensorPhysics `e618de5229cf`（PR #807 合并提交）首次登记（8 PASS / 1 FAIL，
(c) tensorfvm 诚实 FAIL 1.417）；TensorPhysics PR #815（优化票 W1-AG-01O，合并提交
`a6bb5632b371`）把共享 local-matrix VJP 改为登记普通 bmm 后，本票把案例重钉到该合并提交并
按原规格真实重跑九条判据：**9/9 PASS**，三 scope 墙钟比 0.9507 / 0.8560 / 1.0320
（tensorlbm / tensordg / tensorfvm）。索引重生成后 case_count 12、
status_counts（10 experimental / 2 pending）与重钉后磁盘上的案例规格一致，`--check` 退出码 0。

## ① 目标与口径

AG-01 第四票（W1-AG-01R2）：在新钉定提交上把案例按原规格真实重跑并如实登记。

- **钉定**（`pinned.json`）：TensorPhysics = PR #815 合并提交
  `a6bb5632b371b2217c1ac1f0b5991c1b774b3ee5`（本地 `git rev-parse` 核实为
  "Merge #815 (m35874) via merge-master"，首 12 位 `a6bb5632b371`）；TensorLBM =
  `fb02d68305eb8d877ec5bfafa2ad9ce580327c9d`、TensorDG =
  `523d3d55c0a61da73c102ae067900a3392fac30b`、TensorFVM =
  `ca7a91d8ae96634f5a2651de8b31d954044c28ee`（取自该提交处
  `benchmarks/gemm_vjp_step/evidence/opt/run1/run_manifest.json` 的
  `pinned_commits`，与首次登记用的 `evidence/pinned_repin.json` 一致，三个求解器提交
  未变）。重钉记录写进 `pinned.json` 的 `method` / `scope_note` 与 README。
- **九条判据**（spec 一字未改）= 3 指标 × 3 scope：
  (a) `forward_rel_diff_fp64` ≤ 1e-12；(b) `grad_rel_l2_vs_centred_fd` ≤ 1e-5；
  (c) `step_wallclock_ratio_module_vs_native` ≤ 1.05（主指标）。
- **protocol**（未改）：repetitions 9、warmup 1；每 scope 一个全新进程，每个重复也是
  全新进程；同一组钉定提交；FP64；`execution.timeout_seconds` 1800。
- **判定口径**：每条判据的 PASS/FAIL 必须由 metrics 值与 spec 阈值重算得到；墙钟比是
  计时量，若中位数 > 1.05 就如实记 FAIL，不重跑、不挑重复、不改形状/计时方法/判据。
- **status**：保持 `experimental`（单次登记运行全 PASS 不等于 validated，见
  `docs/BENCHMARK_SPEC.md` 的验证状态分层条款）。

## ② 方法

- **先读后跑**：核对首次登记的 `workload.py` 与新提交处的
  `benchmarks/gemm_vjp_step/measure.py`——`#815` 新增 `--evidence-dir`（默认仍是
  `benchmarks/gemm_vjp_step/evidence`，仍写 `metrics.json` 与 `run_manifest.json`）
  与 `profile_stage.py`；`workload.py` 做调用适配：把 `--evidence-dir` 指向私有临时目录，
  使兄弟测量不写进只读检出，`metrics.json` 从该目录读回。
- **smoke**：在钉定提交上直接跑一次 `workload.py`（3 scope，一次调用）——9 指标正常
  产出。
- **全量真实运行**：仓内 runner 按 `workload.py`（`--metrics
  tensorbench-runs/tp_gemm_d3q19_step_ad/metrics.json`）1 预热 + 9 计时共 10 次全新进程
  调用，每次调用内部对 3 个 scope 各起一个全新进程（共 30 个测量进程），总时长
  336.7 s（≤30 min 预算），全部 success。每 scope
  指标 = 9 次计时重复的中位数。临时只读检出跑完即删，兄弟仓只读。
- **result.json**：由仓内 runner 直接产出（`run_id` `tb-88a104c3dc244fbfa12209617e89a07d`、
  `implementation{project=TensorPhysics, revision=a6bb5632b371b2217c1ac1f0b5991c1b774b3ee5, dirty=false}`、
  `workload.repetitions=9`、逐条 PASS/FAIL、`score`、`validation`），并通过
  `schemas/benchmark-result.schema.json` 校验（0 错误）。
  运行后按登记要求改写了 `spec.json` description 末句（指向本次再登记结果）；判据 /
  指标 / protocol / configuration 未动（`criteria_sha256`、`configuration_sha256` 重算
  一致），`provenance.spec_sha256` 按最终 spec 重算（仅 description 变化）。
- **reference_artifact.json**：`promoted_from` 改为 TensorPhysics
  `benchmarks/gemm_vjp_step/evidence/opt/run1` 与 `run2`（九个值逐字、
  `metrics_json_sha256` = `d58b1a6499f4f95b…` /
  `499e568f01284f6e…`、各自
  `run_manifest` 的 seed / fd_step / timing / pinned_commits）；首次登记的证据值
  （sha256 `36b10b0e30472777…`）与 (c) tensorfvm FAIL 判定作为
  `history.first_registration` 保留；并排表给出本次运行与 run1 / run2 的九指标与逐条判定。
- **契约测试**：`tests/test_tp_gemm_d3q19_step_ad_case.py` 更新断言并从 metrics 值与
  spec 阈值重算每条判定，新增断言 `pinned.json` 的 TensorPhysics sha 与
  `result.json` 的 `implementation.revision` 相同、`reference_artifact.json` 与
  `pinned.json` / `result.json` 互洽；不依赖 torch、不检出兄弟仓、0.1 s 跑完（假 torch
  与真 torch 两条件均 4 passed）。

## ③ 结果表

本次再登记运行（`tb-88a104c3dc244fbfa12209617e89a07d`，钉定 `a6bb5632b371`）与 TensorPhysics 两次证据
重新运行（`evidence/opt/run1`、`run2`，同一钉定提交）并排：

| 指标 | scope | 本次运行 | run1 | run2 | 判据 | 本次判定 | run1 | run2 |
|---|---|---|---|---|---|---|---|---|
| `forward_rel_diff_fp64` | tensorlbm | 0.0 | 0.0 | 0.0 | `<= 1e-12` | **PASS** | PASS | PASS |
| `forward_rel_diff_fp64` | tensordg | 0.0 | 0.0 | 0.0 | `<= 1e-12` | **PASS** | PASS | PASS |
| `forward_rel_diff_fp64` | tensorfvm | 0.0 | 0.0 | 0.0 | `<= 1e-12` | **PASS** | PASS | PASS |
| `grad_rel_l2_vs_centred_fd` | tensorlbm | 1.409e-09 | 1.409e-09 | 1.409e-09 | `<= 1e-05` | **PASS** | PASS | PASS |
| `grad_rel_l2_vs_centred_fd` | tensordg | 5.636e-10 | 5.636e-10 | 5.636e-10 | `<= 1e-05` | **PASS** | PASS | PASS |
| `grad_rel_l2_vs_centred_fd` | tensorfvm | 3.074e-10 | 3.074e-10 | 3.074e-10 | `<= 1e-05` | **PASS** | PASS | PASS |
| `step_wallclock_ratio_module_vs_native` | tensorlbm | 0.9507 | 0.9428 | 0.9766 | `<= 1.05` | **PASS** | PASS | PASS |
| `step_wallclock_ratio_module_vs_native` | tensordg | 0.8560 | 0.9547 | 0.9070 | `<= 1.05` | **PASS** | PASS | PASS |
| `step_wallclock_ratio_module_vs_native` | tensorfvm | 1.0320 | 1.0256 | 0.9597 | `<= 1.05` | **PASS** | PASS | PASS |

- 9 条判据：**9 PASS / 0 FAIL**（`acceptance.status=passed`、
  `criteria_passed=9/9`、`score=1.0`）；主指标取最差 scope tensorfvm
  1.0320 ≤ 1.05。
- (a) 前向差：三 scope 全 0.0（与 run1 / run2 逐位一致）。
- (b) 梯度差：1.409e-09 / 5.636e-10 / 3.074e-10（与 run1 / run2 逐位一致）。
- (c) 墙钟比中位数（本次 / run1 / run2）：tensorlbm 0.9507 / 0.9428 / 0.9766；
  tensordg 0.8560 / 0.9547 / 0.9070；tensorfvm 1.0320 / 1.0256 / 0.9597。
- 与首次登记对照：首次登记 (c) tensorfvm 1.417（证据值 1.371）> 1.05 → FAIL；本次
  1.0320 ≤ 1.05 → PASS，与 TensorPhysics 两次证据（1.0256 / 0.9597）同侧。

误差判定：本案例的判据是对标求解器原生实现（前向/梯度）与原生步级墙钟（比值参考
1.0）；九条判据本次全部满足（前向相对差 0.0 ≤ 1e-12、梯度相对 L2 ≤ 1e-5、
墙钟比 ≤ 1.05）。墙钟比 tensorfvm 的余量 0.018，在计时噪声量级内（同一提交两次证据
1.0256 / 0.9597 的散布约 0.066），判定为 PASS。

## ④ 与议程假设的对照

AG-01 假设：共享 GEMM/VJP 模块在三个 scope 上同时满足 (a)(b)(c)。
- (a) 成立：三 scope 0.0 ≤ 1e-12。
- (b) 成立：三 scope ≤ 1e-5。
- (c) 本次成立：三 scope 均 ≤ 1.05（tensorfvm 1.0320 最接近阈值）；PR #815 优化后
  TensorPhysics 两次证据（1.0256 / 0.9597）与本次登记运行（1.0320）三次一致 PASS，
  首次登记的 FAIL（1.371 / 1.417）被优化消除。
- 结论：AG-01 假设（在前向后向精度保持的前提下步级墙钟不比原生差 5% 以上）在本次
  钉定提交上**不再被证伪**；tensorfvm 的余量（0.018）在计时噪声量级内，属"成立"而非
  "边缘成立"（首次登记的 1.417 已远离阈值）。

## ⑤ 注意点/未做

- **墙钟比是计时量**：tensorfvm 本次 1.0320，同一提交的两次证据为 1.0256 / 0.9597，
  说明该量随进程调度在 1.05 下方波动；本票不重跑、不改判据、不改形状/计时方法。
- **spec 派生排序**：description 末句在运行之后改写（写本次再登记结果与指向），
  判据/指标/protocol/configuration 未动，`criteria_sha256` 与 `configuration_sha256`
  重算不变，`provenance.spec_sha256` 按最终 spec 重算。
- **status 保持 `experimental`**：单次运行全 PASS 不是 validated 的充分条件
  （`docs/BENCHMARK_SPEC.md`）。
- **索引**：本案例原已是 experimental；rebase 到最新 `origin/main`（含并行单
  m35878 把 TP-AD-SUBOFF-CT-GEOM-GRAD 提升为 experimental）后重生成，
  `case_count` 12、`status_counts`（10 experimental / 2 pending）与磁盘案例规格一致、
  `--check` 退出码 0；本单未改变任何案例的 status。
- **并行单**：`tests/test_tp_ci_arch_matrix_case.py` 由另一张 CI 修复单负责，本票未碰；
  全量 pytest 与干净 main 基线（同条件）对照：本分支 357 passed / 5 skipped / 0 failed，
  基线 356 passed / 5 skipped / 0 failed（差 1 为本票新增的契约测试），失败集合均为空、
  无新增失败。
- **未做**：不做进一步 VJP 优化；无 GPU、无远端算力，全部在本机 CPU（loongarch64）
  FP64 运行；不修改兄弟仓任何文件。

## ⑥ 结论

**DONE** — 共享 GEMM/VJP 步级案例在新钉定提交（TensorPhysics PR #815 合并提交
`a6bb5632b371`）按原规格真实跑通：10 次全新进程调用 × 3 scope = 30 个测量进程（1 预热
+ 9 计时），9 指标（前向差 0.0 / 0.0 / 0.0；梯度差 1.409e-09 / 5.636e-10 / 3.074e-10；墙钟比 0.9507 / 0.8560 / 1.0320）**逐条 PASS（9/9）**，
与 TensorPhysics 两次证据值并排一致（墙钟比并列比较见 §③），首次登记
(c) tensorfvm FAIL 作为历史保留；索引新鲜（case_count 12、`--check` 退出码 0），
全量测试不增失败。
