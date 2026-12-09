"""Bundle the front end, model and fonts into one self-contained HTML file (docs/index.html).

The page scores in the browser, so it can be hosted free on GitHub Pages with no server.
Run after train/train.py:  python build_standalone.py
"""
import base64, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent
S = ROOT / "app" / "static"
html = (S / "index.html").read_text()
css = (S / "styles.css").read_text()
css = re.sub(r'url\("fonts/([^"]+)"\)', lambda m: 'url("data:font/woff2;base64,' +
             base64.b64encode((S / "fonts" / m.group(1)).read_bytes()).decode() + '")', css)
model = (ROOT / "model" / "model.json").read_text()
metrics = json.dumps(json.loads((ROOT / "model" / "metrics.json").read_text()), separators=(",", ":"))
html = html.replace('<link rel="stylesheet" href="/static/styles.css">', f"<style>\n{css}</style>")
inline = (f"<script>window.__VCPI_MODEL__={model};window.__VCPI_METRICS__={metrics};</script>\n"
          f"<script>{(S / 'vcpi-model.js').read_text()}</script>\n<script>{(S / 'app.js').read_text()}</script>")
html = html.replace('<script src="/static/vcpi-model.js"></script>\n<script src="/static/app.js"></script>', inline)
html = html.replace('<a href="/docs">API</a>', '')
out = ROOT / "docs" / "index.html"; out.parent.mkdir(exist_ok=True); out.write_text(html)
print(f"wrote {out} ({out.stat().st_size // 1024} KB)")
