import os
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

def send_to_bale(text):
    url = f"https://tapi.bale.ai/bot{BALE_TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": text}, timeout=20)

def main():
    init_db()
    count = 0
    for feed_url in FEEDS:
        try:
            parsed = feedparser.parse(feed_url)
            for entry in parsed.entries[:5]:
                link = entry.get("link", "")
                if not link or is_seen(link):
                    continue
                title = entry.get("title", "بدون عنوان")
                summary = entry.get("summary", "")[:150]
                send_to_bale(f"📰 {title}\n\n{summary}\n\n{link}")
                mark_seen(link)
                count += 1
        except Exception as e:
            print(f"خطا در {feed_url}: {e}")
    print(f"تعداد اخبار ارسال‌شده: {count}")

if __name__ == "__main__":
    main()
