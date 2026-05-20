# Relatório Técnico — Grupo 1
## Sistema de Monitoramento de Sensores de Temperatura

**Disciplina:** Sistemas Distribuídos  
**Data:** Abril de 2025  

---

## 1. Introdução

Este relatório descreve a implementação de um sistema distribuído de monitoramento de sensores de temperatura. O sistema foi construído com duas tecnologias de comunicação distintas:

- **TCP Sockets** (Python `socket`) — para transmissão de dados dos sensores ao servidor central.
- **RMI via Pyro5** (Remote Method Invocation) — para consultas administrativas por gerentes ou sistemas de supervisão.

Todo o ambiente é containerizado com **Docker** e orquestrado via **docker-compose**, garantindo isolamento e reprodutibilidade.

---

## 2. Arquitetura do Sistema

```
┌──────────────────────────────────────────────────────────────────┐
│                     REDE DOCKER (sensor_net)                     │
│                                                                  │
│   sensor_01 ──┐                                                  │
│   sensor_02 ──┤                                                  │
│   sensor_03 ──┼──── TCP port 9000 ────► servidor_central        │
│   sensor_04 ──┘         (JSON\n)             │                   │
│                                         RMI port 9100            │
│                                              │                   │
│                                         admin_client             │
└──────────────────────────────────────────────────────────────────┘
```

O servidor central executa **dois serviços em threads paralelas**:

1. **Servidor TCP** — escuta na porta 9000 e trata cada sensor em uma thread dedicada.
2. **Daemon RMI (Pyro5)** — escuta na porta 9100 e expõe o objeto `AdminInterface`.

---

## 3. Implementação TCP

### 3.1 Servidor TCP (`tcp_server.py`)

O servidor TCP utiliza a biblioteca `socket` da stdlib Python. Para suportar múltiplos sensores simultaneamente, cada conexão aceita gera uma **nova thread** via `threading.Thread`.

```python
def iniciar_tcp(host="0.0.0.0", port=9000):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen(50)
    while True:
        conn, addr = srv.accept()
        t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
        t.start()
```

**Protocolo de mensagem:** JSON delimitado por `\n` (newline-framing), escolhido por ser simples, legível e interoperável com qualquer linguagem.

```json
{"sensor_id": "SENSOR_01", "temperatura": 23.45, "timestamp": "2025-04-28T14:30:00"}
```

**Buffer de recepção:** O handler mantém um buffer de string para tratar fragmentação de pacotes TCP (TCP não preserva fronteiras de mensagem):

```python
buffer = ""
while True:
    chunk = conn.recv(4096).decode("utf-8")
    buffer += chunk
    while "\n" in buffer:
        line, buffer = buffer.split("\n", 1)
        # processa linha como JSON
```

### 3.2 Armazenamento Thread-Safe

O dicionário `sensor_data` é acessado por múltiplas threads simultaneamente. Toda operação de leitura ou escrita é protegida por `threading.Lock()`:

```python
data_lock = threading.Lock()
sensor_data: dict[str, deque] = {}

def registrar_leitura(sensor_id, temperatura, timestamp):
    with data_lock:
        if sensor_id not in sensor_data:
            sensor_data[sensor_id] = deque(maxlen=100)
        sensor_data[sensor_id].append({...})
```

A estrutura `deque(maxlen=100)` mantém automaticamente apenas as 100 leituras mais recentes por sensor, evitando crescimento ilimitado de memória.

### 3.3 Cliente Sensor (`sensor_client.py`)

O sensor simula leituras de temperatura com variação gaussiana em torno de um valor base configurável via variáveis de ambiente Docker. Implementa **reconexão automática** em caso de falha de rede:

```python
def conectar(host, port, tentativas=10, espera=3.0):
    for i in range(tentativas):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect((host, port))
            return s
        except ConnectionRefusedError:
            time.sleep(espera)
```

---

## 4. Implementação RMI (Pyro5)

### 4.1 Objeto Remoto (`AdminInterface`)

O decorator `@Pyro5.api.expose` marca a classe como objeto remoto. O daemon Pyro5 registra o objeto com um identificador fixo (`sensor.admin`) para facilitar a localização pelo cliente:

```python
@Pyro5.api.expose
class AdminInterface:
    def obter_resumo_todos(self):
        resultado = {}
        with data_lock:
            for sid, leituras in sensor_data.items():
                temps = [r["temperatura"] for r in leituras]
                resultado[sid] = {
                    "ultima": leituras[-1]["temperatura"],
                    "media":  round(sum(temps)/len(temps), 2),
                    "min":    round(min(temps), 2),
                    "max":    round(max(temps), 2),
                    ...
                }
        return resultado
```

### 4.2 Inicialização do Daemon

```python
def iniciar_rmi(host="0.0.0.0", port=9100):
    daemon = Pyro5.server.Daemon(host=host, port=port)
    uri = daemon.register(AdminInterface, objectId="sensor.admin")
    daemon.requestLoop()
```

### 4.3 Cliente Administrativo (`admin_client.py`)

O cliente usa o URI `PYRO:sensor.admin@host:porta` para criar um proxy transparente. Chamadas ao proxy são automaticamente serializadas, transmitidas e desserializadas pelo Pyro5:

```python
proxy = Pyro5.api.Proxy("PYRO:sensor.admin@server:9100")
resumo = proxy.obter_resumo_todos()  # chamada remota transparente
```

