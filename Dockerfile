FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001:10001 /data
COPY *.py ./
COPY Spulenwerk-NFC-1.1.0.apk ./
COPY static ./static
ENV DATA_DIR=/data PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
EXPOSE 8080 8443 42100/udp 2021/udp 1990/udp
CMD ["uvicorn","main:app","--host","0.0.0.0","--no-access-log"]
