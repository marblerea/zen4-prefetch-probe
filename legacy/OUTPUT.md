# 输出解释

程序不会直接打印“prefetch triggered”，而是输出 CSV：

```text
train_step,stride_pages,trial,probe,probe_page,latency_cycles
8,1,0,0,8,142
8,1,0,1,9,151
8,1,0,2,10,387
```

含义如下：

- `probe=0` 是训练结束后紧邻的第一个候选 page。
- `probe_page=8` 是实际访问的 page 编号。
- `latency_cycles` 是访问该 page 的 rdtscp 延迟。
- 论文中约低于 200 cycles 通常表示命中或已被预取。

自动判定：

```bash
python3 analyze_stride.py 't8_s1.csv'
```

它会输出每个 probe 的中位延迟、低延迟比例和 `PREFETCH`/`MISS`。只有某个 probe 在至少一半 trial 中低于 200 cycles，才标为 `PREFETCH`。

例如：

```text
probe  page  median  hit_rate  status
0      8     145.0   98.0%     PREFETCH
1      9     151.0   96.0%     PREFETCH
2      10    410.0   2.0%      MISS
```

这表示训练后 page 8 和 9 稳定地被预取，page 10 没有被预取。

如果所有 page 都是 `MISS`，先检查：

1. CPU 确实是 Zen4，而非 Intel 或 Zen3/Zen5。
2. BIOS 没有关闭 L1 Stride/相关硬件预取器。
3. `train-step` 先测试 4、5、8、10。
4. `stride-pages` 使用 1、3、4。
5. 关闭后台负载并固定 CPU。
6. 运行 `taskset -c 0`，不要只依赖程序的 `--cpu`。
