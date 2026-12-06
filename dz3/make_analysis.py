#!/usr/bin/env python3
"""Генератор документа «Анализ согласий на обработку персональных данных» (ДЗ по Теме 3).

Требования Этапа 4 выполняются программно:
  * максимальный размер документа - 2 страницы;
  * шрифт Times New Roman, кегль 12;
  * анализ оформлен в табличной форме (параметр / описание).

Запуск:
    python make_analysis.py          # только .docx
    python make_analysis.py --pdf    # .docx + .pdf (через LibreOffice)
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt

from analysis_content import CONCLUSION, DOCUMENTS, TITLE

STUDENT_SURNAME = "Чарыков"
STUDENT_NAME = "Данила"
DZ_NUMBER = "ДЗ по Теме 3"

FILE_NAME = f"{STUDENT_SURNAME}_{STUDENT_NAME}_{DZ_NUMBER.replace(' ', '_')}.docx"
OUTPUT_DIR = Path(__file__).resolve().parent

FONT_NAME = "Times New Roman"
FONT_SIZE = 12


def setup_styles(document: Document) -> None:
    """Базовый шрифт Times New Roman 12 pt, одинарный интервал для компактности."""
    style = document.styles["Normal"]
    style.font.name = FONT_NAME
    style.font.size = Pt(FONT_SIZE)

    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), FONT_NAME)

    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "ru-RU")
    lang.set(qn("w:eastAsia"), "ru-RU")
    rpr.append(lang)

    paragraph_format = style.paragraph_format
    paragraph_format.line_spacing = 1.0
    paragraph_format.space_before = Pt(0)
    paragraph_format.space_after = Pt(0)
    paragraph_format.first_line_indent = Cm(0)
    paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def setup_page(document: Document) -> None:
    """А4, стандартные поля: левое 30 мм, правое 15 мм, верхнее/нижнее 20 мм."""
    section = document.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.left_margin = Cm(3)
    section.right_margin = Cm(1.5)
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)


def _set_cell_borders(cell, size: int = 4) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), str(size))
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "000000")
        borders.append(element)
    tc_pr.append(borders)


def _set_column_widths(table, widths) -> None:
    """Задает ширину колонок в tblGrid и общую ширину таблицы."""
    grid_columns = table._tbl.tblGrid.findall(qn("w:gridCol"))
    for column, width in zip(grid_columns, widths):
        column.set(qn("w:w"), str(int(width.twips)))

    tbl_pr = table._tbl.tblPr
    tbl_width = tbl_pr.find(qn("w:tblW"))
    if tbl_width is None:
        tbl_width = OxmlElement("w:tblW")
        tbl_pr.insert_element_before(
            tbl_width, "w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders"
        )
    tbl_width.set(qn("w:type"), "dxa")
    tbl_width.set(qn("w:w"), str(sum(int(width.twips) for width in widths)))


def _set_fixed_layout(table) -> None:
    """Фиксированная раскладка таблицы, чтобы колонки держали заданную ширину."""
    tbl_pr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    # Порядок дочерних элементов tblPr регламентирован схемой OOXML
    tbl_pr.insert_element_before(
        layout, "w:tblCellMar", "w:tblLook", "w:tblCaption", "w:tblDescription"
    )


def _set_repeat_header(row) -> None:
    """Повторяет строку заголовка таблицы на каждой странице."""
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.insert_element_before(
        header, "w:tblCellSpacing", "w:jc", "w:hidden", "w:ins", "w:del", "w:trPrChange"
    )


def _set_cant_split(row) -> None:
    """Запрещает разрыв строки таблицы между страницами."""
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.insert_element_before(
        OxmlElement("w:cantSplit"),
        "w:trHeight",
        "w:tblHeader",
        "w:tblCellSpacing",
        "w:jc",
        "w:hidden",
        "w:ins",
        "w:del",
        "w:trPrChange",
    )



def _add_text(paragraph, text: str, *, bold: bool = False) -> None:
    run = paragraph.add_run(text)
    run.bold = bold
    run.font.name = FONT_NAME
    run.font.size = Pt(FONT_SIZE)


def add_heading(document: Document, text: str, *, space_before: int = 0) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(space_before)
    paragraph.paragraph_format.space_after = Pt(4)
    _add_text(paragraph, text, bold=True)


def add_page_break(document: Document) -> None:
    """Разрыв страницы: таблица следующего документа не рвется между страницами."""
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.add_run().add_break(WD_BREAK.PAGE)


def add_analysis_table(document: Document, rows) -> None:
    """Таблица «Параметр / Описание»: шапка повторяется на каждой странице."""
    table = document.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    widths = (Cm(5.2), Cm(11.3))
    _set_column_widths(table, widths)
    _set_fixed_layout(table)
    header_cells = table.rows[0].cells
    for cell, text, width in zip(header_cells, ("Параметр", "Описание"), widths):
        cell.width = width
        _set_cell_borders(cell)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _add_text(paragraph, text, bold=True)
    _set_repeat_header(table.rows[0])
    _set_cant_split(table.rows[0])

    for index, (parameter, description) in enumerate(rows):
        row = table.add_row()
        _set_cant_split(row)
        for cell, text, width in zip(row.cells, (parameter, description), widths):
            cell.width = width
            _set_cell_borders(cell)
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            _add_text(paragraph, text, bold=index == 0)

    document.add_paragraph()


def build_document() -> Document:
    document = Document()
    setup_styles(document)
    setup_page(document)

    document.core_properties.title = TITLE
    document.core_properties.subject = DZ_NUMBER
    document.core_properties.author = f"{STUDENT_SURNAME} {STUDENT_NAME}"

    add_heading(document, TITLE)
    document.add_paragraph()

    for index, (title, rows) in enumerate(DOCUMENTS):
        if index:
            add_page_break(document)
        add_heading(document, title, space_before=2)
        add_analysis_table(document, rows)

    add_heading(document, "Вывод", space_before=2)
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.first_line_indent = Cm(1.25)
    _add_text(paragraph, CONCLUSION)

    return document


def convert_to_pdf(docx_path: Path) -> Path | None:
    """Конвертирует .docx в .pdf через LibreOffice, чтобы проверить число страниц."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice is None:
        return None

    subprocess.run(
        [
            soffice,
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(docx_path.parent),
            str(docx_path),
        ],
        check=True,
        capture_output=True,
    )
    pdf_path = docx_path.with_suffix(".pdf")
    return pdf_path if pdf_path.exists() else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Генератор анализа согласий на ПДн (ДЗ Темы 3)")
    parser.add_argument(
        "--pdf",
        action="store_true",
        help="дополнительно сохранить PDF-версию (через LibreOffice)",
    )
    args = parser.parse_args()

    document = build_document()
    output_path = OUTPUT_DIR / FILE_NAME
    document.save(output_path)
    print(f"Сохранен документ: {output_path}")

    if args.pdf:
        pdf_path = convert_to_pdf(output_path)
        if pdf_path is None:
            print("LibreOffice не найден или конвертация не удалась - PDF не создан")
        else:
            print(f"Сохранена PDF-версия: {pdf_path}")


if __name__ == "__main__":
    main()

