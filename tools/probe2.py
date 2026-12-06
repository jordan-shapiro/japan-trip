import json, re
from playwright.sync_api import sync_playwright
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
with sync_playwright() as p:
    b=p.chromium.launch()
    ctx=b.new_context(user_agent=UA, locale="ja-JP")
    def visit(name,url,wait=6000):
        pg=ctx.new_page(); reqs=[]
        pg.on("request", lambda r: reqs.append((r.resource_type, r.method, r.url)) if r.resource_type in ("xhr","fetch") else None)
        try:
            resp=pg.goto(url,wait_until="domcontentloaded",timeout=45000); pg.wait_for_timeout(wait)
            t=pg.inner_text("body")[:600].replace("\n"," ")
            print("==",name,resp.status if resp else None,"|",pg.title()[:80]); print("   text:",t[:400])
        except Exception as e: print("==",name,"ERR",e)
        for r in reqs[:40]:
            if not re.search(r"google|doubleclick|facebook|criteo|yahoo|analytics|sentry|datadog|clarity|tiktok|line\.me|twitter|hotjar",r[2]): print("   ",r[1],r[2][:220])
        pg.close()
    visit("tc-sezanne","https://www.tablecheck.com/en/shops/fourseasons-tokyo-sezanne/reserve?num_people=4&start_date=2026-12-26")
    visit("tc-sazenka","https://www.tablecheck.com/en/shops/sazenka/reserve?num_people=4&start_date=2026-12-26")
    visit("tabelog-sazenka","https://tabelog.com/tokyo/A1307/A130703/13205298/")
    visit("omakase-ishikawa","https://omakase.in/r/is658812")
    visit("ikyu-sazenka","https://restaurant.ikyu.com/109091/")
    visit("pocket","https://pocket-concierge.jp/en/restaurants/")
    b.close()
