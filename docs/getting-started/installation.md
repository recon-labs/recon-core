# Installation

Recon Core is pre-alpha. Use the source checkout for local evaluation. Python 3.11 or newer is required; see pyproject.toml for package metadata.

## Install from source

Use a POSIX shell on Linux or macOS:

```bash
git clone https://github.com/recon-labs/recon-core.git
cd recon-core
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[duckdb]'
recon --version
```

The DuckDB extra enables the current in-core local adapter for supported SQL rendering and execution. For parser/compiler work without the local adapter, use python -m pip install -e . from the repository root. Contributors can install the development and DuckDB extras together with python -m pip install -e '.[dev,duckdb]'. See [CONTRIBUTING.md](../../CONTRIBUTING.md).

A published package installation is not required for this workflow. Do not assume registry availability from the package name. Separate external production adapters are planned; names such as recon-postgres, recon-mysql, recon-snowflake and recon-bigquery are illustrative future package names, not available adapter claims.

## Initialize and evaluate

```bash
recon init orders_demo
```

Run the [local synthetic example](../../README.md#try-it-locally) in a fresh project directory. The [Quickstart](quickstart.md) explains project configuration and generated artifacts.

Keep local connection profiles, credentials, database files and generated outputs under target/, reports/ and state/ out of version control. Current run execution does not generate evidence or durable run results.
