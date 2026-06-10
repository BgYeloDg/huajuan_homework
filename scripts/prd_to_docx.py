#!/usr/bin/env python3
"""将 PRD_花卷智批系统.md 转换为 Word 文档 (.docx)"""

import re
import os
from docx import Document
from docx.shared import Pt, Inches, Cm, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml

# ========== 配置 ==========
MD_FILE = r"d:\软件\codebuddy project\agent\PRD_花卷智批系统.md"
OUTPUT_FILE = r"d:\软件\codebuddy project\agent\PRD_花卷智批系统_V4.0.docx"

# 颜色定义
COLOR_PRIMARY = RGBColor(0x1a, 0x56, 0xdb)      # 深蓝主色
COLOR_HEADING1 = RGBColor(0x0d, 0x2b, 0x6b)      # H1 深色
COLOR_HEADING2 = RGBColor(0x1a, 0x56, 0xdb)      # H2 主色
COLOR_HEADING3 = RGBColor(0x2d, 0x6e, 0xd1)      # H3 浅蓝
COLOR_HEADING4 = RGBColor(0x3a, 0x7c, 0xd7)      # H4
COLOR_TABLE_HEADER_BG = "1A56DB"                  # 表头背景色
COLOR_TABLE_HEADER_TEXT = "FFFFFF"                # 表头文字色
COLOR_TABLE_BORDER = "B0C4DE"                     # 表格边框色
COLOR_TABLE_ALT_ROW = "EBF2FF"                    # 交替行背景色
COLOR_CODE_BG = "F4F6F8"                          # 代码块背景色
COLOR_ACCENT = RGBColor(0x10, 0x98, 0x3d)         # 绿色强调
COLOR_TEXT = RGBColor(0x33, 0x33, 0x33)           # 正文颜色
COLOR_MUTED = RGBColor(0x66, 0x66, 0x66)          # 次要文字

FONT_FAMILY = "微软雅黑"
FONT_CODE = "Consolas"
FONT_SIZE_BODY = Pt(11)
FONT_SIZE_H1 = Pt(24)
FONT_SIZE_H2 = Pt(18)
FONT_SIZE_H3 = Pt(14)
FONT_SIZE_H4 = Pt(12)
FONT_SIZE_CODE = Pt(9)
FONT_SIZE_TABLE = Pt(10)


def set_cell_shading(cell, color):
    """设置单元格背景色"""
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color}" w:val="clear"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_table_borders(table, color=COLOR_TABLE_BORDER):
    """设置表格边框"""
    tbl = table._tbl
    tblPr = tbl.tblPr if tbl.tblPr is not None else parse_xml(f'<w:tblPr {nsdecls("w")}/>')
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'  <w:left w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'  <w:right w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_styled_heading(doc, text, level):
    """添加带样式的标题"""
    p = doc.add_paragraph()
    if level == 1:
        run = p.add_run(text)
        run.font.size = FONT_SIZE_H1
        run.font.bold = True
        run.font.color.rgb = COLOR_HEADING1
        run.font.name = FONT_FAMILY
        p.space_before = Pt(24)
        p.space_after = Pt(12)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        # 下划线装饰
        pPr = p._p.get_or_add_pPr()
        pBdr = parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'  <w:bottom w:val="single" w:sz="12" w:space="6" w:color="1A56DB"/>'
            f'</w:pBdr>'
        )
        pPr.append(pBdr)
    elif level == 2:
        run = p.add_run(text)
        run.font.size = FONT_SIZE_H2
        run.font.bold = True
        run.font.color.rgb = COLOR_HEADING2
        run.font.name = FONT_FAMILY
        p.space_before = Pt(18)
        p.space_after = Pt(8)
        # 左侧色条
        pPr = p._p.get_or_add_pPr()
        pBdr = parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'  <w:left w:val="single" w:sz="24" w:space="8" w:color="1A56DB"/>'
            f'</w:pBdr>'
        )
        pPr.append(pBdr)
    elif level == 3:
        run = p.add_run(text)
        run.font.size = FONT_SIZE_H3
        run.font.bold = True
        run.font.color.rgb = COLOR_HEADING3
        run.font.name = FONT_FAMILY
        p.space_before = Pt(12)
        p.space_after = Pt(6)
    elif level == 4:
        run = p.add_run(text)
        run.font.size = FONT_SIZE_H4
        run.font.bold = True
        run.font.color.rgb = COLOR_HEADING4
        run.font.name = FONT_FAMILY
        p.space_before = Pt(8)
        p.space_after = Pt(4)
    return p


