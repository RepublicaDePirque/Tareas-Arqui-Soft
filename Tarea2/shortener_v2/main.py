"""Arranca la v2 con HTTPS. Certificados por variables de entorno."""
import os

import uvicorn

# Generados por scripts/dev_certs.sh.
CERT = os.getenv("SSL_CERTFILE", "certs/localhost.pem")
KEY = os.getenv("SSL_KEYFILE", "certs/localhost.key")

if __name__ == "__main__":
    uvicorn.run(
        "app:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8443")),
        ssl_certfile=CERT,
        ssl_keyfile=KEY,
    )
