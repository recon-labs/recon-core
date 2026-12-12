<h1>
  <img src="assets/recon-core-logo.png" alt="Recon Core logo" width="48" align="middle"> Recon Core
</h1>
<p align="center">Open-source Reconciliation as Code for source-target data equivalence.</p>
<p align="center">
  <img alt="Status" src="https://img.shields.io/badge/status-pre--alpha-orange">
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-blue">
  <img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-blue">
  <img alt="CI" src="https://github.com/recon-labs/recon-core/actions/workflows/ci.yml/badge.svg">
</p>
<p align="center"><a href="#try-it-locally">Try it locally</a> · <a href="#how-it-works">How it works</a> · <a href="#documentation">Documentation</a></p>

<p align="center"><img src="assets/recon-editorial-hero.jpg" alt="Your pipeline succeeded. Did your data? Define equivalence. Compile explicit checks. Run locally." width="100%"></p>

Recon Core lets you define what two data outputs should agree on in a versioned YAML contract, compile that contract into explicit checks, and run those checks. The goal is repeatable, inspectable reconciliation rather than one-off comparisons.

**Current scope:** local, same-context DuckDB base tables. The compiler, supported check execution, and a versioned local run-result snapshot, opt-in offline HTML reports and bounded CSV failure details are available in pre-alpha; retained run history and cross-system execution are planned. Evaluate with synthetic data, not production workloads.

## Matching totals can hide differences

Imagine comparing the output of a transformation before and after a change. Both versions contain four orders, the same order IDs and $500 in total revenue. The regional totals disagree.

<p align="center"><img src="assets/recon-equivalence-example.svg" alt="Synthetic comparison: both totals are $500; East is $300 versus $320 and West is $200 versus $180." width="100%"></p>

| Declared comparison | Source | Target |
| --- | ---: | ---: |
| Row count | 4 | 4 |
| Total revenue | $500 | $500 |
| East revenue | $300 | $320 |
| West revenue | $200 | $180 |

A total alone cannot establish equivalence at every relevant grain. Recon makes the comparisons you intend to perform explicit. Passing declared checks is not proof of properties you did not check.

## Try it locally

Use Python 3.11 or newer and a POSIX shell (Linux or macOS). The following example installs from source, creates a fresh project and uses two fictional tables in one local DuckDB file. It needs no warehouse credentials.

```bash
git clone https://github.com/recon-labs/recon-core.git
cd recon-core
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[duckdb]'
recon --version
cd "$(mktemp -d)"
recon init orders_demo
cd orders_demo
cp connections/profiles.yml.example connections/profiles.yml
export RECON_DUCKDB_PATH="$PWD/demo.duckdb"
```

Create the synthetic data. The connection is closed before Recon executes its read-only checks.

```python
import os
import duckdb

with duckdb.connect(os.environ["RECON_DUCKDB_PATH"]) as db:
    db.execute("CREATE SCHEMA qa")
    db.execute("""CREATE TABLE qa.source_orders AS SELECT * FROM (VALUES
        (1, 'East', 10000), (2, 'East', 20000),
        (3, 'West', 15000), (4, 'West', 5000)
    ) AS t(order_id, region, revenue_cents)""")
    db.execute("""CREATE TABLE qa.target_orders AS SELECT * FROM (VALUES
        (1, 'East', 12000), (2, 'East', 20000),
        (3, 'West', 13000), (4, 'West', 5000)
    ) AS t(order_id, region, revenue_cents)""")
```

Save the Python snippet as `seed_demo.py` in the new project and run `python seed_demo.py` once. Add `demo.duckdb*` to the local project's `.gitignore` if you version the demo. Never use this fixture script on existing databases.

Save the following as `contracts/orders_equivalence.yml`:

```yaml
version: 1
name: orders_equivalence
source:
  connection: warehouse
  relation: qa.source_orders
target:
  connection: warehouse
  relation: qa.target_orders
grain:
  keys: [order_id]
checks:
  use: [recon_core.basic_equivalence]
metrics:
  - name: total_revenue
    type: sum
    column: revenue_cents
    tolerance: 0
  - name: revenue_by_region
    type: sum
    column: revenue_cents
    group_by: [region]
    tolerance: 0
```

The amounts use integer cents. The explicit zero tolerance requires equal sums. The built-in pack expands into row count and missing, extra, null and duplicate key checks; the two named metrics add global and grouped SUM comparisons.

