#!/usr/bin/env bash
# Run from the repository root with the wheel in dist/.
set -euo pipefail

dir=.github/ci/common-nightly/db-connectors
export COMPOSE_FILE="$dir/compose.yml"
db=integration_tests/db_connectors
mkdir -p test-results
failed=0

cleanup() {
    docker compose down --volumes --remove-orphans
}
trap cleanup EXIT

# Each group gets fresh databases. Keep running independent groups after a
# failure, but retain a failing exit status and a separate JUnit report.
run_group() {
    local group=$1 workers=$2 runner=tests error=''
    local -a services images
    read -ra services <<< "$3"
    shift 3
    echo "::group::db-connectors / $group"

    if [[ "$group" == leann ]]; then
        runner=leann
        docker compose build leann
    fi
    if (( ${#services[@]} )) && ! docker compose up -d --wait --wait-timeout 240 "${services[@]}"; then
        error="service startup failed"
    elif [[ "$group" == mssql ]] && ! docker compose exec -T mssql bash < "$dir/mssql-init.sh"; then
        error="CDC setup failed"
    elif ! docker compose run --rm --no-deps "$runner" -n "$workers" --dist worksteal \
        --junitxml="/test-results/db-connectors-$group.xml" "$@"; then
        error="pytest failed"
    fi
    if [[ -n "$error" ]]; then
        echo "::error::db-connectors / $group / $error"
        failed=1
        docker compose logs --tail 80
    fi
    cleanup
    # A hosted runner cannot keep every database image alongside the wheel
    # and LEANN model. Leave the local developer's Docker cache untouched.
    if [[ "${DB_REMOVE_IMAGES:-}" == true && ${#services[@]} -gt 0 ]]; then
        mapfile -t images < <(docker compose config --images "${services[@]}")
        if (( ${#images[@]} )); then
            docker image rm "${images[@]}" || echo "Some service images are still in use"
        fi
    fi
    echo "::endgroup::"
}

docker compose build tests
if [[ -n "${PATHWAY_LICENSE_KEY:-}" ]]; then
    run_group postgres 4 "postgres postgres-tls pgvector" "$db"/test_postgres*.py
    run_group mysql 4 "mysql mysql-local-infile" "$db"/test_mysql*.py
    run_group mssql 4 "mssql" "$db"/test_mssql*.py
    run_group mongodb 3 "mongodb" "$db"/test_mongodb{,_nested_schema,_parsing}.py
    run_group search 3 "elasticsearch" "$db/test_elasticsearch"*.py
    run_group analytics 3 "clickhouse questdb dynamodb" "$db"/test_{clickhouse*,questdb,dynamodb}.py
    run_group vector 3 "chroma qdrant weaviate pinecone" "$db"/test_{chroma,qdrant,weaviate,pinecone}.py
    run_group milvus 2 "" "$db"/test_milvus*.py
else
    if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
        echo "DB connectors ran the unlicensed subset because no Pathway key was available." >> "$GITHUB_STEP_SUMMARY"
    fi
    # Some write tests also read back via licensed CDC.
    run_group postgres 4 "postgres postgres-tls pgvector" "$db/test_postgres.py" -k \
        "(test_psql_write or test_psql_output or test_init_ or test_psql_json_datetimes or \
          test_psql_external_diff_column or test_pgvector or test_tls_ or test_psql_connection_string or \
          test_psql_replication_connection_string or test_psql_augment_postgres_settings or test_psql_copy_writer) \
         and not (test_psql_write_str_to_uuid_column or test_psql_write_datetime_naive_to_date_column or \
                  test_psql_write_duration_to_non_default_column_type)"
    run_group mysql 0 "" "$db/test_mysql.py" -k "rejects_metadata_column_collision or allows_metadata_column_name"
    run_group mssql 0 "mssql" "$db/test_mssql.py" -k \
        "test_mssql_snapshot_rejects or test_mssql_write_rejects or test_mssql_write_stream_mode_reserved or \
         test_mssql_read_rejects_none_schema_name"
    run_group mongodb 2 "mongodb" "$db/test_mongodb.py" -k \
        "(test_mongodb_stream_of_changes or test_mongodb_snapshot or test_mongodb_write) and not preserves_retractions"
    run_group milvus 0 "" "$db/test_milvus_types.py" -k raises_clear_error
fi

# Atlas Local includes mongot. Keep it isolated and use one pytest process.
run_group atlas 0 "mongodb-atlas" "$db/test_mongodb_atlas.py"
run_group debezium 2 "postgres mongodb kafka debezium" "$db/test_debezium.py"
if [[ -n "${PATHWAY_LICENSE_KEY:-}" ]]; then
    run_group leann 0 "" "$db/test_leann.py"
fi
exit "$failed"
