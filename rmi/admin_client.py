"""
admin_client.py
Interface de administração via RMI (Pyro5).
Permite ao administrador consultar dados dos sensores em tempo real.

Uso:
    python admin_client.py --host servidor --port 9100
"""

import Pyro5.api
import argparse
import time
import json
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("AdminRMI")

# ── Cores para terminal ──────────────────────────────────────────────────────
RESET  = "\033[0m"
BOLD   = "\033[1m"
CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
BLUE   = "\033[94m"

def cor_temp(temp: float) -> str:
    if temp < 15:   return BLUE
    if temp < 30:   return GREEN
    if temp < 40:   return YELLOW
    return RED

def separador(char="─", width=60):
    print(CYAN + char * width + RESET)

def cabecalho(titulo: str):
    separador("═")
    print(f"{BOLD}{CYAN}  {titulo}{RESET}")
    separador("═")


# ── Funções de menu ──────────────────────────────────────────────────────────
def menu_principal():
    print(f"\n{BOLD}MENU ADMINISTRADOR{RESET}")
    separador()
    print(f"  {BOLD}1{RESET} → Listar sensores ativos")
    print(f"  {BOLD}2{RESET} → Ver resumo de todos os sensores")
    print(f"  {BOLD}3{RESET} → Ver última leitura de um sensor")
    print(f"  {BOLD}4{RESET} → Ver histórico de um sensor")
    print(f"  {BOLD}5{RESET} → Ver média de temperatura de um sensor")
    print(f"  {BOLD}6{RESET} → Monitoramento em tempo real (atualiza a cada 3s)")
    print(f"  {BOLD}0{RESET} → Sair")
    separador()
    return input(f"{BOLD}Escolha: {RESET}").strip()


def cmd_listar(admin):
    cabecalho("SENSORES ATIVOS")
    sensores = admin.listar_sensores()
    if not sensores:
        print(f"{YELLOW}  Nenhum sensor registrado ainda.{RESET}")
    for i, s in enumerate(sensores, 1):
        print(f"  {GREEN}[{i:02d}]{RESET} {s}")


def cmd_resumo(admin):
    cabecalho("RESUMO GERAL")
    resumo = admin.obter_resumo_todos()
    if not resumo:
        print(f"{YELLOW}  Sem dados disponíveis.{RESET}")
        return
    for sid, dados in resumo.items():
        c = cor_temp(dados["ultima"])
        print(f"\n  {BOLD}{CYAN}{sid}{RESET}")
        print(f"    Última leitura : {c}{dados['ultima']:6.2f}°C{RESET}")
        print(f"    Média          : {dados['media']:6.2f}°C")
        print(f"    Mín / Máx      : {dados['min']:.2f}°C / {dados['max']:.2f}°C")
        print(f"    Leituras totais: {dados['total_leituras']}")
        print(f"    Timestamp      : {dados['ultimo_timestamp']}")


def cmd_ultima_leitura(admin):
    sensor_id = input("  ID do sensor: ").strip()
    leitura = admin.obter_ultima_leitura(sensor_id)
    if not leitura:
        print(f"{YELLOW}  Sensor '{sensor_id}' não encontrado.{RESET}")
        return
    c = cor_temp(leitura["temperatura"])
    cabecalho(f"ÚLTIMA LEITURA — {sensor_id}")
    print(f"  Temperatura: {c}{leitura['temperatura']:.2f}°C{RESET}")
    print(f"  Timestamp  : {leitura['timestamp']}")


def cmd_historico(admin):
    sensor_id = input("  ID do sensor: ").strip()
    historico = admin.obter_historico(sensor_id)
    if not historico:
        print(f"{YELLOW}  Sem histórico para '{sensor_id}'.{RESET}")
        return
    cabecalho(f"HISTÓRICO — {sensor_id} ({len(historico)} leituras)")
    for i, r in enumerate(historico[-20:], 1):   # mostra últimas 20
        c = cor_temp(r["temperatura"])
        print(f"  {i:3d}. {c}{r['temperatura']:6.2f}°C{RESET}  →  {r['timestamp']}")


def cmd_media(admin):
    sensor_id = input("  ID do sensor: ").strip()
    media = admin.obter_media(sensor_id)
    if media is None:
        print(f"{YELLOW}  Sensor '{sensor_id}' não encontrado.{RESET}")
        return
    c = cor_temp(media)
    cabecalho(f"MÉDIA — {sensor_id}")
    print(f"  Temperatura média: {c}{media:.2f}°C{RESET}")


def cmd_tempo_real(admin):
    print(f"{YELLOW}  Monitoramento em tempo real. Pressione Ctrl+C para sair.{RESET}\n")
    try:
        while True:
            print(f"\033[H\033[J", end="")   # limpa tela
            cabecalho(f"MONITORAMENTO EM TEMPO REAL — {datetime.now().strftime('%H:%M:%S')}")
            resumo = admin.obter_resumo_todos()
            if not resumo:
                print(f"  {YELLOW}Aguardando dados dos sensores...{RESET}")
            else:
                print(f"  {'SENSOR':<20} {'ÚLTIMA':>10} {'MÉDIA':>10} {'MÍN':>8} {'MÁX':>8}")
                separador()
                for sid, d in resumo.items():
                    c = cor_temp(d["ultima"])
                    print(f"  {sid:<20} {c}{d['ultima']:>8.2f}°C{RESET} "
                          f"{d['media']:>8.2f}°C "
                          f"{d['min']:>6.2f}°C "
                          f"{d['max']:>6.2f}°C")
            time.sleep(3)
    except KeyboardInterrupt:
        print(f"\n{GREEN}  Monitoramento encerrado.{RESET}")


# ── Conexão RMI e loop principal ─────────────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description="Cliente Admin RMI")
    p.add_argument("--host", default="server",  help="Host do servidor RMI")
    p.add_argument("--port", type=int, default=9100, help="Porta RMI")
    args = p.parse_args()

    uri = f"PYRO:sensor.admin@{args.host}:{args.port}"
    log.info("Conectando ao RMI em %s", uri)

    # Aguarda servidor RMI subir
    for tentativa in range(15):
        try:
            admin = Pyro5.api.Proxy(uri)
            admin.ping()
            log.info("Conexão RMI estabelecida.")
            break
        except Exception:
            log.warning("Tentativa %d/15: RMI indisponível. Aguardando 3s...", tentativa + 1)
            time.sleep(3)
    else:
        log.error("Não foi possível conectar ao servidor RMI.")
        return

    print(f"\n{BOLD}{CYAN}╔══════════════════════════════════════╗")
    print(f"║  SISTEMA DE MONITORAMENTO DE SENSORES  ║")
    print(f"╚══════════════════════════════════════╝{RESET}")

    while True:
        try:
            opcao = menu_principal()
            if   opcao == "1": cmd_listar(admin)
            elif opcao == "2": cmd_resumo(admin)
            elif opcao == "3": cmd_ultima_leitura(admin)
            elif opcao == "4": cmd_historico(admin)
            elif opcao == "5": cmd_media(admin)
            elif opcao == "6": cmd_tempo_real(admin)
            elif opcao == "0":
                print(f"\n{GREEN}  Encerrando. Até logo!{RESET}\n")
                break
            else:
                print(f"{YELLOW}  Opção inválida.{RESET}")
        except KeyboardInterrupt:
            print(f"\n{GREEN}  Encerrando.{RESET}\n")
            break
        except Exception as e:
            log.error("Erro RMI: %s", e)


if __name__ == "__main__":
    main()
