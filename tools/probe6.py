import json, re
from playwright.sync_api import sync_playwright
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(user_agent=UA, locale="en-US")
    for vid in ["244246","243674"]:
        pg=ctx.new_page(); ops=[]; resps={}
        pg.on("request", lambda r: ops.append(r.post_data) if r.url.endswith("/graphql") and r.post_data else None)
        def onr(r):
            if r.url.endswith("/graphql"):
                try: resps[json.loads(r.request.post_data)["operationName"]]=r.json()
                except Exception: pass
        pg.on("response", onr)
        pg.goto(f"https://pocket-concierge.jp/en/restaurants/{vid}",wait_until="networkidle",timeout=60000); pg.wait_for_timeout(2500)
        print("=====",vid, pg.title())
        t=pg.inner_text("body"); print("TEXT:", t[:2500].replace("\n"," | "))
        for k in ("InitialVenuePage","PartialVenueWithCourses","VenueAvailabilityCalendar"):
            print("RESP",k, json.dumps(resps.get(k),ensure_ascii=False)[:2500])
        # try clicking a date cell for 28 / 25 and capture new ops
        n0=len(ops)
        for label in ["28","25"]:
            try:
                el=pg.get_by_text(re.compile(r"^"+label+r"$")).first; el.click(timeout=4000); pg.wait_for_timeout(2500)
                print("clicked",label)
            except Exception as e: print("click fail",label,str(e)[:80])
        for o in ops[n0:]:
            print("NEWOP", o[:1500])
        for k,v in resps.items():
            if k not in ("InitialVenuePage","PartialVenueWithCourses","VenueAvailabilityCalendar","user","siteNotifications","MarketingContent"):
                print("NEWRESP",k,json.dumps(v,ensure_ascii=False)[:1500])
        pg.close()
    b.close()
