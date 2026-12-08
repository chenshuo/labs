# Shuo Chen's lab notes

JupyterLite deployed as a static site to GitHub Pages: https://chenshuo.github.io/labs

## Local build and preview

```bash
rm -rf _output .jupyterlite.doit.db
jupyter lite build --contents content
python3 patch_anchors.py _output
python3 -m http.server -d _output
```


