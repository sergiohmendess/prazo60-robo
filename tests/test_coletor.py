"""Coletor sem internet: simula as respostas do portal do INPI."""
import io
import zipfile
from datetime import date

import pytest

from prazo60 import coletor


def _zip_valido() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("RM.xml", '<revista numero="1" data="01/12/2026"/>')
    return buf.getvalue()


class _Resposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _simular(monkeypatch, publicadas: set[int]):
    pedidos = []

    def falso_urlopen(req, timeout=0):
        numero = int(req.full_url.rsplit("RM", 1)[1].split(".")[0])
        pedidos.append(numero)
        if numero in publicadas:
            return _Resposta(_zip_valido())
        return _Resposta(b"<!DOCTYPE html><html>pagina do INPI</html>")

    monkeypatch.setattr(coletor.urllib.request, "urlopen", falso_urlopen)
    return pedidos


def test_pula_edicao_da_semana_ainda_nao_publicada(monkeypatch, tmp_path):
    # Terça de manhã: a 2918 ainda não saiu, a 2917 e anteriores existem.
    _simular(monkeypatch, publicadas={2917, 2916, 2915})
    arquivos = coletor.baixar_ultimas(3, tmp_path, hoje=date(2026, 12, 8))
    assert [a.name for a in arquivos] == ["RM2917.zip", "RM2916.zip", "RM2915.zip"]


def test_nao_baixa_de_novo_o_que_ja_existe(monkeypatch, tmp_path):
    pedidos = _simular(monkeypatch, publicadas={2917})
    coletor.baixar(2917, tmp_path)
    coletor.baixar(2917, tmp_path)
    assert pedidos == [2917]


def test_falha_alto_se_o_endereco_mudou(monkeypatch, tmp_path):
    pedidos = _simular(monkeypatch, publicadas=set())
    with pytest.raises(RuntimeError, match="endereço do INPI"):
        coletor.baixar_ultimas(8, tmp_path, hoje=date(2026, 12, 8))
    assert len(pedidos) == 3  # não fica voltando no tempo para sempre