def add_body_paragraph(doc, text, bold=False, indent=False):
    """添加正文段落，支持行内 **加粗** 和 `代码`"""
    p = doc.add_paragraph()
    p.space_before = Pt(2)
    p.space_after = Pt(4)
    if indent:
        p.paragraph_format.left_indent = Cm(1)
    
    # 解析行内样式
    parts = re.split(r'(\*\*.*?\*\*|`.*?`)', text)
    for part in parts:
        if part.startswith('**') and part.endswith('**'):
            run = p.add_run(part[2:-2])
            run.font.bold = True
            run.font.name = FONT_FAMILY
            run.font.size = FONT_SIZE_BODY
            run.font.color.rgb = COLOR_TEXT
        elif part.startswith('`') and part.endswith('`'):
            run = p.add_run(part[1:-1])
            run.font.name = FONT_CODE
            run.font.size = FONT_SIZE_CODE
            run.font.color.rgb = RGBColor(0xE8, 0x3E, 0x6D)
        else:
            run = p.add_run(part)
            run.font.name = FONT_FAMILY
            run.font.size = FONT_SIZE_BODY
            run.font.color.rgb = COLOR_TEXT
    return p


def add_code_block(doc, lines):
    """添加代码块（带背景色）"""
    for i, line in enumerate(lines):
        p = doc.add_paragraph()
        # 设置段落底纹（模拟代码块背景）
        pPr = p._p.get_or_add_pPr()
        shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{COLOR_CODE_BG}" w:val="clear"/>')
        pPr.append(shd)
        # 左右缩进
        p.paragraph_format.left_indent = Cm(0.5)
        p.paragraph_format.right_indent = Cm(0.5)
        p.space_before = Pt(0)
        p.space_after = Pt(0)
        # 首行特殊处理
        if i == 0:
            p.space_before = Pt(4)
            pPr = p._p.get_or_add_pPr()
            pBdr = parse_xml(
                f'<w:pBdr {nsdecls("w")}>'
                f'  <w:top w:val="single" w:sz="4" w:space="1" w:color="{COLOR_TABLE_BORDER}"/>'
                f'</w:pBdr>'
            )
            pPr.append(pBdr)
        if i == len(lines) - 1:
            p.space_after = Pt(4)
            pPr = p._p.get_or_add_pPr()
            pBdr = parse_xml(
                f'<w:pBdr {nsdecls("w")}>'
                f'  <w:bottom w:val="single" w:sz="4" w:space="1" w:color="{COLOR_TABLE_BORDER}"/>'
                f'</w:pBdr>'
            )
            pPr.append(pBdr)
        run = p.add_run(line)
        run.font.name = FONT_CODE
        run.font.size = FONT_SIZE_CODE
        run.font.color.rgb = COLOR_MUTED


def add_table(doc, headers, rows, col_widths=None):
    """添加格式化表格"""
    num_cols = len(headers)
    table = doc.add_table(rows=1 + len(rows), cols=num_cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    set_table_borders(table)

    # 表头行
    hdr_cells = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = ""
        p = hdr_cells[i].paragraphs[0]
        run = p.add_run(h)
        run.font.bold = True
        run.font.size = FONT_SIZE_TABLE
        run.font.name = FONT_FAMILY
        run.font.color.rgb = RGBColor.from_string(COLOR_TABLE_HEADER_TEXT)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_cell_shading(hdr_cells[i], COLOR_TABLE_HEADER_BG)

    # 数据行
    for r_idx, row in enumerate(rows):
        cells = table.rows[r_idx + 1].cells
        for c_idx, val in enumerate(row):
            cells[c_idx].text = ""
            p = cells[c_idx].paragraphs[0]
            run = p.add_run(str(val))
            run.font.size = FONT_SIZE_TABLE
            run.font.name = FONT_FAMILY
            run.font.color.rgb = COLOR_TEXT
            # 交替行背景
            if r_idx % 2 == 1:
                set_cell_shading(cells[c_idx], COLOR_TABLE_ALT_ROW)

    # 列宽设置
    if col_widths:
        for i, w in enumerate(col_widths):
            for row in table.rows:
                row.cells[i].width = Cm(w)

    doc.add_paragraph()  # 表后空行
    return table


def add_bullet_list(doc, items, level=0):
    """添加项目符号列表"""
    for item in items:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(1 + level * 0.8)
        p.space_before = Pt(1)
        p.space_after = Pt(1)
        # 解析行内样式
        parts = re.split(r'(\*\*.*?\*\*|`.*?`)', item)
        for pi, part in enumerate(parts):
            if pi == 0:
                # 添加项目符号
                run = p.add_run("• " if level == 0 else "- ")
                run.font.name = FONT_FAMILY
                run.font.size = FONT_SIZE_BODY
                run.font.color.rgb = COLOR_PRIMARY
            if part.startswith('**') and part.endswith('**'):
                run = p.add_run(part[2:-2])
                run.font.bold = True
                run.font.name = FONT_FAMILY
                run.font.size = FONT_SIZE_BODY
                run.font.color.rgb = COLOR_TEXT
            elif part.startswith('`') and part.endswith('`'):
                run = p.add_run(part[1:-1])
                run.font.name = FONT_CODE
                run.font.size = FONT_SIZE_CODE
                run.font.color.rgb = RGBColor(0xE8, 0x3E, 0x6D)
            else:
                run = p.add_run(part)
                run.font.name = FONT_FAMILY
                run.font.size = FONT_SIZE_BODY
                run.font.color.rgb = COLOR_TEXT


def add_page_break(doc):
    """添加分页符"""
    doc.add_page_break()


def add_divider(doc):
    """添加分隔线"""
    p = doc.add_paragraph()
    p.space_before = Pt(8)
    p.space_after = Pt(8)
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="4" w:space="4" w:color="{COLOR_TABLE_BORDER}"/>'
        f'</w:pBdr>'
    )
    pPr.append(pBdr)


