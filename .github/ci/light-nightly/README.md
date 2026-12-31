# Integration Tests / light nightly

The workflow runs daily at 03:43 UTC on the default branch. To check an open PR,
choose **Actions → Integration Tests / light nightly → Run workflow**, keep the
default branch selected and enter the PR number. Review the PR before dispatching.
You can also use the GitHub CLI.

```bash
gh workflow run light-nightly-checks.yml -R pathwaycom/pathway -f pr=123
```

The build records the tested SHA in the run summary and packages one wheel
and the matching tests. Seven parallel jobs use the workflow branch's Docker
configuration. Each suite that runs uploads its own JUnit report. Dispatch
again to test a newer commit.

| Suite | Coverage |
| --- | --- |
| Monitoring | Local dashboard, license checks and OTLP collectors. Without a key, only the dashboard and the missing-license check run. |
| Stdlib | The full memory test and the Qdrant tests on an internal Docker network. The existing Qdrant tests are marked `xfail`. |
| Iceberg | A REST catalog with PostgreSQL for metadata. The suite requires a key. Local cases use no AWS credentials or S3 cleanup. |
| Airbyte | File and GitHub connectors with access to PyPI and GitHub. The GitHub tests use a dummy token. No Cloud Run jobs are created. |
| Common | The full suite, including persistence, scaling, multiple machines, Delta Lake and the CLI repository test. |
| S3 | S3 and MinIO readers, streaming, metadata, profiles, temporary credentials and recovery on a local MinIO container. |
| Google Drive | The full Drive suite against Backlot, including shortcuts, pagination, parallel downloads and retries. |

Only monitoring, Iceberg and common receive `PATHWAY_LICENSE_KEY`, and only on scheduled
runs and PRs from the same repository. Fork PRs run without secrets. The workflow
reports the Iceberg skip in the run summary when the key is unavailable.
The `--integration-light` flag skips AWS Glue, Cloud Run and S3 region discovery on AWS.
Regular pytest runs still include them.

S3 runs on an internal Docker network with two disposable buckets. The job
uses only local test credentials, including for bucket cleanup. It receives
no AWS profile or Pathway license, so pytest skips the Delta Lake cases.

Google Drive runs on the internal Docker network. Backlot imports synthetic
files and folders at startup and issues a disposable service account. The
tests use the Google SDK with local OAuth and Drive endpoints. They need no
Google secrets or Pathway license. The Backlot image omits `size` on shortcuts
to match the [Drive API](https://developers.google.com/workspace/drive/api/reference/rest/v3/files).
Outside Compose, leave `GDRIVE_BACKLOT_URL` unset to test against Google Drive
with your usual `credentials.json`.

Common runs without `--integration-light` so it also covers the slow scenarios.
The CLI test runs a pinned revision of the Airbyte example, reads public commits
and writes to a local Delta table. It uses the job's read-only GitHub token as
`GITHUB_PERSONAL_ACCESS_TOKEN` when the license is available. No personal token
secret is needed in Actions. Without a license, pytest skips the CLI repository
test and the other licensed cases.

## Run locally

Put a single Linux x86-64 wheel compatible with Python 3.11 in `dist/`.
Export `PATHWAY_LICENSE_KEY` to run Iceberg and all cases in monitoring and common.
The local CLI repository test also needs `GITHUB_PERSONAL_ACCESS_TOKEN` with
read access to public repositories.
Run from the repository root and replace `stdlib` with `monitoring`, `iceberg`,
`airbyte`, `common`, `s3` or `gdrive` to select another suite.

```bash
export COMPOSE_FILE=.github/ci/light-nightly/compose.yml
mkdir -p test-results
docker compose run --rm --build stdlib
docker compose down --volumes --remove-orphans
```
