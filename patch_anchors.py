#!/usr/bin/env python3
"""Inject a small anchor-scrolling helper and the Google Analytics tag into
JupyterLite's index.html files.

JupyterLite loads notebooks asynchronously after the page loads, and JupyterLab
4's markdown sanitizer rewrites <a id="foo"> to <a data-jupyter-id="foo">
(CVE-2024-43805).  Paired with overrides.json (windowingMode: "none"), this
script captures location.hash early, waits until an element with id or
data-jupyter-id matching it appears in the DOM, and keeps it scrolled into view
if JupyterLab resets scrollTop to 0 during startup or after dismissing the
"Select Kernel" dialog (cancelling immediately on any real user scroll/click
outside dialogs).

Usage: patch_anchors.py OUTPUT_DIR
"""
import os
import re
import sys

from analytics import GTAG

START = '<!-- jupyterlite-anchor-scroll -->'
END = '<!-- /jupyterlite-anchor-scroll -->'
SNIPPET = f"""{START}
<script>
(function () {{
  function findTarget(id) {{
    if (!id) return null;
    var el = document.getElementById(id);
    if (el) return el;
    var esc = (window.CSS && CSS.escape) ? CSS.escape(id) : id.replace(/"/g, '\\\\"');
    return document.querySelector('[data-jupyter-id="' + esc + '"]');
  }}
  function scrollToId(id) {{
    if (!id) return;
    var cancelled = false;
    var foundAt = 0;
    function cancel(e) {{
      if (!e || !e.isTrusted) return;
      // Clicking "Select" in the Select Kernel dialog should NOT cancel;
      // instead extend the guard briefly so we catch the post-dialog snap-back.
      if (e.target && e.target.closest && e.target.closest('.jp-Dialog')) {{
        if (foundAt) foundAt = Date.now();
        return;
      }}
      cancelled = true;
    }}
    ['wheel', 'touchstart', 'keydown', 'pointerdown'].forEach(function (ev) {{
      window.addEventListener(ev, cancel, {{ passive: true }});
    }});
    var deadline = Date.now() + 30000;
    var timer = setInterval(function () {{
      if (cancelled || Date.now() > deadline) {{
        clearInterval(timer);
        return;
      }}
      var el = findTarget(id);
      if (!el) return;
      if (!foundAt) foundAt = Date.now();
      var box = el.closest('.jp-Cell') || el;
      var scroller = box.closest('.jp-WindowedPanel-outer') || box.closest('.jp-NotebookPanel-notebook');
      var topDiff = scroller
        ? Math.abs(box.getBoundingClientRect().top - scroller.getBoundingClientRect().top)
        : Math.abs(box.getBoundingClientRect().top);
      if (topDiff > 40) {{
        box.scrollIntoView({{ behavior: 'auto', block: 'start' }});
      }}
      if (Date.now() - foundAt > 15000 && !document.querySelector('.jp-Dialog')) {{
        clearInterval(timer);
      }}
    }}, 150);
  }}
  var initial = decodeURIComponent(window.location.hash.slice(1));
  if (initial) scrollToId(initial);
  window.addEventListener('hashchange', function () {{
    scrollToId(decodeURIComponent(window.location.hash.slice(1)));
  }});
}})();
</script>
{END}
"""


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else '_output'
    pat = re.compile(re.escape(START) + r'.*?' + re.escape(END) + r'\n?', re.S)
    for sub in ('lab/index.html', 'notebooks/index.html'):
        path = os.path.join(outdir, sub)
        if not os.path.exists(path):
            continue
        html = open(path, encoding='utf-8').read()
        html = pat.sub('', html)
        assert '</head>' in html, f'no </head> in {path}'
        html = html.replace('</head>', SNIPPET.replace(END, GTAG + END) + '</head>', 1)
        open(path, 'w', encoding='utf-8').write(html)
        print('patched', path)


if __name__ == '__main__':
    main()
