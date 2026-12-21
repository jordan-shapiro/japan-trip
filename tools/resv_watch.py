"""Tokyo top-restaurant watcher: TableCheck (exact, party of 4) + Pocket Concierge (open dates) + SevenRooms (exact, party of 4).
Pushes to the phone via ntfy and logs each alert as a GitHub issue (to avoid repeats)."""
import json, os, re, time, urllib.request
from datetime import datetime, timezone, timedelta
from playwright.sync_api import sync_playwright

W = json.load(open(os.path.join(os.path.dirname(__file__), "watchlist.json")))
JST = timezone(timedelta(hours=9))
MAIN_END = datetime(2026, 12, 28, 18, 0, tzinfo=JST)     # TableCheck + Pocket Concierge stop after Dec 28 6 PM in Tokyo
END = datetime(2026, 12, 29, 13, 30, tzinfo=JST)         # SevenRooms goes on for Dec 29 lunch
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
API = "https://api.github.com/repos/" + os.environ.get("REPO", "")
HDR = {"Authorization": "Bearer " + os.environ.get("GH_TOKEN", ""), "Accept": "application/vnd.github+json"}
DRY = os.environ.get("DRY") == "true"
PARTY = W["party"]

def gh(method, path, data=None):
    req = urllib.request.Request(API + path, method=method, headers=HDR, data=json.dumps(data).encode() if data else None)
    return json.loads(urllib.request.urlopen(req, timeout=30).read() or b"null")

def push(title, body, url, prio="5"):
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic: print("  (no NTFY_TOPIC; push skipped)"); return
    hdr = {"Title": title.encode("utf-8"), "Priority": prio, "Tags": "sushi", "Click": url}
    try:
        urllib.request.urlopen(urllib.request.Request("https://ntfy.sh/" + topic, data=body.encode("utf-8"), headers=hdr, method="POST"), timeout=20)
        print("  push sent")
    except Exception as e: print("  push failed:", e)

_recent = None
def recent_titles():
    global _recent
    if _recent is None:
        since = datetime.now(timezone.utc) - timedelta(hours=12); _recent = set()
        for i in gh("GET", "/issues?state=all&per_page=100&labels=table-alert"):
            if datetime.fromisoformat(i["created_at"].replace("Z", "+00:00")) > since: _recent.add(i["title"])
    return _recent

def alert(title, body, url, again=False):
    """again=True: the table was seen gone since the last alert, so alert even inside the 12h quiet period."""
    print("ALERT:", title)
    if DRY: return
    if title in recent_titles() and not again: print("  already alerted in the last 12h"); return
    gh("POST", "/issues", {"title": title, "body": body + "\n\nBook: " + url, "labels": ["table-alert"]})
    recent_titles().add(title)
    push(title, body, url)

def hm(s): h, m = s.split(":"); return int(h) * 3600 + int(m) * 60

def check_tablecheck(ctx, r):
    pg = ctx.new_page(); found = []
    try:
        url = f"https://www.tablecheck.com/en/shops/{r['slug']}/reserve?num_people={PARTY}&start_date=2026-12-25"
        resp = pg.goto(url, wait_until="domcontentloaded", timeout=45000)
        if not resp or resp.status >= 400: print(f"  {r['name']}: page {resp.status if resp else '?'}"); return found
        tok = pg.evaluate("document.querySelector('meta[name=csrf-token]')?.content")
        data = {}
        for start in sorted({w["date"] for w in W["windows"]}):
            q = (f"/en/shops/{r['slug']}/available/timetable?authenticity_token={tok}"
                 f"&reservation%5Bnum_people_adult%5D={PARTY}&reservation%5Bstart_date%5D={start}")
            j = pg.evaluate("async (u)=>{const x=await fetch(u,{headers:{'X-Requested-With':'XMLHttpRequest','Accept':'application/json'}});return x.ok?await x.json():{err:x.status}}", q)
            if "err" in j: print(f"  {r['name']}: timetable {j['err']}"); continue
            data.update((j.get("data") or {}).get("slots") or {})
        for w in W["windows"]:
            for ts, s in (data.get(w["date"]) or {}).items():
                if s.get("available") and hm(w["from"]) <= s.get("seconds", -1) <= hm(w["to"]):
                    t = s["seconds"]; found.append((w, f"{t//3600}:{t%3600//60:02d}"))
        n_slots = sum(len(data.get(w['date']) or {}) for w in W['windows'])
        print(f"  {r['name']}: {len(found)} open of {n_slots} slots seen")
    except Exception as e: print(f"  {r['name']}: error {e.__class__.__name__}: {str(e)[:120]}")
    finally: pg.close()
    return found

