# [锚点=W1-AG-01R] TensorBench 案例登记：共享 GEMM/VJP 步级案例（tp_gemm_d3q19_step_ad）

状态：**登记完成（DONE）**。规格票 W1-AG-01S 已合（本仓
`benchmarks/cases/tp_gemm_d3q19_step_ad/spec.json` + `pinned.json`，status pending）；
实现票 TensorPhysics PR #807（合并提交 `e618de5229cf`，2026-12-28T19:54Z）已落
`src/tensorphysics/gemm_vjp.py`、`benchmarks/gemm_vjp_step/measure.py` 与
`benchmarks/gemm_vjp_step/evidence/`；本票把案例从 pending 登记为带钉定工作负载与
真实结果的 experimental 案例（真实结果但判据未全过，仍属 experimental），并重新
生成索引（case_count 12，experimental 8 / pending 4，`--check` 退出码 0）。

## ① 目标与口径

TensorPhysics HPC 议程 AG-01（2026-12）第三票：把共享 GEMM/VJP 步级案例
`tp_gemm_d3q19_step_ad` 从 pending 登记为 experimental，并重新生成索引。

- **钉定**：TensorPhysics = `e618de5229cf81c22dfeceac7f20e6f93512a2f`（PR #807
  合并提交）；TensorLBM = `fb02d68305eb8d877ec5bfafa2ad9ce580327c9d`、
  TensorDG = `523d3d55c0a61da73c102ae067900a3392fac30b`、
  TensorFVM = `ca7a91d8ae96634f5a2651de8b31d954044c28ee`（均为 `e618de5229cf`
  处 `benchmarks/gemm_vjp_step/evidence/pinned_repin.json` 的 native_entry_points
  提交；TensorFVM 已从规格时 `ddb2b022` 重钉到其后代 `ca7a91d8`，`repin_note.md`
  有说明）。重钉记录写进 `pinned.json` 的 method / scope_note 与 README。
- **9 条判据** = 3 指标 × 3 scope：
  - (a) `forward_rel_diff_fp64` ≤ 1e-12（FP64 前向相对差 vs 求解器原生积）
  - (b) `grad_rel_l2_vs_centred_fd` ≤ 1e-5（VJP 梯度 vs 中心方向有限差）
  - (c) `step_wallclock_ratio_module_vs_native` ≤ 1.05（步级墙钟比，模块/原生）
- **主指标**：`step_wallclock_ratio_module_vs_native`。
- **protocol**：repetitions 9、warmup 1；每 scope 一个全新进程、每个重复也是全新
  进程；所有运行同一组钉定提交；`execution.timeout_seconds` 1800。

## ② 方法

- **workload.py**（本仓 `benchmarks/cases/tp_gemm_d3q19_step_ad/workload.py`）：
  按 `spec.json` 的 `workload.configuration.command_shape` / `process_policy` 与
  `protocol` 实现——对每个 scope、每个重复（1 次预热 + 9 次计时）各起一个全新
  进程。workload 在钉定提交上只读检出 TensorPhysics（`git worktree add --detach`
  到临时目录，对象库没有该提交则用 `codeload` tar 包），设置
  `TENSOR_ECOSYSTEM_ROOT`，调用 `benchmarks/gemm_vjp_step/measure.py`（其自身
  对每个 scope 起一个全新进程，并用 `git archive` 只读导入兄弟仓的原生路径），
  把 sibling `metrics.json` 转成 flat 键 `<metric>::<scope>`（9 键）的 metrics
  文件，跑完删除临时检出。兄弟仓一律只读。
- **真实运行**：本机 CPU（loongarch64，FP64），10 次全新进程调用（1 预热 + 9
  计时），每次调用内部再起 3 个 scope 进程（共 30 个测量进程）；每次调用
  ~50–60 s，总时长 ~11 min（≤30 min 预算）。每 scope 指标 = 9 次计时重复的
  中位数。
- **result.json**：由仓内 runner 的聚合 / 判据 / 评分逻辑产出（`run_id`
  `tb-*`、`implementation{project=TensorPhysics, revision=钉定 sha, dirty=false}`、
  `workload.repetitions=9`、`acceptance` 逐条 PASS/FAIL、`score`、
  `validation`、`provenance.spec_sha256`），并通过
  `schemas/benchmark-result.schema.json` 校验（0 错误）。
- **reference_artifact.json**：`promoted_from` = TensorPhysics
  `benchmarks/gemm_vjp_step/evidence/` 在 `e618de5229cf` 处（metrics.json 九个值
  逐字、metrics.json 的 sha256、run_manifest 的 seed / fd_step / timing、repin
  说明），并给本次登记运行与证据值的并排表与一致性标记。
- **spec.json**：status `pending → experimental`，description 末句改写为已登记、
  指向 result.json 与 FAIL 判定；判据、指标、protocol 一字不改。
- **契约测试**：`tests/test_tp_gemm_d3q19_step_ad_case.py`（只做 spec / result
  的 schema 与字段校验，不依赖 torch、不检出兄弟仓、几秒内跑完）。

## ③ 结果表

本次登记运行（9 次计时重复的中位数）与 TensorPhysics 证据值（`e618de5229cf`
处 `evidence/metrics.json`）并排：

