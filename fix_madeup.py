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
        if "error" in r:
            print("ERROR", r["error"]); return
        for x in r.get("data", []):
            yield x
        url = (r.get("paging") or {}).get("next"); params = None


pt = requests.get(f"{B}/{PAGE}", params={"fields": "access_token", "access_token": T}, timeout=60).json().get("access_token") or T
ig = (requests.get(f"{B}/{PAGE}", params={"fields": "instagram_business_account", "access_token": pt}, timeout=60).json().get("instagram_business_account") or {}).get("id")
print("DRY RUN" if DRY else "LIVE RUN", "| IG account", ig)

fb_done = fb_fail = 0
for v in pages(f"{B}/{PAGE}/video_reels", {"fields": "id,description,created_time,permalink_url", "limit": 100, "access_token": pt}):
    d = v.get("description") or ""
    n = fix(d)
    if n == d:
        continue
    print(f"\nFB {v['id']} {v.get('created_time','')[:10]} {v.get('permalink_url','')}")
    print("  OLD:", d[:300].replace("\n", " / "))
    print("  NEW:", n[:300].replace("\n", " / "))
    if not DRY:
        r = requests.post(f"{B}/{v['id']}", data={"description": n, "access_token": pt}, timeout=60)
        ok = r.ok and "error" not in r.text
        print("  ->", r.status_code, r.text[:200])
        if ok:
            back = requests.get(f"{B}/{v['id']}", params={"fields": "description", "access_token": pt}, timeout=60).json().get("description", "")
            print("  READ BACK matches:", back == n)
            fb_done += back == n
        else:
            fb_fail += 1

ig_done, ig_manual = 0, []
if ig:
    for m in pages(f"{B}/{ig}/media", {"fields": "id,caption,timestamp,permalink", "limit": 100, "access_token": pt}):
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

print(f"\nSUMMARY: FB fixed+verified {fb_done}, FB failed {fb_fail}, IG fixed+verified {ig_done}, IG needing hand edit {len(ig_manual)}")
for p, n in ig_manual:
    print("IG-MANUAL", p, "||", n)
