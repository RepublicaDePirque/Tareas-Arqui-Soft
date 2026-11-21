FROM python:3.11-slim
WORKDIR /app
COPY log_service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY proto/ proto/
RUN python -m grpc_tools.protoc -I proto --python_out=. --grpc_python_out=. proto/log.proto
COPY log_service/ .
VOLUME /data
EXPOSE 50051
CMD ["python", "server.py"]
