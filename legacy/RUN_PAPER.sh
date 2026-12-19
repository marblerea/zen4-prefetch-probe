# 先做单点 sanity test，确认普通 RAM miss 的延迟范围
./zen4_prefetch_probe --cpu 0 --train-step 3 --stride-pages 1 --probe 0 --trials 100 --output t3.csv
./zen4_prefetch_probe --cpu 0 --train-step 4 --stride-pages 1 --probe 0 --trials 100 --output t4.csv

# 再扫描预取范围
./zen4_prefetch_probe --cpu 0 --train-step 8 --stride-pages 1 --trials 1000 --output t8s1.csv
python3 analyze_stride.py t8s1.csv

# 论文 Table 2 的关键组合
for t in 3 4 5 6 7 8 9 10; do
  for s in 1 2 3 4 5 6 7 8 9 10; do
    ./zen4_prefetch_probe --cpu 0 --train-step $t --stride-pages $s --trials 200 --output t${t}_s${s}.csv
done; done
