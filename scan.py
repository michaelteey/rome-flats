"""Reads the property sites that answer openly. Each writes sources/<name>.json only when its read was complete."""
import html, json, re, sys, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from common import *
UA = "Mozilla/5.0 (compatible; rome-flats/1.0; personal flat search)"

def get(u, tries=3):
    u = urllib.parse.quote(u, safe=":/?&=%+,;'")
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Language": "it"}), timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if i == tries-1: raise
            time.sleep(2*(i+1))

def many(f, xs):
    with ThreadPoolExecutor(4) as p: return list(p.map(f, xs))

def near(lat, lon): return lat and lon and dist(STATION, (float(lat), float(lon))) < 1900
def text(h): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()

def medialab(host):
    """Tecnocasa / Tecnorete (same site, different agencies)"""
    def estates(h): return json.loads(html.unescape(re.search(r':estates="([^"]*)"', h)[1]))
    base = f"https://www.{host}.it/annunci/immobili/lazio/roma/roma/"
    found = {}
    for z in ("re-di-roma-san-giovanni", "appio-latino-colli-albani"):
        h = get(base+z+".html")
        last = max([int(x) for x in re.findall(z+r"\.html/pag-(\d+)", h)] or [1])
        for pg in [h] + many(lambda n: get(f"{base}{z}.html/pag-{n}"), range(2, last+1)):
            for e in estates(pg): found[e["id"]] = e
    want = [e for e in found.values() if (num(e["price"]) or 1e9) <= PRICE_CAP and (num(e.get("rooms")) or 0) >= MIN_ROOMS]
    def detail(e):
        h = html.unescape(get(e["detail_url"]))
        mp = re.search(r'"map":\{"latitude":([\d.]+),"longitude":([\d.]+)', h)
        f = json.loads(re.search(r'"features":(\{"id".*?\})', h)[1])
        d = re.search(r'"description":("(?:[^"\\]|\\.)*?")', h[h.find('"description":"<p>'):] if '"description":"<p>' in h else h)
        ph = list(dict.fromkeys(x.replace("\\/", "/") for x in re.findall(r'https:\\/\\/[^"]*?\\/estates\\/%s\\/images\\/\d+\\/detail\.jpe?g' % e["id"], h)))
        if re.search("nuda", f.get("property_type") or "", re.I) or not mp: return None
        fl = re.split(r"\s+(?:di|con)\s+", f.get("floor") or "")[0]
        return dict(id=str(e["id"]), url=e["detail_url"], price=num(e["price"]), rooms=num(e["rooms"]), beds=f.get("bedrooms"),
            baths=num(e.get("bathrooms")), sqm=num(e["surface"]), floorRaw=fl, lift={"Sì": True, "No": False}.get(f.get("elevator_immo")),
            street=re.sub(r"^Roma,\s*| - .*$", "", e["subtitle"]), lat=float(mp[1]), lon=float(mp[2]), agency=host.capitalize(),
            desc=text(json.loads(d[1])) if d else "", photos=ph[:12] or [i["url"]["detail"] for i in e["images"]])
    return [x for x in many(detail, want) if x]

def remax():
    out = {}
    for z in ("re-di-roma-san-giovanni", "appio-latino-colli-albani"):
        n, seen = 1, 0
        while n < 15:
            h = get(f"https://www.remax.it/vendita-appartamenti/roma/{z}?page={n}").replace('\\"', '"')
            total = int(re.search(r"(\d+) appartament[io]", h)[1])
            urls = re.findall(r'"url":"(https://[^"]+/vendita-[^"]+)"', h)
            ps = re.findall(r'"property":(\{"id".*?"updatedAt":"[^"]*"\})', h)
            for p in ps:
                p = json.loads(p.replace("\\\\", "\\")); p["_url"] = next((u for u in urls if u.endswith(p["code"])), None); out[p["code"]] = p
            seen += len(ps)
            if not ps or seen >= total: break
            n += 1
        if seen < total: raise RuntimeError(f"{z}: {seen} of {total}")
    def full(p):
        d, ph = "", [p["mainPhotoUrl"]]
        h = get(p["_url"]).replace('\\"', '"')
        ph = list(dict.fromkeys(ph + re.findall(r'https://[^"\s\\]+/properties/%s/[\w.-]+?\.(?:jpe?g|webp|png)' % p["gestimId"], h)))
        m = re.search(r'<meta name="description" content="([^"]*)"', h); d = text(m[1]) if m else ""
        return dict(id=p["code"], url=p["_url"], price=p["price"], rooms=p["rooms"], beds=p["bedrooms"], baths=p["bathrooms"], sqm=p["totalArea"],
            floorRaw=p["floor"], street=p["address"] or p["neighborhood"], lat=p["latitude"], lon=p["longitude"], agency=p["agencyName"], desc=d, photos=ph[:12])
    want = [p for p in out.values() if p["price"] and p["price"] <= PRICE_CAP and (p["rooms"] or 0) >= MIN_ROOMS and not p["isBareOwnership"] and not p["isSold"] and p["_url"] and near(p["latitude"], p["longitude"])]
    return many(full, want)

