import json, re, urllib.parse
from playwright.sync_api import sync_playwright
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
NAMES=["Raimon 赤坂 らいもん","Kasahara かさ原","Takiya たきや","Shimazu 島津","Shimbashi Hoshino 新ばし 星野","Matsukawa 松川","Ginza Shinohara 銀座 しのはら","Ikko 鮨 一幸","Amamoto 天本","Arai 鮨 あらい","Mitani 三谷","Tempura Nitome 天ぷら にい留","Kusunoki 楠","Sushi Namba 鮨 なんば","Myojaku 明寂","Makitori Shinkobe 牧と神戸","MAZ","Sumibi Yakiniku Nakahara 炭火焼肉 なかはら","Tempura Motoyoshi 元吉","Hatou はとう","Sangubashi Asaya 参宮橋 浅家","Tori-Shiki 鳥しき","Narisawa","Sugalabo","Den 傳"]
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(user_agent=UA, locale="en-US")
    pg=ctx.new_page(); got={}
    def onresp(r):
        if "available/timetable" in r.url:
            try: got[r.url]=r.json()
            except Exception as e: got[r.url]=str(e)
    pg.on("response", onresp)
    pg.goto("https://www.tablecheck.com/en/shops/sazenka/reserve?num_people=4&start_date=2026-12-26",wait_until="networkidle",timeout=60000); pg.wait_for_timeout(3000)
    for u,j in got.items():
        print("URL:",urllib.parse.unquote(u)); print("JSON:",json.dumps(j,ensure_ascii=False)[:2500])
    # try direct request with ctx (cookies) for other dates
    tok=pg.evaluate("document.querySelector('meta[name=csrf-token]')?.content")
    print("csrf",bool(tok))
    # TableCheck search
    for n in NAMES:
        q=n.split(" ")[0] if n[0].isascii() else n
        for qq in [n.split(" ",1)[-1] if not n.isascii() else n, n.split(" ")[0]]:
            pass
        s=ctx.new_page()
        try:
            s.goto("https://www.tablecheck.com/en/japan?keyword="+urllib.parse.quote(n.split(" ")[-1] if not n.isascii() else n),wait_until="domcontentloaded",timeout=30000); s.wait_for_timeout(2500)
            links=s.eval_on_selector_all("a[href*='/shops/'],a[href^='/en/']","els=>els.map(e=>e.getAttribute('href')+' | '+e.innerText.slice(0,40).replace(/\\n/g,' '))")
            links=[l for l in links if re.search(r"/en/[a-z0-9\-]+$|/shops/",l.split(' | ')[0])][:6]
            print("TC search",n,"->",links)
        except Exception as e: print("TC search",n,"ERR",e)
        s.close()
    # Pocket concierge: capture graphql bodies on a search
    pc=ctx.new_page(); bodies=[]
    pc.on("request", lambda r: bodies.append(r.post_data) if r.url.endswith("/graphql") else None)
    pc.goto("https://pocket-concierge.jp/en/restaurants?keyword=Sazenka",wait_until="networkidle",timeout=60000); pc.wait_for_timeout(2000)
    print("PC text:", pc.inner_text("body")[:800].replace("\n"," | "))
    for bd in bodies[:8]: print("PC GQL:", (bd or "")[:700])
    b.close()
