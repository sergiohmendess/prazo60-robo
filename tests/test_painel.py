import json
from datetime import date
from pathlib import Path

from prazo60 import painel
from prazo60.__main__ import main

FIXTURE = Path(__file__).parent / "fixtures" / "RM9998.xml"
SINAL = Path(__file__).parents[1] / "config" / "sinalizados.txt"


def _gerar(hoje=date(2026, 12, 10)):
    return painel.gerar([FIXTURE], painel.ler_sinalizados(SINAL), hoje=hoje, faixa_alvo=(1, 999))


def test_amostra_acha_pedido_de_terceiro_parecido():
    d = _gerar()
    alfa = next(a for a in d["alvos"] if a["procurador"].upper().startswith("ALFA"))
    assert alfa["carteira_visivel"] == 2 and alfa["colisoes"] == 1
    c = d["amostras"][alfa["id"]][0]
    assert c["marca_cliente"] == "NUTRIMAX" and c["marca_nova"] == "NUTRIMAIS"
    assert c["prazo_seguro"] == "2027-01-30" and c["dias_restantes"] == 51


def test_nao_aponta_pedido_do_proprio_escritorio():
    d = _gerar()
    for lista in d["amostras"].values():
        for c in lista:
            assert c["processo_cliente"] != c["processo_novo"]


def test_sinalizado_fica_marcado_e_no_fim():
    d = _gerar()
    assert d["alvos"][-1]["sinalizado"] is True
    assert all(not a["sinalizado"] for a in d["alvos"][:-1])


def test_prazo_vencido_nao_entra():
    d = _gerar(hoje=date(2027, 3, 1))
    assert d["estatisticas"]["pedidos_abertos_para_oposicao"] == 0
    assert all(a["colisoes"] == 0 for a in d["alvos"])


def test_cli_painel_grava_json(tmp_path):
    saida = tmp_path / "dados.json"
    assert main(["painel", str(FIXTURE), "--saida", str(saida), "--sinalizados", str(SINAL)]) == 0
    dados = json.loads(saida.read_text(encoding="utf-8"))
    assert dados["versao"] == 1 and dados["rpis"] == [9998]
