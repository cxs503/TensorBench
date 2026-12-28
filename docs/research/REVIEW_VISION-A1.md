# REVIEW — VISION-A1：2026-12 科研议程异模型独立复核

复核对象（均在 main，未改动）：`docs/research/agenda_2026-12.json`（11 条）、
`docs/research/REPORT_VISION-A1.md`、`docs/research/VISION_2026-12.md`、
`docs/research/check_agenda_2026-12.py`。

去重依据：the platform benchmark-case ledger snapshot of 2026-12-28（只读快照，
仓内只引用 case code 与 phase，不抄录原文）。
兄弟仓快照时间（各仓 origin/main 最后提交时间，只读）：TensorBEM 2026-12-28、
TensorLBM 2026-12-28、TensorFEM 2026-12-27、TensorDEM 2026-12-28、
TensorFVM 2026-11-25（明显落后，涉及 FVM 的目录级结论以台账为准并注明）。

## 0. 判定表（11 条）

| id | type | target_repo | verdict | 一句话理由 |
|---|---|---|---|---|
| AG-01-RESISTANCE-HONEST-TOL | dev | TensorBench | PASS | 参考值出处在仓内 spec；三案例误差独立复算全部对上；15% 为平台标准非自证 |
| AG-02-BEM-ADDED-MASS-CANON | add_case | TensorBEM | FIX | 参考值闭式 ρπa² 复算精确吻合，但「复现台账 got 值」判据不可达（workload 不在目标仓快照） |
| AG-03-FEM-WINKLER-HETENYI | add_case | TensorFEM | DUPLICATE | 台账 FEM-WINKLER-PLATE-KEI（parked）同物理同容差，兄弟仓已有同名目录 |
| AG-04-LBM-SPHERE-DRAG | add_case | TensorLBM | DUPLICATE | 台账 LBM-SPHERE-DRAG-RE100（parked）即 Re=100 vs Schiller–Naumann；协调官「已 done」与快照不符 |
| AG-05-ADNUM-PROMOTE | add_case | TensorBench | PASS | 参考数字在仓内 README，比值算术复算吻合；台账无同假设案例 |
| AG-06-DEM-DIRECT-SHEAR | add_case | TensorDEM | DUPLICATE | 台账 DEM-DIRECT-SHEAR-CALIB（parked）/DEM-CLUMP-DIRECT-SHEAR（auditing）同假设 |
| AG-07-FVM-VOF-TWOPHASE | add_case | TensorFVM | DUPLICATE | 台账 FVM-HYSING-BUBBLE-C1/C2、FVM-ZALESAK-ROTATION（均 parked）同假设 |
| AG-08-BEM-WIGLEY-MICHELL | add_case | TensorBEM | FIX | 数字在兄弟仓报告核实（3.673e-04/1.721e-04/92 s），但案例已存在于兄弟仓，应改「晋升」而非新建 |
| AG-09-DEVICE-ENV-CAPTURE | add_case | TensorBench | PASS | 台账零匹配；「无设备字段」陈述核实为真；anchor 的 reference_value=0.0 编码需修正 |
| AG-10-LBM-SCALING-AMR | add_case | TensorLBM | FIX | 兄弟仓已有 tensorlbm_gpu_scaling 案例（弱/强扩展 runner，多 GPU 未测），应补全而非新建 |
| AG-11-AGENTBENCH-FIRST-RUN | add_case | TensorBench | PASS | 制造解在仓内 grader 工件；收敛阶独立复算 2.01–2.05 与锚点 2.0±0.1 一致 |

## 1. 事实核对（REPORT / VISION 关键陈述）

