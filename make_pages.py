#!/usr/bin/env python3
"""Publish the notebooks as plain HTML pages, next to JupyterLite.

JupyterLite draws everything with JavaScript, from notebooks in which the
pictures are embedded, so a search engine finds neither the text nor the
pictures.  This script writes for each notebook BOOK/NAME.html with its text,
code, saved outputs, a title and a description.  Pictures and sounds go to
separate files in BOOK/media/, and each picture gets a caption from
captions.json (written by tools/captions.py of the book, from the PDF).

BOOK/00-intro.ipynb, if there is one, becomes BOOK/index.html.  The front page
index.html lists all books and their notebooks, in place of JupyterLite's own,
which only redirects to lab/.  sitemap.xml lists all pages and pictures.

Usage: make_pages.py OUTPUT_DIR   (after "jupyter lite build")
"""
import base64
import glob
import html
import json
import os
import re
import shutil
import struct
import sys

import nbformat
from nbconvert import HTMLExporter
from pygments.formatters import HtmlFormatter

from analytics import GTAG

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = 'https://www.chenshuo.com/labs/'
SITE = '数字信号处理 Python 实验'
HOME = '00-intro'

# name: (title, description, picture shown when the page is shared)
PAGES = {
    HOME: ('数字信号处理实验笔记：用 Python 学 DSP',
           '用 Python 和 Jupyter 做数字信号处理(DSP)实验：卷积、FIR 与 IIR 滤波、FFT、频谱、时频谱、采样、变调、音频指纹。在浏览器里直接运行，不用装软件。',
           'hero-square-3d'),
    '01-dlti': ('离散线性时不变系统：差分方程、零极点与频率响应',
                '从移动平均、差分、累加到指数移动平均和数字振荡器，用 Python 画出离散 LTI 系统的零点、极点和频率响应。',
                'ch01-am'),
    '02-convolution': ('卷积与反卷积：冲激响应、混响',
                       '用 Python 理解卷积(convolution)：冲激响应、骰子点数的分布、给录音加上隧道混响，再用反卷积还原。',
                       'ch02-tunnel'),
    '03-fir': ('FIR 滤波器设计：窗函数法、最小二乘与 Parks–McClellan',
               '用 Python 和 SciPy 设计 FIR 滤波器，比较几种设计方法，听电话带宽滤波的效果。',
               'ch03-phone'),
    '04-iir': ('IIR 滤波器：陷波器、经典滤波器与话筒啸叫',
               '用 Python 和 SciPy 做 IIR 滤波：陷波器(notch)、Butterworth 等经典滤波器，消除话筒啸叫。',
               'ch04-notch'),
    '05-dtmf': ('DTMF 拨号音识别与 Goertzel 算法',
                '用 Python 识别电话拨号音(DTMF)：单点 DFT、Goertzel 算法，从录音里解出拨打的号码。',
                'ch05-dtmf'),
    '06-fft': ('DFT 与 FFT：从线性代数理解傅里叶变换',
               '用 Python 理解离散傅里叶变换(DFT)和快速算法 FFT：正交基与坐标变换、方波分解、循环卷积、蝶形运算。',
               'ch06-phase-swap'),
    '07-spectrum': ('FFT 频谱分析：频谱泄漏、加窗与频率测量',
                    '用 FFT 测准频率和幅度：频谱泄漏、窗函数、峰值插值修正、频率分辨率与补零，附 Python 代码。',
                    'ch07-spectrum'),
    '08-spectrogram': ('时频谱（语谱图）与短时傅里叶变换 STFT',
                       '用 Python 画时频谱(spectrogram)：短时傅里叶变换(STFT)、窗长的取舍、Mel 刻度，看鸟叫、语音和音乐。',
                       'ch08-robin'),
    '09-sampling': ('采样、混叠与量化：从 ADC 到 Σ-Δ',
                    '用 Python 演示采样定理、混叠(aliasing)、车轮效应、量化噪声、抖动(dither)与噪声整形。',
                    'ch09-clock'),
    '10-pitch': ('变速与变调：相位声码器、WSOLA 与自动修音',
                 '用 Python 实现变速不变调和变调不变速：WSOLA、相位声码器(phase vocoder)、YIN 音高检测、简易自动修音(Auto-Tune)。',
                 'ch10-autotune'),
    '11-fingerprint': ('音频指纹：Chromaprint 与录音去重',
                       '音频指纹(audio fingerprint)怎样工作：用 Chromaprint 比对录音，找出曲库里哪些 CD 是同一份录音。',
                       'ch11-gould'),
    '99-epilogue': ('线性系统的路线图：差分方程、z 变换、传递函数与频率响应',
                    '两张图画出线性时不变系统的几种写法怎样互相转换：框图、差分方程、冲激响应、传递函数、零极点、状态空间，离散与连续对照。',
                    None),
}

