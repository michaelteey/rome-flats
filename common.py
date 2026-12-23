import re, math
STATION = (41.8796, 12.5234)       # Roma Tuscolana
SAN_GIOVANNI = (41.8855, 12.5095)
PRICE_CAP, MIN_ROOMS = 380000, 3   # the page itself opens at 340,000
BARE = re.compile(r"nuda[\s-]+propriet|usufrutt", re.I)
AUCTION = re.compile(r"\basta\b|\baste\b|all'asta|astagiudiziaria|pre-?asta|offerta minima", re.I)

def dist(a, b):
    r = math.pi / 180
    return math.hypot((b[1]-a[1])*r*math.cos(a[0]*r), (b[0]-a[0])*r) * 6371000

def num(s):
    d = re.sub(r"[^\d]", "", str(s or "").split(",")[0])
    return int(d) if d else None

def floor(raw):
    """-> (number or None, 'ground' | 'upper' | 'unknown')"""
    s = str(raw if raw is not None else "").strip().lower()
    if not s: return None, "unknown"
    if re.search(r"semi|interrat|terra|terreno|rialzat|ammezz", s) or s in ("t", "r", "s", "pt"): return 0, "ground"
    m = re.search(r"-?\d+", s)
    if m:
        n = int(m[0]); return (n, "upper") if n > 0 else (0, "ground")
    if re.search(r"ultimo|attico|alto|medio", s): return None, "upper"
    return None, "unknown"
