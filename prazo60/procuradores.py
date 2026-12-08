"""Planilha de procuradores: quem representa pedidos de marca e com que volume.

É o teste que decide a viabilidade do Prazo60 (semana 1): quantos escritórios
existem e qual o tamanho de cada carteira visível na RPI.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .parser import Processo


@dataclass
class Resumo:
    procurador: str
    processos: set[str] = field(default_factory=set)
    publicados_oposicao: int = 0
    rpis: set[int] = field(default_factory=set)
    exemplos: list[str] = field(default_factory=list)


def chave_procurador(nome: str) -> str:
    """Mesmo escritório escrito com/sem acento, maiúsculas ou pontuação vira uma chave só."""
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[A-Z0-9]+", sem_acento.upper()))


def agregar(processos: Iterable[Processo]) -> list[Resumo]:
    por_nome: dict[str, Resumo] = defaultdict(lambda: Resumo(""))
    for p in processos:
        if not p.procurador:
            continue
        chave = chave_procurador(p.procurador)
        r = por_nome[chave]
        r.procurador = r.procurador or p.procurador
        if p.numero not in r.processos and p.aberto_para_oposicao:
            r.publicados_oposicao += 1
        r.processos.add(p.numero)
        r.rpis.add(p.rpi)
        if p.marca and len(r.exemplos) < 3 and p.marca not in r.exemplos:
            r.exemplos.append(p.marca)
    return sorted(por_nome.values(), key=lambda r: len(r.processos), reverse=True)


def salvar_csv(resumos: list[Resumo], destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["procurador", "processos_distintos", "publicados_para_oposicao",
                    "edicoes_com_atividade", "exemplos_de_marcas"])
        for r in resumos:
            w.writerow([r.procurador, len(r.processos), r.publicados_oposicao,
                        len(r.rpis), " | ".join(r.exemplos)])


def estatisticas(resumos: list[Resumo]) -> dict[str, int]:
    tamanhos = [len(r.processos) for r in resumos]
    return {
        "procuradores_distintos": len(resumos),
        "com_10_ou_mais_processos": sum(t >= 10 for t in tamanhos),
        "com_50_ou_mais_processos": sum(t >= 50 for t in tamanhos),
        "processos_com_procurador": sum(tamanhos),
    }