RS_PAGES = {
    '01-gf256': ('多项式编码与有限域 GF(256) 的 Python 实现',
                 '用 Python 理解 Reed-Solomon 码的基础：用多项式增加冗余，丢了数据也能恢复；用对数表和指数表实现有限域 GF(256) 的四则运算。',
                 None),
    '02-erasure': ('Reed-Solomon 擦除码：编码、系统码与解码的 Python 实现',
                   '用 Python 实现 Reed-Solomon 擦除码(erasure code)：Vandermonde 矩阵编码、系统码、Gauss 消元法求逆，把文字分存 9 块盘，坏掉任意 3 块都能恢复。',
                   None),
    '02b-cauchy': ('Cauchy Reed-Solomon 码：只用异或的擦除码',
                   '用 Python 实现 Cauchy Reed-Solomon 码：把有限域乘法展开成 0/1 矩阵，编码和解码只用异或，再挑选矩阵减少异或次数。',
                   None),
    '03-bch': ('Reed-Solomon 纠错码：编码与解码的 Python 实现',
               '用 Python 从头实现 Reed-Solomon 纠错码：生成多项式、系统编码、syndrome、Berlekamp-Massey 算法、Chien 搜索和 Forney 算法，以及二元 BCH 码。',
               None),
    '03b-product': ('Reed-Solomon 乘积码：修复一幅《蒙娜丽莎》',
                    '用 Python 实现 Reed-Solomon 乘积码：给《蒙娜丽莎》加上条纹和噪点，行、列交替迭代译码，再把译码失败的行标成擦除。',
                    None),
}

# notebook name: (title, description, title in the PDF or None)
ECC_PAGES = {
    '01-hamming': ('Hamming 码与 ECC 内存的 Python 实现',
                   '用 Python 实现 Hamming(7, 4) 码的编码和译码，用生成矩阵和监督矩阵求最小码距，再实现 ECC 内存用的 Hsiao(72, 64) SEC-DED 码。',
                   None),
    '02-hadamard': ('Hadamard 码：水手号的纠错码与快速 Hadamard 变换',
                    '用 Python 实现水手号火星探测器的 Hadamard [32, 6, 16] 码：最小距离译码、majority logic 译码、快速 Walsh-Hadamard 变换软判决译码，以及 CDMA 的 Walsh 码。',
                    None),
    '03-golay': ('Golay 码的 Python 实现',
                 '用 Python 实现 Golay [23, 12, 7] 码：求最小码距，验证它是完备码，用伴随式查表译码，再和旅行者号用的扩展 Golay [24, 12, 8] 码比较。',
                 None),
}

# directory in content/: (site name, link of the site name, pages)
BOOKS = {
    'dsp': (SITE, None, PAGES),
    'reedsolomon': ('Reed-Solomon 纠错码 Python 实验', 'https://nuedc.org/reedsolomon.pdf', RS_PAGES),
    'ecc': ('Hamming、Hadamard、Golay 纠错码实验', 'https://nuedc.org/ecc.pdf', ECC_PAGES),
}

