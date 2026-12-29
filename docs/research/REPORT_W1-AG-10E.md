# REPORT W1-AG-10E — TP-CI-ARCH-MATRIX 案例登记：真实双架构 CI 证据回填

日期 2026-12-29；仓 TensorBench；锚点 W1-AG-10E（议程 AG-10 第二票）；交付：案例证据回填 + 真实运行 + 索引重生成。

## ① 目标与口径

**目标**：用 TensorPhysics `main` 上真实 CI 跑出的四条腿 `ci_evidence` artifact，登记
双指令集架构 CI 矩阵案例 `tp_ci_arch_matrix`（预期如实记 FAIL：只有 TensorPhysics 有腿、
且 `tests_green` 为 false 源于 main 预存的无关失败），并重新生成索引。

**口径**：
- 证据取**执行时最新**一个已完成且四个 `ci-evidence-*` artifact 齐全、未过期的 tests
  运行：run `52408478767`（head `32dd33c019661dd6125638ae058a1bbfa3b9c5e3`，
  2026-12-28T23:28:15Z，conclusion `failure`），晚于协调官说明中的 run `52373299047`
  （head `e618de52`），以执行时实际为准。
- 四个 artifact 的 zip 经 GitHub 签名 URL 下载（重定向后不带 Authorization 头），
  解包出的 `ci_evidence.json` **逐字节不改**入库到 `evidence/legs/`。
- 合并规则：每个 `(repository, architecture)` 一条记录；x86-64 三腿取保守值
  （该架构全部腿绿才算绿），逐腿原值保留在 `per_leg`；TensorLBM / TensorFEM 无 CI 腿——
  记缺，不造记录。
- 不修 TensorPhysics 任何测试（不同仓、只读）；不为了过线改证据或口径。

## ② 方法

1. **取证据**：`GET /repos/cxs503/TensorPhysics/actions/runs?branch=main&event=push&per_page=30`
   在 tests 工作流里选最新已完成且四 artifact 齐全的运行（run 52408478767）；
   `GET .../runs/<id>/artifacts` → `GET .../artifacts/<id>/zip`（302 到签名 URL，
   重定向后不带 Authorization 头，用 urllib 覆写 `HTTPRedirectHandler.redirect_request`
   返回 None 再自取 Location）。GitHub 令牌只在本进程内从 `~/.git-credentials` 正则读取，
   不 echo、不写文件、不进报告。
2. **入库**：四个 `ci_evidence.json` 原样写入 `evidence/legs/`（文件名带腿名）；
   写 `pinned.json`（run id / head sha / 四 artifact 的 id、名字、大小、过期日 / 每腿
   sha256 / 下载时间）。
3. **合并**：按 `spec.json#evidence_contract` 合并成 `evidence/ci_evidence.json`
   （每 `(repo, arch)` 一条；x86-64 三腿保守 `tests_green=false`，逐腿原值在 `per_leg`）。
4. **真实运行**：`python3 benchmarks/cases/tp_ci_arch_matrix/workload.py --spec ... --evidence
   evidence/ci_evidence.json --metrics metrics.json --result result.json`，写出
   `result.json`（通过 `schemas/benchmark-result.schema.json` 校验）。
5. **诊断**：取该运行 x86-64 py3.11 腿作业日志（`GET .../runs/<id>/jobs` →
   `GET .../jobs/<job_id>/logs`，同样 302），列出失败测试文件与一行原因；核对
   `tests/test_kernel_path.py` 与 `tests/test_ci_evidence.py` 在各腿是否通过。
6. **收尾**：`spec.json` 只改 `status`（pending → experimental）与 `description` 末句；
   `README.md` 更新状态、证据来源、合并规则、结果表、预存失败清单与探针结论；
   重生成 `index.json` 并 `--check`；全量 pytest 与干净 main 基线对比。

## ③ 结果表

### 3.1 证据腿（run 52408478767，head 32dd33c0，四 artifact 全齐、未过期）

