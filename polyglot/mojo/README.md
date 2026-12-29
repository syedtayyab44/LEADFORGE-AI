# Mojo acceleration prototype

Mojo is reserved for a future optional numeric kernel (bulk scoring / ranking) after
a supported compiler distribution and reproducible CI runner are available.

The initial kernel contract is:

- input: contiguous integer evidence vectors and a batch limit;
- output: bounded 0..100 scores and stable descending rank indices;
- no network access, scraping, or contact-data enrichment;
- Python/Rust remain the reference implementations until parity tests pass.

This directory intentionally does not claim a compiled Mojo implementation. Mojo
toolchain access and version pinning must be established before shipping executable
Mojo code; CI must not silently skip a missing compiler and call that a pass.
