# 版本记录

按本地归档重建提交，日期为整理时间。原始数据及运行环境留在本地。

## v1

跨页 Stride 与同页 Region 基线。默认连续探测造成自训练，旧分析脚本字段不兼容。历史版本仅供核对，旧 Makefile 的 clean 会删除 CSV。

## v2

改为单点探测，加入冷热校准、八源、空操作、跨页 replay 和基址轮换。固定基址 T4 s1 q0 三次低延迟率均值 11.56%（200 ticks），轮换归档缺样，不能据此确认硬件阈值。

## v3

引入等量基址的分块和打乱对照、镜像 Region 图案、逐任务校验和压缩存储。交叉编译和分析测试通过，仍需 Zen4 原生验证。缓存延迟无法单独判定预取器类型。

## v3 实测归档

Zen4 原生完成 check01（864 进程）与 sources01（32256 进程：八源 × T3/4/8/12 × s1/3 × q0–9，region/replay q0–63，四基址策略 × 3 轮 × 300 次）。标定 hot P95 50、cold P05 250，阈值 150 TSC ticks。none 1344 点全 slow；load T4 s1 q0 的 fast_rate 为 fixed 0.02、blocked 0.03、shuffled 0.74、rotate 1.00；t1/t2 在 stride 模式 640 点全 slow。剩余限制：同进程 300 次 trial 复用同一 stride，预取器表项从未被驱逐，测得的是稳态而非学习；blocked 与 shuffled 用同一组相对页仅顺序不同却差 0.03 对 0.74，基址策略与同页连击长度混淆；缺错误 stride 的阴性对照，fast 不能单独归因于 stride 预测；s=1 在 q4 断崖而 s=3 到 q9 未封顶，窗口未测完；t1/t2 需 objdump 与短距阳性对照复核后才能写入结论。归档仅含 summary.csv、windows.csv、calibration.csv，原始样本留本地。

## v4

V3 的 Load T4 s1 q0 shuffled 为 74%，汇总不能证明逐 trial 对应关系，也不能证明表项从未被驱逐。V4 记录切换、连击位置和首轮，加入固定块长与统一基址范围。加入非序列目标、乱序训练、同址操作、仅起始行和镜像配对分析。补充周期标定、样本校验、续跑与窗口扫描。V3 数据不覆盖。

验证包括 Linux x86-64 交叉编译、合成统计回归、Windows 临时适配层的采集分析、损坏恢复和边界测试。Linux 原生与 Zen4 实测待验证。模式差值只能支持行为相关性。

## v4 实测归档

Zen4 原生完成 check（3570 进程）、main（29610 进程：load/none、T3/4/8/12、s1/3、q0–15、三臂，region/replay q0–63，七种基址策略，3 轮 300 次）与 sources（50760 进程：八源同矩阵，fixed/shuffled/rotate）。标定 hot P95 75、cold P05 250，阈值 162.5 TSC ticks，60 个块中少数冷端漂到 225（阈值 150）。三组分别耗时 10.9、86.7、149.9 秒。

证据：T4 s1 load 按切换位置分解后，换页后首次访问全快（rotate/run1 299/299，shuffled 219/219，run5 59/59，blocked 3/3），同页连续仅 1.7–5.0%，fast_rate 与切换占比吻合（shuffled 75.4% 对 219/299 + 5.0%×80）。fixed 2.7%、blocked 10.8%、run15 9.0%，同页连续 2.3–2.5%。T3 全 0%；T8 同页连续升至 58–93%；T12 为 97–100%。contrasts 的 switch_minus_repeat 在 T4 均值 +91.3pp（最高 +100），T3/8/12 仅 0.3/3.5/0.9pp。t1/t2 全 0%，与 none 一致；store 各轮极差大，未定。replay 的 trained_minus_untrained 均值 +0.07pp、trained_minus_anchor −0.89pp，无图案选择性。删两样本后 --resume 只重跑缺失项并重新分析，配置或二进制不符则拒绝。

