# 方便上｜高雄找廁所

用 **FastAPI + Jinja2 + Tailwind CSS + Leaflet (OpenStreetMap) + Supabase Postgres** 打造的高雄市找廁所網站，支援 GitHub Actions 每週自動同步政府開放資料與 Vercel 零設定部署。

## 本地快速啟動

```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

開啟 `http://127.0.0.1:8000` 即可看到地圖（未設定 Supabase 時會自動使用高雄市示範資料），API 文件在 `http://127.0.0.1:8000/docs`。

## Supabase 設定

1. 在 Supabase 建立新專案，打開 **SQL Editor**，執行 [`supabase/schema.sql`](supabase/schema.sql)。
2. 複製 `.env.example` 為 `.env`，填入 `SUPABASE_URL`、`SUPABASE_KEY`、`REPORT_SALT`。
3. 先手動測試匯入環境部「建檔公廁明細-高雄市」開放資料：
   ```bash
   python scripts/sync_opendata.py --file scripts/data/kaohsiung_toilets.json --dry-run
   python scripts/sync_opendata.py --file scripts/data/kaohsiung_toilets.json
   ```

## GitHub Actions 每週自動同步

在 GitHub Repo **Settings → Secrets and variables → Actions** 加入：
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`（請勿放進 Vercel 前端或公開程式）
- `MOENV_OPENDATA_URL`

## 部署到 Vercel

1. Push 到 GitHub Repo。
2. 到 Vercel 選擇 **Add New Project** → 匯入此 Repo（Framework Preset 選 **FastAPI**）。
3. 設定環境變數：`SUPABASE_URL`、`SUPABASE_KEY`、`REPORT_SALT`。
4. 按下 **Deploy** 即可上線（Vercel 內建 HTTPS，手機 GPS 定位可直接運作）。
