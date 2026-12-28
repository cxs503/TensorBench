# REPORT — RV-VISION-A1：2026-12 科研议程异模型独立复核

日期 2026-12-28；仓 TensorBench（分支为平台自动命名，不抄录）。
只新增 `docs/research/` 下 6 个文件（REVIEW_VISION-A1.md、review_agenda_2026-12.json、
review_agenda_2026-12.ledger.json、review_agenda_2026-12.py、
check_review_agenda_2026-12.py、本报告），未改任何被复核文件与代码。

## ① 案例介绍（对象与范围）

复核对象为另一模型产出并已合入 main 的 2026-12 科研议程四件套：
`docs/research/agenda_2026-12.json`（11 条可证伪假设：1 dev + 10 add_case）、
`docs/research/REPORT_VISION-A1.md`、`docs/research/VISION_2026-12.md`、
`docs/research/check_agenda_2026-12.py`。
复核维度：D1 锚点与参考值出处（含独立复算）、D2 平台案例台账去重、
D3 本仓与兄弟仓现状、D4 成本合理性、D5 可证伪性与自证容差、D6 结构可行性。
去重依据为 the platform benchmark-case ledger snapshot of 2026-12-28（只读，
仓内只引用 case code 与 phase）；兄弟仓只读快照时间：TensorBEM/TensorLBM/
TensorDEM 2026-12-28、TensorFEM 2026-12-27、TensorFVM 2026-11-25（落后，已注明）。

## ② 怎么做的（方法与流程）

1. P0：读四个复核对象（分段过滤，不整文件输出），提交判定表骨架与空判定 JSON。
2. P1：对 REPORT/VISION 的 17 条关键事实陈述逐条核对仓内文件（ls/grep/spec 解析/
   pytest 重跑），给 PASS/FAIL/PARTIAL。
3. P2：写 `review_agenda_2026-12.py`（只读台账快照 + 兄弟仓 benchmarks/ 目录名；
   关键词按各条 hypothesis 预定义，strong 词单命中即重叠、weak 词需 ≥2 命中），
   机器输出 `review_agenda_2026-12.ledger.json`（仅 code/repo/phase/hits）。
4. P3：纯 Python/NumPy 独立复算 5 条（单条命令 <2 min，无远端算力）。
5. P4：逐条 D3–D6 判定，写入 `review_agenda_2026-12.json`（11 条，字段齐全）。
6. P5：写 `check_review_agenda_2026-12.py` 自检（可解析、id 一一对应、verdict 四值、
   evidence 非空、add_case 不得 UNCHECKED、FIX 必有 suggested_fix），运行 PASS。
7. P6：结论与 wave-1 顺序（REVIEW §6）。

## ③ 计算结果（数字表，全部程序化/复算注入）

判定分布（`check_review_agenda_2026-12.py --json`）：
`items=11, counts={PASS:4, FIX:3, DUPLICATE:4, DROP:0}, errors=[], status=PASS`。

