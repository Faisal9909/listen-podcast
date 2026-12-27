"""Memorization (الحفظ) and review (المراجعة) feeds for one reciter.

The show title, every episode title and every cover (drawn by covers.js) start with the show's own word,
because the podcast app's mini player shows only the episode title and cover.

  <key>.xml         memorization: the feed already followed, first hizb to last. "new" gives its 60
                    episodes fresh ids (and the khatma number), so Apple Podcasts shows them all as
                    new and unplayed and the listener starts again from the first hizb.
  <key>-review.xml  review: the last hizbs only (REVIEW_FROM to 60); a separate show, so reviewing
                    never moves the memorization position.

usage: python quran/khatma.py <key>          relabel the memorization feed, rebuild the review feed
       python quran/khatma.py <key> new      start the next khatma in the memorization feed
"""
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

HERE = Path(__file__).parent
REVIEW_FROM = 41
ORDINALS = ["الأولى", "الثانية", "الثالثة", "الرابعة", "الخامسة", "السادسة", "السابعة", "الثامنة",
            "التاسعة", "العاشرة"]


def ordinal(n):
    return f"الختمة {ORDINALS[n - 1]}" if n <= len(ORDINALS) else f"الختمة {n}"


def main():
    key = sys.argv[1]
    state_path = HERE / "khatma.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    entry = state.setdefault(key, {"khatma": 1, "started": datetime.now(timezone.utc).isoformat()})
    if sys.argv[2:] == ["new"]:
        entry.update(khatma=entry["khatma"] + 1, started=datetime.now(timezone.utc).isoformat())
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    source = (HERE / f"{key}.xml").read_text(encoding="utf-8")
    head, rest = source.split("<item>", 1)
    items = ["<item>" + part for part in rest.split("<item>")]
    items[-1] = items[-1].split("</channel>")[0]
    name = re.search(r"<itunes:author>([^<]+)</itunes:author>", head).group(1)
    started = datetime.fromisoformat(entry["started"])

    k = entry["khatma"]
    new = sys.argv[2:] == ["new"]

    def feed(show, word, cover, description, chosen, guid_prefix=None):
        """guid_prefix None keeps the ids and dates, so the app keeps what was played."""
        top = re.sub(r"<title>[^<]*</title>", f"<title>{show} — {name}</title>", head, count=1)
        top = re.sub(r"<description>[^<]*</description>", f"<description>{description}</description>", top, count=1)
        top = re.sub(r"/covers/[^\"/]+\.jpg", f"/covers/{key}-{cover}.jpg", top)
        out = []
        for n, item in chosen:
            item = re.sub(r"<title>[^<:]*:", f"<title>{word} {n}:", item, count=1)
            item = re.sub(r"/covers/[^\"/]+\.jpg", f"/covers/{key}-{cover}-{n:02d}.jpg", item)
            if guid_prefix:
                item = re.sub(r"<guid isPermaLink=\"false\">[^<]*</guid>",
                              f'<guid isPermaLink="false">{guid_prefix}-{n:02d}</guid>', item)
                # one minute apart, all in the past, so the order is the hizb order
                date = format_datetime(started - timedelta(minutes=61 - n), usegmt=True)
                item = re.sub(r"<pubDate>[^<]*</pubDate>", f"<pubDate>{date}</pubDate>", item)
            out.append(item.rstrip() + "\n")
        return top + "".join(out) + "</channel>\n</rss>\n"

    numbered = list(enumerate(items, 1))
    (HERE / f"{key}.xml").write_text(feed(
        "الحفظ", "حفظ", "hifz",
        f"للحفظ: القرآن الكريم بصوت {name}، ستون حلقة، حلقة لكل حزب. {ordinal(k)}. المصدر: mp3quran.net",
        numbered, f"{key}-k{k}-hizb" if new else None), encoding="utf-8")
    (HERE / f"{key}-review.xml").write_text(feed(
        "المراجعة", "مراجعة", "review",
        f"للمراجعة: الأحزاب من {REVIEW_FROM} إلى 60 بصوت {name}.",
        numbered[REVIEW_FROM - 1:], f"{key}-review-hizb"), encoding="utf-8")
    print(f"{key}: {ordinal(k)}, review {61 - REVIEW_FROM} episodes")


main()
