CFLAGS ?= -O2 -Wall -Wextra -std=gnu11
zen4_prefetch_probe: zen4_prefetch_probe.c
	$(CC) $(CFLAGS) $< -o $@
.PHONY: clean check
clean:
	rm -f zen4_prefetch_probe
check: zen4_prefetch_probe
	python3 test.py
