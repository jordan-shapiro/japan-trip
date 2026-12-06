import json, re
from playwright.sync_api import sync_playwright
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
NAMES=["らいもん","かさ原","たきや","島津","星野","松川","しのはら","一幸","天本","あらい","三谷","さいとう","すぎた","さわ田","茶禅華","蒼","アカ","にい留","楠","なんば","明寂","薪鳥","MAZ","なかはら","元吉","はとう","浅家","鳥しき","SEZANNE","Quintessence","カンテサンス","石かわ","YORONIKU","Narisawa","傳","SUGALABO","龍吟","Sazenka","Ishikawa","Nitome","Motoyoshi","Myojaku"]
Q=None
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(user_agent=UA, locale="en-US")
    pg=ctx.new_page(); cap={}
    def onreq(r):
        if r.url.endswith("/graphql") and r.post_data and "searchVenues" in r.post_data: cap["q"]=json.loads(r.post_data)
    pg.on("request", onreq)
    pg.goto("https://pocket-concierge.jp/en/restaurants?keyword=Sazenka",wait_until="networkidle",timeout=60000)
    q=cap["q"]; print("query len",len(q["query"]))
    seen={}
    for n in NAMES:
        v=dict(q["variables"]); v["keyword"]=n
        res=pg.evaluate("""async (body)=>{const r=await fetch('/graphql',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});return await r.json()}""", {"operationName":"searchVenues","variables":v,"query":q["query"]})
        try:
            items=res["data"]["venuesSearch"]["venues"] if "venues" in res["data"]["venuesSearch"] else res["data"]["venuesSearch"]
        except Exception: items=res
        out=[]
        if isinstance(items,list):
            for it in items[:5]:
                if it.get("address",{}).get("prefecture",{}).get("name") in ("Tokyo","東京都"):
                    out.append((it.get("id"),it.get("name")))
        else:
            out=str(res)[:300]
        print("PC",n,"->",out)
    # venue page network for availability
    vid=None
    pg2=ctx.new_page(); ops=[]
    pg2.on("request", lambda r: ops.append(r.post_data[:900]) if r.url.endswith("/graphql") and r.post_data else None)
    pg2.goto("https://pocket-concierge.jp/en/restaurants/245930",wait_until="networkidle",timeout=60000); pg2.wait_for_timeout(2000)
    print("venue page title:",pg2.title())
    for o in ops:
        m=re.search(r'"operationName":"(\w+)"',o); print("OP",m.group(1) if m else "?", o[:500])
    b.close()
