#!/usr/bin/env python3
"""Stone to Bloom video drop: same idea as gr-drop, for MP4s.

Usage (run from the stb-drop repo folder):
  python3 publish.py clear          # remove every video and post from the page (the link stays the same)
  python3 publish.py add  VIDEO.mp4 --date 2027-01-01 --slot A --time "10:00 PM IST (11:30 AM ET)" \
        --title "If God forgives everything..." --caption "caption text #jesus" --pin "pinned comment text"
  python3 publish.py build          # rebuild the page only
  python3 publish.py push           # build, commit, push
  python3 publish.py push --fresh   # build and replace the repo's whole history with one commit,
                                    # so deleted videos stop taking up space on GitHub

New batch of videos:  clear  ->  add (once per video)  ->  push --fresh
Posts live in SECRET/posts.json; videos in SECRET/<date>_<slot>.mp4.
"""
import json, os, secrets, shutil, subprocess, sys, argparse, datetime, html

ROOT = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(ROOT, "drop.json")
OWNER, REPO = "thepushpesh", "stb-drop"
MAX_MB = 95  # GitHub refuses files over 100 MB
DEFAULT_TIME = "10:00 PM IST (11:30 AM ET)"


def cfg():
    if not os.path.exists(CFG):
        json.dump({"secret": secrets.token_urlsafe(9).replace("-", "x").replace("_", "y")}, open(CFG, "w"))
    return json.load(open(CFG))


def paths():
    s = cfg()["secret"]
    d = os.path.join(ROOT, s)
    os.makedirs(d, exist_ok=True)
    return s, d, os.path.join(d, "posts.json")


def load():
    _, _, p = paths()
    return json.load(open(p)) if os.path.exists(p) else {"posts": []}