```bash
recon parse
recon compile --render-sql
recon run
```

Inspect `target/compiled_checks/orders_equivalence.yml` and the optional SQL under `target/compiled_sql/` to see the compiled intent. The expected run outcome for this fixture is a check failure (exit 1): the global total and keys agree, but the grouped SUM does not. The CLI currently reports a run summary and diagnostics, not a table of individual check results or raw mismatched values. A compile success is not a run success.

To test the passing case, correct only the fictional target table outside Recon:

```python
import os
import duckdb

with duckdb.connect(os.environ["RECON_DUCKDB_PATH"]) as db:
    db.execute("UPDATE qa.target_orders SET revenue_cents = 10000 WHERE order_id = 1")
    db.execute("UPDATE qa.target_orders SET revenue_cents = 15000 WHERE order_id = 3")
```

Save as `correct_demo.py`, run `python correct_demo.py`, then run `recon run` again. The expected outcome is a passing run for the declared comparisons. Read the run status and diagnostics, not just the exit code: warnings and skipped runs can also return zero.

| Synthetic example | Check outcomes | CLI exit |
| --- | --- | ---: |
| Before correction | 8 pass; grouped SUM fails | `1` |
| After correction | All 9 pass | `0` |

The check counts summarize the declared comparisons; they are not a transcript of the CLI output.

## How it works

| Stage | Responsibility |
| --- | --- |
| Define | Declare source and target, comparison keys, check packs and metrics in a contract. |
| Parse | Validate authored resources and generate a manifest. |
| Compile | Expand supported intent into explicit typed check plans; optionally render supported adapter SQL. |
| Run | Load compiled artifacts, evaluate admitted checks and return run status and diagnostics. |

Recon compares declared outputs, not inferred business meaning. Columns are metadata, metrics compile into checks, and check-pack expansion is visible. Unsupported intent is rejected or reported as non-executable rather than silently treated as passing. Recon is not an ingestion, transformation, generic data quality or automatic repair tool.

Version the authored contract. Keep generated artifacts local and recompile after changing the contract: `recon run` does not reparse or recompile it.

## Supported today

| Capability | Availability |
| --- | --- |
| YAML contracts, manifest and compiled check plans | Implemented for supported compiler scope |
| Optional DuckDB SQL rendering | Implemented for supported relation-backed typed plans |
| Row-count and grain-key safety checks | Local DuckDB, same context |
| Explicit scalar and grouped SUM with absolute numeric tolerance | Local DuckDB, same context |
| Run lifecycle and optional deadline | Implemented, cooperative cancellation |
| Versioned local JSON run-result snapshot | Implemented (v2) at configured `target-path/run_results.json` |
| Offline HTML reports and bounded CSV failure details | Implemented, opt-in via [evidence settings](docs/user-guide/evidence.md) |
| Retained run history index | Planned |
| Cross-system and query endpoint execution, row-level value checks, broader policies and CDC | Planned |

Current execution requires a regular database file within the project, without retained sidecars, and verified base tables in one DuckDB context. Close conflicting writable connections. Recon opens fresh owned read-only transactions for eligible checks; the entire run is not one globally consistent snapshot. Views, in-memory, attached, external and outside-project data are outside the current run scope.

Adaptive local resource settings do not establish a hard physical resource limit. There is no default file-size cap; an optional authored footprint ceiling can restrict admission. `recon run --timeout-seconds 60` requests an invocation deadline; cancellation is cooperative, cleanup may take longer, and no retry occurs automatically. See the [CLI guide](docs/user-guide/cli.md) for resource, result and exit semantics.

## Documentation

- [Quickstart](docs/getting-started/quickstart.md) and [installation](docs/getting-started/installation.md)
- [Equivalence contracts](docs/user-guide/equivalence-contracts.md) and [core concepts](docs/framework/core-concepts.md)
- [CLI guide](docs/user-guide/cli.md) and [compatibility](docs/compatibility/README.md)
- [Roadmap](docs/planning/roadmap.md) and [architecture decisions](docs/decisions/README.md)

## Contributing

Feedback and reproducible synthetic examples are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for development and validation instructions, and [issues](https://github.com/recon-labs/recon-core/issues) to report a problem.

Keep credentials, `connections/profiles.yml`, `.env`, generated artifacts, local databases and customer data out of Git. See [SECURITY.md](SECURITY.md) for security reporting. Recon Core is licensed under [Apache-2.0](LICENSE).
