"""Busca as notícias das fontes configuradas."""

from __future__ import annotations

import calendar
import gzip
import html
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import feedparser

AGENTE = "TorqInk/1.0 (+leitor pessoal de notícias para e-reader)"


@dataclass
class Noticia:
    titulo: str
    resumo: str
    publicada: datetime | None
    link: str = ""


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


def _ler_feed(corpo: bytes):
    """RSS ou Atom."""
    for entrada in feedparser.parse(corpo).entries:
        yield entrada.get("title", ""), entrada.get("summary", ""), _data(entrada), entrada.get("link", "")


def _ler_sitemap(corpo: bytes):
    """Sitemap de notícias do Google News (urlset com news:news).

    Alguns sites, como o Diário do Nordeste, mantêm as últimas notícias só
    nesse formato; ele traz título e horário, mas não resumo.
    """
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9",
          "n": "http://www.google.com/schemas/sitemap-news/0.9"}
    for url in ET.fromstring(corpo).findall("s:url", ns):
        titulo = url.findtext("n:news/n:title", default="", namespaces=ns)
        quando = url.findtext("n:news/n:publication_date", default="", namespaces=ns).strip()
        publicada = None
        if quando:
            publicada = datetime.fromisoformat(quando.replace("Z", "+00:00")).astimezone(timezone.utc)
        yield titulo, "", publicada, (url.findtext("s:loc", default="", namespaces=ns) or "").strip()


def _baixar(url: str) -> bytes:
    """GET com uma nova tentativa após 3 s, para soluços como 403/5xx momentâneos."""
    for tentativa in (1, 2):
        try:
            pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(pedido, timeout=20) as resposta:
                corpo = resposta.read()
            break
        except Exception:
            if tentativa == 2:
                raise
            time.sleep(3)
    if corpo[:2] == b"\x1f\x8b":  # o g1 manda gzip mesmo sem pedirmos
        corpo = gzip.decompress(corpo)
    return corpo


def buscar_fonte(nome: str, url: str, limite: int, horas_maximas: int, agora: datetime,
                 usar_resumo: bool = True, ignorar: list[str] | None = None) -> Secao:
    """`ignorar`: trechos de título (sem diferenciar maiúsculas) que tiram a notícia da edição."""
    secao = Secao(nome)
    ignorar = [trecho.casefold() for trecho in (ignorar or [])]
    try:
        corpo = _baixar(url)
        ler = _ler_sitemap if b"<urlset" in corpo[:1000] else _ler_feed
        entradas = list(ler(corpo))
    except Exception as erro:  # uma fonte fora do ar não derruba o jornal
        secao.erro = str(erro)
        print(f"[aviso] {nome}: {erro}", file=sys.stderr)
        return secao

    corte = agora - timedelta(hours=horas_maximas)
    noticias = []
    for titulo, resumo, publicada, link in entradas:
        titulo = _limpar(titulo)
        if not titulo or (publicada and publicada < corte):
            continue
        if any(trecho in titulo.casefold() for trecho in ignorar):
            continue
        resumo = _limpar(resumo) if usar_resumo else ""
        if resumo.lower().startswith(titulo.lower()):
            resumo = resumo[len(titulo):].lstrip(" .:-–—")
        noticias.append(Noticia(titulo, resumo, publicada, link.strip()))

    sem_data = datetime.min.replace(tzinfo=timezone.utc)
    noticias.sort(key=lambda n: n.publicada or sem_data, reverse=True)
    secao.noticias = noticias[:limite]
    return secao
