"""30 casos de casamento: o que DEVE e o que NÃO DEVE gerar alerta (limiar 70)."""
from datetime import date

import pytest

from prazo60.casamento import comparar, fonetica
from prazo60.prazo import dia_util, prazo_estimado, prazo_seguro

DEVE_ALERTAR = [
    ("NUTRIMAX", "NUTRIMAIS", "29", "29"),
    ("PHARMA VIDA", "FARMA VIDA", "5", "5"),
    ("KAZA BELLA", "CASA BELA", "35", "35"),
    ("BELLA", "BELLA VITA", "44", "44"),
    ("AÇAÍ DO NORTE", "ASSAI DO NORTE", "32", "32"),
    ("XIQUE XIQUE", "CHIQUE CHIQUE", "25", "25"),
    ("CHOCOLATTO", "XOCOLATO", "30", "30"),
    ("YPÊ", "IPE", "3", "3"),
    ("TECHNOLOGIA FORTE", "TECNOLOGIA FORTE", "9", "9"),
    ("SABOR DA TERRA", "SABOR DA TERRA", "43", "43"),
    ("SUPER BOM", "SUPERBOM", "30", "30"),
    ("WIKI CASA", "VIKI CASA", "35", "35"),
    ("GELATTO MIO", "JELATO MIO", "30", "30"),
    ("MUNDO PET LTDA", "MUNDO PET", "31", "31"),
    ("QUEIJARIA", "KEIJARIA", "29", "29"),
    ("VITALLIS", "VITALIS", "5", "5"),
    ("NATURAL ONE", "NATURALONE", "32", "32"),
    ("ESTRELA", "ESTRELLA", "28", "28"),
]

NAO_DEVE_ALERTAR = [
    ("NUTRIMAX", "PETROBRASIL", "29", "29"),
    ("BELLA", "ZETA", "44", "44"),
    ("CASA BELA", "FERRAGENS SILVA", "35", "35"),
    ("PHARMA VIDA", "AUTO PEÇAS VIDA NOVA", "5", "12"),
    ("SOL", "LUA", "25", "25"),
    ("ACME", "OMEGA", "9", "9"),
    ("BOTICA", "TECNICA", "3", "3"),
    ("MARAVILHA", "MARAJOARA", "30", "30"),
    ("CAFE BRASIL", "BRASIL", "30", "30"),  # só palavra genérica em comum
    ("TRIUNFO", "TRIUNFO", "25", "9"),        # idêntica mas classe distante: cai para 70? ver abaixo
]


@pytest.mark.parametrize("carteira,nova,ca,cb", DEVE_ALERTAR)
def test_deve_alertar(carteira, nova, ca, cb):
    r = comparar(carteira, nova, [ca], [cb])
    assert r.alerta, (carteira, nova, r)


@pytest.mark.parametrize("carteira,nova,ca,cb", NAO_DEVE_ALERTAR[:-1])
def test_nao_deve_alertar(carteira, nova, ca, cb):
    r = comparar(carteira, nova, [ca], [cb])
    assert not r.alerta, (carteira, nova, r)


def test_identica_em_classe_diferente_fica_no_limiar():
    # Marca idêntica em outra classe ainda pode gerar oposição (ex.: alto renome),
    # então fica exatamente no limiar e aparece para o agente decidir.
    r = comparar("TRIUNFO", "TRIUNFO", ["25"], ["9"])
    assert r.nota == 70 and "classes diferentes" in r.motivo


@pytest.mark.parametrize("carteira,nova,ca,cb", DEVE_ALERTAR + NAO_DEVE_ALERTAR)
def test_atalho_do_minimo_nao_muda_o_alerta(carteira, nova, ca, cb):
    # A triagem rápida do painel (minimo=70) tem que dar o mesmo alerta que a comparação completa.
    completo = comparar(carteira, nova, [ca], [cb])
    rapido = comparar(carteira, nova, [ca], [cb], minimo=70)
    assert completo.alerta == rapido.alerta
    if rapido.alerta:
        assert rapido.nota == completo.nota


def test_marca_sem_nome_nao_casa():
    assert comparar("NUTRIMAX", "", ["29"], ["29"]).nota == 0


def test_fonetica_basica():
    assert fonetica("Pharmácia") == fonetica("farmassia")
    assert fonetica("Chave") == fonetica("Xave")


def test_prazo_de_60_dias():
    assert prazo_seguro(date(2026, 12, 1)) == date(2027, 1, 30)
    # 30/01/2027 é sábado: prazo estimado vai para segunda, 01/02/2027
    assert prazo_estimado(date(2026, 12, 1)) == date(2027, 2, 1)


def test_feriados():
    assert not dia_util(date(2026, 12, 25))
    assert not dia_util(date(2027, 3, 26))  # Sexta-feira Santa de 2027
    assert dia_util(date(2027, 2, 1))
