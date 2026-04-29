import json
import ssl
import urllib.request
from pathlib import Path

papers = [
    {
        "id": 1,
        "title": "AI-empowered online control optimization for enhanced efficiency and robustness of building central cooling systems",
        "doi": "10.1016/j.adapen.2025.100220",
        "pii": "S2666792425000149",
        "alt_pdf": None,
    },
    {
        "id": 2,
        "title": "Physics-informed modularized neural network for advanced building control by deep reinforcement learning",
        "doi": "10.1016/j.adapen.2025.100237",
        "pii": "S2666792425000319",
        "alt_pdf": "https://arxiv.org/pdf/2504.05397",
    },
    {
        "id": 3,
        "title": "An Agentic AI-Enabled Physics-Informed Machine Learning Framework for Grid-Interactive, Decarbonized Building Operations",
        "doi": "10.1016/j.adapen.2026.100273",
        "pii": "S2666792426000120",
        "alt_pdf": None,
    },
    {
        "id": 4,
        "title": "A RAG data pipeline transforming heterogeneous data into AI-ready format for autonomous building performance discovery",
        "doi": "10.1016/j.adapen.2025.100261",
        "pii": "S2666792425000551",
        "alt_pdf": None,
    },
    {
        "id": 5,
        "title": "Physics-informed machine learning for building performance simulation-A review of a nascent field",
        "doi": "10.1016/j.adapen.2025.100223",
        "pii": "S2666792425000174",
        "alt_pdf": "https://arxiv.org/pdf/2504.00937",
    },
]

out_dir = Path("d:/新建文件夹/papers_download")
out_dir.mkdir(parents=True, exist_ok=True)

UNVERIFIED_SSL = ssl._create_unverified_context()


def urlopen_with_fallback(req, timeout=90):
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except Exception:
        return urllib.request.urlopen(req, timeout=timeout, context=UNVERIFIED_SSL)


def download(url: str, target: Path, timeout: int = 90):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/pdf,*/*;q=0.8",
        },
    )
    with urlopen_with_fallback(req, timeout=timeout) as r:
        data = r.read()
        ctype = (r.headers.get("Content-Type") or "").lower()
        if ("pdf" not in ctype) and (not data.startswith(b"%PDF-")):
            raise RuntimeError(f"unexpected content-type: {ctype}")
        target.write_bytes(data)


report = []
for p in papers:
    print(f"Processing paper {p['id']} - {p['doi']}")
    item = {
        "id": p["id"],
        "title": p["title"],
        "doi": p["doi"],
        "pii": p["pii"],
        "sciencedirect_article": f"https://www.sciencedirect.com/science/article/pii/{p['pii']}",
        "sciencedirect_pdf_try": f"https://www.sciencedirect.com/science/article/pii/{p['pii']}/pdfft?isDTMRedir=true&download=true",
        "download_status": "failed",
        "saved_file": None,
        "reason": None,
    }

    # Always save metadata XML for traceability.
    try:
        xml_url = f"https://api.elsevier.com/content/article/PII:{p['pii']}?httpAccept=text/xml"
        xml_req = urllib.request.Request(xml_url, headers={"User-Agent": "Mozilla/5.0", "Accept": "text/xml"})
        with urlopen_with_fallback(xml_req, timeout=60) as xr:
            xml = xr.read()
        meta_file = out_dir / f"paper_{p['id']}_{p['pii']}_metadata.xml"
        meta_file.write_bytes(xml)
    except Exception:
        pass

    # First try alternative OA PDF if available (e.g., arXiv mirror).
    if p["alt_pdf"]:
        try:
            pdf_file = out_dir / f"paper_{p['id']}_{p['pii']}_alt.pdf"
            download(p["alt_pdf"], pdf_file, timeout=45)
            item["download_status"] = "downloaded_alt_pdf"
            item["saved_file"] = str(pdf_file)
            item["reason"] = "Downloaded from alternative OA source"
            report.append(item)
            print(f"  success alt -> {pdf_file}")
            continue
        except Exception as e:
            item["reason"] = f"Alt source failed: {e}"
            print(f"  alt failed: {e}")

    # Fallback: direct ScienceDirect PDF endpoint (usually blocked by anti-bot without browser session).
    try:
        pdf_file = out_dir / f"paper_{p['id']}_{p['pii']}_publisher.pdf"
        download(item["sciencedirect_pdf_try"], pdf_file, timeout=20)
        item["download_status"] = "downloaded_publisher_pdf"
        item["saved_file"] = str(pdf_file)
        item["reason"] = "Downloaded from publisher endpoint"
        print(f"  success publisher -> {pdf_file}")
    except Exception as e:
        item["download_status"] = "failed"
        item["reason"] = f"Publisher endpoint blocked or unavailable: {e}"
        print(f"  publisher failed: {e}")

    report.append(item)

report_path = out_dir / "wechat_papers_download_report.json"
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("REPORT", report_path)
for r in report:
    print(r["id"], r["download_status"], r["doi"], r["saved_file"] or r["reason"])
