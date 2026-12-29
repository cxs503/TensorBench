# REPORT — W1-FIX-CI3：tp_ci_arch_matrix 契约测试与已登记 experimental 状态对齐

日期 2026-12-29；仓 TensorBench；锚点 W1-FIX-CI3。

## ① 目标与口径

TensorBench main 的 `unit-tests` 作业（`.github/workflows/tests.yml`：`python -m pip install -e ".[test]"` 后 `python -m pytest -q --continue-on-collection-errors`，runner 为 x86-64 CPU runner、Python 3.11、未安装 torch）在 #63（合并提交 9ee22fb8436b，2026-12-29T05:12Z）合入后转红：3 failed / 345 passed / 11 skipped，三条失败全在 `tests/test_tp_ci_arch_matrix_case.py`。

根因：该案例 `tp_ci_arch_matrix`（`benchmarks/cases/tp_ci_arch_matrix/`）由规格票建立时 `status=pending`、只有 `spec.json + workload.py + README.md`，配套契约测试按「规格期」写死了三处状态断言。#63 把该案例登记为带真实结果的 `experimental` 案例：新增 `evidence/legs/` 四个腿文件、`evidence/ci_evidence.json`、`pinned.json`、`result.json`，`spec.json` 的 `status` 改为 `experimental`，`index.json` 重生成。合入后三条「规格期」断言与已登记状态冲突：

1. `test_spec_respects_benchmark_contract_and_workload_contracts` 第 106 行 `assert spec["status"] == "pending"` → 实际 `'experimental'`；
2. `test_no_evidence_file_is_committed_and_case_stays_pending` 第 119–121 行「规格期案例没有产物」：`assert not (CASE_DIR / "result.json").exists()` → `result.json` 已存在（同用例里对 `ci_evidence.json` 不存在的断言，因证据已移入 `evidence/` 子目录而仍成立）；
3. `test_index_entry_fields_and_status_distribution` 第 262 行 `assert our["status"] == "pending"`（`index.json` 里本案例条目）→ 实际 `'experimental'`。

口径：
1. 按 CI 条件复现（假 torch 屏蔽 torch）：记录基线（预期 3 failed 且全在该文件；若基线还有别的 failed，按步骤 4 归因）。
2. 把三处「规格期」断言改成「已登记」状态断言，不改成弱断言（不用 `in {"pending","experimental"}`、不删断言、不 skip）：
   - (1) → `assert spec["status"] == "experimental"`（真实结果但判据未全过，状态词表见 `docs/BENCHMARK_SPEC.md`）；
   - (2) → 该用例改为断言已登记产物存在且健全（`result.json` 存在且通过 `RESULT_SCHEMA` 校验、`acceptance.criteria` 条数与 `spec.json` 判据条数一致且每条有 PASS/FAIL、`pinned.json` 存在且可解析、`evidence/ci_evidence.json` 存在），用例名改为 `test_registered_case_has_real_artifacts`；
   - (3) → `assert our["status"] == "experimental"`，该用例其余断言（anchor、键集合等）保持不变。
   其余在 CI 上通过的用例不动；`test_missing_evidence_exits_not_runnable`（NOT-RUNNABLE / "pending"）因案例状态改变而语义失真的情况只在报告里说明并做最小修正，否则不碰。
3. 不碰 `benchmarks/cases/index.json` 与任何案例目录（两张登记单正在并行重生成索引）；不在 CI 里装 torch、不改 `.github/`。
4. 同类排查：假 torch 全量跑一遍就是全部答案——若除这三条外还有 failed 且属于同一类（某案例的契约测试断言 pending，而该案例在执行时的 main 上已被登记为 experimental），同样对齐并列入报告；不属于（可选依赖缺失、与本单无关的真失败）只在报告列出、不动。
5. 验证：(i) 假 torch 全量 → 退出码 0、failed=0；(ii) 正常环境全量 → failed=0；(iii) `python3 benchmarks/cases/build_index.py --check` 退出码 0；(iv) `git diff --stat origin/main..HEAD` 只含 `tests/` 与 `docs/research/`。两组 passed/skipped/failed 都贴进报告。
6. (i)(ii) 都满足才算 DONE；否则 HONEST-FAIL 归因。

## ② 方法

