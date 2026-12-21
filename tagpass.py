"""Facebook @-tag pass helper — the bot can't tag Pages (Meta strips API
mentions until the app passes Page Mentioning review), so a scheduled Claude
session adds the tags in David's Chrome through Business Suite "Edit reel".
Proven live 2026-12-04 on reel 2033862774666460 (Copperhead / Blonde Ambition /
Rural Route all became clickable links).

  python tagpass.py list            -> JSON list of posts still needing tags
  python tagpass.py mark DATE BRAND -> sets fb_tagged = DONE <today> on that row
  python tagpass.py skip DATE BRAND REASON -> sets fb_tagged = SKIP <reason>

Work comes from content_queue.csv: status POSTED, fb_page_tags not blank,
fb_tagged blank, date on/after START. The reel id comes from the POSTED line in
autopublish_log.txt. Names to type come from fb_tag_names.csv.
"""
import csv, json, re, sys, datetime
from pathlib import Path

HERE = Path(__file__).parent
START = "2026-11-01"
PAGE_ASSETS = {  # brand -> (asset_id, business_id, profile_id) for the Business Suite edit URL
    "DWR Music": ("113416904992248", "605294592526914", "100089887515900"),
}

def rows():
    with open(HERE / "content_queue.csv", encoding="utf-8") as fh:
        r = list(csv.DictReader(fh))
    return r

def save(rs):
    f = list(rs[0].keys())
    if "fb_tagged" not in f:
        f.insert(len(f) - 1, "fb_tagged")
    with open(HERE / "content_queue.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=f)
        w.writeheader()
        for x in rs:
            x.setdefault("fb_tagged", "")
            w.writerow(x)

def names():
    with open(HERE / "fb_tag_names.csv", encoding="utf-8") as fh:
        return {r["page_id"].strip(): r for r in csv.DictReader(fh)}

def reel_ids():
    """(brand, date) -> LIST of Facebook ids in the order they posted.
    2026-12-20 FIX: this used to keep only the last id per brand+date, so on a
    day with two DWR posts the tag pass edited one reel twice and never tagged
    the other. Rows posted after this fix carry fb_post_id and skip the log."""
    out = {}
    log = (HERE / "autopublish_log.txt").read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(r"POSTED \[([^\]]+)\] (\d{4}-\d\d-\d\d) \S+ -> FB(?:\(make\))?:([\d_]+)", log):
        vid = m.group(3).split("_")[-1]
        lst = out.setdefault((m.group(1), m.group(2)), [])
        if vid not in lst:
            lst.append(vid)
    return out

def caption_reel(r):
    """Match a row to its reel through the log's hand-tag lines, which carry the
    first 45 characters of the caption."""
    log = (HERE / "autopublish_log.txt").read_text(encoding="utf-8", errors="replace")
    head = re.escape(r["caption"][:45])
    m = None
    for m in re.finditer(r["date"] + r"\s+" + head + r"\.\.\.\s+https://www\.facebook\.com/(?:reel/|\d+/posts/)(\d+)", log):
        pass
    return m.group(1) if m else None

def row_reel(r, ids):
    if (r.get("fb_post_id") or "").strip():
        return r["fb_post_id"].strip()
    same_day = ids.get((r["brand"], r["date"]), [])
    if len(same_day) == 1:
        return same_day[0]
    return caption_reel(r)   # two posts that day: never guess

def todo():
    nm, ids, out = names(), reel_ids(), []
    for r in rows():
        if (r.get("status") or "").strip().upper() != "POSTED": continue
        if (r.get("fb_tagged") or "").strip(): continue
        if r["date"] < START or r["brand"] not in PAGE_ASSETS: continue
        tags = [t.strip() for t in re.split(r"[,;]", r.get("fb_page_tags") or "") if t.strip()]
        if not tags: continue
        vid = row_reel(r, ids)
        a, b, p = PAGE_ASSETS[r["brand"]]
        out.append({
            "date": r["date"], "brand": r["brand"], "caption_start": r["caption"][:60],
            "reel_id": vid,
            "reel_url": f"https://www.facebook.com/reel/{vid}" if vid else None,
            "edit_url": (f"https://business.facebook.com/latest/edit_composer/?asset_id={a}&business_id={b}"
                         f"&ir_qe_exposed=1&entry_point=biz_web_published_posts&profile_id={p}&video_id={vid}") if vid else None,
            "tags": [{"page_id": t, "type": nm.get(t, {}).get("type_after_at"), "pick": nm.get(t, {}).get("pick_exactly")} for t in tags],
            "mark_cmd": f'python tagpass.py mark {r["date"]} {r["brand"]} --starts "{r["caption"][:20]}"',
            "problem": None if vid and all(t in nm for t in tags) else ("no reel id in log" if not vid else "unknown page id - add it to fb_tag_names.csv"),
        })
    return out

def setflag(date, brand, val, starts=""):
    """starts = the start of the caption, to pick ONE row when two posted that day."""
    rs = rows(); hit = 0
    if not starts:
        twins = [r for r in rs if r["date"] == date and r["brand"] == brand
                 and (r.get("status") or "").upper() == "POSTED" and (r.get("fb_page_tags") or "").strip()]
        if len(twins) > 1:
            cmds = "\n".join(f'  python tagpass.py mark {date} {brand} --starts "{r["caption"][:20]}"' for r in twins)
            sys.exit(f"{len(twins)} posts went out for {brand} on {date}. Mark each one you tagged on its own:\n{cmds}")
    for r in rs:
        if starts and not r.get("caption", "").startswith(starts): continue
        if r["date"] == date and r["brand"] == brand and (r.get("status") or "").upper() == "POSTED":
            r["fb_tagged"] = val; hit += 1
    if not hit: sys.exit(f"no POSTED row for {brand} {date}")
    save(rs); print(f"{brand} {date}: fb_tagged = {val}")

if __name__ == "__main__":
    a = sys.argv[1:]
    today = datetime.date.today().isoformat()
    if not a or a[0] == "list": print(json.dumps(todo(), indent=1))
    elif a[0] == "mark":   # mark DATE BRAND [--starts "caption start"]
        st = ""
        if "--starts" in a: i = a.index("--starts"); st = a[i+1]; a = a[:i]
        setflag(a[1], " ".join(a[2:]) or "DWR Music", f"DONE {today}", st)
    elif a[0] == "skip": setflag(a[1], a[2], "SKIP " + " ".join(a[3:]))
