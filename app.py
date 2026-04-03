"""
app.py — Flask + LINE Bot Webhook + APScheduler
Render 部署入口
"""

import os, threading, time
from datetime import datetime
from flask import Flask, request, abort

from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    Configuration, ApiClient, MessagingApi,
    ReplyMessageRequest, PushMessageRequest,
    TextMessage, FlexMessage, FlexContainer,
)
from linebot.v3.webhooks import (
    MessageEvent, TextMessageContent, FollowEvent,
)

from apscheduler.schedulers.background import BackgroundScheduler
import pytz

from config import (
    LINE_CHANNEL_ACCESS_TOKEN, LINE_CHANNEL_SECRET,
    SCRAPE_INTERVAL_MINUTES, NOTIFY_TOP_N, OFFICE_STATION,
    MIN_PRICE, MAX_PRICE,
)
from utils.helpers import fmt_listing, fmt_header, split_msg, logger
from scrapers.runner import run_all_scrapers, score_and_rank

# ── Flask / LINE SDK 初始化 ───────────────────────────────────
app = Flask(__name__)

configuration = Configuration(access_token=LINE_CHANNEL_ACCESS_TOKEN)
handler       = WebhookHandler(LINE_CHANNEL_SECRET)

# 儲存訂閱者 user_id（記憶體，重啟會清空；可改接 DB）
subscribers: set[str] = set()
_scrape_lock = threading.Lock()
_last_result: dict = {"qualified": [], "at": None}   # 快取上次結果

# ── 工具函式 ─────────────────────────────────────────────────

def push_to_all(messages: list[str]):
    """推播給所有訂閱者"""
    if not subscribers:
        logger.info("尚無訂閱者，跳過推播")
        return
    with ApiClient(configuration) as api_client:
        api = MessagingApi(api_client)
        for uid in list(subscribers):
            for msg in messages:
                try:
                    api.push_message(PushMessageRequest(
                        to=uid,
                        messages=[TextMessage(text=msg)]
                    ))
                    time.sleep(0.2)
                except Exception as e:
                    logger.error(f"推播失敗 {uid}: {e}")

def reply(reply_token: str, text: str):
    """回覆單一訊息"""
    with ApiClient(configuration) as api_client:
        api = MessagingApi(api_client)
        # LINE reply 單則限 5000 字，自動分段
        parts = split_msg(text, 4900)
        # 只能一次 reply，超過改用 push（reply token 一次性）
        try:
            api.reply_message(ReplyMessageRequest(
                reply_token=reply_token,
                messages=[TextMessage(text=parts[0])]
            ))
        except Exception as e:
            logger.error(f"reply 失敗: {e}")

def reply_multi(reply_token: str, uid: str, texts: list[str]):
    """第一則用 reply，後續用 push"""
    with ApiClient(configuration) as api_client:
        api = MessagingApi(api_client)
        try:
            api.reply_message(ReplyMessageRequest(
                reply_token=reply_token,
                messages=[TextMessage(text=texts[0])]
            ))
        except Exception as e:
            logger.error(f"reply 失敗: {e}")
        for t in texts[1:]:
            try:
                api.push_message(PushMessageRequest(
                    to=uid, messages=[TextMessage(text=t)]
                ))
                time.sleep(0.3)
            except Exception as e:
                logger.error(f"push 失敗: {e}")

# ── 核心：爬取 + 格式化 ──────────────────────────────────────

