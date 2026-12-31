# Shuo Chen's lab notes

Companion notebooks of the DSP lab notes (PDF, in Chinese): [音频数字信号处理入门：Python 与 STM32 实验笔记](https://nuedc.org/dsp.pdf)

JupyterLite deployed as a static site to GitHub Pages: https://chenshuo.github.io/labs

## Local build and preview

```bash
rm -rf _output .jupyterlite.doit.db
jupyter lite build --contents content
python3 patch_anchors.py _output
python3 make_pages.py _output
python3 -m http.server -d _output
```

## Plain HTML pages

Search engines cannot read JupyterLite, so `make_pages.py` also publishes each
notebook as an HTML page (`BOOK/NAME.html`), with `00-intro` as `BOOK/index.html`,
a front page that lists all books, and `sitemap.xml`. When adding a notebook, add
its title and description to `PAGES`, `RS_PAGES` or `ECC_PAGES`; for a new book,
also add it to `BOOKS` and `INTRO`. `captions.json` holds the captions of the pictures;
it is generated from the book by `make captions` there.