剩余限制：V3 的 rotate/run1 高值实为换页首次访问的采样偏差，T4 的 stride 相关只能由 T8 起的同页连续数据支持；切换效应本身无法区分 TLB、页迁移与预取未完成，三臂的 broken/off 也受切换位置影响，不能作为独立阴性对照；单进程 300 次仍复用同一 stride；sources 与 main 的 fixed T4 同页连续率分别 66.2% 与 2.3%，跨运行不稳，需重复；未测 SMT 负载。归档含 summary、windows、contrasts、transitions、drift、calibration，原始样本留本地。

## v5

V4 同页直接训练行与缓存驻留混杂，跨页缺少不触发对照，且训练与触发同源。V5 默认固定基址，增加原页清理后重测、跨页迁移、A/B 同位置配对、只训练、只触发及统一 Load 触发。修正 direct 空操作标注，增加角色与目标一致性检查。V4 中“从未驱逐”未被证实，66.2% 属于 sources 的 s=3 单轮，不能与 s=1 跨轮比较。

Linux x86-64 严格交叉编译通过。合成统计、Windows 临时适配层 423 个采样任务及续跑一致性通过。未在 Linux Zen4 实测，无法据此断言训练源或硬件实现。

## v5 实测归档

Zen4 原生完成 check（846 进程）、sources（3384：八源诊断，10 个偏移）、full（21528：八源、same/transfer、64 行、standard/load_trigger/no_trigger、A/B 两图案、3 轮 300 次）。标定 hot P95 75、cold P05 250，阈值 162.5 TSC ticks，44 个块中 1 块冷端 225（阈值 150）。三组耗时 3.0、11.0、68.2 秒。更正后，direct 仅指直接目标，T1/T2 的固定页单次直接对照均为 0%，none 在 load_trigger 条件下仍由 Load 触发，check 与 full 的 load 结果同向。

证据：同页（same）无图案选择性。pattern_pp 均值 load +0.5、w −0.1、store +0.3、nta −0.5、t0 +0.1、t1 与 t2 的 standard 臂全 0（t2 仅 load_trigger 为 +1.4），三轮不同向；同页训练后低延迟率 0.0–0.9%，低于只触发时的 1.8–7.9%，即训练反而压低响应。跨页（transfer）出现正差且三轮同向：load +8.3（4.3–11.5）、w +13.8（11.1–18.4）、store +5.5（0.1–9.2）、nta +4.6（3.1–6.3），t1/t2 的 standard 仍全 0。把触发换成普通 Load 后多数差异消失或抖动：load_trigger 均值 load +7.0、w +1.4、store +1.6、nta +0.4。逐偏移看，正差集中在 q1、q6、q7、q2，但高值随轮次在这些偏移间跳动，同一偏移三轮极差达 30–50pp（如 load q1 为 2.0、36.7、48.3）。

剩余限制：跨页差异来自同一页上两套固定访问顺序，未排除邻线、地址与历史顺序；same 无差异而 transfer 有差异，只能说明未观察到同页图案学习，不能据此断言存在跨页迁移的学习，也不能把某指令判为不能训练；t1/t2 的单次直接对照与 V4 冲突，原因未明；单进程 300 次复用同一图案，未测 SMT 负载。归档含 pattern_effects、pattern_lines、summary、calibration、drift，原始样本 112 MB 留本地。

## V6 复核

固定页 stride/direct 的 T1、T2 在 v4_sources 均为 100%，在 v5_sources 和 v5_full 均为 0%。阈值同为 162.5，延迟中位数的中位数从 50 变为 275 ticks。直接路径的指令及目标计算没有发现能解释差异的源码修改。更正 V5 记录中对 direct 和 none 的误读。新增 compare_direct.py 在同机交替重建复测，未修改 C 测量路径。

review.py 交叉核对逐偏移和汇总，新增统一 Load 触发下的空训练校正。v5_full 跨页 Load 净差 +7.11 pp（2/3 轮为正），W +1.48 pp（1/3 轮为正）。仅作描述。Windows 上 python test.py --analysis-only、python test_review.py、python review.py 和 py_compile 通过。三份历史归档共 216 组、1296 行偏移数据，版本交替流程用模拟输入验证。未运行 Linux 原生对照，未确认差异根因或硬件模块。

