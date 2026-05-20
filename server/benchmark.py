"""
benchmark.py
Script de benchmark para comparar latência entre:
  - TCP direto (envio de leitura de sensor)
  - RMI via Pyro5 (consulta administrativa)

Uso:
    python benchmark.py --server-host localhost --iteracoes 100
"""

import socket
import json
import time
import statistics
import argparse
import Pyro5.api
from datetime import datetime

# ── Utilitários ───────────────────────────────────────────────────────────────
def media(lst): return statistics.mean(lst) if lst else 0
def mediana(lst): return statistics.median(lst) if lst else 0
def desvio(lst): return statistics.stdev(lst) if len(lst) > 1 else 0

def separador(w=55): print("─" * w)
def cabecalho(t): separador(); print(f"  {t}"); separador()


# ── Benchmark TCP ─────────────────────────────────────────────────────────────
def benchmark_tcp(host: str, port: int, n: int) -> list[float]:
    """Mede latência de envio de payload TCP (ida+volta com ACK)."""
    latencias = []
    conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    conn.connect((host, port))

    for i in range(n):
        payload = json.dumps({
            "sensor_id":   "BENCH_TCP",
            "temperatura": 25.0 + i * 0.01,
            "timestamp":   datetime.now().isoformat(),
        }) + "\n"

        t0 = time.perf_counter()
        conn.sendall(payload.encode())
        conn.recv(256)
        t1 = time.perf_counter()

        latencias.append((t1 - t0) * 1000)  # ms

    conn.close()
    return latencias


# ── Benchmark RMI ─────────────────────────────────────────────────────────────
def benchmark_rmi(host: str, port: int, n: int) -> list[float]:
    """Mede latência de chamada RMI (obter_resumo_todos)."""
    latencias = []
    uri = f"PYRO:sensor.admin@{host}:{port}"
    proxy = Pyro5.api.Proxy(uri)

    for _ in range(n):
        t0 = time.perf_counter()
        proxy.obter_resumo_todos()
        t1 = time.perf_counter()
        latencias.append((t1 - t0) * 1000)

    return latencias


# ── Exibição de resultados ────────────────────────────────────────────────────
def exibir(nome: str, latencias: list[float]):
    cabecalho(f"Resultados — {nome}")
    print(f"  Iterações  : {len(latencias)}")
    print(f"  Média      : {media(latencias):.3f} ms")
    print(f"  Mediana    : {mediana(latencias):.3f} ms")
    print(f"  Desvio Pad.: {desvio(latencias):.3f} ms")
    print(f"  Mínima     : {min(latencias):.3f} ms")
    print(f"  Máxima     : {max(latencias):.3f} ms")
    print(f"  P95        : {sorted(latencias)[int(len(latencias)*0.95)]:.3f} ms")
    print(f"  P99        : {sorted(latencias)[int(len(latencias)*0.99)]:.3f} ms")


def comparar(tcp_lat: list[float], rmi_lat: list[float]):
    cabecalho("COMPARAÇÃO TCP vs RMI")
    overhead = media(rmi_lat) - media(tcp_lat)
    fator    = media(rmi_lat) / media(tcp_lat) if media(tcp_lat) > 0 else 0
    print(f"  Overhead RMI sobre TCP : +{overhead:.3f} ms")
    print(f"  Fator de overhead      : {fator:.2f}x")
    print()
    print("  Análise:")
    print("  • TCP é mais rápido pois opera na camada de transporte pura.")
    print("  • RMI (Pyro5) adiciona serialização do objeto Python (Serpent),")
    print("    resolução de URI e overhead de protocolo de objeto remoto.")
    print("  • Para envio de dados simples (sensores), TCP é preferível.")
    print("  • Para chamadas com semântica de objeto (admin), RMI é mais")
    print("    expressivo apesar do custo de latência adicional.")
    separador()


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description="Benchmark TCP vs RMI")
    p.add_argument("--server-host", default="localhost")
    p.add_argument("--tcp-port",    type=int, default=9000)
    p.add_argument("--rmi-port",    type=int, default=9100)
    p.add_argument("--iteracoes",   type=int, default=100)
    args = p.parse_args()

    print(f"\n{'='*55}")
    print(f"  BENCHMARK LATÊNCIA — TCP vs RMI (Pyro5)")
    print(f"  Host: {args.server_host} | Iterações: {args.iteracoes}")
    print(f"{'='*55}")

    print("\n[1/2] Executando benchmark TCP...")
    tcp_lat = benchmark_tcp(args.server_host, args.tcp_port, args.iteracoes)
    exibir("TCP Socket (envio de leitura + ACK)", tcp_lat)

    print("\n[2/2] Executando benchmark RMI...")
    rmi_lat = benchmark_rmi(args.server_host, args.rmi_port, args.iteracoes)
    exibir("RMI Pyro5 (obter_resumo_todos)", rmi_lat)

    comparar(tcp_lat, rmi_lat)


if __name__ == "__main__":
    main()
