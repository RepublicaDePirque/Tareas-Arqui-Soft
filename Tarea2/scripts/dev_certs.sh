#!/usr/bin/env bash
# Certificado autofirmado para localhost, usado por ambas arquitecturas
# (v1 en https://localhost:8000, v2 en https://localhost:8443).
# Deja certs/localhost.{pem,key}; los compose montan ./certs en /certs.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p certs
openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
  -keyout certs/localhost.key -out certs/localhost.pem \
  -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
echo "Certificado generado en certs/localhost.{pem,key}"
