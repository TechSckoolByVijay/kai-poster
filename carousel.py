"""Publish an Instagram carousel: python -X utf8 carousel.py <folder with slide_NN.jpg, caption.txt, comment.txt>

Slides are uploaded to this public repo's "carousels" release (Instagram fetches images by public URL),
then: one child container per slide -> CAROUSEL container -> publish -> Kai's first comment. Logs to posted_log.csv.
"""
import datetime as dt
import glob
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).parent
IG_API = "https://graph.instagram.com/v23.0"
REPO = "TechSckoolByVijay/kai-poster"
REL = "carousels"
AI_NOTE = "🤖 AI-generated presenter."


def main(folder):
    tok = os.environ["IG_TOKEN"]
    folder = Path(folder)
    key = folder.name
    slides = sorted(glob.glob(str(folder / "slide_*.jpg")))
    assert 2 <= len(slides) <= 10, len(slides)
    if subprocess.run(["gh", "release", "view", REL], cwd=HERE, capture_output=True).returncode:
        subprocess.run(["gh", "release", "create", REL, "--title", "Carousel images", "--notes", "Instagram carousel slides"],
                       cwd=HERE, check=True)
    names = []
    for s in slides:
        name = f"{key}_{Path(s).name}"
        tmp = Path(os.environ.get("TEMP", "/tmp")) / name
        tmp.write_bytes(Path(s).read_bytes())
        subprocess.run(["gh", "release", "upload", REL, str(tmp), "--clobber"], cwd=HERE, check=True)
        names.append(name)
    kids = []
    for n in names:
        r = requests.post(f"{IG_API}/me/media", data={"image_url": f"https://github.com/{REPO}/releases/download/{REL}/{n}",
                                                      "is_carousel_item": "true", "access_token": tok}, timeout=60)
        if not r.ok:
            raise RuntimeError(r.text)
        kids.append(r.json()["id"])
    cap = (folder / "caption.txt").read_text(encoding="utf-8").strip() + f"\n\n{AI_NOTE}"
    data = {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": cap, "access_token": tok}
    r = requests.post(f"{IG_API}/me/media", data={**data, "is_ai_generated": "true"}, timeout=60)
    if not r.ok:   # some accounts reject the AI flag on carousels; the caption still carries the disclosure
        r = requests.post(f"{IG_API}/me/media", data=data, timeout=60)
    if not r.ok:
        raise RuntimeError(r.text)
    cid = r.json()["id"]
    for _ in range(30):
        st = requests.get(f"{IG_API}/{cid}", params={"fields": "status_code", "access_token": tok}, timeout=30).json()
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise RuntimeError(st)
        time.sleep(5)
    r = requests.post(f"{IG_API}/me/media_publish", data={"creation_id": cid, "access_token": tok}, timeout=60)
    if not r.ok:
        raise RuntimeError(r.text)
    mid = r.json()["id"]
    com = (folder / "comment.txt").read_text(encoding="utf-8").strip()
    requests.post(f"{IG_API}/{mid}/comments", data={"message": com, "access_token": tok}, timeout=30)
    link = requests.get(f"{IG_API}/{mid}", params={"fields": "permalink", "access_token": tok}, timeout=30).json().get("permalink")
    with open(HERE / "posted_log.csv", "a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now().isoformat(timespec='seconds')},carousel_{key},instagram,{json.dumps('instagram media id ' + mid)}\n")
    print(key, "published:", link)


if __name__ == "__main__":
    main(sys.argv[1])
