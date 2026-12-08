"""Linha de comando do Prazo60.

    python -m prazo60 procuradores --ultimas 8
    python -m prazo60 casar --carteira carteira.csv --rpi dados/RM2917.zip
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import coletor, procuradores
from .casamento import comparar
from .parser import ler_processos
from .prazo import prazo_estimado, prazo_seguro


def cmd_procuradores(args: argparse.Namespace) -> int:
    arquivos = [Path(a) for a in args.arquivos] or coletor.baixar_ultimas(args.ultimas, Path(args.pasta))
    if not arquivos:
        print("Nenhuma RPI encontrada.", file=sys.stderr)
        return 1

    def todos():
        for arq in arquivos:
            print(f"[procuradores] lendo {arq}", file=sys.stderr)
            yield from ler_processos(arq)

    resumos = procuradores.agregar(todos())
    procuradores.salvar_csv(resumos, Path(args.saida))
    stats = procuradores.estatisticas(resumos)
    stats["edicoes_lidas"] = len(arquivos)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    if stats["procuradores_distintos"] == 0:
        print("ALERTA: nenhum procurador encontrado. O XML mudou ou não traz o campo.", file=sys.stderr)
        return 2
    return 0


def _ler_carteira(caminho: Path) -> list[dict]:
    with open(caminho, encoding="utf-8-sig") as f:
        amostra = f.read(2048)
        f.seek(0)
        sep = ";" if amostra.count(";") >= amostra.count(",") else ","
        linhas = list(csv.DictReader(f, delimiter=sep))
    for linha in linhas:
        linha["classes"] = [c.strip().lstrip("0") for c in (linha.get("classes") or "").replace(",", " ").split() if c.strip()]
    return linhas


def cmd_casar(args: argparse.Namespace) -> int:
    carteira = _ler_carteira(Path(args.carteira))
    saida = Path(args.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    achados = 0
    with open(saida, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["nota", "marca_carteira", "cliente", "marca_nova", "processo_novo", "titular_novo",
                    "classes_novas", "procurador_novo", "rpi", "prazo_seguro", "prazo_estimado", "motivo"])
        for p in ler_processos(Path(args.rpi)):
            if not p.aberto_para_oposicao or not p.marca:
                continue
            for item in carteira:
                r = comparar(item["marca"], p.marca, item["classes"], p.classes_nice)
                if r.nota < args.limiar:
                    continue
                if item.get("processo") and item["processo"].strip() == p.numero:
                    continue  # é o próprio pedido do cliente
                achados += 1
                w.writerow([r.nota, item["marca"], item.get("cliente", ""), p.marca, p.numero,
                            " / ".join(p.titulares), " ".join(p.classes_nice), p.procurador, p.rpi,
                            prazo_seguro(p.data_rpi).isoformat() if p.data_rpi else "",
                            prazo_estimado(p.data_rpi).isoformat() if p.data_rpi else "", r.motivo])
    print(json.dumps({"colisoes": achados, "arquivo": str(saida)}, ensure_ascii=False))
    return 0


def cmd_painel(args: argparse.Namespace) -> int:
    from . import painel
    arquivos = [Path(a) for a in args.arquivos] or sorted(Path(args.pasta).glob("RM*.zip"))[-args.ultimas:]
    if not arquivos:
        print("Nenhuma RPI encontrada para o painel.", file=sys.stderr)
        return 1
    sinal = painel.ler_sinalizados(Path(args.sinalizados))
    dados = painel.gerar(arquivos, sinal, max_alvos=args.alvos)
    painel.salvar(dados, Path(args.saida))
    com_colisao = sum(1 for a in dados["alvos"] if a["colisoes"])
    print(json.dumps({"alvos": len(dados["alvos"]), "alvos_com_colisao": com_colisao,
                      "pedidos_abertos": dados["estatisticas"]["pedidos_abertos_para_oposicao"],
                      "arquivo": args.saida}, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="prazo60")
    sub = ap.add_subparsers(dest="comando", required=True)

    a = sub.add_parser("procuradores", help="planilha de procuradores das últimas RPIs")
    a.add_argument("arquivos", nargs="*", help="arquivos RM*.zip/.xml já baixados (opcional)")
    a.add_argument("--ultimas", type=int, default=8)
    a.add_argument("--pasta", default="dados")
    a.add_argument("--saida", default="saida/procuradores.csv")
    a.set_defaults(func=cmd_procuradores)

    b = sub.add_parser("casar", help="colisões entre uma carteira e uma RPI")
    b.add_argument("--carteira", required=True, help="CSV com colunas marca;classes;cliente;processo")
    b.add_argument("--rpi", required=True)
    b.add_argument("--limiar", type=int, default=70)
    b.add_argument("--saida", default="saida/colisoes.csv")
    b.set_defaults(func=cmd_casar)

    c = sub.add_parser("painel", help="gera painel/dados.json (alvos e amostras)")
    c.add_argument("arquivos", nargs="*")
    c.add_argument("--pasta", default="dados")
    c.add_argument("--ultimas", type=int, default=8)
    c.add_argument("--alvos", type=int, default=40)
    c.add_argument("--sinalizados", default="config/sinalizados.txt")
    c.add_argument("--saida", default="painel/dados.json")
    c.set_defaults(func=cmd_painel)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
