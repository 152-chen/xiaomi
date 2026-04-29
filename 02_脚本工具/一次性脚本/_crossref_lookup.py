import json
import urllib.request

dois = [
    "10.1016/j.adapen.2025.100220",
    "10.1016/j.adapen.2025.100237",
    "10.1016/j.adapen.2026.100273",
    "10.1016/j.adapen.2025.100261",
    "10.1016/j.adapen.2025.100223",
]
for doi in dois:
    u = f"https://api.crossref.org/works/{doi}"
    try:
        with urllib.request.urlopen(u, timeout=45) as r:
            data = json.loads(r.read().decode("utf-8", errors="ignore"))
        msg = data.get("message", {})
        print("DOI", doi)
        print("  title", (msg.get("title") or [""])[0][:120])
        links = msg.get("link") or []
        print("  links", len(links))
        for lk in links[:10]:
            print("   -", lk.get("content-type"), lk.get("URL"))
    except Exception as e:
        print("DOI", doi, "ERR", e)
