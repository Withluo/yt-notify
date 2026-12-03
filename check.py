import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

CHANNELS = {
    "FREYU": "UCSmsidITCB--D0IPWuIkatA",
    "JudeHigh": "UC4Uw_YzBBg0LuLSx9EMgSwA",
    "LookOut1D": "UCIdf9KXuD-RrWdkkdyoQZpg",
}
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
BARK_KEY = os.environ.get("BARK_KEY", "").strip()
STATE = "seen.json"
KEEP = 50  # 每个频道保留最近多少个 id，防止状态文件膨胀


def fetch(channel_id):
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return ET.fromstring(r.read())


def push(title, body, link):
    """Bark 推送：https://api.day.app/<key>/<title>/<body>?url=..."""
    if not BARK_KEY:
        print("  (BARK_KEY 没配，跳过推送)")
        return
    u = (
        f"https://api.day.app/{BARK_KEY}/"
        f"{urllib.parse.quote(title)}/{urllib.parse.quote(body)}"
        f"?url={urllib.parse.quote(link, safe='')}&group=youtube&level=timeSensitive"
    )
    try:
        urllib.request.urlopen(u, timeout=20).read()
        print("  pushed")
    except Exception as e:  # 推送失败不影响状态更新
        print("  push failed:", e)


def main():
    seen = {}
    if os.path.exists(STATE):
        try:
            seen = json.load(open(STATE, encoding="utf-8"))
        except Exception:
            seen = {}

    for name, cid in CHANNELS.items():
        try:
            root = fetch(cid)
        except Exception as e:
            print(f"{name}: feed error {e}")
            continue

        entries = []
        for e in root.findall("a:entry", NS):
            vid = e.findtext("yt:videoId", "", NS)
            title = e.findtext("a:title", "", NS)
            published = e.findtext("a:published", "", NS)
            if vid:
                entries.append((vid, title, published))

        old = set(seen.get(cid, []))
        fresh = [x for x in entries if x[0] not in old]

        if not old:
            # 第一次见到这个频道：只记录，不推送（否则一上线就炸十几条历史）
            print(f"{name}: 首次记录 {len(entries)} 条，不推送")
        else:
            for vid, title, published in fresh:
                print(f"NEW  {name}  {published}  {title}")
                push(f"{name} 更新了", title, f"https://www.youtube.com/watch?v={vid}")
            if not fresh:
                print(f"{name}: 无更新")

        seen[cid] = [x[0] for x in entries[:KEEP]]

    json.dump(seen, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
