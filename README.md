# Zen4 数据预取测量 v2

以报告 MD5 f2295502c4384fa710489aee2b6bdffb 版为基线重建。Linux x86-64 原生环境，4 KiB 页，Zen4，GCC、make、Python 3.8+、lscpu。解压至可执行的 Linux 本地磁盘。无需 sudo。

~~~bash
make check
python3 run.py first --cpu 2 --bios unknown
python3 analyze.py first
~~~

不指定 CPU 时使用允许集合中编号最小的逻辑 CPU。指定不可用 CPU 会失败。每次给一个新目录，已有目录和单点输出文件均拒绝覆盖。first/environment.txt 记录 CPU、微码（系统提供时）、频率快照、SMT 兄弟、内核、编译命令和参数。--bios 只记录标签，不修改设置。另记固件版本、其他负载和 SMT 空闲情况。各配置使用同一核并保持其余设置一致。

## 实验

默认每个点 3 个独立进程，每进程 300 次，任务顺序按固定种子打乱。每个进程只测一个 q，每次重新清理、训练、读一个目标。清理覆盖训练和目标行，Region 清理所用整页。与原版全 2 MiB 清理的开销不同。默认固定基址，--rotate 改变映射内起始页，可比较跨轮残留敏感性，无法保证清空预测状态。每个 source 都有固定指令位置，改变 source 也改变 PC。none 为空操作对照。

- stride 训练 T 次，探测相对页 (T+q)*s，默认 q=0。快速矩阵 T=3/4/8/12，s=1/3，q=0…9。
- region 复测旧版，重复 T 轮同页模式，16 个偏移见源码 pattern，直接访问标 direct。偏移缩放取模后重复会报错。默认 q=1。
- replay 在 T 个其他页按固定打乱顺序重复模式，再在目标页仅发出第 0 行操作。其余已学习偏移标 footprint，其他偏移标 candidate。与 none 和图案外偏移比较。它检验空间模式能否迁移，不能证明内部实现。两种页内模式快速矩阵 T=4，逐行 0…63。
- --full 扩大为 T=1…13、s=1…8、q=0…15，以及页内 T=1/2/3/4/6/8/12。文件数量较大。先跑快速矩阵。
- 源可选 load store t0 t1 t2 nta w none。软件预取是提示，store 可能产生写分配。这里测训练和最后一次操作使用同一源的总体效果，未分离训练和触发作用。

~~~bash
python3 run.py sources --cpu 2 --sources load store t0 t1 t2 nta w none --rotate
python3 run.py expanded --cpu 2 --full
./zen4_prefetch_probe --mode stride --train-step 4 --stride-pages 1 --probe 0 --trials 300 --output one.csv
~~~

## 判读

原始 sample_*.csv 前九列沿用旧名，latency_cycles 实为 TSC ticks，probe_addr 为相对页号或行号。汇总只对完整 run.py 目录使用，旧版缺校准的 CSV 不直接混算。calibration.csv 使用独立冷热访问，热 P95 ≥ 冷 P05 时拒绝判定。summary.csv 中 fast_rate 是低于二者中点的比例，rate200 保留旧判据。各比例为 0…1。至少三轮、极差不超过 20 个百分点，且每轮均高于 55% 才标 fast，均低于 45% 才标 slow。其余标 border、unstable 或 single/partial。direct 不参与推断。该规则为筛查标准，不能区分 L1/L2。

prefix 从 q0 起连续 fast 的长度，遇 slow 给等号，遇不确定或到达上限给下界。later fast 是断点后快点，另查逐点数据。页内重点检查 11/26/39 在 none、不同进程和基址间是否同样异常。若 none 也普遍很快，不能归因。T≥12 波动保留原值。先核对 T=3 与 4 的差异，不要求出现特定窗口才算程序正确。

训练末次操作是可能的触发点，计时 load 只观察目标，不能据二者 PC 不同推断索引。模式名代表工作负载。若 BIOS 可独立控制，分别在两者关闭、只开 Stride、只开 Region 下重复同一矩阵并记录标签。没有开关或可靠分源计数器时仅报告访问模式相关性。未实现层级或物理地址索引识别。
