"""Nightfire download session: everything automated except the download click itself.

Why the click stays manual: EOG's academic licence lets the licensee download VNF files by hand, while scripted
download is a paid subscription (EOG email, Dec 2026). This tool therefore never requests an EOG URL. It:
  1. works out which nightly files are missing (weekly catch-up, or windows around known outages),
  2. serves a local page (http://127.0.0.1:8765) with one button per file, in order; one click = one file,
  3. watches ~/Downloads, checks each file as it lands (rejects the HTML login page EOG sends when the session
     has expired), keeps only the rows inside the download box (Gulf of Guinea:
     Nigeria to Angola, vnf_download.box in config/settings.yaml), saves that small file in data/raw/vnf/ under its
     canonical name and deletes the global download,
  4. ticks the row on the page as soon as the file is in, and remembers files EOG does not have ("Absent").

Standard library only, so it runs with the python3 that ships with macOS: no pandas, no virtualenv.
The cropped files are still licensed VNF data: they stay in data/raw/vnf/, which git ignores (licence 1b).

  python3 tools/vnf_session.py                 # weekly catch-up, 3 satellites, last nights not yet in
  python3 tools/vnf_session.py --targeted      # nights around the onsets in outage_truth.csv, by priority
  python3 tools/vnf_session.py --from 2026-11-01 --to 2026-11-30 --sats j01
  python3 tools/vnf_session.py --widen         # optional: nights held with Gabon only, to add the wider area
  python3 tools/vnf_session.py --ingest-only   # just process whatever VNF files are already in Downloads
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import io
import json
import os
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "vnf"
TRUTH = ROOT / "data" / "reference" / "outage_truth.csv"

# Defaults, overridden by the vnf_download block of config/settings.yaml when PyYAML is installed.
# tests/test_vnf_session.py checks the two stay identical.
DEFAULTS = {
    # Direct link to one file. NOT YET VERIFIED against the EOG server: if the buttons give a 404, open the
    # file in the EOG browser, copy its link and fix this template ({version} and {name} are filled in).
    "url_template": "https://eogdata.mines.edu/wwwdata/viirs_products/vnf/{version}/{name}",
    "satellites": ["j01", "j02"],          # weekly mode; S-NPP is not in v40 (all 404 in Dec 2026)
    "recheck_days": 3,                      # an "Absent" night this recent is asked again (EOG may publish late)
    "latency_days": 1,                      # last night asked for = today minus this
    "weekly_days": 7,                       # first run: this many nights back
    # Rows kept: Gabon, Nigeria, Cameroon, Equatorial Guinea, Congo, Angola, onshore and offshore. Only what is
    # stored: the reader (flarewatch.vnf), rule-v2 and the analyses still cut to the Gabon `region` box.
    "box": {"lon_min": 2.0, "lon_max": 15.5, "lat_min": -13.0, "lat_max": 7.5},
    "onset_before": 14, "onset_after": 14, "onset_step": 2,   # --targeted window around each start date
    "port": 8765,
}
# What was stored until 1 Jan 2027 (Gabon region plus 0.5 degree). A file with no row outside it is "Gabon only".
GABON_ONLY = {"lon_min": 7.0, "lon_max": 15.1, "lat_min": -5.0, "lat_max": 2.9}
VERSIONS = [  # (first night, version, file-name pattern); the archive is split by date, not by satellite
    # v40 starts on 8 Dec 2025 (a 5 Dec file exists but is an empty test); v30 holds the first nights of December
    ("2025-12-08", "v40", "VNF_{sat}_d{day}_eog_v40.easy.csv"),
    ("2018-06-01", "v30", "VNF_{sat}_d{day}_noaa_v30-ez.csv.gz"),
    ("2012-03-01", "v21", "VNF_{sat}_d{day}_noaa_v21.ez.csv.gz"),
]
NAME = re.compile(r"VNF_(?P<sat>npp|j01|j02)_d(?P<day>\d{8})_(?:noaa|eog)_v(?P<ver>\d+)[-._](?:ez|easy)\.csv(?:\.gz)?")
PARTIAL = (".download", ".crdownload", ".part", ".partial", ".tmp", ".rejete")  # unfinished or already rejected
CONFIDENCE = {"exact": 0, "approx": 1, "month": 2, "quarter": 3}
LAT_COLS, LON_COLS = ("Lat_GMTCO", "Latitude", "lat"), ("Lon_GMTCO", "Longitude", "lon")


# ---------------------------------------------------------------- settings
def settings() -> dict:
    cfg = dict(DEFAULTS)
    try:
        import yaml  # optional
        s = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text())
        cfg.update(s.get("vnf_download") or {})
    except Exception:
        pass  # no PyYAML: DEFAULTS, which a test keeps equal to settings.yaml
    return cfg


# ---------------------------------------------------------------- names and plans
def version_for(night: dt.date) -> tuple[str, str]:
    for first, ver, pattern in VERSIONS:
        if night >= dt.date.fromisoformat(first):
            return ver, pattern
    raise ValueError(f"No VNF version before {VERSIONS[-1][0]}: {night}")


def item(sat: str, night: dt.date, cfg: dict, why: str = "") -> dict:
    ver, pattern = version_for(night)
    if ver == "v21":
        sat = "npp"  # before NOAA-20 only S-NPP exists
    name = pattern.format(sat=sat, day=night.strftime("%Y%m%d"))
    return {"key": f"{sat}_{night:%Y%m%d}", "sat": sat, "night": night.isoformat(), "version": ver, "name": name,
            "url": cfg["url_template"].format(version=ver, name=name), "filter": f"{sat}_d{night:%Y%m%d}",
            "why": why}


def have(raw: Path = RAW, today: dt.date | None = None, recheck_days: int = DEFAULTS["recheck_days"]) -> set[str]:
    """Keys (sat_YYYYMMDD) already in data/raw/vnf/, any version, plus the ones marked absent on EOG.

    An absent mark on a night less than recheck_days old is ignored: the file may simply not be published yet.
    """
    keys = {f"{m['sat']}_{m['day']}" for p in raw.glob("VNF_*") if (m := NAME.match(p.name))}
    cutoff = ((today or dt.date.today()) - dt.timedelta(days=recheck_days)).strftime("%Y%m%d")
    return keys | {k for k in skipped(raw) if k[-8:] <= cutoff}


def skipped(raw: Path = RAW) -> list[str]:
    f = raw / "absent_on_eog.txt"
    return [k for k in f.read_text().split() if k] if f.exists() else []


def weekly_plan(cfg: dict, today: dt.date, sats=None, raw: Path = RAW) -> list[dict]:
    """Nights from the day after the latest one held in the past 31 days (else weekly_days back) to today - latency.

    A gap longer than a month is not filled automatically: use --from for that.
    """
    sats = sats or cfg["satellites"]
    last = today - dt.timedelta(days=cfg["latency_days"])
    got = [dt.date(int(k[-8:-4]), int(k[-4:-2]), int(k[-2:])) for k in have(raw, today, cfg["recheck_days"])]
    recent = [d for d in got if last - dt.timedelta(days=31) < d <= last]
    start = max(recent) + dt.timedelta(days=1) if recent else last - dt.timedelta(days=cfg["weekly_days"] - 1)
    return range_plan(cfg, start, last, sats, raw, why="weekly")


def range_plan(cfg, start: dt.date, end: dt.date, sats, raw: Path = RAW, why: str = "range") -> list[dict]:
    done, out = have(raw, end + dt.timedelta(days=cfg["latency_days"]), cfg["recheck_days"]), []
    for n in range((end - start).days + 1):
        night = start + dt.timedelta(days=n)
        for sat in sats:
            it = item(sat, night, cfg, why)
            if it["key"] not in done and it["key"] not in {o["key"] for o in out}:
                out.append(it)
    return out


def widen_plan(cfg, start: dt.date | None = None, end: dt.date | None = None, sats=None, raw: Path = RAW) -> list[dict]:
    """Nights held with Gabon rows only, oldest first. Downloading one again adds the rows outside Gabon."""
    narrow, wide = set(), set()
    for p in raw.glob("VNF_*"):
        if m := NAME.match(p.name):
            (narrow if gabon_only(read_text(p)) else wide).add((m["day"], m["sat"]))
    out = []
    for day, sat in sorted(narrow - wide):
        night = dt.datetime.strptime(day, "%Y%m%d").date()
        if (start is None or night >= start) and (end is None or night <= end) and (not sats or sat in sats):
            out.append(item(sat, night, cfg, why="Gabon only"))
    return out


def targeted_plan(cfg: dict, truth: Path = TRUTH, raw: Path = RAW, sat: str = "j01") -> list[dict]:
    """Nights around each event start in outage_truth.csv, best-dated and most recent events first.

    One satellite per night (NOAA-20 from June 2018, S-NPP before) and one night in onset_step: the onset is
    what an alarm has to catch, and this keeps an event to about 15 files. Stop at any point: the list is in
    priority order, so whatever is downloaded is the most useful part.
    """
    with open(truth, newline="") as f:
        events = list(csv.DictReader(f))
    events.sort(key=lambda e: (CONFIDENCE.get(e["date_confidence"], 9), -int(e["start"].replace("-", ""))))
    done, out, seen = have(raw, recheck_days=cfg["recheck_days"]), [], set()
    for e in events:
        start = dt.date.fromisoformat(e["start"])
        for off in range(-cfg["onset_before"], cfg["onset_after"] + 1, cfg["onset_step"]):
            night = start + dt.timedelta(days=off)
            s = sat if night >= dt.date(2018, 6, 1) else "npp"
            it = item(s, night, cfg, why=f"{e['field']} {e['kind']} {e['start']} ({e['date_confidence']})")
            if it["key"] not in done and it["key"] not in seen:
                seen.add(it["key"])
                out.append(it)
    return out


# ---------------------------------------------------------------- ingest
class Rejected(Exception):
    pass


class NoDetection(Rejected):
    """A complete file with a header and no row: EOG has nothing for that night."""


def canonical(name: str) -> str | None:
    """'VNF_j01_d20261201_eog_v40.easy (1).csv' and Safari's un-gzipped copies map back to the EOG name."""
    clean = re.sub(r"\s*\(\d+\)", "", name).replace(" ", "")
    m = NAME.search(clean)
    return m.group(0) if m else None


