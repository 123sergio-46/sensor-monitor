"""
sensor_client.py
Simula um sensor de temperatura que envia leituras periódicas ao servidor TCP.

Uso:
    python sensor_client.py --id SENSOR_01 --host servidor --port 9000 --intervalo 2
"""

import socket
import json
import time
import random
import argparse
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("Sensor")


def gerar_temperatura(base: float, variacao: float) -> float:
    """Gera temperatura com variação aleatória em torno de um valor base."""
    return round(base + random.uniform(-variacao, variacao), 2)


def conectar(host: str, port: int, tentativas: int = 10, espera: float = 3.0):
    """Tenta conectar ao servidor com retentativas."""
    for i in range(tentativas):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect((host, port))
            log.info("Conectado ao servidor %s:%d", host, port)
            return s
        except ConnectionRefusedError:
            log.warning("Tentativa %d/%d: servidor indisponível. Aguardando %.1fs...", i+1, tentativas, espera)
            time.sleep(espera)
    raise RuntimeError(f"Não foi possível conectar a {host}:{port} após {tentativas} tentativas.")


def loop_envio(sensor_id: str, host: str, port: int, intervalo: float,
               temp_base: float, temp_var: float):
    """Loop principal: gera e envia leituras de temperatura."""
    conn = conectar(host, port)
    log.info("Sensor '%s' iniciado | Base=%.1f°C | Variação=±%.1f°C | Intervalo=%.1fs",
             sensor_id, temp_base, temp_var, intervalo)

    while True:
        try:
            temperatura = gerar_temperatura(temp_base, temp_var)
            payload = {
                "sensor_id":  sensor_id,
                "temperatura": temperatura,
                "timestamp":  datetime.now().isoformat(),
            }
            msg = json.dumps(payload) + "\n"
            conn.sendall(msg.encode("utf-8"))

            # Aguarda ACK do servidor
            resposta = conn.recv(256).decode("utf-8").strip()
            dados_resp = json.loads(resposta)
            if dados_resp.get("status") == "ok":
                log.info("Enviado: %.2f°C → ACK ok", temperatura)
            else:
                log.warning("Servidor retornou: %s", resposta)

        except (BrokenPipeError, ConnectionResetError, OSError):
            log.warning("Conexão perdida. Reconectando...")
            conn = conectar(host, port)
        except json.JSONDecodeError:
            log.warning("Resposta inválida do servidor.")

        time.sleep(intervalo)


def parse_args():
    p = argparse.ArgumentParser(description="Cliente Sensor de Temperatura")
    p.add_argument("--id",        default="SENSOR_01",  help="ID único do sensor")
    p.add_argument("--host",      default="server",     help="Host do servidor TCP")
    p.add_argument("--port",      type=int, default=9000, help="Porta TCP")
    p.add_argument("--intervalo", type=float, default=2.0, help="Intervalo de envio (s)")
    p.add_argument("--base",      type=float, default=25.0, help="Temperatura base (°C)")
    p.add_argument("--variacao",  type=float, default=5.0,  help="Variação aleatória (°C)")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    loop_envio(
        sensor_id=args.id,
        host=args.host,
        port=args.port,
        intervalo=args.intervalo,
        temp_base=args.base,
        temp_var=args.variacao,
    )
