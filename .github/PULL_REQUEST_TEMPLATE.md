## Summary

- What changed and why?

## Affected Layers

- [ ] Tier L0 (Headless math / mesh / geostatistics / CRS)
- [ ] Tier L1 / L2 / L3 (Native bridge / Py2.7 sandbox / Private desktop UIA+MSAA)
- [ ] Control Plane (CaMeL IR / Ledger / MCP / CLI / SDK)
- [ ] `geo-icd/v2` Interchange
- [ ] Documentation / Packaging / CI

## Verification Checklist

- [ ] Headless unit tests pass (`pytest`)
- [ ] `git diff --check` is clean
- [ ] No vendor binaries, license files, or proprietary mine datasets added
- [ ] `hybrid` MCP tool surface stays `< 22,000` bytes
- [ ] `packaging/generate_sbom.py --check` reports `0 NOASSERTION` (if dependencies changed)
- [ ] Native changes re-verified with `benchmarks/run_dmine_bench.py` and `Doctor --iq-oq-pq` (on licensed Windows host)
