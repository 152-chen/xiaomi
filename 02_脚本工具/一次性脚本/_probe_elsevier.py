import re
import urllib.request

url = "https://linkinghub.elsevier.com/retrieve/pii/S2666792425000149"
req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=60) as r:
    html = r.read().decode("utf-8", errors="ignore")
    print("FINAL:", r.geturl())
    print("CTYPE:", r.headers.get("Content-Type"))

print("LEN:", len(html))
for pat in [r'citation_pdf_url"\s*content="([^"]+)"', r'"pdfUrl"\s*:\s*"([^"]+)"', r'href="([^"]+pdf[^"]*)"']:
    ms = re.findall(pat, html, flags=re.I)
    print("PAT", pat, "COUNT", len(ms))
    for m in ms[:10]:
        print("  ", m)

print("---HEAD---")
print(html[:2500])
