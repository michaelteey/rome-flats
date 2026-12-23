"""sources/*.json -> data.json: rules applied, the same flat on several sites merged into one card, walk times added."""
import glob, json, os, re, time, urllib.request
from common import *
load = lambda p, d: json.load(open(p)) if os.path.exists(p) else d
poly = load("pigneto_side.json", []); old = load("data.json", {"flats": []}); cache = load("walk_cache.json", {})
now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()); LABEL = {"casa": "Casa.it", "immobiliare": "Immobiliare.it", "tecnocasa": "Tecnocasa", "remax": "RE/MAX", "gabetti": "Gabetti", "subito": "Subito"}
# reviews.json {advert url: {"photo": first photo when checked, "out": reason, "notes": [...]}}: what reading the full advert and looking at its first photo showed.
# Search results on immobiliare.it / casa.it carry almost no text, so a flat seen only there stays off the page until it has been reviewed.
reviews = load("reviews.json", {})
def inside(lat, lon):
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:]+poly[:1]):
        if (y1 > lat) != (y2 > lat) and lon < (x2-x1)*(lat-y1)/(y2-y1)+x1: c = not c
    return c
rows, bad, reads, why = [], [], {}, {}
for p in sorted(glob.glob("sources/*.json")):
    n = os.path.basename(p)[:-5]; d = json.load(open(p)); reads[LABEL[n]] = d["readAt"]; bad += d.get("excluded", [])
    for r in d["rows"]: r["src"] = n; r["floor"], r["level"] = floor({"primo": 1, "secondo": 2, "terzo": 3, "quarto": 4, "quinto": 5, "sesto": 6, "settimo": 7, "ottavo": 8, "nono": 9, "decimo": 10}.get(str(r.get("floorRaw")).lower(), r.get("floorRaw"))); rows.append(r)
def reject(r):
    t = " ".join([r["desc"], r["street"], r.get("kind") or ""])
    if not r["price"] or r["price"] > PRICE_CAP or (r["rooms"] or 0) < MIN_ROOMS: return "price/rooms"
    if BARE.search(t): return "nuda proprieta"
    if AUCTION.search(t) or re.search("balduina immobiliare", r.get("agency") or "", re.I): return "auction"   # that agency only lists auctions
    if re.search(r"^\W*venduto|venduto\s*!", t, re.I): return "sold"
    if re.search(r"palazzo|vetrina|negozio|locale commerciale", (r.get("kind") or "")+" "+r["desc"][:60], re.I): return "not a home"
    if re.search("pigneto", r.get("zone") or "", re.I) or inside(r["lat"], r["lon"]): return "pigneto side"
    if any(p and abs(p-r["price"]) <= .02*p and m and r["sqm"] and abs(m-r["sqm"]) <= .12*m+1 and dist((a, o), (r["lat"], r["lon"])) < 250 for p, m, a, o in bad): return "matches an auction / nuda proprieta on casa.it"
st = lambda s: re.sub(r"[^a-z]", "", re.sub(r"\b(via|viale|piazza|largo|degli|della|delle|dei|di|del|de)\b", "", s.lower()))
wrong = {st(r["street"]) for r in rows if reject(r) == "pigneto side"} - {""}   # one street, one side: map pins wobble across the line
keep = []
for r in rows:
    w = reject(r) or ("pigneto side" if st(r["street"]) in wrong else None)
    if w: why[w] = why.get(w, 0)+1
    else: keep.append(r)
def same(a, b):
    m = dist((a["lat"], a["lon"]), (b["lat"], b["lon"])); s1, s2 = st(a["street"]), st(b["street"])
    if a["src"] == b["src"] and a["id"] == b["id"]: return True
    if a["price"] == b["price"] and a["sqm"] == b["sqm"] and a["rooms"] == b["rooms"] and a["floor"] == b["floor"] and a["level"] != "unknown" and m < (1200 if s1 and s1 == s2 else 350): return True
    if m > (500 if s1 and s1 == s2 else 220): return False
    if abs(a["price"]-b["price"]) > .021*a["price"] or abs((a["sqm"] or 0)-(b["sqm"] or 0)) > .07*(a["sqm"] or 1): return False
    return a["level"] == b["level"] and a["floor"] == b["floor"] or "unknown" in (a["level"], b["level"])
groups = []
RANK = {"immobiliare": 0, "tecnocasa": 1, "casa": 2, "remax": 3, "gabetti": 4, "subito": 5}
for r in sorted(keep, key=lambda r: (RANK[r["src"]], r["id"])):
    g = next((g for g in groups if any(same(x, r) for x in g)), None)
    g.append(r) if g else groups.append([r])
