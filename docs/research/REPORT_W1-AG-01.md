# W1-AG-01：阻力三案例验收阈值收严至 15% 相对误差（Cw 由几何与航速计算）

状态：交付完成。阈值已收紧为相对误差 ≤15%，Cw 由几何与航速按 Michell 薄船理论计算并写入出处；三案复跑结果 **0 PASS / 3 honest-FAIL**，阈值与提交均保留未回退。

## ① 案例介绍

三个船体阻力基准案例（SUBOFF 裸艇体、DTMB 5415 水面战斗舰、KVLCC2 超大型油轮）共用同一 workload `benchmarks/workloads/resistance_ittc78.py`，实现 ITTC-1978 性能预报：

- Cf = 0.075 / (log10(Re) - 2)^2（ITTC-1957 摩擦线），Re = V·L/ν
- Ct = (1+k)·Cf + Cw + Ca

水属性为淡水 15 °C：ν = 1.139e-6 m²/s，ρ = 998.2 kg/m³，g = 9.80665 m/s²。三案例的几何、航速、实算 Fr、实验锚点与出处（数字由 spec 读取）：

| 案例 | L/B/T/Cb/S/V | 实算 Fr | 锚点 Fr | (1+k) | Ct_exp（出处） |
|---|---|---|---|---|---|
| SUBOFF bare hull | 4.356/0.508/0.254/0.556/4.576/1.314 | 0.2010 | 0.2 | 1.05 | 0.00315（Huang, T.T. et al., DARPA SUBOFF Model Configurations, DTRC-92/001, 1992） |
| DTMB 5415 | 5.72/0.756/0.244/0.5/4.92/2.196 | 0.2932 | 0.28 | 1.2 | 0.0038（Olivieri, A. et al., Towing Tank Tests of the DTMB 5415 Model, INSEAN Report, 2001） |
| KVLCC2 | 7.2786/1.2131/0.3206/0.8098/9.438/1.179 | 0.1395 | 0.142 | 1.25 | 0.0041（SIMMAN 2008 Workshop on Verification and Validation of Ship Manoeuvring Simulation Methods, MOERI） |

三个案例的差异：SUBOFF 为全浸没艇体（无自由面兴波，物理上 Cw ≈ 0）；DTMB 5415 为带艉板的快速排水船型，实算 Fr = 0.2932（略高于锚点 Fr = 0.28，+4.72%）；KVLCC2 为肥大型低 Fr 船型。

## ② 怎么做的

### (a) 把 Cw 从命令行常量改为可追溯计算

在 `benchmarks/workloads/resistance_ittc78.py` 新增 `wave_resistance_coefficient(L, B, T, Cb, V, S, g=9.80665, rho=998.2, nx=400, ntheta=320)`，用 Michell 薄船理论（Michell 1898；Newman, Marine Hydrodynamics 1977, ch.6；Tuck 1989）计算兴波阻力系数：

- 兴波阻力 Rw = (4 ρ g² / (π V²)) ∫₀^(π/2) |A(θ)|² sec³θ dθ，其中 A(θ) = ∬ y_x e^(k z) e^(i k₀ x secθ) dz dx，k₀ = g/V²，k = k₀ sec²θ，Cw = Rw / (0.5 ρ V² S)。
- 船型假设（仅给 L/B/T/Cb/S 时必须假设水线形状）：直壁棱柱体水线 y(x) = (B/2) f(2x/L)，f(ξ) = 1（|ξ| ≤ a），否则 ((1-|ξ|)/(1-a))^m。取二次收尾 m = 2（首尾水线斜率为零）、平行中体 a = (3Cb - 1)/2（Cb ≥ 1/3），使 Cb = a + (1-a)/(m+1) 恒成立；Cb < 1/3 时 a = 0、m = 1/Cb - 1。
- 数值：m = 2 时半宽斜率 Fourier 变换用闭式（c = β(1-a)，Im = -4[cos(βa)/c + (sin(βa) - sin β)/c²]），其他 m 用锥度变量上的 Simpson；θ 积分经 u = tanθ、v = u/(1+u) 变换消去 θ→π/2 端点奇性。默认 nx=400、ntheta=320，三案例加密到 nx=1600、ntheta=640 的相对变化 < 1.3e-4。
- docstring 写明公式、出处、适用与局限（深水、理想流体、薄船线性理论；B/L 远小于 1 为宜（约 ≤0.15）；驼峰区与肥大型船体高估；表面水线模型不适用于全浸没艇体）。
- 命令行：`--Cw` 改为可选覆盖（兼容旧调用与敏感性研究），缺省走计算；三个 spec 的 `workload.command` 已删除 `--Cw` 常量，并在 `workload.configuration.Cw_method` 记录来源。
- 未调任何经验常数 / form factor / Ca 去凑误差。

