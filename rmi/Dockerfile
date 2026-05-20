# ── Cliente Administrador (RMI) ───────────────────────────────────────────────
FROM python:3.11-slim

LABEL description="Cliente administrador RMI"

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY admin_client.py .

ENV RMI_HOST=server
ENV RMI_PORT=9100

CMD ["python", "-u", "admin_client.py", "--host", "server", "--port", "9100"]