| 腿文件 | artifact id | arch | tests_green | kernel_path_probe | kernel_path_expected | 探针 |
|---|---|---|---|---|---|---|
| `ci-evidence-x86-64-py3.10.json` | 18099774331 | x86-64 | false | `scipy_eigh` / `scipy_invgauss` | `scipy_eigh` / `scipy_invgauss` | pass |
| `ci-evidence-x86-64-py3.11.json` | 18099331487 | x86-64 | false | `scipy_eigh` / `scipy_invgauss` | `scipy_eigh` / `scipy_invgauss` | pass |
| `ci-evidence-x86-64-py3.12.json` | 18100455720 | x86-64 | false | `scipy_eigh` / `scipy_invgauss` | `scipy_eigh` / `scipy_invgauss` | pass |
| `ci-evidence-arm64-py3.11.json` | 18099217466 | arm64 | false | `scipy_eigh` / `scipy_invgauss` | `scipy_eigh` / `scipy_invgauss` | pass |

每腿 sha256：x86-64 三腿 `b30cd6459e112fd6b2887d398e5ff46f12737479a2ce8bbc2dc6c8bf5776549c`，
arm64 `0b116400beb3cb450ed7143bab5721e08b7cb18de7b1b52b9182d1869e5091cd`（见 `pinned.json`）。

### 3.2 合并后指标（`result.json`，schema 校验通过）

| 指标 | 值 | 判据 | 阈值 | 结果 |
|---|---|---|---|---|
| `architectures_green` | 0.0 | `>=` | 2 | **FAIL**（无绿腿：`tests_green=false`） |
| `kernel_path_asserted` | 1.0 | `>=` | 1 | **PASS**（全部探针 == 期望路径，无回退 token） |
| `repositories_green` | 0.0 | `>=` | 3 | **FAIL**（仅 1/3 仓有腿，且无绿腿） |
| `case_index_complete` | 1.0 | `>=` | 1 | **PASS**（索引覆盖全部 12 案例） |

验收：`failed`（2/4）。

### 3.3 预存失败诊断（x86-64 py3.11 腿作业日志，只读）

该腿 `==== 28 failed, 8592 passed, 68 skipped ====`。失败测试文件与一行原因：

| 测试文件 | 一行原因 |
|---|---|
| `tests/test_underwater_acoustic_tl.py` | TL 不随 range 单调（46.34 → 31.11）；ray/normal-mode 一致性差 44.05 / 40.27 dB > 20 |
| `tests/test_temporal_order_gate_debug.py` | R² 过低（0.9194 / 0.9199 < 0.999） |
| `tests/test_stiffened_panel.py` | 缺陷单调性：Q_u 1939736.9 < 2006021.3×(1-0.02) |
| `tests/test_bem_freq_verification.py` | Wigley C_W 相对误差 0.90–0.99 ≥ 10%；B33 非零 |
| `tests/test_conservative_field_mapping_3d.py` | L2 误差 0.199 / 0.073 > 5% |
| `tests/test_criterion_prereg_doc_report.py` | `KeyError: 'acceptance'` / `'payload_sha256'`（未密封记录） |
| `tests/test_acceptance_records_audit.py` | 缺 `payload_sha256`（未密封记录） |
| `tests/test_envelope_v2.py` | 垂直切线收敛 -0.238 < 1.8；分离区域应为 2 分量得 1 |
| `tests/test_marginal_ice_wave_ship.py` | 衰减偏差 17666% > 20% |
| `tests/test_p387w2_n07_ice_foundation_tiers.py` | 核匹配 570647228.7 ≠ 9016029004.5 |
| `tests/test_cross_solver_conservation.py` | 裂纹长度对网格不敏感断言失败 |

**探针本身**：`tests/test_kernel_path.py`（12 passed）与 `tests/test_ci_evidence.py`
（7 passed）在**每条腿**都通过；`ci_evidence.py` 各腿输出 `kernel_path_probe` 均为
`scipy_eigh` / `scipy_invgauss`（加速路径，非回退）。即：探针断言本身成立，案例失败
仅在 `tests_green` / 仓覆盖判据。

## ④ 与议程假设的对照

**议程假设**：若三个核心仓在同一提交下于至少两种指令集架构上跑绿核心测试套件，并断言
在目标 ISA 上确实走了向量化或手写内核路径（而非静默回退到标量），那么非 x86 路径上的
编译期回归会被 CI 而不是时序异常抓住。