## v6 实测归档

问题：V5 记录把 T1/T2 的 direct 为 0% 当作源或版本差异，且同页臂缺少与 direct 控制的对齐。本次先查 direct 能否重复，再用同一套复核脚本复测八源 Region。

实测：make check 通过，python3 test_review.py 报 archive and simulated A/B tests passed。review.py 复算 v5_check、v5_sources、v5_full，216 组效应的 pattern_pp、over_anchor、over_silent 与归档一致，行数校验通过。compare_direct.py 从提交重建 V4、V5 并交替跑 12 个标定块和五源 direct 样本。v6_sources 为八源诊断，3384 进程，归档 summary.csv 中阈值为 125，未附对应标定文件。

证据一，direct 不可重复。重建后的 V4 与 V5 对 T1、T2 都给出 1.000（中位 50 ticks），V5 归档的 0.000 未复现。同一二进制、同一参数复跑：首次 0.000（中位 275），第二次 0.664 与 0.667（中位 50），手工重复三次均 1.000；load、store、t0、nta、w 每次都是 0.999–1.000，none 恒为 0.000。观察到低延迟率整轮翻转，缓存层级和根因未确认。

证据二，Region 的跨页正差方向可重复、幅度跨实验变化。归档阈值 125 下 transfer 标准臂 Load +3.59、W +5.80、Store +3.69、NTA +4.37、T0 +1.94，同页标准臂全部落在 ±0.7 pp 内。扣掉统一 Load 触发的空训练后，净差多为 ±3 pp：Load +6.78（2/3 轮正）、T0 +2.54（3/3）、T2 +1.87（3/3）、W −0.07、NTA −3.72。同页 Load 触发下 T1 出现 +8.37（3/3），而 V5 full 同格为 −1.24，属未复现的单次结果。

限制：T1/T2 的直接对照不稳定，标准臂零响应的原因未明，恢复前不能判断这两条指令；transfer 差异仍只用两套固定访问顺序，邻线、地址与历史顺序未排除；v6 阈值 125 与 V5 的 162.5 不同，跨版本数值需同阈值重跑后再比；未测 SMT 负载与跨进程复用。归档 v6_direct/direct.csv 与 v6_sources 的 training_review、pattern_effects、summary，原始样本留本地。

## V7 T1/T2 直接对照

V6 独立复测的 T1/T2 在 24 组中均为 100%，八源实验的单次直接对照为 0%，统一用 200 ticks 也有差异。更正归档阈值和未经证实的归因。新增独立诊断脚本，保留原程序，比较分块、交替与等待时间。Windows 上通过 Python 合成测试及旧版分析回归，Zig 交叉编译到 Linux x86-64 汇编并确认两条指令。尚未进行 Zen 4 原生复测。

## v7 实测归档

Zen4 原生完成。test_direct7.py 报 direct7 synthetic tests passed；direct7.py 跑 12 轮 × original（每源独立进程）、blocked（按源整块 300 次）、mixed（25 次轮转）三种顺序，源为 load、none、t0、t1、t2，间隙 0、100、300、1000、3000，每格 300 次，共 660 行，耗时 1.6 秒。两版二进制哈希、汇编与 CPU 环境落在 environment.txt；按轮次和间隔统计，original 对照通过 12/12，blocked 通过 55/60，mixed 全为 0。

证据：三种顺序下 T1、T2 与 none 总体低延迟率接近，与 load、T0 完全分离。original 的 fast_rate：load 1.00（中位 50）、T0 1.00（50）、T1 0.00（269）、T2 0.00（275）、none 0.00（271）。blocked：load 与 T0 恒为 1.00，T1 0.01–0.04（242–273）、T2 0.00–0.02（238–275）、none 0.00–0.03（231–273）；间隙从 0 增到 3000 时三者一起从约 240 升到约 275，load 与 T0 只升 10 ticks。mixed：T1 0.34–0.36、T2 0.34–0.36、none 0.35–0.37，中位 223–256 几乎重合，而 load 与 T0 仍 1.00；mixed 的 controls_ok 为 0 正是 none 在该顺序下不冷，说明 25 次轮转有跨样本残留，该顺序只能同顺序横向比较。

