"""O que acompanha a imagem da capa: o livro (EPUB) da edição, o catálogo que o
plugin lista no aparelho e uma página de detalhes por notícia.

No aparelho, Home > Plugins > TorqInkNews lista as notícias numeradas como na
capa. Selecionar uma abre a página de detalhes; Fetch baixa o EPUB da edição.
O download pelo catálogo limpa o cache do livro, por isso o EPUB pode ficar
sempre no mesmo caminho (o download automático na hora de dormir não limpa).
"""

from __future__ import annotations

import io
import json
import os
import zipfile
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

import qrcode

from .edicao import data_por_extenso, nome_edicao
from .render import Numerada

ARQUIVO_LIVRO = "jornal.epub"


def _hora(n: Numerada, fuso: ZoneInfo) -> str:
    return n.noticia.publicada.astimezone(fuso).strftime("%H:%M") if n.noticia.publicada else ""


def _assinatura(n: Numerada, fuso: ZoneInfo) -> str:
    hora = _hora(n, fuso)
    return f"{n.fonte} · {hora}" if hora else n.fonte


def _qr_png(link: str) -> bytes:
    img = qrcode.make(link, box_size=4, border=2)
    saida = io.BytesIO()
    img.save(saida, format="PNG")
    return saida.getvalue()


# ---- livro ----------------------------------------------------------------

XHTML = """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="pt-BR" xml:lang="pt-BR">
<head><meta charset="utf-8"/><title>{titulo}</title><link rel="stylesheet" type="text/css" href="estilo.css"/></head>
<body>
{corpo}
</body>
</html>
"""

CSS = """body { font-family: serif; line-height: 1.35; }
h1 { font-size: 1.35em; line-height: 1.2; margin: 0 0 0.3em; }
p.meta { font-style: italic; margin: 0 0 1em; }
p.link { font-size: 0.8em; word-wrap: break-word; }
div.qr { text-align: center; margin-top: 1.2em; }
div.qr img { width: 45%; }
div.capa { text-align: center; }
div.capa img { width: 100%; }
ol.sumario li { margin-bottom: 0.5em; }
"""


def _capitulo(n: Numerada, fuso: ZoneInfo) -> str:
    partes = [
        f"<h1>{n.numero}. {escape(n.noticia.titulo)}</h1>",
        f'<p class="meta">{escape(_assinatura(n, fuso))}</p>',
    ]
    if n.noticia.resumo:
        partes.append(f"<p>{escape(n.noticia.resumo)}</p>")
    else:
        partes.append("<p><i>A fonte não envia resumo desta notícia.</i></p>")
    if n.noticia.link:
        partes += [
            '<div class="qr">',
            f'<img src="qr{n.numero:02d}.png" alt="QR code da matéria completa"/>',
            "<p>Aponte a câmera do celular para ler a matéria completa.</p>",
            "</div>",
            f'<p class="link">{escape(n.noticia.link)}</p>',
        ]
    return XHTML.format(titulo=escape(n.noticia.titulo), corpo="\n".join(partes))


def gravar_livro(caminho: str, config: dict, edicao: datetime, numeradas: list[Numerada],
                 capa_png: bytes, fuso: ZoneInfo) -> None:
    titulo = f"{config['titulo']} · {nome_edicao(edicao)} · {edicao.strftime('%d/%m/%Y')}"
    identificador = f"urn:torqinknews:{edicao.strftime('%Y-%m-%dT%H')}"
    modificado = datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")

    arquivos: list[tuple[str, str, str | bytes]] = []  # (id, nome, conteúdo)
    arquivos.append(("capa", "capa.xhtml", XHTML.format(
        titulo="Capa",
        corpo=f'<div class="capa"><img src="capa.png" alt="Capa da {escape(nome_edicao(edicao))}"/></div>')))
    itens = "\n".join(
        f'<li><a href="n{n.numero:02d}.xhtml">{escape(n.noticia.titulo)}</a> '
        f'<i>({escape(_assinatura(n, fuso))})</i></li>'
        for n in numeradas
    )
    arquivos.append(("sumario", "sumario.xhtml", XHTML.format(
        titulo="Sumário",
        corpo=f"<h1>{escape(config['titulo'])}</h1>\n"
              f'<p class="meta">{escape(data_por_extenso(edicao))}, {escape(nome_edicao(edicao))}</p>\n'
              f'<ol class="sumario">\n{itens}\n</ol>')))
    for n in numeradas:
        arquivos.append((f"n{n.numero:02d}", f"n{n.numero:02d}.xhtml", _capitulo(n, fuso)))

    nav_itens = '<li><a href="sumario.xhtml">Sumário</a></li>\n' + "\n".join(
        f'<li><a href="n{n.numero:02d}.xhtml">{n.numero}. {escape(n.noticia.titulo)}</a></li>' for n in numeradas
    )
    nav = XHTML.format(titulo="Sumário", corpo=f'<nav epub:type="toc" id="toc"><h1>Sumário</h1>\n<ol>\n{nav_itens}\n</ol></nav>')

    pontos = [("sumario.xhtml", "Sumário")] + [(f"n{n.numero:02d}.xhtml", f"{n.numero}. {n.noticia.titulo}") for n in numeradas]
    ncx = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
        f'<head><meta name="dtb:uid" content="{identificador}"/></head>\n'
        f"<docTitle><text>{escape(titulo)}</text></docTitle>\n<navMap>\n"
        + "\n".join(
            f'<navPoint id="p{i}" playOrder="{i}"><navLabel><text>{escape(rotulo)}</text></navLabel>'
            f'<content src="{href}"/></navPoint>'
            for i, (href, rotulo) in enumerate(pontos, 1)
        )
        + "\n</navMap>\n</ncx>\n"
    )

    manifesto = [
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
        '<item id="css" href="estilo.css" media-type="text/css"/>',
        '<item id="capa-img" href="capa.png" media-type="image/png" properties="cover-image"/>',
    ]
    manifesto += [f'<item id="{i}" href="{nome}" media-type="application/xhtml+xml"/>' for i, nome, _ in arquivos]
    manifesto += [
        f'<item id="qr{n.numero:02d}" href="qr{n.numero:02d}.png" media-type="image/png"/>'
        for n in numeradas if n.noticia.link
    ]
    opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="pt-BR">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="uid">{identificador}</dc:identifier>
