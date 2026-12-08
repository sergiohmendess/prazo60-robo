"""Motor de casamento v1: quão parecido é um pedido novo com uma marca da carteira.

Nota de 0 a 100 com o motivo, combinando:
  1. fonética em português (como a marca soa)
  2. radical comum (início igual, ex.: NUTRIMAX x NUTRIMAIS)
  3. uma marca contida na outra (ex.: BELLA x BELLA VITA)
  4. distância de grafia entre as formas fonéticas
  5. afinidade de classe NCL (mesma classe pesa mais)

É uma triagem para o agente humano decidir, não uma opinião jurídica.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

# Palavras que quase nunca dão distintividade a uma marca.
PALAVRAS_GENERICAS = {
    "ltda", "me", "epp", "eireli", "sa", "s/a", "the", "de", "da", "do", "das", "dos",
    "e", "and", "&", "brasil", "brazil", "br", "store", "loja", "shop", "oficial",
    "com", "online", "group", "grupo",
}

LIMIAR_ALERTA = 70


def normalizar(texto: str) -> str:
    texto = texto.replace("ç", "s").replace("Ç", "S")  # "ç" soa "s", não "k"
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    palavras = re.findall(r"[a-z0-9]+", sem_acento.lower())
    return " ".join(p for p in palavras if p not in PALAVRAS_GENERICAS)


_REGRAS = [
    (r"ph", "f"), (r"th", "t"), (r"sch", "x"), (r"sh", "x"), (r"ch", "x"),
    (r"lh", "li"), (r"nh", "ni"), (r"qu(?=[ei])", "k"), (r"qu", "k"), (r"gu(?=[ei])", "g"),
    (r"c(?=[eiy])", "s"), (r"c", "k"), (r"ç", "s"), (r"ss", "s"), (r"sc(?=[ei])", "s"),
    (r"(?<=[aeiou])s(?=[aeiou])", "z"), (r"z$", "s"), (r"x(?=[ei])", "x"),
    (r"y", "i"), (r"w", "v"), (r"ck", "k"), (r"k+", "k"),
    (r"g(?=[ei])", "j"), (r"^h", ""), (r"(?<=[^cslnp])h", ""),
    (r"(?<=[aeiou])l(?=[^aeiou]|$)", "u"),  # "mal" soa "mau"
    (r"am$", "ao"), (r"(?<=[aeiou])n$", "m"),
    (r"([a-z])\1+", r"\1"),  # letras dobradas
]


def fonetica(texto: str) -> str:
    """Forma aproximada de como a palavra soa em português do Brasil."""
    saida = []
    for palavra in normalizar(texto).split():
        if palavra.isdigit():
            saida.append(palavra)
            continue
        for padrao, troca in _REGRAS:
            palavra = re.sub(padrao, troca, palavra)
        saida.append(palavra)
    return " ".join(saida)


def _sem_espaco(texto: str) -> str:
    return texto.replace(" ", "")


def _radical(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


@dataclass
class Resultado:
    nota: int
    motivo: str
    mesma_classe: bool

    @property
    def alerta(self) -> bool:
        return self.nota >= LIMIAR_ALERTA


def comparar(marca_carteira: str, marca_nova: str,
             classes_carteira: list[str] | None = None,
             classes_nova: list[str] | None = None) -> Resultado:
    na, nb = normalizar(marca_carteira), normalizar(marca_nova)
    fa, fb = _sem_espaco(fonetica(marca_carteira)), _sem_espaco(fonetica(marca_nova))
    if not fa or not fb:
        return Resultado(0, "sem nome comparável (figurativa ou só palavras genéricas)", False)

    motivos: list[tuple[int, str]] = []
    if _sem_espaco(na) == _sem_espaco(nb):
        motivos.append((100, "grafia idêntica"))
    if fa == fb:
        motivos.append((95, "som idêntico"))
    curta, longa = sorted((fa, fb), key=len)
    if len(curta) >= 4 and curta in longa:
        motivos.append((85, "uma marca contida na outra"))
    rad = _radical(fa, fb)
    if rad >= 5 or (rad >= 4 and rad >= 0.6 * min(len(fa), len(fb))):
        motivos.append((min(80, 55 + 5 * rad), f"radical comum de {rad} letras"))
    similar = SequenceMatcher(None, fa, fb).ratio()
    motivos.append((round(similar * 90), f"som {round(similar * 100)}% parecido"))

    base, motivo = max(motivos)

    ca, cb = set(classes_carteira or []), set(classes_nova or [])
    mesma = bool(ca & cb)
    if ca and cb and not mesma:
        base = round(base * 0.7)
        motivo += "; classes diferentes"
    elif mesma:
        motivo += "; mesma classe"
    return Resultado(max(0, min(100, base)), motivo, mesma)
