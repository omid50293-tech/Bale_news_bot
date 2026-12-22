
import os
import re
import json
import time
import html
import hashlib
import calendar
import requests
import feedparser

from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from email.utils import parsedate_to_datetime


# ==============================
# CONFIG
# ==============================

BALE_TOKEN = os.environ["BALE_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
GH_TOKEN = os.environ["GH_TOKEN"]

REPO = "omid50293-tech/Bale_news_bot"
BRANCH = "main"
SEEN_PATH = "seen.json"

MAX_AGE_MINUTES = 45
MAX_SEEN = 3000

TEHRAN = ZoneInfo("Asia/Tehran")

FEEDS = [
    "https://www.mehrnews.com/rss",
    "https://www.tabnak.ir/fa/rss/allnews",
    "https://www.khabaronline.ir/rss",
    "https://www.asriran.com/fa/rss/allnews",
]

WAR_KEYWORDS = [
    "جنگ", "حمله", "موشک", "پهپاد", "ارتش",
    "سپاه", "بمباران", "درگیری", "نظامی",
    "آتش‌بس", "شهید", "عملیات", "اسرائیل",
    "صهیونیست", "غزه", "لبنان", "سوریه",
    "یمن", "اوکراین", "روسیه", "ناتو",
    "تحریم", "تهدید", "دفاع", "پدافند",
    "انفجار", "راکت", "زرهی", "جبهه",
    "مقاومت", "مرز", "نیروی هوایی",
    "نیروی دریایی", "تسلیحات", "مذاکرات",
    "امنیتی", "رزمایش", "اسیر", "آوارگان",
    "حماس", "حزب‌الله", "آمریکا",
]

session = requests.Session()

session.headers.update({
    "User-Agent": "NEWS-IRAN-Bot/2.0"
})


# ==============================
# GITHUB DATABASE
# ==============================

def github_headers():
    return {
        "Authorization": f"Bearer {GH_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def load_seen():
    url = (
        f"https://api.github.com/repos/{REPO}"
        f"/contents/{SEEN_PATH}?ref={BRANCH}"
    )

    response = session.get(
        url,
        headers=github_headers(),
        timeout=20
    )

    if response.status_code == 404:
        print("seen.json وجود ندارد؛ دیتابیس جدید ساخته می‌شود.")
        return set(), None

    response.raise_for_status()

    result = response.json()

    import base64

    content = base64.b64decode(
        result["content"]
    ).decode("utf-8")

    try:
        data = json.loads(content)
    except Exception:
        data = []

    if not isinstance(data, list):
        data = []

    return set(data), result["sha"]


def save_seen(seen, sha):
    import base64

    url = (
        f"https://api.github.com/repos/{REPO}"
        f"/contents/{SEEN_PATH}"
    )

    # آخرین شناسه‌ها نگهداری می‌شوند
    values = list(seen)[-MAX_SEEN:]

    content = json.dumps(
        values,
        ensure_ascii=False,
        indent=2
    )

    encoded = base64.b64encode(
        content.encode("utf-8")
    ).decode("utf-8")

    payload = {
        "message": "Update NEWS IRAN database",
        "content": encoded,
        "branch": BRANCH,
    }

    if sha:
        payload["sha"] = sha

    response = session.put(
        url,
        headers=github_headers(),
        json=payload,
        timeout=30
    )

    if response.status_code not in (200, 201):
        print("خطای ذخیره دیتابیس:", response.text)
        response.raise_for_status()

    print("دیتابیس GitHub ذخیره شد.")


# ==============================
# NEWS PROCESSING
# ==============================

def clean_text(value):
    value = html.unescape(str(value or ""))

    value = re.sub(
        r"<[^>]+>",
        " ",
        value
    )

    value = re.sub(
        r"\s+",
        " ",
        value
    )

    return value.strip()


def normalize(value):
    value = clean_text(value).lower()

    value = value.replace("ي", "ی")
    value = value.replace("ك", "ک")

    return value


def is_war_news(title, summary):
    combined = normalize(title + " " + summary)

    return any(
        normalize(keyword) in combined
        for keyword in WAR_KEYWORDS
    )


def get_timestamp(entry):
    published = (
        entry.get("published_parsed")
        or entry.get("updated_parsed")
    )

    if published:
        return calendar.timegm(published)

    raw_date = (
        entry.get("published")
        or entry.get("updated")
    )

    if raw_date:
        try:
            dt = parsedate_to_datetime(raw_date)

            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)

            return int(dt.timestamp())

        except Exception:
            pass

    return None


def make_keys(title, link, timestamp):
    normalized_title = normalize(title)

    date_part = datetime.fromtimestamp(
        timestamp,
        timezone.utc
    ).strftime("%Y-%m-%d")

    title_hash = hashlib.sha256(
        f"{normalized_title}|{date_part}".encode("utf-8")
    ).hexdigest()

    keys = {
        "t:" + title_hash
    }

    if link:
        link_hash = hashlib.sha256(
            link.strip().encode("utf-8")
        ).hexdigest()

        keys.add("u:" + link_hash)

    return keys


# ==============================
# RSS
# ==============================

def fetch_feed(feed_url):
    try:
        response = session.get(
            feed_url,
            timeout=25
        )

        response.raise_for_status()

        parsed = feedparser.parse(response.content)

        print(
            f"RSS: {feed_url} | "
            f"{len(parsed.entries)} entries"
        )

        return parsed.entries

    except Exception as error:
        print("RSS ERROR:", feed_url, error)
        return []


# ==============================
# BALE
# ==============================

def send_to_bale(message, reply_markup=None):

    url = (
        f"https://tapi.bale.ai/bot{BALE_TOKEN}"
        "/sendMessage"
    )

    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }

    if reply_markup:
        payload["reply_markup"] = reply_markup

    for attempt in range(3):

        try:
            response = session.post(
                url,
                json=payload,
                timeout=30
            )

            result = response.json()

            if response.status_code == 429:
                retry_after = result.get(
                    "parameters", {}
                ).get("retry_after", 10)

                print("محدودیت ارسال؛ انتظار:", retry_after)
                time.sleep(min(int(retry_after), 60))
                continue

            if response.status_code >= 500:
                time.sleep(2 ** attempt)
                continue

            response.raise_for_status()

            if not result.get("ok"):
                raise RuntimeError(str(result))

            return result.get("result", {}).get(
                "message_id"
            )

        except Exception as error:
            print("BALE ERROR:", error)

            if attempt < 2:
                time.sleep(2 ** attempt)

    return None