1. **读代码**：读 `tests/test_tp_ci_arch_matrix_case.py` 全文、`.github/workflows/tests.yml`；只读 `benchmarks/cases/tp_ci_arch_matrix/` 的 `spec.json` / `result.json` / `pinned.json` / `evidence/` 结构。确认：
   - `spec.json`：`status=experimental`、`benchmark.status=proposed`、`acceptance.criteria` 4 条（`two_architectures_green`、`kernel_path_asserted_on_target`、`three_repositories_green`、`case_index_complete`）；
   - `result.json`：`acceptance.status=failed`（真实结果但判据未全过）、`acceptance.criteria` 4 条、每条 `state` 为 `passed`/`failed`；`validation.correctness=failed`；`provenance` 含 `spec_sha256`/`configuration_sha256`/`criteria_sha256`/`repetitions`/`evidence_details`；
   - `pinned.json`：`schema_version=1.0.0`、`source`（repository/workflow/run_id/head_sha/created_at/conclusion/event/branch）、`artifacts`、`legs`、`downloaded_at`、`note`；
   - `evidence/ci_evidence.json`：`schema_version=1.0.0`、`records` 2 条（arm64 与 x86-64 各一，`tests_green=false`）；
   - `schemas/benchmark-result.schema.json`：`acceptance.criteria` 每条要求 `criterion_id`/`metric`/`comparator`/`threshold`/`state`，`state` 枚举 `passed`/`failed`/`not_measured`。
2. **建假 torch 复现**：`/tmp/notorch/torch.py` 内容为一行 `raise ImportError("No module named 'torch'")`，`PYTHONPATH=/tmp/notorch` 对 pytest 进程与子进程同样生效（不用 `sys.modules['torch']=None`，那套只影响 pytest 进程本身）。
3. **基线（修复前）**：假 torch 全量 → `3 failed, 348 passed, 8 skipped`，三条失败全在 `tests/test_tp_ci_arch_matrix_case.py`（第 106 / 121 / 262 行），与 CI 报告的 3 failed 一致。
4. **改动（最小）**：`tests/test_tp_ci_arch_matrix_case.py` 三处：
   - 第 106 行 `assert spec["status"] == "pending"` → `assert spec["status"] == "experimental"`；
   - `test_no_evidence_file_is_committed_and_case_stays_pending` → 改名 `test_registered_case_has_real_artifacts`，断言 `result.json` 存在、经 `_assert_schema_valid`（沿用文件内已有的 `RESULT_SCHEMA` 校验）通过、`acceptance.criteria` 条数与 `spec.json` 判据条数一致且每条 `state` 为 `passed`/`failed`、`pinned.json` 存在且可解析、`evidence/ci_evidence.json` 存在；
   - 第 262 行 `assert our["status"] == "pending"` → `assert our["status"] == "experimental"`。
   其余用例（合成证据的合并逻辑、失败腿不算绿、index 新鲜度与 `build_index` 的一致性、合成 index 构建）不动。
5. **验证**：
   - (i) 假 torch 全量（`PYTHONPATH=/tmp/notorch` + `pytest.main(['-q','-p','no:cacheprovider','--continue-on-collection-errors','tests/'])`）→ 退出码 0、`351 passed, 8 skipped`（0 failed）；
   - (ii) 正常环境全量（同命令，无假 torch）→ 退出码 0、`358 passed, 5 skipped`（0 failed）；
   - (iii) `python3 benchmarks/cases/build_index.py --check` → 退出码 0（`index OK: 12 cases, statuses {'experimental': 9, 'pending': 3}`）；
   - (iv) `git diff --stat origin/main..HEAD` 只含 `tests/` 与 `docs/research/`。
   全量运行在单进程本地 x86-64 CPU runner 上 <1 分钟，属允许的短测试范围。
6. 每一步即时提交；改动的文件提交前均过站点信息扫描（严格模式回执为空列表）。

## ③ 结果表

| 项 | 修复前（main） | 本分支 |
|---|---|---|
| 假 torch 全量退出码 | **1**（3 failed） | **0** |
| 假 torch 全量计数 | **3 failed / 348 passed / 8 skipped** | **0 failed / 351 passed / 8 skipped** |
| 正常环境全量退出码 | —（基线 3 failed 为 CI 报告值） | **0** |
| 正常环境全量计数 | — | **0 failed / 358 passed / 5 skipped** |
| `build_index.py --check` | — | 退出码 0（`index OK: 12 cases, statuses {'experimental': 9, 'pending': 3}`） |
| `git diff --stat origin/main..HEAD` | — | 仅 `tests/` 与 `docs/research/` |

三条断言改前/改后：

| 断言 | 改前（规格期） | 改后（已登记） |
|---|---|---|
| (1) `test_spec_respects_benchmark_contract_and_workload_contracts` | `assert spec["status"] == "pending"` | `assert spec["status"] == "experimental"` |
| (2) `test_no_evidence_file_is_committed_and_case_stays_pending` | `assert not (CASE_DIR / "result.json").exists()`（+ `ci_evidence.json` 不存在） | 改名 `test_registered_case_has_real_artifacts`：`result.json` 存在且过 `RESULT_SCHEMA` 校验、`acceptance.criteria` 条数与 `spec.json` 一致且每条 `state` 为 `passed`/`failed`、`pinned.json` 存在且可解析、`evidence/ci_evidence.json` 存在 |
| (3) `test_index_entry_fields_and_status_distribution` | `assert our["status"] == "pending"` | `assert our["status"] == "experimental"`（anchor、键集合等其余断言不变） |

复现错误段（修复前，假 torch）：

