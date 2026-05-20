"""
tcp_server.py
Servidor TCP central que recebe dados de múltiplos sensores de temperatura.
Armazena leituras em memória e expõe via RMI (Pyro5) para consulta administrativa.
"""

import socket
import threading
import json
import logging
import time
from datetime import datetime
from collections import deque
import Pyro5.api
import Pyro5.server

# ── Configuração de logging ──────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("TCPServer")

# ── Armazenamento compartilhado (thread-safe via lock) ───────────────────────
data_lock = threading.Lock()
sensor_data: dict[str, deque] = {}   # sensor_id → deque de leituras (máx 100)
MAX_HISTORY = 100


def registrar_leitura(sensor_id: str, temperatura: float, timestamp: str):
    with data_lock:
        if sensor_id not in sensor_data:
            sensor_data[sensor_id] = deque(maxlen=MAX_HISTORY)
        sensor_data[sensor_id].append({
            "temperatura": temperatura,
            "timestamp": timestamp,
        })
    log.info("Sensor %s → %.2f°C @ %s", sensor_id, temperatura, timestamp)


# ── Objeto RMI exposto via Pyro5 ─────────────────────────────────────────────
@Pyro5.api.expose
class AdminInterface:
    """Interface RMI para consulta administrativa."""

    def listar_sensores(self):
        with data_lock:
            return list(sensor_data.keys())

    def obter_historico(self, sensor_id: str):
        with data_lock:
            if sensor_id not in sensor_data:
                return []
            return list(sensor_data[sensor_id])

    def obter_ultima_leitura(self, sensor_id: str):
        with data_lock:
            if sensor_id not in sensor_data or not sensor_data[sensor_id]:
                return None
            return sensor_data[sensor_id][-1]

    def obter_media(self, sensor_id: str):
        with data_lock:
            if sensor_id not in sensor_data or not sensor_data[sensor_id]:
                return None
            temps = [r["temperatura"] for r in sensor_data[sensor_id]]
            return round(sum(temps) / len(temps), 2)

    def obter_resumo_todos(self):
        resultado = {}
        with data_lock:
            for sid, leituras in sensor_data.items():
                if leituras:
                    temps = [r["temperatura"] for r in leituras]
                    resultado[sid] = {
                        "ultima": leituras[-1]["temperatura"],
                        "media": round(sum(temps) / len(temps), 2),
                        "min": round(min(temps), 2),
                        "max": round(max(temps), 2),
                        "total_leituras": len(leituras),
                        "ultimo_timestamp": leituras[-1]["timestamp"],
                    }
        return resultado

    def ping(self):
        return "pong"


# ── Handler de cada conexão TCP ──────────────────────────────────────────────
def handle_client(conn: socket.socket, addr):
    log.info("Sensor conectado: %s", addr)
    buffer = ""
    try:
        while True:
            chunk = conn.recv(4096).decode("utf-8")
            if not chunk:
                break
            buffer += chunk
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.strip()
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                    sensor_id  = payload["sensor_id"]
                    temperatura = float(payload["temperatura"])
                    timestamp  = payload.get("timestamp", datetime.now().isoformat())
                    registrar_leitura(sensor_id, temperatura, timestamp)
                    conn.sendall(b'{"status":"ok"}\n')
                except (json.JSONDecodeError, KeyError, ValueError) as e:
                    log.warning("Payload inválido de %s: %s", addr, e)
                    conn.sendall(b'{"status":"error","msg":"payload invalido"}\n')
    except ConnectionResetError:
        pass
    finally:
        conn.close()
        log.info("Sensor desconectado: %s", addr)


# ── Servidor TCP ─────────────────────────────────────────────────────────────
def iniciar_tcp(host="0.0.0.0", port=9000):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen(50)
    log.info("TCP escutando em %s:%d", host, port)
    while True:
        conn, addr = srv.accept()
        t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
        t.start()


# ── Servidor RMI (Pyro5) ─────────────────────────────────────────────────────
def iniciar_rmi(host="0.0.0.0", port=9100):
    daemon = Pyro5.server.Daemon(host=host, port=port)
    uri = daemon.register(AdminInterface, objectId="sensor.admin")
    log.info("RMI (Pyro5) disponível em %s", uri)
    daemon.requestLoop()


# ── Main ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    t_tcp = threading.Thread(target=iniciar_tcp, daemon=True)
    t_tcp.start()

    t_rmi = threading.Thread(target=iniciar_rmi, daemon=True)
    t_rmi.start()

    log.info("Servidor iniciado. Aguardando sensores e clientes RMI...")
    while True:
        time.sleep(1)
