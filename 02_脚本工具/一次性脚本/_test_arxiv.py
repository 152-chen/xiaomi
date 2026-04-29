import ssl
import urllib.request

url = "https://arxiv.org/pdf/2504.05397"
ctx = ssl._create_unverified_context()
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/pdf,*/*;q=0.8"})

try:
    with urllib.request.urlopen(req, timeout=90, context=ctx) as r:
        d = r.read(2048)
        print("STATUS", getattr(r, "status", "?"))
        print("CTYPE", r.headers.get("Content-Type"))
        print("FINAL", r.geturl())
        print("HEAD", d[:20])
except Exception as e:
    print(type(e).__name__, e)
