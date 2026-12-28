# REVIEW — RV-W1-TB1：TensorBench wave-1 案例类 PR 异模型复核（#46 / #47 / #49 / #50）

锚点：RV-W1-TB1。本文件是**异模型复核**：只复核、不改被复核文件；每条主张给出独立复算证据（命令 + 输出摘录）；无法独立复算的写 UNVERIFIABLE 并说明原因。报告里的数字只作「被核对值」。

## ① 范围与方法

**被复核 PR（已合入 main）**：

| PR | 锚点 | 文件数 | 对应报告 |
|---|---|---|---|
| #46 | W1-AG-01 | 11 | docs/research/REPORT_W1-AG-01.md |
| #47 | W1-AG-05 | 16 | docs/research/REPORT_W1-AG-05.md |
| #49 | W1-AG-08 | 6 | docs/research/REPORT_W1-AG-08.md |
| #50 | W1-AG-09 | 11 | docs/research/REPORT_W1-AG-09.md |

**范围**：只读四个 PR 涉及的全部文件（案例目录、tensorbench/、schemas/、tests/、报告、各案例 result.json）；兄弟仓只读（经 `git show origin/main:<路径>` 核对，不改不推）。只写本复核文件（docs/research/ 下）。

**方法**：
1. 逐条读 spec.json 的 acceptance 字段（comparator/threshold/reference/tolerance_pct）与 result.json 的 acceptance/metrics 字段，核对一一对应。
2. 用**独立脚本**复算：Michell 积分用 scipy.integrate.quad（不用仓内闭式与 v-代换）；阻力 Ct 直接跑 workload；adnum_wave1 直接跑 run_case.py；Wigley III 直接跑 run_case.py（经兄弟仓只读检出）；stencil2d5pt 直接跑 torch 脚本（CPU 本机 + GPU 一次作业）。
3. 对「一致」主张用逐字段比对（reconciliation 的 per_metric_abs_diff）与哈希核对。
4. 所有复算数字来自本复核自己运行的命令，报告数字只作被核对值。

**算力**：本地 CPU 为主（单次复跑 ≤10 分钟）；GPU 一次作业（≤10 分钟墙钟，仅 A6）。

## ② 逐条判定表

| 条 | 主张 | 判定 | 一句话依据 |
|---|---|---|---|
| A1 | #46 阻力验收收紧为相对实验值 ≤15%，Cw 改由 Michell 计算，新增 12 单元测试 | **PASS** | 三案 spec 阈值恰为 Ct_exp×1.15（0.0036225/0.00437/0.004715）；旧阈值 0.00400/0.00500/0.00472 均比 15% 宽；独立 Michell 积分与仓内实现相对差 1e-5~1e-4；12 测试全过 |
| A2 | #46 新阈值三案重跑为 0 PASS / 3 honest-FAIL，阈值未放宽 | **PASS** | 三案 Ct 复跑与 verdict.json 逐位一致（+67.19%/+61.88%/+231.77%），无改 PASS 记录 |
| A3 | #47 判据先于结果写进 spec（pre-registered），status 与指标齐全 | **PASS** | spec 两判据（rms<1e-8、ratio≤2.0）与 result.json 一一对应；复跑 rms 逐位一致 |
| A4 | #47 「2× 墙钟」主张的结论与证据自洽 | **PASS** | 报告墙钟表与 result.json 原始字段逐项一致；复跑墙钟与记录差 ~1%（远小于 ±50%）；基线 3.95× 超 2.0 门、新路径 0.33× 过门，结论自洽 |
| A5 | #49 Wigley III：Kochin 3.673e-04、最细面元 1.721e-04、几何门 1.388e-16、墙钟 46.6 s；与兄弟仓逐指标一致 | **PASS** | 复跑五物理指标与 result.json 逐位一致；「一致」=19 指标 max_abs_diff 0.0；墙钟 46.6 s 为运行相关量（记录 45.5 s、复跑 45.98–48.16 s，同量级） |
| A6 | #50 双记录：CPU/GPU max_rel_error 逐位相同 1.7365028984972497e-05，墙钟比 4.98× | **PASS** | CPU 复跑逐位一致；GPU 一次作业复跑 max_rel_error 1.736503e-05（与记录同）；环境字段齐全、时间戳自洽；墙钟比 0.158499/0.031845=4.977 |

**判定汇总：6 PASS / 0 FIX / 0 FAIL / 0 UNVERIFIABLE。**

## ③ 复算记录（命令 + 输出摘录）

### A1 / A2（PR #46，阻力三案例）

