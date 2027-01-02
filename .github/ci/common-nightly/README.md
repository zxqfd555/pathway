# Integration Tests / common nightly

The workflow runs daily at 03:43 UTC on the default branch. To check an open PR,
choose **Actions → Integration Tests / common nightly → Run workflow**, keep the
default branch selected and enter the PR number. Review the PR before dispatching.
You can also use the GitHub CLI.

```bash
gh workflow run common-nightly-checks.yml -R pathwaycom/pathway -f pr=123
```

The build records the tested SHA in the run summary and packages one wheel
and the matching tests. Twelve parallel jobs use the workflow
branch's Docker configuration. Each job uploads its JUnit results. Dispatch
again to test a newer commit.

| Suite | Coverage |
| --- | --- |
| Monitoring | Local dashboard, license checks and OTLP collectors. Without a key, only the dashboard and the missing-license check run. |
| Stdlib | The full memory test and the Qdrant tests on an internal Docker network. The existing Qdrant tests are marked `xfail`. |
| Iceberg | A REST catalog with PostgreSQL for metadata. The suite requires a key. Local cases use no AWS credentials or S3 cleanup. |
| Airbyte | File and GitHub connectors with access to PyPI and GitHub. The GitHub tests use a dummy token. No Cloud Run jobs are created. |
| Common | The full suite, including persistence, scaling, multiple machines, Delta Lake and the CLI repository test. |
| DB connectors | Local databases, emulators, embedded vector stores and Debezium. One runner starts and removes each group in turn. |
| S3 | S3 and MinIO readers, streaming, metadata, profiles, temporary credentials and recovery on a local MinIO container. |
| Wordcount | Daily backfills, crash recovery on disk, MinIO and Azurite, prefix and harness tests, plus a rotating selection from the full matrix. |
| Google Drive | The full Drive suite against Backlot, including shortcuts, pagination, parallel downloads and retries. |
| XPack | MCP server and authentication tests, plus the Hugging Face tokenizer splitter. Without a license, the splitter and MCP configuration check still run. |
| XPack models | CPU inference with E5, GPT-2 and TinyLlama. Each test runs in its own process to release model memory. |
| XPack parsers | Unstructured, Docling, PaddleOCR and pypdf. Backlot serves a synthetic ten-page PDF. |

Monitoring, Iceberg, common, DB connectors, wordcount and the MCP job receive
`PATHWAY_LICENSE_KEY` on scheduled runs and PRs from the same repository.
Fork PRs run without secrets. The workflow reports the Iceberg skip in the
run summary when the key is unavailable.
The `--integration-light` flag skips AWS Glue, Cloud Run and S3 region discovery on AWS.
Regular pytest runs still include them.

The DB connectors job uses a separate Compose stack and a 120-minute timeout.
Each group writes its own JUnit report. The runner removes the group's
containers and volumes before starting the next group, even if tests fail.
PostgreSQL creates a one-day CA and server certificate for `postgres-tls`
at startup. Only the public CA certificate is mounted in the tests.

With the existing Pathway license, the job runs every file except
`test_neondb.py`, which needs a real Neon project and API key. Atlas Local,
DynamoDB Local and Pinecone Local use no cloud credentials. The tests skip
sparse indexes unsupported by Pinecone Local. Milvus Lite runs in process.
The last group builds a CPU image with LEANN and the public Contriever model.
Without a license the job runs PostgreSQL and MongoDB writer tests,
including PostgreSQL TLS, SQL argument checks, Milvus type checks, Atlas Local
and Debezium.

S3 runs on an internal Docker network with two disposable buckets. The job
uses only local test credentials, including for bucket cleanup. It receives
no AWS profile or Pathway license, so pytest skips the Delta Lake cases.

Wordcount runs sequentially on one runner with a 120-minute job timeout.
The shared wheel build runs separately. Every night includes 20 tests.

- Static and streaming filesystem backfills with three batches of five million rows.
- Three recovery cases on disk, MinIO and Azurite. Each interrupts the engine
  ten times after 24–36 seconds and checks for at least two distinct nonzero
  restored offsets.
- Six Azure prefix regressions and nine harness tests.

The job also runs every fifteenth remaining backfill and recovery case in
pytest collection order. With a license, each night runs 29 or 30 tests.
Without one, the job uses input persistence and runs 24 or 25 tests. Over
15 consecutive UTC dates the selection covers all 166 cases with a license
or all 92 eligible cases without one, assuming an unchanged matrix.

MinIO and Azurite use disposable local credentials.
The wordcount container also uses the default network for license validation.
On the internal network, the Azure account hostname resolves to Azurite.
Azurite generates a one-day TLS certificate for that hostname at startup.
The wordcount container mounts the public certificate. The private key
stays inside Azurite.

Google Drive runs on the internal Docker network. Backlot imports synthetic
files and folders at startup and issues a disposable service account. The
tests use the Google SDK with local OAuth and Drive endpoints. They need no
Google secrets or Pathway license. The Backlot image omits `size` on shortcuts
to match the [Drive API](https://developers.google.com/workspace/drive/api/reference/rest/v3/files).
Outside Compose, leave `GDRIVE_BACKLOT_URL` unset to test against Google Drive
with your usual `credentials.json`.

The three XPack jobs use separate Docker targets. They download public models
and tokenizer data without a Hugging Face token. The parser job connects to
Backlot on the internal network and uses the public network for downloads.
The model job selects only Sentence Transformer and Hugging Face pipeline
tests. Tests that call OpenAI, including those via LiteLLM, stay out of this
workflow. No OpenAI API key is needed.

Common runs without `--integration-light` so it also covers the slow scenarios.
The CLI test runs a pinned revision of the Airbyte example, reads public commits
and writes to a local Delta table. It uses the job's read-only GitHub token as
`GITHUB_PERSONAL_ACCESS_TOKEN` when the license is available. No personal token
secret is needed in Actions. Without a license, pytest skips the CLI repository
test and the other licensed cases.

## Run locally

Put a single Linux x86-64 wheel compatible with Python 3.11 in `dist/`.
Export `PATHWAY_LICENSE_KEY` for Iceberg and full coverage of monitoring, common,
DB connectors, wordcount and MCP.
The local CLI repository test also needs `GITHUB_PERSONAL_ACCESS_TOKEN` with
read access to public repositories.
Run from the repository root and replace `stdlib` with `monitoring`, `iceberg`,
`airbyte`, `common`, `s3`, `wordcount`, `gdrive`, `xpack`,
`xpack-models` or `xpack-parsers`.

```bash
export COMPOSE_FILE=.github/ci/common-nightly/compose.yml
mkdir -p test-results
docker compose run --rm --build stdlib
docker compose down --volumes --remove-orphans
```

For DB connectors, use the same wheel and run the groups from the repository root.

```bash
bash .github/ci/common-nightly/db-connectors/run.sh
```

Wordcount picks the rotation day from the UTC date and prints it at startup.
To repeat a selection locally, use the same license setting and set
`WORDCOUNT_DAY` to the number from the log (1 through 15).

```bash
WORDCOUNT_DAY=1 docker compose run --rm --build wordcount
docker compose down --volumes --remove-orphans
```