### (b) 收紧验收判据为相对误差 ≤ 15%

验收评估器只支持数值比较器（≤、<、≥、>），因此相对误差 ≤ 0.15 写成等价的单边阈值 `Ct ≤ Ct_exp × (1 + 0.15)`，并与 `acceptance.reference.tolerance_pct = 15` 一致（(threshold − Ct_exp)/Ct_exp 恰为 0.15）：

- suboff：threshold 0.0036225（= 3.15e-3 × 1.15）
- dtmb5415：threshold 0.00437（= 3.80e-3 × 1.15）
- kvlcc2：threshold 0.004715（= 4.10e-3 × 1.15）

三条 rationale 均写明「15% 为平台精度标准，由参考值正向设定，不是由当前实测 Ct 反推」；criterion_id 记为 `Ct_rel_error_15pct`；`reference` 增加 `tolerance_rule` 字段。

### (c) 复跑与逐案判定

`benchmarks/cases/repro.sh` 增加逐案判定：读出 runner 结果里的 Ct、Fn 与 spec 的 Ct_exp/tolerance_pct，打印相对误差与 PASS / honest-FAIL，并写出 `benchmarks/cases/<case>/verdict.json`。复跑命令：`bash benchmarks/cases/repro.sh`。

### (d) 单元测试

新增 `tests/test_wave_resistance_michell.py`（12 项）：水线族 Cb 守恒、非法 Cb 拒绝、Fourier 闭式与数值积分对照（rel < 1e-6）、Cw 正值与量级、Froude 缩放不变性、低 Fr 衰减与随航速增长（非恒定）、积分收敛（< 1e-3）、非法输入、CLI 缺省走计算且 `--Cw` 覆盖仍生效、三案阈值与 reference 容差一致性、spec 命令不含 `--Cw`、verdict.json 与 spec 判据一致。

运行：`python3 -m pytest tests/test_wave_resistance_michell.py -q` → 12 passed。与 `tests/test_audit_bench10_verification.py`、`tests/test_pinned_criteria_fail_closed.py` 合跑为 24 passed。整仓 `pytest tests -q` 在计算节点上因缺 `jsonschema` 无法收集（11 个 collection error），属环境缺包，非本改动引入。

## ③ 计算结果

### 表 1：逐案判定（来源：`benchmarks/cases/<case>/verdict.json`）

| 案例 | Ct_exp | Ct_got | 相对误差 | 判据阈值 (Ct ≤) | 判定 |
|---|---|---|---|---|---|
| SUBOFF bare hull | 3.15000e-03 | 5.266372e-03 | +67.19% | 0.0036225 | honest-FAIL |
| DTMB 5415 | 3.80000e-03 | 6.151509e-03 | +61.88% | 0.00437 | honest-FAIL |
| KVLCC2 | 4.10000e-03 | 1.360266e-02 | +231.77% | 0.004715 | honest-FAIL |

生成命令（零手抄，直接读 verdict.json）：

```python
import json
for c in ["suboff", "dtmb5415", "kvlcc2"]:
    v = json.load(open(f"benchmarks/cases/{c}/verdict.json"))
    print(c, v["ct_exp"], v["ct_got"], f"{v['rel_error']*100:+.2f}%", v["ct_threshold"], v["verdict"])
```

### 表 2：误差分解（来源：spec 参数 + workload 函数实算）

| 案例 | (1+k)·Cf | Cw（计算） | Ca | Ct = (1+k)Cf+Cw+Ca | 阈值 | Cw=0 时 Ct | Cw=0 时相对误差 |
|---|---|---|---|---|---|---|---|
| SUBOFF bare hull | 3.563203e-03 | 1.303168e-03 | 0.0004 | 5.266372e-03 | 0.0036225 | 3.963203e-03 | +25.82% |
| DTMB 5415 | 3.539565e-03 | 2.211944e-03 | 0.0004 | 6.151509e-03 | 0.00437 | 3.939565e-03 | +3.67% |
| KVLCC2 | 3.941477e-03 | 9.261187e-03 | 0.0004 | 1.360266e-02 | 0.004715 | 4.341477e-03 | +5.89% |

说明：`Cw=0 时相对误差` 一列是同一 workload 以 `--Cw 0` 覆盖后的等价计算，用于分离兴波项与摩擦/余项，判断 honest-FAIL 是否只由 Cw 模型造成。

### 表 3：收紧前基线的独立复跑（核对复核记录值）

