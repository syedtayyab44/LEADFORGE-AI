# LEADFORGE Polyglot Intelligence Layer

This is a set of small, independently testable components around one evidence
contract. It is not a rewrite of the FastAPI application into ten runtimes.

## Language responsibilities

| Language | Responsibility | Current status |
| --- | --- | --- |
| Python | API, orchestration, crawling, persistence, verification | Active runtime |
| Blood | Deterministic scoring implementation | Isolated package; CI-tested |
| Rust | Safe scoring reference library | Implemented with unit tests |
| C++ | Native scoring kernel for batch workloads | Implemented; CI compile/run |
| JavaScript | Browser/client scoring helpers | Implemented; CI-tested |
| R | Export analytics and reporting | Implemented; CI-tested |
| Julia | Stable top-N review batch selection | Implemented; CI-tested |
| Java | Typed scoring component for JVM services | Implemented; CI-tested |
| Scala | Stable ranking/aggregation for JVM batch jobs | Implemented; CI-tested |
| Common Lisp | Symbolic scoring rules | Implemented; CI-tested |
| Prolog | Explainable rule predicates | Implemented; CI-tested |
| Mojo | Potential accelerator kernel | Experimental source; compiler not yet available in CI |
| Neuralese | Compact representation research | Specification only |
| Gibberlink | Opt-in audio protocol research | Specification only |

## Shared scoring contract

- Reachable official website: +35.
- Official-site email with valid syntax and MX: +30.
- Phone published on official site: +15.
- Retained public source: +10.
- Official contact/about page checked: +10.
- Clamp score to 0..100.
- A domain MX record is not proof that a mailbox exists or is deliverable.
- Opportunity score remains separate from evidence score and is not a revenue prediction.

## Execution and integration policy

The Python API remains authoritative for persisted lead records. Native/JVM/statistical
modules are batch or analysis components, not alternate databases. Cross-language
results must be compared against the Python/Blood reference before production routing.
CI compiles and tests the supported toolchains. Mojo is not reported as passing until
a pinned compiler is available. Neuralese and Gibberlink are research/protocol concepts,
not general-purpose programming languages; their specifications do not claim a working
runtime.

## Run locally

- Rust: `cargo test --manifest-path polyglot/rust/Cargo.toml`
- C++: `c++ -std=c++17 -O2 polyglot/cpp/scoring.cpp -o /tmp/leadforge-score`
- JavaScript: `node polyglot/javascript/scoring.test.mjs`
- Java: `javac polyglot/java/LeadScoring.java`
- Scala: `scala polyglot/scala/LeadAnalytics.scala -- 12 82 55 91 43`
- R: `Rscript polyglot/r/lead_analytics.R polyglot/r/fixture.csv`
- Julia: `julia polyglot/julia/batch_optimizer.jl 3 12 82 55 91 43`
- Prolog: `swipl -q -g run_tests -t halt polyglot/prolog/lead_rules.pl`
- Lisp: `sbcl --script polyglot/lisp/lead-rules.lisp`
- Blood: see [../blood/README.md](../blood/README.md)
