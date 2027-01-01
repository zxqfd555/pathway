#!/bin/bash
set -eu

sql() {
    /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "$MSSQL_SA_PASSWORD" -C -b "$@"
}

sql -Q "IF DB_ID('testdb') IS NULL CREATE DATABASE testdb"
sql -d testdb -Q "IF (SELECT is_cdc_enabled FROM sys.databases WHERE name='testdb') = 0 EXEC sys.sp_cdc_enable_db"

# SELECT 1 succeeds before SQL Server Agent can create CDC jobs. Prepare
# both jobs before the first test enables CDC on a table.
for attempt in {1..60}; do
    if sql -d testdb -Q "
        IF NOT EXISTS (SELECT 1 FROM msdb.dbo.sysjobs WHERE name = N'cdc.testdb_capture')
            EXEC sys.sp_cdc_add_job @job_type=N'capture', @pollinginterval=0;
        IF NOT EXISTS (SELECT 1 FROM msdb.dbo.sysjobs WHERE name = N'cdc.testdb_cleanup')
            EXEC sys.sp_cdc_add_job @job_type=N'cleanup';"; then
        exit 0
    fi
    echo "Waiting for SQL Server Agent to accept CDC jobs ($attempt/60)"
    sleep 2
done
exit 1
