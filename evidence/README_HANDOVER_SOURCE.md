# P2 研究交接主文件 | 2026-12-15

## 1. 研究定位与已确认决定
马来亚大学 AI 硕士研究；Windows / PyCharm / Python 3.14（此前记录 3.14.4，实际版本需核对）。确定性、静态、单配送中心、同质车队 CVRPTW；不需要训练/验证/测试门店划分。Solomon 用于 RQ2 算法比较，PJ 用于 RQ1 建模与 RQ3 应用比较。传统基线仅是模拟规则，不代表公司实际路线。燃油及 CO2 是派生评价指标，不是额外优化目标。

最新讨论确认的简洁英文表述（不是原 P1 逐字文本）：
- RQ1: How can selected 7-Eleven replenishment in Petaling Jaya be formulated as a deterministic Capacitated Vehicle Routing Problem with Time Windows (CVRPTW)?
- RQ2: Under the same conditions, how do SA, enhanced TSA, GA, and OR-Tools differ in solution quality, feasibility, computational performance, and robustness?
- RQ3: How much can optimized routes improve distance, duration, utilization, fuel cost, and CO₂ emissions compared with the baseline?
- RO1: To formulate a deterministic CVRPTW model for the Petaling Jaya case.
- RO2: To implement and standardize SA, enhanced TSA, GA, and OR-Tools under consistent feasibility rules and computation budgets.
- RO3: To build a semi-synthetic Petaling Jaya case and quantify improvements over a cluster-first operational baseline.
原 P1 Updated Symbols 文档写三种算法及 30/50/80 门店计划；P2 已扩充 TSA，现有30家，建议10/20/30嵌套规模，尚非最终批准实验设计。正式论文需同步修改摘要、RQ/RO（尤其原 RQ3/RO3 中的算法列表）、方法和范围。

## 2. 算法与 Solomon 进度
最终代码为 02_Code 中 Core4-Clean，SA=旧 SA-Ref（不是早期 SA），TSA=旧 TSA-VE-AT（vehicle elimination + adaptive temperature，无 multi-restart），属于自定义 thermodynamic-inspired adaptation，不是原始 TSA 的忠实复现。GA 和 OR-Tools 保持原实现；OR-Tools GLS 是启发式而非精确求解。早期七种退火原型、消融和确认实验保留在历史目录，不能混入正式 Core4 结果。
已读取 comparison_detailed(10).csv：6个100客户实例 C101/C102/R101/R102/RC101/RC102 ×4算法×10次=240条，60秒预算，种子101–110；240条均报告 feasible=True 和 route_verified=True。没有原始路线，不能在本次交接独立复验路线。OR-Tools fixed_config 重复不是独立随机试验。平均车辆 GA 14.4333、TSA 14.6333、OR-Tools 14.6667、SA 15.5；TSA相对SA减少5.59%。详细汇总已重新从CSV计算。
最佳车辆/距离（按车辆优先）：
| Instance | SA | TSA | GA | OR-Tools |
|---|---|---|---|---|
| C101 | 10/828.94 | 10/828.94 | 10/828.94 | 10/828.94 |
| C102 | 10/946.22 | 10/828.94 | 10/859.84 | 10/828.94 |
| R101 | 19/1673.38 | 19/1672.46 | 19/1710.00 | 19/1653.53 |
| R102 | 18/1495.73 | 18/1480.80 | 18/1534.52 | 18/1478.63 |
| RC101 | 17/1713.60 | 16/1686.68 | 15/1760.95 | 16/1669.37 |
| RC102 | 15/1508.71 | 13/1574.65 | 13/1637.99 | 15/1509.89 |
BKS 来源待统一：SINTEF https://www.sintef.no/projectweb/top/vrptw/100-customers/ 与 https://vrp.dorronsoro.es/Problem_Instances/solomon100.html 。历史讨论 BKS 车辆数 10,10,19,17,14,12；距离 828.94,828.94,1645.79,1486.12,1696.94,1554.75；旧审计 R101 为1650.80、RC101为1696.95。不要混用来源；正式引用前复核同一版本及精度。BKS不是已证明全局最优。旧 P2_BKS_audit_report 仅早期三算法45次，不是最终结果。
PyCharm module: src.cvrptw.experiments.run_core_comparison；working directory 为解压项目根目录；parameters: --instances data/solomon/C101.txt data/solomon/C102.txt data/solomon/R101.txt data/solomon/R102.txt data/solomon/RC101.txt data/solomon/RC102.txt --seeds 101 102 103 104 105 106 107 108 109 110 --time-limit 60 --output-dir results/core4_formal_60s_10seeds 。需要路线审计时加 --save-routes。先执行 python -m unittest discover -s tests -v 。不在 PyCharm module parameters 中加 python -m。

