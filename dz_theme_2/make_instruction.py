#!/usr/bin/env python3
"""Генератор документа «Инструкция по соблюдению правил информационной безопасности
на рабочем месте в организации» (ДЗ по Теме 2).

Текст документа хранится в instruction_content.py, а форматирование задается здесь,
поэтому все требования задания выполняются автоматически:

  * шрифт Times New Roman: основной текст 14 pt, служебная надпись под названием
    и номер страницы - 12 pt;
  * межстрочный интервал 1,5, поля стандартные: левое 30 мм, правое 15 мм,
    верхнее и нижнее 20 мм, лист А4;
  * разделы отделены друг от друга пустой строкой;
  * заголовки разделов выделены полужирным шрифтом;
  * выполнена нумерация разделов (1., 2., ...) и пунктов (1.1, 1.2, ...);
  * номер страницы - в нижнем колонтитуле по центру, первая страница
    не нумеруется, нумерация начинается со второй страницы.

Запуск:
    python make_instruction.py          # только .docx
    python make_instruction.py --pdf    # .docx + .pdf (через LibreOffice)
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt

from instruction_content import SECTIONS, TITLE_LINES, TITLE_NOTE

# --------------------------------------------------------------------------- #
# Параметры работы: имя студента и номер ДЗ попадают в имя файла (Этап 1)
# --------------------------------------------------------------------------- #
STUDENT_SURNAME = "Чарыков"
STUDENT_NAME = "Данила"
DZ_NUMBER = "ДЗ по Теме 2"

FILE_NAME = f"{STUDENT_SURNAME}_{STUDENT_NAME}_{DZ_NUMBER.replace(' ', '_')}.docx"
OUTPUT_DIR = Path(__file__).resolve().parent

BODY_FONT_SIZE = 14
SMALL_FONT_SIZE = 12


# --------------------------------------------------------------------------- #
# Настройка стилей, страницы и нумерации страниц
# --------------------------------------------------------------------------- #
def setup_styles(document: Document) -> None:
    """Базовое форматирование: TNR 14 pt, интервал 1,5, выравнивание по ширине."""
    style = document.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(BODY_FONT_SIZE)

    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), "Times New Roman")

    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "ru-RU")
    lang.set(qn("w:eastAsia"), "ru-RU")
    rpr.append(lang)

    paragraph_format = style.paragraph_format
    paragraph_format.line_spacing = 1.5
    paragraph_format.space_before = Pt(0)
    paragraph_format.space_after = Pt(0)
    paragraph_format.first_line_indent = Cm(1.25)
    paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def setup_page(document: Document) -> None:
    """А4 и стандартные поля: левое 30 мм, правое 15 мм, верхнее/нижнее 20 мм."""
    section = document.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.left_margin = Cm(3)
    section.right_margin = Cm(1.5)
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.header_distance = Cm(1)
    section.footer_distance = Cm(1)


def _append_field_char(run, field_type: str) -> None:
    field_char = OxmlElement("w:fldChar")
    field_char.set(qn("w:fldCharType"), field_type)
    run._r.append(field_char)


def setup_page_numbering(document: Document) -> None:
    """Номер страницы по центру внизу; первая страница не нумеруется."""
    section = document.sections[0]
    section.different_first_page_header_footer = True

    footer_paragraph = section.footer.paragraphs[0]
    footer_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_paragraph.paragraph_format.first_line_indent = Cm(0)
    footer_paragraph.paragraph_format.line_spacing = 1.0

    _append_field_char(footer_paragraph.add_run(), "begin")

    instr_run = footer_paragraph.add_run()
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = " PAGE "
    instr_run._r.append(instr_text)

    _append_field_char(footer_paragraph.add_run(), "separate")

    # Значение-заглушка: Word пересчитает поле и выведет «2» на второй странице.
    footer_paragraph.add_run("2")

    _append_field_char(footer_paragraph.add_run(), "end")

    for run in footer_paragraph.runs:
        run.font.name = "Times New Roman"
        run.font.size = Pt(SMALL_FONT_SIZE)


# --------------------------------------------------------------------------- #
# Добавление абзацев
# --------------------------------------------------------------------------- #
def add_centered_paragraph(
    document: Document,
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    size: int = BODY_FONT_SIZE,
) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Cm(0)
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)


def add_section_heading(document: Document, number: int, title: str) -> None:
    """Заголовок раздела: нумерованный, полужирный, не отрывается от текста."""
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.first_line_indent = Cm(1.25)
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run(f"{number}. {title}")
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(BODY_FONT_SIZE)


def add_numbered_clause(document: Document, number: str, text: str) -> None:
    """Нумерованный пункт, который не разрывается между страницами."""
    paragraph = document.add_paragraph(f"{number}. {text}")
    paragraph.paragraph_format.keep_together = True


def add_blank_line(document: Document) -> None:
    """Пустая строка, отделяющая один раздел от другого."""
    document.add_paragraph()


# --------------------------------------------------------------------------- #
# Сборка документа
# --------------------------------------------------------------------------- #
def build_document() -> Document:
    document = Document()
    setup_styles(document)
    setup_page(document)
    setup_page_numbering(document)

    document.core_properties.title = (
        "Инструкция по соблюдению правил информационной безопасности на рабочем месте"
    )
    document.core_properties.subject = DZ_NUMBER
    document.core_properties.author = f"{STUDENT_SURNAME} {STUDENT_NAME}"

    # Название документа: не нумеруется, в перечень разделов не входит
    for line in TITLE_LINES:
        add_centered_paragraph(document, line, bold=True)
    document.add_paragraph()
    add_centered_paragraph(document, TITLE_NOTE, italic=True, size=SMALL_FONT_SIZE)
    add_blank_line(document)

    for section_number, (section_title, clauses) in enumerate(SECTIONS, start=1):
        add_section_heading(document, section_number, section_title)
        for clause_number, clause_text in enumerate(clauses, start=1):
            add_numbered_clause(
                document, f"{section_number}.{clause_number}", clause_text
            )
        if section_number != len(SECTIONS):
            add_blank_line(document)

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
    parser = argparse.ArgumentParser(description="Генератор инструкции по ИБ (ДЗ Темы 2)")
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