def save(data):
    _, _, p = paths()
    data["updated"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    json.dump(data, open(p, "w"), indent=1, ensure_ascii=False)


def clear():
    """Delete every video and post from the page. drop.json (the secret link) is kept."""
    _, d, _ = paths()
    gone = [f for f in os.listdir(d) if f.lower().endswith(".mp4")]
    for f in gone:
        os.remove(os.path.join(d, f))
    save({"posts": []})
    build()
    print(f"Cleared {len(gone)} video(s). Now add the new ones, then run: python3 publish.py push --fresh")


def add(a):
    s, d, _ = paths()
    mb = os.path.getsize(a.video) / 1e6
    if mb > MAX_MB:
        sys.exit(f"{a.video} is {mb:.0f} MB; GitHub's limit is 100 MB. Re-export smaller first.")
    name = f"{a.date}_{a.slot}.mp4"
    shutil.copyfile(a.video, os.path.join(d, name))
    data = load()
    data["posts"] = [x for x in data["posts"] if x["file"] != name]
    data["posts"].append({"file": name, "date": a.date, "slot": a.slot, "time": a.time,
                          "title": a.title, "caption": a.caption, "pin": a.pin or ""})
    data["posts"].sort(key=lambda x: (x["date"], x["slot"]))
    save(data)
    build()
    print(f"Added {name} ({mb:.1f} MB)")


def build():
    s, d, _ = paths()
    base = f"https://{OWNER}.github.io/{REPO}/{s}/"
    data = load()
    open(os.path.join(ROOT, ".nojekyll"), "w").close()
    open(os.path.join(ROOT, "index.html"), "w").write("<!DOCTYPE html><title>.</title>")
    css = ("body{font:16px -apple-system,system-ui;margin:16px;max-width:640px}h1{font-size:22px}"
           "h2{font-size:16px;margin:22px 0 8px}section{border-bottom:1px solid #ddd;padding-bottom:14px}"
           ".row{display:flex;gap:8px}button{flex:1;font:600 15px system-ui;min-height:48px;border:0;"
           "border-radius:12px;background:#B4570F;color:#fff}button.c{background:#FFF1D6;color:#7a3b0a}"
           ".msg{color:#7a3b0a;margin:6px 0;min-height:1em}video{width:180px;border-radius:10px}"
           "pre{white-space:pre-wrap;background:#FFF8EA;padding:10px;border-radius:10px;font:14px system-ui}")
    out = [f"<!DOCTYPE html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
           f"<title>Stone to Bloom posts</title><style>{css}</style><h1>Stone to Bloom posts</h1>"
           "<p>Tap <b>Save video</b>, wait for it to say ready, tap it again, then choose <b>Save Video</b>. "
           "Then use the copy buttons in TikTok.</p>"]
    if not data["posts"]:
        out.append("<p><b>No videos waiting.</b> The next batch will appear here.</p>")
    for i, x in enumerate(data["posts"]):
        day = datetime.date.fromisoformat(x["date"]).strftime("%a %b %-d")
        e = html.escape
        out.append(
            f"<section><h2>{day} {e(x['slot'])} · {e(x['time'])} · {e(x['title'])}</h2>"
            f"<div class=row><button class=s data-i={i}>Save video</button>"
            f"<button class=c data-k=cap data-i={i}>Copy caption</button>"
            + (f"<button class=c data-k=pin data-i={i}>Copy pinned comment</button>" if x["pin"] else "")
            + f"</div><p class=msg id=m{i}></p><video src='{base}{x['file']}' controls playsinline preload=metadata></video>"
            f"<p><b>Caption</b></p><pre id=cap{i}>{e(x['caption'])}</pre>"
            + (f"<p><b>Pinned comment</b></p><pre id=pin{i}>{e(x['pin'])}</pre>" if x["pin"] else "")
            + "</section>")
    urls = json.dumps([base + x["file"] for x in data["posts"]])
    out.append("<script>{const D=" + urls + ";const F={};"
               "document.querySelectorAll('.s').forEach(b=>b.addEventListener('click',async()=>{const i=b.dataset.i,m=document.getElementById('m'+i);"
               "if(!F[i]){b.disabled=true;m.textContent='Loading video...';try{const r=await fetch(D[i]);const bl=await r.blob();"
               "F[i]=new File([bl],D[i].split('/').pop(),{type:'video/mp4'});b.textContent='Ready - tap to save';m.textContent='Video loaded. Tap the button again.'}"
               "catch(e){m.textContent='Could not load, check the connection.'}b.disabled=false;return}"
               "try{await navigator.share({files:[F[i]]});m.textContent='Done. Check Photos.'}catch(e){m.textContent='Share closed. Tap again to retry.'}}));"
               "document.querySelectorAll('.c').forEach(b=>b.addEventListener('click',async()=>{const i=b.dataset.i,m=document.getElementById('m'+i);"
               "try{await navigator.clipboard.writeText(document.getElementById(b.dataset.k+i).textContent);m.textContent='Copied.'}"
               "catch(e){m.textContent='Press and hold the text to copy it.'}}));}</script>")
    open(os.path.join(d, "index.html"), "w").write("".join(out))
    print("Page:", base)


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=ROOT, check=check)


def push(fresh=False):
    build()
    day = datetime.date.today().isoformat()
    if not fresh:
        git("add", "-A")
        git("commit", "-m", f"videos {day}", check=False)
        git("push")
        return
    # One commit holding only what's on the page now. Old videos leave the history, so the repo stays small.
    branch = subprocess.run(["git", "branch", "--show-current"], cwd=ROOT, capture_output=True, text=True).stdout.strip() or "main"
    git("checkout", "--orphan", "stb-fresh")
    git("add", "-A")
    git("commit", "-m", f"videos {day}")
    git("branch", "-D", branch, check=False)
    git("branch", "-m", branch)
    git("push", "--force", "origin", branch)
    git("reflog", "expire", "--expire=now", "--all", check=False)
    git("gc", "--prune=now", "--quiet", check=False)
    print("Pushed a fresh copy: only the current videos are on GitHub now. Pages updates in about a minute.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("add")
    a.add_argument("video"); a.add_argument("--date", required=True); a.add_argument("--slot", default="A")
    a.add_argument("--time", default=DEFAULT_TIME); a.add_argument("--title", required=True)
    a.add_argument("--caption", required=True); a.add_argument("--pin", default="")
    sp.add_parser("build"); sp.add_parser("clear")
    p = sp.add_parser("push"); p.add_argument("--fresh", action="store_true")
    args = ap.parse_args()
    {"add": lambda: add(args), "build": build, "clear": clear,
     "push": lambda: push(args.fresh)}[args.cmd]()