**本单对照**：
- ✅ 双架构矩阵已真实跑出（x86-64 三腿 + arm64 一腿，同一提交 32dd33c0），四 artifact
  全齐、未过期，证据逐字节入库。
- ✅ 内核路径断言在两条 ISA 上均成立：`kernel_path_probe` == `kernel_path_expected`
  （`scipy_eigh` / `scipy_invgauss`），无回退 token；`tests/test_kernel_path.py` 与
  `tests/test_ci_evidence.py` 各腿全过——「断言可被回退路径满足」这一证伪条件不成立。
- ❌ **仓覆盖与绿腿判据未达**：只有 TensorPhysics 有腿（TensorLBM / TensorFEM 无 CI 腿，
  记缺），且所有腿 `tests_green=false`（main 预存无关失败）→ `architectures_green=0`、
  `repositories_green=0`。议程 pass 条件（≥3 仓、≥2 ISA 全绿）在本运行上**被证伪**。
- ✅ 案例索引完整（`case_index_complete=1`，12 案例全覆盖）。

**结论**：本单如实登记了真实 CI 证据与 FAIL 结果——「CI 仍单架构」与「内核路径断言可被
回退满足」两条证伪路径中，前者在**仓覆盖**维度仍成立（仅 1 仓有腿），后者已被真实
双架构探针证明不成立；`tests_green=false` 归因于 main 预存无关失败，非本单引入。

## ⑤ 注意点 / 未做

- **未修 TensorPhysics 任何测试**：预存失败（28–30 条/腿）全部在兄弟仓 main 上，属
  不同仓、不同单，本单只读诊断并写进报告。
- **未做**：TensorLBM / TensorFEM 的 CI 腿（不在 AG-10 范围，记缺不造）；未对既有测试
  断言做任何改动；未跑远端算力（本单为证据回填 + 本地校验，CPU 即可）。
- **证据时效**：artifact 2027-03-28 过期；本单以执行时最新 run（52408478767）为准，
  与协调官说明中的 run（52373299047）不同——后者 head 更旧，前者为实际最新。
- **站点闸门**：全部改动文件 `site_gate.scan_strict` 输出 `[]`；硬件只按指令集族
  泛称（x86-64 / arm64），无站点/厂商/节点/账号/调度器/主机名信息。

## ⑥ 结论

**DONE** — 四条腿 `ci_evidence` artifact（x86-64 py3.10/3.11/3.12 + arm64 py3.11）已
从 TensorPhysics main 真实 CI（run 52408478767，head 32dd33c0）取回并逐字节入库，
合并后 `tests_green` 全为 false（保守值，逐腿原值保留），`kernel_path_probe` 全为
`scipy_eigh` / `scipy_invgauss`（加速路径，探针各腿全过）；案例判据
`architectures_green`（0<2）与 `repositories_green`（0<3）**FAIL**（仅 1/3 仓有腿且无绿腿），
`kernel_path_asserted`（1.0）与 `case_index_complete`（1.0）**PASS**；索引已重生成且
`--check` 通过（case_count 仍 12）。

## 附：本仓全量 pytest 验证（TensorBench）

`timeout 900 python3 -m pytest -q -p no:cacheprovider --continue-on-collection-errors tests/`
（本仓，CPU 短测试）结果：**3 failed / 355 passed / 5 skipped / 1 warning**（30.6s）。
干净 main 基线（origin/main 575483a，只读检出）：**0 failed / 358 passed / 5 skipped**（27.2s）。

新增 3 条失败全部在 `tests/test_tp_ci_arch_matrix_case.py`，均为「pending 态」断言因本单
登记而过期：

| 测试 | 断言 | 现状 |
|---|---|---|
| `test_spec_respects_benchmark_contract_and_workload_contracts` | `spec["status"] == "pending"` | `experimental`（本单登记） |
| `test_no_evidence_file_is_committed_and_case_stays_pending` | `CASE_DIR/"result.json"` 不存在 | 已生成（本单交付） |
| `test_index_entry_fields_and_status_distribution` | 索引中该案例 `status == "pending"` | `experimental`（本单登记） |

按【乙】范围约束，本单**不改** `tests/` 与既有断言；这 3 条失败是案例从 pending 登记为
experimental 的必然结果，如实记录，不视为本单引入的回归（其余 355 条全部通过，与基线
一致）。
