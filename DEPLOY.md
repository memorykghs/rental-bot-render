# 🚀 租屋雷達 — Render + LINE Bot 部署完整教學

---

## Step 1：建立 LINE Bot Channel

1. 前往 https://developers.line.biz/console/
2. 登入後點「Create a new provider」→ 輸入名稱（如：租屋機器人）
3. 點「Create a new channel」→ 選「**Messaging API**」
4. 填寫資料：
   - Channel name：租屋雷達
   - Channel description：自動搜尋台北租屋
   - Category / Subcategory：任意
5. 建立完成後進入 channel 頁面

### 取得 Token & Secret

**Channel Secret**：
- 「Basic settings」頁籤 → 找到「Channel secret」→ 複製

**Channel Access Token**：
- 「Messaging API」頁籤 → 拉到最下面
- 點「Issue」產生 Long-lived channel access token → 複製

### 關閉自動回覆
- 「Messaging API」→「LINE Official Account features」
- 點「Edit」旁的連結進入 OA Manager
- 關閉「自動回應訊息」、「加入好友的歡迎訊息」（可選）

---

## Step 2：上傳程式碼到 GitHub

```bash
cd rental-bot-render

git init
git add .
git commit -m "init: 租屋雷達"

# 到 github.com 建立新 repo（建議 Private）
git remote add origin https://github.com/你的帳號/rental-bot.git
git push -u origin main
```

---

## Step 3：部署到 Render

1. 前往 https://render.com → 登入（可用 GitHub 帳號）
2. 點「**New +**」→「**Web Service**」
3. 連結 GitHub → 選剛剛的 repo
4. 設定：
   - **Name**：rental-bot（隨意）
   - **Region**：Singapore（最近台灣）
   - **Branch**：main
   - **Runtime**：Python 3
   - **Build Command**：`pip install -r requirements.txt`
   - **Start Command**：`gunicorn wsgi:application --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT`
   - **Instance Type**：Free（免費方案）

5. 點「**Advanced**」→「**Add Environment Variable**」，依序加入：

| Key | Value |
|-----|-------|
| `LINE_CHANNEL_ACCESS_TOKEN` | 你的 token |
| `LINE_CHANNEL_SECRET` | 你的 secret |
| `OFFICE_STATION` | 士林 |
| `MAX_TRANSIT_STOPS` | 2 |
| `MIN_PRICE` | 12000 |
| `MAX_PRICE` | 35000 |
| `SCRAPE_INTERVAL_MINUTES` | 30 |
| `NOTIFY_TOP_N` | 5 |
| `PYTHONUNBUFFERED` | 1 |

6. 點「**Create Web Service**」→ 等待部署完成（約 2–5 分鐘）
7. 部署完成後取得 URL，格式如：`https://rental-bot-xxxx.onrender.com`

---

## Step 4：設定 LINE Webhook

1. 回到 LINE Developers Console → 你的 channel
2. 「Messaging API」頁籤 → 找到「Webhook URL」
3. 填入：`https://rental-bot-xxxx.onrender.com/webhook`
4. 點「**Verify**」→ 應顯示「Success」
5. 開啟「**Use webhook**」（切換為啟用）

---

## Step 5：加 Bot 為好友並測試

1. 「Messaging API」頁籤 → 掃描 QR Code 加好友
2. 傳送以下指令測試：

| 指令 | 預期結果 |
|------|---------|
| `說明` | 顯示指令列表 |
| `條件` | 顯示搜尋條件 |
| `訂閱` | 開啟定時推播 |
| `搜尋` | 開始爬取（等1-2分鐘） |
| `上次結果` | 顯示快取結果 |
| `取消訂閱` | 停止推播 |

---

## ⚠️ Render 免費方案注意事項

### Sleep 問題
Render 免費 Web Service 在 **15 分鐘無請求後會進入睡眠**，導致：
- APScheduler 的定時任務會停止
- 下次有請求時需 ~30 秒冷啟動

### 解決方案：Keep-Alive Ping

使用外部服務每 10 分鐘 ping 一次你的服務：

**方案 A：UptimeRobot（免費）**
1. 前往 https://uptimerobot.com → 免費註冊
2. 「Add New Monitor」→ HTTP(s)
3. URL：`https://rental-bot-xxxx.onrender.com/ping`
4. Monitoring Interval：每 5 分鐘
5. 這樣服務就不會睡著，APScheduler 可正常運作

**方案 B：升級 Render（$7/月）**
- 選 Starter 方案，服務永不睡眠

---

## 🔧 修改搜尋條件

直接在 Render Dashboard → Environment Variables 修改，不需重新部署：

| 變數 | 說明 | 預設 |
|------|------|------|
| `MIN_PRICE` | 最低月租 | 12000 |
| `MAX_PRICE` | 最高月租 | 35000 |
| `SCRAPE_INTERVAL_MINUTES` | 推播間隔（分鐘） | 30 |
| `NOTIFY_TOP_N` | 每次推播幾筆 | 5 |
| `MAX_TRANSIT_STOPS` | 捷運站數上限 | 2 |

修改後需點「**Manual Deploy**」重新啟動。

---

## 📱 LINE Bot 互動示範

```
你：搜尋
Bot：🔍 開始搜尋中，請稍等約 1–2 分鐘...

（1-2分鐘後）
Bot：🏘️ 租屋雷達｜04/01 10:30
     📊 符合條件 8 筆｜新物件 3 筆
     🎯 士林站2站內｜12000–35000元｜附傢俱+洗衣機+網路
     ────────────────────────────
     🆕🏆 第1名｜87分
     🏠 士林捷運站旁精緻套房 全新裝潢
     📍 591｜獨立套房
     💰 16,000元（含雜費約16,500元）
     📐 12坪　🚇 士林→士林 0站 步行5分
     ✨ 就在士林站、月付合理、冷氣、電梯
     🔗 https://rent.591.com.tw/...
     ...
```

---

## 🗂️ 目錄結構

```
rental-bot-render/
├── app.py              # Flask + LINE Bot + APScheduler
├── wsgi.py             # Gunicorn 入口
├── config.py           # 設定（從環境變數讀取）
├── Procfile            # Render 啟動指令
├── render.yaml         # Render 設定檔
├── requirements.txt
├── .gitignore
├── utils/
│   └── helpers.py      # 評分、格式化、工具
├── scrapers/
│   ├── runner.py       # 整合爬蟲
│   ├── scraper_591.py  # 591 租屋網
│   └── scraper_web.py  # 好房網 + 樂屋網
└── data/               # 自動產生（gitignore）
    ├── results.csv
    ├── seen_ids.json
    └── scraper.log
```
