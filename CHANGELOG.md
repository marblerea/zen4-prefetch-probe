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
