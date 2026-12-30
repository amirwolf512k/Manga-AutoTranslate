"""Refresh the bundled Keiyoushi directory and shared Sources UI after edits."""
from pathlib import Path
import json
import re
import runpy
import zlib

root = Path(__file__).resolve().parents[1]
launcher = root / "cloud-apps/launcher"
lib = runpy.run_path(str(root / "manga_sections/47_library.py"))
rows = [[r[0], r[1], r[2], r[3], r[5], r[6], lib["_ky_site_health"](r)]
        for r in lib["_ky_catalog"]().values()]
(launcher / "catalog.zlib").write_bytes(zlib.compress(json.dumps(rows, separators=(",", ":")).encode(), 9))

app = root / "manga_app.py"
source = app.read_text(encoding="utf-8")
parser = (launcher / "source-client.js").read_text(encoding="utf-8")
start = "// BEGIN shared source parser\n"
end = "// END shared source parser"
before, tail = source.split(start)
old, after = tail.split(end)
if old != parser:
    source = before + start + parser + end + after
    app.write_text(source, encoding="utf-8")
ui = re.search(r'_MT_SOURCE_JS\s*=\s*r"""(.*?)"""', source, re.S)[1]
ui = ui.replace("__WEB_HOST__", "true")
(launcher / "compat-sources.zlib").write_bytes(zlib.compress(ui.encode(), 9))
