# V9 T1/T2 状态转折与 PMU 对齐

V9 将每个 300 次测试拆成 12 个 25 次小块。每个小块独立启停 PMU，直接记录该段的低延迟率、软件预取派发、L2 请求和本地 L2 供数。这样能定位 T1/T2 从快状态变成慢状态的具体区间。

运行条件与 V8 相同。

~~~bash
python3 test_direct9.py
python3 direct9.py ../v9_t12 --cpu 2
~~~

输出新目录。只上传 `direct9.csv`。原始块文件、环境、二进制保留本地。预计 1728 行数据，包含 12 轮 × 3 个 previous × 5 个 source × 2 个 gap × 12 个小块。无 PMU 权限时仍记录延迟，计数列为空。

`rate200` 是该25次小块中低于200 ticks的比例。`first5` 和 `last5` 是该小块开头和结尾各5次的低延迟率。先按执行顺序画出 T1/T2 的 `rate200`，再比较同一个小块的 PMU 计数。重点观察低延迟率下降时，`l2_request` 和 `demand_l2` 是否同步变化。

如果快状态与慢状态的 PMU 计数完全相同，说明转折不是由该组三个计数解释。若快状态有本地 L2 供数而慢状态没有，才支持 L2 供数解释。计数仍然是整个小块汇总，不能绑定到单次访问，也不能单独证明 Region 或 Stride 训练。

# V8 T1/T2 与本地 L2 供数

仅用于 Linux x86-64 Zen 4、4 KiB 页。需要 Python 3.8+、cc、Linux 开发头文件和 lscpu。保持频率策略不变，记录 SMT 兄弟核负载。原 V7 用 CPU 2，若不可用则去掉 --cpu 2 并记录实际核。

~~~bash
python3 test_direct8.py
python3 direct8.py ../v8_t12 --cpu 2
~~~

使用新目录。只分享 direct8.csv（372 行）及 comparison.csv（30 行），保留环境、二进制、汇编和 raw 在本地。无 perf 权限时仍记录延迟，pmu_status 显示原因，空值代表缺测。--no-pmu 可做纯计时复查。仅统计本进程用户态，拒绝复用时间不足的计数。未自动识别 CPU 型号，其他架构不可照搬事件号。

每轮 30 个独立进程，另有一个参考进程。每进程先做 300 次 previous（none/load/t0），随后对同一行做 300 次 source，前后块使用相同等待下限（0 或 3000 TSC ticks）。每次都先 flush，最后都计时读同一行，none 也会读。计数开启调用位于两块之间。跨进程状态未重置。参考进程对预热后的 256 KiB 随机指针链读取 32768 次，用于检查本地 L2 供数事件的响应。