# ==============================
# MESSAGE
# ==============================

def build_message(title, summary, source, timestamp):

    safe_title = html.escape(title)
    safe_summary = html.escape(summary)
    safe_source = html.escape(source)

    published = datetime.fromtimestamp(
        timestamp,
        TEHRAN
    ).strftime("%Y/%m/%d - %H:%M")

    if not safe_summary:
        safe_summary = "برای مشاهده جزئیات خبر، منبع اصلی را بررسی کنید."

    return (
        f"⚡️ <b>{safe_title}</b>\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{safe_summary}\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        f"📰 منبع: {safe_source}\n"
        f"🕒 زمان انتشار: {published}\n\n"
        f"📡 <b>NEWS IRAN</b>\n"
        f"@news_fooree"
    )


# ==============================
# MAIN
# ==============================

def main():

    print("=" * 40)
    print("NEWS IRAN STARTED")
    print("=" * 40)

    seen, sha = load_seen()

    now = int(time.time())

    candidates = []

    # دریافت هم‌زمان همه فیدها در یک اجرا
    for feed_url in FEEDS:

        entries = fetch_feed(feed_url)

        for entry in entries:

            title = clean_text(
                entry.get("title", "")
            )

            summary = clean_text(
                entry.get("summary", "")
                or entry.get("description", "")
            )

            link = entry.get("link", "").strip()

            if not title:
                continue

            timestamp = get_timestamp(entry)

            # بدون تاریخ معتبر، خبر منتشر نمی‌شود
            if timestamp is None:
                continue

            age = now - timestamp

            # فقط خبرهای حداکثر ۴۵ دقیقه اخیر
            if age < -600 or age > MAX_AGE_MINUTES * 60:
                continue

            # فقط اخبار جنگی و نظامی
            if not is_war_news(title, summary):
                continue

            keys = make_keys(
                title,
                link,
                timestamp
            )

            if keys.intersection(seen):
                continue

            source = feed_url.split("/")[2]

            candidates.append({
                "title": title,
                "summary": summary[:700],
                "link": link,
                "source": source,
                "timestamp": timestamp,
                "keys": keys,
            })

    # مرتب‌سازی از قدیمی‌تر به جدیدتر
    candidates.sort(
        key=lambda item: item["timestamp"]
    )

    print("خبرهای جدید واجد شرایط:", len(candidates))

    sent = 0

    # بدون محدودیت تعداد؛ تمام خبرهای واجد شرایط
    for item in candidates:

        markup = {
            "inline_keyboard": [[
                {
                    "text": "📰 مشاهده منبع خبر",
                    "url": item["link"]
                }
            ]]
        } if item["link"].startswith("https://") else None

        message = build_message(
            item["title"],
            item["summary"],
            item["source"],
            item["timestamp"]
        )

        message_id = send_to_bale(
            message,
            markup
        )

        if message_id is not None:

            seen.update(item["keys"])
            sent += 1

            print(
                f"خبر منتشر شد: {item['title']}"
            )

            # فاصله کوتاه برای جلوگیری از ارسال فشرده
            time.sleep(1.5)

        else:
            print(
                "ارسال ناموفق؛ این خبر در دیتابیس ثبت نشد."
            )

    # ذخیره یک‌باره وضعیت در پایان اجرا
    if sent:
        save_seen(seen, sha)

    print("=" * 40)
    print("NEWS IRAN FINISHED")
    print("TOTAL NEW:", len(candidates))
    print("TOTAL SENT:", sent)
    print("=" * 40)


if __name__ == "__main__":
    main()
