"""Personal LINE bot backed by the OpenAI API.

Security notes:
- OPENAI_API_KEY is read only from the environment. It is never accepted
  through LINE, never stored by this app, and never logged.
- Chat is fail-closed: until ALLOWED_LINE_USER_IDS is configured, only
  /myid and /指令說明 work. Send /myid to the bot to learn your LINE user ID,
  then set ALLOWED_LINE_USER_IDS in the deployment environment and restart.
"""

from __future__ import annotations

import logging
import os
from collections import defaultdict, deque

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, request
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    ApiClient,
    Configuration,
    MessagingApi,
    ReplyMessageRequest,
    TextMessage,
)
from linebot.v3.webhooks import MessageEvent, TextMessageContent
from openai import OpenAI

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

LINE_CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET", "")
LINE_CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
SYSTEM_MESSAGE = os.getenv(
    "SYSTEM_MESSAGE",
    "你是一個友善、簡潔的個人助理，請用繁體中文回答。",
)
MAX_HISTORY_MESSAGES = int(os.getenv("MAX_HISTORY_MESSAGES", "12"))

handler = WebhookHandler(LINE_CHANNEL_SECRET or "not-configured")

# In-process memory only; it resets on restart/redeploy by design.
_histories: dict[str, deque[dict[str, str]]] = defaultdict(
    lambda: deque(maxlen=max(2, MAX_HISTORY_MESSAGES))
)

HELP_TEXT = (
    "指令：\n"
    "/myid — 顯示你的 LINE user ID（設定白名單用）\n"
    "/清除 — 清除目前對話記憶\n"
    "/指令說明 — 顯示這份說明\n"
    "其他文字 — 直接和 ChatGPT 對話"
)


def parse_allowed_ids(raw: str | None) -> set[str]:
    """Parse the comma-separated ALLOWED_LINE_USER_IDS value."""
    if not raw:
        return set()
    return {part.strip() for part in raw.split(",") if part.strip()}


def allowed_user_ids() -> set[str]:
    return parse_allowed_ids(os.getenv("ALLOWED_LINE_USER_IDS"))


def is_allowed(user_id: str) -> bool:
    return user_id in allowed_user_ids()


def get_openai_reply(user_id: str, text: str) -> str:
    """Call OpenAI with the user's recent history. Raises on failure."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured")

    history = _histories[user_id]
    messages = [{"role": "system", "content": SYSTEM_MESSAGE}]
    messages.extend(history)
    messages.append({"role": "user", "content": text})

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=messages,
    )
    reply = (response.choices[0].message.content or "").strip()
    if not reply:
        raise RuntimeError("Empty response from OpenAI")

    history.append({"role": "user", "content": text})
    history.append({"role": "assistant", "content": reply})
    return reply[:4500]  # LINE text messages are limited to 5000 characters.


def handle_text(user_id: str, text: str) -> str:
    """Return the reply text for one incoming LINE text message."""
    text = (text or "").strip()

    if text == "/myid":
        return f"你的 LINE user ID 是：\n{user_id}"
    if text in ("/指令說明", "/help"):
        return HELP_TEXT

    if not allowed_user_ids():
        return (
            "尚未設定白名單，聊天功能暫時停用。\n"
            "請先傳 /myid 取得你的 LINE user ID，"
            "再把 ALLOWED_LINE_USER_IDS 設到部署環境後重新啟動。"
        )
    if not is_allowed(user_id):
        return "這個 bot 是個人專用，你的帳號不在白名單內。"

    if text == "/清除":
        _histories.pop(user_id, None)
        return "歷史訊息清除成功。"
    if not text:
        return HELP_TEXT

    try:
        return get_openai_reply(user_id, text)
    except Exception:
        # Never leak exception details (they may contain config hints).
        logger.exception("OpenAI request failed")
        return "抱歉，現在無法取得回覆，請稍後再試。"


def reply_to_line(reply_token: str, text: str) -> None:
    if not LINE_CHANNEL_ACCESS_TOKEN:
        logger.warning("LINE_CHANNEL_ACCESS_TOKEN is not configured; cannot reply")
        return
    configuration = Configuration(access_token=LINE_CHANNEL_ACCESS_TOKEN)
    with ApiClient(configuration) as api_client:
        messaging_api = MessagingApi(api_client)
        messaging_api.reply_message(
            ReplyMessageRequest(
                reply_token=reply_token,
                messages=[TextMessage(text=text)],
            )
        )


@app.get("/")
def health():
    return jsonify(status="ok")


@app.post("/callback")
def callback():
    signature = request.headers.get("X-Line-Signature", "")
    body = request.get_data(as_text=True)
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    return "OK"


@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event: MessageEvent) -> None:
    user_id = getattr(event.source, "user_id", "") or ""
    reply = handle_text(user_id, event.message.text)
    reply_to_line(event.reply_token, reply)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