key = lambda a, o: f"{a:.4f},{o:.4f}"
def pt(g):
    r = next((x for x in g if re.search(r"\d", x["street"])), None) or next((x for x in g if x["src"] in ("immobiliare", "tecnocasa")), g[0]); return r["lat"], r["lon"]
need = sorted({key(*pt(g)) for g in groups} - set(cache))
for i in range(0, len(need), 60):
    part = need[i:i+60]; co = ";".join([f"{STATION[1]},{STATION[0]}"]+[",".join(k.split(",")[::-1]) for k in part])
    try:
        u = f"https://routing.openstreetmap.de/routed-foot/table/v1/foot/{co}?destinations=0&annotations=duration"
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "rome-flats/1.0"}), timeout=30))["durations"][1:]
        cache.update({k: round(v[0]/60) for k, v in zip(part, d) if v[0] is not None})
    except Exception as e: print("walk times unavailable, estimating:", e)
prev = {s["url"]: f for f in old["flats"] for s in f["links"]}
flats, far, todo = [], 0, []
def out(k): why[k] = why.get(k, 0)+1
for g in groups:
    seen = [reviews[x["url"]] for x in g if x["url"] in reviews]
    gone = next((v["out"] for v in seen if v.get("out")), None)
    if gone: out(gone); continue
    if any(x.get("beds") for x in g) and max(x.get("beds") or 0 for x in g) < 2: out("one bedroom"); continue
    lat, lon = pt(g); walk = cache.get(key(lat, lon)) or round(dist(STATION, (lat, lon))*1.3/75)
    if walk > 20: far += 1; continue
    if g[0]["src"] in ("immobiliare", "casa"):
        v = reviews.get(g[0]["url"]); photo = (g[0]["photos"] or [""])[0]
        if v is None or v.get("photo") != photo: todo.append(dict(url=g[0]["url"], photo=photo, price=g[0]["price"], street=g[0]["street"], again=v is not None))
        if not seen and all(x["src"] in ("immobiliare", "casa") for x in g): continue
    first = lambda k: next((x[k] for x in g if x.get(k) not in (None, "")), None)
    txt = " ".join(x["desc"] for x in g); lv = next((x for x in g if x["level"] != "unknown"), g[0]); price = min(x["price"] for x in g); sqm = first("sqm")
    beds = [x["beds"] for x in g if x.get("beds")]; o = next((prev[x["url"]] for x in g if x["url"] in prev), {})
    notes = [k for k, rx in dict(occupied=r"(?:risulta|attualmente|immobile|appartamento) (?:è )?(?:occupat|affittat|locat)|occupato senza|con inquilin|già locat", investment=r"uso investimento|ottima rendita|a reddito", renovate=r"da ristrutturare", notHome=r"\bC/?[123]\b|laboratorio|uso ufficio").items() if re.search(rx, txt, re.I)]
    if sqm and price/sqm < 3000: notes.append("cheap")
    notes = sorted(set(notes) | {n for v in seen for n in v.get("notes", [])})
    links = {}
    for x in g: links.setdefault(LABEL[x["src"]], x["url"])
    hist = o.get("history") or [[now[:10], price]]
    if hist[-1][1] != price: hist.append([now[:10], price])
    flats.append(dict(id=g[0]["src"][0]+str(g[0]["id"]), price=price, rooms=first("rooms"), beds=max(beds) if beds else None, baths=first("baths"), sqm=sqm, floor=lv["floor"], level=lv["level"],
        floorRaw=str(lv.get("floorRaw") or ""), lift=first("lift"), street=(lambda c: " ".join(w.capitalize() if w.isupper() and len(w) > 1 else w for w in c.split()))(next((x["street"] for x in g if re.search(r"\d", x["street"])), None) or first("street") or ""), zone=first("zone") or "", lat=lat, lon=lon, walk=walk,
        side=dist(SAN_GIOVANNI, (lat, lon)) < 1300, agency=first("agency") or "", agencies=len({x["agency"] for x in g}), desc=max((x["desc"] for x in g), key=len)[:900],
        photos=max((x["photos"] for x in g), key=len), links=[dict(site=k, url=v) for k, v in links.items()], notes=notes, firstSeen=o.get("firstSeen", now), history=hist))
json.dump(cache, open("walk_cache.json", "w"), indent=0, sort_keys=True)
json.dump(dict(updated=max(reads.values()), started=old.get("started", now), reads=reads, flats=flats), open("data.json", "w"), ensure_ascii=False, indent=0)
print(f"{len(rows)} adverts -> {len(flats)} flats; left out: {why}, over 20 min walk: {far}")
json.dump(todo, open("todo.json", "w"), ensure_ascii=False, indent=0)
print(f"{len(todo)} to review (todo.json)", *[t["url"] for t in todo])
