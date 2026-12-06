"""Daily metrics snapshot for the February review: writes metrics/YYYY-MM-DD.json.

Instagram (Graph API, IG_TOKEN): account followers + per-Reel reach, views, likes, comments, saves, shares,
total interactions, average watch time (ms) for the most recent Reels.
YouTube (public data via yt-dlp, no auth): per-Short views, likes, comments; channel subscribers.
Each item is mapped to its episode via posted_log.csv. Follows per Reel aren't exposed by the API, so the
daily follower count is recorded and the February analysis attributes day-over-day changes to that day's post.
"""
import csv
import datetime as dt
import json
import os
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
CHANNEL = "https://www.youtube.com/@kai.osei1997"
IG = "https://graph.instagram.com/v23.0/"
BASIC = "reach,views,likes,comments,saved,shares,total_interactions"
METRICS = BASIC + ",ig_reels_avg_watch_time,ig_reels_video_view_total_time"   # Reels only; carousels get BASIC


def ig(path, **q):
    q["access_token"] = os.environ["IG_TOKEN"]
    try:
        return json.load(urllib.request.urlopen(IG + path + "?" + urllib.parse.urlencode(q), timeout=60))
    except urllib.error.HTTPError as e:
        return {"error": e.read().decode()[:300]}


def episode_map():
    m = {}
    for r in csv.reader(open(HERE / "posted_log.csv", encoding="utf-8")):
        if len(r) < 4 or "FAILED" in r[3]:
            continue
        ep = r[1].rsplit(".", 1)[0]
        if r[2] == "youtube" and "shorts/" in r[3]:
            m[r[3].rsplit("/", 1)[-1]] = (ep, r[0])
        elif r[2] == "instagram" and "media id" in r[3]:
            m[r[3].split()[-1]] = (ep, r[0])
    return m


def instagram(eps):
    me = ig("me", fields="followers_count,media_count,username")
    out = {"followers": me.get("followers_count"), "media_count": me.get("media_count"), "reels": []}
    media = ig("me/media", fields="id,timestamp,permalink,like_count,comments_count,media_product_type", limit=100)
    for m in media.get("data", []):
        ins = ig(m["id"] + "/insights", metric=METRICS if m.get("media_product_type") == "REELS" else BASIC)
        vals = {d["name"]: d["values"][0]["value"] for d in ins.get("data", [])}
        out["reels"].append({"id": m["id"], "episode": eps.get(m["id"], (None,))[0], "timestamp": m["timestamp"],
                             "permalink": m.get("permalink"), **vals, **({"error": ins["error"]} if "error" in ins else {})})
    return out


def youtube(eps):
    out = {"subscribers": None, "shorts": []}
    try:
        meta = json.loads(subprocess.run(["yt-dlp", "-J", "--flat-playlist", "--playlist-items", "0", CHANNEL],
                                         capture_output=True, text=True, timeout=300).stdout or "{}")
        out["subscribers"] = meta.get("channel_follower_count")
        lines = subprocess.run(["yt-dlp", "-j", "--flat-playlist", CHANNEL + "/shorts"],
                               capture_output=True, text=True, timeout=600).stdout.splitlines()
        for line in lines:
            v = json.loads(line)
            row = {"id": v["id"], "episode": eps.get(v["id"], (None,))[0], "title": v.get("title"), "views": v.get("view_count")}
            full = subprocess.run(["yt-dlp", "-j", "--skip-download", "https://youtube.com/shorts/" + v["id"]],
                                  capture_output=True, text=True, timeout=120).stdout
            if full:
                f = json.loads(full)
                row.update(likes=f.get("like_count"), comments=f.get("comment_count"), duration=f.get("duration"),
                           upload_date=f.get("upload_date"), views=f.get("view_count", row["views"]))
            out["shorts"].append(row)
    except Exception as e:   # never fail the snapshot because of YouTube
        out["error"] = str(e)[:300]
    return out


if __name__ == "__main__":
    eps = episode_map()
    snap = {"taken_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "instagram": instagram(eps), "youtube": youtube(eps)}
    d = HERE / "metrics"
    d.mkdir(exist_ok=True)
    (d / f"{dt.date.today().isoformat()}.json").write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    ig_r = snap["instagram"]["reels"]
    print("IG followers", snap["instagram"]["followers"], "| reels", len(ig_r),
          "| YT subs", snap["youtube"]["subscribers"], "| shorts", len(snap["youtube"]["shorts"]))
