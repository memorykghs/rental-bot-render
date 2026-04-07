"""scrapers/scraper_591.py"""
import re, time, requests, sys, os
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import MIN_PRICE, MAX_PRICE, SITE_591_SECTIONS, SITE_591_KIND_IDS
from utils.helpers import parse_ping, extract_features, parse_utilities, get_transit_stops, logger

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Referer":    "https://rent.591.com.tw/",
    "Origin":     "https://rent.591.com.tw",
    "Accept":     "application/json, text/plain, */*",
}
SSL = False   # Render 環境缺 CA bundle，統一關閉驗證

def _csrf(session):
    try:
        r = session.get("https://rent.591.com.tw/", headers=HEADERS, timeout=15, verify=SSL)
        return r.cookies.get("csrf_token", "")
    except Exception as e:
        logger.warning(f"591 csrf 失敗: {e}"); return ""

def _fetch(session, region, section, kind, csrf):
    url = "https://rent.591.com.tw/home/search/rsList"
    params = dict(is_format_data=1, is_new_list=1, type=1,
                  region=region, section=section, kind=kind,
                  rentprice=f"{MIN_PRICE},{MAX_PRICE}",
                  firstRow=0, totalRows=50)
    headers = {**HEADERS, "X-CSRF-TOKEN": csrf}
    try:
        r = session.get(url, params=params, headers=headers, timeout=20, verify=SSL)
        d = r.json()
        if d.get("status") != 1: return []
        return d.get("data", {}).get("data", [])
    except Exception as e:
        logger.warning(f"591 fetch 失敗: {e}"); return []

def _detail(session, post_id):
    try:
        r = session.get(f"https://rent.591.com.tw/home/house/detail/id/{post_id}.json",
                        headers=HEADERS, timeout=15, verify=SSL)
        return r.json().get("data", {})
    except: return {}

KNOWN_STATIONS = ["淡水","紅樹林","竹圍","關渡","忠義","復興崗","北投",
                  "奇岩","唭哩岸","石牌","明德","芝山","士林","劍潭","圓山",
                  "民權西路","雙連","中山","台北車站"]

def _parse(item, detail):
    post_id   = str(item.get("post_id",""))
    title     = item.get("title","")
    price_str = item.get("price","0").replace(",","").replace("元","")
    price     = int(price_str) if price_str.isdigit() else 0
    kind_map  = {1:"整層住家",2:"獨立套房",3:"分租套房",4:"雅房"}
    room_type = kind_map.get(int(item.get("kind",0)),"其他")
    address   = item.get("address","")
    mrt_raw   = item.get("mrt","")
    area_str  = str(item.get("area",""))
    ping      = parse_ping(area_str + "坪") or parse_ping(area_str)

    desc_parts = [title, address, mrt_raw]
    if detail:
        desc_parts += [detail.get("mobile_info",""), detail.get("house_condition","")]
        desc_parts += [t.get("name","") for t in detail.get("tags",[])]
    full = " ".join(filter(None, desc_parts))

    features  = extract_features(full)
    utilities = parse_utilities(full)

    nearest = "士林"
    for s in KNOWN_STATIONS:
        if s in (mrt_raw + address + title):
            nearest = s; break

    stops = get_transit_stops(nearest, "士林")

    walk = 10
    if detail:
        m = re.search(r'步行.*?(\d+)分', detail.get("traffic",""))
        if m: walk = int(m.group(1))

    return {
        "id": f"591_{post_id}", "source": "591", "title": title,
        "price": price, "ping": ping, "room_type": room_type,
        "address": address, "nearest_station": nearest,
        "stops_to_office": stops, "walk_minutes": walk,
        "features": features, "utilities": utilities,
        "url": f"https://rent.591.com.tw/rent-detail-{post_id}.html",
    }

def scrape_591():
    session = requests.Session()
    csrf    = _csrf(session); time.sleep(1)
    results, seen = [], set()

    for name, info in SITE_591_SECTIONS.items():
        for kind in SITE_591_KIND_IDS:
            items = _fetch(session, info["region"], info["section"], kind, csrf)
            for item in items:
                pid = str(item.get("post_id",""))
                if pid in seen: continue
                seen.add(pid)
                detail = _detail(session, pid); time.sleep(0.8)
                p = _parse(item, detail)
                if MIN_PRICE <= p["price"] <= MAX_PRICE and p["stops_to_office"] <= 3:
                    results.append(p)
            time.sleep(1.5)
        time.sleep(2)

    logger.info(f"591: {len(results)} 筆")
    return results
