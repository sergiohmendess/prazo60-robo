import zipfile
from datetime import date
from pathlib import Path

from prazo60 import coletor, procuradores
from prazo60.__main__ import main
from prazo60.parser import ler_processos

FIXTURE = Path(__file__).parent / "fixtures" / "RM9999.xml"


def test_le_todos_os_processos():
    ps = list(ler_processos(FIXTURE))
    assert [p.numero for p in ps] == ["900000001", "900000002", "900000003", "900000004"]
    p = ps[0]
    assert p.rpi == 9999 and p.data_rpi == date(2026, 12, 1)
    assert p.data_deposito == date(2026, 9, 10)
    assert p.marca == "NUTRIMAIS" and p.classes_nice == ["29"]
    assert p.titulares == ["Nutri Mais Alimentos Ltda"]
    assert p.aberto_para_oposicao


def test_procurador_do_processo_nao_o_da_peticao():
    p = list(ler_processos(FIXTURE))[2]
    assert p.procurador == "MARIA SOUZA (AGENTE)"
    assert not p.aberto_para_oposicao


def test_marca_figurativa_sem_nome_e_sem_procurador():
    p = list(ler_processos(FIXTURE))[3]
    assert p.marca == "" and p.procurador == ""


def test_le_dentro_de_zip(tmp_path):
    z = tmp_path / "RM9999.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.write(FIXTURE, "RM9999.xml")
    assert len(list(ler_processos(z))) == 4


def test_agrega_procuradores_ignorando_maiusculas():
    resumos = procuradores.agregar(ler_processos(FIXTURE))
    assert len(resumos) == 2
    alfa = resumos[0]
    assert len(alfa.processos) == 2 and alfa.publicados_oposicao == 2
    stats = procuradores.estatisticas(resumos)
    assert stats["procuradores_distintos"] == 2 and stats["processos_com_procurador"] == 3


def test_cli_procuradores_gera_csv(tmp_path, capsys):
    saida = tmp_path / "proc.csv"
    assert main(["procuradores", str(FIXTURE), "--saida", str(saida)]) == 0
    texto = saida.read_text(encoding="utf-8-sig")
    assert "ESCRITORIO ALFA MARCAS LTDA;2;2;1" in texto


def test_cli_casar_encontra_colisao(tmp_path):
    carteira = tmp_path / "carteira.csv"
    carteira.write_text("marca;classes;cliente;processo\nNUTRIMAX;29;Cliente A;\nBELLA VITA;44;Cliente B;\n",
                        encoding="utf-8")
    saida = tmp_path / "col.csv"
    assert main(["casar", "--carteira", str(carteira), "--rpi", str(FIXTURE), "--saida", str(saida)]) == 0
    linhas = saida.read_text(encoding="utf-8-sig").strip().splitlines()
    assert len(linhas) == 3  # cabeçalho + 2 colisões
    assert "2027-01-30" in linhas[1]  # 01/12/2026 + 60 dias


def test_numero_estimado_da_rpi():
    assert coletor.numero_estimado(date(2026, 12, 1)) == 2917
    assert coletor.numero_estimado(date(2026, 12, 7)) == 2917
    assert coletor.numero_estimado(date(2026, 12, 8)) == 2918
