# ── Cliente Sensor de Temperatura ────────────────────────────────────────────
FROM python:3.11-slim

LABEL description="Sensor de temperatura (cliente TCP)"

WORKDIR /app

COPY sensor_client.py .

# Variáveis de ambiente com valores padrão (sobrescritas no docker-compose)
ENV SENSOR_ID=SENSOR_01
ENV SERVER_HOST=server
ENV SERVER_PORT=9000
ENV INTERVALO=2
ENV TEMP_BASE=25
ENV TEMP_VARIACAO=5

CMD ["sh", "-c", "python -u sensor_client.py \
     --id $SENSOR_ID \
     --host $SERVER_HOST \
     --port $SERVER_PORT \
     --intervalo $INTERVALO \
     --base $TEMP_BASE \
     --variacao $TEMP_VARIACAO"]
