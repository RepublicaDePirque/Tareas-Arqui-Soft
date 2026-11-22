FROM python:3.11-slim
WORKDIR /app
COPY shortener_v1/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY proto/ proto/
RUN mkdir shortener_v1 && python -m grpc_tools.protoc -I proto --python_out=shortener_v1 --grpc_python_out=shortener_v1 proto/log.proto
COPY common/ common/
COPY shortener_v1/ shortener_v1/
WORKDIR /app/shortener_v1
EXPOSE 8000
# Certificados montados en /certs (ver docker-compose.yml)
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", \
     "--ssl-certfile", "/certs/localhost.pem", "--ssl-keyfile", "/certs/localhost.key"]
