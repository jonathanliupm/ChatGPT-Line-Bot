# ChatGPT LINE Bot（個人版）

一個個人專用的 LINE bot：你在 LINE 傳文字，它用你自己的 OpenAI API Key 呼叫 ChatGPT 模型並回覆。

> ⚠️ **正式使用前務必設定白名單 `ALLOWED_LINE_USER_IDS`。**
> 未設定時聊天功能會停用（只剩 `/myid` 和 `/指令說明`），這是刻意的安全設計，避免陌生人加了你的 bot 之後用掉你的 OpenAI 額度。

## 安全設計

- `OPENAI_API_KEY` 只從部署環境的環境變數讀取，**不要**透過 LINE 傳送、不要寫進程式碼、不要提交 `.env` 到 GitHub。
- 已移除舊版的 `/註冊` token 流程，程式不會儲存任何 API Key。
- 只有白名單內的 LINE user ID 可以聊天；其他人只會收到「不在白名單」的回覆。
- 對話記憶只存在程式記憶體中（每人最近數則），重新部署或重啟後會清空。

## 功能

| 指令 | 說明 |
| --- | --- |
| 直接輸入文字 | 和 ChatGPT 對話（需在白名單內） |
| `/myid` | 顯示你的 LINE user ID（設定白名單用） |
| `/清除` | 清除目前對話記憶 |
| `/指令說明` | 顯示指令說明 |

舊版的 DALL·E 2 圖像、Whisper 語音、YouTube／網站摘要、MongoDB 相依已移除，個人版先專注把文字對話做穩。

## 準備工作

### 1. LINE Developers channel

1. 登入 [LINE Developers](https://developers.line.biz/zh-hant/)，建立 Provider。
2. 建立 **Messaging API channel**。
3. 在 **Basic settings** 取得 **Channel secret** → 之後設為 `LINE_CHANNEL_SECRET`。
4. 在 **Messaging API** 分頁發行 **Channel access token** → 之後設為 `LINE_CHANNEL_ACCESS_TOKEN`。

### 2. OpenAI API Key

到 [OpenAI Platform](https://platform.openai.com/) 建立 API Key → 之後設為 `OPENAI_API_KEY`。

注意：**ChatGPT 訂閱（Plus 等）和 OpenAI API 計費是分開的**。API 依用量另外扣款，請在 OpenAI Platform 設定付款方式，並建議設定每月用量上限。

### 3. 環境變數

| 變數 | 必填 | 說明 |
| --- | --- | --- |
| `LINE_CHANNEL_SECRET` | ✅ | LINE channel secret |
| `LINE_CHANNEL_ACCESS_TOKEN` | ✅ | LINE channel access token |
| `OPENAI_API_KEY` | ✅ | OpenAI API Key（只放環境變數） |
| `ALLOWED_LINE_USER_IDS` | ✅ | 允許聊天的 LINE user ID，多個用逗號分隔 |
| `OPENAI_MODEL` | | 模型名稱，預設 `gpt-4o-mini`，可依需求更換 |
| `SYSTEM_MESSAGE` | | 助理角色設定，預設為繁體中文個人助理 |
| `PORT` | | 監聽埠，預設 `8080`（多數平台會自動提供） |

本機測試可複製 `.env.example` 為 `.env` 後填入；`.env` 不要提交到 GitHub。

## 部署

任何能常駐執行 Python／Docker、並提供公開 HTTPS 網址的平台都可以（例如 Render、Railway、Fly.io、Cloud Run 等）：

1. 把這個 repo 連到部署平台，或用附的 `Dockerfile` 部署。
2. 在平台設定上面所有環境變數（先把 `ALLOWED_LINE_USER_IDS` 留空也可以，見下一步）。
3. 部署完成後，確認 `https://你的網域/` 回傳 `{"status":"ok"}`。
4. 回到 LINE Developers → Messaging API：
   - **Webhook URL** 設為 `https://你的網域/callback`
   - 開啟 **Use webhook**
   - 關閉 **Auto-reply messages**（避免官方自動回覆和 bot 回覆打架）

### 設定白名單（必做）

1. 用你的 LINE 加這個 bot 為好友，傳 `/myid`，它會回覆你的 LINE user ID。
2. 把該 ID 設到部署平台的 `ALLOWED_LINE_USER_IDS`。
3. 重新部署／重啟服務。
4. 再傳一句話測試，應該就能正常對話了。

## 本機測試

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # 填入你自己的值，不要提交
python main.py         # 監聽 http://localhost:8080
```

跑測試（不需要真實 token）：

```bash
python -m unittest discover -s tests -v
```

本機要接 LINE webhook 需要公開 HTTPS 網址，可用 ngrok 等隧道工具把 `https://.../callback` 填回 LINE Developers 測試。

## 授權

[MIT](LICENSE)