**读 spec 的 acceptance 字段**（python 过滤打印）：

```
suboff    : comparator "<="  threshold 0.0036225  tolerance_pct 15  Ct_exp 0.00315
dtmb5415  : comparator "<="  threshold 0.00437    tolerance_pct 15  Ct_exp 0.0038
kvlcc2    : comparator "<="  threshold 0.004715   tolerance_pct 15  Ct_exp 0.0041
```

阈值 = Ct_exp × 1.15 严格成立（0.00315×1.15=0.0036225；0.0038×1.15=0.00437；0.0041×1.15=0.004715）。

**旧阈值（git show 该 PR diff）**：suboff 0.00400（tolerance_pct 27）、dtmb5415 0.00500（32）、kvlcc2 0.00472（15.12%）；旧判据名为 `Ct_range`（范围型，非相对实验值）。

**独立 Michell 积分**（scipy.integrate.quad 直接积分，不用仓内闭式与 v-代换）：

```
suboff    : indep=1.303182015914e-03  repo=1.303168426707e-03  rel_diff=1.043e-05
dtmb5415  : indep=2.211940084747e-03  repo=2.211944275726e-03  rel_diff=1.895e-06
kvlcc2    : indep=9.262345182202e-03  repo=9.261186839278e-03  rel_diff=1.251e-04
```

**单元测试**：`python3 -m pytest tests/test_wave_resistance_michell.py -q` → `12 passed`。

**三案 Ct 复跑**（workload 直跑）：

```
suboff    : Ct=5.266372e-03  Cw=1.303168e-03  Fn=0.2010   （verdict 5.266372e-03，逐位一致）
dtmb5415  : Ct=6.151509e-03  Cw=2.211944e-03  Fn=0.2932   （verdict 6.151509e-03，逐位一致）
kvlcc2    : Ct=1.360266e-02  Cw=9.261187e-03  Fn=0.1395   （verdict 1.360266e-02，逐位一致）
```

verdict.json：三案均 `honest-FAIL`（rel_error +67.19% / +61.88% / +231.77%），0 PASS。

### A3 / A4（PR #47，adnum_wave1）

**spec 判据**：`rms_residual < 1e-8`、`time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp <= 2.0`（reference_value 1.0、tolerance 1.0、tolerance_pct 100）。

**result.json**：rms_residual=1.00376652023337e-11（passed）、ratio=0.33251933935247363（passed）、acceptance.status=passed。

**复跑**（`run_case.py --ad-path local_ad_tangent_sparse_lu`）：

```
rms_residual            : 1.00376652023337e-11（与记录逐位一致）
median_wall_ms          : designated 17.293 / ref_ad_jvp 205.775 / fd_jvp 52.73 / analytic 24.704
记录值                  : 17.339 / 204.243 / 52.144 / 24.580   （差 0.27% / 0.75% / 1.12% / 0.50%）
```

**「2× 墙钟」自洽性**：报告 §3.3 的墙钟表（17.339/204.243/52.144/24.580 ms）与 result.json 的 `median_wall_ms_*` 字段逐项一致；基线（result_baseline.json）ratio 3.9462 超 2.0 门（FAIL），新路径（result.json）0.3325 过门（PASS），判据未改（同 criteria SHA-256）。结论「新路径达 0.33×、低于 2× 门」与证据自洽。

### A5（PR #49，Wigley III）

**复跑**（`run_case.py`，经兄弟仓只读检出）：

```
geometry_gate_max_rel_error        : 1.3877787807814457e-16（与 result.json 逐位一致）
kochin_vs_reference_max_rel_error  : 3.673183178383015e-04（逐位一致）
panels_finest_vs_reference_max_rel_error : 1.7214349510528675e-04（逐位一致）
panels_800_vs_reference_max_rel_error    : 3.621782782219364e-03（逐位一致）
reference_quadrature_gci            : 8.545075722390879e-06（逐位一致）
```

**「与兄弟仓逐指标一致」**：reference_artifact.json 的 reconciliation 记录 `compared_metrics=19`、`max_abs_metric_diff=0.0`、19 项 per_metric_abs_diff 全为 0.0；兄弟仓已提交工件（`git show origin/main:.../results.json`）的物理指标与之一致（wall_seconds 92.45 s 为机器/负载差异，属 timing 指标，报告已注明）。

**墙钟**：报告 46.6 s；result.json 记录 `sibling_wall_seconds=45.4987`；本复核复跑 45.98 s（兄弟命令）/ 48.16 s（整条命令）。三者同量级（差 ~2–5%），与报告「同量级、机器速度差」声明一致。

