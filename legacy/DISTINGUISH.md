# Distinguishing stride and region

`--mode stride` 使用论文的跨页模式。训练地址间隔为 `stride_pages * 4096`，用于检测 PA-indexed cross-page stride prefetcher。

`--mode region` 在一个 4 KiB region 内训练。训练 line 为 `0,3,7,8,12,15,19,20,27,31,36,40,45,51,57,63`，这些 line 会重复访问。随后探测该 region 内所有 line。训练序列不是固定 stride，因此在关闭 L1 Stride 后仍能稳定命中的 line 才是 Region 的候选结果。

区分方法：

1. BIOS 只开 L1 Stride，运行两种模式。
2. BIOS 只开 L1 Region，运行两种模式。
3. BIOS 两者都关，作为噪声基线。
4. Region 结果必须排除训练 line，只统计未显式访问的 line。
5. 不要用同一个二进制结果推断硬件类型，必须比较三种 BIOS 配置。

```bash
python3 analyze_stride.py region_load.csv
```

低于约 200 cycles 只是候选命中。最终要结合 AMD uProf/perf 的 `L1Region`、`L1Stride` 事件。
