"""Contact sheet of the first photo of every advert in todo.json, to spot VENDUTO / IN TRATTATIVA / ASTA stamps. Usage: sheet.py out.png (needs Pillow)"""
import io, json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
T = json.load(open("todo.json"))
def get(t):
    try: return Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(t["photo"], headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read())).convert("RGB").resize((320, 240))
    except Exception as e: return "no photo: "+str(e)[:35]
W = Image.new("RGB", (320*5, 260*max(1, -(-len(T)//5))), "white"); d = ImageDraw.Draw(W)
for i, (t, p) in enumerate(zip(T, ThreadPoolExecutor(8).map(get, T))):
    x, y = 320*(i % 5), 260*(i//5); d.text((x+4, y+244), t["url"].rstrip("/").split("/")[-1]+" "+t["street"], fill="black")
    d.text((x+4, y+100), p, fill="red") if isinstance(p, str) else W.paste(p, (x, y))
W.save(sys.argv[1]); print(len(T), "photos")
