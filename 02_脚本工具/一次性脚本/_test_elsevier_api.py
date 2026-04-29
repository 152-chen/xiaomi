import urllib.request

base = "https://api.elsevier.com/content/article/PII:S2666792425000149"
accepts = [
    "application/pdf",
    "text/xml",
    "text/plain",
]

for acc in accepts:
    url = f"{base}?httpAccept={urllib.request.quote(acc)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": acc})
    print("URL", url)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
            print("  STATUS", getattr(r, "status", "?"))
            print("  CTYPE", r.headers.get("Content-Type"))
            print("  LEN", len(data))
            print("  MAGIC", data[:10])
    except Exception as e:
        print("  ERROR", type(e).__name__, e)

print("URL", base + "?httpAccept=text/xml&view=FULL")
try:
    req = urllib.request.Request(
        base + "?httpAccept=text/xml&view=FULL",
        headers={"User-Agent": "Mozilla/5.0", "Accept": "text/xml"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
        print("  STATUS", getattr(r, "status", "?"))
        print("  CTYPE", r.headers.get("Content-Type"))
        print("  LEN", len(data))
except Exception as e:
    print("  ERROR", type(e).__name__, e)
