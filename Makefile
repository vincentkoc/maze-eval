ZIG ?= zig
RUSTC ?= rustc
export ZIG RUSTC

# Linux PIE needs relocatable code and Zig's stack-probe implementation.
ifeq ($(shell uname -s),Linux)
ZIG_LINK = -fPIC -fcompiler-rt
else
ZIG_LINK = -fno-compiler-rt
endif

.PHONY: bench check video
bench: build/race
	python3 bench.py

check: build/race
	./build/race --check
	python3 -m unittest discover -s tests

build/solvers.o: src/solvers.zig
	mkdir -p build
	$(ZIG) build-obj $< -O ReleaseSafe -mcpu=native $(ZIG_LINK) -femit-bin=$@

build/race: src/main.rs src/fifo.rs build/solvers.o
	$(RUSTC) --edition=2024 -C opt-level=3 -C target-cpu=native $< -C link-arg=build/solvers.o -o $@

video:
	python3 render.py
