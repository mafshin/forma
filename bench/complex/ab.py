#!/usr/bin/env python3
"""Noise-resistant A/B timing for Forma benchmark scenes.

Wall-clock time is unreliable on a busy machine, so on macOS this also reads the per-process
`instructions retired` and `cycles elapsed` counters from `/usr/bin/time -l`. Instruction counts
barely move under load; cycles move less than wall time. Runs are interleaved (A, B, A, B, ...)
so slow drift in machine load hits both binaries equally, and the minimum of each metric is reported.

usage: bench/complex/ab.py [-n RUNS] SCENE.forma BIN_A [BIN_B ...]
"""
import argparse
import re
import subprocess
import sys


def run_once(binary, scene):
    with open(scene, "rb") as f:
        src = f.read()
    cmd = ["/usr/bin/time", "-l", binary, "eval", "--scene"]
    p = subprocess.run(cmd, input=src, capture_output=True)
    if p.returncode != 0:
        sys.exit(f"{binary} failed: {p.stderr.decode()[-500:]}")
    out, err = p.stdout.decode(), p.stderr.decode()
    m = re.search(r"OK \[([0-9.]+)ms\]", out)
    stats = {"eval_ms": float(m.group(1)) if m else float("nan")}
    t = re.search(r"([0-9.]+) real\s+([0-9.]+) user\s+([0-9.]+) sys", err)
    if t:
        stats["cpu_s"] = float(t.group(2)) + float(t.group(3))
    for key, pat in (("instr", r"(\d+)\s+instructions retired"), ("cycles", r"(\d+)\s+cycles elapsed")):
        m = re.search(pat, err)
        if m:
            stats[key] = int(m.group(1))
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=5)
    ap.add_argument("scene")
    ap.add_argument("bins", nargs="+")
    a = ap.parse_args()
    res = {b: [] for b in a.bins}
    for _ in range(a.n):
        for b in a.bins:
            res[b].append(run_once(b, a.scene))
    base = None
    for b in a.bins:
        mins = {k: min(r[k] for r in res[b] if k in r) for k in res[b][0]}
        if base is None:
            base = mins
        rel = "  ".join(f"{k}x{base[k] / mins[k]:.2f}" for k in ("instr", "cycles", "cpu_s") if k in mins)
        print(f"{b}: eval_ms={mins['eval_ms']:.0f} cpu_s={mins.get('cpu_s', 0):.2f} "
              f"instr={mins.get('instr', 0) / 1e9:.2f}G cycles={mins.get('cycles', 0) / 1e9:.2f}G  speedup: {rel}")


if __name__ == "__main__":
    main()
