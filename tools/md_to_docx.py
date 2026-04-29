#!/usr/bin/env python3
"""
tools/md_to_docx.py
批量将工作区内的 Markdown (.md) 转为 Word (.docx)，保存到项目根下的 `word_docs/`，保留相对目录结构。
实现要点：使用 `markdown` -> HTML -> 解析 HTML -> 使用 `python-docx` 写入 docx，支持标题、段落、行内粗/斜/代码、无序/有序列表、代码块和表格。
"""

from pathlib import Path
from markdown import markdown
from bs4 import BeautifulSoup, NavigableString, Tag
from docx import Document
from docx.shared import Pt, Inches
import sys


def has_style(doc, style_name):
    try:
        for s in doc.styles:
            if s.name == style_name:
                return True
    except Exception:
        pass
    return False


def set_run_font(run, font_name='Courier New', size_pt=None):
    try:
        run.font.name = font_name
        if size_pt:
            run.font.size = Pt(size_pt)
    except Exception:
        pass


def process_inline(node, paragraph):
    if isinstance(node, NavigableString):
        text = str(node)
        if text:
            paragraph.add_run(text)
    elif isinstance(node, Tag):
        if node.name in ('strong', 'b'):
            r = paragraph.add_run(node.get_text())
            r.bold = True
        elif node.name in ('em', 'i'):
            r = paragraph.add_run(node.get_text())
            r.italic = True
        elif node.name == 'code':
            r = paragraph.add_run(node.get_text())
            set_run_font(r, 'Courier New', 9)
        elif node.name == 'a':
            text = node.get_text()
            href = node.get('href')
            paragraph.add_run(text)
            if href:
                paragraph.add_run(f' ({href})')
        elif node.name == 'img':
            src = node.get('src')
            alt = node.get('alt', '')
            if src:
                paragraph.add_run(f'[Image: {alt} {src}]')
        else:
            for c in node.children:
                process_inline(c, paragraph)


def process_block(soup, doc, base_path):
    for child in soup.children:
        if isinstance(child, NavigableString):
            t = str(child).strip()
            if t:
                doc.add_paragraph(t)
        elif isinstance(child, Tag):
            name = (child.name or '').lower()
            if name and name.startswith('h') and len(name) == 2 and name[1].isdigit():
                level = int(name[1])
                style_name = f'Heading {level}'
                text = child.get_text()
                p = doc.add_paragraph(text)
                if has_style(doc, style_name):
                    p.style = style_name
                else:
                    p.runs[0].bold = True
            elif name == 'p':
                p = doc.add_paragraph()
                for c in child.children:
                    process_inline(c, p)
            elif name in ('ul', 'ol'):
                for li in child.find_all('li', recursive=False):
                    p = doc.add_paragraph()
                    style_name = 'List Number' if name == 'ol' else 'List Bullet'
                    if has_style(doc, style_name):
                        p.style = style_name
                    for c in li.children:
                        process_inline(c, p)
            elif name == 'pre':
                code = child.get_text()
                p = doc.add_paragraph()
                r = p.add_run(code)
                set_run_font(r, 'Courier New', 9)
            elif name == 'blockquote':
                text = child.get_text()
                p = doc.add_paragraph(text)
                try:
                    p.paragraph_format.left_indent = Pt(12)
                except Exception:
                    pass
            elif name == 'table':
                rows = child.find_all('tr')
                if not rows:
                    continue
                num_cols = max(len(row.find_all(['td', 'th'])) for row in rows)
                table = doc.add_table(rows=len(rows), cols=num_cols)
                for i, row in enumerate(rows):
                    cells = row.find_all(['td', 'th'])
                    for j, cell in enumerate(cells):
                        table.rows[i].cells[j].text = cell.get_text()
            else:
                process_block(child, doc, base_path)


def convert_md(md_path: Path, docx_path: Path, base_path: Path):
    md_text = md_path.read_text(encoding='utf-8', errors='ignore')
    html = markdown(md_text, extensions=['fenced_code', 'tables', 'codehilite'])
    soup = BeautifulSoup(html, 'html.parser')
    doc = Document()
    process_block(soup, doc, base_path)
    docx_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(docx_path))


def main():
    root = Path(__file__).resolve().parents[1]
    out_root = root / 'word_docs'
    md_files = sorted([p for p in root.rglob('*.md')])
    if not md_files:
        print('No markdown files found.')
        return
    print(f'Found {len(md_files)} markdown files, converting...')
    converted = []
    failed = []
    for md in md_files:
        try:
            rel = md.relative_to(root)
        except Exception:
            rel = md.name
        docx = out_root / rel.with_suffix('.docx')
        print(f'Converting {md} -> {docx}')
        try:
            convert_md(md, docx, root)
            converted.append(str(docx))
        except Exception as e:
            print('Failed', md, e)
            failed.append(f'{md} : {e}')
    print('Done. Converted', len(converted), 'files. Failed:', len(failed))
    if failed:
        print('\nFailures:\n')
        for f in failed:
            print(f)


if __name__ == '__main__':
    main()