# The front page: title, description, and a line about each book.
FRONT = ('Python 交互实验：数字信号处理与纠错码',
         '陈硕的 Python 交互实验：数字信号处理(DSP)、Reed-Solomon 码、Hamming 码、Hadamard 码和 Golay 码。在浏览器里直接运行，不用装软件。')
INTRO = {
    'dsp': '卷积、滤波、FFT、时频谱、采样、变调、音频指纹。配套笔记：'
           '<a href="https://nuedc.org/dsp.pdf">音频数字信号处理入门：Python 与 STM32 实验笔记</a>。',
    'reedsolomon': '从有限域算术到擦除码、纠错码和乘积码。配套笔记：<a href="https://nuedc.org/reedsolomon.pdf">Reed-Solomon 纠错码原理与 Python 实验</a>。',
    'ecc': '几种经典的短码：编码、译码和最小码距。配套笔记：<a href="https://nuedc.org/ecc.pdf">Hamming、Hadamard、Golay 纠错码实验</a>。',
}

CSS = '''
body { margin: 0 auto; padding: 0 16px 48px; max-width: 860px; color: #222; background: #fff;
       font: 16px/1.75 -apple-system, "Segoe UI", "PingFang SC", "Noto Sans CJK SC", "Microsoft YaHei", sans-serif; }
a { color: #0b5cad; text-decoration: none; overflow-wrap: anywhere; } a:hover { text-decoration: underline; }
nav { display: flex; flex-wrap: wrap; gap: 4px 20px; padding: 12px 0; border-bottom: 1px solid #ddd; }
nav.end { border-bottom: 0; border-top: 1px solid #ddd; margin-top: 32px; }
.run { display: inline-block; margin: 16px 0 0; padding: 6px 16px; border-radius: 4px; background: #0b5cad; color: #fff; }
h1 { font-size: 28px; line-height: 1.4; } h2 { font-size: 23px; margin-top: 40px; } h3 { font-size: 18px; margin-top: 32px; }
img { max-width: 100%; height: auto; } figure { margin: 16px 0; text-align: center; }
figcaption { font-size: 14px; color: #555; text-align: left; }
pre { overflow-x: auto; font: 13px/1.5 Consolas, Menlo, monospace; margin: 0; }
code { font: 0.9em Consolas, Menlo, monospace; }
.input_area { background: #f6f7f8; border: 1px solid #e3e5e8; border-radius: 4px; padding: 8px 12px; margin: 12px 0; }
.output_area pre { padding: 4px 12px; } summary { cursor: pointer; color: #555; font-size: 14px; }
.try { font-size: 14px; } blockquote { margin-left: 0; padding-left: 16px; border-left: 3px solid #ddd; color: #555; }
table { border-collapse: collapse; display: block; max-width: 100%; overflow-x: auto; } td, th { padding: 4px 8px; vertical-align: top; }
audio { width: 100%; max-width: 420px; } mjx-container[display="true"] { overflow-x: auto; overflow-y: hidden; }
@media (max-width: 600px) { mjx-container { display: inline-block; max-width: 100%; overflow-x: auto; overflow-y: hidden; } }
'''

MATHJAX = '''<script>MathJax = {tex: {inlineMath: [['$', '$']], displayMath: [['$$', '$$']]}};</script>
<script async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"></script>
'''
MERMAID = '''<script type="module">
import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs';
mermaid.initialize({startOnLoad: false});
await mermaid.run({querySelector: '.mermaid'});
</script>
'''
# Links to the old front page may carry the path of a notebook.
FORWARD = '''<script>if (/[?&]path=/.test(location.search)) location.replace('lab/index.html' + location.search + location.hash);</script>
'''

# JupyterLite reads this from the index.html of every parent directory, and does
# not start without it.
LITE_CONFIG = '<script id="jupyter-config-data" type="application/json" data-jupyter-lite-root=".">{}</script>\n'

