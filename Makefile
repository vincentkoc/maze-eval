ZIG ?= zig
RUSTC ?= rustc
export ZIG RUSTC

.PHONY: bench check video
bench: build/race
	python3 bench.py

check: build/race
	./build/race --check
	python3 -m unittest discover -s tests

build/solvers.o: src/solvers.zig
	mkdir -p build
	$(ZIG) build-obj $< -O ReleaseSafe -mcpu=native -fno-compiler-rt -femit-bin=$@

build/race: src/main.rs src/fifo.rs build/solvers.o
	$(RUSTC) --edition=2024 -C opt-level=3 -C target-cpu=native $< -C link-arg=build/solvers.o -o $@

video:
	python3 render.py