def parse_markdown_table(lines, start_idx):
    """解析 markdown 表格，返回 (headers, rows, end_idx)"""
    # 第一行是表头
    header_line = lines[start_idx].strip()
    headers = [c.strip() for c in header_line.strip('|').split('|')]
    
    # 第二行是分隔线，跳过
    i = start_idx + 2
    
    rows = []
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith('|') and line.endswith('|') and not re.match(r'^\|[-:\s|]+\|$', line):
            # 检查是否还有后续行（多行表格单元格）
            row_data = [c.strip() for c in line.strip('|').split('|')]
            rows.append(row_data)
        elif not line.startswith('|'):
            break
        i += 1
    
    return headers, rows, i


def create_document():
    """主函数：创建 Word 文档"""
    doc = Document()
    
    # 设置默认样式
    style = doc.styles['Normal']
    style.font.name = FONT_FAMILY
    style.font.size = FONT_SIZE_BODY
    style.font.color.rgb = COLOR_TEXT
    style.element.rPr.rFonts.set(qn('w:eastAsia'), FONT_FAMILY)
    
    # 页面设置 (A4)
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    
    # ==================== 读取 Markdown 文件 ====================
    with open(MD_FILE, 'r', encoding='utf-8') as f:
        content = f.read()
    
    lines = content.split('\n')
    
    # ==================== 解析并生成内容 ====================
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        
        # 跳过空行
        if not line:
            i += 1
            continue
        
        # 分隔线
        if line.startswith('---'):
            add_divider(doc)
            i += 1
            continue
        
        # 标题
        if line.startswith('# ') and not line.startswith('## '):
            add_styled_heading(doc, line[2:], 1)
            i += 1
            continue
        
        if line.startswith('## '):
            add_styled_heading(doc, line[3:], 2)
            i += 1
            continue
        
        if line.startswith('### '):
            add_styled_heading(doc, line[4:], 3)
            i += 1
            continue
        
        if line.startswith('#### '):
            add_styled_heading(doc, line[5:], 4)
            i += 1
            continue
        
        # 代码块
        if line.startswith('```'):
            code_lang = line[3:].strip()
            i += 1
            code_lines = []
            while i < len(lines) and not lines[i].rstrip().startswith('```'):
                code_lines.append(lines[i].rstrip())
                i += 1
            if code_lines:
                add_code_block(doc, code_lines)
            i += 1  # 跳过结束 ```
            continue
        
        # 表格
        if line.startswith('|') and line.endswith('|'):
            headers, rows, end_i = parse_markdown_table(lines, i)
            if headers and rows:
                add_table(doc, headers, rows)
            i = end_i
            continue
        
        # 无序列表
        if re.match(r'^- ', line):
            items = []
            while i < len(lines) and re.match(r'^- ', lines[i].strip()):
                items.append(re.sub(r'^- ', '', lines[i].strip()))
                i += 1
            add_bullet_list(doc, items)
            continue
        
        # 普通段落（非标题、非表格、非代码块、非列表、非空行、非分隔线）
        add_body_paragraph(doc, line)
        i += 1
    
    # ==================== 页脚 ====================
    section = doc.sections[0]
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("花卷智批系统 PRD V4.0 — 产品需求文档")
    run.font.size = Pt(8)
    run.font.color.rgb = COLOR_MUTED
    run.font.name = FONT_FAMILY
    
    # ==================== 保存 ====================
    doc.save(OUTPUT_FILE)
    print(f"Word docs generated: {OUTPUT_FILE}")


if __name__ == "__main__":
    create_document()
