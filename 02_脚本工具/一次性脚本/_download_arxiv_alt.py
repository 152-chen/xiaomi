import socket
import ssl
import urllib.request
from pathlib import Path

socket.setdefaulttimeout(30)
ctx = ssl._create_unverified_context()

items = [
    ("https://arxiv.org/pdf/2504.05397", "paper_2_S2666792425000319_alt.pdf"),
    ("https://arxiv.org/pdf/2504.00937", "paper_5_S2666792425000174_alt.pdf"),
]

out_dir = Path("d:/新建文件夹/papers_download")
out_dir.mkdir(parents=True, exist_ok=True)

for url, name in items:
    print("DOWNLOADING", url)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/pdf,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            target = out_dir / name
            with target.open("wb") as f:
                while True:
                    chunk = r.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
        size = target.stat().st_size
        if size < 10000:
            raise RuntimeError(f"file too small: {size}")
        print("OK", target, "size", size, "ctype", ctype)
    except Exception as e:
        print("FAIL", url, e)
