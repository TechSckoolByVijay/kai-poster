"""Post the next carousel from Kai-influencer/carousels/queue.txt if >= 6 h since the last carousel (local only, no Action).
Safe to run any time: it does nothing when it's too early or the queue is empty.  python -X utf8 carousel_next.py
"""
import csv, datetime as dt, os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).parent
CAR = HERE.parent / "Kai-influencer" / "carousels"
GAP_H = 6
posted = [r for r in csv.reader(open(HERE / "posted_log.csv", encoding="utf-8")) if len(r) > 2 and r[1].startswith("carousel_")]
done = {r[1][len("carousel_"):] for r in posted}
queue = [q.strip() for q in open(CAR / "queue.txt", encoding="utf-8") if q.strip() and q.strip() not in done]
if not queue:
    sys.exit("carousel queue empty")
last = max(dt.datetime.fromisoformat(r[0]) for r in posted) if posted else dt.datetime.min
wait = last + dt.timedelta(hours=GAP_H) - dt.datetime.now()
if wait.total_seconds() > 0:
    sys.exit(f"next carousel ({queue[0]}) in {wait}")
if "IG_TOKEN" not in os.environ:
    for l in open(HERE.parent / "social" / ".env", encoding="utf-8-sig"):
        if l.startswith("IG_TOKEN="):
            os.environ["IG_TOKEN"] = l.split("=", 1)[1].strip().strip("'\"")
subprocess.run([sys.executable, "-X", "utf8", str(HERE / "carousel.py"), str(CAR / queue[0])], check=True)
subprocess.run(["git", "add", "posted_log.csv"], cwd=HERE)
subprocess.run(["git", "commit", "-qm", f"Carousel {queue[0]} posted [skip ci]"], cwd=HERE)
subprocess.run(["git", "pull", "-q", "--rebase"], cwd=HERE)
subprocess.run(["git", "push", "-q"], cwd=HERE)
