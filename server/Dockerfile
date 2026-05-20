# ── Servidor Central (TCP + RMI) ─────────────────────────────────────────────
FROM python:3.11-slim

LABEL maintainer="grupo1-sensores"
LABEL description="Servidor central TCP+RMI para monitoramento de temperatura"

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY tcp_server.py .

EXPOSE 9000 9100

CMD ["python", "-u", "tcp_server.py"]
