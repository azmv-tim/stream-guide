# Руководство юного стримера

Сайт: https://azmv-tim.github.io/stream-guide/

- `index.html` — карточки на весь экран, как рилсы (`tools/build_reels.py` + `tools/reels.html`).
- `read.html` — то же одной страницей (`tools/build.py` + `tools/template.html`).

Сборка из выгрузки документа:

```bash
python3 tools/build_reels.py tools/doc.xml
python3 tools/build.py tools/doc.xml
```
