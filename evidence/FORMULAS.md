# 公式登记 | Formula registry

## CVRPTW 与共同评价
节点0为Depot，i,j为节点，k为车辆，x_ijk为弧选择，y_k为车辆使用，q_i需求，Q同质容量，d_ij距离，t_ij行驶时间，s_i服务时间，[a_i,b_i]服务开始时间窗。
- 目标 min lex(V,D)，V=Σ_k y_k，D=Σ_k Σ_i Σ_j d_ij x_ijk。Core4 common_objective.py: F=M V+D，M=max(d_ij)*(n+K+1)+1；n客户数、K车队上限。保持单位一致，检查整数缩放后仍保证车辆优先。
- 每个客户恰好一次，车辆流守恒，非空路线从Depot出发并回Depot，消除子回路；每车 Σ q_i ≤ Q，V≤K。
- 路线时间递推：A_j=B_i+s_i+t_ij；B_j=max(A_j,a_j)；B_j≤b_j；等待 W_j=max(0,a_j−A_j)。回仓也需满足Depot时间窗。当前验证器固定出发 max(0,a_0)，按到达时间检查上限（在合法时间窗下等价于服务开始上限）；默认Depot服务应为0。若允许延迟发车或要求服务完成前截止，须统一修改全部算法与验证器。
- D_k=Σ路线弧 d_ij；D_total=Σ D_k。Solomon 欧氏距离 sqrt((x_i−x_j)^2+(y_i−y_j)^2)，时间等于距离，非真实公里。PJ道路距离和时间分别使用矩阵。
- T_k=return_time−departure_time；T_total=Σ T_k=行驶+等待+服务时间（Depot服务为0）；不是最大完工时间 max(T_k)，也不是计算runtime。另可报告纯行驶时间 Σ t_ij。
- U=100/V × Σ_k(load_k/Q)=100 Σ_i q_i/(VQ)，仅同质车辆、全部需求一次服务、V>0。异质车辆需另定义。Core4 metrics.py 返回0–1比例，报告乘100。
- 可行率=100×可行运行数/总运行数；独立验证通过率另报。均值=Σz/n；样本SD=sqrt(Σ(z−mean)^2/(n−1))，n>1；CV=100 SD/mean（mean非零）。同一实例内比较波动，不将不同规模混合解释为稳定性。运行时间为wall-clock秒。
- BKS车辆差=V−V_BKS；距离差%=100(D−D_BKS)/D_BKS，仅当V=V_BKS时作同等车队解质量比较；否则标NA。最佳解按(V,D)排序，不取独立最小距离与最小车辆拼接。四舍五入微小负差不代表突破BKS。
- 降低型指标改善率=100(B−O)/B，B为传统基线、O为优化结果，B>0；适用于距离、总时长、车辆、燃油、成本、CO2。提高型利用率相对改善=100(U_O−U_B)/U_B；百分点改善=U_O−U_B（U已为百分数）。负值如实保留，基线为0则NA；仅可行结果进行有效比较，失败率单独报告。
来源：Solomon (1987)；P1 Updated Symbols 第3章与评价表；Core4 common_objective.py, independent_validator.py, metrics.py。改善率、SD为标准数学定义/本研究操作定义。

## 燃油与CO2（PJ专用，建议公式，参数待核实）
D_km=D_m/1000。若耗油率 c 单位 L/100km：F_L=D_km*c/100。若燃油效率 e 单位 km/L：F_L=D_km/e（两者择一，c=100/e）。
燃油成本 C_MYR=F_L*p，p为MYR/L柴油价格。节油量=F_B−F_O；成本节省=C_B−C_O。
尾气 CO2 E_kg=F_L*EF，EF单位kg CO2/L；吨CO2=E_kg/1000。若使用IPCC能量法：EF_L=ρ*NCV*EF_energy；ρ kg/L，NCV MJ/kg，EF_energy kg CO2/MJ。若原始因子kg/TJ，先除1,000,000转kg/MJ。IPCC柴油默认74,100 kg CO2/TJ、43 TJ/Gg为可查候选值，需核对表格及密度来源后使用，不能当成已核实马来西亚车队参数。
示例（纯演示，不是正式参数）：D=100 km，c=20 L/100km，p=3 MYR/L，EF=2.68 kg CO2/L，则F=20 L，C=60 MYR，E=53.6 kg CO2。
固定c、p、EF时，距离、燃油、燃油成本、CO2的相对改善率完全相同，不是独立优化成果。模型不含载重变化、怠速、冷藏、拥堵、坡度、上游排放；只称估算尾气CO2，不称实测或CO2e。若将来增加怠速/载重模型，须有依据并做敏感性分析。

## 引用与参数待办
- Solomon, M. M. (1987). Algorithms for the vehicle routing and scheduling problems with time window constraints. Operations Research, 35(2), 254–265. https://doi.org/10.1287/opre.35.2.254
- Putri, K. A., Rachmawati, N. L., Lusiani, M., & Redi, A. A. N. P. (2021). Genetic algorithm with cluster-first route-second to solve the capacitated vehicle routing problem with time windows: A case study. Jurnal Teknik Industri, 23(1), 75–82. https://doi.org/10.9744/jti.23.1.75-82 （支持聚类优先方法背景，不是公司实际基线。）
- Asghari, M., & Mirzapour Al-e-hashem, S. M. J. (2021). Green vehicle routing problem: A state-of-the-art review. International Journal of Production Economics, 231, 107899. https://doi.org/10.1016/j.ijpe.2020.107899
- Utama, D. M., Safitri, W. O. N., & Garside, A. K. (2022). A modified camel algorithm for optimizing green vehicle routing problem with time windows. Jurnal Teknik Industri, 24(1), 23–36. https://doi.org/10.9744/jti.24.1.23-36 （上述两篇支持绿色路由背景，不证明本案例耗油率。）
- IPCC (2006). 2006 IPCC Guidelines for National Greenhouse Gas Inventories, Vol. 2 Energy, Ch. 3 Mobile Combustion, Table 3.2.1; Ch. 1 Table 1.2 (NCV). https://www.ipcc-nggip.iges.or.jp/public/2006gl/vol2.html （待联网核查；如采用其他官方因子，记录版本、燃料类别、边界与单位。）
- 柴油价格：马来西亚财政部 https://www.mof.gov.my/portal/en/news/press-release （待查正式实验参考周、半岛柴油适用价格及是否补贴；不得将示例价格当实价）。
- 耗油率：待选择适用车型与厂家/实测/文献来源，记录车型、工况、单位、年份；无真实数据则明确假设并敏感性分析。
- OSRM API 文档 https://project-osrm.org/docs/v5.24.0/api/ ；OR-Tools VRPTW https://developers.google.com/optimization/routing/vrptw 。
引用条目前四项来自已读P1参考文献；其余是后续查证入口，本次未联网核实。正式论文采用APA，记录具体页码/表号、访问日期及参数出处。
