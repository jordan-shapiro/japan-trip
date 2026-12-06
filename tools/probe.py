import re, urllib.request, json, html
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
def get(u, hdr=None):
    h={"User-Agent":UA,"Accept-Language":"ja,en;q=0.8"}; h.update(hdr or {})
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=25)
        return r.status, r.read().decode("utf-8","replace")
    except Exception as e:
        return getattr(e,"code",0), str(e)
TAB={"aca":"/tokyo/A1302/A130202/13249117/","amamoto":"/tokyo/A1314/A131401/13196420/","ao":"/tokyo/A1307/A130701/13243463/","arai":"/tokyo/A1301/A130101/13188186/","ikko":"/tokyo/A1301/A130101/13300481/","kasahara":"/tokyo/A1309/A130905/13266251/","matsukawa":"/tokyo/A1307/A130701/13124391/","mitani":"/tokyo/A1309/A130902/13042204/","raimon":"/tokyo/A1308/A130801/13224635/","saito":"/tokyo/A1308/A130802/13015251/","sawada":"/tokyo/A1301/A130101/13001043/","sazenka":"/tokyo/A1307/A130703/13205298/","shimazu":"/tokyo/A1316/A131602/13252991/","hoshino":"/tokyo/A1314/A131401/13136847/","shinohara":"/tokyo/A1301/A130101/13200949/","sugita":"/tokyo/A1302/A130204/13018162/","takiya":"/tokyo/A1307/A130702/13185763/"}
def text(s): return html.unescape(re.sub(r"\s+"," ",re.sub(r"(?s)<[^>]+>"," ",re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>"," ",s))))
for k,p in TAB.items():
    st,s=get("https://tabelog.com"+p)
    t=text(s)
    def grab(lbl,n=90):
        i=t.find(lbl); return t[i:i+n] if i>=0 else "-"
    net = "ネット予約" in s and ("rsv" in s.lower())
    links=sorted(set(re.findall(r'https?://(?:www\.)?(?:omakase\.in|tablecheck\.com|pocket-concierge\.jp|tableall\.com|restaurant\.ikyu\.com|yoyaku\.at|ebica\.jp|toreta\.in|autoreserve\.com)[^"\'<> ]*',s)))
    print("==",k,st,"| 予約可否:",grab("予約可否",60),"| net:", "空席確認" in t, "| 子供:",grab("子供",80))
    print("   links:",links[:6])
    print("   rsvjson:", re.findall(r'(?:vacancy|calendar|rsv)[A-Za-z_/]*\?[^"\' ]{0,80}',s)[:5])
st,s=get("https://omakase.in/r/is658812")
print("== omakase",st,len(s)); print(re.findall(r'(?:/api/[^"\' ]+|https://[a-z.]*omakase[^"\' ]+)',s)[:30])
print(re.findall(r'<script[^>]+src="([^"]+)"',s)[:20])
i=s.find("__NEXT_DATA__"); print("next:",s[i:i+1500] if i>=0 else "none")
st,s=get("https://www.tablecheck.com/en/shops/fourseasons-tokyo-sezanne/reserve")
print("== tablecheck",st,len(s)); print(sorted(set(re.findall(r'/(?:en/)?shops/fourseasons-tokyo-sezanne/[a-z_/]+',s)))[:30])
print(re.findall(r'data-[a-z\-]*(?:url|path)="([^"]+)"',s)[:20])
