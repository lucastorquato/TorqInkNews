"""Diagrama a edição numa imagem do tamanho da tela."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

from .edicao import data_por_extenso, nome_edicao
from .feeds import Noticia, Secao

PRETO, ESCURO, CLARO, BRANCO = 0, 85, 170, 255
MARGEM = 22


class Fontes:
    def __init__(self, tipografia: dict[str, str]):
        self._arquivos = tipografia
        self._cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

    def __call__(self, papel: str, tamanho: int) -> ImageFont.FreeTypeFont:
        chave = (papel, tamanho)
        if chave not in self._cache:
            self._cache[chave] = ImageFont.truetype(self._arquivos[papel], tamanho)
        return self._cache[chave]


def quebrar(texto: str, fonte: ImageFont.FreeTypeFont, largura: int, max_linhas: int) -> list[str]:
    """Quebra em linhas que cabem em `largura`; corta com reticências."""
    palavras = texto.split()
    linhas: list[str] = []
    atual = ""
    for i, palavra in enumerate(palavras):
        tentativa = f"{atual} {palavra}".strip()
        if fonte.getlength(tentativa) <= largura or not atual:
            atual = tentativa
            continue
        linhas.append(atual)
        atual = palavra
        if len(linhas) == max_linhas:
            ultima = linhas[-1]
            while ultima and fonte.getlength(ultima + "…") > largura:
                ultima = ultima.rsplit(" ", 1)[0] if " " in ultima else ultima[:-1]
            linhas[-1] = ultima.rstrip(" ,;:.") + "…"
            return linhas
    if atual:
        linhas.append(atual)
    return linhas


@dataclass
class Estilo:
    titulo: int
    titulo_linhas: int
    resumo: int
    resumo_linhas: int
    espaco_depois: int


MANCHETE = Estilo(titulo=22, titulo_linhas=3, resumo=13, resumo_linhas=3, espaco_depois=10)
NOTA = Estilo(titulo=15, titulo_linhas=3, resumo=12, resumo_linhas=2, espaco_depois=7)
META = 11  # fonte · horário
CABECALHO_SECAO = 24
TITULO_MAX = 56  # o nome do jornal encolhe até caber na largura
RECUO = 24  # espaço do número da notícia, à esquerda do texto


@dataclass
class Numerada:
    """Notícia que saiu na capa, com o número que o leitor usa para achá-la."""

    numero: int
    fonte: str
    noticia: Noticia


class Diagramador:
    def __init__(self, config: dict, fontes: Fontes, fuso: ZoneInfo):
        self.larg = config["tela"]["largura"]
        self.alt = config["tela"]["altura"]
        self.config = config
        self.fontes = fontes
        self.fuso = fuso
        self.util = self.larg - 2 * MARGEM
        self.texto = self.util - RECUO  # largura do texto ao lado do número

    # ---- medidas -------------------------------------------------------

    def _altura_linha(self, papel: str, tamanho: int) -> int:
        return round(tamanho * 1.22)

    def _linhas_noticia(self, n: Noticia, estilo: Estilo, com_resumo: bool):
        titulo = quebrar(n.titulo, self.fontes("manchete", estilo.titulo), self.texto, estilo.titulo_linhas)
        resumo = []
        if com_resumo and n.resumo:
            resumo = quebrar(n.resumo, self.fontes("texto", estilo.resumo), self.texto, estilo.resumo_linhas)
        return titulo, resumo

    def altura_noticia(self, n: Noticia, estilo: Estilo, com_resumo: bool) -> int:
        titulo, resumo = self._linhas_noticia(n, estilo, com_resumo)
        h = len(titulo) * self._altura_linha("manchete", estilo.titulo)
        if resumo:
            h += 3 + len(resumo) * self._altura_linha("texto", estilo.resumo)
        if n.publicada:
            h += 1 + self._altura_linha("detalhe", META)
        return h + estilo.espaco_depois

    # ---- desenho -------------------------------------------------------

    def desenhar_noticia(self, d: ImageDraw.ImageDraw, y: int, n: Noticia, estilo: Estilo,
                         com_resumo: bool, numero: int, fonte_nome: str | None = None) -> int:
        titulo, resumo = self._linhas_noticia(n, estilo, com_resumo)
        f_titulo = self.fontes("manchete", estilo.titulo)
        self.desenhar_numero(d, y, numero, estilo.titulo)
        x = MARGEM + RECUO
        for linha in titulo:
            d.text((x, y), linha, font=f_titulo, fill=PRETO)
            y += self._altura_linha("manchete", estilo.titulo)
        if resumo:
            y += 3
            f_resumo = self.fontes("texto", estilo.resumo)
            for linha in resumo:
                d.text((x, y), linha, font=f_resumo, fill=PRETO)
                y += self._altura_linha("texto", estilo.resumo)
        if n.publicada:
            y += 1
            hora = n.publicada.astimezone(self.fuso).strftime("%H:%M")
            meta = f"{fonte_nome} · {hora}" if fonte_nome else hora
            d.text((x, y), meta, font=self.fontes("detalhe", META), fill=ESCURO)
            y += self._altura_linha("detalhe", META)
        return y + estilo.espaco_depois

    def desenhar_numero(self, d: ImageDraw.ImageDraw, y: int, numero: int, tamanho_titulo: int) -> None:
        """Selo preto com o número, alinhado à primeira linha do título."""
        f = self.fontes("manchete", 11 if numero < 10 else 10)
        lado = 17
        topo = y + max(0, (self._altura_linha("manchete", tamanho_titulo) - lado) // 2)
        d.rounded_rectangle([MARGEM, topo, MARGEM + lado, topo + lado], radius=3, fill=PRETO)
        rotulo = str(numero)
        caixa = d.textbbox((0, 0), rotulo, font=f)
        tx = MARGEM + (lado + 1 - (caixa[2] - caixa[0])) / 2 - caixa[0]
        ty = topo + (lado + 1 - (caixa[3] - caixa[1])) / 2 - caixa[1]
        d.text((tx, ty), rotulo, font=f, fill=BRANCO)

    def desenhar_secao(self, d: ImageDraw.ImageDraw, y: int, nome: str) -> int:
        f = self.fontes("manchete", 11)
        rotulo = " ".join(nome.upper())
        d.text((MARGEM, y + 4), rotulo, font=f, fill=PRETO)
        x = MARGEM + f.getlength(rotulo) + 10
        d.line([(x, y + 11), (self.larg - MARGEM, y + 11)], fill=PRETO, width=1)
        return y + CABECALHO_SECAO

    def cabecalho(self, d: ImageDraw.ImageDraw, edicao: datetime) -> int:
        y = 12
        f_meta = self.fontes("detalhe", 12)
        data = data_por_extenso(edicao)
        d.text((MARGEM, y), data[0].upper() + data[1:], font=f_meta, fill=PRETO)
        rotulo = nome_edicao(edicao)
        d.text((self.larg - MARGEM - f_meta.getlength(rotulo), y), rotulo, font=f_meta, fill=PRETO)
        y += 20
        d.line([(MARGEM, y), (self.larg - MARGEM, y)], fill=PRETO, width=1)

        titulo = self.config["titulo"]
        tamanho = TITULO_MAX
        while tamanho > 20 and self.fontes("titulo", tamanho).getlength(titulo) > self.util:
            tamanho -= 2
        f_titulo = self.fontes("titulo", tamanho)
        caixa = d.textbbox((0, 0), titulo, font=f_titulo)
        x = (self.larg - (caixa[2] - caixa[0])) // 2 - caixa[0]
        d.text((x, y + 6 - caixa[1]), titulo, font=f_titulo, fill=PRETO)
        y += 6 + (caixa[3] - caixa[1]) + 6

        lema = self.config.get("lema")
        if lema:
            f_lema = self.fontes("detalhe", 12)
            d.text(((self.larg - f_lema.getlength(lema)) // 2, y), lema, font=f_lema, fill=ESCURO)
            y += 18
        d.line([(MARGEM, y), (self.larg - MARGEM, y)], fill=PRETO, width=3)
        d.line([(MARGEM, y + 5), (self.larg - MARGEM, y + 5)], fill=PRETO, width=1)
        return y + 14

    def rodape(self, d: ImageDraw.ImageDraw, gerado: datetime, proxima: datetime, falhas: list[str]) -> None:
        f = self.fontes("detalhe", META)
        prox = "meia-noite" if proxima.hour == 0 else f"{proxima.hour}h"
        texto = f"Atualizado às {gerado.strftime('%H:%M')} · próxima edição: {prox}"
        if falhas:
            texto += " · fora do ar: " + ", ".join(falhas)
        y = self.alt - 22
        d.line([(MARGEM, y - 6), (self.larg - MARGEM, y - 6)], fill=PRETO, width=1)
        d.text(((self.larg - f.getlength(texto)) // 2, y), texto, font=f, fill=ESCURO)

    # ---- edição --------------------------------------------------------

    def diagramar(self, secoes: list[Secao], edicao: datetime, gerado: datetime,
                  proxima: datetime) -> tuple[Image.Image, list[Numerada]]:
        img = Image.new("L", (self.larg, self.alt), BRANCO)
        d = ImageDraw.Draw(img)
        topo = self.cabecalho(d, edicao)
        limite = self.alt - 34

        com_noticias = [s for s in secoes if s.noticias]
        falhas = [s.nome for s in secoes if s.erro]
        # A manchete é a notícia datada mais recente; feeds sem data (UOL) não disputam.
        sem_data = datetime.min.replace(tzinfo=timezone.utc)
        manchete_secao = max(com_noticias, key=lambda s: s.noticias[0].publicada or sem_data)
        manchete = manchete_secao.noticias[0]
        resto = [(s.nome, [n for n in s.noticias if n is not manchete]) for s in com_noticias]
        resto = [(nome, ns) for nome, ns in resto if ns]
        resumos = {id(n): True for _, ns in resto for n in ns}

        def altura_total() -> int:
            h = self.altura_noticia(manchete, MANCHETE, True)
            for _, ns in resto:
                h += CABECALHO_SECAO + sum(self.altura_noticia(n, NOTA, resumos[id(n)]) for n in ns)
            return h

        # Se não couber: primeiro some o resumo das notas (de baixo para cima),
        # depois saem notas da seção mais cheia.
        disponivel = limite - topo
        ordem_resumos = [n for _, ns in reversed(resto) for n in reversed(ns)]
        while altura_total() > disponivel and ordem_resumos:
            resumos[id(ordem_resumos.pop(0))] = False
        while altura_total() > disponivel and resto:
            i = max(range(len(resto)), key=lambda k: (len(resto[k][1]), k))
            resto[i][1].pop()
            resto = [(nome, ns) for nome, ns in resto if ns]
        # Sobrou espaço depois dos cortes? Devolve resumos, de cima para baixo.
        for _, ns in resto:
            for n in ns:
                if not resumos[id(n)] and n.resumo:
                    resumos[id(n)] = True
                    if altura_total() > disponivel:
                        resumos[id(n)] = False

        numeradas = [Numerada(1, manchete_secao.nome, manchete)]
        y = self.desenhar_noticia(d, topo, manchete, MANCHETE, True, 1, manchete_secao.nome)
        for nome, ns in resto:
            y = self.desenhar_secao(d, y, nome)
            for n in ns:
                numeradas.append(Numerada(len(numeradas) + 1, nome, n))
                y = self.desenhar_noticia(d, y, n, NOTA, resumos[id(n)], numeradas[-1].numero)

        self.rodape(d, gerado, proxima, falhas)
        return img, numeradas