def do_scrape_and_format(top_n: int = NOTIFY_TOP_N) -> list[str]:
    """執行爬蟲並回傳格式化訊息列表"""
    with _scrape_lock:
        listings = run_all_scrapers()
        if not listings:
            return ["⚠️ 本次未爬到任何房源，可能遇到反爬蟲。請稍後再試。"]

        qualified, _, new_count, new_ids = score_and_rank(listings)
        _last_result["qualified"] = qualified
        _last_result["at"]        = datetime.now()

        if not qualified:
            return [
                f"🏘️ 租屋雷達｜{datetime.now().strftime('%m/%d %H:%M')}\n"
                f"共爬到 {len(listings)} 筆，但全部缺少必要條件（附傢俱/洗衣機/網路）"
            ]

        header = fmt_header(new_count, len(qualified))
        blocks = [header]
        for i, item in enumerate(qualified[:top_n], 1):
            blocks.append(fmt_listing(item, i, item["id"] in new_ids))

        # 合併成分段訊息（每段 < 4900 字）
        combined = "\n".join(blocks)
        return split_msg(combined, 4900)

# ── 排程任務 ─────────────────────────────────────────────────

def scheduled_job():
    logger.info("⏰ 定時爬取開始")
    msgs = do_scrape_and_format()
    push_to_all(msgs)
    logger.info("⏰ 定時爬取完成")

# ── LINE Webhook ─────────────────────────────────────────────

@app.route("/webhook", methods=["POST"])
def webhook():
    signature = request.headers.get("X-Line-Signature", "")
    body = request.get_data(as_text=True)
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    return "OK"

@handler.add(FollowEvent)
def on_follow(event):
    uid = event.source.user_id
    subscribers.add(uid)
    logger.info(f"新訂閱者: {uid}")
    reply(event.reply_token,
          f"👋 你好！租屋雷達已啟動\n\n"
          f"🎯 搜尋條件\n"
          f"  辦公室：{OFFICE_STATION}站\n"
          f"  通勤：2站內\n"
          f"  預算：{MIN_PRICE:,}–{MAX_PRICE:,}元\n"
          f"  必要：附傢俱、洗衣機、網路\n\n"
          f"📋 指令列表\n"
          f"  搜尋 ／ 找房　→ 立即爬取\n"
          f"  上次結果　　　→ 顯示快取\n"
          f"  訂閱　　　　　→ 開啟定時推播\n"
          f"  取消訂閱　　　→ 停止推播\n"
          f"  條件　　　　　→ 查看搜尋條件\n"
          f"  說明 ／ help　→ 顯示此說明\n\n"
          f"⏰ 每 {SCRAPE_INTERVAL_MINUTES} 分鐘自動推播一次（需訂閱）")

