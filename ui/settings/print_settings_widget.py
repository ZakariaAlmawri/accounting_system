# ui/settings/print_settings_widget.py
# --- النسخة المحدثة للتصميم الجديد ---

import os
import traceback
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QGridLayout, QLabel, QLineEdit, QPushButton, QFileDialog,
    QMessageBox, QGroupBox, QComboBox, QSpinBox, QColorDialog,
    QFontComboBox, QScrollArea, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap, QIcon, QColor, QFont

from modules.settings.print_settings_manager import PrintSettingsManager

class PrintSettingsWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("إعدادات الطباعة")
        self.manager = PrintSettingsManager()
        self.current_primary_color = QColor("#0d6efd")
        self.current_secondary_color = QColor("#343a40")

        self._init_ui()
        self._load_data_to_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("QScrollArea { border: none; }")
        
        container_widget = QWidget()
        main_form_layout = QVBoxLayout(container_widget)

        company_group = self._create_company_info_group()
        main_form_layout.addWidget(company_group)

        page_group = self._create_page_settings_group()
        main_form_layout.addWidget(page_group)

        style_group = self._create_style_settings_group()
        main_form_layout.addWidget(style_group)
        
        main_form_layout.addStretch()
        scroll_area.setWidget(container_widget)
        main_layout.addWidget(scroll_area)

        self.save_button = QPushButton(QIcon.fromTheme("document-save"), "حفظ الإعدادات")
        self.save_button.clicked.connect(self._save_settings)
        main_layout.addWidget(self.save_button, alignment=Qt.AlignmentFlag.AlignLeft)

    def _create_company_info_group(self):
        """(مُعدلة للتصميم الجديد) إنشاء مجموعة معلومات الشركة والشعار."""
        group = QGroupBox("معلومات الشركة")
        layout = QGridLayout(group)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(3, 1)

        # --- حقول معلومات الشركة ---
        self.company_name_edit = QLineEdit(); layout.addWidget(QLabel("اسم الشركة:"), 0, 0); layout.addWidget(self.company_name_edit, 0, 1, 1, 3)
        self.company_address_edit = QLineEdit(); layout.addWidget(QLabel("العنوان:"), 1, 0); layout.addWidget(self.company_address_edit, 1, 1, 1, 3)
        self.company_phone_edit = QLineEdit(); layout.addWidget(QLabel("الهاتف:"), 2, 0); layout.addWidget(self.company_phone_edit, 2, 1)
        self.company_email_edit = QLineEdit(); layout.addWidget(QLabel("البريد الإلكتروني:"), 2, 2); layout.addWidget(self.company_email_edit, 2, 3)
        
        # --- الحقل الجديد: الموقع الإلكتروني ---
        self.company_website_edit = QLineEdit(); layout.addWidget(QLabel("الموقع الإلكتروني:"), 3, 0); layout.addWidget(self.company_website_edit, 3, 1)
        self.company_tax_number_edit = QLineEdit(); layout.addWidget(QLabel("الرقم الضريبي:"), 3, 2); layout.addWidget(self.company_tax_number_edit, 3, 3)

        # --- إعدادات الشعار ---
        self.logo_path_edit = QLineEdit(); self.logo_path_edit.setReadOnly(True)
        self.select_logo_button = QPushButton("اختيار شعار..."); self.select_logo_button.clicked.connect(self._select_logo)
        layout.addWidget(QLabel("مسار الشعار:"), 4, 0); layout.addWidget(self.logo_path_edit, 4, 1, 1, 2); layout.addWidget(self.select_logo_button, 4, 3)

        # --- معاينة الشعار ---
        self.logo_preview_label = QLabel("معاينة الشعار")
        self.logo_preview_label.setFixedSize(150, 100)
        self.logo_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_preview_label.setStyleSheet("border: 1px solid #ccc; background-color: #f0f0f0;")
        layout.addWidget(self.logo_preview_label, 0, 4, 4, 1) # يمتد على عدة صفوف

        # --- نص التذييل ---
        self.invoice_footer_edit = QLineEdit()
        layout.addWidget(QLabel("نص الشكر (بالتذييل):"), 5, 0); layout.addWidget(self.invoice_footer_edit, 5, 1, 1, 3)
        
        return group


    def _create_page_settings_group(self):
        """(مُعدلة) إنشاء مجموعة إعدادات الصفحة والهوامش وأحجام الطباعة المخصصة."""
        group = QGroupBox("إعدادات الصفحة والهوامش")
        layout = QGridLayout(group)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(3, 1)

        # --- أحجام الطباعة المخصصة ---
        self.page_size_vouchers_combo = QComboBox()
        self.page_size_vouchers_combo.addItems(["A5", "A4", "80mm Roll"])
        layout.addWidget(QLabel("حجم طباعة السندات:"), 0, 0)
        layout.addWidget(self.page_size_vouchers_combo, 0, 1)

        self.page_size_invoices_combo = QComboBox()
        self.page_size_invoices_combo.addItems(["A4", "A5", "Letter"])
        layout.addWidget(QLabel("حجم طباعة الفواتير:"), 0, 2)
        layout.addWidget(self.page_size_invoices_combo, 0, 3)
        
        # --- اتجاه الصفحة (عام) ---
        self.page_orientation_combo = QComboBox()
        self.page_orientation_combo.addItems(["طولي (Portrait)", "عرضي (Landscape)"])
        self.page_orientation_combo.setItemData(0, "Portrait")
        self.page_orientation_combo.setItemData(1, "Landscape")
        layout.addWidget(QLabel("اتجاه الصفحة:"), 1, 0)
        layout.addWidget(self.page_orientation_combo, 1, 1)

        # --- الهوامش (مم) ---
        self.margin_top_spin = QSpinBox(); self.margin_top_spin.setRange(5, 50); self.margin_top_spin.setSuffix(" mm"); layout.addWidget(QLabel("الهامش العلوي:"), 2, 0); layout.addWidget(self.margin_top_spin, 2, 1)
        self.margin_bottom_spin = QSpinBox(); self.margin_bottom_spin.setRange(5, 50); self.margin_bottom_spin.setSuffix(" mm"); layout.addWidget(QLabel("الهامش السفلي:"), 2, 2); layout.addWidget(self.margin_bottom_spin, 2, 3)
        self.margin_right_spin = QSpinBox(); self.margin_right_spin.setRange(5, 50); self.margin_right_spin.setSuffix(" mm"); layout.addWidget(QLabel("الهامش الأيمن:"), 3, 0); layout.addWidget(self.margin_right_spin, 3, 1)
        self.margin_left_spin = QSpinBox(); self.margin_left_spin.setRange(5, 50); self.margin_left_spin.setSuffix(" mm"); layout.addWidget(QLabel("الهامش الأيسر:"), 3, 2); layout.addWidget(self.margin_left_spin, 3, 3)
        
        return group

    def _create_style_settings_group(self):
        """إنشاء مجموعة الأنماط والألوان."""
        group = QGroupBox("الأنماط والألوان والخطوط")
        layout = QGridLayout(group)
        self.font_family_combo = QFontComboBox(); layout.addWidget(QLabel("عائلة الخط:"), 0, 0); layout.addWidget(self.font_family_combo, 0, 1)
        self.font_size_normal_spin = QSpinBox(); self.font_size_normal_spin.setRange(8, 20); self.font_size_normal_spin.setSuffix(" pt"); layout.addWidget(QLabel("حجم الخط العادي:"), 1, 0); layout.addWidget(self.font_size_normal_spin, 1, 1)
        self.font_size_large_spin = QSpinBox(); self.font_size_large_spin.setRange(12, 30); self.font_size_large_spin.setSuffix(" pt"); layout.addWidget(QLabel("حجم الخط الكبير:"), 1, 2); layout.addWidget(self.font_size_large_spin, 1, 3)
        
        self.primary_color_label = QLabel(); self.primary_color_label.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Sunken)
        primary_color_btn = QPushButton("اختيار..."); primary_color_btn.clicked.connect(self._pick_primary_color)
        layout.addWidget(QLabel("اللون الأساسي (للهوية):"), 2, 0); layout.addWidget(self.primary_color_label, 2, 1); layout.addWidget(primary_color_btn, 2, 2)
        
        self.secondary_color_label = QLabel(); self.secondary_color_label.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Sunken)
        secondary_color_btn = QPushButton("اختيار..."); secondary_color_btn.clicked.connect(self._pick_secondary_color)
        layout.addWidget(QLabel("اللون الثانوي (للنصوص):"), 3, 0); layout.addWidget(self.secondary_color_label, 3, 1); layout.addWidget(secondary_color_btn, 3, 2)
        return group

    def _pick_primary_color(self):
        color = QColorDialog.getColor(self.current_primary_color, self, "اختر اللون الأساسي")
        if color.isValid():
            self.current_primary_color = color
            self.primary_color_label.setStyleSheet(f"background-color: {color.name()};")

    def _pick_secondary_color(self):
        color = QColorDialog.getColor(self.current_secondary_color, self, "اختر اللون الثانوي")
        if color.isValid():
            self.current_secondary_color = color
            self.secondary_color_label.setStyleSheet(f"background-color: {color.name()};")

    def _select_logo(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "اختر صورة الشعار", "", "Image Files (*.png *.jpg *.jpeg *.bmp)")
        if file_path:
            self.logo_path_edit.setText(file_path)
            pixmap = QPixmap(file_path)
            self.logo_preview_label.setPixmap(pixmap.scaled(self.logo_preview_label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def _load_data_to_ui(self):
        """(محدثة) تحميل كل الإعدادات من قاعدة البيانات إلى الواجهة."""
        try:
            settings = self.manager.load_all_settings()
            
            # معلومات الشركة
            self.company_name_edit.setText(settings.get('company_name', ''))
            self.company_address_edit.setText(settings.get('company_address', ''))
            self.company_phone_edit.setText(settings.get('company_phone', ''))
            self.company_email_edit.setText(settings.get('company_email', ''))
            self.company_website_edit.setText(settings.get('company_website', '')) # تحميل الحقل الجديد
            self.company_tax_number_edit.setText(settings.get('company_tax_number', ''))
            self.page_size_vouchers_combo.setCurrentText(settings.get('page_size_vouchers', 'A5'))
            self.page_size_invoices_combo.setCurrentText(settings.get('page_size_invoices', 'A4'))
            orientation_idx = self.page_orientation_combo.findData(settings.get('page_orientation', 'Portrait'))
            self.page_orientation_combo.setCurrentIndex(orientation_idx if orientation_idx != -1 else 0)
            self.margin_top_spin.setValue(int(settings.get('page_margin_top', '10')))
            
            
            logo_path = settings.get('company_logo_path', '')
            self.logo_path_edit.setText(logo_path)
            if logo_path and os.path.exists(logo_path):
                pixmap = QPixmap(logo_path)
                self.logo_preview_label.setPixmap(pixmap.scaled(self.logo_preview_label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            else:
                self.logo_preview_label.setText("لا يوجد شعار")
            
            self.invoice_footer_edit.setText(settings.get('invoice_footer', 'شكراً لتعاملكم معنا.'))

            # إعدادات الصفحة
           # self.page_size_combo.setCurrentText(settings.get('page_size', 'A4'))
            orientation_idx = self.page_orientation_combo.findData(settings.get('page_orientation', 'Portrait'))
            self.page_orientation_combo.setCurrentIndex(orientation_idx if orientation_idx != -1 else 0)
            self.margin_top_spin.setValue(int(settings.get('page_margin_top', '10')))
            self.margin_bottom_spin.setValue(int(settings.get('page_margin_bottom', '10')))
            self.margin_right_spin.setValue(int(settings.get('page_margin_right', '10')))
            self.margin_left_spin.setValue(int(settings.get('page_margin_left', '10')))
            
            # الأنماط والألوان
            self.font_family_combo.setCurrentFont(QFont(settings.get('font_family', 'Cairo')))
            self.font_size_normal_spin.setValue(int(settings.get('font_size_normal', '10')))
            self.font_size_large_spin.setValue(int(settings.get('font_size_large', '22')))

            self.current_primary_color.setNamedColor(settings.get('primary_color', '#0d6efd'))
            self.primary_color_label.setStyleSheet(f"background-color: {self.current_primary_color.name()};")
            self.current_secondary_color.setNamedColor(settings.get('secondary_color', '#343a40'))
            self.secondary_color_label.setStyleSheet(f"background-color: {self.current_secondary_color.name()};")
            
        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"فشل تحميل إعدادات الطباعة:\n{e}")
            traceback.print_exc()

    def _save_settings(self):
        """(محدثة) جمع كل الإعدادات من الواجهة وحفظها في قاعدة البيانات."""
        settings_to_save = {
            # معلومات الشركة
            'company_name': self.company_name_edit.text(),
            'company_address': self.company_address_edit.text(),
            'company_phone': self.company_phone_edit.text(),
            'company_email': self.company_email_edit.text(),
            'company_website': self.company_website_edit.text(), # حفظ الحقل الجديد
            'company_tax_number': self.company_tax_number_edit.text(),
            'company_logo_path': self.logo_path_edit.text(),
            'invoice_footer': self.invoice_footer_edit.text(),
            
            # إعدادات الصفحة
            #'page_size': self.page_size_combo.currentText(),
            'page_orientation': self.page_orientation_combo.currentData(),
            'page_margin_top': str(self.margin_top_spin.value()),
            'page_margin_bottom': str(self.margin_bottom_spin.value()),
            'page_margin_right': str(self.margin_right_spin.value()),
            'page_margin_left': str(self.margin_left_spin.value()),
            'page_size_vouchers': self.page_size_vouchers_combo.currentText(),
            'page_size_invoices': self.page_size_invoices_combo.currentText(),
            'page_orientation': self.page_orientation_combo.currentData(),
            'page_margin_top': str(self.margin_top_spin.value()),
            
            # الأنماط والألوان
            'font_family': self.font_family_combo.currentFont().family(),
            'font_size_normal': str(self.font_size_normal_spin.value()),
            'font_size_large': str(self.font_size_large_spin.value()),
            'primary_color': self.current_primary_color.name(),
            'secondary_color': self.current_secondary_color.name(),
        }
        
        try:
            self.manager.save_settings(settings_to_save)
            QMessageBox.information(self, "نجاح", "تم حفظ إعدادات الطباعة بنجاح.")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل حفظ الإعدادات: {e}")