PLOTLY_JS = re.compile(r'<script[^>]*src="https://cdn\.plot\.ly/[^>]*></script>')


def plain(s):
    """Caption or heading as plain text, for alt="..."."""
    names = {'pi': 'π', 'omega': 'ω', 'Delta': 'Δ', 'delta': 'δ', 'varphi': 'φ', 'phi': 'φ', 'alpha': 'α', 'beta': 'β',
             'tau': 'τ', 'theta': 'θ', 'sigma': 'σ', 'Sigma': 'Σ', 'pm': '±', 'le': '≤', 'ge': '≥', 'ne': '≠',
             'approx': '≈', 'equiv': '≡', 'times': '×', 'cdot': '·', 'circ': '°', 'sum': 'Σ', 'to': '→',
             'ldots': '…', 'cdots': '…', 'sqrt': '√', 'left': '', 'right': '', 'quad': ' ', 'qquad': ' '}

    def math(m):
        t = re.sub(r'\\(?:mathrm|text|boldsymbol|mathbf)\{([^}]*)\}', r'\1', m.group(1))
        t = re.sub(r'\\[td]?frac\{([^}]*)\}\{([^}]*)\}', r'\1/\2', t)
        t = re.sub(r'\\tfrac(\d)(\d)', r'\1/\2', t)
        t = re.sub(r'\\([a-zA-Z]+)', lambda k: names.get(k.group(1), k.group(1)), t)
        t = re.sub(r'\\[,;: ]', ' ', t)
        return re.sub(r'\\|[{}]', '', t).replace('^°', '°')
    return re.sub(r'\s+', ' ', re.sub(r'\$([^$]*)\$', math, s)).strip()


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data if isinstance(data, bytes) else data.encode('utf-8'))


def figure(url, png, alt, caption):
    w, h = struct.unpack('>II', png[16:24])     # drawn at double resolution
    cap = f'<figcaption>{html.escape(caption, quote=False)}</figcaption>' if caption else ''
    return (f'<figure><img src="{url}" alt="{html.escape(alt)}" width="{w // 2}" height="{h // 2}" loading="lazy">'
            f'{cap}</figure>')


