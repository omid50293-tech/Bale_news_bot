import os
import re
import json
import feedparser
import requests

BALE_TOKEN = os.environ["BALE_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

FEEDS = [
    "https://www.mehrnews.com/rss",
    "https://www.tabnak.ir/fa/rss/allnews",
    "https://www.khabaronline.ir/rss",
    "https://www.asriran.com/fa/rss/allnews",
]

WAR_KEYWORDS = [
    "جنگ", "حمله", "موشک", "پهپاد", "ارتش", "سپاه", "بمباران",
    "درگیری", "نظامی", "آتش‌بس", "رزم", "شهید", "عملیات",
    "اسرائیل", "صهیونیست", "غزه", "لبنان", "سوریه", "یمن",
    "اوکراین", "روسیه", "ناتو", "تحریم", "تهدید", "دفاع",
    "پدافند", "انفجار", "راکت", "زرهی", "جبهه", "خط مقدم"
]

SEEN_FILE = "seen.json"

def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()

def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen)[-500:], f, ensure_ascii=False)

def is_war_news(text):
    text_lower = text.lower()
    return any(kw in text_lower for kw in WAR_KEYWORDS)

def clean_summary(summary):
    text = re.sub(r"<[^>]+>", "", summary)
    text = " ".join(text.split())
    return text[:200]

def send_to_bale(message, reply_markup=None):
    url = f"https://tapi.bale.ai/bot{BALE_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": True,
        "parse_mode": "HTML"
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    r = requests.post(url, json=payload, timeout=20)
    print("وضعیت ارسال:", r.status_code)
    return r.json().get("result", {}).get("message_id")

def send_reaction(message_id, emoji="🔥"):
    """ارسال ریکشن به پیام ارسال‌شده (ممکنه در بله پشتیبانی بشه)"""
    try:
        url = f"https://tapi.bale.ai/bot{BALE_TOKEN}/setMessageReaction"
        payload = {
            "chat_id": CHAT_ID,
            "message_id": message_id,
            "reaction": [{"type": "emoji", "emoji": emoji}]
        }
        r = requests.post(url, json=payload, timeout=10)
        print("ریکشن:", r.status_code)
    except Exception as e:
        print("خطا در ریکشن:", e)

def build_message(title, summary):
    """ساخت پیام خوشگل"""
    message = (
        f"⚡️ <b>{title}</b>\n"
        f"\n"
        f"┏━━━━━━━━━━━━━━━━━━┓\n"
        f"┃\n"
        f"┃  {summary}\n"
        f"┃\n"
        f"┗━━━━━━━━━━━━━━━━━━┛\n"
        f"\n"
        f"🔥 <b>اخبار فوری و جنگ</b>\n"
        f"📡 برای دیدن تازه‌ترین خبرها:\n"
        f"👉 @news_fooree"
    )
    return message

def main():
    seen = load_seen()
    count = 0
    new_seen = set(seen)

    for feed_url in FEEDS:
        try:
            parsed = feedparser.parse(feed_url)
            print(f"فید {feed_url}: {len(parsed.entries)} خبر")
            for entry in parsed.entries[:20]:
                title = entry.get("title", "بدون عنوان")
                link = entry.get("link", "")
                
                key = title.strip()[:100]
                if not key or key in seen:
                    continue

                summary = clean_summary(entry.get("summary", ""))
                combined = f"{title} {summary}"

                if not is_war_news(combined):
                    new_seen.add(key)
                    continue

                message = build_message(title, summary)
                
                # کیبورد شیشه‌ای با لینک کانال
                reply_markup = {
                    "inline_keyboard": [[
                        {"text": "📰 کانال اخبار فوری", "url": "https://ble.ir/news_fooree"},
                        {"text": "🔥 اخبار جنگ", "url": "https://ble.ir/news_fooree"}
                    ]]
                }
                
                msg_id = send_to_bale(message, reply_markup)
                
                # اگه message_id گرفتیم، ریکشن بذار
                if msg_id:
                    send_reaction(msg_id, "🔥")
                
                new_seen.add(key)
                count += 1
        except Exception as e:
            print(f"خطا در {feed_url}: {e}")

    save_seen(new_seen)
    print(f"تعداد اخبار جنگ ارسال‌شده: {count}")

if __name__ == "__main__":
    main()