| # | 陈述（出处） | 判定 | 证据 |
|---|---|---|---|
| 1 | `benchmarks/cases/` 只有 3 个案例 suboff/dtmb5415/kvlcc2（REPORT §2） | PASS | `ls benchmarks/cases/`：恰 3 个案例目录 + compare_results.py + repro.sh |
| 2 | 三案例容差 +27%/+32%/+15%（REPORT §2） | PASS | 各 spec.json `acceptance.reference.tolerance_pct` = 27/32/15；阈值 0.004/0.005/0.00472 = 实验值×1.27/1.32/1.15 |
| 3 | 实跑相对误差 25.82%/24.73%/10.77%（REPORT §2、VISION §2.1） | PASS | 本复核独立复算（§3 表）：25.82%/24.73%/10.77%，三例全部吻合 |
| 4 | Cw 与 form_factor 是命令行常量（REPORT §2） | PASS | 三 spec 的 `workload.command`：Cw=0.00000/0.00080/0.00020，form_factor=1.050/1.200/1.250 |
| 5 | `grep gpu tensorbench/*.py` 0 命中（REPORT §2） | PASS | 本复核重跑，0 命中 |
| 6 | `runner.py:352` 只记 cpu_cores（REPORT §2） | PARTIAL | environment 块实际还记 os/architecture/cpu/runtime/precision；「无 GPU/设备字段」核心结论成立，「只记 cpu_cores」措辞过窄 |
| 7 | 285 例测试 280 passed / 5 skipped / 12.90 s（REPORT §3） | PASS | 本复核重跑 pytest：280 passed, 5 skipped, 13.63 s（计数一致，墙钟略差） |
| 8 | leaderboard 2026-12-20 两文件是合成冒烟夹具（REPORT §2） | PASS | `leaderboard/README.md` 第 20 行原文自述 |
| 9 | KPI bench-10 报告 §③（docs/，文件名含平台任务号，不抄录）：13 条锚点全 pending、唯一 verified 为 tensorbem.cylinder-added-mass（REPORT §2、VISION §2.3） | PASS | 该报告（docs/，文件名含平台任务号，此处以 `docs/*_kpi_bench10.md` 指代）：「pending=13，verified=0」；verified 行 ref=3220.132469929538 / got=3225.3250921803083 / rel=0.0016125 / tol=0.01 与议程引用一致 |
| 10 | 仓根 metrics.json 与 kvlcc2 实跑值完全一致（VISION §2.1） | PASS | metrics.json：Ct=4.541477114142221、Fn=0.13954990357849692、Re=7534213.696224758，与报告数字一致 |
| 11 | `benchmarks/` 下无任何 scaling 工作负载（REPORT §2） | PASS | workloads/ 仅 resistance_ittc78.py；reference/ 仅 adnum_wave1、stencil2d5pt |
| 12 | adnum 墙钟 81.053/15.418/2.755 ms、AD 对解析 JVP 慢 9.729 倍（VISION §2.2） | PASS | `benchmarks/reference/adnum_wave1/README.md` 表：analytic JVP=8.331 ms、normalized FD-JVP=15.418、AD-JVP=81.053；81.053/8.331=9.7291、81.053/15.418=5.2570（§3 表） |
| 13 | T1-L2-poisson-mms 制造解 u=sin(πx)sin(πy)+0.1xy（议程 AG-11） | PASS | `agentbench/tasks/T1-L2-poisson-mms/grader/reference_solution/result.json` 原文一致 |
| 14 | AG-08 引用的 kochin 3.673e-04 / 面元 1.721e-04 / 容差 5e-02 PASS / 本机 92 s（议程 AG-08） | PASS | TensorBEM 仓 board-audit 报告（docs/board_audit/ 下，目录名为平台任务号，此处不抄录）：`kochin_vs_reference_resistance 3.673e-04 (5.000e-02) PASS`、`panels_vs_reference_resistance 1.721e-04 PASS`；案例文档第 6 行「本机 92 s」 |
| 15 | AG-03 引用的 TensorFEM `docs/hetenyi_benchmark_report.md` 存在（议程 AG-03） | PASS | TensorFEM 仓 docs/ 下存在该文件（快照 2026-12-27） |
| 16 | AG-07 引用的 TensorFVM `docs/HYSING_INTEGRATION_REPORT.md`、`docs/GAP-FVM-TWOPHASE` 存在（议程 AG-07） | PASS | 两者均在 TensorFVM 仓 docs/ 下（快照 2026-11-25，落后约 5 周，目录级结论以台账为准） |
| 17 | 「CODED 前缀落库门 / parked 在本仓 0 命中 → 未核实」（REPORT §2） | PASS | 本复核未另行复核该否定性陈述，维持原报告「未核实」口径 |

## 2. 台账去重（ledger dedup）

方法：`docs/research/review_agenda_2026-12.py`（只读台账快照 + 兄弟仓 benchmarks/
目录名；关键词由复核者按各条 hypothesis 预定义，strong 词单命中即算重叠，weak 词
需 ≥2 命中）。机器输出：`docs/research/review_agenda_2026-12.ledger.json`。
判定（复核者终判，可覆盖脚本 suggested_status）：

