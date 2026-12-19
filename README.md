# Zen4 数据预取 V3

在 Linux x86-64 原生环境解压，使用 GCC、make、lscpu、Python 3.8+，4 KiB 页。输出放可执行文件系统。无需 sudo。

~~~bash
cd v3
make check
python3 run.py check01 --cpu 2 --diagnostic
python3 run.py sources01 --cpu 2 --sources load store t0 t1 t2 nta w none
python3 analyze.py sources01
~~~

CPU 2 沿用存档，省略时选择允许的最小 CPU。输出目录必须是新目录。--bios 只记录标签。记录 SMT 兄弟是否空闲、后台负载和电源策略。environment.txt 仅含频率快照。实验间保持条件一致。每个点三个独立进程，每进程 300 次，每次仅一个 probe。默认运行后自动分析。诊断版 864 个进程，仅测 stride q0 和页内 0/1/3/11/26/39/61，不能估计完整窗口。八源常规版 32256 个进程，预留磁盘空间和文件数。先检查诊断版。

## 变量和对照

- fixed 固定相对页 0。rotate 保留 V2 算式，序列随 T、s、q 变化。blocked 和 shuffled 每轮都等量使用相对页 0/97/194/291，前者分块，后者按重复编号确定性洗牌。每组参数内随机排列四种策略，分别起进程。等量仅指相对页，物理页和进程状态没有配对。两组差异可提示顺序敏感性，不能单独证明原因。四策略要求 trials 为 4 的倍数，匹配组跨度不超过 64 页。
- stride 的 T 是操作次数，q0 是第一个未访问步长点。常规 T=3/4/8/12，s=1/3，q=0…9。扩展扫描用 python3 run.py long01 --full --bases fixed rotate，T=1…13，s=1…8，q=0…15。
- region 在同页重复 T 轮 16 行，replay 在 T 个其他页各训练一次，测试页只对第 0 行发出操作。默认 T=4。variant 0 沿用原图案，1 保留第 0 行并将其他行 j 映射为 64-j。比较同一行两种图案，另核对镜像位置。direct 是显式操作，footprint 是其他页训练过的偏移。直接访问不能当作预测证据。候选行随图案移动比固定在同一位置更支持空间相关，阴性仅适用于本协议。
- load 和 none 自动纳入。各源使用各自的静态指令，训练和最后触发操作同源，因此只检验整个访问序列的效果。Store 写分配、软件提示是否执行、PC 和时序均可能影响比较。未独立控制硬件开关或分源 PMU 时，不将模式名等同硬件归因，不推断 L1/L2 或具体索引。

## 验收

1. make check 通过，manifest.json 与 gzip 样本逐条一致。归档整个输出目录。校准热 P95 必须低于冷 P05，否则不判。latency_cycles 实为 TSC ticks。
2. summary.csv 的 fast_rate 用冷热中点，rate200 用固定 200，均为 0…1。至少三轮、极差≤20 个百分点且每轮>55% 为 fast，每轮<45% 为 slow，其余看 border、unstable、single/partial。vs_*_pp 为当前减对照的平均百分点差，空白表示无可比对照。优先核对 none 是否低、load 直接行是否快，若异常暂停解释。
3. 对 T4 s1 q0 同时查看四组 min/max、rate200 和 vs_blocked_pp。检查 T3 阴性、T8/T12 变化。windows.csv 从 q0 连续计数，遇不确定或扫描上限只报下界，远端快点单列。窗口以步长点计数。结果不要求符合某个预设值。
4. 运行 python3 audit.py 仅用于原归档目录结构下复核旧数据。独立拷贝到 Linux 无需运行。audit.csv 是旧数据复算，非 V3 实测。

## Git 版本说明

克隆后在仓库根目录执行上述命令，跳过 cd v3。legacy 仅为 V1 历史脚本，切勿作为当前版本运行。audit.py 需要本地归档目录结构。见 [版本记录](CHANGELOG.md) 和 [复核记录](复核记录.md)。
