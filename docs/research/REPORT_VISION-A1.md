# REPORT — VISION-A1：Tensor 系列愿景、基准差距地图与 2026-12 科研议程

任务 m35735（重派单）；日期 2026-12-28；仓 TensorBench；分支 agent/m35735。
只新增 `docs/research/` 下 4 个文件，未改任何既有文件与代码。

## 1. 做了什么

1. 读了本仓核心文档（README、`docs/BENCHMARK_SPEC.md`、`docs/EVALUATION_LOOP.md`、
   `docs/EXTERNAL_ANCHORS.md`、`docs/FOUR_PRODUCT_ACCEPTANCE_MATRIX.md`、
   `docs/SCENARIO_ACCEPTANCE_FRAMEWORK.md`、`docs/AGENTBENCH.md`）与基准资产
   （`benchmarks/cases/{suboff,dtmb5415,kvlcc2}/spec.json`、`benchmarks/workloads/resistance_ittc78.py`、
   `benchmarks/reference/{stencil2d5pt,adnum_wave1}`、`leaderboard/`、`metrics.json`、`products/STATUS.json`、
   `agentbench/`、`docs/m15124_kpi_bench10.md`）。
2. 本机实跑了三个阻力案例（输出到 `/tmp`，未写入工作树），取得可复算的基线数字；
   机制见 `VISION_2026-12.md` §0 命令表。
3. 对 9 个兄弟求解器仓（TensorLBM/FEM/FVM/DG/BEM/SPH/DEM/FDM/CAD）做了只读盘点：tests/docs/benchmarks
   目录条目数、CI 工作流数，以及设备后端/可微/并行/AMR 关键词的源码命中数（仅存在性指标）。
4. 产出四件交付物：
   - `docs/research/VISION_2026-12.md`：愿景重述与批判（§1）、基准现状盘点（§2）、
     六维差距地图 1–5 打分（§3）、验准原则与流程（§4）、议程摘要（§5）、未核实项（§6）。
   - `docs/research/agenda_2026-12.json`：11 条可证伪假设，按预期价值/成本排序，
     字段齐全（含 `benchmark_anchor`、`baseline`、`cost_estimate`、`deliverable`、
     `acceptance`、`prerequisites`）。
   - `docs/research/check_agenda_2026-12.py`：自检脚本（JSON 可解析、字段齐全、
     case_id 存在性、id 唯一、rank 连续 1..N、8≤N≤12、type 与 case 存在性一致）。
   - 本报告。

## 2. 关键发现（全部带出处，详见 VISION）

- 「验准枢纽」与求解器族**尚未接上**：`benchmarks/cases/` 只有 3 个案例（suboff / dtmb5415 / kvlcc2），
  全部走同一个 ITTC-78 经验公式工作负载；9 个求解器在 TensorBench **零案例**
  （`ls benchmarks/cases`；`docs/m15124_kpi_bench10.md` §③ 的 13 条锚点全部 pending）。
- **容差自证**：三案例的 spec 阈值按实验值放宽到 +27% / +32% / +15%（各 `spec.json#acceptance`），
  实跑相对误差 25.82% / 24.73% / 10.77%；对照 15% 平台精度标准，前两个属名义通过、实质未达标。
- **Cw 是命令行常量**：`benchmarks/workloads/resistance_ittc78.py` 里 `Ct = form_factor*Cf + Cw + Ca`，
  Cw 与 form_factor 由 `spec.json#workload.command` 传入，结果由输入完全决定。
- **可移植与规模化无测量机制**：`docs/BENCHMARK_SPEC.md` §5 要求 GPU 型号/数量/显存与精度模式，
  但 `grep gpu tensorbench/*.py` 全模块 0 命中，`tensorbench/runner.py:352` 只记 `cpu_cores`；
  `benchmarks/` 下无任何 scaling 工作负载。
- **agent 面有协议无实测**：`leaderboard/README.md` 自述 2026-12-20 两个榜单文件是合成冒烟夹具。
- 「CODED 前缀落库门」与「parked」在本仓 0 命中 → 记为未核实，不作结论依据。

## 3. 覆盖与未覆盖

覆盖：本仓全部文档与基准资产；9 个兄弟求解器仓的目录/关键词级盘点；3 个阻力案例实跑；
285 例测试实跑（280 passed / 5 skipped / 12.90 s）；11 条议程的自检。

