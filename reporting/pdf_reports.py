# المسار: reporting/pdf_reports.py

import os
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from bidi.algorithm import get_display
import arabic_reshaper

def _setup_arabic_font():
    """
    يقوم بتسجيل الخط العربي في مكتبة reportlab.
    """
    font_path = os.path.join('assets', 'fonts', 'DejaVuSans.ttf') 
    if os.path.exists(font_path):
        pdfmetrics.registerFont(TTFont('ArabicFont', font_path))
        return True
    else:
        print(f"Warning: Arabic font file not found at '{font_path}'. Arabic text may not render correctly.")
        return False

ARABIC_FONT_AVAILABLE = _setup_arabic_font()

def _arabic(text):
    """
    يعالج النص العربي ليعرض بشكل صحيح في reportlab.
    """
    if not isinstance(text, str):
        text = str(text)
    reshaped_text = arabic_reshaper.reshape(text)
    bidi_text = get_display(reshaped_text)
    return bidi_text

# في ملف: reporting/pdf_reports.py
# استبدل هذه الدالة بالكامل

# في ملف: reporting/pdf_reports.py
# استبدل هذه الدالة بالكامل

def generate_adjustment_pdf(adjustment_header, adjustment_items, file_path):
    """
    [النسخة النهائية والمصححة] تنشئ ملف PDF لإيصال تسوية المخزون.
    """
    try:
        doc = SimpleDocTemplate(file_path)
        story = []
        styles = getSampleStyleSheet()

        font_name = 'ArabicFont' if ARABIC_FONT_AVAILABLE else 'Helvetica'
        
        style_right = ParagraphStyle(name='style_right', fontName=font_name, alignment=TA_RIGHT, fontSize=10)
        style_center_title = ParagraphStyle(name='style_center_title', fontName=font_name, alignment=TA_CENTER, fontSize=14, leading=20)
        style_body = ParagraphStyle(name='style_body', fontName=font_name, alignment=TA_RIGHT, fontSize=10, leading=14)

        header_text = _arabic("إيصال تسوية مخزون")
        story.append(Paragraph(header_text, style_center_title))
        story.append(Spacer(1, 24))

        info_data = [
            [_arabic(adjustment_header.get('adjustment_date', '')), _arabic("تاريخ التسوية:")],
            [_arabic(adjustment_header.get('adjustment_number', '')), _arabic("رقم التسوية:")],
            [_arabic(adjustment_header.get('warehouse_name', '')), _arabic("المخزن:")],
            [_arabic("زيادة" if adjustment_header.get("adjustment_type") == "increase" else "نقصان"), _arabic("نوع التسوية:")],
            [_arabic(adjustment_header.get('reason', '')), _arabic("السبب:")],
            [_arabic(adjustment_header.get('user_name', '')), _arabic("المستخدم:")],
        ]
        
        info_table = Table(info_data, colWidths=[None, None]) 
        info_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), font_name),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(info_table)
        
        description = adjustment_header.get("description")
        if description:
            story.append(Spacer(1, 12))
            desc_text = _arabic(f"الوصف: {description}")
            story.append(Paragraph(desc_text, style_body))

        story.append(Spacer(1, 24))

        items_header = [_arabic("ملاحظات"), _arabic("الوحدة"), _arabic("كمية التسوية"), _arabic("اسم الصنف"), _arabic("كود الصنف")]
        items_data = [items_header]
        
        for item in adjustment_items:
            row = [
                _arabic(item.get('notes', '')),
                _arabic(item.get('unit_name', '')),
                str(item.get('quantity_in_selected_unit', 0.0)),
                _arabic(item.get('name_ar', '')),
                _arabic(item.get('item_code', '')),
            ]
            items_data.append(row)
        
        reversed_data = [row[::-1] for row in items_data]
        
        items_table = Table(reversed_data, colWidths=[80, 200, 80, 60, '*'])
        
        items_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), font_name),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#4A536B")),
            # <<< هذا هو السطر الذي تم تصحيحه >>>
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.black),
            ('BOX', (0, 0), (-1, -1), 0.25, colors.black),
        ]))
        story.append(items_table)
        story.append(Spacer(1, 48))

        footer_data = [
            [_arabic("توقيع المحاسب"), _arabic("توقيع أمين المخزن")]
        ]
        
        footer_table = Table(footer_data, colWidths=['*', '*'])
        footer_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), font_name),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('TOPPADDING', (0, 0), (-1, -1), 20),
        ]))
        story.append(footer_table)
        
        doc.build(story)
        return True, None
    except Exception as e:
        print(f"Error generating PDF: {e}")
        return False, str(e)