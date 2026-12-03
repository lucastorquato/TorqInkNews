"""Gera a edição atual: python -m jornal --saida site"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .bmp import quantizar, salvar_bmp_2bits
from .edicao import data_por_extenso, edicao_mais_proxima, nome_edicao, proxima_edicao
from .feeds import buscar_fonte
from .publicacao import ARQUIVO_LIVRO, gravar_catalogo, gravar_livro
from .render import Diagramador, Fontes


def main() -> int:
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--config", default="config.json")
    args.add_argument("--saida", default="site")
    args.add_argument("--agora", help="simula outro horário (ISO 8601, ex.: 2026-12-03T08:40)")
    opcoes = args.parse_args()

    with open(opcoes.config, encoding="utf-8") as f:
        config = json.load(f)
    fuso = ZoneInfo(config["fuso"])
    agora = datetime.fromisoformat(opcoes.agora).replace(tzinfo=fuso) if opcoes.agora else datetime.now(fuso)
    edicao = edicao_mais_proxima(agora, config["edicoes"])
    proxima = proxima_edicao(edicao, config["edicoes"])

    agora_utc = agora.astimezone(timezone.utc)
    secoes = [
        buscar_fonte(f["nome"], f["url"], config["itens_por_fonte"], config["horas_maximas"], agora_utc,
                     f.get("resumo", True), f.get("ignorar"))
        for f in config["fontes"]
    ]
    if not any(s.noticias for s in secoes):
        print("Nenhuma fonte trouxe notícias; mantendo a edição anterior.", file=sys.stderr)
        return 1

    img, numeradas = Diagramador(config, Fontes(config["tipografia"]), fuso).diagramar(secoes, edicao, agora, proxima)

    os.makedirs(opcoes.saida, exist_ok=True)
    salvar_bmp_2bits(img, os.path.join(opcoes.saida, "jornal.bmp"))
    capa = os.path.join(opcoes.saida, "jornal.png")
    quantizar(img).save(capa, optimize=True)
    with open(capa, "rb") as f:
        capa_png = f.read()
    gravar_livro(os.path.join(opcoes.saida, ARQUIVO_LIVRO), config, edicao, numeradas, capa_png, fuso)
    gravar_catalogo(opcoes.saida, config, edicao, numeradas, fuso)

    meta = {
        "edicao": edicao.isoformat(),
        "nome": nome_edicao(edicao),
        "data": data_por_extenso(edicao),
        "gerado_em": agora.isoformat(timespec="seconds"),
        "proxima": proxima.isoformat(),
        "fontes": {s.nome: {"noticias": len(s.noticias), "erro": s.erro} for s in secoes},
        "na_capa": len(numeradas),
    }
    with open(os.path.join(opcoes.saida, "edicao.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open(os.path.join(opcoes.saida, "index.html"), "w", encoding="utf-8") as f:
        f.write(PAGINA.format(titulo=config["titulo"], nome=meta["nome"], data=meta["data"]))

    print(f"{config['titulo']}: {meta['nome']} de {meta['data']} gerada em {opcoes.saida}/")
    return 0


PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo} · {nome}</title>
<style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#d8d4cc;font:15px Georgia,serif}}
figure{{margin:24px}} img{{display:block;width:528px;max-width:92vw;box-shadow:0 6px 24px #0004;image-rendering:pixelated}}
figcaption{{margin-top:12px;text-align:center;color:#333}} a{{color:#333}}
</style></head><body><figure>
<img src="jornal.png" alt="{titulo}, {nome} de {data}">
<figcaption>{nome} de {data} · <a href="jornal.epub">livro (EPUB)</a> · <a href="jornal.bmp">jornal.bmp</a> · <a href="catalogo.json">catalogo.json</a></figcaption>
</figure></body></html>
"""

if __name__ == "__main__":
    sys.exit(main())