结论：V7 未见稳定的同址读取加速。V6 和 V7 的跨实验差异根因未定，单次延迟无法确认缓存层级。

限制：direct 只测单次操作后同址载入，不能推断 T1/T2 在 Region 训练中的作用；mixed 的 none 基线不冷；只测 cpu 2，未测 SMT 与跨页。归档 v7_t12/direct7.csv，原始样本与汇编留本地。

## V8 T1/T2 诊断

V7 分块 T1 前后 50 次平均低延迟率 7.73% 和 0.37%，none 为 6.63% 和 0.13%。V8 主动安排前一组操作，分别记录计时、预取派发、L2 请求与本地 L2 供数。Windows 使用 Zig 交叉编译 Linux x86-64 musl 通过，python test_direct8.py 覆盖模拟完整矩阵、拒绝权限、失效对照与缺样。test_direct7.py、test.py --analysis-only 和 test_review.py 通过。未验证真机 PMU 可用性和硬件结论。

## v8 实测归档

Zen4 原生跑两轮，test_direct8.py 报 V8 synthetic tests passed。本机 perf_event_paranoid=4，PMU 全部 EACCES，dispatch、l2_request、demand_l2 三列为空，comparison.csv 的 pmu_pairs 全为 0，因此本次只回答计时与历史效应，L2 供数解释无法检验。

第一轮（v8_t12）：load 与 T0 在所有 previous、gap 下 rate200 均为 1.000（中位 50）；none 在 previous=none 时 0.000，previous=load 时 first50 0.278 衰减到 last50 0.008，previous=t0 时 0.330 到 0.000，说明前块状态只在块起始残留。T1/T2 在 previous=none 时 first50 与 last50 都是 0.250，previous=load 时 first50 0.532、last50 0.333，previous=t0 时 T2 为 0.540 到 0.333。按 controls_ok 过滤，gap=0 的 previous=load 组有效 8/12 轮，previous=t0 组 7/12。

第二轮（v8_t12_b，同参数同核）：load 与 T0 仍为 1.000，none 与第一轮一致，但 T1/T2 在 previous=none 时 0.000，previous=load 时 last50 0.003，previous=t0 时 T2 last50 0.000。第一轮 25% 与 33% 的读数整轮消失。

结论：T1/T2 的读数在整轮之间翻转（0.00 或 0.25–0.34），翻转范围覆盖 direct8.py 单次的 30 个进程，与 previous、gap 无关；两轮共同点是 T1/T2 从未接近 load、T0 的 1.00，且 previous=load 或 t0 带来的 first50 抬高（0.26–0.54）都在 50 至 300 次内衰减到 0 至 0.33。所以"前一组操作让 T1/T2 变快"只在块起始的几十次内成立，不能维持，也不能据此归因于 L2 供数。

限制：PMU 无权限，请求与供数计数全空，无法判断缓存层级与是否派发；两轮冲突的来源未定位，未测频率、SMT 兄弟核与 NUMA；只测 cpu 2；事件号未在本机标定，未自动识别 CPU 型号。归档两轮的 direct8.csv 与 comparison.csv，raw、二进制与汇编留本地。

补测：把 kernel.perf_event_paranoid 调到 1 后跑第三轮（v8_t12_pmu，pmu_status 全为 ok）。计时上 T1/T2 又回到 previous=none 时 0.000，previous=load 时 first50 0.235–0.387、last50 0.000–0.003，整轮翻转至此出现三次（0.250、0.000、0.000）。计数按本组操作数归一：T1/T2 的 dispatch 1.00、l2_request 1.99、demand_l2 0.02，none 为 0.00、0.00、0.01–0.04；T0 的 dispatch 1.00、l2_request 0.00、rate200 1.000；参考进程 demand_l2 1.00，事件在本机可用。comparison 的 pmu_pairs 在 gap=3000 的组均为 12，gap=0 的 previous=load 为 7、previous=t0 为 6（控制通过轮数不足），delta 为 dispatch +1.00、l2_request +1.98、demand_l2 +0.00 至 +0.02。

