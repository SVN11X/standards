# Selective Rust Hotpath Optimization (`perf-hotpath-rust`)

Distilled workflow from `EL4CTEO/fast-anything` (MIT; CLI subcommands `scan`, `port`, `verify`, `enable`, `disable`, `bench`, `report`, `doctor`, `go` and MCP server `fast-anything mcp` exposing `fast_scan`, `fast_port`, `fast_verify`, `fast_enable`, `fast_disable`, `fast_bench`, `fast_report`, `fast_status`). Never copy raw upstream skill packs globally and never activate on generic requests mentioning "fast", "speed" or "profile". Activate ONLY when the router explicitly chooses `perf-hotpath-rust`.

## Preconditions

- Repository profile is NOT `docs` or `infra`.
- Request explicitly targets profiling a proven CPU bottleneck or porting a hotspot function to Rust (`fast-anything` or `rust` + `hotspot`/`bottleneck`/`port`/`benchmark`).
- Check toolchain availability first with `python scripts/readiness.py --tools --json` (`cargo`, `rustc`, `fast-anything`).
- Serialize build and benchmark commands with concurrency 1 via `heavy_job` lock (`scripts/resources.py`).

## 6-step replay-verified workflow

1. **Profile first**: measure the existing implementation under a realistic workload and identify the exact hotspot function and its time/memory share. Do not guess where the bottleneck sits.
2. **Capture deterministic replay fixtures**: record representative inputs and exact outputs (boundary cases, empty inputs, Unicode, errors) into a local temporary/ignored directory (`*.replay.json` or `.fast/`). Never record secrets, credentials or user PII.
3. **Implement minimal Rust port**: port only the hot function (FFI, PyO3, N-API or CLI boundary) behind an adapter keeping the caller signature identical and preserving clean pure-language fallback if Rust compilation is unavailable.
4. **Verify 100% replay equivalence**: run the recorded replay corpus against both the baseline and the Rust port. Abort and reject the port on any single output, error-type or rounding mismatch.
5. **Benchmark fairly**: run repeated warm and cold benchmarks comparing full pipeline throughput (including boundary serialization cost), serialized via `heavy_job` lock so background jobs do not skew timings.
6. **Keep or roll back**: keep the Rust port ONLY if behavioral equivalence is 100% AND end-to-end speedup exceeds serialization and maintenance overhead. Otherwise revert cleanly to baseline.

## Artifact and secret hygiene

- Never commit `.fast/`, `fast/target/`, `target/` build outputs or `*.replay.json` captures to Git (`hooks/guard.py` and `hooks/secret_scan.py` enforce this).
- Remove temporary replay traces once verification evidence is summarized.