| id | ledger_check.status | 关键匹配（code / repo / phase） |
|---|---|---|
| AG-01 | PARTIAL | 仅弱匹配：CAD-DTMB5415-PRINCIPALS（TensorCAD, parked）、CAD-SUBOFF-AFF8-UNION-VOLUME（TensorCAD, parked）等几何案例，物理量不同（几何 vs 阻力容差） |
| AG-02 | OVERLAP | BEM-2D-CYL-RADIATION（TensorBEM, parked）：深水圆柱 surge/heave 附加质量，A_11/(ρπa²)=1 闭式；BEM-CYL-FREE-SURFACE-ADDED（TensorBEM, done）为自由面物理，不同 |
| AG-03 | OVERLAP | FEM-WINKLER-PLATE-KEI（TensorFEM, parked）：无限 Mindlin 板 Winkler 地基中心点载 vs Hetenyi kei 闭式，tol 0.05，锚点 GAP-FEM-WINKLER —— 与议程同物理同容差 |
| AG-04 | OVERLAP | LBM-SPHERE-DRAG-RE100（TensorLBM, parked）：Re=100 球阻力 vs Schiller–Naumann，tol 0.08；另有 LBM-SPHERE-DRAG / -SN / -SN-CORRELATION（均 parked） |
| AG-05 | NOVEL | 仅弱匹配 CAD-AUTODIFF-GRADCHECK（TensorCAD, done，CAD 自动微分 gradcheck，不同范围） |
| AG-06 | OVERLAP | DEM-CLUMP-DIRECT-SHEAR（TensorDEM, auditing）；DEM-DIRECT-SHEAR-CALIB / -INVERSE / -V2 / -WIDE / -MU-CALIB（TensorDEM, parked）—— 直剪 μ 标定同假设 |
| AG-07 | OVERLAP | FVM-HYSING-BUBBLE-C1 / -C2 / FVM-HYSING-CASE1（TensorFVM, parked）；FVM-ZALESAK-ROTATION（TensorFVM, parked）；SPH-RISING-BUBBLE-HYSING（TensorSPH, parked） |
| AG-08 | PARTIAL | 台账无 Wigley3 兴波阻力案例（弱匹配 BEM-WAVE-FLUME（TensorBEM, parked）为水槽造波、CAD-WIGLEY-* 为几何）；但兄弟仓已有 journee_wigley3_forward_speed 目录与已验证案例文档 |
| AG-09 | NOVEL | 0 匹配 |
| AG-10 | PARTIAL | 台账仅弱匹配 LBM-HEAT-COND-GRID-LADDER（TensorLBM, parked）；兄弟仓已有 tensorlbm_gpu_scaling 目录（弱/强扩展 runner，归档运行仅 CPU，多 GPU 未测） |
| AG-11 | NOVEL | 匹配均为他仓 MMS 案例（FVM-HEAT-CONDUCTION-MMS done、DG-NS-MMS-2D parked），非 agentbench 首跑 |

与协调官粗筛对照：其指出的 5 条重叠（球阻力 Schiller–Naumann、Hysing 上升气泡、
DEM 直剪、Winkler 板、圆柱附加质量）全部在本复核中确认（AG-04/07/06/03/02）。
差异一处：协调官称「球阻力 Re=100 在台账里已是 done」，2026-12-28 快照中
LBM-SPHERE-DRAG-RE100 的 phase 为 **parked**（非 done）——不影响 DUPLICATE 判定，
但建单前应对账台账 phase。

## 3. 独立复算（D1，5 条）

纯 Python/NumPy，单条命令 <2 min。参考值出处无法联网核对的文献值标注「无法核对」。

