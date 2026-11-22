FROM python:3.11-slim
WORKDIR /app
COPY shortener_v2/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common/ common/
COPY shortener_v2/ shortener_v2/
WORKDIR /app/shortener_v2
EXPOSE 8443
# Certificados montados en /certs (ver docker-compose.v2.yml)
CMD ["python", "main.py"]