def read_text(path: Path) -> str:
    b = path.read_bytes()
    return (gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b).decode("utf-8", errors="replace")


def lat_lon_columns(header: list[str]) -> tuple[int, int]:
    try:
        return (next(header.index(c) for c in LAT_COLS if c in header),
                next(header.index(c) for c in LON_COLS if c in header))
    except StopIteration:
        raise Rejected(f"colonnes latitude/longitude introuvables : {header[:6]}") from None


def inside(row: list[str], ilat: int, ilon: int, box: dict) -> bool:
    try:
        lat, lon = float(row[ilat]), float(row[ilon])
    except (ValueError, IndexError):
        return False
    return box["lat_min"] <= lat <= box["lat_max"] and box["lon_min"] <= lon <= box["lon_max"]


def gabon_only(text: str) -> bool:
    """True if a stored file has no row outside the old Gabon crop."""
    rows = csv.reader(io.StringIO(text))
    ilat, ilon = lat_lon_columns(next(rows, []))
    return all(inside(r, ilat, ilon, GABON_ONLY) for r in rows)


def add_outside_gabon(held: str, new: str) -> str:
    """A Gabon-only file kept exactly as it is, plus the new download's rows outside the old Gabon crop.

    The Gabon rows are never replaced, even if EOG has reprocessed the night since: rule-v2 has already run on them.
    """
    h, n = list(csv.reader(io.StringIO(held))), list(csv.reader(io.StringIO(new)))
    if h[0] != n[0]:
        raise Rejected("colonnes différentes du fichier déjà présent : rien n'a été modifié")
    ilat, ilon = lat_lon_columns(n[0])
    out = io.StringIO()
    out.write(held if held.endswith("\n") else held + "\n")
    csv.writer(out, lineterminator="\n").writerows(r for r in n[1:] if not inside(r, ilat, ilon, GABON_ONLY))
    return out.getvalue()


