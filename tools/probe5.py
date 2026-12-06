import json, re
from playwright.sync_api import sync_playwright
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(user_agent=UA, locale="en-US")
    # 1) TableCheck portal search
    pg=ctx.new_page(); xs=[]
    pg.on("response", lambda r: xs.append(r) if r.request.resource_type in ("xhr","fetch") and "tablecheck" in r.url and "umami" not in r.url else None)
    pg.goto("https://www.tablecheck.com/en/japan",wait_until="networkidle",timeout=60000)
    inp=pg.query_selector("input[type=search], input[placeholder*='earch'], input[name*='keyword'], input[type=text]")
    print("TC input:", inp.get_attribute("placeholder") if inp else None)
    if inp:
        inp.click(); inp.type("Sazenka", delay=80); pg.wait_for_timeout(3000); pg.keyboard.press("Enter"); pg.wait_for_timeout(5000)
    print("TC url now:", pg.url)
    for r in xs[-15:]:
        try: body=r.text()[:300]
        except Exception: body="?"
        print("TCX", r.request.method, r.url[:250], "|", body.replace("\n"," ")[:300])
    # 2) Pocket Concierge ids
    pc=ctx.new_page(); cap={}
    pc.on("request", lambda r: cap.setdefault("q", json.loads(r.post_data)) if r.url.endswith("/graphql") and r.post_data and "searchVenues" in r.post_data else None)
    pc.goto("https://pocket-concierge.jp/en/restaurants?keyword=Sazenka",wait_until="networkidle",timeout=60000)
    q=cap["q"]
    ids={}
    for n in ["Sazenka","Narisawa","YORONIKU","Quintessence","MAZ","Florilege","Esquisse","Ryugin","Crony","Sezanne","Kohaku","Den","Sugalabo","Ishikawa","Tempura","Sushi"]:
        v=dict(q["variables"]); v["keyword"]=n
        res=pc.evaluate("""async (body)=>{const r=await fetch('/graphql',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});return await r.json()}""", {"operationName":"searchVenues","variables":v,"query":q["query"]})
        col=res["data"]["venuesSearch"]["collection"]
        out=[(c["id"],c["name"],c["address"]["prefecture"]["name"]) for c in col if c["address"]["prefecture"]["name"]=="Tokyo"][:6]
        print("PCID",n,out)
        if out and n in("Sazenka",): ids[n]=out[0][0]
    # 3) PC venue page ops for availability
    vid=ids.get("Sazenka")
    v2=ctx.new_page(); ops=[]
    v2.on("request", lambda r: ops.append(r.post_data) if r.url.endswith("/graphql") and r.post_data else None)
    v2.goto(f"https://pocket-concierge.jp/en/restaurants/{vid}?date=2026-12-26&partySize=4",wait_until="networkidle",timeout=60000); v2.wait_for_timeout(3000)
    print("PC venue text:", v2.inner_text("body")[:1500].replace("\n"," | "))
    for o in ops:
        m=re.search(r'"operationName":"(\w+)"',o); vs=re.search(r'"variables":(\{[^}]*\})',o)
        print("PCOP",m.group(1) if m else "?", vs.group(1) if vs else "")
        if m and re.search(r"(?i)avail|calendar|slot|vacan|seat",m.group(1)): print("   FULL:",o[:1800])
    b.close()
