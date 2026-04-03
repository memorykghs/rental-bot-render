"""utils/helpers.py — 評分、捷運距離、工具函式"""

import re, os, json, logging
from datetime import datetime
from config import (
    REQUIRED_FEATURES, BONUS_FEATURES, MAX_UTILITY_EXTRA,
    MAX_TRANSIT_STOPS, ALL_MRT_LINES, OFFICE_STATION,
    SEEN_IDS_FILE, LOG_FILE, DATA_DIR,
)

os.makedirs(DATA_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ── 捷運距離 ─────────────────────────────────────────────────

def get_transit_stops(a: str, b: str) -> int:
    if a == b:
        return 0
    best = 999
    for line in ALL_MRT_LINES:
        if a in line and b in line:
            best = min(best, abs(line.index(a) - line.index(b)))
    if best == 999:
        hubs = ["古亭","中正紀念堂","民權西路","松江南京","南京復興","東門","中山"]
        for hub in hubs:
            d1 = get_transit_stops(a, hub)
            d2 = get_transit_stops(hub, b)
            if d1 < 999 and d2 < 999:
                best = min(best, d1 + d2)
    return best

def is_within_range(station: str) -> bool:
    return get_transit_stops(station, OFFICE_STATION) <= MAX_TRANSIT_STOPS

# ── 文字解析 ─────────────────────────────────────────────────

def parse_price_range(text: str):
    text = text.replace(",", "")
    m = re.search(r'(\d{4,6})\s*[-~～]\s*(\d{4,6})', text)
    if m: return int(m.group(1)), int(m.group(2))
    m = re.search(r'(\d{4,6})', text)
    if m: p = int(m.group(1)); return p, p
    return None, None

def parse_ping(text: str):
    m = re.search(r'(\d+\.?\d*)\s*坪', text)
    return float(m.group(1)) if m else None

def extract_features(text: str) -> dict:
    kw_map = {
        "傢俱":   ["附傢俱","家具","傢俱","全傢俱","傢俬"],
        "洗衣機": ["洗衣機","洗衣"],
        "網路":   ["網路","寬頻","wifi","wi-fi","光纖","網際網路"],
        "冷氣":   ["冷氣","空調"],
        "冰箱":   ["冰箱","電冰箱"],
        "電梯":   ["電梯"],
        "管理員": ["管理員","管理室"],
        "廚房":   ["廚房","開伙","可開伙"],
        "陽台":   ["陽台","露台"],
        "停車位": ["停車位","車位","機車位"],
        "寵物友善":["寵物","可養寵物"],
        "對講機": ["對講機"],
    }
    t = text.lower()
    return {feat: any(k in t for k in kws) for feat, kws in kw_map.items()}

def parse_utilities(text: str) -> dict:
    info = {"electricity": None, "water": None, "management": None,
            "extra_estimate": 0, "notes": []}
    if re.search(r'台電|依台電|照台電', text):
        info["electricity"] = "台電計費"
        info["extra_estimate"] += 600
        info["notes"].append("電費依台電")
    elif m := re.search(r'電費\s*(\d+)\s*元?/度', text):
        per = int(m.group(1)); est = per * 150
        info["electricity"] = f"{per}元/度"
        info["extra_estimate"] += est
        info["notes"].append(f"電費{per}元/度（估{est}元/月）")
    elif re.search(r'電費含|含電|電費包', text):
        info["electricity"] = "含包"
        info["notes"].append("電費含包")
    elif m := re.search(r'電費\s*(\d+)\s*元?', text):
        v = int(m.group(1))
        info["electricity"] = f"固定{v}元"
        info["extra_estimate"] += v
        info["notes"].append(f"電費固定{v}元")
    else:
        info["extra_estimate"] += 600

    if re.search(r'水費含|含水', text):
        info["water"] = "含包"
        info["notes"].append("水費含包")
    elif m := re.search(r'水費\s*(\d+)\s*元?', text):
        v = int(m.group(1))
        info["extra_estimate"] += v
        info["notes"].append(f"水費{v}元")
    else:
        info["extra_estimate"] += 200

    if re.search(r'管理費含|含管理費', text):
        info["management"] = "含包"
        info["notes"].append("管理費含包")
    elif m := re.search(r'管理費\s*(\d+)\s*元?', text):
        v = int(m.group(1))
        info["extra_estimate"] += v
        info["notes"].append(f"管理費{v}元")

    return info

# ── 評分 ─────────────────────────────────────────────────────

def score_listing(listing: dict) -> dict:
    score = 0
    pros, cons = [], []
    price        = listing.get("price", 0)
    ping         = listing.get("ping", 0) or 0
    features     = listing.get("features", {})
    utilities    = listing.get("utilities", {})
    station      = listing.get("nearest_station", "")
    walk         = listing.get("walk_minutes", 99)
    stops        = listing.get("stops_to_office", 99)
    extra        = utilities.get("extra_estimate", 0)
    total        = price + extra

    # 必要條件
    missing = [f for f in REQUIRED_FEATURES if not features.get(f)]
    if missing:
        cons.append(f"缺少：{'、'.join(missing)}")
        listing.update({"disqualified": True, "score": 0,
                        "pros": pros, "cons": cons, "total_monthly": total})
        return listing

    listing["disqualified"] = False

    # 通勤（30分）
    if   stops == 0: score += 30; pros.append(f"就在{OFFICE_STATION}站")
    elif stops == 1: score += 25; pros.append(f"距{OFFICE_STATION}站1站（{station}）")
    elif stops == 2: score += 18; pros.append(f"距{OFFICE_STATION}站2站（{station}）")
    else:            cons.append(f"距{OFFICE_STATION}站{stops}站（偏遠）")

    # 步行（10分）
    if   walk <= 5:  score += 10; pros.append(f"步行{walk}分到捷運")
    elif walk <= 10: score += 7;  pros.append(f"步行{walk}分到捷運")
    elif walk <= 15: score += 4
    else:            cons.append(f"步行{walk}分到捷運（偏遠）")

    # 月付（25分）
    if   total <= 15000: score += 25; pros.append(f"月付約{total:,}元（超值）")
    elif total <= 20000: score += 20; pros.append(f"月付約{total:,}元（合理）")
    elif total <= 25000: score += 14
    elif total <= 30000: score += 8
    else:                score += 3;  cons.append(f"月付約{total:,}元（偏貴）")

    if extra == 0: pros.append("水電管理費全含")
    elif extra > MAX_UTILITY_EXTRA: cons.append(f"額外費用估{extra:,}元/月")

    # 坪數（15分）
    if   ping >= 15: score += 15; pros.append(f"{ping}坪（寬敞）")
    elif ping >= 10: score += 10; pros.append(f"{ping}坪")
    elif ping >= 8:  score += 6
    elif ping:       cons.append(f"{ping}坪（偏小）")

    # 加分機能（20分）
    got = [f for f in BONUS_FEATURES if features.get(f)]
    score += min(len(got) * 3, 20)
    pros.extend(got)

    # 必要條件標記（顯示用）
    for f in REQUIRED_FEATURES:
        if features.get(f): pros.append(f)

    for note in utilities.get("notes", []):
        if "含包" in note: pros.append(note)

    listing.update({"score": min(score, 100), "pros": pros,
                    "cons": cons, "total_monthly": total})
    return listing

# ── Seen IDs ─────────────────────────────────────────────────

def load_seen_ids() -> set:
    if os.path.exists(SEEN_IDS_FILE):
        with open(SEEN_IDS_FILE, encoding="utf-8") as f:
            return set(json.load(f))
    return set()

def save_seen_ids(seen: set):
    with open(SEEN_IDS_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen), f, ensure_ascii=False)

