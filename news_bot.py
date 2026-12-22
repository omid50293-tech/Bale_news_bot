import os
import re
import sqlite3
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

def init_db():
    conn = sqlite3.connect("seen.db")
    conn.execute("CREATE TABLE IF NOT EXISTS seen (link TEXT PRIMARY KEY)")
    conn.commit()
    conn.close()

def is_seen(link):
    conn = sqlite3.connect("seen.db")
    row = conn.execute("SELECT 1 FROM seen WHERE link=?", (link,)).fetchone()
    conn.close()
    return row is not None

def mark_seen(link):
    conn = sqlite3.connect("seen.db")
    conn.execute("INSERT OR IGNORE INTO seen (link) VALUES (?)", (link,))
    conn.commit()
    conn.close()

def is_war_news(text):
    text_lower = text.lower()
    return any(kw in text_lower for kw in WAR_KEYWORDS)

def clean_summary(summary):
    text = re.sub(r"<[^>]+>", "", summary)
    text = " ".join(text.split())
    return text[:200]

def send_to_bale(text):
    url = f"https://tapi.bale.ai/bot{BALE_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "disable_web_page_preview": True
    }
    r = requests.post(url, json=payload, timeout=20)
    print("وضعیت ارسال:", r.status_code, r.text[:200])

def main():
    init_db()
    count = 0
    for feed_url in FEEDS:
        try:
            parsed = feedparser.parse(feed_url)
            print(f"فید {feed_url}: {len(parsed.entries)} خبر")
            for entry in parsed.entries[:20]:
                link = entry.get("link", "")
                if not link or is_seen(link):
                    continue

                title = entry.get("title", "بدون عنوان")
                summary = clean_summary(entry.get("summary", ""))
                combined = f"{title} {summary}"

                if not is_war_news(combined):
                    mark_seen(link)
                    continue

                message = f"⚡️ {title}\n\n{summary}\n\n@news_fooree"
                send_to_bale(message)
                mark_seen(link)
                count += 1
        except Exception as e:
            print(f"خطا در {feed_url}: {e}")
    print(f"تعداد اخبار جنگ ارسال‌شده: {count}")

if __name__ == "__main__":
    main()
