"""
config.py — 所有設定從環境變數讀取（Render 部署用）
本機測試時可建立 .env 檔案
"""
import os

# ── LINE Bot ─────────────────────────────────────────────────
LINE_CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "")
LINE_CHANNEL_SECRET       = os.environ.get("LINE_CHANNEL_SECRET", "")

# ── 辦公室 / 通勤 ─────────────────────────────────────────────
OFFICE_STATION      = os.environ.get("OFFICE_STATION", "士林")
MAX_TRANSIT_STOPS   = int(os.environ.get("MAX_TRANSIT_STOPS", "2"))
MAX_WALK_MINUTES    = int(os.environ.get("MAX_WALK_MINUTES", "15"))

# ── 租屋條件 ─────────────────────────────────────────────────
MIN_PRICE = int(os.environ.get("MIN_PRICE", "12000"))
MAX_PRICE = int(os.environ.get("MAX_PRICE", "35000"))
MIN_PING  = int(os.environ.get("MIN_PING",  "8"))
MAX_PING  = int(os.environ.get("MAX_PING",  "40"))

ROOM_TYPES = ["整層住家", "獨立套房", "分租套房"]

REQUIRED_FEATURES = ["傢俱", "洗衣機", "網路"]
BONUS_FEATURES    = ["冷氣","冰箱","電梯","管理員","廚房","陽台","停車位","寵物友善"]

# ── 費用上限 ──────────────────────────────────────────────────
MAX_UTILITY_EXTRA = int(os.environ.get("MAX_UTILITY_EXTRA", "3000"))

# ── 排程 ─────────────────────────────────────────────────────
SCRAPE_INTERVAL_MINUTES = int(os.environ.get("SCRAPE_INTERVAL_MINUTES", "30"))
NOTIFY_TOP_N            = int(os.environ.get("NOTIFY_TOP_N", "5"))

# ── 591 設定 ──────────────────────────────────────────────────
SITE_591_SECTIONS = {
    "士林區": {"region": 1, "section": 7},
    "北投區": {"region": 1, "section": 8},
    "中山區": {"region": 1, "section": 4},
}
SITE_591_KIND_IDS = [1, 2, 3]   # 整層/獨立套/分租套

# ── 資料路徑 ──────────────────────────────────────────────────
DATA_DIR       = "data"
SEEN_IDS_FILE  = "data/seen_ids.json"
RESULTS_CSV    = "data/results.csv"
LOG_FILE       = "data/scraper.log"

# ── 捷運線 ──────────────────────────────────────────────────
DANSHUI_LINE = [
    "淡水","紅樹林","竹圍","關渡","忠義","復興崗","北投",
    "奇岩","唭哩岸","石牌","明德","芝山","士林","劍潭","圓山",
    "民權西路","雙連","中山","台北車站","台大醫院","中正紀念堂",
    "古亭","東門","大安森林公園","大安","信義安和","台北101/世貿","象山",
]
SONGSHAN_LINE = [
    "新店","新店區公所","七張","小碧潭","景美","萬隆","公館",
    "台電大樓","古亭","中正紀念堂","小南門","西門","北門",
    "中山","松江南京","南京復興","台北小巨蛋","南京三民","松山",
]
ZHONGHE_LINE = [
    "迴龍","丹鳳","輔大","新莊","頭前庄","先嗇宮","三重","菜寮",
    "台北橋","大橋頭","民權西路","中山國小","行天宮","松江南京",
    "忠孝新生","東門","古亭","頂溪","永安市場","景安","南勢角",
]
WENHU_LINE = [
    "動物園","木柵","萬芳社區","萬芳醫院","辛亥","麟光",
    "六張犁","科技大樓","大安","忠孝復興","南京復興","中山國中",
    "松山機場","大直","劍南路","西湖","港墘","文德","內湖",
    "大湖公園","葫洲","東湖","南港軟體園區","南港展覽館",
]
ALL_MRT_LINES = [DANSHUI_LINE, SONGSHAN_LINE, ZHONGHE_LINE, WENHU_LINE]