def gabetti():
    def page(n):
        h = get(f"https://www.gabetti.it/vendita/roma?tipoDestinazioneUso=1&prezzoMax={PRICE_CAP}&page={n}").replace('\\"', '"')
        i = h.index('"initialData":')
        return json.JSONDecoder().raw_decode(h[i+14:].replace("\\\\", "\\"))[0], int(re.search(r'"totalPages":(\d+)', h)[1])
    first, pages = page(1)
    rows = first + [r for a, _ in many(page, range(2, pages+1)) for r in a]
    for r in rows: r["rooms"], r["price"] = num(r["rooms"]), num(r["price"])   # rooms arrives as "5+" on some
    want = {r["id"]: r for r in rows if r["price"] and r["price"] <= PRICE_CAP and (r["rooms"] or 0) >= MIN_ROOMS and near(r["lat"], r["lon"])}
    def full(r):
        u = f'https://www.gabetti.it/vendita/roma/{r["typeSlug"]}/{r["id"]}'
        h = get(u); m = re.search(r">Piano</dt><dd[^>]*>([^<]*)<", h)
        d = re.search(r"Descrizione</h\d>(.*?)</section>", h, re.S)
        return dict(id=str(r["id"]), url=u, price=r["price"], rooms=r["rooms"], baths=r["bathrooms"], sqm=r["squareMeters"], floorRaw=m[1] if m else None,
            street=re.sub(r"\s+0+$", "", r["address"]), lat=r["lat"], lon=r["lon"], agency="Gabetti", desc=text(d[1]) if d else "", photos=r["images"][:12])
    return many(full, want.values())

def subito():
    ads = {}
    def q(s):
        h = get(f"https://www.subito.it/annunci-lazio/vendita/appartamenti/roma/roma/?q={s.replace(' ', '+')}&pe={PRICE_CAP}&rs={MIN_ROOMS}")
        return json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)[1])["props"]["pageProps"]["initialState"]["items"]["originalList"]
    for l in many(q, ["san giovanni", "re di roma", "tuscolana", "tuscolano", "ponte lungo", "furio camillo", "appio latino", "appia nuova", "villa fiorelli", "piazza ragusa"]):
        for a in l: ads[a["urn"]] = a
    out = []
    for a in ads.values():
        f = {k.strip("/"): v["values"][0] for k, v in a["features"].items() if v.get("values")}
        m = a["geo"].get("map") or {}
        if not near(m.get("latitude"), m.get("longitude")): continue
        body = text(a["body"]); s = re.search(r"\b((?:via|viale|piazza|largo|circonvallazione)\s+(?:(?:de|del|della|dei|degli|di|la)\s+)*[A-ZÀ-Ú]\w+(?:\s+[A-ZÀ-Ú]\w+)?)", a["subject"]+" . "+body, re.I)
        out.append(dict(id=a["urn"].split(":")[-1], url=a["urls"]["default"], price=num(f.get("price", {}).get("key")), rooms=num(f.get("room", {}).get("value")),
            baths=num(f.get("bathrooms", {}).get("value")), sqm=num(f.get("size", {}).get("key")), floorRaw=f.get("floor", {}).get("value"), lift=True if "elevator" in f else None,
            street=s[1].title() if s else "", lat=float(m["latitude"]), lon=float(m["longitude"]), agency=a["advertiser"].get("shopName") or "", desc=a["subject"]+". "+body,
            photos=[i["cdnBaseUrl"]+"?rule=gallery-desktop-1x-auto" for i in a["images"]][:12], approx=int(m.get("zoom") or 0) < 15))
    return out

SOURCES = {"tecnocasa": lambda: medialab("tecnocasa"), "remax": remax, "gabetti": gabetti, "subito": subito}
def run(n):
    t = time.time()
    try:
        rows = SOURCES[n](); json.dump({"readAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rows": rows}, open(f"sources/{n}.json", "w"), ensure_ascii=False, indent=0)
        return f"{n}: {len(rows)} rows, {time.time()-t:.0f}s"
    except Exception as e: return f"{n}: FAILED, kept the last good read ({type(e).__name__}: {str(e)[:160]})"
if __name__ == "__main__":
    with ThreadPoolExecutor(5) as p:
        for r in p.map(run, sys.argv[1:] or SOURCES): print(r, flush=True)