按 [Linux perf Zen 4 事件表](https://github.com/torvalds/linux/blob/master/tools/perf/pmu-events/arch/x86/amdzen4/cache.json)，dispatch（014b）统计含推测的预取派发，l2_request（0460）统计直接向 L2 的预取请求，demand_l2（0143）统计由本地 L2 提供的需求数据填充。每项除以本组操作数，可能超过 1。事件统计整个测量块，无法绑定单一地址。请求不保证填充完成，零计数也可能来自平台或事件支持问题。

1. 先看 direct8.csv。比较相同 source、gap 下不同 previous 的 first50 和 last50。特别看 none 的变化，汇总筛选会排除部分历史影响大的组。
2. comparison.csv 只纳入同轮同 previous、gap 下 Load 和 T0 的 rate200 均至少 95%、none 至多 5% 的组。valid_reps 为通过轮数。rate200 是低于 200 ticks 的比例。
3. pmu_pairs 还要求匹配组计数完整、参考 demand_l2 超过 0.5、T0 dispatch 超过 0.8、none dispatch 低于 0.1。阈值仅作诊断。delta 列为每轮先减同条件 none，再跨轮平均。空白不可当零。若请求增加、本地供数增加且读取延迟下降，才支持 L2 供数解释。仅有请求增加无法证明命中。未单独标定 L2 请求事件。无法从本实验判断 Stride 或 Region 训练能力。

# V7 只复测 T1/T2 直接目标

Linux x86-64、4 KiB 页、Python 3.8+、cc、objdump、lscpu。在仓库根目录执行，保持频率策略不变并让 SMT 兄弟核尽量空闲。默认用允许的第一个 CPU，可加 --cpu 指定同一个逻辑核。

~~~bash
python3 test_direct7.py
python3 direct7.py ../v7_t12
~~~

输出目录需为新目录。只需分享 direct7.csv，保留原始数据、jobs.csv、汇编和环境记录在本机。12 轮共 660 行数据，不含表头。每轮三个条件分别标定。original 保留原 C 程序的独立进程直接对照。blocked 和 mixed 使用同一个新程序，在进程内分块或随机交替。每组 300 次，每次清理同一行，执行一次指令，执行 MFENCE，额外等待后读同一行。gap 是额外等待的 TSC ticks 下限，0 表示不额外等待。实际间隔含指令开销。

先看 controls_ok，Load 低延迟率至少 95% 且 none 至多 5% 时为 1。对照失败的组单独排查，同时看 T0。比较 median、p10、p90、固定阈值 rate200 和本轮阈值 fast_rate。first50、last50 是同一条件的前后 50 次低延迟率。

- 若两种顺序下 T1/T2 都随等待稳定变快，支持测量时机影响结果。
- 若相同等待下只有分块出现整组翻转，优先排查连续重复和历史状态。
- 原程序与新程序同时改变了布局、输出和进程组织，单凭两者差异无法定位原因。每轮独立进程的 original 对照也无法保证相同运行状态。

AMD 的 [Zen 4 优化资料第 22 页](https://gpuopen.com/gdc-presentations/2023/GDC-2023-AMD-Ryzen-Processor-Software-Optimization.pdf#page=22) 将 T1/T2 标为填入 L2。低延迟读无法判定具体缓存层级。这个测试不判断 Stride 或 Region 的训练能力。

# Zen4 预取实验 V6

V6 保留 V5 的 C 程序、固定基址与两套图案。请从含完整 Git 历史的本仓库根目录运行。复核历史结果只需 Python 3.8+。历史版本复测还需 Linux x86-64、4 KiB 页、Git、cc、lscpu、objdump。

~~~bash
python3 test.py --analysis-only
python3 test_review.py
python3 review.py > v6_review.csv
python3 compare_direct.py ../v6_direct
~~~

最后一条重新构建 V4 和 V5，默认选允许的第一个 CPU，可加 --cpu 2 和 --bios 版本号。请关闭其他高负载程序，保持频率策略不变，记录 SMT 兄弟核负载。六轮交替先后次序，共 60 组直接对照，另有 12 次标定。输出目录必须不存在。保留环境、汇编及逐次数据在本地，分享 direct.csv 即可。先检查 Load、T0、none 和冷热标定，再比较 T1/T2 每轮的 median、fast_rate 和统一 200 ticks 的 rate200。若两版本持续分离，可优先查构建及指令布局，若两者一致则历史差异未复现。汇编检查只确认指令存在。新编译的二进制可能和历史构建不同。

## 如何读训练源

review.py 只读三个 V5 归档，核对两套图案的 6 个偏移、起点及对照。source_direct_rate 是单独对训练指令做直接测试的低延迟率。trigger_min 和 trigger_max 是两图案起点跨轮的触发低延迟率。role=direct 仅表示操作指向此行。直接对照低时不能由零差值推断不能训练。

先看 load_trigger。net_pp 从该源的 adjusted_pattern_pp 减去同模式、同轮、同样用 Load 触发的空训练 adjusted_pattern_pp，再取均值。standard 的触发指令会随源改变，因此留空。net_min_pp、net_max_pp 和 positive_reps 展示波动。各点是分开运行的进程，rep 只作分组，范围不能解释成置信区间。none 自减为零。V5 没有归档每轮的反图案无触发值，只能用 summary 对无触发校正做跨轮复算。

需要重采 Region 时运行下面一条，结果自动增加 training_review.csv。Stride 单独复测沿用下方 --profile stride 命令。V5 未完成的目录请沿用原版本续跑。

~~~bash
python3 run.py ../v6_sources --diagnostic --sources load store t0 t1 t2 nta w none
~~~

# Zen4 预取实验 V5

本轮只问两件事。触发后，哪一组偏移变快，是否由之前的图案决定？改变训练源后，这个差异是否仍在？固定相对基址，不扫基址策略。需要 Linux x86-64、4 KiB 系统页、GCC、make、lscpu 和 Python 3.8+。使用允许执行程序的本地磁盘。

## 先运行 Load 和空操作

~~~bash
make check
python3 run.py v5_check --diagnostic --cpu 2
~~~

默认三轮，每轮每点300次，含直接目标检查，共846个采样进程。CPU 2 不可用时去掉 --cpu。先看 pattern_effects.csv 和 pattern_lines.csv。诊断覆盖全部6个关键偏移、起点及部分背景。完整扫描仅增加背景行。保持其他设置不变再运行八源诊断，合计3384个进程。

~~~bash
python3 run.py v5_sources --diagnostic --cpu 2 --sources load store t0 t1 t2 nta w none
python3 analyze.py v5_sources
~~~

去掉 --diagnostic 扫64行并换一个输出目录。中断后原命令加 --resume。不要覆盖历史数据。可选 python3 run.py stride_check --profile stride --diagnostic 单独复测 V4 步长对照。--profile legacy 保留旧矩阵，默认仅 fixed。--full 只适用于 stride 和 legacy。V5 默认不再跑旧矩阵。

## 对照怎么读

参考 FetchBench 本地源码 testcase_sms.hh 的 test_trigger_same_pc_same_memory 和 testcase_sms_smsexperiment.hh 的同页工作负载。采用其四行样例 A，另设 B，未复刻整套方法或其额外区域访问条件。64 B 一行，页是实验单位，不预设硬件区域大小。T=1 代表完整访问一遍图案。

- A（variant 0）依次操作 4、1、6、7。B（variant 1）依次操作 4、10、2、9。两者共享起点4。same 在原页测试，transfer 在另一页测试。训练后清理测试页，触发时只操作第4行，最后一次只计时一个位置。第4行只做直接响应检查。
- standard 训练与触发同源。load_trigger 始终由普通 Load 触发。anchor 省去训练，no_trigger 省去触发。none 是空操作，load_trigger 下仍会执行 Load。对不同源使用不同指令位置，换用普通 Load 也可能改变 PC。Load 的两臂可检查独立复测一致性。
- pattern_lines.csv 每行比较同一个偏移在两个图案中的低延迟率。例如第6行比较 A 减 B，第9行比较 B 减 A。pattern_effects.csv 对6个偏移等权平均，每轮独立列出。pattern_pp 是上述差，over_anchor_pp 和 over_silent_pp 分别扣除只触发和只训练时的响应。adjusted_pattern_pp 是 pattern_pp 再减去不触发条件下的图案差。单位为百分点。比例列为0到1。
- 验收先看 drift.csv 和 summary.csv 的 direct、none，再看各轮是否同向、多个偏移是否共同贡献、对照差是否仍在。若训练后不触发也出现同等差异，不支持触发相关学习。两种图案只有两套固定访问顺序，结果可能受先后顺序、邻线、地址或历史影响。same 有差异但 transfer 无差异时，只能说没观察到跨页迁移。两者均无明显差异时，不据此将某指令判为不能训练。单凭延迟不能确认 L1 Region 模块或与 SMS 设计相同。
- 分享结果优先保留 pattern_effects.csv、pattern_lines.csv、summary.csv、calibration.csv 和 drift.csv。原始样本及日志本地保留。transitions、windows、contrasts 文件在空间模式下只有表头，属预期。

## 历史 V4 说明（仅供查阅，请在 v4 标签下使用以下命令）

# Zen4 数据预取实验 V4

Linux x86-64 原生环境，4 KiB 页，GCC、make、Python 3.8+、lscpu、binutils。使用允许执行程序的本地磁盘，普通用户即可。V3 历史代码见 v3 标签，sources01 是 V3 汇总，legacy 为早期脚本。

## 先做诊断

~~~bash
make check
python3 run.py v4_check --cpu 2 --diagnostic
~~~

默认 load 和 none，三轮，每进程 300 次，3570 个采样进程。CPU 2 不可用时省略 --cpu。输出目录需为新目录。中断后在原命令末尾加 --resume，配置、主机、源码与归档二进制必须一致。每完成一次采集写压缩样本、SHA256 和结束时间。重跑缺失或校验失败的样本，勿并发写同一目录。续跑沿用原校准块，长时间中断需单独记录。--bios 只记录标签。

## 正式实验

~~~bash
python3 run.py v4_main --cpu 2
python3 run.py v4_sources --cpu 2 --sources load store t0 t1 t2 nta w none --bases fixed shuffled rotate
python3 analyze.py v4_main
~~~

常规矩阵 T=3/4/8/12、s=1/3、q=0…15，region/replay T=4 扫全部 64 行。上述两次分别为 29610 和 50760 个采样进程，注意磁盘空间及文件数。诊断仅扫 stride q0 和页内 12 个偏移，不能估完整窗口。可选 --full --bases fixed 扫 T1…13、s1…8、q0…15，页内 T=1/2/3/4/6/8/12。扩展模式只支持固定基址。

## 如何判断

1. 查看 drift.csv。启动时与每 500 个采样进程各标定一次。summary.csv 的 fast_rate 沿用首个阈值，local_rate 使用所在块阈值，rate200 便于复核旧结果。检查 none 背景、load 的 direct 和各软件提示的 direct。direct 是同一行上的单次操作后计时，低响应也可能是提示尚未完成。assembly.txt 在安装 objdump 时自动生成。环境快照见 environment.txt。
2. transitions.csv 按重复编号分列标准 stride q0 的 first、switch、repeat 和连续位置，position_16 合并第16次及以后。位置与切换是两种分组，不可相加。Wilson 区间仅作独立样本假设下的描述。contrasts.csv 中 switch_minus_repeat 是同一进程两类低延迟率之差，缺一类不报差值。先看 T4 s1 shuffled，再看 run5/15 和 blocked。first 是进程内首次，无法保证硬件状态重置。
3. fixed 固定页0。run1/5/15 和 blocked 按 0/97/194/291 四个基址循环，块长分别为1/5/15和 trials/4，shuffled 使用等量洗牌。默认 trials 需为60倍数。rotate 对所有参数固定预留96页，基址序列与 V3 不同。比较的是相对页，独立进程物理映射未配对。
4. summary.csv 中 arm=standard 的 vs_broken_pp 比较同一目标、同一训练集合、交换前两次访问的结果。较长 T 可能重新形成步长。vs_off_pp 比较相同训练下的非序列目标，s>1 用预测页前一页，s=1 在同页偏移17行。两项均为正且跨轮稳定才支持规律相关性。windows.csv 只统计标准臂连续 fast 前缀，>= 为下界。
5. region 为同页重复，直接行排除。replay 在其他页训练后仅对目标页第0行发起操作。vs_anchor_pp 减去只访问第0行的响应。contrasts.csv 排除0、1行，以同一偏移在两种镜像图案中分别属于 footprint 和 candidate 的点配对，trained_minus_untrained 衡量图案选择性，trained_minus_anchor 衡量相对仅访问起始行的增量。诊断仅有少量配对，正式实验再判断。所有 pp 为百分点。重点核对第1行以及35/41/47/53/59是否同样出现在对照。
6. 每点至少三轮、极差不超过20个百分点、各轮均高于55%为 fast，均低于45%为 slow。三轮并非严格独立，保留 min/max。训练与最后操作同源，统一普通 load 计时。上述对照区分行为，无法独立确认硬件模块、缓存层级或表项容量。若平台支持独立开关，固定其他条件重复对照并记录。未测 SMT 兄弟负载。

建议回传 summary.csv、windows.csv、contrasts.csv、transitions.csv、drift.csv 和 calibration.csv。保留原始样本。公开仓库请勿上传主机信息和原始日志。
