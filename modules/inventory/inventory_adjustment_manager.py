# المسار: ui/inventory/inventory_adjustment_manager.py

import sys
import os
from functools import partial
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QAbstractItemView, QGroupBox, QDialog, QComboBox, QDoubleSpinBox, QDateEdit, 
    QTextEdit, QScrollArea, QDialogButtonBox, QRadioButton, QTabWidget
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal
from PyQt6.QtGui import QIcon, QColor
from bidi.algorithm import get_display
import arabic_reshaper
from reporting.pdf_reports import generate_adjustment_pdf

from core.inventory_manager import InventoryManager
from modules.inventory.item_manager import ItemManager as CoreItemManager
from core.session_manager import SessionManager


class ItemSelectionDialog(QDialog):
    def __init__(self, item_manager, parent=None):
        super().__init__(parent)
        self.item_manager = item_manager
        self.selected_item = None
        self.all_items_data = []

        self.setWindowTitle("اختيار صنف")
        self.setModal(True)
        self.setMinimumSize(800, 600)

        self._init_ui()
        self._load_initial_data()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        filters_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بالكود أو اسم الصنف...")
        self.search_input.textChanged.connect(self.filter_table)
        filters_layout.addWidget(QLabel("بحث:"))
        filters_layout.addWidget(self.search_input, 1)
        self.category_filter_combo = QComboBox()
        self.category_filter_combo.currentIndexChanged.connect(self.filter_table)
        filters_layout.addWidget(QLabel("المجموعة:"))
        filters_layout.addWidget(self.category_filter_combo, 1)
        main_layout.addLayout(filters_layout)

        self.items_table = QTableWidget()
        self.items_table.setColumnCount(4)
        self.items_table.setHorizontalHeaderLabels(["ID", "كود الصنف", "اسم الصنف", "المجموعة"])
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.items_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.items_table.setColumnHidden(0, True)
        self.items_table.doubleClicked.connect(self._accept_selection)
        main_layout.addWidget(self.items_table)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("اختيار")
        self.button_box.accepted.connect(self._accept_selection)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)

    def _load_initial_data(self):
        try:
            self.category_filter_combo.addItem("جميع المجموعات", None)
            # نفترض أن item_manager لديه دالة لجلب الفئات
            categories = self.item_manager.get_item_categories() 
            if categories:
                for category in categories:
                    self.category_filter_combo.addItem(category['name'], category['id'])
            # نفترض أن item_manager لديه دالة لجلب الأصناف مع اسم الفئة
            self.all_items_data = self.item_manager.get_all_items_summary() 
            self._populate_table(self.all_items_data)
        except Exception as e:
            QMessageBox.critical(self, "خطأ في تحميل البيانات", f"فشل في جلب البيانات الأولية: {e}")

    def _populate_table(self, items_list):
        self.items_table.setRowCount(0)
        if not items_list: return
        for item in items_list:
            row_pos = self.items_table.rowCount()
            self.items_table.insertRow(row_pos)
            id_item = QTableWidgetItem(str(item.get('id')))
            id_item.setData(Qt.ItemDataRole.UserRole, item)
            self.items_table.setItem(row_pos, 0, id_item)
            self.items_table.setItem(row_pos, 1, QTableWidgetItem(item.get('item_code')))
            self.items_table.setItem(row_pos, 2, QTableWidgetItem(item.get('name_ar')))
            self.items_table.setItem(row_pos, 3, QTableWidgetItem(item.get('category_name', 'N/A')))

    def filter_table(self):
        search_text = self.search_input.text().strip().lower()
        category_id = self.category_filter_combo.currentData()

        # الفلترة تتم على self.all_items_data التي يجب أن تحتوي على item_category_id
        # تأكد من أن الدالة get_all_items_summary تعيد هذا الحقل
        filtered_list = [
            item for item in self.all_items_data
            if (search_text in str(item.get('item_code', '')).lower() or search_text in str(item.get('name_ar', '')).lower())
            and (category_id is None or item.get('item_category_id') == category_id)
        ]
        self._populate_table(filtered_list)

    def _accept_selection(self):
        selected_rows = self.items_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد صنف من القائمة.")
            return
        self.selected_item = self.items_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        self.accept()

    def get_selected_item(self):
        return self.selected_item


