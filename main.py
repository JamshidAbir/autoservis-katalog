import os, time, requests
from fastapi import FastAPI, Request, Query
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"), override=False)

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

MS_TOKEN = os.getenv("MOYSKLAD_TOKEN")
BASE = "https://api.moysklad.ru/api/remap/1.2"
H = {"Authorization": f"Bearer {MS_TOKEN}", "Accept-Encoding": "gzip"}

# ── Cache (15 daqiqa) ─────────────────────────────────────────────────────────
_cache = {}
_cache_ts = {}

def _get(url, params=None, ttl=900):
    key = url + str(sorted((params or {}).items()))
    if key in _cache and time.time() - _cache_ts[key] < ttl:
        return _cache[key]
    r = requests.get(url, headers=H, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    _cache[key] = data
    _cache_ts[key] = time.time()
    return data

# ── Yordamchi funksiyalar ─────────────────────────────────────────────────────
def get_rate():
    try:
        r = requests.get("https://cbu.uz/uz/arkhiv-kursov-valyut/json/USD/", timeout=5)
        return float(r.json()[0]["Rate"])
    except:
        return 12700

def get_categories():
    data = _get(f"{BASE}/entity/productfolder")
    cats = data.get("rows", [])
    return [c for c in cats if "productFolder" not in c]

def get_currency_map():
    """Har tovarning sotuv narxi valyutasini olish: {pid: 'USD'|'UZS'}"""
    result = {}
    offset = 0
    while True:
        data = _get(f"{BASE}/entity/product",
                    {"limit": 1000, "offset": offset,
                     "expand": "salePrices.currency"}, ttl=3600)
        rows = data.get("rows", [])
        for p in rows:
            pid = p["id"]
            prices = p.get("salePrices", [])
            if prices:
                cur = prices[0].get("currency", {})
                if isinstance(cur, dict):
                    result[pid] = cur.get("isoCode", "UZS")
        if len(rows) < 1000:
            break
        offset += 1000
    return result

def get_products(folder_id=None, search=None, limit=24, offset=0):
    params = {"limit": limit, "offset": offset}
    if folder_id:
        params["filter"] = f"productFolder={BASE}/entity/productfolder/{folder_id}"
    if search:
        params["search"] = search
    data = _get(f"{BASE}/report/stock/all", params)
    rows = data.get("rows", [])
    total = data.get("meta", {}).get("size", 0)
    return rows, total

def enrich(product, rate, currency_map=None):
    """Tovar ma'lumotlarini boyitish: USD narxlarni UZS ga o'tkazish."""
    p = dict(product)
    pid   = p["meta"]["href"].split("/")[-1].split("?")[0]
    sale  = p.get("salePrice", 0) or 0
    buy   = p.get("price", 0) or 0
    stock = p.get("stock", 0) or 0

    # Narx < 1000: USD da kiritilgan ($250 kabi) → kursga ko'paytirish
    # Narx >= 1000: UZS da kiritilgan (150000 so'm kabi) → o'zgarishsiz
    cur = (currency_map or {}).get(pid, "UZS")
    if cur == "USD" and 0 < sale < 1000:
        sale = sale * rate
    if cur == "USD" and 0 < buy < 1000:
        buy = buy * rate

    p["sale_uzs"] = int(sale)
    p["buy_uzs"]  = int(buy)
    p["stock"]    = int(stock)
    p["pid"]      = pid
    p["currency"] = cur

    issues = []
    if sale == 0:              issues.append("narx_yoq")
    if buy == 0:               issues.append("tan_narx_yoq")
    if buy > 0 and buy >= sale: issues.append("foyda_yoq")
    if stock == 0:             issues.append("stok_yoq")
    p["issues"] = issues
    return p

# ── Sahifalar ─────────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    rate = get_rate()
    cats = get_categories()
    cur_map = get_currency_map()
    top, _ = get_products(limit=8)
    return templates.TemplateResponse(request, "index.html", {
        "cats": cats,
        "top": [enrich(p, rate, cur_map) for p in top],
        "rate": rate,
    })

@app.get("/katalog", response_class=HTMLResponse)
async def catalog(
    request: Request,
    folder: str = None,
    search: str = None,
    page: int = 1,
):
    rate = get_rate()
    cats = get_categories()
    limit = 24
    offset = (page - 1) * limit
    current_cat = next((c for c in cats if c["id"] == folder), None) if folder else None

    cur_map = get_currency_map()
    rows, total = get_products(folder, search, limit, offset)
    products = [enrich(p, rate, cur_map) for p in rows]
    pages = max(1, (total + limit - 1) // limit)

    return templates.TemplateResponse(request, "catalog.html", {
        "cats": cats,
        "products": products, "rate": rate,
        "total": total, "page": page, "pages": pages,
        "folder": folder, "current_cat": current_cat,
        "search": search or "",
    })

@app.post("/zakaz")
async def zakaz(request: Request):
    data = await request.json()
    bot_token = os.getenv("BOT_TOKEN")
    chat_id   = os.getenv("TG_UPLOAD_CHAT")
    msg = (
        f"🛒 *Yangi buyurtma!*\n\n"
        f"📦 *Tovar:* {data.get('name')}\n"
        f"👤 *Mijoz:* {data.get('ism')}\n"
        f"📞 *Telefon:* {data.get('tel')}\n"
        f"💬 *Izoh:* {data.get('izoh') or '—'}\n"
        f"🔗 ID: `{data.get('pid')}`"
    )
    try:
        requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id": chat_id, "text": msg, "parse_mode": "Markdown"},
            timeout=10,
        )
    except Exception as e:
        print(f"Telegram xatosi: {e}")
    return {"ok": True}

@app.get("/img/{pid}")
async def img(pid: str):
    try:
        data = _get(f"{BASE}/entity/product/{pid}/images", ttl=3600)
        imgs = data.get("rows", [])
        if imgs:
            href = imgs[0].get("miniature", {}).get("downloadHref") or imgs[0]["meta"]["href"]
            r = requests.get(href, headers=H, timeout=10)
            return Response(content=r.content, media_type="image/jpeg")
    except:
        pass
    return Response(status_code=404)