用收紧前的常量 Cw（0 / 0.00080 / 0.00020，其余参数不变，经 `--Cw` 覆盖复现）复跑，与复核记录值对照：

| 案例 | 复跑 Ct | 记录值 Ct | 差值 | 相对误差 |
|---|---|---|---|---|
| SUBOFF | 3.963203186e-03 | 3.963203190e-03 | 4.0e-12 | +25.82% |
| DTMB 5415 | 4.739565035e-03 | 4.739565030e-03 | 4.9e-12 | +24.73% |
| KVLCC2 | 4.541477114e-03 | 4.541477110e-03 | 4.1e-12 | +10.77% |

复跑与记录值一致（差 < 5e-12，仅有效数字截断），说明收紧前后的差异完全来自 Cw 计算路径与阈值，不来自参数或代码版本变化。

## ④ 结果图

本单判据全部为 0 维标量（Ct 及其相对误差），无场量云图；已生成两联对比图（左：Ct 实验参考与计算值柱状对照；右：相对误差与 15% 门槛线，附数值标注），内嵌于平台报告的 figures 字段。仓库不提交二进制图片。生成代码（matplotlib，读 verdict.json，零手抄）：

```python
import json, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
cs = ["suboff", "dtmb5415", "kvlcc2"]
v = [json.load(open(f"benchmarks/cases/{c}/verdict.json")) for c in cs]
fig, ax = plt.subplots(1, 2, figsize=(10, 4.2))
ax[0].bar([i - 0.18 for i in range(3)], [x["ct_exp"] * 1e3 for x in v], 0.36, label="Ct_exp")
ax[0].bar([i + 0.18 for i in range(3)], [x["ct_got"] * 1e3 for x in v], 0.36, label="Ct computed")
ax[1].bar(range(3), [x["rel_error"] * 100 for x in v])
ax[1].axhline(15, ls="--")
for a in (ax[0], ax[1]):
    a.set_xticks(range(3), cs)
fig.tight_layout()
```

## ⑤ 注意点

1. **Cw 模型是当前误差的主导项**：Michell 薄船理论在驼峰区（Fr≈0.3–0.4）与肥大型船体上会显著高估，且只给 L/B/T/Cb/S 时水线形状只能假设（本实现用「平行中体 + 二次收尾」水线族，无任何拟合常数）。该局限在 docstring 与本报告同时声明，不粉饰。
2. **SUBOFF 是全浸没艇体**：表面水线薄船模型对浸没体不适用，计算出的 Cw 只能视为上界；但表 2 显示即使 Cw = 0，仅 (1+k)Cf + Ca 就给出 +25.82%（> 15%），因此 suboff 的 honest-FAIL 不依赖 Cw 模型选择。
3. **KVLCC2 的参数自洽性问题**：(1+k)Cf + Ca = 4.341477e-03 已高于 Ct_exp = 4.10e-3（即使 Cw = 0 也超标），因此任何非负的物理 Cw 都会让该案超过 15%；这属于既有 form factor / 相关补贴参数与锚点的矛盾，非本次阈值收紧造成。
4. **DTMB 5415 的航速/锚点 Fr 偏移**：V = 2.196 m/s 对应实算 Fr = 0.2932，锚点为 Fr = 0.28（+4.72%），Fn_check 仍为 ≤0.31；误差中有速度点偏移的成分。
5. **判据写法**：验收评估器只支持数值比较器，所以「相对误差 ≤ 0.15」以 `Ct ≤ Ct_exp × 1.15` 表达，与 `reference.tolerance_pct = 15` 严格等价，已由单元测试锁定。
6. **repro.sh 会写仓库根目录的 `metrics.json`**（runner 以仓库根为 cwd，缺省输出名即 metrics.json），这是既有行为；本次复跑后已恢复该文件，不纳入改动。
7. **未做**：未修改 runner；未改其它案例；未改 docs/research 下既有文件；未调 form factor / Ca / Cw 常数；未放宽阈值；未使用远端算力。

## ⑥ 误差判定

逐案误差（Ct 相对实验参考值，来源 verdict.json）：

- SUBOFF bare hull：+67.19%（5.266372e-03 vs 3.15000e-03）
- DTMB 5415：+61.88%（6.151509e-03 vs 3.80000e-03）
- KVLCC2：+231.77%（1.360266e-02 vs 4.10000e-03）

**是否 <3%：否。三案均远大于 3%（也全部超过 15% 的验收阈值）。** 按议程的判决规则，三案均记为 honest-FAIL：阈值已收紧并保留，未回退，也未通过调参凑数。收紧前基线复跑（常量 Cw）精确复现 +25.82% / +24.73% / +10.77%，与复核记录一致。
