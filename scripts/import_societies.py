import json,sys
from pathlib import Path
from urllib.parse import urlparse
P=Path(__file__).resolve().parents[1]
existing=json.loads((P/"societies.json").read_text())
for x in json.loads(Path(sys.argv[1]).read_text()):
    u=urlparse(x["url"])
    if not x["name"].strip() or u.scheme!="https" or not u.hostname or u.username or u.password:raise ValueError("invalid entry")
    if not any(s["name"]==x["name"] or s["url"]==x["url"] for s in existing):existing.append({k:x[k] for k in ("id","name","url")})
(P/"societies.json").write_text(json.dumps(existing,ensure_ascii=False,indent=2))
print("登録数:",len(existing))
