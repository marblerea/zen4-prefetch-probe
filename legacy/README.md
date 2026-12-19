# Zen4 / ZenFetch paper-faithful experiment

当前基准严格对应论文 Listing 1。训练地址按 4 KiB page 间隔，训练 `train_step` 次，然后探测训练末端之后的 page。原来的同页 64B 访问程序不能复现论文中的跨页 stride 结果。

```bash
make
# 论文 Figure 2 风格
./zen4_prefetch_probe --train-step 8 --stride-pages 1 --trials 1000 --output t8_s1.csv
./zen4_prefetch_probe --train-step 8 --stride-pages 3 --trials 1000 --output t8_s3.csv
```

扫描阈值和 stride：

```bash
for t in 3 4 5 6 7 8 9 10; do
  for s in 1 2 3 4 5 6 7 8 9 10; do
    ./zen4_prefetch_probe --cpu 0 --train-step $t --stride-pages $s --trials 200 \
      --output results_t${t}_s${s}.csv
done; done
```

把低于约 200 cycles 的 probe 判为命中时，应重点看 `train_step=4`、`5` 及更高值。论文 Zen4 EPYC 9554 的结果是 T=3 不触发，T=4 约 2 条，T=5 约 4 条，之后随 stride 和训练步数变化。

`--tlb-flush` 可用于更接近论文中“flush cache & invalidate TLB”的对照，但速度会明显变慢。先不加该选项完成基本复现。