<dc:title>{escape(titulo)}</dc:title>
<dc:creator>{escape(config['titulo'])}</dc:creator>
<dc:language>pt-BR</dc:language>
<dc:date>{edicao.date().isoformat()}</dc:date>
<meta property="dcterms:modified">{modificado}</meta>
<meta name="cover" content="capa-img"/>
</metadata>
<manifest>
{chr(10).join(manifesto)}
</manifest>
<spine toc="ncx">
{chr(10).join(f'<itemref idref="{i}"/>' for i, _, _ in arquivos)}
</spine>
</package>
"""
    container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
"""
    with zipfile.ZipFile(caminho, "w") as z:
        # O mimetype vem primeiro e sem compressão, como a especificação exige.
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        deflate = {"compress_type": zipfile.ZIP_DEFLATED}
        z.writestr("META-INF/container.xml", container, **deflate)
        z.writestr("OEBPS/content.opf", opf, **deflate)
        z.writestr("OEBPS/nav.xhtml", nav, **deflate)
        z.writestr("OEBPS/toc.ncx", ncx, **deflate)
        z.writestr("OEBPS/estilo.css", CSS, **deflate)
        z.writestr("OEBPS/capa.png", capa_png)
        for _, nome, conteudo in arquivos:
            z.writestr(f"OEBPS/{nome}", conteudo, **deflate)
        for n in numeradas:
            if n.noticia.link:
                z.writestr(f"OEBPS/qr{n.numero:02d}.png", _qr_png(n.noticia.link))


# ---- catálogo e detalhes ---------------------------------------------------

def _pagina_detalhe(n: Numerada, fuso: ZoneInfo) -> str:
    partes = [
        "<!DOCTYPE html>",
        '<html lang="pt-BR"><head><meta charset="utf-8">',
        f"<title>{escape(n.noticia.titulo)}</title></head><body>",
        f"<h1>{n.numero}. {escape(n.noticia.titulo)}</h1>",
        f"<p><i>{escape(_assinatura(n, fuso))}</i></p>",
        f"<p>{escape(n.noticia.resumo)}</p>" if n.noticia.resumo else
        "<p><i>A fonte não envia resumo desta notícia.</i></p>",
    ]
    if n.noticia.link:
        partes.append(f'<p>Matéria completa: <a href="{escape(n.noticia.link)}">{escape(n.noticia.link)}</a></p>')
    partes.append("<p><i>Fetch baixa o livro da edição, com um QR code para cada matéria.</i></p>")
    partes.append("</body></html>")
    return "\n".join(partes)


def gravar_catalogo(saida: str, config: dict, edicao: datetime, numeradas: list[Numerada], fuso: ZoneInfo) -> None:
    base = config["publicacao"]["url"].rstrip("/")
    livro = f"{base}/{ARQUIVO_LIVRO}"
    os.makedirs(os.path.join(saida, "noticias"), exist_ok=True)

    itens = [{
        "id": "edicao",
        "title": f"Edição completa ({nome_edicao(edicao)})",
        "author": f"Livro com as {len(numeradas)} notícias",
        "description": "Baixa o livro da edição: capa, sumário e um capítulo por notícia, "
                       "com o QR code da matéria completa.",
        "url": livro,
    }]
    for n in numeradas:
        caminho = f"noticias/{n.numero}.html"
        with open(os.path.join(saida, caminho), "w", encoding="utf-8") as f:
            f.write(_pagina_detalhe(n, fuso))
        descricao = n.noticia.resumo or "A fonte não envia resumo desta notícia."
        if n.noticia.link:
            descricao += f"\n\nMatéria completa: {n.noticia.link}"
        itens.append({
            "id": str(n.numero),
            "title": f"{n.numero}. {n.noticia.titulo}",
            "author": _assinatura(n, fuso),
            "description": descricao,
            "url": livro,
            "details": {"url": f"{base}/{caminho}", "format": "html"},
        })

    with open(os.path.join(saida, "catalogo.json"), "w", encoding="utf-8") as f:
        json.dump({"edicao": edicao.isoformat(), "items": itens}, f, ensure_ascii=False, indent=1)