| id | verdict | wave1.action | ledger_check.status | 关键证据 |
|---|---|---|---|---|
| AG-01-RESISTANCE-HONEST-TOL | PASS | dev | PARTIAL | 三案例 Ct 复算 3.96320319e-03/4.73956503e-03/4.54147711e-03，误差 25.82/24.73/10.77% 与报告一致 |
| AG-02-BEM-ADDED-MASS-CANON | FIX | split | OVERLAP | ρπa²（ρ=1025,a=1）复算=3220.132469929538（diff=0.0）；workload 在 TensorBEM 快照 0 命中 |
| AG-03-FEM-WINKLER-HETENYI | DUPLICATE | reuse | OVERLAP | 台账 FEM-WINKLER-PLATE-KEI（TensorFEM, parked）同物理同容差 0.05 |
| AG-04-LBM-SPHERE-DRAG | DUPLICATE | reuse | OVERLAP | 台账 LBM-SPHERE-DRAG-RE100（TensorLBM, parked）；C_D(Re=100)=1.091731 复算 |
| AG-05-ADNUM-PROMOTE | PASS | dev | NOVEL | 81.053/15.418=5.2570、81.053/8.331=9.7291 复算吻合 |
| AG-06-DEM-DIRECT-SHEAR | DUPLICATE | reuse | OVERLAP | 台账 DEM-CLUMP-DIRECT-SHEAR（auditing）+ DEM-DIRECT-SHEAR-CALIB*（parked） |
| AG-07-FVM-VOF-TWOPHASE | DUPLICATE | reuse | OVERLAP | 台账 FVM-HYSING-BUBBLE-C1/C2、FVM-ZALESAK-ROTATION（均 parked） |
| AG-08-BEM-WIGLEY-MICHELL | FIX | reuse | PARTIAL | 兄弟仓报告 3.673e-04/1.721e-04（tol 5e-02 PASS）/92 s 全部核实；案例已存在 |
| AG-09-DEVICE-ENV-CAPTURE | PASS | dev | NOVEL | grep gpu tensorbench/*.py 0 命中（重跑）；台账 0 匹配 |
| AG-10-LBM-SCALING-AMR | FIX | reuse | PARTIAL | 兄弟仓 tensorlbm_gpu_scaling 已有弱/强扩展 runner（归档仅 CPU） |
| AG-11-AGENTBENCH-FIRST-RUN | PASS | dev | NOVEL | MMS 收敛阶复算 2.049/2.024/2.012（锚点 2.0±0.1） |

事实核对（17 条）：16 PASS + 1 PARTIAL（「runner.py 只记 cpu_cores」措辞过窄，
核心结论「无设备字段」成立）；0 FAIL。详见 REVIEW_VISION-A1.md §1。

## ④ 结果图

无图。理由：本单为纯文档/台账/复算复核任务，无场量、无求解器运行、无时间序列
可绘制；全部结论以表格与机器可读 JSON 承载（review_agenda_2026-12.json、
review_agenda_2026-12.ledger.json），数字均可由仓内文件与台账快照复现。

## ⑤ 注意点（坑与局限）

1. 协调官粗筛称「球阻力 Re=100 在台账里已是 done」，2026-12-28 快照中
   LBM-SPHERE-DRAG-RE100 的 phase 为 parked —— 不影响 DUPLICATE 判定，但建单前
   应对账台账 phase（已写入 REVIEW §6 建议 2）。
2. 台账 verified 行引用的 workload（cylinder-translating-added-mass-64）在
   TensorBEM main 快照中不存在（全仓检索 0 命中）——AG-02 的「复现台账 got 值」
   判据当前不可达，判 FIX 并给出 suggested_fix（REVIEW §0/§4）。
3. TensorFVM 兄弟仓快照 2026-11-25 落后约 5 周，涉及 FVM 的目录级结论以台账为准
   并已注明；Hysing 终端速度、μ 目标值等文献参考值无法联网核对，判据以仓内工件为准。
4. adnum_wave1 未整体复跑（需 480 次求解，超出单命令 2 min 预算），仅对 README
   表内数字做算术复算；AG-03 Hetenyi 级数解、AG-08 Wigley–Michell 未独立数值复算
   （前者参考在兄弟仓报告内，后者需数值积分 + BEM，按任务口径核对出处）。
5. 台账快照为 2026-12-28 时点，其后新增/变更的案例不在本复核覆盖内。

## ⑥ 误差判定（关键量 vs 基准，逐项）

本单为复核任务，「误差」= 独立复算值 vs 议程/报告值：

| 量 | 复算 | 报告/议程 | 相对差 | 是否 <3% |
|---|---|---|---|---|
| suboff Ct | 3.96320319e-03 | 3.963203e-03 | <1e-7 | 是 |
| dtmb5415 Ct | 4.73956503e-03 | 4.739565e-03 | <1e-7 | 是 |
| kvlcc2 Ct | 4.54147711e-03 | 4.541477e-03 | <1e-7 | 是 |
| 圆柱附加质量 ρπa² | 3220.132469929538 | 3220.132469929538 | 0.0 | 是 |
| AD/FD 墙钟比 | 5.2570 / 9.7291 | 5.257 / 9.729 | <0.001 | 是 |
| MMS 观测收敛阶 | 2.049/2.024/2.012 | 2.0±0.1 | 在容差内 | 是 |

无基准项（如实声明）：Hysing 终端速度、μ 目标值、DTRC-92/001 等实验参考值
无法联网核对，未参与上表；其判据以仓内工件/台账为准。
唯一非数值偏差：协调官「done」声明 vs 快照「parked」（phase 标注问题，非数值误差）。

## 自检与站点扫描

- `python3 docs/research/check_review_agenda_2026-12.py` → PASS（输出见 REVIEW §5）。
- 六个新增文件逐一通过站点中性扫描（site_gate.scan_strict），输出均为 `[]`。
- 未使用远端算力；单条命令 ≤2 min；未改任何被复核文件。
