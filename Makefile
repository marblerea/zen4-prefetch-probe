CC ?= gcc
CFLAGS ?= -O2 -march=native -Wall -Wextra -std=gnu11
all: zen4_prefetch_probe
zen4_prefetch_probe: zen4_prefetch_probe.c
	$(CC) $(CFLAGS) -o $@ $<
clean:
	rm -f zen4_prefetch_probe *.csv