未覆盖（如实列出）：
- 平台数据库未直连；台账数字转引自 `docs/m15124_kpi_bench10.md` §③。
- 兄弟仓 GPU/多节点/AMR 未做运行时验证（只有源码/文档计数）。
- `adnum_wave1` 与 TensorBEM Wigley 的数字未复跑（前者需 480 次求解，超出 2 分钟预算）。
- TensorPhysics/TensorShip/TensorIce/TensorData/TensorKnowledge/TensorAI4S 未展开。
- 议程 `cost_estimate` 为量级估计，未做实测机时标定。

## 4. 自检输出

命令：`python3 docs/research/check_agenda_2026-12.py`

```text
agenda=docs/research/agenda_2026-12.json items=11 dev=1 add_case=10
known cases under benchmarks/cases/: ['dtmb5415', 'kvlcc2', 'suboff', 'tensorbench.resistance.dtmb5415', 'tensorbench.resistance.kvlcc2', 'tensorbench.resistance.suboff']
  [1] AG-01-RESISTANCE-HONEST-TOL dev TensorBench anchor=suboff metric=Ct tol=0.15
  [2] AG-02-BEM-ADDED-MASS-CANON add_case TensorBEM anchor=tensorbench.bem.cylinder_added_mass metric=added_mass_per_unit_span tol=0.01
  [3] AG-03-FEM-WINKLER-HETENYI add_case TensorFEM anchor=tensorbench.fem.winkler_hetenyi_plate metric=plate_deflection_rel_error_vs_hetenyi tol=0.05
  [4] AG-04-LBM-SPHERE-DRAG add_case TensorLBM anchor=tensorbench.lbm.sphere_drag metric=sphere_drag_coefficient tol=0.08
  [5] AG-05-ADNUM-PROMOTE add_case TensorBench anchor=tensorbench.reference.adnum_wave1 metric=time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp tol=1.0
  [6] AG-06-DEM-DIRECT-SHEAR add_case TensorDEM anchor=tensorbench.dem.direct_shear_mu metric=shear_strength_friction_coefficient_mu tol=0.1
  [7] AG-07-FVM-VOF-TWOPHASE add_case TensorFVM anchor=tensorbench.fvm.vof_twophase_hysing metric=terminal_rise_velocity tol=0.1
  [8] AG-08-BEM-WIGLEY-MICHELL add_case TensorBEM anchor=tensorbench.bem.wigley3_wave_resistance metric=wave_resistance_coefficient_Cw tol=0.05
  [9] AG-09-DEVICE-ENV-CAPTURE add_case TensorBench anchor=tensorbench.reference.stencil2d5pt.device_portable metric=max_rel_error_vs_analytic tol=0.003
  [10] AG-10-LBM-SCALING-AMR add_case TensorLBM anchor=tensorbench.lbm.weak_scaling_amr metric=weak_scaling_efficiency tol=0.2
  [11] AG-11-AGENTBENCH-FIRST-RUN add_case TensorBench anchor=tensorbench.agentbench.t1_poisson_mms metric=observed_convergence_order tol=0.1
PASS
```

`--json` 摘要：`items=11, dev=1, add_case=10, errors=[], warnings=[], status="PASS"`。

## 5. 站点扫描输出

对三个既有新增文件（本报告在写完后再扫一遍、结果同样为 `[]`）：

```text
docs/research/VISION_2026-12.md -> []
docs/research/agenda_2026-12.json -> []
docs/research/check_agenda_2026-12.py -> []
docs/research/REPORT_VISION-A1.md -> []
```

新增文本只使用硬件泛称（如「a 608-core Armv9 CPU node with 16 NUMA domains」），
无站点名、节点名、调度器/作业命令名、模块名、厂商库名、IP 或主机名。

## 6. 下一步建议

1. 按 rank 直接转开发单：AG-01（最便宜、唯一能让现有案例通过口径变诚实的条目）→
   AG-02/AG-03（解析参考可得、成本低）→ AG-05（唯一触碰可微承诺）→ AG-09/AG-10（可移植与规模化）。
2. AG-01 若收紧到 15% 后 suboff/dtmb5415 失败，按 honest-FAIL 落盘并保留收紧提交，
   再派生「用几何推出的兴波/形状因子替代常量 Cw」的后续条目——这正是议程允许的
   「先补基准、再补方法」路径。
3. 建议协调方把 `docs/m15124_kpi_bench10.md` §③ 的 13 条 pending 锚点与
   `agenda_2026-12.json` 的 `benchmark_anchor.case_id` 做一次映射，避免同一锚点两处口径漂移。
4. 建议后续单在动代码前先跑一次 `check_agenda_2026-12.py`，把议程条目与工作树 case 目录
   的存在性对齐后再开工。