PC_Q = ("query AvailabilitySearch($venueId: ID!, $date: ISO8601Date!) { availabilitySearch(venueId: $venueId, date: $date) {"
        " ... on ReservableAvailability { startTime seatingType maxPartySize minPartySize course { name costPerGuest serviceType } __typename }"
        " ... on WaitlistableAvailability { startTime maxPartySize minPartySize __typename } __typename } }")
def check_pocket(pg, r):
    """Only real, bookable slots that seat exactly our party inside a watch window (waitlist-only slots are ignored)."""
    found = []
    for d in sorted({w["date"] for w in W["windows"]}):
        try:
            j = pg.evaluate("async (b)=>{const x=await fetch('/graphql',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(b)});return await x.json()}",
                            {"operationName": "AvailabilitySearch", "variables": {"venueId": r["id"], "date": d}, "query": PC_Q})
            for a in (j.get("data") or {}).get("availabilitySearch") or []:
                if a.get("__typename") != "ReservableAvailability": continue
                if not (a.get("minPartySize", 99) <= PARTY <= a.get("maxPartySize", 0)): continue
                t = a["startTime"][11:16]; secs = hm(t)
                for w in W["windows"]:
                    if w["date"] == d and hm(w["from"]) <= secs <= hm(w["to"]):
                        c = a.get("course") or {}
                        found.append((w, t, f"{c.get('name','').strip()[:50]}, ¥{c.get('costPerGuest','?'):,}/person" if isinstance(c.get('costPerGuest'), int) else c.get('name','')))
        except Exception as e:
            print(f"  {r['name']} {d}: error {e.__class__.__name__}: {str(e)[:120]}")
        time.sleep(0.7)
    print(f"  {r['name']}: {len(found)} bookable slots for {PARTY} in windows")
    return found

SR = "https://www.sevenrooms.com"
SR_JS = "async (u)=>{const x=await fetch(u);return x.ok?await x.json():{err:x.status}}"
_sr_page = None; _sr_gone = {}; _sr_fails = 0
def sr_open(browser, venue):
    global _sr_page
    if _sr_page: _sr_page.context.close(); _sr_page = None
    pg = browser.new_context(locale="en-US").new_page()
    resp = pg.goto(f"{SR}/explore/{venue}/reservations/create/search?tracking=mo-com", wait_until="domcontentloaded", timeout=45000)
    if not resp or resp.status >= 400: pg.context.close(); raise RuntimeError(f"page {resp.status if resp else '?'}")
    _sr_page = pg

def sr_get(path):
    j = _sr_page.evaluate(SR_JS, "/api-yoa/availability/" + path)
    if "err" in j or "availability" not in (j.get("data") or {}): raise RuntimeError(f"no availability data ({j.get('err', 'empty')})")
    time.sleep(0.7)
    return j["data"]["availability"]

def sr_times(venue, day, exp=""):
    """Bookable start times only: type 'book' is a real table, 'request' is full or waitlist-only."""
    av = sr_get(f"ng/widget/range?venue={venue}&time_slot=ALL&party_size={PARTY}&halo_size_interval=100&start_date={day}&num_days=1"
                f"&channel=SEVENROOMS_WIDGET&include_pdr=false" + (f"&experience_id={exp}" if exp else ""))
    if not av.get(day): raise RuntimeError(f"no slots listed for {day}")
    n = 0; out = set()
    for shift in av[day]:
        for s in shift.get("times", []):
            n += 1
            if s.get("type") == "book": out.add(s["time_iso"][11:16])
    return out, n

def check_sevenrooms(r):
    """{label: (times, url)} for open tables; raises if the site can't be read, so a failure never looks like 'full'."""
    v, fest, now, found, seen = r["venue"], r.get("festive"), datetime.now(JST), {}, 0
    wins = [w for w in r["windows"] if datetime.fromisoformat(f"{w['date']}T{w['to']}:00+09:00") > now]
    for day in sorted({w["date"] for w in wins}):
        url = f"{SR}/explore/{v}/reservations/create/search?tracking=mo-com&date={day}&party_size={PARTY}&start_time=ALL"
        times, n = sr_times(v, day); seen += n
        if fest and day in fest["dates"]:            # served in the K'shiki dining room, sold as an 'experience': 0 none, 1 full, 2 bookable
            days = sr_get(f"experience/dates?venue={v}&start_date={day}&experience_id={fest['slug']}")
            if (days.get(day) or {}).get(str(PARTY)) == 2:
                more, _ = sr_times(v, day, fest["slug"])
                url = f"{SR}/experiences/{v}/{fest['slug']}"
                times |= more
                if not times:
                    found[f"{fmt_day(day)} (time on the page)"] = (["time shown on the booking page"], url); continue
        for w in wins:
            ok = sorted(t for t in times if w["date"] == day and hm(w["from"]) <= hm(t) <= hm(w["to"])
                        and datetime.fromisoformat(f"{day}T{t}:00+09:00") > now)
            if ok: found[w["label"]] = (ok, url)
    print(f"  {r['name']}: {len(found)} open windows of {len(wins)} ({seen} slots read)")
    return found

