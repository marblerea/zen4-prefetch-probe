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
