# accounting_system/ui/sales/sales_quotation_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QDateEdit,
    QDoubleSpinBox, QHeaderView, QTextEdit, QGroupBox,
    QAbstractItemView, QScrollArea, QSizePolicy, QDialog,
    QDialogButtonBox, QCompleter, QFileDialog
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal, QUrl
from PyQt6.QtGui import QIcon, QFont, QDesktopServices
import os
import shutil
from modules.sales.sales_manager import SalesManager
from core.session_manager import SessionManager

# --- نافذة اختيار الأصناف (مُحسَّنة لدعم التحديد المتعدد) ---
class SelectItemForSQDialog(QDialog):
    items_selected_signal = pyqtSignal(list)

    def __init__(self, sales_manager, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.available_items_list = []
        self.setWindowTitle("اختيار الأصناف لعرض السعر")
        self.setModal(True)
        self.setMinimumSize(700, 500)
        self._init_ui()
        self._load_items()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بالكود أو اسم الصنف...")
        self.search_input.textChanged.connect(self._filter_items_table)
        search_layout.addWidget(QLabel("بحث:"))
        search_layout.addWidget(self.search_input)
        layout.addLayout(search_layout)

        self.items_table = QTableWidget()
        
        selection_buttons_layout = QHBoxLayout()
        self.select_all_button = QPushButton("تحديد الكل")
        self.deselect_all_button = QPushButton("إلغاء تحديد الكل")
        self.select_all_button.clicked.connect(self.items_table.selectAll)
        self.deselect_all_button.clicked.connect(self.items_table.clearSelection)
        selection_buttons_layout.addWidget(self.select_all_button)
        selection_buttons_layout.addWidget(self.deselect_all_button)
        selection_buttons_layout.addStretch()
        layout.addLayout(selection_buttons_layout)

        self.items_table.setColumnCount(5)
        self.items_table.setHorizontalHeaderLabels(["ID", "كود الصنف", "اسم الصنف", "السعر الافتراضي", "الوحدة"])
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.items_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.items_table.setColumnHidden(0, True)
        self.items_table.doubleClicked.connect(self._accept_selection)
        layout.addWidget(self.items_table)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("إضافة الأصناف المحددة")
        self.button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        self.button_box.accepted.connect(self._accept_selection)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

    def _load_items(self):
        try:
            self.available_items_list = self.sales_manager.get_active_items_for_so()
            self._populate_items_table(self.available_items_list)
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل الأصناف", f"فشل في تحميل قائمة الأصناف: {e}")

    def _populate_items_table(self, items_to_display):
        self.items_table.setRowCount(0)
        for item_data in items_to_display:
            row_pos = self.items_table.rowCount()
            self.items_table.insertRow(row_pos)
            self.items_table.setItem(row_pos, 0, QTableWidgetItem(str(item_data.get('id'))))
            self.items_table.setItem(row_pos, 1, QTableWidgetItem(item_data.get('item_code')))
            self.items_table.setItem(row_pos, 2, QTableWidgetItem(item_data.get('name_ar')))
            self.items_table.setItem(row_pos, 3, QTableWidgetItem(f"{item_data.get('default_sale_price', 0.0):.2f}"))
            self.items_table.setItem(row_pos, 4, QTableWidgetItem(item_data.get('unit_name')))
            self.items_table.item(row_pos, 0).setData(Qt.ItemDataRole.UserRole, item_data)
        self.items_table.resizeColumnsToContents()

    def _filter_items_table(self):
        filter_text = self.search_input.text().strip().lower()
        if not filter_text: self._populate_items_table(self.available_items_list); return
        filtered = [item for item in self.available_items_list
                    if filter_text in item.get('name_ar', '').lower() or \
                       filter_text in item.get('item_code', '').lower()]
        self._populate_items_table(filtered)

    def _accept_selection(self):
        selected_rows = self.items_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد صنف واحد على الأقل.")
            return
        selected_items = [self.items_table.item(index.row(), 0).data(Qt.ItemDataRole.UserRole) for index in selected_rows]
        if selected_items:
            self.items_selected_signal.emit(selected_items)
            self.accept()

# --- ودجت رأس عرض السعر (لا تغيير، المخزن محذوف بالفعل) ---
class SalesQuotationHeaderWidget(QWidget):
    def __init__(self, sales_manager, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self); layout.setContentsMargins(0, 0, 0, 0)
        self.header_form_layout = QFormLayout(); self.header_form_layout.setSpacing(10)
        self.header_form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.sq_number_label = QLabel("رقم عرض السعر:"); self.sq_number_input = QLineEdit(); self.sq_number_input.setReadOnly(True)
        font_bold = QFont(); font_bold.setBold(True); self.sq_number_input.setFont(font_bold)
        self.header_form_layout.addRow(self.sq_number_label, self.sq_number_input)
        
        self.customer_label = QLabel("العميل:*"); self.customer_combo = QComboBox(); self.customer_combo.setEditable(True)
        self.customer_completer = QCompleter(); self.customer_combo.setCompleter(self.customer_completer)
        self.header_form_layout.addRow(self.customer_label, self.customer_combo)
        
        self.sq_date_label = QLabel("تاريخ عرض السعر:*"); self.sq_date_edit = QDateEdit(QDate.currentDate()); self.sq_date_edit.setCalendarPopup(True); self.sq_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.header_form_layout.addRow(self.sq_date_label, self.sq_date_edit)
        
        self.expiry_date_label = QLabel("تاريخ انتهاء الصلاحية:"); self.expiry_date_edit = QDateEdit(); self.expiry_date_edit.setCalendarPopup(True); self.expiry_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.header_form_layout.addRow(self.expiry_date_label, self.expiry_date_edit)
        
        self.currency_label = QLabel("العملة:*"); self.currency_combo = QComboBox()
        self.header_form_layout.addRow(self.currency_label, self.currency_combo)
        
        self.payment_terms_label = QLabel("شروط الدفع:"); self.payment_terms_combo = QComboBox()
        self.header_form_layout.addRow(self.payment_terms_label, self.payment_terms_combo)
        
        self.status_label = QLabel("الحالة:"); self.status_value_label = QLabel("مسودة"); self.status_value_label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.header_form_layout.addRow(self.status_label, self.status_value_label)
        
        self.notes_label = QLabel("ملاحظات:"); self.notes_input = QTextEdit(); self.notes_input.setFixedHeight(60)
        self.header_form_layout.addRow(self.notes_label, self.notes_input)
        
        layout.addLayout(self.header_form_layout)

    def set_editable(self, editable):
        self.customer_combo.setEnabled(editable)
        self.sq_date_edit.setEnabled(editable)
        self.expiry_date_edit.setEnabled(editable)
        self.currency_combo.setEnabled(editable)
        self.payment_terms_combo.setEnabled(editable)
        self.notes_input.setReadOnly(not editable)

# --- ودجت بنود عرض السعر (مُعدَّل بالكامل لدعم الوحدات المتعددة) ---
class SalesQuotationItemsWidget(QWidget):
    total_changed = pyqtSignal(float)
    COL_SEQ = 0; COL_ITEM_CODE = 1; COL_ITEM_NAME_DESC = 2; COL_QTY = 3; COL_UOM = 4; 
    COL_WAREHOUSE = 5; COL_PRICE = 6; COL_DISC_PERC = 7; 
    COL_LINE_TOTAL = 8; COL_DELETE_BTN = 9; COL_ITEM_ID_HIDDEN = 10

    def __init__(self, sales_manager, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.item_details_cache = {}
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self); main_layout.setContentsMargins(0,0,0,0)
        items_buttons_layout = QHBoxLayout()
        self.add_item_button = QPushButton(QIcon.fromTheme("list-add"), "إضافة أصناف...")
        self.add_item_button.clicked.connect(self._open_select_item_for_sq_dialog)
        items_buttons_layout.addWidget(self.add_item_button)
        items_buttons_layout.addStretch()
        main_layout.addLayout(items_buttons_layout)

        self.items_table = QTableWidget()
        self.items_table.setColumnCount(11) 
        self.items_table.setHorizontalHeaderLabels([
            "م", "كود الصنف", "اسم الصنف/الوصف", "الكمية*", "الوحدة*", "المخزن*", 
            "سعر الوحدة*", "خصم (%)", "الإجمالي", "حذف", "ID الصنف"
        ])
        
        self.items_table.setColumnHidden(self.COL_ITEM_ID_HIDDEN, True)
        self.items_table.horizontalHeader().setSectionResizeMode(self.COL_ITEM_NAME_DESC, QHeaderView.ResizeMode.Stretch)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.items_table.setAlternatingRowColors(True)
        main_layout.addWidget(self.items_table)
        
        total_layout = QHBoxLayout(); self.total_label = QLabel("الإجمالي الكلي:")
        self.total_value_label = QLabel("0.00")
        self.total_value_label.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        total_layout.addStretch()
        total_layout.addWidget(self.total_label); total_layout.addWidget(self.total_value_label)
        main_layout.addLayout(total_layout)

    def _open_select_item_for_sq_dialog(self):
        dialog = SelectItemForSQDialog(self.sales_manager, self)
        dialog.items_selected_signal.connect(self._handle_multiple_items_selected)
        dialog.exec()

    def _handle_multiple_items_selected(self, selected_items: list):
        for item_data in selected_items:
            item_exists = any(
                self.items_table.item(row, self.COL_ITEM_ID_HIDDEN).text() == str(item_data.get('id'))
                for row in range(self.items_table.rowCount())
            )
            if not item_exists:
                self.add_item_row(item_data)
        self.calculate_total_quotation_amount()

    def add_item_row(self, item_data, saved_data=None):
        row = self.items_table.rowCount()
        self.items_table.insertRow(row)
        self.item_details_cache[str(item_data['id'])] = item_data
        
        self.items_table.setItem(row, self.COL_SEQ, QTableWidgetItem(str(row + 1)))
        self.items_table.setItem(row, self.COL_ITEM_CODE, QTableWidgetItem(item_data.get('item_code', '')))
        self.items_table.setItem(row, self.COL_ITEM_ID_HIDDEN, QTableWidgetItem(str(item_data.get('id'))))
        
        desc_text = saved_data.get('description') if saved_data else item_data.get('name_ar', '')
        self.items_table.setCellWidget(row, self.COL_ITEM_NAME_DESC, QLineEdit(desc_text))

        qty_val = float(saved_data.get('quantity_in_selected_unit', 1.0)) if saved_data else 1.0
        qty_spin = QDoubleSpinBox(); qty_spin.setRange(0.01, 999999.99); qty_spin.setValue(qty_val); qty_spin.setDecimals(2)
        self.items_table.setCellWidget(row, self.COL_QTY, qty_spin)
        
        warehouse_combo = QComboBox()
        warehouses = self.sales_manager.get_item_stock_across_warehouses(item_data.get('id'))
        warehouse_combo.addItem("-- اختر --", None)
        if warehouses:
            for wh in warehouses:
                warehouse_combo.addItem(f"{wh['warehouse_name']} (رصيد: {wh['current_quantity']})", wh['warehouse_id'])
            if len(warehouses) == 1: warehouse_combo.setCurrentIndex(1)
        if saved_data and saved_data.get('warehouse_id'):
            idx = warehouse_combo.findData(saved_data['warehouse_id'])
            if idx != -1: warehouse_combo.setCurrentIndex(idx)
        self.items_table.setCellWidget(row, self.COL_WAREHOUSE, warehouse_combo)

        price_val = float(saved_data.get('price_in_selected_unit', item_data.get('default_sale_price', 0.0))) if saved_data else item_data.get('default_sale_price', 0.0)
        price_spin = QDoubleSpinBox(); price_spin.setDecimals(2); price_spin.setRange(0.00, 99999999.99); price_spin.setValue(price_val)
        self.items_table.setCellWidget(row, self.COL_PRICE, price_spin)
        
        disc_val = float(saved_data.get('discount_percentage', 0.0)) if saved_data else 0.0
        disc_perc_spin = QDoubleSpinBox(); disc_perc_spin.setRange(0.0, 100.0); disc_perc_spin.setDecimals(2); disc_perc_spin.setValue(disc_val)
        self.items_table.setCellWidget(row, self.COL_DISC_PERC, disc_perc_spin)
        
        uom_combo = QComboBox()
        uom_options = self.sales_manager.get_uoms_for_item(item_data.get('id'))
        for uom in uom_options:
            uom_combo.addItem(uom['uom_name'], uom)
        
        # <<< بداية الإصلاح: منطق اختيار الوحدة الصحيحة عند تحميل البيانات >>>
        if saved_data and saved_data.get('unit_of_measure_id'):
            saved_uom_id = saved_data['unit_of_measure_id']
            for i in range(uom_combo.count()):
                combo_item_data = uom_combo.itemData(i)
                if isinstance(combo_item_data, dict) and combo_item_data.get('uom_id') == saved_uom_id:
                    uom_combo.setCurrentIndex(i)
                    break
        # <<< نهاية الإصلاح >>>
            
        self.items_table.setCellWidget(row, self.COL_UOM, uom_combo)
        
        total_item = QTableWidgetItem("0.00"); total_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
        self.items_table.setItem(row, self.COL_LINE_TOTAL, total_item)
        delete_btn = QPushButton(QIcon.fromTheme("edit-delete"), ""); delete_btn.setToolTip("حذف البند")
        self.items_table.setCellWidget(row, self.COL_DELETE_BTN, delete_btn)
        
        qty_spin.valueChanged.connect(lambda v, r=row: self.calculate_row_and_total(r))
        price_spin.valueChanged.connect(lambda v, r=row: self.calculate_row_and_total(r))
        disc_perc_spin.valueChanged.connect(lambda v, r=row: self.calculate_row_and_total(r))
        delete_btn.clicked.connect(lambda c, r=row: self.remove_item_row(r))
        uom_combo.currentIndexChanged.connect(lambda i, r=row: self._on_uom_changed(r))
        
        self.calculate_row_and_total(row)

    def _on_uom_changed(self, row):
        uom_combo = self.items_table.cellWidget(row, self.COL_UOM)
        price_spin = self.items_table.cellWidget(row, self.COL_PRICE)
        if not uom_combo or not price_spin: return
        
        selected_uom_data = uom_combo.currentData()
        if selected_uom_data and 'sale_price' in selected_uom_data and selected_uom_data['sale_price'] is not None:
            price_spin.setValue(float(selected_uom_data['sale_price']))
        else: # Fallback to item's default price if unit has no specific price
            item_id_str = self.items_table.item(row, self.COL_ITEM_ID_HIDDEN).text()
            item_master_data = self.item_details_cache.get(item_id_str)
            if item_master_data:
                price_spin.setValue(float(item_master_data.get('default_sale_price', 0.0)))

    def calculate_row_and_total(self, row):
        try:
            qty = self.items_table.cellWidget(row, self.COL_QTY).value()
            price = self.items_table.cellWidget(row, self.COL_PRICE).value()
            disc_p = self.items_table.cellWidget(row, self.COL_DISC_PERC).value()
            subtotal = qty * price
            disc_a = subtotal * (disc_p / 100.0)
            line_total = subtotal - disc_a
            self.items_table.item(row, self.COL_LINE_TOTAL).setText(f"{line_total:.2f}")
            self.calculate_total_quotation_amount()
        except Exception: pass

    def calculate_total_quotation_amount(self):
        total = sum(float(self.items_table.item(r, self.COL_LINE_TOTAL).text().replace(',','')) for r in range(self.items_table.rowCount()))
        self.total_value_label.setText(f"{total:,.2f}")
        self.total_changed.emit(total)

    def remove_item_row(self, row):
        self.items_table.removeRow(row)
        for r in range(self.items_table.rowCount()):
            self.items_table.item(r, self.COL_SEQ).setText(str(r + 1))
        self.calculate_total_quotation_amount()

    def set_editable(self, editable):
        self.add_item_button.setEnabled(editable)
        for r in range(self.items_table.rowCount()):
            for col in [self.COL_ITEM_NAME_DESC, self.COL_QTY, self.COL_UOM, self.COL_WAREHOUSE, self.COL_PRICE, self.COL_DISC_PERC, self.COL_DELETE_BTN]:
                widget = self.items_table.cellWidget(r, col)
                if widget: widget.setEnabled(editable)

    def get_items_data_for_saving(self):
        items = []
        for r in range(self.items_table.rowCount()):
            item_id = int(self.items_table.item(r, self.COL_ITEM_ID_HIDDEN).text())
            qty = self.items_table.cellWidget(r, self.COL_QTY).value()
            uom_combo = self.items_table.cellWidget(r, self.COL_UOM)
            wh_combo = self.items_table.cellWidget(r, self.COL_WAREHOUSE)

            if qty <= 0 or uom_combo.currentIndex() < 0 or not wh_combo.currentData():
                QMessageBox.warning(self, "بيانات ناقصة", f"بيانات غير مكتملة أو غير صالحة في السطر {r+1}."); return None

            uom_data = uom_combo.currentData()
            price = self.items_table.cellWidget(r, self.COL_PRICE).value()
            disc_p = self.items_table.cellWidget(r, self.COL_DISC_PERC).value()
            disc_a = (qty * price) * (disc_p / 100.0)
            
            items.append({
                "item_id": item_id,
                "description": self.items_table.cellWidget(r, self.COL_ITEM_NAME_DESC).text().strip(),
                "warehouse_id": wh_combo.currentData(),
                "unit_of_measure_id": uom_data['uom_id'],
                "quantity_in_selected_unit": qty,
                "price_in_selected_unit": price,
                "discount_percentage": disc_p,
                "discount_amount": round(disc_a, 2),
                "tax_rate": 0.0, "tax_amount": 0.0,
                "total_line_amount": float(self.items_table.item(r, self.COL_LINE_TOTAL).text().replace(',',''))
            })
        if not items: QMessageBox.warning(self, "بيانات ناقصة", "يجب إضافة بند واحد على الأقل."); return None
        return items
    
    def clear_items_data(self):
        self.items_table.setRowCount(0)
        self.item_details_cache.clear()
        self.calculate_total_quotation_amount()

# --- نافذة إضافة/تعديل عرض السعر (مُعدَّلة لتتوافق مع التغييرات) ---
class SalesQuotationDialog(QDialog):
    quotation_saved_signal = pyqtSignal()

    def __init__(self, sales_manager, user_id, sq_id=None, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.user_id = user_id
        self.current_sq_id = sq_id
        self.is_new_quotation = (sq_id is None)
        self.setWindowTitle("إضافة عرض سعر جديد" if self.is_new_quotation else f"تعديل عرض السعر")
        self.setModal(True)
        self.setMinimumSize(850, 650)
        self._init_ui()
        self._connect_signals()
        self._load_reference_data()

        if self.is_new_quotation:
            self._prepare_for_new_quotation()
        else:
            self._load_quotation_for_edit()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True)
        scroll_content_widget = QWidget(); form_container_layout = QVBoxLayout(scroll_content_widget)
        
        self.header_widget = SalesQuotationHeaderWidget(self.sales_manager, parent=self)
        header_group = QGroupBox("معلومات عرض السعر"); header_gb_layout = QVBoxLayout(header_group)
        header_gb_layout.addWidget(self.header_widget); form_container_layout.addWidget(header_group)

        self.items_widget = SalesQuotationItemsWidget(self.sales_manager, parent=self)
        items_group = QGroupBox("بنود عرض السعر"); items_gb_layout = QVBoxLayout(items_group)
        items_gb_layout.addWidget(self.items_widget); form_container_layout.addWidget(items_group)
        items_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        form_container_layout.addStretch(1)
        scroll_area.setWidget(scroll_content_widget)
        main_layout.addWidget(scroll_area)

        self.button_box = QDialogButtonBox()
        self.save_button = self.button_box.addButton("حفظ", QDialogButtonBox.ButtonRole.AcceptRole)
        self.cancel_button = self.button_box.addButton("إلغاء", QDialogButtonBox.ButtonRole.RejectRole)
        main_layout.addWidget(self.button_box)

    def _connect_signals(self):
        self.save_button.clicked.connect(self._save_quotation_triggered)
        self.cancel_button.clicked.connect(self.reject)

    def _load_reference_data(self):
        try:
            customers = self.sales_manager.get_active_customers_for_selection()
            self.header_widget.customer_combo.clear(); self.header_widget.customer_combo.addItem("-- اختر العميل --", None)
            for customer in customers: self.header_widget.customer_combo.addItem(customer.get("name", ""), customer.get("id"))
            
            currencies = self.sales_manager.get_currencies_for_selection()
            self.header_widget.currency_combo.clear(); self.header_widget.currency_combo.addItem("-- اختر العملة --", None)
            for currency in currencies: self.header_widget.currency_combo.addItem(currency.get("name", ""), currency.get("id"))
            
            payment_terms = self.sales_manager.get_payment_terms_for_selection()
            self.header_widget.payment_terms_combo.clear(); self.header_widget.payment_terms_combo.addItem("-- اختر شروط الدفع --", None)
            for term in payment_terms: self.header_widget.payment_terms_combo.addItem(term.get("name", ""), term.get("id"))
        except Exception as e: QMessageBox.critical(self, "خطأ تحميل", f"{e}")

    def _prepare_for_new_quotation(self):
        self.header_widget.sq_number_input.setText(self.sales_manager.generate_sq_number())
        self.header_widget.sq_date_edit.setDate(QDate.currentDate())
        self.header_widget.expiry_date_edit.setDate(QDate.currentDate().addDays(30))
        self.header_widget.set_editable(True)
        self.items_widget.set_editable(True)

    def _load_quotation_for_edit(self):
        try:
            header, items = self.sales_manager.get_sales_quotation_details(self.current_sq_id)
            if not header: QMessageBox.warning(self, "خطأ", "لم يتم العثور على عرض السعر."); self.reject(); return
            
            self.setWindowTitle(f"تعديل عرض السعر رقم: {header.get('quotation_number', self.current_sq_id)}")
            self.header_widget.sq_number_input.setText(header.get("quotation_number", ""))
            
            cust_idx = self.header_widget.customer_combo.findData(header.get("customer_id"))
            if cust_idx != -1: self.header_widget.customer_combo.setCurrentIndex(cust_idx)
            
            self.header_widget.sq_date_edit.setDate(QDate.fromString(header.get("quotation_date"), "yyyy-MM-dd"))
            exp_date = header.get("expiry_date"); self.header_widget.expiry_date_edit.setDate(QDate.fromString(exp_date, "yyyy-MM-dd") if exp_date else QDate())
            
            curr_idx = self.header_widget.currency_combo.findData(header.get("currency_id"))
            if curr_idx != -1: self.header_widget.currency_combo.setCurrentIndex(curr_idx)
            
            term_idx = self.header_widget.payment_terms_combo.findData(header.get("payment_term_id"))
            if term_idx != -1: self.header_widget.payment_terms_combo.setCurrentIndex(term_idx)
            
            self.header_widget.status_value_label.setText(header.get("status", "مسودة"))
            self.header_widget.notes_input.setPlainText(header.get("notes", ""))
            
            self.items_widget.clear_items_data()
            for item_db_data in items:
                item_master_details = self.sales_manager.get_item_details_for_so(item_db_data.get("item_id"))
                if item_master_details:
                    self.items_widget.add_item_row(item_master_details, saved_data=item_db_data)

            is_editable = header.get("status") == "Draft"
            self.header_widget.set_editable(is_editable)
            self.items_widget.set_editable(is_editable)
            self.save_button.setEnabled(is_editable)
        except Exception as e: QMessageBox.critical(self, "خطأ تحميل", f"{e}"); self.reject()

    def _save_quotation_triggered(self):
        header_data = {
            "quotation_number": self.header_widget.sq_number_input.text(),
            "customer_id": self.header_widget.customer_combo.currentData(),
            "quotation_date": self.header_widget.sq_date_edit.date().toString("yyyy-MM-dd"),
            "expiry_date": self.header_widget.expiry_date_edit.date().toString("yyyy-MM-dd") if not self.header_widget.expiry_date_edit.date().isNull() else None,
            "currency_id": self.header_widget.currency_combo.currentData(),
            "payment_term_id": self.header_widget.payment_terms_combo.currentData(),
            "notes": self.header_widget.notes_input.toPlainText().strip(),
            "total_amount": float(self.items_widget.total_value_label.text().replace(',',''))
        }
        if not header_data["customer_id"]: QMessageBox.warning(self,"بيانات ناقصة","الرجاء اختيار العميل."); return
        if not header_data["currency_id"]: QMessageBox.warning(self,"بيانات ناقصة","الرجاء اختيار العملة."); return
        
        items_data = self.items_widget.get_items_data_for_saving()
        if items_data is None: return

        try:
            if self.is_new_quotation:
                sq_id, message = self.sales_manager.add_sales_quotation(header_data, items_data, self.user_id)
            else:
                sq_id, message = self.sales_manager.update_sales_quotation(self.current_sq_id, header_data, items_data, self.user_id)
            
            if sq_id:
                QMessageBox.information(self, "نجاح", message)
                self.quotation_saved_signal.emit()
                self.accept()
            else:
                QMessageBox.critical(self, "فشل", message)
        except Exception as e: QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع: {e}")

# --- الودجت الرئيسي لعروض الأسعار (لا تغييرات جوهرية) ---
class SalesQuotationWidget(QWidget):
    PERMISSION_MANAGE = "sales.quotations.manage"
    PERMISSION_VIEW = "sales.quotations.view"
    PERMISSION_CREATE = "sales.quotations.create"
    PERMISSION_EDIT = "sales.quotations.edit"
    PERMISSION_CONFIRM = "sales.quotations.confirm"
    PERMISSION_CANCEL = "sales.quotations.cancel"
    PERMISSION_CONVERT = "sales.quotations.convert_to_so"
    PERMISSION_PRINT = "sales.quotations.print"
    sales_orders_created_signal = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = SessionManager.get_current_user_id()
        self.setWindowTitle("إدارة عروض الأسعار")
        self.sales_manager = SalesManager()
        self.current_sq_id_selected_in_table = None
        self._init_ui()
        self._connect_signals()
        self.apply_permissions_to_ui()
        self.load_sales_quotations_data()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        self.main_buttons_layout = QHBoxLayout()
        self.new_sq_button = QPushButton(QIcon.fromTheme("document-new"), "عرض سعر جديد")
        self.edit_sq_button = QPushButton(QIcon.fromTheme("document-edit"), "تعديل المحدد")
        self.confirm_sq_button = QPushButton(QIcon.fromTheme("dialog-ok"), "تأكيد المحدد")
        self.cancel_sq_button = QPushButton(QIcon.fromTheme("edit-delete"), "إلغاء المحدد")
        self.convert_to_so_button = QPushButton(QIcon.fromTheme("document-send"), "تحويل إلى أمر بيع")
        self.print_sq_button = QPushButton(QIcon.fromTheme("document-print"), "طباعة المحدد")
        
        buttons = [self.new_sq_button, self.edit_sq_button, self.confirm_sq_button, 
                   self.cancel_sq_button, self.convert_to_so_button, self.print_sq_button]
        for btn in buttons: self.main_buttons_layout.addWidget(btn)
        self.main_buttons_layout.addStretch()
        main_layout.addLayout(self.main_buttons_layout)

        self.sqs_table = QTableWidget()
        self.sqs_table.setColumnCount(7)
        self.sqs_table.setHorizontalHeaderLabels(["ID", "رقم العرض", "التاريخ", "العميل", "الإجمالي", "العملة", "الحالة"])
        self.sqs_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sqs_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sqs_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.sqs_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.sqs_table.setAlternatingRowColors(True); self.sqs_table.setColumnHidden(0, True)
        main_layout.addWidget(self.sqs_table)
        
    def _connect_signals(self):
        self.new_sq_button.clicked.connect(lambda: self.open_new_or_edit_sq_dialog(edit_mode=False))
        self.edit_sq_button.clicked.connect(lambda: self.open_new_or_edit_sq_dialog(edit_mode=True))
        self.sqs_table.doubleClicked.connect(self.handle_table_double_click)
        self.sqs_table.itemSelectionChanged.connect(self._update_action_buttons_state)
        self.confirm_sq_button.clicked.connect(self.confirm_selected_quotation)
        self.cancel_sq_button.clicked.connect(self.cancel_selected_quotation)
        self.convert_to_so_button.clicked.connect(self.convert_to_sales_order)
        self.print_sq_button.clicked.connect(self.print_selected_quotation)

    def apply_permissions_to_ui(self):
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        if not can_view:
            for i in range(self.layout().count()): self.layout().itemAt(i).widget().hide()
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك صلاحية لعرض هذه الشاشة.")
            return

        can_create = SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        self.new_sq_button.setEnabled(can_create)
        self._update_action_buttons_state()

    def _update_action_buttons_state(self):
        selected_rows = self.sqs_table.selectionModel().selectedRows()
        has_selection = bool(selected_rows)
        self.current_sq_id_selected_in_table = None
        current_status = ""

        if has_selection:
            row = selected_rows[0].row()
            self.current_sq_id_selected_in_table = int(self.sqs_table.item(row, 0).text())
            current_status = self.sqs_table.item(row, 6).text().lower()
        
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_edit = SessionManager.has_permission(self.PERMISSION_EDIT)
        can_confirm = SessionManager.has_permission(self.PERMISSION_CONFIRM)
        can_cancel = SessionManager.has_permission(self.PERMISSION_CANCEL)
        can_convert = SessionManager.has_permission(self.PERMISSION_CONVERT)
        can_print = SessionManager.has_permission(self.PERMISSION_PRINT)
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)

        self.edit_sq_button.setEnabled(has_selection and current_status == "draft" and (can_edit or can_manage))
        self.confirm_sq_button.setEnabled(has_selection and current_status == "draft" and (can_confirm or can_manage))
        self.cancel_sq_button.setEnabled(has_selection and current_status in ["draft", "confirmed"] and (can_cancel or can_manage))
        self.convert_to_so_button.setEnabled(has_selection and current_status == "confirmed" and (can_convert or can_manage))
        self.print_sq_button.setEnabled(has_selection and (can_print or can_view or can_manage))

    def load_sales_quotations_data(self):
        if not (SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
             self.sqs_table.setRowCount(0); return
        try:
            quotations = self.sales_manager.get_all_sales_quotations_summary()
            self.sqs_table.setRowCount(0)
            for r, sq in enumerate(quotations):
                self.sqs_table.insertRow(r)
                self.sqs_table.setItem(r, 0, QTableWidgetItem(str(sq.get("id"))))
                self.sqs_table.setItem(r, 1, QTableWidgetItem(sq.get("quotation_number")))
                self.sqs_table.setItem(r, 2, QTableWidgetItem(sq.get("quotation_date")))
                self.sqs_table.setItem(r, 3, QTableWidgetItem(sq.get("customer_name")))
                total_item = QTableWidgetItem(f"{sq.get('total_amount',0.0):,.2f}")
                total_item.setTextAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
                self.sqs_table.setItem(r, 4, total_item)
                self.sqs_table.setItem(r, 5, QTableWidgetItem(sq.get("currency_code")))
                self.sqs_table.setItem(r, 6, QTableWidgetItem(sq.get("status")))
            self.sqs_table.resizeColumnsToContents()
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل", f"فشل في تحميل عروض الأسعار: {e}")
        self._update_action_buttons_state()

    def open_new_or_edit_sq_dialog(self, edit_mode=False):
        if edit_mode:
            if not (SessionManager.has_permission(self.PERMISSION_EDIT) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
                QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك صلاحية لتعديل عروض الأسعار."); return
            selected_rows = self.sqs_table.selectionModel().selectedRows()
            if not selected_rows: QMessageBox.information(self,"تنبيه","الرجاء تحديد عرض سعر لتعديله."); return
            sq_id_to_process = int(self.sqs_table.item(selected_rows[0].row(), 0).text())
        else:
            if not (SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
                QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك صلاحية لإنشاء عروض أسعار جديدة."); return
            sq_id_to_process = None
        
        dialog = SalesQuotationDialog(self.sales_manager, self.user_id, sq_id_to_process, self)
        dialog.quotation_saved_signal.connect(self.load_sales_quotations_data)
        dialog.exec()

    def handle_table_double_click(self, index):
        if SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE):
            self.open_new_or_edit_sq_dialog(edit_mode=True)
        else:
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك صلاحية لعرض تفاصيل عروض الأسعار.")

    def confirm_selected_quotation(self):
        if not (SessionManager.has_permission(self.PERMISSION_CONFIRM) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك صلاحية لتأكيد عروض الأسعار."); return
        if not self.current_sq_id_selected_in_table: return
        reply = QMessageBox.question(self,"تأكيد", "هل تريد تأكيد عرض السعر المحدد؟", QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            success, message = self.sales_manager.confirm_sales_quotation(self.current_sq_id_selected_in_table, self.user_id)
            if success: QMessageBox.information(self, "نجاح", message); self.load_sales_quotations_data()
            else: QMessageBox.critical(self, "فشل", message)

    def cancel_selected_quotation(self):
        if not (SessionManager.has_permission(self.PERMISSION_CANCEL) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك صلاحية لإلغاء عروض الأسعار."); return
        if not self.current_sq_id_selected_in_table: return
        reply = QMessageBox.question(self,"تأكيد الإلغاء", "هل تريد إلغاء عرض السعر المحدد؟", QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            success, message = self.sales_manager.cancel_sales_quotation(self.current_sq_id_selected_in_table, self.user_id)
            if success: QMessageBox.information(self, "نجاح", message); self.load_sales_quotations_data()
            else: QMessageBox.critical(self, "فشل", message)

    def convert_to_sales_order(self):
        if not (SessionManager.has_permission(self.PERMISSION_CONVERT) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك صلاحية لتحويل عروض الأسعار."); return
        if not self.current_sq_id_selected_in_table: return
        reply = QMessageBox.question(self,"تأكيد التحويل", "هل تريد تحويل عرض السعر المحدد إلى أمر بيع؟", QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            so_ids, message = self.sales_manager.convert_quotation_to_so(self.current_sq_id_selected_in_table, self.user_id)
            if so_ids:
                QMessageBox.information(self, "نجاح", message)
                self.load_sales_quotations_data()
                self.sales_orders_created_signal.emit()
            else:
                QMessageBox.warning(self, "فشل التحويل", message)

    def print_selected_quotation(self):
        if not (SessionManager.has_permission(self.PERMISSION_PRINT) or SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك صلاحية لطباعة عروض الأسعار."); return
        if not self.current_sq_id_selected_in_table: return
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.sales_manager.generate_quotation_pdf(self.current_sq_id_selected_in_table, self.user_id)
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if file_path:
                suggested_filename = os.path.basename(file_path)
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ عرض السعر كـ PDF", suggested_filename, "PDF Files (*.pdf)")
                if save_path:
                    shutil.copy(file_path, save_path)
                    msg_box = QMessageBox(self); msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ الملف بنجاح.\nهل تريد فتح الملف؟"); msg_box.setWindowTitle("نجاح الطباعة")
                    open_button = msg_box.addButton("فتح الملف", QMessageBox.ButtonRole.ActionRole)
                    msg_box.addButton("موافق", QMessageBox.ButtonRole.AcceptRole)
                    msg_box.exec()
                    if msg_box.clickedButton() == open_button:
                        QDesktopServices.openUrl(QUrl.fromLocalFile(save_path))
            else:
                QMessageBox.critical(self, "فشل الطباعة", message)
        except Exception as e:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع أثناء الطباعة: {e}")

