# 双模式实验
make clean && make

# 论文跨页 Stride
./zen4_prefetch_probe --mode stride --train-step 4 --stride-pages 1 --trials 500 --output stride_t4.csv
./zen4_prefetch_probe --mode stride --train-step 8 --stride-pages 3 --trials 500 --output stride_t8_s3.csv

# Region：同一 4 KiB region 内的非等步长训练
./zen4_prefetch_probe --mode region --train-step 1 --line-stride 1 --region-lines 64 --trials 500 --output region_load.csv

# 注意：region 模式要分别在 BIOS 中只开 L1 Region、只开 L1 Stride、全部关闭