def crop(raw_bytes: bytes, box: dict) -> tuple[str, int, int]:
    """CSV text of the rows inside the box (header kept), total rows, kept rows."""
    if raw_bytes[:2] == b"\x1f\x8b":
        raw_bytes = gzip.decompress(raw_bytes)
    head = raw_bytes[:512].lstrip().lower()
    if head.startswith((b"<!doctype", b"<html", b"<")) or b"<html" in head:
        raise Rejected("page HTML au lieu des données : session EOG expirée ? Reconnecte-toi puis reclique")
    text = raw_bytes.decode("utf-8", errors="replace")
    rows = csv.reader(io.StringIO(text))
    header = next(rows, None)
    if not header:
        raise Rejected("fichier vide")
    ilat, ilon = lat_lon_columns(header)
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header)
    total = kept = 0
    for r in rows:
        if len(r) <= max(ilat, ilon):
            continue
        total += 1
        if inside(r, ilat, ilon, box):
            w.writerow(r)
            kept += 1
    if total == 0:
        raise NoDetection("aucune détection dans le fichier EOG")
    return out.getvalue(), total, kept


def ingest_file(src: Path, cfg: dict, raw: Path = RAW, delete: bool = True) -> dict:
    name = canonical(src.name)
    if not name:
        raise Rejected("nom de fichier non reconnu")
    text, total, kept = crop(src.read_bytes(), cfg["box"])
    raw.mkdir(parents=True, exist_ok=True)
    m = NAME.search(name)
    dest = raw / name
    for held in sorted(raw.glob(f"VNF_{m['sat']}_d{m['day']}_*")):  # same night already held, .gz or not
        if NAME.match(held.name) and gabon_only(before := read_text(held)):
            dest, text = held, add_outside_gabon(before, text)
            break
    data = text.encode("utf-8")
    tmp = raw / f".tmp_{dest.name}"  # written aside, then swapped in: an interruption cannot damage a held file
    tmp.write_bytes(gzip.compress(data) if dest.name.endswith(".gz") else data)
    os.replace(tmp, dest)
    log = raw / "ingest_log.csv"
    new = not log.exists()
    with open(log, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["file", "rows_global", "rows_kept", "ingested_at", "source"])
        w.writerow([name, total, kept, dt.datetime.now().isoformat(timespec="seconds"), src.name])
    if delete:
        src.unlink()
    return {"key": f"{m['sat']}_{m['day']}", "name": name, "total": total, "kept": kept}


