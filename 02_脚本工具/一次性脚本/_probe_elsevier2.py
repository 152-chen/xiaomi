import re
import urllib.request
import urllib.parse

base = "https://linkinghub.elsevier.com"
first = "https://linkinghub.elsevier.com/retrieve/pii/S2666792425000149"
req = urllib.request.Request(first, headers={"User-Agent":"Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=60) as r:
    html = r.read().decode("utf-8", errors="ignore")

redirect = re.search(r'name="redirectURL" value="([^"]+)"', html)
key = re.search(r'name="key" value="([^"]+)"', html)
if redirect and key:
    target = f"{base}/retrieve/articleSelectSinglePerm?Redirect={redirect.group(1)}&key={key.group(1)}"
    print("TARGET:", target)
    req2 = urllib.request.Request(target, headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req2, timeout=60) as r2:
        b = r2.read()
        c = r2.headers.get("Content-Type","")
        print("FINAL2:", r2.geturl())
        print("CTYPE2:", c)
        print("LEN2:", len(b))
        s = b.decode("utf-8", errors="ignore")

    for pat in [r'citation_pdf_url"\s*content="([^"]+)"', r'"pdfUrl"\s*:\s*"([^"]+)"', r'href="([^"]+pdf[^"]*)"', r'"downloadPdf"\s*:\s*"([^"]+)"']:
        ms = re.findall(pat, s, flags=re.I)
        print("PAT", pat, "COUNT", len(ms))
        for m in ms[:8]:
            print("  ", m)
    print("HEAD:")
    print(s[:2200])
else:
    print("NO redirect/key")
