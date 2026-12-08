"""Leitura do XML de Marcas da RPI (Revista da Propriedade Industrial) do INPI.

Estrutura conforme o manual oficial "layout .xml da RPI Marcas" (v1.03):

    <revista numero="2917" data="01/12/2026">
      <processo numero="123456789" data-deposito="dd/mm/aaaa">
        <despachos>
          <despacho codigo="IPAS009" nome="Publicação de pedido de registro para oposição ...">
            <texto-complementar>...</texto-complementar>
          </despacho>
        </despachos>
        <titulares><titular nome-razao-social="..." pais="BR" uf="SP"/></titulares>
        <marca apresentacao="Nominativa" natureza="De Produto"><nome>XYZ</nome></marca>
        <classe-nice codigo="25" edicao="..."><especificacao>...</especificacao></classe-nice>
        <procurador>NOME DO PROCURADOR</procurador>
      </processo>
    </revista>

O arquivo semanal tem dezenas de milhares de processos, por isso a leitura é feita
em streaming (iterparse), sem carregar o arquivo inteiro na memória.
"""
from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Iterator
import xml.etree.ElementTree as ET

# Despacho que abre o prazo de 60 dias para oposição de terceiros.
DESPACHOS_OPOSICAO = {"IPAS009"}


@dataclass
class Processo:
    numero: str
    rpi: int
    data_rpi: date | None
    data_deposito: date | None = None
    despachos: list[tuple[str, str]] = field(default_factory=list)  # (codigo, nome)
    titulares: list[str] = field(default_factory=list)
    marca: str = ""
    apresentacao: str = ""
    natureza: str = ""
    classes_nice: list[str] = field(default_factory=list)
    procurador: str = ""

    @property
    def aberto_para_oposicao(self) -> bool:
        return any(cod in DESPACHOS_OPOSICAO for cod, _ in self.despachos)


def _data(texto: str | None) -> date | None:
    if not texto:
        return None
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto.strip(), formato).date()
        except ValueError:
            continue
    return None


def _limpo(texto: str | None) -> str:
    return " ".join((texto or "").split())


def abrir_xml(caminho: Path) -> io.BufferedIOBase:
    """Abre o XML direto, ou o primeiro .xml de dentro de um .zip."""
    caminho = Path(caminho)
    if caminho.suffix.lower() == ".zip":
        zf = zipfile.ZipFile(caminho)
        nomes = [n for n in zf.namelist() if n.lower().endswith(".xml")]
        if not nomes:
            raise ValueError(f"Nenhum .xml dentro de {caminho}")
        return zf.open(nomes[0])
    return open(caminho, "rb")


def ler_processos(caminho: Path) -> Iterator[Processo]:
    """Percorre todos os <processo> de uma RPI de Marcas."""
    numero_rpi = 0
    data_rpi = None
    with abrir_xml(caminho) as fonte:
        for evento, el in ET.iterparse(fonte, events=("start", "end")):
            if evento == "start" and el.tag == "revista":
                numero_rpi = int(el.get("numero", "0") or 0)
                data_rpi = _data(el.get("data"))
            elif evento == "end" and el.tag == "processo":
                yield _montar(el, numero_rpi, data_rpi)
                el.clear()


def _montar(el: ET.Element, rpi: int, data_rpi: date | None) -> Processo:
    p = Processo(
        numero=el.get("numero", "").strip(),
        rpi=rpi,
        data_rpi=data_rpi,
        data_deposito=_data(el.get("data-deposito")),
    )
    for d in el.iter("despacho"):
        p.despachos.append((d.get("codigo", "").strip(), _limpo(d.get("nome"))))
    for t in el.iter("titular"):
        nome = _limpo(t.get("nome-razao-social"))
        if nome:
            p.titulares.append(nome)
    marca = el.find("marca")
    if marca is not None:
        p.apresentacao = _limpo(marca.get("apresentacao"))
        p.natureza = _limpo(marca.get("natureza"))
        p.marca = _limpo(marca.findtext("nome"))
    for c in el.iter("classe-nice"):
        cod = (c.get("codigo") or "").strip()
        if cod:
            p.classes_nice.append(cod.lstrip("0") or "0")
    # O procurador do processo é filho direto de <processo>; dentro de <protocolo>
    # (petições) há outro procurador, que não é o representante do pedido.
    proc = el.find("procurador")
    if proc is not None:
        p.procurador = _limpo(proc.text)
    return p
