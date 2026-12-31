"""Google Analytics tag, for make_pages.py and patch_anchors.py.

It runs only on the published site, not in local builds or forks.  JupyterLite
removes ?path=... from the address once it has started, so a notebook is
reported as the page /labs/lab/BOOK/NAME.ipynb.
"""
GA_ID = 'G-DL4Q02389W'      # same as www.chenshuo.com

GTAG = '''<script>
if (location.hostname === 'www.chenshuo.com') {
  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { dataLayer.push(arguments); };
  gtag('js', new Date());
  (function () {
    var path = new URLSearchParams(location.search).get('path');
    gtag('config', '%(id)s', path ? {page_location: location.origin + '/labs/lab/' + path, page_title: path} : {});
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=%(id)s';
    document.head.appendChild(s);
  })();
}
</script>
''' % {'id': GA_ID}
