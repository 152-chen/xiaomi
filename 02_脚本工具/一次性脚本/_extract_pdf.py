from pypdf import PdfReader
from pathlib import Path
import re

pdf_path = Path(r"d:/新建文件夹/energies-19-00641-v2.pdf")
reader = PdfReader(str(pdf_path))
texts = []
for i, p in enumerate(reader.pages, 1):
    t = p.extract_text() or ""
    texts.append(f"\n\n--- PAGE {i} ---\n" + t)
full = "\n".join(texts)

out_txt = pdf_path.with_suffix('.extracted.txt')
out_txt.write_text(full, encoding='utf-8')

print(f"PAGES: {len(reader.pages)}")
print(f"EXTRACTED_TXT: {out_txt}")

meta = reader.metadata or {}
for k in ('/Title','/Author','/Subject','/Creator','/Producer'):
    if k in meta:
        print(f"META {k}: {meta[k]}")

# Abstract and keywords
m_abs = re.search(r"Abstract\s*(.*?)\s*(Keywords|1\\.\s*Introduction|1\s+Introduction)", full, flags=re.S|re.I)
if m_abs:
    abs_text = re.sub(r"\s+", " ", m_abs.group(1)).strip()
    print("\nABSTRACT:\n" + abs_text[:2500])
else:
    print("\nABSTRACT: NOT FOUND")

m_kw = re.search(r"Keywords\s*[:：]?\s*(.*?)(\n|\r)", full, flags=re.I)
if m_kw:
    print("\nKEYWORDS:\n" + m_kw.group(1).strip())

# Section titles
sections = re.findall(r"\n\s*(\d+(?:\.\d+)*)\s+([A-Z][^\n]{2,120})", full)
print("\nSECTIONS (first 30):")
for n, title in sections[:30]:
    title = re.sub(r"\s+", " ", title).strip()
    print(f"{n} {title}")

# Keyword frequency for methods/models
keywords = [
    "mixed-integer", "MILP", "bi-level", "bilevel", "stochastic", "robust",
    "game", "Stackelberg", "demand response", "model predictive", "reinforcement learning",
    "genetic algorithm", "particle swarm", "scenario", "Monte Carlo", "constraint", "objective"
]
print("\nMETHOD KEYWORD COUNTS:")
low = full.lower()
for kw in keywords:
    print(f"{kw}: {low.count(kw.lower())}")

# Potentially important lines
patterns = ["case study", "simulation", "objective", "constraint", "data", "dataset", "pv", "battery", "electric vehicle", "time-of-use", "price"]
print("\nIMPORTANT SNIPPETS:")
lines = [ln.strip() for ln in full.splitlines() if ln.strip()]
shown = 0
for ln in lines:
    l = ln.lower()
    if any(p in l for p in patterns):
        print("- " + re.sub(r"\s+", " ", ln)[:220])
        shown += 1
    if shown >= 60:
        break
