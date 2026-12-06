import json, re
from playwright.sync_api import sync_playwright
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(user_agent=UA, locale="en-US")
    pg=ctx.new_page(); bodies=[]
    pg.on("request", lambda r: bodies.append(r.post_data) if r.url.endswith("/graphql") and r.post_data and "AvailabilitySearch" in r.post_data else None)
    pg.goto("https://pocket-concierge.jp/en/restaurants/244246",wait_until="networkidle",timeout=60000); pg.wait_for_timeout(2000)
    q=json.loads(bodies[0]); print("VARS", json.dumps(q["variables"])); print("QUERY", q["query"][:3000])
    for vid,d in [("244246","2026-12-28"),("243674","2026-12-25"),("244896","2026-12-26")]:
        v=dict(q["variables"]); 
        for k in list(v):
            if re.search(r"(?i)venue|id$",k): v[k]=vid
            if re.search(r"(?i)date|from|start",k) and isinstance(v[k],str): v[k]=d
        print("TRY",vid,d,json.dumps(v))
        j=pg.evaluate("async (b)=>{const x=await fetch('/graphql',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(b)});return await x.json()}",{"operationName":"AvailabilitySearch","variables":v,"query":q["query"]})
        arr=(j.get("data") or {}).get("availabilitySearch") or []
        print(" n=",len(arr), "errors", j.get("errors"))
        for a in arr[:40]:
            if a["startTime"].startswith(d): print("  ",a["startTime"],a["seatingType"],a["minPartySize"],"-",a["maxPartySize"],a["course"]["serviceType"],a["course"]["costPerGuest"],a["course"]["name"][:40])
    b.close()