@handler.add(MessageEvent, message=TextMessageContent)
def on_message(event):
    uid  = event.source.user_id
    text = event.message.text.strip()
    rt   = event.reply_token

    # ── 搜尋 ────────────────────────────────────────────────
    if text in ["搜尋", "找房", "search", "Search", "開始搜尋"]:
        reply(rt, "🔍 開始搜尋中，請稍等約 1–2 分鐘...")
        def _bg():
            msgs = do_scrape_and_format()
            with ApiClient(configuration) as api_client:
                api = MessagingApi(api_client)
                for msg in msgs:
                    try:
                        api.push_message(PushMessageRequest(
                            to=uid, messages=[TextMessage(text=msg)]
                        ))
                        time.sleep(0.3)
                    except Exception as e:
                        logger.error(f"搜尋 push 失敗: {e}")
        threading.Thread(target=_bg, daemon=True).start()

    # ── 上次結果 ─────────────────────────────────────────────
    elif text in ["上次結果", "結果", "顯示結果", "last"]:
        qualified = _last_result.get("qualified", [])
        at        = _last_result.get("at")
        if not qualified:
            reply(rt, "⚠️ 尚無快取結果，請先輸入「搜尋」")
            return
        time_str = at.strftime("%m/%d %H:%M") if at else "?"
        header   = f"📋 上次結果（{time_str}）"
        blocks   = [header]
        for i, item in enumerate(qualified[:NOTIFY_TOP_N], 1):
            blocks.append(fmt_listing(item, i))
        msgs = split_msg("\n".join(blocks), 4900)
        reply_multi(rt, uid, msgs)

    # ── 訂閱 ─────────────────────────────────────────────────
    elif text in ["訂閱", "subscribe", "開啟推播"]:
        subscribers.add(uid)
        reply(rt, f"✅ 已訂閱！每 {SCRAPE_INTERVAL_MINUTES} 分鐘自動推播最新房源。\n輸入「取消訂閱」可停止。")

    # ── 取消訂閱 ─────────────────────────────────────────────
    elif text in ["取消訂閱", "unsubscribe", "停止推播", "取消"]:
        subscribers.discard(uid)
        reply(rt, "🔕 已取消訂閱，不再自動推播。\n需要時輸入「搜尋」可手動查詢。")

    # ── 條件 ─────────────────────────────────────────────────
    elif text in ["條件", "設定", "搜尋條件"]:
        reply(rt,
              f"🎯 目前搜尋條件\n"
              f"{'─'*20}\n"
              f"辦公室站：{OFFICE_STATION}\n"
              f"通勤上限：捷運 {2} 站內\n"
              f"步行上限：15 分鐘\n"
              f"月租範圍：{MIN_PRICE:,}–{MAX_PRICE:,} 元\n"
              f"坪數範圍：8–40 坪\n"
              f"必要條件：附傢俱、洗衣機、網路\n"
              f"涵蓋區域：士林/劍潭/芝山/圓山/明德\n"
              f"爬取來源：591、好房網、樂屋網\n"
              f"推播頻率：每 {SCRAPE_INTERVAL_MINUTES} 分鐘")

    # ── 說明 ─────────────────────────────────────────────────
    elif text in ["說明", "help", "Help", "指令", "選單", "?"]:
        reply(rt,
              f"🏘️ 租屋雷達 指令說明\n"
              f"{'─'*20}\n"
              f"搜尋 ／ 找房　→ 立即搜尋（約1-2分鐘）\n"
              f"上次結果　　　→ 顯示上次搜尋結果\n"
              f"訂閱　　　　　→ 每{SCRAPE_INTERVAL_MINUTES}分鐘自動推播\n"
              f"取消訂閱　　　→ 停止自動推播\n"
              f"條件　　　　　→ 查看搜尋條件\n"
              f"說明 ／ help　→ 顯示此說明\n\n"
              f"💡 評分說明\n"
              f"  通勤距離 30分 + 月費 25分\n"
              f"  坪數 15分 + 步行 10分 + 機能 20分\n"
              f"  未達必要條件（傢俱/洗衣機/網路）直接淘汰")

    # ── 其他 ─────────────────────────────────────────────────
    else:
        reply(rt, "不認識這個指令 😅\n輸入「說明」查看所有指令")

# ── Health Check ─────────────────────────────────────────────

@app.route("/", methods=["GET"])
def health():
    sub_count  = len(subscribers)
    last_at    = _last_result["at"].strftime("%m/%d %H:%M") if _last_result["at"] else "尚未執行"
    last_count = len(_last_result["qualified"])
    return (
        f"🏘️ 租屋雷達 正常運行中\n"
        f"訂閱人數：{sub_count}\n"
        f"上次爬取：{last_at}（{last_count} 筆符合）\n"
        f"排程間隔：{SCRAPE_INTERVAL_MINUTES} 分鐘"
    ), 200

@app.route("/ping", methods=["GET"])
def ping():
    return "pong", 200

# ── 啟動 ─────────────────────────────────────────────────────

def start_scheduler():
    tz = pytz.timezone("Asia/Taipei")
    scheduler = BackgroundScheduler(timezone=tz)
    scheduler.add_job(
        scheduled_job,
        "interval",
        minutes=SCRAPE_INTERVAL_MINUTES,
        id="scrape_job",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(f"⏰ APScheduler 啟動，每 {SCRAPE_INTERVAL_MINUTES} 分鐘執行")

if __name__ == "__main__":
    start_scheduler()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
