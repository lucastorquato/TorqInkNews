"""Grava BMP de 2 bits (4 tons de cinza), o formato nativo da tela do Xteink.

O CrossPoint desenha um BMP de 1 ou 2 bits do tamanho exato da tela direto,
sem converter nem gerar cache (SleepActivity::renderCustomSleepBmp). Em 2 bits
ele assume a paleta 0 = preto, 1 = cinza escuro, 2 = cinza claro, 3 = branco.
"""

from __future__ import annotations

import struct

from PIL import Image

NIVEIS = (0, 85, 170, 255)


def quantizar(img: Image.Image) -> Image.Image:
    """Reduz uma imagem em tons de cinza aos 4 níveis da tela (sem dithering)."""
    tabela = [min(3, (v + 42) // 85) * 85 for v in range(256)]
    return img.convert("L").point(tabela)


def salvar_bmp_2bits(img: Image.Image, caminho: str) -> None:
    img = quantizar(img)
    largura, altura = img.size
    bytes_por_linha = (largura * 2 + 31) // 32 * 4
    pixels = img.load()

    linhas = bytearray()
    for y in range(altura - 1, -1, -1):  # BMP guarda de baixo para cima
        linha = bytearray(bytes_por_linha)
        for x in range(largura):
            indice = pixels[x, y] // 85
            linha[x // 4] |= indice << (6 - 2 * (x % 4))
        linhas += linha

    paleta = b"".join(struct.pack("<BBBB", v, v, v, 0) for v in NIVEIS)
    inicio_pixels = 14 + 40 + len(paleta)
    cabecalho = struct.pack("<2sIHHI", b"BM", inicio_pixels + len(linhas), 0, 0, inicio_pixels)
    info = struct.pack(
        "<IiiHHIIiiII",
        40,  # tamanho do BITMAPINFOHEADER
        largura,
        altura,  # positivo = de baixo para cima
        1,  # planos
        2,  # bits por pixel
        0,  # BI_RGB, sem compressão
        len(linhas),
        2835,  # 72 dpi
        2835,
        4,  # cores na paleta
        4,
    )
    with open(caminho, "wb") as f:
        f.write(cabecalho + info + paleta + linhas)
