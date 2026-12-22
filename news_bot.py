import os
import re
import json
import feedparser
import requests

BALE_TOKEN = os.environ["BALE_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
GITHUB_TOKEN = os.environ.get("GH_TOKEN")

REPO = "omid50293-tech/Bale_news_bot"
SEEN_PATH = "seen.json"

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

# ---- خواندن seen.json از گیت‌هاب ----
def load_seen():
    url = f"https://raw.githubusercontent.com/{REPO}/main/{SEEN_PATH}"
    r = requests.get(url)
    if r.status_code == 200:
        try:
            return set(r.json())
        except Exception:
            return set()
    return set()

# ---- ذخیره seen.json در گیت‌هاب از طریق API ----
def save_seen(seen):
    if not GITHUB_TOKEN:
        print("GH_TOKEN نداریم، صرف‌نظر از ذخیره")
        return
    url = f"https://api.github.com/repos/{REPO}/contents/{SEEN_PATH}"
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json"
    }
    # اول ببین فایل وجود داره؟
    r = requests.get(url, headers=headers)
    sha = None
    if r.status_code == 200:
        sha = r.json().get("sha")

    data = {
        "message": "update seen.json",
        "content": __import__("base64").b64encode(
            json.dumps(list(seen)[-500:], ensure_ascii=False).encode("utf-8")
        ).decode("utf-8"),
        "branch": "main"
    }
    if sha:
        data["sha"] = sha

    r = requests.put(url, headers=headers, json=data)
    print("ذخیره seen.json:", r.status_code)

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

def build_message(title, summary):
    return (
        f"⚡️ <b>{title}</b>\n\n"
        f"┏━━━━━━━━━━━━━━━━━━┓\n"
        f"┃ {summary}\n"
        f"┗━━━━━━━━━━━━━━━━━━┛\n\n"
        f"🔥 <b>اخبار فوری و جنگ</b>\n"
        f"📡 @news_fooree"
    )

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
                key = title.strip()[:100]
                if not key or key in seen:
                    continue

                summary = clean_summary(entry.get("summary", ""))
                combined = f"{title} {summary}"

                if not is_war_news(combined):
                    new_seen.add(key)
                    continue

                message = build_message(title, summary)
                reply_markup = {
                    "inline_keyboard": [[
                        {"text": "📰 کانال اخبار فوری", "url": "https://ble.ir/news_fooree"}
                    ]]
                }
                send_to_bale(message, reply_markup)
                new_seen.add(key)
                count += 1
        except Exception as e:
            print(f"خطا در {feed_url}: {e}")

    save_seen(new_seen)
    print(f"تعداد اخبار جنگ ارسال‌شده: {count}")

if __name__ == "__main__":
    main()
