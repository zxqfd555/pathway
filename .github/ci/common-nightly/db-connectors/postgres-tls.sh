#!/bin/bash
set -eu

# Only the public CA certificate crosses the container boundary.
umask 077
tls=$(mktemp -d)
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=Pathway-test-CA \
    -addext basicConstraints=critical,CA:TRUE -keyout "$tls/ca.key" -out "$tls/ca.crt"
openssl req -newkey rsa:2048 -nodes -subj /CN=postgres-tls \
    -keyout "$tls/server.key" -out "$tls/server.csr"
openssl x509 -req -days 1 -in "$tls/server.csr" -CA "$tls/ca.crt" \
    -CAkey "$tls/ca.key" -CAcreateserial -out "$tls/server.crt" \
    -extfile <(printf 'subjectAltName=DNS:postgres-tls\nextendedKeyUsage=serverAuth\n')
install -m 644 "$tls/ca.crt" /ca/ca.crt
cat > "$tls/pg_hba.conf" <<'HBA'
local all all trust
hostssl all all all scram-sha-256
hostnossl all all all reject
HBA
chown postgres:postgres "$tls" "$tls"/server.{key,crt} "$tls/pg_hba.conf"
umask 022
exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file="$tls/server.crt" \
    -c ssl_key_file="$tls/server.key" -c hba_file="$tls/pg_hba.conf" -c wal_level=logical
