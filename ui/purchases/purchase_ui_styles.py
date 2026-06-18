# إنشاء ملف جديد purchase_ui_styles.py

from PyQt6.QtWidgets import QHeaderView
from PyQt6.QtGui import QFont, QColor
from PyQt6.QtCore import Qt

class PurchaseUIStyles:
    """أنماط موحدة لواجهات وحدة المشتريات"""
    
    # ألوان الحالات
    STATUS_COLORS = {
        'draft': QColor(0, 0, 255),      # أزرق
        'approved': QColor(0, 128, 0),   # أخضر
        'partially_received': QColor(255, 165, 0),  # برتقالي
        'fully_received': QColor(0, 100, 0),  # أخضر داكن
        'cancelled': QColor(255, 0, 0),  # أحمر
        'closed': QColor(128, 128, 128)  # رمادي
    }
    
    # خطوط النصوص
    HEADER_FONT = QFont("Arial", 12, QFont.Weight.Bold)
    NORMAL_FONT = QFont("Arial", 10)
    SMALL_FONT = QFont("Arial", 9)
    
    @staticmethod
    def setup_table_header(table):
        """إعداد رأس الجدول بالأنماط الموحدة"""
        header = table.horizontalHeader()
        header.setFont(PurchaseUIStyles.HEADER_FONT)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        return header
    
    @staticmethod
    def get_status_color(status):
        """الحصول على لون الحالة"""
        status_lower = status.lower()
        for key, color in PurchaseUIStyles.STATUS_COLORS.items():
            if key in status_lower or status_lower in key:
                return color
        return QColor(0, 0, 0)  # أسود افتراضي
    
    @staticmethod
    def get_status_style_sheet(status):
        """الحصول على ورقة أنماط CSS للحالة"""
        color = PurchaseUIStyles.get_status_color(status)
        return f"color: {color.name()}; font-weight: bold;"
    
