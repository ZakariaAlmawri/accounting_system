"""
وحدة إدارة الباركودات للأصناف في نظام المحاسبة المتكامل
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QAbstractItemView, QGroupBox, QDialog, QComboBox, QSpinBox, QCheckBox,
    QFileDialog, QTabWidget, QRadioButton, QButtonGroup, QScrollArea, QDialogButtonBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QIcon, QPixmap, QImage, QPainter
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
import barcode
from modules.inventory.item_manager import ItemManager
import qrcode
from PIL import Image, ImageDraw, ImageFont
import io
import os
import tempfile
from barcode.writer import ImageWriter

# --- *** فئة النافذة المنبثقة الجديدة لاختيار صنف *** ---
class SelectItemDialog(QDialog):
    """
    نافذة منبثقة لاختيار صنف مع بحث وفلترة.
    """
    item_selected_signal = pyqtSignal(dict)

    def __init__(self, item_manager, parent=None):
        super().__init__(parent)
        self.item_manager = item_manager
        self.setWindowTitle("اختيار صنف")
        self.setModal(True)
        self.setMinimumSize(800, 600)
        
        self.init_ui()
        self.load_categories()
        self.load_items_to_table()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        
        # --- قسم الفلاتر والبحث ---
        filters_group = QGroupBox("البحث والفلترة")
        filters_group.setAlignment(Qt.AlignmentFlag.AlignRight)
        filters_layout = QHBoxLayout(filters_group)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بكود أو اسم الصنف...")
        self.search_input.textChanged.connect(self.filter_table)
        filters_layout.addWidget(QLabel("بحث:"))
        filters_layout.addWidget(self.search_input, 1) # يأخذ مساحة أكبر

        self.category_combo = QComboBox()
        self.category_combo.currentIndexChanged.connect(self.filter_table)
        filters_layout.addWidget(QLabel("فلترة حسب المجموعة:"))
        filters_layout.addWidget(self.category_combo, 1) # يأخذ مساحة أكبر
        main_layout.addWidget(filters_group)

        # --- جدول الأصناف ---
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(4)
        self.items_table.setHorizontalHeaderLabels(["ID", "كود الصنف", "اسم الصنف", "المجموعة"])
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.items_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.items_table.setColumnHidden(0, True)
        self.items_table.doubleClicked.connect(self.accept_selection)
        main_layout.addWidget(self.items_table)
        
        # --- أزرار التأكيد والإلغاء ---
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.button(QDialogButtonBox.StandardButton.Ok).setText("اختيار الصنف")
        button_box.accepted.connect(self.accept_selection)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def load_categories(self):
        self.category_combo.addItem("كل المجموعات", None)
        try:
            categories = self.item_manager.get_item_categories()
            if categories:
                for category in categories:
                    self.category_combo.addItem(category['name'], category['id'])
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل مجموعات الأصناف: {e}")

    def load_items_to_table(self):
        try:
            items = self.item_manager.get_all_items_summary()
            self.items_table.setRowCount(0)
            if items:
                for item_data in items:
                    row_pos = self.items_table.rowCount()
                    self.items_table.insertRow(row_pos)
                    # تخزين البيانات الكاملة في العمود الأول (المخفي)
                    full_data_item = QTableWidgetItem(str(item_data.get('id')))
                    full_data_item.setData(Qt.ItemDataRole.UserRole, item_data)

                    self.items_table.setItem(row_pos, 0, full_data_item)
                    self.items_table.setItem(row_pos, 1, QTableWidgetItem(item_data.get('item_code')))
                    self.items_table.setItem(row_pos, 2, QTableWidgetItem(item_data.get('name_ar')))
                    self.items_table.setItem(row_pos, 3, QTableWidgetItem(item_data.get('category_name')))
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة الأصناف: {e}")
        self.items_table.resizeColumnsToContents()

    def filter_table(self):
        search_text = self.search_input.text().strip().lower()
        selected_category = self.category_combo.currentText()

        for row in range(self.items_table.rowCount()):
            item_code = self.items_table.item(row, 1).text().lower()
            item_name = self.items_table.item(row, 2).text().lower()
            category_name = self.items_table.item(row, 3).text()

            # التحقق من تطابق البحث النصي
            text_match = search_text in item_code or search_text in item_name
            
            # التحقق من تطابق المجموعة
            category_match = (selected_category == "كل المجموعات" or category_name == selected_category)

            # إظهار الصف فقط إذا تطابق الشرطان
            if text_match and category_match:
                self.items_table.setRowHidden(row, False)
            else:
                self.items_table.setRowHidden(row, True)

    def accept_selection(self):
        selected_rows = self.items_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد صنف.")
            return
        
        selected_row_index = selected_rows[0].row()
        selected_item_data = self.items_table.item(selected_row_index, 0).data(Qt.ItemDataRole.UserRole)
        
        self.item_selected_signal.emit(dict(selected_item_data))
        self.accept()

class BarcodeManagerWidget(QWidget):
    """
    واجهة إدارة الباركودات للأصناف
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.item_manager = ItemManager()
        self.selected_item_id = None # لتخزين ID الصنف المختار

        self.init_ui()
        # لم نعد بحاجة لتحميل الأصناف في القائمة المنسدلة هنا
        self.load_items_table() # لكن ما زلنا بحاجة لتحميلها في جدول الطباعة

    def init_ui(self):
        """
        تهيئة واجهة المستخدم
        """
        main_layout = QVBoxLayout(self)
        self.setWindowTitle("إدارة الباركودات")
        self.setGeometry(100, 100, 800, 600)

        self.tabs = QTabWidget()
        
        self.create_tab_scroll_area = QScrollArea()
        self.create_tab_scroll_area.setWidgetResizable(True)
        self.create_tab_widget = QWidget()
        self.init_create_tab(self.create_tab_widget)
        self.create_tab_scroll_area.setWidget(self.create_tab_widget)
        self.tabs.addTab(self.create_tab_scroll_area, "إنشاء الباركود")

        self.print_tab_scroll_area = QScrollArea()
        self.print_tab_scroll_area.setWidgetResizable(True)
        self.print_tab_widget = QWidget()
        self.init_print_tab(self.print_tab_widget)
        self.print_tab_scroll_area.setWidget(self.print_tab_widget)
        self.tabs.addTab(self.print_tab_scroll_area, "طباعة الباركود")

        self.settings_tab_scroll_area = QScrollArea()
        self.settings_tab_scroll_area.setWidgetResizable(True)
        self.settings_tab_widget = QWidget()
        self.init_settings_tab(self.settings_tab_widget)
        self.settings_tab_scroll_area.setWidget(self.settings_tab_widget)
        self.tabs.addTab(self.settings_tab_scroll_area, "إعدادات الباركود")

        main_layout.addWidget(self.tabs)

    def init_create_tab(self, parent_widget):
        """
        تهيئة تبويب إنشاء الباركود
        """
        layout = QVBoxLayout(parent_widget)
        layout.setSpacing(15)
        layout.setContentsMargins(10, 10, 10, 10)

        # --- *** تعديل: مجموعة اختيار الصنف عبر نافذة منبثقة *** ---
        item_group = QGroupBox("اختيار الصنف")
        item_group.setAlignment(Qt.AlignmentFlag.AlignRight)
        item_layout = QFormLayout(item_group)
        item_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        item_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)

        item_selection_layout = QHBoxLayout()
        self.select_item_button = QPushButton("اختيار صنف...")
        self.select_item_button.clicked.connect(self.open_select_item_dialog)
        self.selected_item_label = QLabel("لم يتم اختيار أي صنف")
        self.selected_item_label.setStyleSheet("padding: 3px; border: 1px solid #ccc; background-color: #f0f0f0;")
        item_selection_layout.addWidget(self.selected_item_label, 1) # يأخذ مساحة أكبر
        item_selection_layout.addWidget(self.select_item_button)
        item_layout.addRow("الصنف المختار:", item_selection_layout)
        # --- *** نهاية التعديل *** ---
        
        self.barcode_value = QLineEdit()
        self.barcode_value.setPlaceholderText("قيمة الباركود (مثال: 123456789012)")
        item_layout.addRow("قيمة الباركود:", self.barcode_value)

        self.auto_generate = QPushButton("توليد تلقائي للباركود")
        self.auto_generate.clicked.connect(self.generate_barcode_value)
        item_layout.addRow("", self.auto_generate)

        layout.addWidget(item_group)

        # باقي الكود في هذه الدالة يبقى كما هو
        # ...
        barcode_options_h_layout = QHBoxLayout()
        barcode_type_group = QGroupBox("نوع الباركود")
        barcode_type_group.setAlignment(Qt.AlignmentFlag.AlignRight)
        barcode_type_layout = QVBoxLayout(barcode_type_group) 
        barcode_type_layout.setAlignment(Qt.AlignmentFlag.AlignTop) 

        self.barcode_type_group = QButtonGroup(self)
        self.code128_radio = QRadioButton("Code 128")
        self.code128_radio.setChecked(True)
        self.barcode_type_group.addButton(self.code128_radio)
        barcode_type_layout.addWidget(self.code128_radio)

        self.ean13_radio = QRadioButton("EAN-13")
        self.barcode_type_group.addButton(self.ean13_radio)
        barcode_type_layout.addWidget(self.ean13_radio)

        self.upc_radio = QRadioButton("UPC-A")
        self.barcode_type_group.addButton(self.upc_radio)
        barcode_type_layout.addWidget(self.upc_radio)

        self.qr_radio = QRadioButton("QR Code")
        self.barcode_type_group.addButton(self.qr_radio)
        barcode_type_layout.addWidget(self.qr_radio)
        barcode_options_h_layout.addWidget(barcode_type_group, 1)

        options_group = QGroupBox("خيارات مظهر الباركود")
        options_group.setAlignment(Qt.AlignmentFlag.AlignRight)
        options_layout = QFormLayout(options_group)
        options_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        options_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)

        self.barcode_width = QSpinBox()
        self.barcode_width.setRange(1, 10)
        self.barcode_width.setValue(2)
        self.barcode_width.setToolTip("عرض وحدة الباركود (لأنواع الباركود الخطية)")
        options_layout.addRow("عرض وحدة الباركود:", self.barcode_width)

        self.barcode_height = QSpinBox()
        self.barcode_height.setRange(10, 150) 
        self.barcode_height.setValue(60)
        self.barcode_height.setToolTip("ارتفاع الباركود (لأنواع الباركود الخطية)")
        options_layout.addRow("ارتفاع الباركود:", self.barcode_height)

        self.show_text = QCheckBox("إظهار النص أسفل الباركود")
        self.show_text.setChecked(True)
        options_layout.addRow("", self.show_text)
        barcode_options_h_layout.addWidget(options_group, 1)
        layout.addLayout(barcode_options_h_layout)
        
        self.create_button = QPushButton("إنشاء وعرض الباركود")
        self.create_button.setIcon(QIcon.fromTheme("document-new")) 
        self.create_button.setStyleSheet("padding: 5px;")
        self.create_button.clicked.connect(self.create_barcode)
        layout.addWidget(self.create_button, 0, Qt.AlignmentFlag.AlignCenter) 

        self.barcode_preview_label = QLabel("معاينة الباركود:")
        self.barcode_preview_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.barcode_preview_label)

        self.barcode_preview = QLabel()
        self.barcode_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.barcode_preview.setMinimumHeight(150)
        self.barcode_preview.setMaximumHeight(300)
        self.barcode_preview.setStyleSheet("border: 1px solid #ccc; background-color: white; margin-top: 5px;")
        layout.addWidget(self.barcode_preview)

        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(10)
        self.save_button = QPushButton("حفظ كصورة")
        self.save_button.setIcon(QIcon.fromTheme("document-save"))
        self.save_button.setStyleSheet("padding: 5px;")
        self.save_button.clicked.connect(self.save_barcode)
        self.save_button.setEnabled(False)
        buttons_layout.addWidget(self.save_button)

        self.print_button = QPushButton("طباعة مباشرة")
        self.print_button.setIcon(QIcon.fromTheme("document-print"))
        self.print_button.setStyleSheet("padding: 5px;")
        self.print_button.clicked.connect(self.print_barcode)
        self.print_button.setEnabled(False)
        buttons_layout.addWidget(self.print_button)

        self.assign_button = QPushButton("تعيين الباركود للصنف")
        self.assign_button.setIcon(QIcon.fromTheme("object-select"))
        self.assign_button.setStyleSheet("padding: 5px;")
        self.assign_button.clicked.connect(self.assign_barcode_to_item)
        self.assign_button.setEnabled(False)
        buttons_layout.addWidget(self.assign_button)
        layout.addLayout(buttons_layout)
        layout.addStretch()

    # --- *** دوال جديدة للتعامل مع النافذة المنبثقة *** ---
    def open_select_item_dialog(self):
        """
        تفتح نافذة اختيار الصنف.
        """
        dialog = SelectItemDialog(self.item_manager, self)
        dialog.item_selected_signal.connect(self.handle_item_selected)
        dialog.exec()

    def handle_item_selected(self, item_data):
        """
        تستقبل الصنف المختار من النافذة المنبثقة وتحدث الواجهة.
        """
        self.selected_item_id = item_data.get('id')
        display_text = f"{item_data.get('item_code', '')} - {item_data.get('name_ar', 'N/A')}"
        self.selected_item_label.setText(display_text)
        self.selected_item_label.setToolTip(display_text)
        # استدعاء الدالة التي كانت مرتبطة بالقائمة المنسدلة سابقًا
        self.item_selected()

    # تعديل الدالة لتعمل مع النظام الجديد
    def item_selected(self):
        """
        [مُعدَّل] معالجة حدث اختيار صنف، مع جلب الباركود المسجل تلقائياً.
        """
        # أولاً، إعادة تعيين الحالة
        self.barcode_value.clear()
        self.barcode_preview.clear()
        self.save_button.setEnabled(False)
        self.print_button.setEnabled(False)
        self.assign_button.setEnabled(False)

        if not self.selected_item_id:
            return

        # ثانياً، محاولة جلب الباركود المسجل
        try:
            barcodes = self.item_manager.get_item_barcodes(self.selected_item_id)
            if barcodes:
                # إذا وجد باركود، يتم وضعه في الحقل وإنشاء معاينة له
                self.barcode_value.setText(barcodes[0]['barcode'])
                self.create_barcode() # استدعاء لإنشاء المعاينة
            # إذا لم يوجد باركود، سيبقى الحقل فارغاً وجاهزاً للإدخال الجديد
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل جلب باركود الصنف: {e}")
        
        # تمكين زر التعيين دائماً عند اختيار صنف
        self.assign_button.setEnabled(True)

    # حذف دالة load_items لأنها لم تعد مطلوبة
    # def load_items(self): ...
    
    # باقي دوال الكلاس تبقى كما هي بدون تغيير جوهري
    # init_print_tab, init_settings_tab, load_items_table, create_checkbox_widget,
    # generate_barcode_value, create_barcode, save_barcode, print_barcode,
    # assign_barcode_to_item, select_all_items, deselect_all_items,
    # print_barcode_labels, create_barcode_labels_image, load_settings,
    # save_settings, apply_default_settings_to_tabs
    # ...
    # (تم نسخ بقية الكود هنا كما هو في الملف الأصلي ليكون الملف كاملاً)

    def init_print_tab(self, parent_widget):
        layout = QVBoxLayout(parent_widget)
        layout.setSpacing(15)
        layout.setContentsMargins(10, 10, 10, 10)
        items_group = QGroupBox("اختيار الأصناف لطباعة ملصقات الباركود")
        items_group.setAlignment(Qt.AlignmentFlag.AlignRight)
        items_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(4)
        self.items_table.setHorizontalHeaderLabels(["طباعة؟", "كود الصنف", "اسم الصنف", "الباركود"])
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.items_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.items_table.setAlternatingRowColors(True)
        items_layout.addWidget(self.items_table)
        select_buttons_layout = QHBoxLayout()
        select_buttons_layout.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.select_all_button = QPushButton("تحديد الكل")
        self.select_all_button.clicked.connect(self.select_all_items)
        select_buttons_layout.addWidget(self.select_all_button)
        self.deselect_all_button = QPushButton("إلغاء تحديد الكل")
        self.deselect_all_button.clicked.connect(self.deselect_all_items)
        select_buttons_layout.addWidget(self.deselect_all_button)
        items_layout.addLayout(select_buttons_layout)
        layout.addWidget(items_group)
        print_options_group = QGroupBox("خيارات تصميم وطباعة الملصقات")
        print_options_group.setAlignment(Qt.AlignmentFlag.AlignRight)
        print_options_layout = QFormLayout(print_options_group)
        print_options_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        print_options_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.label_width = QSpinBox()
        self.label_width.setRange(20, 200)
        self.label_width.setValue(50)
        self.label_width.setSuffix(" مم")
        print_options_layout.addRow("عرض الملصق:", self.label_width)
        self.label_height = QSpinBox()
        self.label_height.setRange(10, 100)
        self.label_height.setValue(30)
        self.label_height.setSuffix(" مم")
        print_options_layout.addRow("ارتفاع الملصق:", self.label_height)
        self.labels_per_row = QSpinBox()
        self.labels_per_row.setRange(1, 10)
        self.labels_per_row.setValue(3)
        print_options_layout.addRow("عدد الملصقات في كل صف على الورقة:", self.labels_per_row)
        self.print_item_name_check = QCheckBox("طباعة اسم الصنف على الملصق")
        self.print_item_name_check.setChecked(True)
        print_options_layout.addRow("", self.print_item_name_check)
        self.print_item_price_check = QCheckBox("طباعة سعر الصنف على الملصق")
        self.print_item_price_check.setChecked(False)
        print_options_layout.addRow("", self.print_item_price_check)
        layout.addWidget(print_options_group)
        self.print_labels_button = QPushButton("طباعة الملصقات المحددة")
        self.print_labels_button.setIcon(QIcon.fromTheme("document-print"))
        self.print_labels_button.setStyleSheet("padding: 5px;")
        self.print_labels_button.clicked.connect(self.print_barcode_labels)
        layout.addWidget(self.print_labels_button, 0, Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()

    def init_settings_tab(self, parent_widget):
        layout = QVBoxLayout(parent_widget)
        layout.setSpacing(15)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        default_settings_group = QGroupBox("الإعدادات الافتراضية لإنشاء الباركود")
        default_settings_group.setAlignment(Qt.AlignmentFlag.AlignRight)
        default_settings_layout = QFormLayout(default_settings_group)
        default_settings_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        default_settings_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.default_barcode_type_combo = QComboBox()
        self.default_barcode_type_combo.addItems(["Code 128", "EAN-13", "UPC-A", "QR Code"])
        default_settings_layout.addRow("نوع الباركود الافتراضي عند الإنشاء:", self.default_barcode_type_combo)
        self.default_barcode_prefix = QLineEdit()
        self.default_barcode_prefix.setPlaceholderText("مثال: 200 (لبداية الأكواد الداخلية)")
        default_settings_layout.addRow("البادئة الافتراضية للباركود المولد تلقائياً:", self.default_barcode_prefix)
        self.auto_generate_barcode_check = QCheckBox("توليد باركود تلقائياً عند إنشاء صنف جديد (إذا لم يتم إدخاله)")
        self.auto_generate_barcode_check.setChecked(True)
        default_settings_layout.addRow("", self.auto_generate_barcode_check)
        layout.addWidget(default_settings_group)
        default_print_settings_group = QGroupBox("الإعدادات الافتراضية لطباعة الملصقات")
        default_print_settings_group.setAlignment(Qt.AlignmentFlag.AlignRight)
        default_print_settings_layout = QFormLayout(default_print_settings_group)
        default_print_settings_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        default_print_settings_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.default_label_width_spin = QSpinBox()
        self.default_label_width_spin.setRange(20, 200)
        self.default_label_width_spin.setValue(50)
        self.default_label_width_spin.setSuffix(" مم")
        default_print_settings_layout.addRow("عرض الملصق الافتراضي:", self.default_label_width_spin)
        self.default_label_height_spin = QSpinBox()
        self.default_label_height_spin.setRange(10, 100)
        self.default_label_height_spin.setValue(30)
        self.default_label_height_spin.setSuffix(" مم")
        default_print_settings_layout.addRow("ارتفاع الملصق الافتراضي:", self.default_label_height_spin)
        self.default_labels_per_row_spin = QSpinBox()
        self.default_labels_per_row_spin.setRange(1, 10)
        self.default_labels_per_row_spin.setValue(3)
        default_print_settings_layout.addRow("عدد الملصقات الافتراضي في الصف:", self.default_labels_per_row_spin)
        layout.addWidget(default_print_settings_group)
        self.save_settings_button = QPushButton("حفظ الإعدادات")
        self.save_settings_button.setIcon(QIcon.fromTheme("document-save"))
        self.save_settings_button.setStyleSheet("padding: 5px;")
        self.save_settings_button.clicked.connect(self.save_settings)
        layout.addWidget(self.save_settings_button, 0, Qt.AlignmentFlag.AlignCenter)
        self.load_settings()

    def load_items_table(self):
        self.items_table.setRowCount(0)
        try:
            items = self.item_manager.get_all_items_summary()
            if items:
                for row_idx, item_row in enumerate(items):
                    item = dict(item_row)
                    self.items_table.insertRow(row_idx)
                    checkbox = QCheckBox()
                    self.items_table.setCellWidget(row_idx, 0, self.create_checkbox_widget(checkbox))
                    item_code_item = QTableWidgetItem(item['item_code'])
                    item_code_item.setData(Qt.ItemDataRole.UserRole, item['id'])
                    self.items_table.setItem(row_idx, 1, item_code_item)
                    self.items_table.setItem(row_idx, 2, QTableWidgetItem(item['name_ar']))
                    barcodes = self.item_manager.get_item_barcodes(item['id'])
                    barcode_value = barcodes[0]['barcode'] if barcodes else ""
                    self.items_table.setItem(row_idx, 3, QTableWidgetItem(barcode_value))
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل جدول الأصناف للطباعة: {e}")

    def create_checkbox_widget(self, checkbox):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.addWidget(checkbox)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(0, 0, 0, 0)
        return widget

    def generate_barcode_value(self):
        if not self.selected_item_id:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار صنف أولاً لتوليد باركود له.")
            return
        item = self.item_manager.get_item_by_id(self.selected_item_id)
        if item:
            prefix = self.default_barcode_prefix.text().strip() or "200"
            item_id_padded = str(item['id']).zfill(9)
            barcode_value_generated = f"{prefix}{item_id_padded}"
            if self.ean13_radio.isChecked() and len(barcode_value_generated) > 12:
                 barcode_value_generated = barcode_value_generated[:12]
            elif self.upc_radio.isChecked() and len(barcode_value_generated) > 11:
                barcode_value_generated = barcode_value_generated[:11]
            self.barcode_value.setText(barcode_value_generated)
            QMessageBox.information(self, "توليد باركود", f"تم اقتراح قيمة الباركود: {barcode_value_generated}")

    def create_barcode(self):
        barcode_data = self.barcode_value.text().strip()
        if not barcode_data:
            self.barcode_preview.clear()
            self.save_button.setEnabled(False)
            self.print_button.setEnabled(False)
            self.assign_button.setEnabled(False)
            return
        try:
            barcode_type_name = ""
            pil_image = None
            options = {
                'module_width': self.barcode_width.value() / 10.0,
                'module_height': self.barcode_height.value(),
                'font_size': 10,
                'text_distance': 5,
                'quiet_zone': 6.5,
            }
            if not self.show_text.isChecked():
                options['write_text'] = False

            if self.code128_radio.isChecked():
                barcode_type_name = "code128"
                writer = ImageWriter()
                writer.set_options(options)
                code = barcode.get(barcode_type_name, barcode_data, writer=writer)
            elif self.ean13_radio.isChecked():
                barcode_type_name = "ean13"
                if not barcode_data.isdigit() or len(barcode_data) not in [12,13]:
                    QMessageBox.warning(self, "خطأ في الإدخال", "باركود EAN-13 يجب أن يتكون من 12 أو 13 رقمًا.")
                    return
                writer = ImageWriter()
                writer.set_options(options)
                code = barcode.get(barcode_type_name, barcode_data, writer=writer)
            elif self.upc_radio.isChecked():
                barcode_type_name = "upca"
                if not barcode_data.isdigit() or len(barcode_data) not in [11,12]:
                    QMessageBox.warning(self, "خطأ في الإدخال", "باركود UPC-A يجب أن يتكون من 11 أو 12 رقمًا.")
                    return
                writer = ImageWriter()
                writer.set_options(options)
                code = barcode.get(barcode_type_name, barcode_data, writer=writer)
            elif self.qr_radio.isChecked():
                barcode_type_name = "qrcode"
                qr = qrcode.QRCode(
                    version=None,
                    error_correction=qrcode.constants.ERROR_CORRECT_L,
                    box_size=max(1, self.barcode_width.value()),
                    border=4,
                )
                qr.add_data(barcode_data)
                qr.make(fit=True)
                pil_image = qr.make_image(fill_color="black", back_color="white")

            if barcode_type_name != "qrcode":
                fp = io.BytesIO()
                code.write(fp)
                fp.seek(0)
                pil_image = Image.open(fp)

            if pil_image:
                buffer = io.BytesIO()
                pil_image.save(buffer, format="PNG")
                buffer.seek(0)
                q_pixmap = QPixmap()
                q_pixmap.loadFromData(buffer.getvalue())
                self.barcode_preview.setPixmap(q_pixmap.scaled(
                    self.barcode_preview.width() -10 , self.barcode_preview.height() -10,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                ))
                self.current_barcode_pil_image = pil_image
                self.save_button.setEnabled(True)
                self.print_button.setEnabled(True)
                if self.selected_item_id is not None:
                    self.assign_button.setEnabled(True)
            else:
                self.barcode_preview.clear()
                self.save_button.setEnabled(False)
                self.print_button.setEnabled(False)
                self.assign_button.setEnabled(False)
        except Exception as e:
            QMessageBox.critical(self, "خطأ غير متوقع", f"حدث خطأ أثناء إنشاء الباركود: {str(e)}")
            self.barcode_preview.clear()
            self.save_button.setEnabled(False)
            self.print_button.setEnabled(False)
            self.assign_button.setEnabled(False)

    def save_barcode(self):
        if not hasattr(self, 'current_barcode_pil_image') or not self.current_barcode_pil_image:
            QMessageBox.warning(self, "تنبيه", "يرجى إنشاء الباركود أولاً لحفظه.")
            return
        default_filename = f"barcode_{self.barcode_value.text().strip()}.png"
        file_path, _ = QFileDialog.getSaveFileName(
            self, "حفظ صورة الباركود", default_filename,
            "PNG Files (*.png);;JPEG Files (*.jpg *.jpeg);;BMP Files (*.bmp);;All Files (*)"
        )
        if not file_path:
            return
        try:
            self.current_barcode_pil_image.save(file_path)
            QMessageBox.information(self, "نجاح", f"تم حفظ الباركود بنجاح في: {file_path}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء حفظ الباركود: {str(e)}")

    def print_barcode(self):
        if not hasattr(self, 'current_barcode_pil_image') or not self.current_barcode_pil_image:
            QMessageBox.warning(self, "تنبيه", "يرجى إنشاء الباركود أولاً لطباعته.")
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        print_dialog = QPrintDialog(printer, self)
        if print_dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmpfile:
                    self.current_barcode_pil_image.save(tmpfile.name)
                    temp_image_path = tmpfile.name
                painter = QPainter()
                painter.begin(printer)
                image_to_print = QPixmap(temp_image_path)
                page_rect = printer.pageRect(QPrinter.Unit.DevicePixel)
                image_size = image_to_print.size()
                image_size.scale(page_rect.size(), Qt.AspectRatioMode.KeepAspectRatio)
                x = (page_rect.width() - image_size.width()) / 2
                y = (page_rect.height() - image_size.height()) / 2
                painter.drawPixmap(int(x), int(y), image_size.width(), image_size.height(), image_to_print)
                painter.end()
                os.unlink(temp_image_path)
                QMessageBox.information(self, "طباعة", "تم إرسال الباركود إلى الطابعة.")
            except Exception as e:
                QMessageBox.critical(self, "خطأ في الطباعة", f"حدث خطأ أثناء محاولة طباعة الباركود: {e}")
                if 'temp_image_path' in locals() and os.path.exists(temp_image_path):
                    os.unlink(temp_image_path)

    def assign_barcode_to_item(self):
        barcode_val = self.barcode_value.text().strip()
        if not self.selected_item_id or not barcode_val:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار صنف وإدخال قيمة للباركود.")
            return
        try:
            success, message = self.item_manager.assign_barcode_to_item(self.selected_item_id, barcode_val)
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.load_items_table()
            else:
                QMessageBox.warning(self, "فشل", message)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء تعيين الباركود: {e}")

    def select_all_items(self):
        for row in range(self.items_table.rowCount()):
            cell_widget = self.items_table.cellWidget(row, 0)
            if cell_widget:
                checkbox = cell_widget.findChild(QCheckBox)
                if checkbox:
                    checkbox.setChecked(True)

    def deselect_all_items(self):
        for row in range(self.items_table.rowCount()):
            cell_widget = self.items_table.cellWidget(row, 0)
            if cell_widget:
                checkbox = cell_widget.findChild(QCheckBox)
                if checkbox:
                    checkbox.setChecked(False)

    def print_barcode_labels(self):
        selected_items_data = []
        for row in range(self.items_table.rowCount()):
            cell_widget = self.items_table.cellWidget(row, 0)
            if cell_widget:
                checkbox = cell_widget.findChild(QCheckBox)
                if checkbox and checkbox.isChecked():
                    item_code = self.items_table.item(row, 1).text()
                    item_name = self.items_table.item(row, 2).text()
                    barcode_val = self.items_table.item(row, 3).text()
                    if not barcode_val:
                        QMessageBox.warning(self, "تنبيه", f"الصنف '{item_name}' ليس لديه باركود مسجل. لا يمكن طباعة ملصق له.")
                        continue
                    selected_items_data.append({
                        'item_code': item_code,
                        'name': item_name,
                        'barcode': barcode_val,
                        'price': "0.00"
                    })
        if not selected_items_data:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد صنف واحد على الأقل يحتوي على باركود لطباعة الملصقات.")
            return
        try:
            labels_pil_image = self.create_barcode_labels_image(selected_items_data)
            if not labels_pil_image:
                QMessageBox.critical(self, "خطأ", "لم يتم إنشاء صورة الملصقات.")
                return
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            print_dialog = QPrintDialog(printer, self)
            if print_dialog.exec() == QDialog.DialogCode.Accepted:
                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmpfile:
                    labels_pil_image.save(tmpfile.name)
                    temp_labels_path = tmpfile.name
                painter = QPainter()
                painter.begin(printer)
                image_to_print = QPixmap(temp_labels_path)
                page_rect = printer.pageRect(QPrinter.Unit.DevicePixel)
                painter.drawPixmap(page_rect, image_to_print, image_to_print.rect())
                painter.end()
                os.unlink(temp_labels_path)
                QMessageBox.information(self, "طباعة الملصقات", "تم إرسال الملصقات إلى الطابعة.")
        except Exception as e:
            QMessageBox.critical(self, "خطأ في طباعة الملصقات", f"حدث خطأ: {str(e)}")
            if 'temp_labels_path' in locals() and os.path.exists(temp_labels_path):
                os.unlink(temp_labels_path)

    def create_barcode_labels_image(self, items_data):
        if not items_data:
            return None
        dpi = 300
        mm_to_px = dpi / 25.4
        label_w_mm = self.label_width.value()
        label_h_mm = self.label_height.value()
        labels_in_row = self.labels_per_row.value()
        label_w_px = int(label_w_mm * mm_to_px)
        label_h_px = int(label_h_mm * mm_to_px)
        num_items = len(items_data)
        num_rows_on_page = (num_items + labels_in_row - 1) // labels_in_row
        page_width_px = label_w_px * labels_in_row
        page_height_px = label_h_px * num_rows_on_page
        page_image = Image.new('RGB', (page_width_px, page_height_px), 'white')
        draw = ImageDraw.Draw(page_image)
        try:
            main_font = ImageFont.truetype("arial.ttf", int(0.04 * label_h_px))
            barcode_text_font = ImageFont.truetype("arial.ttf", int(0.03 * label_h_px))
        except IOError:
            main_font = ImageFont.load_default()
            barcode_text_font = ImageFont.load_default()
            print("لم يتم العثور على خط Arial، تم استخدام الخط الافتراضي.")
        for i, item_info in enumerate(items_data):
            current_row = i // labels_in_row
            current_col = i % labels_in_row
            label_x_offset = current_col * label_w_px
            label_y_offset = current_row * label_h_px
            barcode_pil_img = None
            try:
                bc_writer = ImageWriter()
                bc_options = {
                    'module_height': label_h_px * 0.4,
                    'font_size': 0,
                    'write_text': False,
                    'quiet_zone': 1
                }
                bc_writer.set_options(bc_options)
                code_instance = barcode.get('code128', item_info['barcode'], writer=bc_writer)
                temp_barcode_fp = io.BytesIO()
                code_instance.write(temp_barcode_fp)
                temp_barcode_fp.seek(0)
                barcode_pil_img = Image.open(temp_barcode_fp)
                barcode_max_w = label_w_px * 0.9
                barcode_max_h = label_h_px * 0.5
                barcode_pil_img.thumbnail((barcode_max_w, barcode_max_h), Image.Resampling.LANCZOS)
            except Exception as e:
                print(f"خطأ في إنشاء باركود للملصق: {item_info['barcode']}: {e}")
                draw.text((label_x_offset + 5, label_y_offset + 5), "خطأ في الباركود", fill="red", font=main_font)
                continue
            padding = int(label_w_px * 0.05)
            if barcode_pil_img:
                bc_x = label_x_offset + (label_w_px - barcode_pil_img.width) // 2
                bc_y = label_y_offset + padding
                page_image.paste(barcode_pil_img, (bc_x, bc_y))
                current_y_pos = bc_y + barcode_pil_img.height + padding // 2
            else:
                current_y_pos = label_y_offset + padding
            if self.print_item_name_check.isChecked():
                item_name_text = item_info['name']
                max_name_width = label_w_px - 2 * padding
                while draw.textlength(item_name_text, font=main_font) > max_name_width and len(item_name_text) > 10:
                    item_name_text = item_name_text[:-4] + "..."
                name_text_width = draw.textlength(item_name_text, font=main_font)
                name_x = label_x_offset + (label_w_px - name_text_width) // 2
                draw.text((name_x, current_y_pos), item_name_text, fill="black", font=main_font, anchor="ma")
                current_y_pos += main_font.getbbox("Py")[3] + padding // 2
            if self.print_item_price_check.isChecked():
                price_text = f"السعر: {item_info.get('price', 'N/A')}"
                price_text_width = draw.textlength(price_text, font=main_font)
                price_x = label_x_offset + (label_w_px - price_text_width) // 2
                if current_y_pos + main_font.getbbox("Py")[3] < label_y_offset + label_h_px - padding:
                    draw.text((price_x, current_y_pos), price_text, fill="black", font=main_font, anchor="ma")
                    current_y_pos += main_font.getbbox("Py")[3] + padding // 2
            barcode_str = item_info['barcode']
            barcode_str_width = draw.textlength(barcode_str, font=barcode_text_font)
            str_x = label_x_offset + (label_w_px - barcode_str_width) // 2
            if current_y_pos + barcode_text_font.getbbox("Py")[3] < label_y_offset + label_h_px - padding:
                 text_y_for_barcode_str = label_y_offset + label_h_px - padding - barcode_text_font.getbbox("Py")[3]
                 if text_y_for_barcode_str > current_y_pos:
                    draw.text((str_x, text_y_for_barcode_str), barcode_str, fill="black", font=barcode_text_font, anchor="ma")
        return page_image

    def load_settings(self):
        self.default_barcode_type_combo.setCurrentText("Code 128")
        self.default_barcode_prefix.setText("200")
        self.auto_generate_barcode_check.setChecked(True)
        self.default_label_width_spin.setValue(50)
        self.default_label_height_spin.setValue(30)
        self.default_labels_per_row_spin.setValue(3)
        self.apply_default_settings_to_tabs()

    def save_settings(self):
        QMessageBox.information(self, "نجاح", "تم حفظ الإعدادات (افتراضياً).")
        self.apply_default_settings_to_tabs()

    def apply_default_settings_to_tabs(self):
        default_type = self.default_barcode_type_combo.currentText()
        if default_type == "Code 128": self.code128_radio.setChecked(True)
        elif default_type == "EAN-13": self.ean13_radio.setChecked(True)
        elif default_type == "UPC-A": self.upc_radio.setChecked(True)
        elif default_type == "QR Code": self.qr_radio.setChecked(True)
        self.label_width.setValue(self.default_label_width_spin.value())
        self.label_height.setValue(self.default_label_height_spin.value())
        self.labels_per_row.setValue(self.default_labels_per_row_spin.value())

# --- لتشغيل الواجهة بشكل مستقل للاختبار ---
if __name__ == '__main__':
    import sys
    from PyQt6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    main_window = BarcodeManagerWidget()
    main_window.show()
    sys.exit(app.exec())