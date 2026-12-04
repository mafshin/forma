# Complex-scene benchmarks

Two multi-second scenes rendered with Forma's built-in preview renderer (no Blender):

| Scene | Parts | Heaviest op |
|---|---|---|
| `clocktower.forma` | 8 | 484-hole batched `cut` into a 6x6 m plinth (~49K faces) |
| `draaiorgel.forma` | 39 | Dutch street organ: filigree facade (512 holes), punched music book (384 slots), pipe fan, wheels, figures |

Both scenes come from generator scripts (`gen_*.py`). Edit the generators, not the `.forma` files.

```bash
cargo build --release
./target/release/forma eval --scene --render bench/complex/draaiorgel.png < bench/complex/draaiorgel.forma
# noise-resistant A/B (interleaved runs, min of instructions/cycles via /usr/bin/time -l, macOS)
python3 bench/complex/ab.py -n 3 bench/complex/clocktower.forma ./forma_main ./target/release/forma
```

Use `ab.py` on a shared machine: wall time moves with load, but retired instructions barely change
and cycles change much less than wall time.

## Results: `perf/boolean-batch-radix-sort` vs `main` (Apple Silicon, minimum of 3 interleaved runs)

| Scene | Metric | main | branch | Speedup |
|---|---|---|---|---|
| clocktower | instructions | 81.3G | 27.0G | 3.01x |
| clocktower | cycles | 23.4G | 9.1G | 2.58x |
| draaiorgel | instructions | 19.2G | 7.3G | 2.63x |
| draaiorgel | cycles | 5.4G | 2.3G | 2.31x |
| small plates (rows, flange, ring) | cycles | 0.84G | 0.75G | 1.12x |

All parts stay `WT=ok NM=0 B=0` with unchanged volumes.

### Where the time went

Profiling the clocktower showed ~97% of the time in the plinth's batched `cut`. `boolean_batch`
cut at most 4 disjoint tools per pass, and every pass re-runs weld, T-junction and sliver cleanup over
the whole target mesh, so 484 holes meant 121 passes over a mesh growing to ~49K faces (quadratic).
The CSG intersection itself was ~4% of the time.

### Changes

1. **Size-adaptive batch width** (`boolean_batch`): targets under 4096 faces keep the 4-tool /
   256-face batches, so typical parts group exactly as before. At 4096+ faces, where whole-mesh
   cleanup dominates, a batch takes up to 64 tools / 16384 faces. The existing binary-split fallback
   still covers any batch that leaves bad edges.
2. **Radix sort for packed edge keys** (`sort.rs`): the edge-validity checks
   (`count_bad_edges`, `count_bad_or_unoriented_edges`, `collect_bad_edges_and_verts`) and the
   edge-incidence sorts in `unfold_coplanar_slivers` / `prune_folded_flaps` now use an LSD radix sort
   that skips bit ranges all keys share. The output order is identical to the old sorts, so results
   are byte-identical (about -13% instructions on its own).