```
FAILED tests/test_tp_ci_arch_matrix_case.py::test_spec_respects_benchmark_contract_and_workload_contracts
  assert spec["status"] == "pending"  →  AssertionError: assert 'experimental' == 'pending'
FAILED tests/test_tp_ci_arch_matrix_case.py::test_no_evidence_file_is_committed_and_case_stays_pending
  assert not (CASE_DIR / "result.json").exists()  →  AssertionError: assert not True
FAILED tests/test_tp_ci_arch_matrix_case.py::test_index_entry_fields_and_status_distribution
  assert our["status"] == "pending"  →  AssertionError: assert 'experimental' == 'pending'
3 failed, 348 passed, 8 skipped, 1 warning in 18.09s
```

修复后假 torch 全量尾部：`351 passed, 8 skipped, 1 warning in 19.23s`（EXIT=0）。
修复后正常环境全量尾部：`358 passed, 5 skipped, 1 warning in 36.47s`（475 秒内三次复跑一致，EXIT=0）。

## ④ 与议程假设的对照

本单对照的是协调官给出的三条前提假说：

| 假说 | 检验 | 结论 |
|---|---|---|
| H1：CI 红灯的真因是 `tests/test_tp_ci_arch_matrix_case.py` 三处「规格期」断言（`spec.status`、`result.json` 不存在、`index` 条目 `status`）与 #63 已登记的 `experimental` 状态冲突 | 假 torch 复现 → 3 failed 且精确指向第 106 / 121 / 262 行；改为「已登记」断言后假 torch 全量 0 failed | **证实** |
| H2：`result.json` 已存在而 `ci_evidence.json` 因移入 `evidence/` 子目录仍不存在（同用例第二断言仍成立） | 读 `benchmarks/cases/tp_ci_arch_matrix/` 目录 → `result.json` 在案例根、`ci_evidence.json` 在 `evidence/` 子目录 | **证实**（该用例整体改名重写，不再保留「不存在」语义） |
| H3：除这三条外无同类失败（其他案例契约测试断言 pending 而案例已登记 experimental） | 假 torch 全量 + `grep` 全仓 `== "pending"` 断言 → 仅 `test_tp_ad_suboff_ct_geom_grad_case.py`（`TP-AD-SUBOFF-CT-GEOM-GRAD` 仍为 pending，断言正确）与 `test_scoped_metrics.py`（合成 spec 的 CLI 校验，非案例状态） | **证实**（无同类失败需处理） |

## ⑤ 注意点 / 未做

- **`test_missing_evidence_exits_not_runnable`（NOT-RUNNABLE / "pending"）**：该用例用 `_run_workload(tmp_path, None, ...)` 构造「证据缺失」的合成场景，断言 workload 在证据缺失时退出 `EXIT_NOT_RUNNABLE` 并打印 `pending`——这是 workload 的**回退行为**（证据缺失时案例保持 pending），与案例已登记为 `experimental` 不冲突，语义未失真，故未改。已在假 torch 与正常环境全量中确认通过。
- **节点环境与 CI 的差异**：在调度节点上复现时，因节点未安装 `.[test]` 中的 `reportlab`，`tests/test_pdf_evidence.py` 出现收集期 `ModuleNotFoundError`（1 error），另有 `test_agentbench_tooling.py` 与 `test_be_scenario_publish.py` 两条因节点 git 状态/环境差异失败——均与本单无关（非「案例契约断言 pending」类），只在报告列出、未动。本地（已装 `.[test]`）假 torch 与正常环境全量均 0 failed，与 CI 条件一致。
- **未在 CI 安装 torch**：`.[test]` extra 未改，与仓内 `pytest.importorskip` 惯例一致；假 torch 全量 8 skipped（含 torch 相关用例），正常环境全量 5 skipped。
- **未改任何既有断言**（除本单三处）、未改案例/参考实现、未碰 `benchmarks/cases/index.json` 与 `build_index.py`（并行单在改）。
- **登记单必须同步更新规格期契约测试**（本例的教训）：案例从 `pending` 登记为 `experimental` 时，配套契约测试的「规格期」状态断言必须随登记单一起更新，否则合入后 main 的 unit-tests 作业转红。建议后续登记单在收尾提交前先跑一遍该案例的契约测试。

## ⑥ 结论

DONE。修复前假 torch 全量 3 failed（全在 `tests/test_tp_ci_arch_matrix_case.py`，第 106 / 121 / 262 行）；修复后假 torch 全量退出码 0（**0 failed / 351 passed / 8 skipped**）、正常环境全量退出码 0（**0 failed / 358 passed / 5 skipped**），`build_index.py --check` 退出码 0，`git diff --stat origin/main..HEAD` 仅含 `tests/` 与 `docs/research/`。三处「规格期」断言已对齐到 #63 登记的 `experimental` 状态（`spec.status`、`result.json` 产物健全性、`index` 条目 `status`），无同类失败未处理。