## 3. PJ 数据状态
最终 Depot：7-Eleven omega，3FG9+Q9, Taman Perindustrian Bukit Raja, 41050 Klang, Selangor, Malaysia；货车入口 WGS84 (3.077438,101.468491)，研究者提供；https://maps.app.goo.gl/TTTNxn9dg6HvUdGo7 。不再使用 MCL 或 U10 CDC。30家门店加Depot共31节点；CSV中30家标记 Confirmed（依据既有核查记录，并非本次重新访问官网），7个 Verified 坐标、23个 Approximate。仓库实际服务关系和营业状态未独立证实；道路吸附未完成。官网 https://www.7eleven.com.my/store-locator/ 。矩阵、真实运营数据尚未取得；需求、时间窗、容量、服务时间均待制定。禁止把半合成参数说成真实公司记录。

## 4. 后续执行顺序（未完成）
1. 审核31节点唯一性、坐标和车辆入口；固定 node_id 到整数索引映射，Depot=0。
2. OSRM Table API https://project-osrm.org/docs/v5.24.0/api/#table-service ：经度,纬度顺序，annotations=distance,duration。保存31×31有向矩阵（米、秒）、原始响应、查询日期、引擎/profile、吸附坐标及偏移；检查对角线0、非负有限、不可达/null、方向差异、抽样路线。不可用直线距离替代；car profile 非货车专用，不含实时拥堵，需披露。统一转换 km/min 或 m/s，所有算法一致；不得对称化。
3. 制定可复现半合成参数：需求单位（箱/托盘等择一）、同质容量、车队上限、营业/配送时间窗、服务时间、班次；记录来源、假设、随机种子；检查单店可行性及整体可行性。尚未确定任何数值。
4. 审核 Core4 对非对称、距离时间分离矩阵的支持，尤其 2-opt/reversal 增量、OR-Tools 整数缩放、容量与时间窗检查；补单元测试。保持 Solomon 回归结果；不要直接假设现有实现已适配 PJ。
5. 实现固定 cluster-first route-second baseline：按地理分组，按最近可行邻居排序，检查容量/时间窗/回仓，必要时开新车；明确聚类、排序、平局规则、不可行处理。基线不应故意劣化；所有算法相同输入、车队上限及验证器。
6. 先跑 PJ-30 正常场景 smoke test，再固定正式方案。可选 PJ-10/20/30 嵌套规模及 normal/high demand/tight windows/limited capacity 四场景；若采用3×4×4×10=480优化运行+12确定性基线，60秒预算约8小时；OR-Tools重复不作独立样本。场景设计尚待确认；建议优先主案例，再扩展。
7. 输出逐次结果、路线JSON、验证日志、manifest（版本、硬件、种子、参数、矩阵hash、实际运行时间）；按指标比较四算法与基线，报告均值/SD、最佳解、可行率、运行时间及限制。最后撰写 P2 论文、图表、PPT。

## 5. 公式与来源登记
以下详见 FORMULAS.md。P1 原文支持距离派生燃油/CO2及平均容量利用率；具体系数尚未固定。新增公式为建议统一计算定义，不冒称原文逐字公式。

## 6. 迁移时的限制
本包包含当前可见的关键原始文件和重算汇总，不包含未上传的本地完整项目、运行日志、正式路线JSON、最新 AI-7eleven.zip 或未生成的道路矩阵。历史实验文件仅用于追溯；当前未重新执行算法、未联网复核燃油系数及BKS。先核查用户本地最新项目是否比 Core4 更新。