| 条 | 量 | 议程/报告值 | 复算值 | 差异 | 出处核对 |
|---|---|---|---|---|---|
| AG-02 | 深水圆柱单位跨长附加质量 ρπa²（ρ=1025, a=1） | 3220.132469929538 | 3220.132469929538 | 0.0（精确） | 闭式；与台账 verified 行 ref 一致。注意：TensorBEM 仓 Ursell 研究中同一数字标注为 displaced_mass_per_unit_span=ρπa²，深水中圆柱附加质量恰等于排水质量，口径自洽 |
| AG-04 | Schiller–Naumann C_D(Re=100)=24/Re·(1+0.15Re^0.687) | 关联式带（tol 8%） | 1.091731 | — | 闭式关联（Schiller & Naumann 1933；Morsi & Alexander 1972 同式）；文献原文无法联网核对，公式为教科书标准式 |
| AG-01 | suboff/dtmb5415/kvlcc2 的 Ct（ITTC-78 代数复算） | 3.963203e-03 / 4.739565e-03 / 4.541477e-03；误差 25.82/24.73/10.77% | 3.96320319e-03 / 4.73956503e-03 / 4.54147711e-03；25.82/24.73/10.77% | <1e-9（舍入内） | 公式与参数取自各 spec 的 workload.command；实验参考值（DTRC-92/001、INSEAN 2001、SIMMAN 2008）无法联网核对 |
| AG-05 | AD-JVP/归一化 FD-JVP 墙钟比；AD-JVP/解析 JVP 比 | 5.257；9.729 | 81.053/15.418=5.2570；81.053/8.331=9.7291 | <0.001 | 输入数字取自仓内 adnum_wave1 README 表（§1 表 #12 已核） |
| AG-11 | 五点格式 Poisson MMS 观测收敛阶（u=sin(πx)sin(πy)+0.1xy，n=16/32/64/128） | 锚点 2.0±0.1 | L2=1.717e-3/4.147e-4/1.020e-4/2.530e-5；阶 2.049/2.024/2.012 | 阶在 2.0±0.1 内 | 本复核独立实现（直接法解线性方程组）；注意 0.1xy 项拉普拉斯为 0，源项只含 2π²sin(πx)sin(πy) |

未复算（如实列出）：AG-03 Hetenyi 级数解（议程 reference_value=null，参考在
TensorFEM 报告内，未展开复算）；AG-08 Wigley–Michell（需数值积分 + BEM，按任务
口径核对出处：兄弟仓报告数字已核实，见 §1 表 #14）；AG-06/07 的文献参考值
（μ 目标值、Hysing 终端速度）无法联网核对，判据以仓内工件为准。

## 4. 逐条判定（D3–D6 摘要，全文见 review_agenda_2026-12.json）

| id | D3 仓内/兄弟仓现状 | D4 成本 | D5 可证伪/自证 | D6 结构 | verdict |
|---|---|---|---|---|---|
| AG-01 | 本仓 3 案例即对象，无既有实现 | ok（1 cpu_node_h/4 wall_h） | ok；15% 平台标准非自证 | 单仓 dev | PASS |
| AG-02 | 目标仓快照无该 workload（全仓检索 0 命中）；台账 BEM-2D-CYL-RADIATION（parked）同物理 | ok | 1% 对闭式 ok；「复现台账 got 值」判据不可达 | 需拆：规格单（本仓）+ 实现单（TensorBEM） | FIX |
| AG-03 | 兄弟仓已有 FEM-WINKLER-PLATE-KEI 目录 + hetenyi 报告 | ok | ok（5% 对闭式） | 复用已有设计 | DUPLICATE |
| AG-04 | 兄弟仓已有 LBM-SPHERE-DRAG* 目录；台账 4 条 parked 同物理 | ok | ok（8% 对关联式） | 复用已有设计 | DUPLICATE |
| AG-05 | 本仓 reference/adnum_wave1 即对象，无 cases/ 级案例 | ok | ok（比值判据预注册，非自证） | 单仓 dev | PASS |
| AG-06 | 兄弟仓已有 DEM-DIRECT-SHEAR-CALIB* 目录；台账 6 条同假设 | ok | ok（10% 预注册 + 禁自证条款） | 复用已有设计 | DUPLICATE |
| AG-07 | 兄弟仓 hysing_gate.py 已集成（快照 2026-11-25 落后，以台账为准）；台账 4 条 parked | ok | ok（10% + 守恒判据预注册） | 复用已有设计 | DUPLICATE |
| AG-08 | 兄弟仓已有 journee_wigley3_forward_speed + 已验证案例文档；台账无条目（缺口） | ok | ok（5% + 几何门 + 禁 Michell 当实验验证） | 复用（晋升）+ 补台账 | FIX |
| AG-09 | 本仓无设备字段（核实为真），无同类案例 | ok | ok（判据在 benchmark.json 预注册）；anchor reference_value=0.0 编码缺陷 | 单仓 dev | PASS |
| AG-10 | 兄弟仓已有 tensorlbm_gpu_scaling（归档仅 CPU，多 GPU 未测） | ok | ok（禁合成填充条款） | 复用（补全）已有案例 | FIX |
| AG-11 | 本仓 agentbench/ 基础设施齐（pilot 6 任务），无首跑记录 | ok（API 受限） | ok（分母完整性 + 禁自评条款） | 单仓 dev | PASS |

