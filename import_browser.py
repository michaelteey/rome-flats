"""Turns what the readers/*.js printed in a Claude browser session into sources/casa.json and sources/immobiliare.json.
Usage: import_browser.py <session transcript .jsonl> [--first]. A site is only replaced when every page of both zones was read."""
import json, re, sys, time
from common import *
blobs = []
def walk(o):
    if isinstance(o, str):
        for m in re.finditer(r'"(?:@@|\d{8}~|\d+ of pages)(?:[^"\\]|\\.)*"', o):
            try: blobs.append(json.loads(m[0]))
            except ValueError: pass
        if '--first' in sys.argv:
            for m in re.finditer(r'\{\\"id\\":(?:[^"\\]|\\.)*?\}(?=")', o):
                try: olds.append(json.loads(json.loads('"'+m[0]+'"')))
                except ValueError: pass
    elif isinstance(o, dict): [walk(v) for v in o.values()]
    elif isinstance(o, list): [walk(v) for v in o]
olds = []
for line in open(sys.argv[1]):
    try: o = json.loads(line)
    except ValueError: continue
    if o.get("type") == "user": walk(o.get("message", {}).get("content"))
now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
def save(n, rows, **k): json.dump({"readAt": now, "rows": rows, **k}, open(f"sources/{n}.json", "w"), ensure_ascii=False, indent=0); print(n, len(rows), "rows")

pages, irows, cpages, crows, bad = {}, {}, {}, {}, []
for b in blobs:
    L = b.split("\n"); h = L[0].split()
    if h[0] == "@@ids": pages.setdefault(h[1], {})[int(h[2].split("/")[0])] = (int(h[2].split("/")[1]), h[4:])
    if h[0] == "@@casa": cpages.setdefault(h[1], {})[int(h[2].split("/")[0])] = int(h[2].split("/")[1])
    for l in L:
        f = l.split("~")
        if re.fullmatch(r"I\d+", f[0]) and len(f) == 16: irows[f[0][1:]] = f
        elif re.fullmatch(r"\d{8}", f[0]) and len(f) == 14: crows[f[0]] = f
        elif f[0] == "X": bad.append([num(f[1]), num(f[2]), float(f[3]), float(f[4])])
for o in olds:
    if o.get("au") or "nuda" in (o.get("av") or "") or BARE.search(o["d"]): bad.append([num(o["p"]), o["m"], o["la"], o["lo"]])
full = lambda z, last: bool(z) and all(set(p) >= set(range(1, last(p)+1)) for p in z.values())
n = lambda s: int(s) if re.fullmatch(r"\d+", s or "") else None
if len(pages) == 2 and full(pages, lambda p: p[1][0] if 1 in p else 99):
    ids = {i for p in pages.values() for _, x in p.values() for i in x}
    save("immobiliare", [dict(id=i, url=f"https://www.immobiliare.it/annunci/{i}/", price=n(f[1]), rooms=num(f[2]), beds=n(f[3]), baths=num(f[4]), sqm=n(f[5]),
        floorRaw=f[6], lift=True if f[7] == "1" else None, street=f[8].rstrip(", 0") if f[8].endswith(", 0") else f[8], zone=f[9], lat=float(f[10]), lon=float(f[11]), kind=f[12], agency=f[13], desc=f[14],
        photos=[f"https://pwm.im-cdn.it/image/{p}/l-c.jpg" for p in f[15].split()]) for i, f in irows.items() if i in ids])
else: print("immobiliare: incomplete, kept the last good read", {k: sorted(v) for k, v in pages.items()})
if "--first" in sys.argv or (len(cpages) == 2 and full(cpages, lambda p: p.get(1, 99))):
    save("casa", [dict(id=i, url=f"https://www.casa.it/immobili/{i}/", price=num(f[1]), rooms=num(f[2]), baths=num(f[3]), sqm=num(f[4]), floorRaw=f[5], street=f[6], zone=f[7],
        lat=float(f[8]), lon=float(f[9]), kind=f[10], agency=f[11], desc=f[12].strip(), photos=["https://images-1.casa.it/800x600"+(p if p[0] == "/" else "/listing/"+p) for p in f[13].split()]) for i, f in crows.items()], excluded=bad)
else: print("casa: incomplete, kept the last good read", {k: sorted(v) for k, v in cpages.items()})