def convert(book, name, outdir, captions):
    """Return the body of the page and the [(picture URL, caption)] in it."""
    nb = nbformat.read(os.path.join(ROOT, 'content', book, name + '.ipynb'), as_version=4)
    pages = BOOKS[book][2]
    lite = f'../lab/index.html?path={book}/{name}.ipynb'
    pictures, count, heading, anchor, notes = [], 0, name, '', {}
    plotly_loaded = False

    def save(data, suffix, stem=None):
        nonlocal count
        if stem is None:
            count += 1
            stem = f'{name}-{count}'
        write(os.path.join(outdir, book, 'media', stem + suffix), data)
        return f'media/{stem}{suffix}'

    for i, c in enumerate(nb.cells):
        if c.cell_type == 'markdown':
            for m in re.finditer(r'<a id="([^"]+)">|^#+\s+(.+)$', c.source, re.M):
                if m.group(1):
                    anchor = m.group(1)
                else:
                    heading = plain(m.group(2))
            continue
        if c.cell_type != 'code':
            continue
        tags = [t[4:] for t in c.metadata.get('tags', []) if t.startswith('fig:')]
        # The first plotly figure comes with a script that only sets it up for
        # the classic notebook.
        c.outputs = [o for o in c.outputs if 'window.PlotlyConfig' not in (h := o.get('data', {}).get('text/html', ''))
                     or 'plotly-graph-div' in h]
        for o in c.outputs:
            data = o.get('data', {})
            data.pop('application/vnd.plotly.v1+json', None)
            if 'image/png' in data:
                png = base64.b64decode(data['image/png'])
                tag = tags.pop(0) if tags else None
                caption = captions.get(tag, '')
                url = save(png, '.png', tag)
                alt = plain(caption) or heading
                pictures.append((f'{BASE}{book}/media/{os.path.basename(url)}', alt))
                o.data = nbformat.from_dict({'text/html': figure(url, png, alt, caption)})
            elif 'text/html' in data:
                h = re.sub(r'data:audio/(\w+);base64,([^"]+)',
                           lambda m: save(base64.b64decode(m.group(2)), '.' + m.group(1)), data['text/html'])
                h = h.replace('<audio ', f'<audio preload="none" aria-label="{html.escape(heading)}" ')
                # Plotly brings MathJax 2, which breaks the MathJax 3 of the page,
                # and loads itself once per figure.
                h = re.sub(r'(?s)<script[^>]*mathjax[^>]*></script>\s*<script>if \(window\.MathJax.*?</script>', '', h)
                if plotly_loaded:
                    h = PLOTLY_JS.sub('', h)
                plotly_loaded = plotly_loaded or bool(PLOTLY_JS.search(h))
                data['text/html'] = h
        if '@interact' in c.source:
            notes[c.id] = f'<p class="try"><a href="{lite}#{anchor}">交互实验，打开 notebook 拖动滑块</a></p>'
        elif c.metadata.get('jupyter', {}).get('source_hidden') or any(
                t.startswith('fig:') for t in c.metadata.get('tags', [])):
            notes[c.id] = 'fold'

    body, _ = HTMLExporter(template_name='basic', exclude_anchor_links=True, exclude_input_prompt=True,
                           exclude_output_prompt=True).from_notebook_node(nb)
    for cid, note in notes.items():
        start = body.index(f'id="cell-id={cid}"')
        a = body.index('<div class="input">', start)
        b = body.find('<div class="output_wrapper">', a)
        end = body.find('<div class="cell ', a)
        if b < 0 or 0 <= end < b:
            b = end if end >= 0 else len(body)
        if note == 'fold':
            body = body[:a] + '<details><summary>画图的代码</summary>' + body[a:b] + '</details>' + body[b:]
        else:
            body = body[:a] + note + body[a:]
    body = re.sub(r' id="cell-id=[^"]*"', '', body)

    # Links between notebooks go to the pages.
    def link(m):
        attr, url = m.group(1), m.group(2)
        if re.match(r'[a-z]+:|#|/|\.\./|media/|' + book + '/', url) or 'lab/index.html' in url:
            return m.group(0)
        n = re.match(r'([\w-]+)\.ipynb(#.*)?$', url)
        if n and n.group(1) in pages:
            if n.group(1) == HOME:
                return f'{attr}="./{n.group(2) or ""}"'
            return f'{attr}="{n.group(1)}.html{n.group(2) or ""}"'
        return m.group(0)
    body = re.sub(r'\b(href|src)="([^"]*)"', link, body)
    for m in re.finditer(r'<img\b[^>]*>', body):
        src, alt = re.search(r'src="([^"]*)"', m.group(0)), re.search(r'alt="([^"]*)"', m.group(0))
        if 'media/' not in src.group(1):
            path = src.group(1)
            if not alt or not alt.group(1):
                sys.exit(f'{name}: no alt text for {path}')
            if not re.match('[a-z]+:', path):
                pictures.append((f'{BASE}{book}/{path}', html.unescape(alt.group(1))))
    return body, pictures