class NewAdjustmentDialog(QDialog):
    def __init__(self, item_manager, inventory_manager, parent=None):
        super().__init__(parent)
        self.item_manager = item_manager
        self.inventory_manager = inventory_manager
        self.setWindowTitle("إنشاء تسوية جديدة")
        self.setMinimumSize(800, 600)
        self.setModal(True)
        self.init_ui()
        self._load_combos()

    def init_ui(self):
        layout = QVBoxLayout(self)
        info_group = QGroupBox("معلومات التسوية")
        info_layout = QFormLayout(info_group)
        self.adjustment_date = QDateEdit(QDate.currentDate())
        self.adjustment_date.setCalendarPopup(True)
        self.adjustment_date.setDisplayFormat("yyyy-MM-dd")
        info_layout.addRow("تاريخ التسوية:", self.adjustment_date)
        self.warehouse_combo = QComboBox()
        self.warehouse_combo.currentIndexChanged.connect(self._update_all_rows_stock)
        info_layout.addRow("المخزن*:", self.warehouse_combo)
        type_layout = QHBoxLayout()
        self.increase_radio = QRadioButton("زيادة")
        self.increase_radio.setChecked(True)
        type_layout.addWidget(self.increase_radio)
        self.decrease_radio = QRadioButton("نقصان")
        type_layout.addWidget(self.decrease_radio)
        info_layout.addRow("نوع التسوية*:", type_layout)
        self.adjustment_reason = QComboBox()
        reasons = {"تلف": "damage", "سرقة": "theft", "هدايا": "gifts", "استخدام داخلي": "internal_use", "خطأ في الإدخال": "input_error", "جرد": "inventory_count", "أخرى": "other"}
        for text, data in reasons.items(): self.adjustment_reason.addItem(text, data)
        info_layout.addRow("سبب التسوية:", self.adjustment_reason)
        self.adjustment_description = QTextEdit()
        self.adjustment_description.setPlaceholderText("وصف التسوية")
        info_layout.addRow("الوصف:", self.adjustment_description)
        layout.addWidget(info_group)
        
        items_group = QGroupBox("الأصناف")
        items_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(6)
        self.items_table.setHorizontalHeaderLabels(["كود الصنف", "اسم الصنف", "الكمية الحالية", "الوحدة*", "كمية التسوية*", "ملاحظات"])
        self.items_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        items_layout.addWidget(self.items_table)
        
        items_buttons_layout = QHBoxLayout()
        self.add_item_button = QPushButton("إضافة صنف")
        self.add_item_button.clicked.connect(self.add_item)
        self.remove_item_button = QPushButton("حذف الصنف المحدد")
        self.remove_item_button.clicked.connect(self.remove_item)
        items_buttons_layout.addStretch()
        items_buttons_layout.addWidget(self.add_item_button)
        items_buttons_layout.addWidget(self.remove_item_button)
        items_layout.addLayout(items_buttons_layout)
        layout.addWidget(items_group)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("إنشاء التسوية")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        buttons.accepted.connect(self.handle_create_adjustment)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load_combos(self):
        try:
            warehouses = self.item_manager.get_active_warehouses()
            self.warehouse_combo.clear()
            self.warehouse_combo.addItem("-- اختر المخزن --", None)
            if warehouses:
                for wh in warehouses:
                    self.warehouse_combo.addItem(wh['name'], wh)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل المخازن: {e}")

    def add_item_to_table(self, item, warehouse_id):
        row_idx = self.items_table.rowCount()
        self.items_table.insertRow(row_idx)
        
        item_code_item = QTableWidgetItem(item['item_code'])
        item_code_item.setData(Qt.ItemDataRole.UserRole, item['id'])
        item_code_item.setFlags(item_code_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        name_item = QTableWidgetItem(item['name_ar'])
        name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        current_qty_item = QTableWidgetItem("0.00")
        current_qty_item.setFlags(current_qty_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.items_table.setItem(row_idx, 0, item_code_item)
        self.items_table.setItem(row_idx, 1, name_item)
        self.items_table.setItem(row_idx, 2, current_qty_item)

        uom_combo = QComboBox()
        units = self.item_manager.get_units_for_item(item['id'])
        base_unit_id = self.item_manager.get_item_details(item['id']).get('base_unit_of_measure_id')
        default_index = 0
        if units:
            for i, unit in enumerate(units):
                uom_combo.addItem(unit['name'], unit)
                if unit['id'] == base_unit_id:
                    default_index = i
        uom_combo.setCurrentIndex(default_index)
        uom_combo.currentIndexChanged.connect(partial(self._update_row_stock, row_idx))
        self.items_table.setCellWidget(row_idx, 3, uom_combo)

        adj_qty_spinbox = QDoubleSpinBox()
        adj_qty_spinbox.setRange(0.01, 9999999.99)
        self.items_table.setCellWidget(row_idx, 4, adj_qty_spinbox)
        self.items_table.setItem(row_idx, 5, QTableWidgetItem(""))
        self._update_row_stock(row_idx)

    def _update_row_stock(self, row):
        item_id = self.items_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        warehouse_data = self.warehouse_combo.currentData()
        uom_combo = self.items_table.cellWidget(row, 3)
        unit_data = uom_combo.currentData()

        if not (item_id and warehouse_data and unit_data): return

        current_stock_base = self.inventory_manager.get_item_current_stock(item_id, warehouse_data['id'])
        factor = unit_data.get('conversion_factor', 1.0)
        current_stock_selected_unit = current_stock_base / factor if factor != 0 else 0.0
        self.items_table.item(row, 2).setText(f"{current_stock_selected_unit:.2f}")

    def _update_all_rows_stock(self):
        for row in range(self.items_table.rowCount()):
            self._update_row_stock(row)

    def add_item(self):
        warehouse_data = self.warehouse_combo.currentData()
        if not warehouse_data:
            QMessageBox.warning(self, "تنبيه", "الرجاء اختيار المخزن أولاً قبل إضافة الأصناف.")
            return

        dialog = ItemSelectionDialog(self.item_manager, self)
        if dialog.exec():
            selected_item = dialog.get_selected_item()
            if selected_item:
                for row in range(self.items_table.rowCount()):
                    if self.items_table.item(row, 0).data(Qt.ItemDataRole.UserRole) == selected_item['id']:
                        QMessageBox.warning(self, "تنبيه", "الصنف موجود بالفعل في التسوية.")
                        return
                self.add_item_to_table(selected_item, warehouse_data['id'])

    def remove_item(self):
        current_row = self.items_table.currentRow()
        if current_row >= 0:
            self.items_table.removeRow(current_row)

    def handle_create_adjustment(self):
        if not self.warehouse_combo.currentData():
            QMessageBox.warning(self, "بيانات ناقصة", "يرجى اختيار المخزن.")
            return
        if self.items_table.rowCount() == 0:
            QMessageBox.warning(self, "تنبيه", "يرجى إضافة صنف واحد على الأقل.")
            return
        
        for row in range(self.items_table.rowCount()):
            adj_qty_spinbox = self.items_table.cellWidget(row, 4)
            if adj_qty_spinbox.value() <= 0:
                QMessageBox.warning(self, "كمية غير صالحة", f"كمية التسوية للصنف '{self.items_table.item(row, 1).text()}' يجب أن تكون أكبر من صفر.")
                return
        self.accept()

    def get_adjustment_data(self):
        items = []
        for row in range(self.items_table.rowCount()):
            uom_combo = self.items_table.cellWidget(row, 3)
            adj_qty_spinbox = self.items_table.cellWidget(row, 4)
            items.append({
                'item_id': self.items_table.item(row, 0).data(Qt.ItemDataRole.UserRole),
                'unit_of_measure_id': uom_combo.currentData()['id'],
                'quantity_in_selected_unit': adj_qty_spinbox.value(),
                'notes': self.items_table.item(row, 5).text().strip()
            })
        return {
            "date": self.adjustment_date.date().toString("yyyy-MM-dd"),
            "warehouse_id": self.warehouse_combo.currentData()['id'],
            "type": "increase" if self.increase_radio.isChecked() else "decrease",
            "reason": self.adjustment_reason.currentData(),
            "description": self.adjustment_description.toPlainText().strip(),
            "items": items
        }


class InventoryAdjustmentManagerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.inventory_manager = InventoryManager() 
        self.item_manager = CoreItemManager()
        self._adjustments_data_store = []
        self.init_ui()
        self.load_adjustments_data()
    
    def init_ui(self):
        main_layout = QVBoxLayout(self)
        self.setWindowTitle("إدارة تسويات المخزون")
        self.tabs = QTabWidget()
        self.adjustments_tab = QWidget()
        self.init_adjustments_tab()
        self.tabs.addTab(self.adjustments_tab, "تسويات المخزون")
        self.adjustment_details_tab = QWidget()
        self.init_adjustment_details_tab()
        self.tabs.addTab(self.adjustment_details_tab, "تفاصيل التسوية")
        main_layout.addWidget(self.tabs)
        self.tabs.setTabEnabled(1, False)


    def init_adjustments_tab(self):
        layout = QVBoxLayout(self.adjustments_tab)
        search_group = QGroupBox("البحث والتصفية")
        search_layout = QHBoxLayout(search_group)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث برقم التسوية أو الوصف")
        self.search_input.textChanged.connect(self.filter_adjustments)
        search_layout.addWidget(QLabel("بحث:"))
        search_layout.addWidget(self.search_input)
        layout.addWidget(search_group)
        
        self.adjustments_table = QTableWidget()
        
        # <<< تعديل: زيادة عدد الأعمدة إلى 8 وإعادة ترتيب الرؤوس >>>
        self.adjustments_table.setColumnCount(8)
        self.adjustments_table.setHorizontalHeaderLabels([
            "ID", "رقم التسوية", "التاريخ", "المخزن", "النوع", "السبب", "الوصف", "المستخدم"
        ])
        
        self.adjustments_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.adjustments_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.adjustments_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.adjustments_table.setColumnHidden(0, True)
        self.adjustments_table.doubleClicked.connect(self.open_adjustment_on_doubleclick)
        layout.addWidget(self.adjustments_table)
        
        buttons_layout = QHBoxLayout()
        self.new_adjustment_button = QPushButton("إنشاء تسوية جديدة")
        self.new_adjustment_button.clicked.connect(self.open_new_adjustment_dialog)
        buttons_layout.addWidget(self.new_adjustment_button)
        self.view_adjustment_button = QPushButton("عرض التسوية")
        self.view_adjustment_button.clicked.connect(self.open_selected_adjustment)
        buttons_layout.addWidget(self.view_adjustment_button)
        self.print_adjustment_button = QPushButton("طباعة التسوية")
        self.print_adjustment_button.clicked.connect(self.print_adjustment)
        buttons_layout.addWidget(self.print_adjustment_button)
        self.delete_adjustment_button = QPushButton("حذف التسوية")
        self.delete_adjustment_button.clicked.connect(self.delete_adjustment)
        buttons_layout.addWidget(self.delete_adjustment_button)
        layout.addLayout(buttons_layout)
        
    def init_adjustment_details_tab(self):
        layout = QVBoxLayout(self.adjustment_details_tab)
        info_group = QGroupBox("معلومات التسوية")
        info_layout = QFormLayout(info_group)
        self.detail_adjustment_number = QLabel("-")
        info_layout.addRow("رقم التسوية:", self.detail_adjustment_number)
        self.detail_adjustment_date = QLabel("-")
        info_layout.addRow("تاريخ التسوية:", self.detail_adjustment_date)
        self.detail_warehouse = QLabel("-")
        info_layout.addRow("المخزن:", self.detail_warehouse)
        self.detail_adjustment_type = QLabel("-")
        info_layout.addRow("نوع التسوية:", self.detail_adjustment_type)
        self.detail_adjustment_reason = QLabel("-")
        info_layout.addRow("سبب التسوية:", self.detail_adjustment_reason)
        self.detail_adjustment_description = QLabel("-")
        self.detail_adjustment_description.setWordWrap(True)
        info_layout.addRow("الوصف:", self.detail_adjustment_description)
        self.detail_user = QLabel("-") # إضافة حقل المستخدم
        info_layout.addRow("بواسطة:", self.detail_user)
        layout.addWidget(info_group)
        
        self.adjustment_items_table = QTableWidget()
        self.adjustment_items_table.setColumnCount(5)
        self.adjustment_items_table.setHorizontalHeaderLabels(["كود الصنف", "اسم الصنف", "الكمية", "الوحدة", "ملاحظات"])
        self.adjustment_items_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.adjustment_items_table)
        
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        self.back_button = QPushButton("العودة إلى القائمة")
        self.back_button.clicked.connect(lambda: self.tabs.setCurrentIndex(0))
        buttons_layout.addWidget(self.back_button)
        layout.addLayout(buttons_layout)
    
    def load_adjustments_data(self):
        self.adjustments_table.setRowCount(0)
        try:
            adjustments = self.inventory_manager.get_all_adjustments()
            self._adjustments_data_store = [dict(adj) for adj in adjustments] if adjustments else []
            self.filter_adjustments()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل التسويات: {e}")


    def filter_adjustments(self):
        search_text = self.search_input.text().strip().lower()
        self.adjustments_table.setRowCount(0)
        for adj_data in self._adjustments_data_store:
            text_match = (search_text in adj_data.get('adjustment_number', '').lower() or
                        search_text in adj_data.get('description', '').lower())
            
            if text_match:
                row_idx = self.adjustments_table.rowCount()
                self.adjustments_table.insertRow(row_idx)
                
                # <<< تعديل: وضع البيانات في الأعمدة الصحيحة بالترتيب >>>
                
                # العمود 0: المعرف (مخفي)
                id_item = QTableWidgetItem()
                id_item.setData(Qt.ItemDataRole.UserRole, adj_data["id"])
                self.adjustments_table.setItem(row_idx, 0, id_item)
                
                # العمود 1: رقم التسوية
                self.adjustments_table.setItem(row_idx, 1, QTableWidgetItem(adj_data["adjustment_number"]))
                # العمود 2: التاريخ
                self.adjustments_table.setItem(row_idx, 2, QTableWidgetItem(adj_data["adjustment_date"]))
                # العمود 3: المخزن
                self.adjustments_table.setItem(row_idx, 3, QTableWidgetItem(adj_data["warehouse_name"]))
                # العمود 4: النوع
                self.adjustments_table.setItem(row_idx, 4, QTableWidgetItem(adj_data["type_ar"]))
                # العمود 5: السبب
                self.adjustments_table.setItem(row_idx, 5, QTableWidgetItem(adj_data.get("reason", "")))
                # العمود 6: الوصف
                self.adjustments_table.setItem(row_idx, 6, QTableWidgetItem(adj_data.get("description", "")))
                # العمود 7: المستخدم
                self.adjustments_table.setItem(row_idx, 7, QTableWidgetItem(adj_data.get("user_name", "N/A")))
                
    def open_new_adjustment_dialog(self):
        dialog = NewAdjustmentDialog(self.item_manager, self.inventory_manager, self)
        if dialog.exec():
            new_adj_data = dialog.get_adjustment_data()
            user_id = SessionManager.get_current_user_id()
            if not user_id:
                QMessageBox.critical(self, "خطأ", "لا يوجد مستخدم مسجل.")
                return
            try:
                adj_id, message = self.inventory_manager.create_adjustment(new_adj_data, user_id)
                if adj_id:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_adjustments_data()
                else:
                    QMessageBox.critical(self, "فشل", f"فشل إنشاء التسوية: {message}")
            except Exception as e:
                QMessageBox.critical(self, "خطأ فادح", f"خطأ غير متوقع: {e}")

    def _open_adjustment_details(self, adjustment_id):
        try:
            header, items = self.inventory_manager.get_adjustment_details(adjustment_id)
            if header:
                self.detail_adjustment_number.setText(header.get("adjustment_number", ""))
                self.detail_adjustment_date.setText(header.get("adjustment_date", ""))
                self.detail_warehouse.setText(header.get("warehouse_name", ""))
                self.detail_adjustment_type.setText("زيادة" if header.get("adjustment_type") == "increase" else "نقصان")
                self.detail_adjustment_reason.setText(header.get("reason", ""))
                self.detail_adjustment_description.setText(header.get("description", ""))
                self.detail_user.setText(header.get("user_name", "N/A"))
                
                self.adjustment_items_table.setRowCount(0)
                for row_idx, item in enumerate(items):
                    self.adjustment_items_table.insertRow(row_idx)
                    self.adjustment_items_table.setItem(row_idx, 0, QTableWidgetItem(item['item_code']))
                    self.adjustment_items_table.setItem(row_idx, 1, QTableWidgetItem(item['name_ar']))
                    self.adjustment_items_table.setItem(row_idx, 2, QTableWidgetItem(str(item.get('quantity_in_selected_unit', ''))))
                    self.adjustment_items_table.setItem(row_idx, 3, QTableWidgetItem(item.get('unit_name', '')))
                    self.adjustment_items_table.setItem(row_idx, 4, QTableWidgetItem(item.get('notes', '')))

                self.tabs.setTabEnabled(1, True)
                self.tabs.setCurrentIndex(1)
            else:
                QMessageBox.warning(self, "خطأ", f"لم يتم العثور على التسوية: {adjustment_id}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل جلب التفاصيل: {e}")

    def open_selected_adjustment(self):
        selected_rows = self.adjustments_table.selectionModel().selectedRows()
        if not selected_rows: return
        adj_id = self.adjustments_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        self._open_adjustment_details(adj_id)

    def open_adjustment_on_doubleclick(self, model_index):
        if not model_index.isValid(): return
        adj_id = self.adjustments_table.item(model_index.row(), 0).data(Qt.ItemDataRole.UserRole)
        self._open_adjustment_details(adj_id)
        
    def _generate_and_save_pdf(self, adjustment_id):
        """
        [جديد] دالة مساعدة لجلب تفاصيل تسوية، إنشاء PDF، وحفظه.
        """
        try:
            # 1. جلب البيانات من قاعدة البيانات
            header, items = self.inventory_manager.get_adjustment_details(adjustment_id)
            if not header:
                QMessageBox.warning(self, "خطأ", f"لم يتم العثور على بيانات التسوية بالمعرف: {adjustment_id}")
                return

            # 2. إنشاء مجلد لحفظ التقارير إذا لم يكن موجوداً
            reports_dir = "adjustment_reports"
            os.makedirs(reports_dir, exist_ok=True)
            
            # 3. تحديد اسم ومسار الملف
            file_name = f"Adjustment-{header['adjustment_number']}.pdf"
            file_path = os.path.join(reports_dir, file_name)

            # 4. استدعاء دالة إنشاء الـ PDF
            success, error_message = generate_adjustment_pdf(header, items, file_path)
            
            # 5. عرض رسالة للمستخدم
            if success:
                msg_text_reshaped = get_display(arabic_reshaper.reshape(f"تم حفظ التسوية بنجاح في المسار:\n{file_path}"))
                reply = QMessageBox.information(
                    self, 
                    "نجاح", 
                    msg_text_reshaped,
                    QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Open
                )
                if reply == QMessageBox.StandardButton.Open:
                    try:
                        # فتح المجلد الذي يحتوي على الملف لسهولة الوصول
                        os.startfile(os.path.realpath(reports_dir)) 
                    except Exception as e:
                        QMessageBox.critical(self, "خطأ", f"لم يتمكن من فتح المجلد: {e}")
            else:
                QMessageBox.critical(self, "فشل الطباعة", f"فشل إنشاء ملف الـ PDF: {error_message}")

        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع أثناء عملية الطباعة: {e}")

    def delete_adjustment(self):
        current_row = self.adjustments_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار تسوية أولاً.")
            return

        id_item = self.adjustments_table.item(current_row, 0)
        if not id_item:
            QMessageBox.critical(self, "خطأ", "لا يمكن قراءة بيانات الصف المحدد.")
            return

        adj_id = id_item.data(Qt.ItemDataRole.UserRole)
        adj_number = id_item.text()

        reply = QMessageBox.question(self, "تأكيد الحذف", f"هل أنت متأكد من حذف التسوية رقم {adj_number}؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            if adj_id is None:
                QMessageBox.critical(self, "فشل الحذف", "فشل استرداد معرّف التسوية. لا يمكن المتابعة.")
                return

            try:
                user_id = SessionManager.get_current_user_id()
                success, message = self.inventory_manager.delete_adjustment(adj_id, user_id)
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_adjustments_data()
                else:
                    QMessageBox.critical(self, "فشل الحذف", message)
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء الحذف: {e}")

    def print_adjustment(self):
        current_tab = self.tabs.currentIndex()
        adj_id_to_print = None

        if current_tab == 0:
            selected_rows = self.adjustments_table.selectionModel().selectedRows()
            if not selected_rows:
                QMessageBox.warning(self, "تنبيه", "يرجى اختيار تسوية لطباعتها.")
                return
            adj_id_to_print = self.adjustments_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        
        elif current_tab == 1:
            adj_number = self.detail_adjustment_number.text()
            if not adj_number:
                QMessageBox.warning(self, "تنبيه", "لا توجد تفاصيل تسوية معروضة للطباعة.")
                return
            for adj in self._adjustments_data_store:
                if adj.get('adjustment_number') == adj_number:
                    adj_id_to_print = adj.get('id')
                    break
        
        if adj_id_to_print:
            self._generate_and_save_pdf(adj_id_to_print)
        else:
            QMessageBox.warning(self, "خطأ", "لم يتم العثور على معرّف التسوية للطباعة.")