# ── LINE 訊息格式 ─────────────────────────────────────────────

def fmt_listing(listing: dict, rank: int, is_new: bool = False) -> str:
    new_tag   = "🆕" if is_new else ""
    title     = listing.get("title", "")[:28]
    price     = listing.get("price", 0)
    total     = listing.get("total_monthly", price)
    ping      = listing.get("ping", "?")
    score     = listing.get("score", 0)
    url       = listing.get("url", "")
    source    = listing.get("source", "")
    station   = listing.get("nearest_station", "?")
    stops     = listing.get("stops_to_office", "?")
    walk      = listing.get("walk_minutes", "?")
    rtype     = listing.get("room_type", "")
    pros      = listing.get("pros", [])[:4]
    cons      = listing.get("cons", [])[:2]

    lines = [
        f"{'─'*28}",
        f"{new_tag}🏆 第{rank}名｜{score}分",
        f"🏠 {title}",
        f"📍 {source}｜{rtype}",
        f"💰 {price:,}元" + (f"（含雜費約{total:,}元）" if total != price else ""),
        f"📐 {ping}坪　🚇 {station}→{OFFICE_STATION} {stops}站 步行{walk}分",
    ]
    if pros:
        lines.append("✨ " + "、".join(str(p) for p in pros[:3]))
    if cons:
        lines.append("⚠️ " + "、".join(str(c) for c in cons[:2]))
    lines.append(f"🔗 {url}")
    return "\n".join(lines)


def fmt_header(new_n: int, total_n: int) -> str:
    now = datetime.now().strftime("%m/%d %H:%M")
    return (
        f"🏘️ 租屋雷達｜{now}\n"
        f"📊 符合條件 {total_n} 筆｜新物件 {new_n} 筆\n"
        f"🎯 {OFFICE_STATION}站2站內｜{12000}–{35000}元｜附傢俱+洗衣機+網路"
    )

def split_msg(text: str, limit: int = 4900) -> list[str]:
    """LINE push message 上限 5000 字元，保守切割"""
    if len(text) <= limit:
        return [text]
    parts, buf = [], ""
    for line in text.split("\n"):
        if len(buf) + len(line) + 1 > limit:
            parts.append(buf); buf = ""
        buf += line + "\n"
    if buf: parts.append(buf)
    return parts
