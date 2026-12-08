"""Baixa os arquivos XML de Marcas da RPI.

A RPI sai toda terça-feira. Referência confirmada: RPI 2917 = 01/12/2026.
O endereço do arquivo segue o padrão histórico do portal de revistas do INPI
(revistas.inpi.gov.br/txt/RM<numero>.zip). Se o INPI mudar o padrão, ajuste
URL_RPI_MARCAS ou a variável de ambiente PRAZO60_URL_RPI.
"""
from __future__ import annotations

import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

URL_RPI_MARCAS = os.environ.get(
    "PRAZO60_URL_RPI", "https://revistas.inpi.gov.br/txt/RM{numero}.zip"
)
REFERENCIA = (2917, date(2026, 12, 1))  # (número, data de publicação)
USER_AGENT = "Prazo60/0.1 (coleta semanal de dados abertos da RPI)"


def numero_estimado(hoje: date | None = None) -> int:
    """Número da RPI mais recente esperada para a data, contando semanas."""
    hoje = hoje or date.today()
    numero_ref, data_ref = REFERENCIA
    return numero_ref + (hoje - data_ref).days // 7


def baixar(numero: int, pasta: Path, tentativas: int = 3) -> Path | None:
    """Baixa RM<numero>.zip para a pasta. Devolve o caminho ou None se não existir."""
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"RM{numero}.zip"
    if destino.exists() and destino.stat().st_size > 0:
        return destino  # já baixado: nunca baixa duas vezes (idempotente)
    url = URL_RPI_MARCAS.format(numero=numero)
    for tentativa in range(1, tentativas + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=120) as resp:
                dados = resp.read()
            if not dados.startswith(b"PK"):
                # O INPI responde com uma página HTML (e não 404) quando a edição
                # ainda não foi publicada. Tratamos como "não existe ainda".
                inicio = dados[:120].decode("utf-8", "replace").replace("\n", " ")
                print(f"[coletor] RPI {numero}: ainda não publicada (resposta: {inicio!r})", file=sys.stderr)
                return None
            tmp = destino.with_suffix(".part")
            tmp.write_bytes(dados)
            tmp.replace(destino)
            return destino
        except urllib.error.HTTPError as erro:
            if erro.code == 404:
                return None  # edição ainda não publicada
            print(f"[coletor] RPI {numero}: HTTP {erro.code} (tentativa {tentativa})", file=sys.stderr)
        except (urllib.error.URLError, TimeoutError) as erro:
            print(f"[coletor] RPI {numero}: {erro} (tentativa {tentativa})", file=sys.stderr)
        time.sleep(5 * tentativa)
    raise RuntimeError(f"Falha ao baixar a RPI {numero} após {tentativas} tentativas: {url}")


def baixar_ultimas(quantidade: int, pasta: Path, hoje: date | None = None) -> list[Path]:
    """Baixa as últimas N edições publicadas (pula a da semana se ainda não saiu)."""
    numero = numero_estimado(hoje)
    arquivos: list[Path] = []
    faltando = 0
    while len(arquivos) < quantidade and numero > 0:
        caminho = baixar(numero, pasta)
        if caminho is None:
            faltando += 1
            # A edição da semana pode ainda não ter saído; mais que 2 faltando seguidas
            # indica que o endereço mudou, e não adianta continuar voltando no tempo.
            if not arquivos and faltando > 2:
                raise RuntimeError(
                    "Nenhuma das 3 edições mais recentes foi encontrada. O endereço do INPI "
                    f"pode ter mudado; confira em https://revistas.inpi.gov.br/rpi/ ({URL_RPI_MARCAS})"
                )
        else:
            arquivos.append(caminho)
        numero -= 1
    return arquivos