def candidates(folder: Path) -> list[Path]:
    """VNF files in the downloads folder, finished ones only."""
    out = []
    for p in folder.glob("VNF_*"):
        if p.is_file() and not p.name.endswith(PARTIAL) and canonical(p.name):
            out.append(p)
    return sorted(out)


# ---------------------------------------------------------------- watcher + local page
class Session:
    def __init__(self, plan, cfg, downloads: Path, raw: Path = RAW):
        self.plan, self.cfg, self.downloads, self.raw = plan, cfg, downloads, raw
        self.done: dict[str, str] = {}
        self.errors: list[dict] = []
        self.lock = threading.Lock()
        self.sizes: dict[Path, int] = {}
        self.stop = threading.Event()

    def scan(self):
        """Ingest each VNF file whose size has not changed since the previous scan (download finished)."""
        for p in candidates(self.downloads):
            size = p.stat().st_size
            if self.sizes.get(p) != size:
                self.sizes[p] = size
                continue
            self.sizes.pop(p, None)
            try:
                r = ingest_file(p, self.cfg, self.raw)
                with self.lock:
                    self.done[r["key"]] = f"{r['kept']} détections gardées / {r['total']}"
                print(f"  ok  {r['name']}: {r['kept']} rows kept of {r['total']}")
            except NoDetection as e:  # some past nights: marked absent, or the page would wait for the file for ever
                m = NAME.search(canonical(p.name))
                self.skip(f"{m['sat']}_{m['day']}")
                p.unlink()
                print(f"  --  {p.name}: {e}, marked absent")
            except Rejected as e:
                bad = p.with_name(p.name + ".rejete")
                p.rename(bad)
                with self.lock:
                    self.errors.append({"file": p.name, "msg": str(e)})
                print(f"  !!  {p.name}: {e} (renamed {bad.name})")

    def watch(self, every: float = 1.5):
        while not self.stop.is_set():
            try:
                self.scan()
            except Exception as e:  # never kill the session on a filesystem hiccup
                print(f"  watcher: {e}")
            self.stop.wait(every)

    def skip(self, key: str, undo: bool = False):
        keys = set(skipped(self.raw))
        keys = keys - {key} if undo else keys | {key}
        self.raw.mkdir(parents=True, exist_ok=True)
        (self.raw / "absent_on_eog.txt").write_text("\n".join(sorted(keys)) + "\n")

    def status(self) -> dict:
        with self.lock:
            return {"done": dict(self.done), "skipped": skipped(self.raw), "errors": list(self.errors[-5:])}