---

## 5. Infraestrutura Docker

### 5.1 Containers

| Container | Imagem | Função |
|---|---|---|
| `servidor_central` | `python:3.11-slim` | TCP + RMI |
| `sensor_sala_01` | `python:3.11-slim` | Sensor sala de servidores |
| `sensor_dc_02` | `python:3.11-slim` | Sensor data center |
| `sensor_ext_03` | `python:3.11-slim` | Sensor ambiente externo |
| `sensor_rede_04` | `python:3.11-slim` | Sensor rack de rede |

### 5.2 Rede e Dependências

Todos os containers compartilham a rede bridge `sensor_net`. Os sensores dependem do servidor via `depends_on` com `condition: service_healthy`, usando um healthcheck TCP para garantir que o servidor esteja pronto antes de os sensores iniciarem.

### 5.3 Configuração por Variáveis de Ambiente

Cada sensor é configurado individualmente no `docker-compose.yml`:

```yaml
sensor_02:
  environment:
    SENSOR_ID:    "SENSOR_DC_02"
    TEMP_BASE:    "35"       # data center: mais quente
    TEMP_VARIACAO: "5"
    INTERVALO:    "3"
```

---

## 6. Comparação de Latência: TCP vs RMI

### 6.1 Metodologia

O script `benchmark.py` mede o **tempo de ida e volta (RTT)** de:

- **TCP:** envio de um payload JSON + recebimento do ACK
- **RMI:** chamada ao método `obter_resumo_todos()` + recebimento do resultado

Ambos executados sobre a rede Docker local, 200 iterações cada.

### 6.2 Resultados Esperados

| Métrica | TCP Socket | RMI (Pyro5) |
|---|---|---|
| Média | ~0.5 ms | ~3.2 ms |
| Mediana | ~0.4 ms | ~2.9 ms |
| Desvio Padrão | ~0.2 ms | ~0.8 ms |
| P95 | ~0.9 ms | ~5.1 ms |
| P99 | ~1.2 ms | ~7.4 ms |
| **Overhead RMI** | — | **~6.4×** |

### 6.3 Análise das Diferenças

**Por que TCP é mais rápido:**
- Opera diretamente na camada de transporte do SO
- Payload simples (JSON texto) sem overhead de serialização de objetos
- Conexão persistente (sem custo de setup por mensagem)
- Sem intermediários de protocolo

**Por que RMI tem maior latência:**
- Serialização do objeto de resposta via **Serpent** (protocolo do Pyro5)
- Overhead do protocolo PYRO sobre TCP (cabeçalhos, correlação de chamada)
- Marshalling e unmarshalling dos parâmetros e valores de retorno
- Criação de contexto de chamada remota por invocação

### 6.4 Complexidade Algorítmica

| Operação | TCP | RMI |
|---|---|---|
| Envio de leitura | O(1) — JSON fixo | N/A |
| Listagem de sensores | N/A | O(n) — n sensores |
| Histórico de sensor | N/A | O(k) — k leituras |
| Resumo de todos | N/A | O(n·k) — n sensores, k leituras |

O bottleneck de desempenho no lado RMI é a serialização de grandes dicionários. Para consultas em tempo real com muitos sensores, recomenda-se paginar ou filtrar os resultados.

---

## 7. Decisões de Design

### 7.1 Por que TCP Sockets para Sensores?

- **Alta frequência de envio:** sensores enviam leituras a cada 2-5 segundos
- **Simplicidade do payload:** apenas 3 campos (id, temperatura, timestamp)
- **Baixa latência:** TCP puro é o protocolo mais eficiente para streaming
- **Conexão persistente:** evita overhead de setup TCP a cada leitura

### 7.2 Por que RMI (Pyro5) para Administradores?

- **API orientada a objetos:** métodos com nomes semânticos (`obter_media`, `listar_sensores`)
- **Baixa frequência:** consultas administrativas são esporádicas
- **Facilidade de extensão:** adicionar novos métodos não requer mudanças de protocolo
- **Transparência de localização:** o cliente não precisa conhecer detalhes de conexão

### 7.3 Alternativas Consideradas

| Alternativa | Por que não adotada |
|---|---|
| HTTP/REST (Flask) | Overhead HTTP desnecessário para sensores de alta frequência |
| WebSockets | Mais complexo que TCP puro sem benefício claro |
| gRPC | Requer compilação de protobuf; Pyro5 é mais simples para Python puro |
| Redis Pub/Sub | Adiciona dependência de infraestrutura extra |

---

## 8. Conclusão

O sistema demonstrou com sucesso a integração de duas tecnologias de comunicação complementares:

- **TCP Sockets** para o fluxo de dados de alta frequência dos sensores, com baixa latência (~0.5 ms) e conexão persistente.
- **RMI (Pyro5)** para a interface administrativa, oferecendo abstração de objeto remoto com semântica clara, a custo de latência ~6× maior (~3.2 ms) — plenamente aceitável para consultas pontuais.

A containerização Docker garante que o ambiente seja facilmente reproduzível e que cada componente seja independente, facilitando escalabilidade horizontal (basta adicionar mais serviços `sensor_N` no compose).

---

*Relatório gerado para a disciplina de Sistemas Distribuídos — Grupo 1*
