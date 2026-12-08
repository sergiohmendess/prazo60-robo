"""Gera painel/dados.json: tudo que o painel de controle mostra.

- estatísticas e faixas de tamanho dos procuradores
- lista de alvos (escritórios na faixa de 50 a 499 processos)
- amostra de colisões de cada alvo: pedidos de terceiros ainda dentro do prazo
  de oposição que se parecem com marcas que o alvo representa

Velocidade: são dezenas de milhares de pedidos abertos. Em vez de comparar
tudo com tudo, cada pedido entra num índice pelas 3 primeiras letras do som
de cada palavra; cada marca da carteira só é comparada com os pedidos que
compartilham alguma dessas chaves. Isso cobre som idêntico, radical comum e
marca contida na outra, que são os casos de nota alta.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from .casamento import LIMIAR_ALERTA, comparar, fonetica
from .parser import Processo, ler_processos
from .prazo import prazo_estimado, prazo_seguro
from .procuradores import agregar, chave_procurador, estatisticas

FAIXA_ALVO = (50, 499)
EMPRESA = re.compile(
    r"\b(LTDA|EIRELI|S/?A|ADVOGADOS|ASSOCIADOS|MARCAS|PATENTES|PROPRIEDADE|CONSULTORIA|"
    r"ASSESSORIA|SOCIEDADE|INTELECTUAL|REGISTRO|REGISTROS)\b|&", re.I)
FAIXAS = [(1, 9), (10, 49), (50, 199), (200, 499), (500, None)]


@dataclass
class Item:
    numero: str
    marca: str
    classes: list[str]
    titular: str
    chave_proc: str
    data_rpi: date | None
    rpi: int


@lru_cache(maxsize=500_000)
def _chaves(marca: str) -> frozenset[str]:
    fon = fonetica(marca)
    if not fon:
        return frozenset()
    chaves = {fon.replace(" ", "")[:3]}
    chaves.update(p[:3] for p in fon.split() if len(p) >= 3)
    return frozenset(c for c in chaves if len(c) >= 3)


def ler_sinalizados(caminho: Path) -> set[str]:
    """Escritórios que ficam fora da lista de alvos até o dono revisar."""
    if not caminho.exists():
        return set()
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    return {chave_procurador(l) for l in linhas if l.strip() and not l.startswith("#")}


def gerar(arquivos: list[Path], sinalizados: set[str], hoje: date | None = None,
          max_alvos: int = 40, max_por_amostra: int = 15,
          faixa_alvo: tuple[int, int] = FAIXA_ALVO) -> dict:
    hoje = hoje or date.today()
    processos: list[Processo] = []
    for arq in arquivos:
        processos.extend(ler_processos(arq))
    rpis = sorted({p.rpi for p in processos})

    resumos = agregar(processos)
    stats = estatisticas(resumos)

    # Carteira visível de cada procurador: marcas nominativas que ele representa.
    carteira: dict[str, dict[str, Item]] = defaultdict(dict)
    abertos: dict[str, Item] = {}
    for p in processos:
        if not p.marca:
            continue
        item = Item(p.numero, p.marca, p.classes_nice, (p.titulares or [""])[0],
                    chave_procurador(p.procurador) if p.procurador else "", p.data_rpi, p.rpi)
        if item.chave_proc:
            carteira[item.chave_proc][p.numero] = item
        if p.aberto_para_oposicao and p.data_rpi and prazo_seguro(p.data_rpi) >= hoje:
            abertos[p.numero] = item

    indice: dict[str, list[Item]] = defaultdict(list)
    for item in abertos.values():
        for c in _chaves(item.marca):
            indice[c].append(item)

    alvos = []
    for r in resumos:
        n = len(r.processos)
        if not (faixa_alvo[0] <= n <= faixa_alvo[1]) or not EMPRESA.search(r.procurador):
            continue
        chave = chave_procurador(r.procurador)
        alvos.append({
            "id": re.sub(r"[^a-z0-9]+", "-", chave.lower()).strip("-")[:60],
            "procurador": r.procurador,
            "processos": n,
            "novos_pedidos": r.publicados_oposicao,
            "edicoes": len(r.rpis),
            "exemplos": r.exemplos,
            "sinalizado": chave in sinalizados,
            "_chave": chave,
        })
    alvos.sort(key=lambda a: (-a["novos_pedidos"], -a["processos"]))
    # Os sinalizados continuam visíveis no painel (marcados), mas não ocupam vaga dos 40.
    alvos = [a for a in alvos if not a["sinalizado"]][:max_alvos] + [a for a in alvos if a["sinalizado"]]

    amostras: dict[str, list[dict]] = {}
    for a in alvos:
        achados: dict[tuple[str, str], dict] = {}
        for minha in carteira.get(a["_chave"], {}).values():
            candidatos = {id(i): i for c in _chaves(minha.marca) for i in indice.get(c, ())}
            for novo in candidatos.values():
                if novo.chave_proc == a["_chave"] or novo.numero == minha.numero:
                    continue  # pedido do próprio escritório
                if minha.titular and novo.titular == minha.titular:
                    continue  # mesmo dono
                res = comparar(minha.marca, novo.marca, minha.classes, novo.classes,
                               minimo=LIMIAR_ALERTA)
                if not res.alerta:
                    continue
                k = (minha.numero, novo.numero)
                achados[k] = {
                    "nota": res.nota, "motivo": res.motivo,
                    "marca_cliente": minha.marca, "processo_cliente": minha.numero,
                    "classes_cliente": minha.classes,
                    "marca_nova": novo.marca, "processo_novo": novo.numero,
                    "titular_novo": novo.titular, "classes_novas": novo.classes, "rpi": novo.rpi,
                    "prazo_seguro": prazo_seguro(novo.data_rpi).isoformat(),
                    "prazo_estimado": prazo_estimado(novo.data_rpi).isoformat(),
                    "dias_restantes": (prazo_seguro(novo.data_rpi) - hoje).days,
                }
        lista = sorted(achados.values(), key=lambda x: (-x["nota"], x["dias_restantes"]))
        a["colisoes"] = len(lista)
        a["carteira_visivel"] = len(carteira.get(a["_chave"], {}))
        amostras[a["id"]] = lista[:max_por_amostra]
        del a["_chave"]

    faixas = []
    for ini, fim in FAIXAS:
        sel = [r for r in resumos if len(r.processos) >= ini and (fim is None or len(r.processos) <= fim)]
        faixas.append({"faixa": f"{ini}–{fim}" if fim else f"{ini}+", "procuradores": len(sel),
                       "processos": sum(len(r.processos) for r in sel),
                       "novos_pedidos": sum(r.publicados_oposicao for r in sel)})

    return {
        "versao": 1,
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "hoje": hoje.isoformat(),
        "rpis": rpis,
        "estatisticas": stats | {"pedidos_abertos_para_oposicao": len(abertos)},
        "faixas": faixas,
        "alvos": alvos,
        "amostras": amostras,
    }


def salvar(dados: dict, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(destino)
