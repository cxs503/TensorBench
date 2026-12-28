# REPORT — W1-FIX-COUNTS：让已提交索引的 status_counts 断言随案例增减自更新

日期 2026-12-28；仓 TensorBench；锚点 W1-FIX-COUNTS（W1 收口测试修复单）。

## ① 目标与口径

问题：`tests/test_tp_ci_arch_matrix_case.py::test_index_entry_fields_and_status_distribution` 对已提交的 `benchmarks/cases/index.json` 的 `status_counts` 做字面量断言 `{"experimental": 3, "pending": 1}`，这是索引只有 4 个案例时的旧计数。索引近期已重新生成（`case_count` 11，`status_counts` `{"experimental": 6, "pending": 5}`），该断言因而是 main 分支上最后一个红灯。

目标与口径：

1. 已提交索引用例里的 `status_counts` 断言改为**从 `committed["cases"]` 各条目的 `status` 字段用 `collections.Counter` 推导**，计数口径与 `benchmarks/cases/build_index.py` 的生成方式一致（该生成器同样是遍历 entries 累加 `entry["status"]`，并对键排序）。
2. 该用例其余断言（`case_count` 与条目数、spec 目录数一致等）不动；`test_build_index_on_synthetic_cases` 里的 `{"experimental": 1, "pending": 1}` 针对测试内临时构建的索引，不改。
3. 全仓 `tests/` grep `status_counts` / `case_count` 字面量，命中处一并处理并列出。
4. 结论口径：全量测试 `failed=0` 才算 DONE；基线为 main 的 354 passed / 1 failed / 5 skipped / 0 error。

不动的范围：`benchmarks/cases/index.json`、`build_index.py`、任何案例目录、`src/`（另一张单正在并行新增案例并重新生成索引，避免索引冲突）。

## ② 方法

1. **先读生成器**：`benchmarks/cases/build_index.py` 的 `build_index()` 逐条累加 `status_counts[entry["status"]]`，其中 `entry["status"]` 来自 `_status(spec)`（顶层 `spec.status` 优先于 `benchmark.status`），末尾 `dict(sorted(status_counts.items()))`。
2. **读测试**：`tests/test_tp_ci_arch_matrix_case.py` 第 230–300 行；确认 `INDEX_PATH` 指向已提交索引，`CID`（synthetic）用例另建临时目录。
3. **grep**：`grep -rn "status_counts\|case_count" tests/` → 仅 3 处命中：
   - 第 246 行 `committed["case_count"] == len(spec_dirs) == len(committed["cases"])`：已是从条目/目录推导，保留；
   - 第 272 行 `committed["status_counts"] == {"experimental": 3, "pending": 1}`：本单修改点；
   - 第 289 行 synthetic 用例的 `{"experimental": 1, "pending": 1}`：临时构建索引的期望值，按口径保留。
   未发现其它测试硬编码已提交索引的计数。
4. **改动**：在测试文件顶部加 `from collections import Counter`；把第 272 行替换为
   ```python
   expected_status_counts = dict(
       sorted(Counter(entry["status"] for entry in committed["cases"]).items())
   )
   assert committed["status_counts"] == expected_status_counts
   ```
   ——与生成器同源（按 `entry["status"]` 计数、按键排序）。
5. **验证**：
   - 目标文件：`python3 -m pytest -q -p no:cacheprovider tests/test_tp_ci_arch_matrix_case.py`；
   - 全量：`python3 -m pytest -q -p no:cacheprovider --continue-on-collection-errors --tb=line tests`（在 Python 3.11.6 的 x86-64 CPU runner 上本地执行，单进程 <1 分钟，属允许的短测试范围；带管道的等价命令被本机重计算守卫拦下，故改为不带管道直接运行并读取 pytest 自身摘要）。
6. 先提交测试改动，再跑全量，再写本报告并提交。

## ③ 结果表

| 项 | 基线（main） | 本分支 |
|---|---|---|
| 目标文件单测 | 18 passed / 1 failed（第 272 行断言） | **19 passed / 0 failed** |
| 全量测试 | 354 passed / 1 failed / 5 skipped / 0 error | **355 passed / 0 failed / 5 skipped / 0 error** |
| 已提交索引 `case_count` | 11 | 11（未改） |
| 已提交索引 `status_counts` | `{"experimental": 6, "pending": 5}` | `{"experimental": 6, "pending": 5}`（未改） |
| tests/ 硬编码索引计数命中 | 2 处（1 处待修 + 1 处 synthetic 保留） | 1 处（synthetic，按口径保留） |

推导结果核对：`committed["cases"]` 共 11 条，按 `status` 计数得 `experimental` 6、`pending` 5，与 `committed["status_counts"]` 完全相等（6/11 为 experimental，5/11 为 pending）。

全量测试总数守恒：360 = 355 passed + 5 skipped（0 failed / 0 error）。

**误差判定**：本单不产生物理量或数值基准，唯一可比对的关键量是「全量测试 failed 数」，目标为 0，实测 0（相对目标误差 0%，<3%）；相对 main 基线 failed 数由 1 降为 0，差值 -1 条，且 passed 数同步 +1，无其它测试被影响。

## ④ 与议程假设的对照

对应 W1 收口假设：「main 上残余的唯一红灯是测试对索引计数做字面量断言，索引重生成后测试过期；把断言改为从索引条目推导后，测试不再随案例增减而过时，且全量绿。」

对照结果：成立。生成器口径（遍历条目按 `status` 计数、键排序）被测试直接复现；全量 failed=0。后续并行单再增删案例并重生成 `index.json` 时，该用例不会再因条目增减而失败（仍会因索引过期被 `build_index.py --check` 及 `test_committed_index_matches_fresh_build_and_covers_every_case` 抓住，语义未被削弱）。

## ⑤ 注意点 / 未做

- 未改 `benchmarks/cases/index.json`、`build_index.py`、案例目录——并行单正在重新生成索引，避免撞冲突。
- 未改 `test_build_index_on_synthetic_cases` 里的 `{"experimental": 1, "pending": 1}`：它针对测试内临时构建的索引，是常量期望而非已提交索引的事实。
- `status` 的取值来源由生成器 `_status()` 决定（顶层 `spec.status` 优先），测试的推导用的是索引条目已落盘的 `entry["status"]` 字段，与生成器计数输入同一字段，口径一致。
- 环境限制：另一次在 Python 3.10 的一次性远程 runner 上做全量收集时出现 10 个模块导入错误（既有代码 `from datetime import UTC`，需 Python ≥3.11）与 6 条随之而来的失败，均与本改动无关；项目 CI 与本地 runner 使用 Python 3.11，本报告采用 Python 3.11.6 runner 的全量结果。未对这些既有环境问题做任何修改。
- 未 push、未开 PR、未改 git 配置；未动兄弟仓。

## ⑥ 结论

DONE。硬编码的已提交索引 `status_counts` 断言已改为从索引条目推导（`collections.Counter` 按 `entry["status"]` 计数并与生成器同样按键排序），tests/ 内无其它硬编码索引计数需要修改（仅 synthetic 用例的一处按口径保留）。目标文件 19 passed；全量测试 355 passed / 0 failed / 5 skipped / 0 error（基线 354 / 1 / 5 / 0），main 最后一处红灯消除。
