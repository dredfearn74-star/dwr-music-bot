"""Remove made-up lines from already-posted DWR Music captions (David, 9-10 Dec 2026).
Rule: nothing invented - no crowd reactions, demand, backstory or feelings David didn't state.
Facebook reels: description edited through the Graph API (other text kept exactly).
Instagram: caption edit attempted through the API; anything it refuses is listed for a by-hand edit.
DRY=1 (default) only prints what would change.
"""
import os, re, requests

T = os.environ["META_TOKEN"]
PAGE = "113416904992248"
B = "https://graph.facebook.com/v23.0"
DRY = os.environ.get("DRY", "1") != "0"

# exact invented phrases -> replacement ("" = remove). Longest first.
CUTS = [
    (" Another piece of this one, because it keeps getting asked for.", ""),
    (" I wrote this one a few years back and it still hits.", ""),
    ("Thanks to Amanda and everybody who came out and sat in for this one.", "Thanks to Amanda for having me."),
    (" Thanks to everybody who stopped walking and listened.", ""),
    (" Thanks to everybody at the open mic who got loud for it.", ""),
    (" Thanks to everybody who got loud for it.", ""),
    (" That room showed up.", ""),
    (" I wrote this one to move a room.", " I wrote this one."),
    (" Big room, good people, cold beer.", ""),
    (" Wrote this one a while back and it still gets me.", ""),
    (" Playing originals for people buying tomatoes is its own kind of fun.", ""),
    (" One guy, one guitar, a market full of people.", " One guy, one guitar."),
    (" She carried this one.", ""),
    (" - the part I had the most fun with", ""),
    (" - the transition I had the most fun with all morning", ""),
    (" One guitar, one room, and a whole lot of fun.", " One guitar."),
    ("Originals I mean and a few covers nobody expects.", "Originals and covers."),
    ("Originals and a few covers nobody expects.", "Originals and covers."),
]


def fix(text):
    new = text or ""
    for a, b in CUTS:
        new = new.replace(a, b)
    return new


def pages(url, params):
    while url:
        r = requests.get(url, params=params, timeout=60).json()
        if "error" in r and params and params.get("limit", 0) > 5:
            params = dict(params, limit=5); continue
        if "error" in r:
            print("ERROR", url[:80], r["error"]); return
        for x in r.get("data", []):
            yield x
        url = (r.get("paging") or {}).get("next"); params = None


pt = requests.get(f"{B}/{PAGE}", params={"fields": "access_token", "access_token": T}, timeout=60).json().get("access_token") or T
ig = (requests.get(f"{B}/{PAGE}", params={"fields": "instagram_business_account", "access_token": pt}, timeout=60).json().get("instagram_business_account") or {}).get("id")
print("DRY RUN" if DRY else "LIVE RUN", "| IG account", ig)

fb_done = fb_fail = 0
fb_manual = []
seen = set()
def fb_items():
    for edge in ("video_reels", "videos"):
        for v in pages(f"{B}/{PAGE}/{edge}", {"fields": "id,description,created_time,permalink_url", "limit": 25, "access_token": pt}):
            if v["id"] not in seen:
                seen.add(v["id"]); yield v
for v in fb_items():
    d = v.get("description") or ""
    n = fix(d)
    if n == d:
        continue
    print(f"\nFB {v['id']} {v.get('created_time','')[:10]} {v.get('permalink_url','')}")
    print("  OLD:", d[:300].replace("\n", " / "))
    print("  NEW:", n[:300].replace("\n", " / "))
    tail = d.rsplit("#", 1)[-1]
    if "\n" in tail.strip():  # hand-added page tags sit on a last line; an API write would flatten them
        fb_manual.append((v.get("permalink_url"), n)); print("  -> HAS PAGE TAGS: hand edit in Business Suite"); continue
    if not DRY:
        r = requests.post(f"{B}/{v['id']}", data={"description": n, "access_token": pt}, timeout=60)
        print("  ->", r.status_code, r.text[:200])
        back = requests.get(f"{B}/{v['id']}", params={"fields": "description", "access_token": pt}, timeout=60).json().get("description", "")
        if back == n:
            fb_done += 1; print("  READ BACK matches: True")
        else:
            fb_fail += 1; fb_manual.append((v.get("permalink_url"), n))

# Facebook feed posts (the Make route posts reels as page posts; also photo posts like the Bevy's promos)
for p in pages(f"{B}/{PAGE}/published_posts", {"fields": "id,message,created_time,permalink_url,message_tags", "limit": 10, "access_token": pt}):
    d = p.get("message") or ""
    n = fix(d)
    if n == d:
        continue
    print(f"\nFBPOST {p['id']} {p.get('created_time','')[:10]} {p.get('permalink_url','')}")
    print("  OLD:", d[:300].replace("\n", " / "))
    print("  NEW:", n[:300].replace("\n", " / "))
    if p.get("message_tags"):
        fb_manual.append((p.get("permalink_url"), n)); print("  -> HAS PAGE TAGS: hand edit"); continue
    if not DRY:
        r = requests.post(f"{B}/{p['id']}", data={"message": n, "access_token": pt}, timeout=60)
        print("  ->", r.status_code, r.text[:200])
        back = requests.get(f"{B}/{p['id']}", params={"fields": "message", "access_token": pt}, timeout=60).json().get("message", "")
        if back == n:
            fb_done += 1; print("  READ BACK matches: True")
        else:
            fb_manual.append((p.get("permalink_url"), n))

ig_done, ig_manual = 0, []
if ig and os.environ.get("SKIP_IG") != "1":
    for m in pages(f"{B}/{ig}/media", {"fields": "id,caption,timestamp,permalink", "limit": 25, "access_token": pt}):
        c = m.get("caption") or ""
        n = fix(c)
        if n == c:
            continue
        print(f"\nIG {m['id']} {m.get('timestamp','')[:10]} {m.get('permalink','')}")
        print("  OLD:", c[:300].replace("\n", " / "))
        print("  NEW:", n[:300].replace("\n", " / "))
        if not DRY:
            r = requests.post(f"{B}/{m['id']}", data={"caption": n, "access_token": pt}, timeout=60)
            print("  ->", r.status_code, r.text[:200])
            back = requests.get(f"{B}/{m['id']}", params={"fields": "caption", "access_token": pt}, timeout=60).json().get("caption", "")
            if back == n:
                ig_done += 1; print("  READ BACK matches: True")
            else:
                ig_manual.append((m.get("permalink"), n))

print(f"\nSUMMARY: FB fixed+verified {fb_done}, FB needing hand edit {len(fb_manual)}, IG fixed+verified {ig_done}, IG needing hand edit {len(ig_manual)}")
for p, n in fb_manual:
    print("FB-MANUAL", p, "||", n)
for p, n in ig_manual:
    print("IG-MANUAL", p, "||", n)
