"""scrapers/runner.py — 整合所有爬蟲並評分"""
import csv, os
from datetime import datetime
from utils.helpers import score_listing, load_seen_ids, save_seen_ids, logger
from config import RESULTS_CSV, DATA_DIR, NOTIFY_TOP_N

os.makedirs(DATA_DIR, exist_ok=True)

def run_all_scrapers() -> list:
    all_items = []
    try:
        from scrapers.scraper_591 import scrape_591
        all_items += scrape_591()
    except Exception as e:
        logger.error(f"591 失敗: {e}")
    try:
        from scrapers.scraper_web import scrape_housefun, scrape_rakuya
        all_items += scrape_housefun()
        all_items += scrape_rakuya()
    except Exception as e:
        logger.error(f"好房/樂屋 失敗: {e}")

    # 去重
    seen, unique = set(), []
    for item in all_items:
        if item["id"] not in seen:
            seen.add(item["id"]); unique.append(item)

    logger.info(f"去重後共 {len(unique)} 筆")
    return unique

def score_and_rank(listings: list) -> tuple[list, list, int]:
    """
    回傳 (qualified_sorted, all_scored, new_count)
    """
    scored = [score_listing(item) for item in listings]
    qualified = sorted(
        [s for s in scored if not s.get("disqualified")],
        key=lambda x: x["score"], reverse=True
    )
    seen_ids = load_seen_ids()
    new_ids  = {item["id"] for item in qualified if item["id"] not in seen_ids}
    seen_ids.update({item["id"] for item in scored})
    save_seen_ids(seen_ids)
    _save_csv(scored)
    return qualified, scored, len(new_ids), new_ids

def _save_csv(listings):
    fields = ["id","source","title","price","total_monthly","ping",
              "room_type","address","nearest_station","stops_to_office",
              "walk_minutes","score","pros_summary","cons_summary","url","scraped_at"]
    exists = os.path.exists(RESULTS_CSV)
    now    = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(RESULTS_CSV, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if not exists: w.writeheader()
        for item in listings:
            row = {k: item.get(k,"") for k in fields}
            row["pros_summary"] = " | ".join(item.get("pros",[])[:3])
            row["cons_summary"] = " | ".join(item.get("cons",[])[:2])
            row["scraped_at"]   = now
            w.writerow(row)