## 5. 自检输出

命令：`python3 docs/research/check_review_agenda_2026-12.py`

```text
review=docs/research/review_agenda_2026-12.json items=11 counts={'PASS': 4, 'FIX': 3, 'DUPLICATE': 4}
  [PASS] AG-01-RESISTANCE-HONEST-TOL ledger=PARTIAL wave1=dev
  [FIX] AG-02-BEM-ADDED-MASS-CANON ledger=OVERLAP wave1=split
  [DUPLICATE] AG-03-FEM-WINKLER-HETENYI ledger=OVERLAP wave1=reuse
  [DUPLICATE] AG-04-LBM-SPHERE-DRAG ledger=OVERLAP wave1=reuse
  [PASS] AG-05-ADNUM-PROMOTE ledger=NOVEL wave1=dev
  [DUPLICATE] AG-06-DEM-DIRECT-SHEAR ledger=OVERLAP wave1=reuse
  [DUPLICATE] AG-07-FVM-VOF-TWOPHASE ledger=OVERLAP wave1=reuse
  [FIX] AG-08-BEM-WIGLEY-MICHELL ledger=PARTIAL wave1=reuse
  [PASS] AG-09-DEVICE-ENV-CAPTURE ledger=NOVEL wave1=dev
  [FIX] AG-10-LBM-SCALING-AMR ledger=PARTIAL wave1=reuse
  [PASS] AG-11-AGENTBENCH-FIRST-RUN ledger=NOVEL wave1=dev
PASS
```

`--json` 摘要：`items=11, counts={PASS:4, FIX:3, DUPLICATE:4}, errors=[], status="PASS"`。

## 6. 结论与 wave-1 建议

**总体判定**：11 条中 4 条可直接进 wave-1（PASS：AG-01/05/09/11）；3 条需修改后
建单（FIX：AG-02/08/10，均为「新建」框架错误，应改为拆分/晋升/补全）；4 条与台账
已有设计重复（DUPLICATE：AG-03/04/06/07，改为复用/晋升单）；0 条建议放弃（DROP）。
未发现「峰值相加/合成填充」式成本主张；未发现自证容差（AG-01 的 15% 为平台标准，
其余容差均对闭式/关联式/预注册判据）。

**推荐 wave-1 顺序**（按成本升序 + 依赖序）：
1. AG-01（最便宜，让现有 3 案例口径变诚实；若 suboff/dtmb5415 收紧后 >15% 按 honest-FAIL 落盘）
2. AG-05（唯一触碰可微承诺，单仓）
3. AG-09（可移植测量机制，单仓）
4. AG-11（agent 面首跑，单仓）
5. AG-02（按 suggested_fix 拆为规格单 + TensorBEM 实现单）
6. AG-08（晋升 TensorBEM 已有 Wigley3 案例 + 补台账条目）
7. AG-10（补全 TensorLBM 已有 tensorlbm_gpu_scaling 案例）
8. 四个 DUPLICATE 晋升单（AG-03/04/06/07，引用台账 code，可并行）

**给 owner 的建议（≤3 条）**：
1. 4 条 DUPLICATE 不要按「新增案例」建单，改为引用台账 code 的晋升单
   （FEM-WINKLER-PLATE-KEI、LBM-SPHERE-DRAG-RE100、DEM-DIRECT-SHEAR-CALIB、
   FVM-HYSING-BUBBLE-C1/C2 + FVM-ZALESAK-ROTATION），避免同物理双案例与机时浪费。
2. 协调官粗筛中「球阻力 Re=100 在台账里已是 done」与 2026-12-28 快照不符
   （phase=parked）；建单前把台账 phase 与议程/粗筛声明对账一次。
3. 台账 verified 行引用的 workload（cylinder-translating-added-mass-64）不在
   TensorBEM main 快照中（全仓 0 命中）；AG-02 建单前先确认该 workload 归属
   （平台 host 侧 vs 目标仓），否则「复现台账 got 值」判据不可达。