### A6（PR #50，stencil2d5pt）

**CPU 复跑**（`stencil2d5pt_torch.py --backend cpu`）：

```
max_rel_error : 1.7365028984972497e-05（与 cpu.result.json 逐位一致）
l2_rel_error  : 2.446278425317782e-05（逐位一致）
conservation_drift : 3.4935403335644033e-19（逐位一致）
```

**GPU 一次作业复跑**（--backend auto，实际 cuda）：

```
max_rel_error : 1.736503e-05（与 gpu.result.json 1.7365028984972497e-05 同，显示位一致）
sweep_seconds : 0.034860（记录 0.031845，同量级）
```

**双记录逐位相同**：cpu.result.json 与 gpu.result.json 的 max_rel_error 均为 `1.7365028984972497e-05`（逐位相同）。

**墙钟比**：0.1584993712604046 / 0.03184533098828979 = 4.977（≈4.98×）。

**环境字段**：两份记录的 environment 均含 device_type / device_model / device_count / device_memory_mb / device_probe / precision_mode；时间戳自洽（CPU 12:37、GPU 12:41，同日，CPU 先于 GPU）。

## ④ 发现与最小修改建议

**无阻塞性缺陷。** 全部 6 条主张独立复算一致。以下为**非阻塞注意点**（不改被复核文件，仅记录）：

1. **W1-AG-08 报告墙钟数字与记录值差 ~2%**：报告写「墙钟 46.6 s」，result.json 记录 `sibling_wall_seconds=45.4987`。墙钟是运行相关量（本复核复跑 45.98–48.16 s），报告已声明「同量级、机器速度差」，不构成主张不成立；若后续修订可考虑直接引用记录值以消除读数差。
2. **W1-AG-01 的 KVLCC2 旧阈值**：旧阈值 0.00472 的 tolerance_pct 已是 15（15.12% 裕量），新阈值 0.004715 为严格 15%；旧判据是范围型（`Ct_range`）而非相对误差型。该 PR 的「收严」对 KVLCC2 是边际收紧（0.00472→0.004715），对 SUBOFF/DTMB 是实质收紧（27%/32%→15%）。报告未逐案区分收紧幅度，建议后续文档注明。
3. **W1-AG-05 的墙钟对比是跨机器**：报告明确说明基线（README 5.257）与本次（3.946）在不同运行时/硬件上测得，绝对墙钟不可跨环境比较；本复核确认该声明与证据一致（同作业内 A/B 才可比，见注意点）。

## ⑤ 未核项与注意点

1. **未核项**：无。六条主张全部独立复算（A6 的 GPU 记录已用一次作业复跑）。
2. **注意点**：
   - 本复核的 GPU 复跑只核了 max_rel_error 与墙钟量级；GPU 的 throughput/step_seconds 因机器负载不同未逐位复现（报告已声明为运行相关量）。
   - 兄弟仓（TensorBEM）只读核对：Wigley III 的「一致」主张以 reference_artifact.json 的 19 指标 reconciliation（max_abs_diff=0.0）为据，并已用 `git show origin/main` 核对兄弟仓工件存在且物理指标一致。
   - 本复核不修改任何被复核文件；发现的问题仅记录于本文件，由协调官另开修复单。
   - 站点信息：本文件与 review_w1_tb1.json 已通过站点门严格扫描（输出 []）。

## ⑥ 结论

**6 PASS / 0 FIX / 0 FAIL / 0 UNVERIFIABLE。**

四个 wave-1 案例类 PR（#46/#47/#49/#50）的全部六条主张经异模型独立复算均成立：
- 阻力三案例的 15% 相对误差判据（阈值=Ct_exp×1.15）与 Michell Cw 计算路径正确，三案 honest-FAIL 记录与复跑逐位一致；
- adnum_wave1 的 pre-registered 判据（rms<1e-8、ratio≤2.0）与结果一一对应，新 AD 路径 0.33× 过 2× 门、基线 3.95× 超门，结论自洽；
- Wigley III 的 Kochin/面板/几何门五指标与 result.json 逐位一致，「与兄弟仓 19 指标一致（max_abs_diff=0.0）」成立；
- stencil2d5pt 双记录的 max_rel_error 逐位相同（1.7365028984972497e-05），CPU 与 GPU 均复现，墙钟比 4.98× 成立。

唯一非阻塞注意点：W1-AG-08 报告墙钟（46.6 s）与记录值（45.5 s）差 ~2%，属运行相关量，不改变任何判定。
