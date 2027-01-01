#!/bin/bash
# Provision host-only credentials. Share only the public .cer file.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
if [[ -L .env.compose || ( -e .env.compose && ! -f .env.compose ) ]]; then
  echo "Expected .env.compose to be a regular file." >&2
  exit 1
fi
ip=${1:-$(/usr/sbin/ipconfig getifaddr en0 || true)}
if ! [[ "$ip" =~ ^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.) ]] ||
   ! /sbin/ifconfig | awk '$1=="inet" {print $2}' | grep -Fxq "$ip"; then
  echo "Pass this Mac's private IPv4 address as the first argument." >&2
  exit 1
fi
mkdir -p data .local/runtime
cd .local
if [[ ! -e root.key && ! -e root.pem ]]; then
  openssl req -x509 -newkey rsa:3072 -nodes -days 1825 -sha256 \
    -subj '/CN=VBert Local Root' -keyout root.key -out root.pem \
    -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' \
    -addext 'keyUsage=critical,keyCertSign,cRLSign'
fi
openssl x509 -in root.pem -outform DER -out VBert.cer
tmp=$(mktemp -d ./issue.XXXXXX)
openssl req -new -newkey rsa:2048 -nodes -subj "/CN=$ip" \
  -keyout "$tmp/server.key" -out "$tmp/request.csr"
cat > "$tmp/extensions" <<CONFIG
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=IP:$ip
CONFIG
openssl x509 -req -in "$tmp/request.csr" -CA root.pem -CAkey root.key \
  -set_serial "0x$(openssl rand -hex 16)" -days 180 -sha256 \
  -extfile "$tmp/extensions" -out "$tmp/server.crt"
openssl verify -purpose sslserver -verify_ip "$ip" -CAfile root.pem "$tmp/server.crt"
mv "$tmp/server.key" "$tmp/server.crt" runtime/
unlink "$tmp/request.csr"
unlink "$tmp/extensions"
rmdir "$tmp"
printf 'VBERT_IP=%s\nVBERT_UID=%s\nVBERT_GID=%s\n' "$ip" "$(id -u)" "$(id -g)" > ../.env.compose
echo "https://$ip:8443/"
