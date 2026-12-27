import json
from pathlib import Path
p=Path(__file__).resolve().parents[1]/"dist"
d=json.loads((p/"data.json").read_text())
(p/"data.js").write_text("window.CONGRESS_DATA="+json.dumps(d,ensure_ascii=False)+";")
