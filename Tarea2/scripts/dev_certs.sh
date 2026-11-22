#!/usr/bin/env bash
# TODO(Integrante C): PROVISORIO. Certificado autofirmado para localhost; reemplazar
# por el script/certificados definitivos de ambas arquitecturas (mismas rutas o
# actualizar SSL_CERTFILE / SSL_KEYFILE).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p certs
openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
  -keyout certs/localhost.key -out certs/localhost.pem \
  -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
echo "Certificado generado en certs/localhost.{pem,key}"