| 指标 | scope | 本次运行 | 证据值 | 判据 | 本次判定 | 证据判定 | 一致 |
|---|---|---|---|---|---|---|---|
| `forward_rel_diff_fp64` | tensorlbm | 0.0 | 0.0 | ≤ 1e-12 | **PASS** | PASS | ✓ |
| `forward_rel_diff_fp64` | tensordg | 0.0 | 0.0 | ≤ 1e-12 | **PASS** | PASS | ✓ |
| `forward_rel_diff_fp64` | tensorfvm | 0.0 | 0.0 | ≤ 1e-12 | **PASS** | PASS | ✓ |
| `grad_rel_l2_vs_centred_fd` | tensorlbm | 1.409e-09 | 1.409e-09 | ≤ 1e-5 | **PASS** | PASS | ✓ |
| `grad_rel_l2_vs_centred_fd` | tensordg | 5.636e-10 | 5.636e-10 | ≤ 1e-5 | **PASS** | PASS | ✓ |
| `grad_rel_l2_vs_centred_fd` | tensorfvm | 3.074e-10 | 3.074e-10 | ≤ 1e-5 | **PASS** | PASS | ✓ |
| `step_wallclock_ratio_module_vs_native` | tensorlbm | 0.970 | 0.935 | ≤ 1.05 | **PASS** | PASS | ✓ |
| `step_wallclock_ratio_module_vs_native` | tensordg | 0.887 | 0.897 | ≤ 1.05 | **PASS** | PASS | ✓ |
| `step_wallclock_ratio_module_vs_native` | tensorfvm | **1.417** | **1.371** | ≤ 1.05 | **FAIL** | FAIL | ✓ |

- 9 条判据：**8 PASS / 1 FAIL**（`acceptance.status=failed`，
  `criteria_passed=8/9`，`score=0.889`）。
- 前向与梯度指标与证据值**逐位一致**（0.0 / 1.409e-09 / 5.636e-10 /
  3.074e-10）；墙钟比随计时噪声在同一量级波动（tensorlbm 0.935→0.970、
  tensordg 0.897→0.887、tensorfvm 1.371→1.417），这是全新进程计时测量的
  预期行为。
- **(c) tensorfvm 两次都 > 1.05 → 判定一致**（本次 1.417、证据 1.371），
  FAIL 如实登记。

## ④ 与议程假设的对照

AG-01 假设（共享 GEMM/VJP 模块在三个 scope 上同时满足 (a)(b)(c)）：
- (a) `forward_rel_diff_fp64`：三 scope 全 0.0 ≤ 1e-12 → **假设成立**（PASS）。
- (b) `grad_rel_l2_vs_centred_fd`：三 scope 全 ≤ 1e-5（1.4e-09 / 5.6e-10 /
  3.1e-10）→ **假设成立**（PASS）。
- (c) `step_wallclock_ratio_module_vs_native`：tensorlbm / tensordg ≤ 1.05
  （PASS），但 **tensorfvm 1.417 > 1.05（FAIL）** → **假设在性能判据上被
  证伪**。共享 `local_matrix_product` 的 VJP 路径对 tensorfvm 多两次 batched
  `bmm`（见 `docs/research/REPORT_W1-AG-01.md`），步级墙钟比 ~1.37–1.42，
  超过 1.05 判据。FAIL 如实登记，不为了过线调整。

## ⑤ 注意点/未做

- **TensorFVM 重钉**：规格时 `pinned.json` 钉 `ddb2b022`，但该提交没有
  `src/tensorfvm/local_linalg.py`（规格命名的原生积）；实现票已重钉到其后代
  `ca7a91d8`（同一 main 线），重钉记录在 `pinned.json` 的 method / scope_note、
  README 与 `reference_artifact.json`（并指向 sibling `repin_note.md`）。
- **墙钟比波动**：`step_wallclock_ratio_module_vs_native` 是计时指标，随
  全新进程启动 / 调度噪声在同一量级波动；本次与证据值均判定 tensorfvm FAIL，
  判定一致。
- **未做**：融合 VJP 优化（去掉 tensorfvm 的两次额外 `bmm`）不在本单
  （AG-01-OPT 另议）；无 GPU、无远端算力，全部在本机 CPU（loongarch64）上
  FP64 运行。
- **并行单**：rebase 前 `git fetch origin && git rebase origin/main`（并入
  #61：`tests/test_stencil_case.py` 无 torch 修复等）；rebase 后最后一步重新
  生成 `index.json` 并 `--check`（退出码 0）。

## ⑥ 结论

**DONE** — 共享 GEMM/VJP 步级案例 `tp_gemm_d3q19_step_ad` 已从 pending 登记为
experimental：工作负载真实跑通（10 次全新进程调用 × 3 scope = 30 个测量进程，
1 预热 + 9 计时），9 指标逐条 PASS/FAIL（8 PASS / 1 FAIL），**(c) tensorfvm
墙钟比 1.417 > 1.05 如实记 FAIL**（与 TensorPhysics 证据值 1.371 判定一致），
索引已重新生成且新鲜（case_count 12，experimental 8 / pending 4，`--check`
退出码 0），契约测试不增失败。
