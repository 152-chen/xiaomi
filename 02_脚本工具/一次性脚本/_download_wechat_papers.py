import re
import json
import urllib.request
import urllib.parse
from pathlib import Path

out_dir = Path(r"d:/新建文件夹/downloaded_papers")
out_dir.mkdir(parents=True, exist_ok=True)

dois = [
    "10.1016/j.adapen.2025.100220",
    "10.1016/j.adapen.2025.100237",
    "10.1016/j.adapen.2026.100273",
    "10.1016/j.adapen.2025.100261",
    "10.1016/j.adapen.2025.100223",
]

headers = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "text/html,application/pdf,application/xhtml+xml",
}

results = []

def fetch(url, accept_pdf=False):
    h = headers.copy()
    if accept_pdf:
        h["Accept"] = "application/pdf,*/*;q=0.8"
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=45) as r:
        data = r.read()
        ctype = r.headers.get("Content-Type", "")
        final = r.geturl()
    return final, ctype, data

for doi in dois:
    entry = {"doi": doi, "status": "failed", "saved": None, "final_url": None, "error": None}
    try:
        # 1) direct DOI resolve
        doi_url = f"https://doi.org/{doi}"
        final, ctype, data = fetch(doi_url, accept_pdf=False)
        entry["final_url"] = final

        # If DOI directly returns PDF
        if "pdf" in ctype.lower() or final.lower().endswith(".pdf"):
            fname = doi.replace('/', '_') + ".pdf"
            p = out_dir / fname
            p.write_bytes(data)
            entry["status"] = "downloaded"
            entry["saved"] = str(p)
            results.append(entry)
            continue

        html = data.decode("utf-8", errors="ignore")
        candidates = []

        # common meta/link patterns
        for m in re.findall(r'citation_pdf_url"\s*content="([^"]+)"', html, flags=re.I):
            candidates.append(m)
        for m in re.findall(r'"pdfUrl"\s*:\s*"([^"]+)"', html, flags=re.I):
            candidates.append(m)
        for m in re.findall(r'href="([^"]+\.pdf[^"]*)"', html, flags=re.I):
            candidates.append(m)

        # ScienceDirect fallback pattern
        m_pii = re.search(r'/pii/([A-Z0-9]+)', final)
        if m_pii:
            pii = m_pii.group(1)
            candidates.append(f"https://www.sciencedirect.com/science/article/pii/{pii}/pdfft?isDTMRedir=true&download=true")
            candidates.append(f"https://www.sciencedirect.com/science/article/pii/{pii}/pdf")

        # normalize
        norm = []
        for u in candidates:
            if u.startswith('//'):
                u = 'https:' + u
            elif u.startswith('/'):
                parsed = urllib.parse.urlparse(final)
                u = f"{parsed.scheme}://{parsed.netloc}{u}"
            if u not in norm:
                norm.append(u)

        ok = False
        for u in norm:
            try:
                f2, c2, d2 = fetch(u, accept_pdf=True)
                if ("pdf" in c2.lower()) or f2.lower().endswith(".pdf") or d2[:5] == b"%PDF-":
                    fname = doi.replace('/', '_') + ".pdf"
                    p = out_dir / fname
                    p.write_bytes(d2)
                    entry["status"] = "downloaded"
                    entry["saved"] = str(p)
                    entry["final_url"] = f2
                    ok = True
                    break
            except Exception:
                pass

        if not ok:
            entry["status"] = "unavailable"
            entry["error"] = "No direct PDF URL resolved"

    except Exception as e:
        entry["error"] = str(e)

    results.append(entry)

report = out_dir / "download_report.json"
report.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print("REPORT:", report)
for r in results:
    print(r["doi"], "=>", r["status"], r.get("saved") or r.get("error"))
