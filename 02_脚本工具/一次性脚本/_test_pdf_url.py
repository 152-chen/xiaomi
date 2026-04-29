import urllib.request


def test_url(url: str, referer: str = "") -> None:
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/pdf,*/*;q=0.8",
    }
    if referer:
        headers["Referer"] = referer

    req = urllib.request.Request(url, headers=headers)
    print("URL", url)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
            print("  STATUS", getattr(r, "status", "?"))
            print("  CTYPE", r.headers.get("Content-Type"))
            print("  LEN", len(data))
            print("  FINAL", r.geturl())
            print("  MAGIC", data[:8])
    except Exception as e:
        print("  ERROR", type(e).__name__, e)


pii = "S2666792425000149"
article = f"https://www.sciencedirect.com/science/article/pii/{pii}"
urls = [
    f"{article}/pdfft?isDTMRedir=true&download=true",
    f"{article}/pdf",
    f"https://ars.els-cdn.com/content/image/1-s2.0-{pii}-main.pdf",
    "https://arxiv.org/pdf/2504.05397",
    "https://arxiv.org/pdf/2504.00937",
]

for u in urls:
    test_url(u, referer=article)
