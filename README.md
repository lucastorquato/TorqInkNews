# TorqInkNews

Jornal personalizado para a tela de bloqueio do Xteink X3 com o firmware
[CrossPoint](https://github.com/crosspoint-reader/crosspoint-reader).

Seis edições por dia (0h, 9h, 12h, 15h, 18h e 21h, horário de Brasília). Cada
uma é gerada pelo GitHub Actions 20 minutos antes e publicada no GitHub Pages
como um BMP de 2 bits em 528×792, o formato nativo da tela. O aparelho baixa
a edição pelo plugin `plugin/jornal` sempre que vai dormir.

Cada notícia da capa tem um número. No aparelho, **Home → Plugins →
TorqInkNews** lista as mesmas notícias numeradas: selecionar uma mostra o
resumo e o link, e **Fetch** baixa o livro da edição (EPUB com capa,
sumário e um capítulo por notícia, cada um com o QR code da matéria).

## O que é publicado

| Arquivo | Uso |
|---|---|
| `jornal.bmp` | Capa para a tela de bloqueio (baixada ao dormir) |
| `jornal.png` | Prévia da capa, também usada como capa do livro |
| `jornal.epub` | Livro da edição |
| `catalogo.json` | Lista de notícias que o plugin mostra no aparelho |
| `noticias/N.html` | Página de detalhes de cada notícia |
| `edicao.json` | Dados da edição e situação de cada fonte |

## Estrutura

| Caminho | O que é |
|---|---|
| `config.json` | Título, endereço de publicação, horários, fontes de notícia (RSS) e tipografia |
| `fonts/` | Arquivos de fonte usados no jornal |
| `jornal/` | Gerador em Python (busca RSS, diagrama a capa, grava BMP, EPUB e catálogo) |
| `plugin/jornal/` | Plugin do CrossPoint: copie para `/plugins/jornal/` no cartão SD |
| `.github/workflows/jornal.yml` | Agenda e publicação no Pages |

## Rodar localmente

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m jornal --saida site
open site/jornal.png
```

`--agora 2026-12-03T11:40` simula outro horário.

## Personalizar

- **Fontes de notícia:** edite `fontes` no `config.json`. Qualquer feed RSS ou
  Atom serve, assim como sitemaps de notícias do Google News.
  `"resumo": false` esconde o resumo de uma fonte, e
  `"ignorar": ["Publicidade Legal"]` tira da edição as notícias cujo título
  contém algum desses trechos (sem diferenciar maiúsculas).
- **Tipografia:** coloque os arquivos `.ttf`/`.otf` em `fonts/` e aponte os
  quatro papéis em `tipografia` (`titulo`, `manchete`, `texto`, `detalhe`).
  Atenção: este repositório é público, então só coloque aqui fontes cuja
  licença permita redistribuir (como as OFL incluídas).

## No aparelho

1. Copie `plugin/jornal/` para `/plugins/jornal/` no cartão SD.
2. **Settings → Connectivity → Plugins:** Enabled.
3. **Settings → Display → Sleep Screen:** Custom.

As fontes incluídas (UnifrakturMaguntia e PT Serif) são distribuídas sob a
SIL Open Font License; veja `fonts/OFL-*.txt`.