按 README 判据（请求增加、本地供数增加、读取延迟下降三者同时成立才支持 L2 供数解释），T1/T2 只满足请求增加，本地供数与延迟都不支持。观测到的是预取被派发并向 L2 发请求，但随后同址载入没有变快，也没有出现由本地 L2 供数的需求填充。计数按整块统计，不能绑定地址，零供数也可能来自事件或平台限制，未单独标定 l2_request，结论限于本机 cpu 2。

## V9 代码

新增 direct9.c 和 direct9.py。每个测量块拆为12个25次小块，PMU按小块启停。增加 parser 测试，目标汇编确认 T1/T2。尚未进行 Zen4 原生测试。

## v9 实测归档

test_direct9.py 报 V9 parser test passed，每轮 4320 行（12 轮 × 3 previous × 5 源 × 2 gap × 12 小块）。首轮直接跑时 perf_event_paranoid 已回到 4，pmu_status 全为 EACCES，只有计时（v9_t12）：T1/T2 在 previous=none 的 12 个小块全部 0.00，是四轮里最彻底的慢状态。

补一行 reset 后重跑（v9_t12_fix）。原实现 start() 只 ENABLE 未 RESET，perf 计数从进程启动起单调累加，三列与 README 所说"每小块独立记录"不符：v9_t12_pmu 里 dispatch 随块号呈 1.00、2.00 … 12.00，l2_request 呈 1.9、3.9 … 23.1。该轮保留归档以说明差异，不作结论。

修正后（gap=0，previous=none）：T1/T2 在 12 个小块里 dispatch 稳定 1.00/op、l2_request 1.9–2.0/op、demand_l2 0.04–0.13，与 none 的 0.00、0.00、0.04–0.14 同量级；rate200 每块都是 0.00，中位约 250。T0 的 dispatch 1.00/op、l2_request 0.00、rate200 1.00。gap=3000 下 load 的 demand_l2 升到 0.21–0.30，说明该事件确实随"载入是否由 L2 供数"变化，可作为判据的阳性对照。

由此 T1/T2 的慢状态不是预取停止：300 次里请求速率始终为每操作两次，没有随块号衰减；也不是本地 L2 供数，供数率与 none 无差别。previous=load 的残留只在前两个小块（t1 0.35、0.08，t2 0.30、0.06），第三块起归零，且这两块的 l2_request 反而偏低（1.3–1.4）。

限制：小块内 25 次不足以分离"请求被丢弃"与"请求命中但数据未保留"；计数按小块统计，不能绑定地址；未复测 SMT 兄弟核、频率与 NUMA；l2_request 事件号未单独标定。归档 v9_t12、v9_t12_pmu、v9_t12_fix 的 direct9.csv，raw 与二进制留本地。

## 已发现的问题清单

1. direct9.c 的 start() 只 ENABLE 未 RESET，三列计数自进程启动单调累加，与 README 的"每小块独立记录"不符。已在 494e254 改为 RESET + ENABLE，累加版数据留在 v9_t12_pmu 作对照。
2. v6_sources/summary.csv 的 1128 行阈值列记 125，与运行级打印的 150 不一致。已在 V7 提交中更正，并注明按统一 200 ticks 重算后 fast_rate 变化小于 1pp。
3. v5 归档里 T1/T2 的 direct 为 0.000，同一二进制重跑得 0.664，再跑又叫 0.000，V6 起按"探针整轮翻转"处理，不再当作版本或指令布局的证据。
4. V8 的 comparison.csv 在 gap=0、previous=load 时只有 7/12 轮通过控制，previous=t0 为 6/12，这些行的 delta 不足 12 对，已在小节内注明。
5. 全部 CSV 由 csv.writer 写出，行尾为 CRLF，git 提交时会提示将规范为 LF，不影响数据读取。
6. 仓库根目录的 check01/ 是早期一次 make check 的残留（96K，三件 CSV，未标版本），未纳入归档，避免与 v5_* 之后的命名混淆。
