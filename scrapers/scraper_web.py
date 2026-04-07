"""scrapers/scraper_web.py — 好房網 + 樂屋網"""
import re, time, requests, sys, os
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from bs4 import BeautifulSoup
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import MIN_PRICE, MAX_PRICE
from utils.helpers import parse_ping, extract_features, parse_utilities, get_transit_stops, logger

UA  = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36", "Accept-Language": "zh-TW,zh;q=0.9"}
SSL = False   # Render 環境缺 CA bundle
KNOWN = ["士林","劍潭","圓山","芝山","明德","石牌","唭哩岸","北投","奇岩","復興崗","忠義"]

def _soup(url, session):
    try:
        r = session.get(url, headers=UA, timeout=20, verify=SSL)
        r.encoding = "utf-8"
        return BeautifulSoup(r.text, "html.parser")
    except Exception as e:
        logger.warning(f"fetch 失敗 {url}: {e}"); return None

def _station(text):
    for s in KNOWN:
        if s in text: return s
    return "士林"

def _base_item(post_id, source, title, price, ping, room_type, address, tags, url):
    nearest = _station(address + title + " ".join(tags))
    full    = f"{title} {address} {' '.join(tags)}"
    return {
        "id": f"{source}_{post_id}", "source": source, "title": title,
        "price": price, "ping": ping, "room_type": room_type,
        "address": address, "nearest_station": nearest,
        "stops_to_office": get_transit_stops(nearest, "士林"),
        "walk_minutes": 10,
        "features": extract_features(full),
        "utilities": parse_utilities(full),
        "url": url,
    }

# ── 好房網 ────────────────────────────────────────────────────
HOUSEFUN_URLS = [
    f"https://rent.housefun.com.tw/search/?regionids=1&sectionids=7&kind=1&minprice={MIN_PRICE}&maxprice={MAX_PRICE}",
    f"https://rent.housefun.com.tw/search/?regionids=1&sectionids=7&kind=2&minprice={MIN_PRICE}&maxprice={MAX_PRICE}",
    f"https://rent.housefun.com.tw/search/?regionids=1&sectionids=8&kind=2&minprice={MIN_PRICE}&maxprice={MAX_PRICE}",
    f"https://rent.housefun.com.tw/search/?regionids=1&sectionids=4&kind=2&minprice={MIN_PRICE}&maxprice={MAX_PRICE}",
]

def _parse_hf(card):
    try:
        a     = card.select_one("a[href*='rent']") or card.select_one("a")
        url   = (a["href"] if a and a.get("href","").startswith("http")
                 else f"https://rent.housefun.com.tw{a['href']}" if a else "")
        pid   = re.search(r'/(\d+)', url).group(1) if re.search(r'/(\d+)', url) else url[-8:]
        title = (card.select_one(".item-title,.house-title,h3,.title") or card).get_text(strip=True)[:40]
        pt    = (card.select_one(".price,.item-price,[class*='price']") or card).get_text(strip=True)
        pm    = re.search(r'(\d[\d,]+)', pt.replace(",",""))
        price = int(pm.group(1).replace(",","")) if pm else 0
        at    = (card.select_one(".area,.ping,[class*='area']") or card).get_text(strip=True)
        ping  = parse_ping(at)
        addr  = (card.select_one(".address,.addr,[class*='address']") or card).get_text(strip=True)
        rtype = (card.select_one(".house-type,.kind,[class*='type']") or card).get_text(strip=True) or "套房"
        tags  = [t.get_text(strip=True) for t in card.select(".tag,.label,.badge")]
        return _base_item(pid,"好房網",title,price,ping,rtype,addr,tags,url)
    except: return None

def scrape_housefun():
    session, results, seen = requests.Session(), [], set()
    for url in HOUSEFUN_URLS:
        soup = _soup(url, session)
        if not soup: continue
        cards = (soup.select(".house-list-item") or soup.select(".list-item") or
                 soup.select("article") or soup.select("li.item"))
        for c in cards:
            item = _parse_hf(c)
            if not item or item["id"] in seen: continue
            seen.add(item["id"])
            if MIN_PRICE <= item["price"] <= MAX_PRICE and item["stops_to_office"] <= 3:
                results.append(item)
        time.sleep(2)
    logger.info(f"好房網: {len(results)} 筆")
    return results

# ── 樂屋網 ────────────────────────────────────────────────────
RAKUYA_URLS = [
    f"https://www.rakuya.com.tw/rent/rent_list/?city=1&dist=7&type=1&min_price={MIN_PRICE}&max_price={MAX_PRICE}",
    f"https://www.rakuya.com.tw/rent/rent_list/?city=1&dist=7&type=2&min_price={MIN_PRICE}&max_price={MAX_PRICE}",
    f"https://www.rakuya.com.tw/rent/rent_list/?city=1&dist=8&type=2&min_price={MIN_PRICE}&max_price={MAX_PRICE}",
    f"https://www.rakuya.com.tw/rent/rent_list/?city=1&dist=4&type=2&min_price={MIN_PRICE}&max_price={MAX_PRICE}",
]

def _parse_rk(card):
    try:
        a    = card.select_one("a[href*='rent_detail'],a[href*='/rent/']")
        url  = (a["href"] if a and a.get("href","").startswith("http")
                else f"https://www.rakuya.com.tw{a['href']}" if a else "")
        pid  = re.search(r'(\d+)', url).group(1) if re.search(r'(\d+)', url) else url[-8:]
        title= (card.select_one("h3,h2,.title,.house-name") or card).get_text(strip=True)[:40]
        pt   = (card.select_one(".price,[class*='price'],.rent-price") or card).get_text(strip=True)
        pm   = re.search(r'(\d[\d,]+)', pt.replace(",",""))
        price= int(pm.group(1).replace(",","")) if pm else 0
        at   = (card.select_one(".area,.size,[class*='area']") or card).get_text(strip=True)
        ping = parse_ping(at)
        addr = (card.select_one(".address,.location,.addr") or card).get_text(strip=True)
        rtype= (card.select_one(".type,.room-type,.kind") or card).get_text(strip=True) or "套房"
        tags = [t.get_text(strip=True) for t in card.select(".tag,.label,.facility")]
        return _base_item(pid,"樂屋網",title,price,ping,rtype,addr,tags,url)
    except: return None

def scrape_rakuya():
    session, results, seen = requests.Session(), [], set()
    for url in RAKUYA_URLS:
        soup = _soup(url, session)
        if not soup: continue
        cards = (soup.select(".house-list-item,.rent-item,.list-item") or
                 soup.select("li.item") or soup.select("article"))
        for c in cards:
            item = _parse_rk(c)
            if not item or item["id"] in seen: continue
            seen.add(item["id"])
            if MIN_PRICE <= item["price"] <= MAX_PRICE and item["stops_to_office"] <= 3:
                results.append(item)
        time.sleep(2)
    logger.info(f"樂屋網: {len(results)} 筆")
    return results