PAGE = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Nightfire : session</title>
<style>
body{font:15px -apple-system,system-ui,sans-serif;margin:24px auto;max-width:980px;color:#1d1d1f}
h1{font-size:20px;margin:0 0 4px} .sub{color:#666;margin-bottom:16px}
#bar{position:sticky;top:0;background:#fff;padding:10px 0;border-bottom:1px solid #ddd;display:flex;gap:12px;align-items:center;z-index:2}
#next{font-size:17px;padding:10px 18px;border-radius:8px;border:0;background:#0a66c2;color:#fff;cursor:pointer}
#next:disabled{background:#9bb} #prog{font-weight:600} #err{color:#b00020;margin:8px 0}
table{border-collapse:collapse;width:100%;margin-top:8px} td,th{padding:6px 8px;border-bottom:1px solid #eee;text-align:left}
tr.done{background:#e8f6ea;color:#2e7d32} tr.skip{color:#aaa;text-decoration:line-through} tr.clicked td.st{color:#b26a00}
tr.cur{outline:2px solid #0a66c2} code{font-size:13px} button.s{font-size:12px} .why{color:#777;font-size:12px}
</style>
<h1>Nightfire : __TITLE__</h1>
<div class="sub">Un clic = un fichier. Le reste (vérification, découpe Nigeria-Angola, rangement, suppression du fichier mondial)
se fait tout seul dès que le téléchargement est fini. Raccourci : touche <b>Entrée</b> pour le suivant.</div>
<div id="bar"><button id="next">Télécharger le suivant</button><span id="prog"></span>
<button class="s" onclick="fetch('/quit',{method:'POST'}).then(()=>document.body.innerHTML='<h1>Session terminée</h1>')">Terminer</button></div>
<div id="err"></div>
<table><thead><tr><th>Nuit</th><th>Sat.</th><th>Fichier</th><th>État</th><th></th></tr></thead><tbody id="rows"></tbody></table>
<script>
const PLAN=__PLAN__; const clicked=new Set(); let st={done:{},skipped:[],errors:[]};
const rows=document.getElementById('rows');
PLAN.forEach(p=>{const tr=document.createElement('tr');tr.id='r_'+p.key;
 tr.innerHTML=`<td>${p.night}</td><td>${p.sat}</td><td><a href="${p.url}" target="_blank" rel="noopener">${p.name}</a>
 <button class="s" title="Copier le filtre pour le navigateur EOG">${p.filter}</button><div class="why">${p.why}</div></td>
 <td class="st">à faire</td><td><button class="s ab">Absent</button></td>`;
 tr.querySelector('a').onclick=()=>{clicked.add(p.key);render()};
 tr.querySelector('button').onclick=()=>navigator.clipboard.writeText(p.filter);
 tr.querySelector('.ab').onclick=()=>fetch('/skip?key='+p.key+(st.skipped.includes(p.key)?'&undo=1':''),{method:'POST'}).then(poll);
 rows.appendChild(tr)});
function pending(){return PLAN.filter(p=>!(p.key in st.done)&&!st.skipped.includes(p.key))}
function render(){let left=pending();
 PLAN.forEach(p=>{const tr=document.getElementById('r_'+p.key),s=tr.querySelector('.st'),ab=tr.querySelector('.ab');
  tr.className='';ab.textContent='Absent';
  if(p.key in st.done){tr.className='done';s.textContent='✓ '+st.done[p.key]}
  else if(st.skipped.includes(p.key)){tr.className='skip';s.textContent='absent';ab.textContent='Annuler'}
  else if(clicked.has(p.key)){tr.className='clicked';s.textContent='en attente du fichier…'}
  else s.textContent='à faire'});
 const nxt=left.find(p=>!clicked.has(p.key));
 document.querySelectorAll('tr.cur').forEach(t=>t.classList.remove('cur'));
 if(nxt)document.getElementById('r_'+nxt.key).classList.add('cur');
 const b=document.getElementById('next');b.disabled=!nxt;
 b.textContent=nxt?'Télécharger le suivant : '+nxt.sat+' '+nxt.night
   :(left.length?'En attente des derniers fichiers…':'Tout est là ✓');
 document.getElementById('prog').textContent=`${PLAN.length-left.length} / ${PLAN.length}`;
 document.getElementById('err').innerHTML=st.errors.map(e=>'⚠ '+e.file+' : '+e.msg).join('<br>')}
function openNext(){const n=pending().find(p=>!clicked.has(p.key));if(!n)return;clicked.add(n.key);window.open(n.url,'_blank','noopener');render()}
document.getElementById('next').onclick=openNext;
document.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.tagName!=='BUTTON'){e.preventDefault();openNext()}});
function poll(){return fetch('/status').then(r=>r.json()).then(j=>{st=j;render()}).catch(()=>{})}
setInterval(poll,1500);poll();
</script></html>"""


def serve(session: Session, title: str, open_browser: bool = True):
    page = PAGE.replace("__TITLE__", title).replace("__PLAN__", json.dumps(session.plan))
    port = session.cfg["port"]

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, body: str, ctype: str):
            b = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path.startswith("/status"):
                self._send(json.dumps(session.status()), "application/json")
            else:
                self._send(page, "text/html; charset=utf-8")

        def do_POST(self):
            u = urlparse(self.path)
            if u.path == "/skip":
                q = parse_qs(u.query)
                session.skip(q["key"][0], undo="undo" in q)
            elif u.path == "/quit":
                session.stop.set()
                threading.Thread(target=httpd.shutdown, daemon=True).start()
            self._send("{}", "application/json")

    httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=session.watch, daemon=True).start()
    url = f"http://127.0.0.1:{port}/"
    print(f"Page de session : {url}  (Ctrl+C ou bouton Terminer pour arrêter)")
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        session.stop.set()
        session.scan()  # last pass, so a file that finished at the very end is not left behind
        session.scan()
        httpd.server_close()


# ---------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--targeted", action="store_true", help="nights around the event onsets in outage_truth.csv")
    ap.add_argument("--from", dest="start", type=dt.date.fromisoformat)
    ap.add_argument("--to", dest="end", type=dt.date.fromisoformat)
    ap.add_argument("--sats", nargs="+", choices=["npp", "j01", "j02"])
    ap.add_argument("--widen", action="store_true",
                    help="nights held with Gabon only (all, or --from/--to): adds the wider area, Gabon rows untouched")
    ap.add_argument("--max", type=int, default=0, help="at most this many files in the session (0 = all)")
    ap.add_argument("--downloads", type=Path, default=Path.home() / "Downloads")
    ap.add_argument("--ingest-only", action="store_true", help="process the VNF files already in Downloads, then exit")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    cfg = settings()

    if a.ingest_only:
        s = Session([], cfg, a.downloads)
        s.sizes = {p: p.stat().st_size for p in candidates(a.downloads)}  # treat what is there as finished
        s.scan()
        print(f"{len(s.done)} file(s) ingested, {len(s.errors)} rejected.")
        return 0 if not s.errors else 1

    today = dt.date.today()
    if a.targeted:
        plan, title = targeted_plan(cfg), "fenêtres autour des événements connus (ordre de priorité)"
    elif a.widen:
        plan, title = widen_plan(cfg, a.start, a.end, a.sats), "élargir les nuits qui n'ont que le Gabon"
    elif a.start:
        plan = range_plan(cfg, a.start, a.end or today - dt.timedelta(days=cfg["latency_days"]),
                          a.sats or cfg["satellites"])
        title = f"{a.start} → {a.end or 'hier'}"
    else:
        plan, title = weekly_plan(cfg, today, a.sats), "rattrapage des dernières nuits"
    if a.max:
        plan = plan[: a.max]
    if not plan:
        print("Rien à télécharger : tout est déjà dans data/raw/vnf/.")
        return 0
    print(f"{len(plan)} fichier(s) à récupérer. Dossier surveillé : {a.downloads}")
    serve(Session(plan, cfg, a.downloads), title, open_browser=not a.no_browser)
    return 0


if __name__ == "__main__":
    sys.exit(main())
