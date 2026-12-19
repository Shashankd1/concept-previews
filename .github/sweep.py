"""Removes expired or flagged previews. A preview comes down when:
  1. its published date in manifest.json is ttl_days or more ago, or
  2. the Takedown list sheet (published CSV, URL in env TAKEDOWN_CSV_URL) marks its slug YES.
Each removed folder is replaced by a short 'preview ended' page."""
import csv, datetime as dt, io, json, os, re, shutil, urllib.request
from pathlib import Path

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")
STUB = ('<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Preview ended</title>'
        '<body style="font:18px/1.6 system-ui,sans-serif;max-width:32em;margin:20vh auto;padding:0 24px;color:#222">'
        '<p>This concept preview has ended.</p></body>')

root = Path(".")
mf = json.loads(Path("manifest.json").read_text())
today = dt.date.today()
flagged = set()
url = os.environ.get("TAKEDOWN_CSV_URL", "").strip()
if url.startswith("https://docs.google.com/"):
    try:
        raw = urllib.request.urlopen(url, timeout=30).read().decode("utf-8-sig")
        if not raw.lstrip().startswith("<"):
            for row in csv.reader(io.StringIO(raw)):
                if len(row) >= 2 and row[1].strip().upper() == "YES" and SLUG.match(row[0].strip()):
                    flagged.add(row[0].strip())
        else:
            print("sheet URL did not return CSV, using dates only")
    except Exception as e:
        print("could not read sheet, using dates only:", e)

gone = []
for slug, info in list(mf["previews"].items()):
    if not SLUG.match(slug):
        continue
    age = (today - dt.date.fromisoformat(info["published"])).days
    why = "expired" if age >= mf.get("ttl_days", 14) else ("sheet" if slug in flagged else None)
    if why:
        d = root / slug
        if d.is_dir():
            shutil.rmtree(d)
        d.mkdir()
        (d / "index.html").write_text(STUB, encoding="utf-8")
        del mf["previews"][slug]
        gone.append((slug, why))
Path("manifest.json").write_text(json.dumps(mf, indent=2) + "\n")
for s, w in gone:
    print("taken down:", s, "(" + w + ")")
print("live previews:", ", ".join(mf["previews"]) or "none")
