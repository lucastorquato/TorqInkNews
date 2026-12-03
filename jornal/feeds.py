"""Busca as notícias das fontes configuradas."""

from __future__ import annotations

import calendar
import gzip
import html
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import feedparser

AGENTE = "TorqInk/1.0 (+leitor pessoal de notícias para e-reader)"


@dataclass
class Noticia:
    titulo: str
    resumo: str
    publicada: datetime | None


@dataclass
class Secao:
    nome: str
    noticias: list[Noticia] = field(default_factory=list)
    erro: str | None = None


_INLINE = r"</?(a|b|i|em|strong|span|u|small|sup|sub)\b[^>]*>"
_LEIA_MAIS = re.compile(r"\s*(Leia mais|Continue lendo|Saiba mais)\b.*$", re.IGNORECASE)


def _limpar(texto: str) -> str:
    texto = re.sub(_INLINE, "", texto or "", flags=re.IGNORECASE)
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = html.unescape(texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    texto = re.sub(r"\s+([,.;:!?])", r"\1", texto)
    return _LEIA_MAIS.sub("", texto).strip()


def _data(entrada) -> datetime | None:
    for chave in ("published_parsed", "updated_parsed"):
        valor = entrada.get(chave)
        if valor:
            return datetime.fromtimestamp(calendar.timegm(valor), tz=timezone.utc)
    return None


def buscar_fonte(nome: str, url: str, limite: int, horas_maximas: int, agora: datetime,
                 usar_resumo: bool = True) -> Secao:
    secao = Secao(nome)
    try:
        pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(pedido, timeout=20) as resposta:
            corpo = resposta.read()
        if corpo[:2] == b"\x1f\x8b":  # o g1 manda gzip mesmo sem pedirmos
            corpo = gzip.decompress(corpo)
        feed = feedparser.parse(corpo)
    except Exception as erro:  # uma fonte fora do ar não derruba o jornal
        secao.erro = str(erro)
        print(f"[aviso] {nome}: {erro}", file=sys.stderr)
        return secao

    corte = agora - timedelta(hours=horas_maximas)
    noticias = []
    for entrada in feed.entries:
        titulo = _limpar(entrada.get("title", ""))
        if not titulo:
            continue
        publicada = _data(entrada)
        if publicada and publicada < corte:
            continue
        resumo = _limpar(entrada.get("summary", "")) if usar_resumo else ""
        if resumo.lower().startswith(titulo.lower()):
            resumo = resumo[len(titulo):].lstrip(" .:-–—")
        noticias.append(Noticia(titulo, resumo, publicada))

    sem_data = datetime.min.replace(tzinfo=timezone.utc)
    noticias.sort(key=lambda n: n.publicada or sem_data, reverse=True)
    secao.noticias = noticias[:limite]
    return secao
