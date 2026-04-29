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
    u = f"https://api.openalex.org/works/https://doi.org/{doi}"
    try:
        req = urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=45) as r:
            data = json.loads(r.read().decode("utf-8", errors="ignore"))
        pl = data.get("primary_location") or {}
        bo = data.get("best_oa_location") or {}
        print("DOI", doi)
        print("  OA", data.get("open_access", {}).get("is_oa"), "status", data.get("open_access", {}).get("oa_status"))
        print("  landing", pl.get("landing_page_url"))
        print("  pdf", pl.get("pdf_url"))
        print("  best_oa_landing", bo.get("landing_page_url"))
        print("  best_oa_pdf", bo.get("pdf_url"))

        locs = data.get("locations") or []
        pdf_locs = [
            (loc.get("landing_page_url"), loc.get("pdf_url"))
            for loc in locs
            if loc.get("pdf_url")
        ]
        print("  locations_with_pdf", len(pdf_locs))
        for i, (landing, pdf) in enumerate(pdf_locs[:5], start=1):
            print(f"    {i}. landing={landing}")
            print(f"       pdf={pdf}")
    except Exception as e:
        print("DOI", doi, "ERR", e)