def sevenrooms_pass(browser):
    global _sr_fails
    for r in W.get("sevenrooms", []):
        try:
            if not _sr_page or _sr_fails: sr_open(browser, r["venue"])
            hits = check_sevenrooms(r); _sr_fails = 0
        except Exception as e:
            _sr_fails += 1; print(f"  {r['name']}: could not read SevenRooms ({_sr_fails} in a row): {str(e)[:120]}")
            if _sr_fails == 10:
                alert(f"Watcher problem: {r['name']}", f"The table watcher hasn't been able to read {r['name']}'s booking page for about 30 minutes. Check it by hand for now.",
                      f"{SR}/explore/{r['venue']}/reservations/create/search?tracking=mo-com")
            continue
        labels = {w["label"] for w in r["windows"]} | set(hits) | set(_sr_gone)
        for label in labels:
            if label not in hits: _sr_gone[label] = True; continue
            times, url = hits[label]
            alert(f"Table for {PARTY}: {r['name']}, {label}",
                  f"{r['name']} has a table for {PARTY} on {label}: {', '.join(times)}. Goes within minutes. {r['kids']}. Check the cancellation terms before you pay.",
                  url, again=_sr_gone.pop(label, False))

def fmt_day(d): return datetime.strptime(d, "%Y-%m-%d").strftime("%a %b %-d")

def one_pass(ctx, pcpage):
    print(datetime.now(JST).strftime("%m-%d %H:%M JST"), "checking")
    for r in W["tablecheck"]:
        hits = check_tablecheck(ctx, r)
        by = {}
        for w, t in hits: by.setdefault(w["label"], []).append(t)
        for label, times in by.items():
            day = next(w["date"] for w in W["windows"] if w["label"] == label)
            alert(f"Table for {PARTY}: {r['name']}, {label}",
                  f"{r['name']} has a table for {PARTY} on {label}: {', '.join(sorted(times))} (TableCheck). {r['kids']}. ({r['source']})",
                  f"https://www.tablecheck.com/en/shops/{r['slug']}/reserve?num_people={PARTY}&start_date={day}")
        time.sleep(2)
    for r in W["pocket"]:
        by = {}
        for w, t, course in check_pocket(pcpage, r): by.setdefault(w["label"], []).append(f"{t} ({course})")
        for label, items in by.items():
            alert(f"Table for {PARTY}: {r['name']}, {label}",
                  f"{r['name']} has a table for {PARTY} on {label}: {'; '.join(sorted(set(items)))} (Pocket Concierge). {r['kids']}. ({r['source']})",
                  f"https://pocket-concierge.jp/en/restaurants/{r['id']}")

def main():
    test = os.environ.get("TEST") == "true"
    with sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(user_agent=UA, locale="en-US")
        pc = ctx.new_page(); pc.goto("https://pocket-concierge.jp/en/restaurants", wait_until="domcontentloaded", timeout=60000)
        if test:
            one_pass(ctx, pc); sevenrooms_pass(b)
            if _sr_fails: raise SystemExit("SevenRooms could not be read")
            if not DRY:
                push("TEST: Tokyo table watcher is on", f"Watching {len(W['tablecheck'])} TableCheck and {len(W['pocket'])} Pocket Concierge restaurants for Dec 25, 26 and 28, plus The Pizza Bar on 38th for Dec 25, 26, 28 and 29. If you see this, alerts work.",
                     "https://github.com/" + os.environ.get("REPO", "") + "/actions", prio="3")
            return
        stop = min(END, datetime.now(JST) + timedelta(minutes=320))
        while datetime.now(JST) < stop:
            if datetime.now(JST) < MAIN_END:
                try: one_pass(ctx, pc)
                except Exception as e: print("pass failed:", e)
            for _ in range(4):                                # SevenRooms tables go fast: look about every 2.5 minutes
                try: sevenrooms_pass(b)
                except Exception as e: print("SevenRooms pass failed:", e)
                if datetime.now(JST) >= stop: break           # finish well inside the job's 340-minute limit
                time.sleep(150)
        b.close()
    print("Done for this run.")

if __name__ == "__main__":
    main()