def page(book, name, body):
    """The page of a notebook, or the front page if book is None."""
    site, site_url, pages = BOOKS[book] if book else (FRONT[0], None, {HOME: (*FRONT, None)})
    title, desc, thumb = pages[name]
    home = name == HOME
    url = BASE + (f'{book}/' if book else '') + ('' if home else f'{name}.html')
    full = title if home else f'{title} | {site}'
    image = f'{BASE}{book}/figs/home/{thumb}.png' if thumb else ''
    data = {'@context': 'https://schema.org', '@type': 'TechArticle' if book else 'CollectionPage', 'headline': title, 'description': desc,
            'inLanguage': 'zh-CN', 'url': url, 'author': {'@type': 'Person', 'name': '陈硕', 'alternateName': 'Shuo Chen'}}
    if image:
        data['image'] = image
    names = [n for n in pages if n != HOME]
    k = names.index(name) if not home else -1
    nav = ['<a href="../">全部实验</a>'] if book else []
    if not home:
        nav.append(f'<a href="{site_url or "./"}">{site}</a>')
    if k > 0:
        nav.append(f'<a href="{names[k - 1]}.html" rel="prev">上一章</a>')
    if 0 <= k < len(names) - 1:
        nav.append(f'<a href="{names[k + 1]}.html" rel="next">下一章</a>')
    nav = ''.join(nav)
    run = f'<a class="run" href="../lab/index.html?path={book}/{name}.ipynb">在浏览器里运行</a>' if book else ''
    e = html.escape
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
{'' if book else LITE_CONFIG + FORWARD}{GTAG}<link rel="icon" href="data:,">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{site}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
{f'<meta property="og:image" content="{image}">' if image else ''}
<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>
<style>{CSS}{HtmlFormatter(style='default').get_style_defs('.highlight')}
.highlight {{ background: none; }}</style>
{MATHJAX}{MERMAID if 'class="mermaid"' in body or 'jp-Mermaid' in body else ''}</head>
<body>
{f'<nav>{nav}</nav>' if nav else ''}
<main>
{run}
{body}
</main>
<nav class="end">{nav}<a href="https://github.com/chenshuo/labs">GitHub</a><span>© 陈硕 Shuo Chen</span></nav>
</body>
</html>
'''


def front():
    """Body of the front page."""
    e = html.escape
    out = [f'<h1>{e(FRONT[0])}</h1>\n<p>在浏览器里直接运行，不用装软件。也可以先看网页，里面有代码和运行结果。</p>']
    for book, (site, _, pages) in BOOKS.items():
        head = f'<a href="{book}/">{e(site)}</a>' if HOME in pages else e(site)
        items = '\n'.join(f'<li><a href="{book}/{n}.html">{e(t[0])}</a></li>' for n, t in pages.items() if n != HOME)
        out.append(f'<h2 id="{book}">{head}</h2>\n<p>{INTRO[book]}</p>\n<ul>\n{items}\n</ul>')
    return '\n'.join(out)


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else '_output'
    with open(os.path.join(ROOT, 'captions.json'), encoding='utf-8') as f:
        captions = json.load(f)
    e = html.escape
    write(os.path.join(outdir, 'index.html'), page(None, HOME, front()))
    urls = [f'<url><loc>{BASE}</loc></url>']
    for book, (_, _, pages) in BOOKS.items():
        src = os.path.join(ROOT, 'content', book)
        found = {os.path.basename(p)[:-6] for p in glob.glob(os.path.join(src, '*.ipynb'))}
        if found != set(pages):
            sys.exit(f'pages do not match content/{book}: {sorted(found ^ set(pages))}')
        for sub in ('figs', 'data'):
            if os.path.isdir(os.path.join(src, sub)):
                shutil.copytree(os.path.join(src, sub), os.path.join(outdir, book, sub), dirs_exist_ok=True)
        for name in pages:
            body, pictures = convert(book, name, outdir, captions)
            path = f'{book}/' + ('index' if name == HOME else name) + '.html'
            write(os.path.join(outdir, path), page(book, name, body))
            images = ''.join(f'<image:image><image:loc>{e(u)}</image:loc></image:image>' for u, _ in dict(pictures).items())
            urls.append(f'<url><loc>{BASE}{path.removesuffix("index.html")}</loc>{images}</url>')
            print(f'{path}: {len(body) // 1024} KB, {len(pictures)} pictures')
    write(os.path.join(outdir, 'sitemap.xml'),
          '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
          'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + '\n'.join(urls) + '\n</urlset>\n')


if __name__ == '__main__':
    main()
