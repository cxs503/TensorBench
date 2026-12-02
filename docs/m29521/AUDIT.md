# 交差审计 — m22925（PROD-BE · 商业证据核验引擎 · TensorBench）

审计单：m29521（board-audit，2026-12-02）。对象：m22925（succeeded，PR #26/#29 已并 origin/main）。
性质：交差核验，非重做。基准判据= tensor_benchmark_cases(anchor_slug='PROD-BE') + 验收三件套 + 报告六段。

## 1. 验收三件套逐项核验（全部独立复算，非抄报告）

| 件 | 判据 | 结果 | 证据 |
|---|---|---|---|
| run_artifacts | 文件真实存在且已入库 | **PASS** | `docs/m22925/demo/` 8 个 JSON + demo_invoice.pdf + timing.json 在 origin/main（PR #26 11-16、PR #29 11-17 合并）；试点工件 `docs/pilots/BP-20261115-tensorai-bp-field-extraction/` 17 文件在库 |
| benchmark ref vs got | got 在容差内 | **N/A（无注册基准）** | `SELECT case_name,metric,tolerance FROM tensor_benchmark_cases WHERE anchor_slug='PROD-BE'` → **0 行**（全表 215 行，无 PROD-BE 锚点）。got 侧为内部一致性数值（见 §3），无外部 ref 可比对；试点自报 overall_status=partial（无标注真值语料），如实 |
| repro_cmd 可执行 | 真跑 exit 0 | **PASS** | `python3 docs/m22925/run_demo.py` 2026-12-02 复跑 exit 0，5 阶段 1.232s；consistent_bundle 6/6 passed、mismatch_bundle 正确 failed(invoice.purchase_order_match)；工件与提交版仅时间戳/wall_seconds 差异，内容确定 |

## 2. 证据绑定独立复算（check_verdict_row.py 5/5 passed + 本审计手工复核）

- validation_report.json @9736bdd3… sha256=f9b88fec299c… 复算一致；
- review_receipt_amended.json @7ce03763… sha256=6f1376059f5d… 复算一致（HEAD 与引用 commit 字节相同，git diff 为空）；
- criteria_v1.md @8c18865… sha256=4bd2e5208cb9… 复算一致（=criteria_freeze.json#criteria_sha256）；
- 回执六查全 passed、checks_not_run=[]、blocking_conditions=[]、rerun.exit_code=0、independence=independent；
- 台账行 id=911（repo=TensorBench, mission=22060, level=3, gate_state=no-reopen(ledger-gate)）与 STATUS.json 绑定一致；
- 任务书所称 "verdict 909" 不存在（id 空洞），实际行=911；m22925 已按实绑定并用 `tests/test_be_scenario_publish.py::test_brief_row_number_909_does_not_exist` 钉住——处置诚实；
- PUBLISH_RECORD.md 引用的旧版回执（@ee5d828, sha256 51d7210f…）与 STATUS.json 引用的现行版（@7ce03763, sha256 6f137605…）均为真实可解析 blob，文档已解释两 commit 由来（回执在 m22762 修订）——非矛盾。

## 3. got 数值清单（无外部 ref，仅内部一致性；零手抄，均出自在库工件）

试点（validation_report.json / numbers.json，run_id BP-…-2026-11-15T15:38:42Z）：
13/13 检查 passed；19/19 页摄取；bp 字段 9/10（funding_amount 缺，如实记 0）；
22/22 提案批准、22/22 抽查一致；4/4 负例通过；73/73 回归通过；
fund_use_sum=100、3 行 revenue 行和=100、roadmap 窗口 [0,12,24,36] 连续。
demo（timing.json，2026-12-02 复跑）：5 阶段全 exit 0，总 1.232s。

## 4. 报告六段核验

**FAIL（缺口）**：tensor_reports id=20766（mission 22925）markdown 仅 50 字符
（"协调者代落表：交付=docs/m22925/{PUBLISH_RECORD.md,DEMO.md}"），非论文级六段报告。
仓内 PUBLISH_RECORD.md / DEMO.md 质量合格，但报告面（tensor_reports）六段不齐全。

## 5. 测试与版本

- `python3 -m pytest -q`（2026-12-02，origin/main 头 03e600b）：**215 passed, 5 skipped**（m22925 当时报 203，套件其后增长，无回归）；
- `tests/test_be_scenario_publish.py` 12 条守卫在库；
- `python -m tensorbench --version` → tensorbench 0.2.0（pyproject.toml 一致）；
- BE 四命令在 tensorbench/cli.py:143,150,159,171（reconcile-business / extract-pdf / propose-pdf-fields / review-pdf-fields）。

## 6. 判级（L0-L5，级别=功能实质）

**判 L2（独立功能实现：真代码 输入→计算→输出）**。
- 是 L2：m22925 自身交付=状态发布工具（patch_status.py 幂等+--check）+ 演示链（run_demo.py 驱动 4 条真 CLI：PDF→页面证据→字段提案→评审→对账，8 工件落盘）+ 5 查守卫（check_verdict_row.py）+ 12 条测试，全部真代码、可复跑、有测试。
- 非 L3：本单未把新能力接入主求解器/平台——BE 引擎的 CLI 集成与真实场景端到端是前序单（m22060 试点，台账行 911 已判 level 3）的实质；本单是发布+包装，不重复计级。
- 非 L4：无注册基准案（§1）、无外部参考值、无对真值的误差分析（试点自报 partial）；L4 前置=第二份异布局授权文档或标注 holdout（STATUS.json#next_gate 已写明）。

## 7. 结论

- 验收三件套：2/3 PASS + 1 项 N/A（无注册基准，如实记 gap，非造假）；
- 报告六段：不齐全（tensor_reports 为 50 字符代落表 stub）——记 gap，不改变功能判级，但报告面欠账应补；
- 证据链：全部现算绑定可复算，无新造证据，无虚标；
- 判级 **L2**，落表 tensor_maturity_verdicts（verdict_by=board-audit, mission_id=29521）。
