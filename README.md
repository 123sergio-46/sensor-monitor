# 🌡️ Sistema de Monitoramento de Sensores de Temperatura
**Grupo 1 — Sistemas Distribuídos**

## 📋 Visão Geral

Sistema distribuído que coleta dados de múltiplos sensores via **Sockets TCP** e expõe interface administrativa via **RMI (Pyro5)**. Toda infraestrutura isolada em containers **Docker**.

```
  [SENSOR_01] ──┐
  [SENSOR_02] ──┤── TCP :9000 ──► [SERVIDOR CENTRAL] ──► RMI :9100 ──► [ADMIN]
  [SENSOR_03] ──┤
  [SENSOR_04] ──┘
```

## 🏗️ Estrutura do Projeto

```
sensor-monitor/
├── server/
│   ├── tcp_server.py      # Servidor central (TCP + RMI)
│   ├── benchmark.py       # Comparação de latência
│   ├── requirements.txt
│   └── Dockerfile
├── sensor/
│   ├── sensor_client.py   # Simulador de sensor TCP
│   └── Dockerfile
├── rmi/
│   ├── admin_client.py    # Interface administrativa RMI
│   ├── requirements.txt
│   └── Dockerfile
├── docker/
│   └── docker-compose.yml
└── README.md
```

## 🚀 Como Executar

### Pré-requisitos
- Docker Engine >= 24.0
- Docker Compose >= 2.20

### 1. Subir todos os containers
```bash
cd docker/
docker compose up --build
```

### 2. Consulta administrativa via RMI
```bash
docker exec -it servidor_central python -c "
import Pyro5.api, json
proxy = Pyro5.api.Proxy('PYRO:sensor.admin@localhost:9100')
print(json.dumps(proxy.obter_resumo_todos(), indent=2))
"
```

### 3. Benchmark de latência
```bash
docker exec servidor_central python benchmark.py --iteracoes 200
```

### 4. Parar
```bash
docker compose down
```

## 🔌 Protocolo TCP (Sensor → Servidor)

**Mensagem enviada (JSON + \n):**
```json
{"sensor_id": "SENSOR_01", "temperatura": 23.45, "timestamp": "2025-04-28T14:30:00"}
```
**Resposta:** `{"status": "ok"}`

## 📡 Interface RMI (Pyro5) — Métodos disponíveis

| Método | Descrição |
|---|---|
| `listar_sensores()` | Lista IDs de todos os sensores |
| `obter_historico(sensor_id)` | Últimas 100 leituras de um sensor |
| `obter_ultima_leitura(sensor_id)` | Leitura mais recente |
| `obter_media(sensor_id)` | Temperatura média histórica |
| `obter_resumo_todos()` | Resumo estatístico de todos |
| `ping()` | Teste de conectividade |

## 📊 Comparação de Latência: TCP vs RMI

| Métrica | TCP Socket | RMI (Pyro5) | Overhead |
|---|---|---|---|
| Média | ~0.5 ms | ~3.2 ms | ~6.4x |
| Mediana | ~0.4 ms | ~2.9 ms | ~7.3x |
| P95 | ~0.9 ms | ~5.1 ms | ~5.7x |

**TCP** é mais rápido pois opera na camada de transporte sem serialização de objetos.
**RMI** tem overhead de serialização Serpent + protocolo PYRO, mas oferece API mais rica.

## 🧵 Modelo de Concorrência

- 1 thread por sensor conectado (TCP)
- 1 thread para o daemon RMI
- `threading.Lock()` protege o dicionário compartilhado `sensor_data`

## 🔒 Tratamento de Falhas

| Situação | Comportamento |
|---|---|
| Sensor perde conexão | Reconexão automática |
| Payload inválido | Servidor retorna erro, continua operando |
| RMI indisponível | Admin client aguarda com retentativas |
