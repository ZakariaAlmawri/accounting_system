# accounting_system/ui/sales/sales_return_widget.py

import sys
import traceback
from PyQt6.QtCore import QDate, Qt, pyqtSignal, QUrl
from PyQt6.QtGui import QIcon, QDesktopServices
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QDateEdit,
    QDoubleSpinBox, QHeaderView, QTextEdit, QGroupBox, QApplication,
    QAbstractItemView, QScrollArea, QDialog, QDialogButtonBox, QCheckBox,QTabWidget
)
from modules.sales.sales_manager import SalesManager
from core.session_manager import SessionManager
from modules.purchases.purchase_exceptions import (ValidationError, DatabaseError, WorkflowError, PermissionError)

# The ItemSelectionDialog remains unchanged from your provided file.
class ItemSelectionDialog(QDialog):
    items_selected_signal = pyqtSignal(list)
    def __init__(self, sales_manager: SalesManager, parent=None, multi_select=False):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.setWindowTitle("اختيار الأصناف")
        self.setModal(True)
        self.setMinimumSize(700, 500)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        layout = QVBoxLayout(self)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بالكود أو اسم الصنف...")
        self.search_input.textChanged.connect(self._filter_items)
        layout.addWidget(self.search_input)
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(4)
        self.items_table.setHorizontalHeaderLabels(["السعر", "الوحدة", "اسم الصنف", "ID"])
        self.items_table.setColumnHidden(3, True)
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection if multi_select else QAbstractItemView.SelectionMode.SingleSelection)
        self.items_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.items_table.doubleClicked.connect(self._accept_selection)
        layout.addWidget(self.items_table)
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.accepted.connect(self._accept_selection)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)
        self._load_items()
    def _load_items(self):
        try:
            self.all_items = self.sales_manager.get_active_items_for_so()
            self._populate_table(self.all_items)
        except Exception as e: QMessageBox.critical(self, "خطأ", f"فشل تحميل الأصناف: {e}")
    def _populate_table(self, items):
        self.items_table.setRowCount(0)
        for item in items:
            row = self.items_table.rowCount()
            self.items_table.insertRow(row)
            self.items_table.setItem(row, 0, QTableWidgetItem(f"{item['default_sale_price']:.2f}"))
            self.items_table.setItem(row, 1, QTableWidgetItem(item['unit_name']))
            self.items_table.setItem(row, 2, QTableWidgetItem(f"{item['item_code']} - {item['name_ar']}"))
            self.items_table.setItem(row, 3, QTableWidgetItem(str(item['id'])))
    def _filter_items(self):
        filter_text = self.search_input.text().lower()
        if not filter_text: self._populate_table(self.all_items); return
        filtered_items = [item for item in self.all_items if filter_text in item['name_ar'].lower() or filter_text in item['item_code'].lower()]
        self._populate_table(filtered_items)
    def _accept_selection(self):
        selected_rows = self.items_table.selectionModel().selectedRows()
        if not selected_rows: QMessageBox.warning(self, "تنبيه", "الرجاء تحديد صنف واحد على الأقل."); return
        selected_items = []
        for row in selected_rows:
            item_id = int(self.items_table.item(row.row(), 3).text())
            item_details = next((item for item in self.all_items if item['id'] == item_id), None)
            if item_details: selected_items.append(item_details)
        self.items_selected_signal.emit(selected_items); self.accept()

class SalesReturnDialog(QDialog):
    return_saved_signal = pyqtSignal(int)
    PERMISSION_MANAGE = "sales.returns.manage"
    PERMISSION_EDIT = "sales.returns.edit"
    PERMISSION_APPROVE = "sales.returns.approve"

    def __init__(self, sales_manager: SalesManager, user_id: int, return_id: int = None, from_invoice_id: int = None, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.user_id = user_id
        self.current_return_id = return_id
        self.linked_invoice_id = from_invoice_id
        self.current_return_status = "Draft"
        self.current_return_type = "direct"
        self.setWindowTitle("مرتجع مبيعات")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumSize(900, 600)
        self._init_ui()
        self._connect_signals()
        self.load_initial_lookups()
        if self.current_return_id:
            self.setWindowTitle(f"تعديل/عرض مرتجع مبيعات (ID: {self.current_return_id})")
            self._load_return_data()
        elif self.linked_invoice_id:
            self.setWindowTitle(f"إنشاء مرتجع من فاتورة مبيعات (Invoice ID: {self.linked_invoice_id})")
            self.current_return_type = 'invoice_based'
            self._load_from_invoice()
        else:
            self.setWindowTitle("إنشاء مرتجع مبيعات مباشر")
            self._prepare_new_direct_return()
        self._apply_dialog_permissions_and_state()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True)
        content_widget = QWidget(); layout = QVBoxLayout(content_widget)
        scroll_area.setWidget(content_widget); main_layout.addWidget(scroll_area)
        top_info_group = QGroupBox(); top_info_layout = QHBoxLayout(top_info_group)
        self.return_number_label = QLabel("..."); self.status_label = QLabel("مسودة")
        top_info_layout.addWidget(QLabel("<b>رقم المرتجع (النظام):</b>")); top_info_layout.addWidget(self.return_number_label)
        top_info_layout.addStretch()
        top_info_layout.addWidget(QLabel("<b>حالة المرتجع:</b>")); top_info_layout.addWidget(self.status_label)
        layout.addWidget(top_info_group)
        main_data_layout = QHBoxLayout()
        essential_group = QGroupBox("بيانات أساسية")
        essential_form = QFormLayout(essential_group)
        essential_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.customer_combo = QComboBox(editable=True); self.customer_combo.setPlaceholderText("ابحث أو اختر عميلاً...")
        essential_form.addRow("العميل*:", self.customer_combo)
        self.return_date_edit = QDateEdit(QDate.currentDate(), calendarPopup=True, displayFormat="yyyy-MM-dd")
        essential_form.addRow("تاريخ المرتجع*:", self.return_date_edit)
        
        # --- Warehouse ComboBox REMOVED from header ---

        self.currency_combo = QComboBox(); self.currency_combo.setPlaceholderText("اختر عملة...")
        essential_form.addRow("العملة*:", self.currency_combo)
        main_data_layout.addWidget(essential_group, 1)
        additional_group = QGroupBox("بيانات إضافية ومرجعية")
        additional_layout = QVBoxLayout(additional_group)
        additional_form = QFormLayout(); additional_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.reason_edit = QLineEdit()
        additional_form.addRow("سبب الإرجاع:", self.reason_edit)
        self.invoice_ref_label = QLabel("غير مرتبط")
        additional_form.addRow("الفاتورة المرجعية:", self.invoice_ref_label)
        self.restock_items_checkbox = QCheckBox("إعادة الأصناف إلى المخزون"); self.restock_items_checkbox.setChecked(True)
        additional_layout.addLayout(additional_form); additional_layout.addWidget(self.restock_items_checkbox); additional_layout.addStretch()
        main_data_layout.addWidget(additional_group, 1)
        layout.addLayout(main_data_layout)
        
        items_group = QGroupBox("بنود المرتجع")
        items_v_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        # --- Column Count and Labels UPDATED ---
        self.items_table.setColumnCount(9)
        self.items_table.setHorizontalHeaderLabels(["الإجمالي", "سعر الوحدة*", "الكمية المرتجعة*", "المخزن المستلم*", "الوحدة", "اسم الصنف", "كود الصنف", "ID_Item_Hidden", "ID_Ref_Item_Hidden"])
        self.col_line_total = 0; self.col_unit_price = 1; self.col_quantity = 2; self.col_warehouse = 3
        self.col_uom = 4; self.col_item_name = 5; self.col_item_code = 6;
        self.col_item_id_hidden = 7; self.col_ref_item_id_hidden = 8;
        
        self.items_table.setColumnHidden(self.col_item_id_hidden, True); self.items_table.setColumnHidden(self.col_ref_item_id_hidden, True)
        header = self.items_table.horizontalHeader(); header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(self.col_item_name, QHeaderView.ResizeMode.Stretch)
        items_v_layout.addWidget(self.items_table)
        item_actions_layout = QHBoxLayout()
        self.add_item_direct_button = QPushButton("إضافة صنف"); self.add_item_direct_button.setIcon(QIcon.fromTheme("list-add"))
        self.remove_item_button = QPushButton("حذف الصنف المحدد"); self.remove_item_button.setIcon(QIcon.fromTheme("list-remove"))
        item_actions_layout.addWidget(self.add_item_direct_button); item_actions_layout.addWidget(self.remove_item_button); item_actions_layout.addStretch()
        items_v_layout.addLayout(item_actions_layout)
        layout.addWidget(items_group)
        
        summary_notes_layout = QHBoxLayout()
        notes_group = QGroupBox("ملاحظات عامة على المرتجع"); notes_v_layout = QVBoxLayout(notes_group)
        self.return_notes_edit = QTextEdit(); notes_v_layout.addWidget(self.return_notes_edit)
        summary_notes_layout.addWidget(notes_group, 2)
        summary_group = QGroupBox("إجماليات المرتجع"); summary_form = QFormLayout(summary_group)
        self.total_label = QLabel("0.00"); summary_form.addRow("<b>الإجمالي العام للمرتجع:</b>", self.total_label)
        summary_notes_layout.addWidget(summary_group, 1); layout.addLayout(summary_notes_layout)
        
        self.button_box = QDialogButtonBox(); self.button_box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.save_button = self.button_box.addButton("حفظ كمسودة", QDialogButtonBox.ButtonRole.AcceptRole); self.save_button.setIcon(QIcon.fromTheme("document-save"))
        self.approve_button = self.button_box.addButton("اعتماد المرتجع", QDialogButtonBox.ButtonRole.ApplyRole); self.approve_button.setIcon(QIcon.fromTheme("dialog-ok-apply"))
        self.close_button = self.button_box.addButton("إغلاق", QDialogButtonBox.ButtonRole.RejectRole)
        main_layout.addWidget(self.button_box)

    def _connect_signals(self):
        self.save_button.clicked.connect(self.save_return_action)
        self.approve_button.clicked.connect(self.approve_return_action)
        self.close_button.clicked.connect(self.reject)
        self.add_item_direct_button.clicked.connect(self.open_item_selection_for_direct_return)
        self.remove_item_button.clicked.connect(self.remove_selected_item_row)

    def load_initial_lookups(self):
        try:
            customers = self.sales_manager.get_active_customers_for_selection()
            self.customer_combo.clear(); self.customer_combo.addItem("-- اختر عميلاً --", None)
            if customers:
                for c in customers: self.customer_combo.addItem(c['name'], c['id'])
            # Warehouse lookup is removed from header, but we still need it for the item rows
            self.active_warehouses = self.sales_manager.get_active_warehouses_for_selection()
            currencies = self.sales_manager.get_currencies_for_selection()
            self.currency_combo.clear(); self.currency_combo.addItem("-- اختر عملة --", None)
            if currencies:
                for c in currencies: self.currency_combo.addItem(c['name'], c['id'])
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل", f"فشل تحميل بيانات أولية: {e}")

    def _load_return_data(self):
        if not self.current_return_id: return
        try:
            return_data = self.sales_manager.get_sales_return_details(self.current_return_id)
            if not return_data or not return_data['header']:
                QMessageBox.critical(self, "خطأ", f"مرتجع مبيعات ID: {self.current_return_id} غير موجود."); self.reject(); return
            
            header = return_data['header']
            self.current_return_status = header['status']
            self.current_return_type = 'invoice_based' if header.get('sales_invoice_id') else 'direct'
            self.return_number_label.setText(header['return_number'])
            self.status_label.setText(self.current_return_status)
            self.return_date_edit.setDate(QDate.fromString(header['return_date'], "yyyy-MM-dd"))
            customer_idx = self.customer_combo.findData(header['customer_id']); self.customer_combo.setCurrentIndex(customer_idx if customer_idx != -1 else 0)
            curr_idx = self.currency_combo.findData(header['currency_id']); self.currency_combo.setCurrentIndex(curr_idx if curr_idx != -1 else 0)
            self.linked_invoice_id = header.get('sales_invoice_id')
            self.invoice_ref_label.setText(header.get('invoice_number', 'غير مرتبط') if self.linked_invoice_id else 'غير مرتبط')
            self.reason_edit.setText(header.get('reason',''))
            self.restock_items_checkbox.setChecked(bool(header.get('restock_items',1)))
            
            self._populate_return_items_table(return_data.get('items',[]))
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل بيانات المرتجع: {e}")
            self.reject()


    # In file: sales_return_widget.py

    def _populate_return_items_table(self, items_data):
        self.items_table.setRowCount(0)
        self.items_table.blockSignals(True)
        for item_data_row in items_data:
            row = self.items_table.rowCount()
            self.items_table.insertRow(row)
            
            # تخزين البيانات الأساسية في الأعمدة المخفية
            self.items_table.setItem(row, self.col_item_id_hidden, QTableWidgetItem(str(item_data_row['item_id'])))
            ref_id = item_data_row.get('sales_invoice_item_id') or item_data_row.get('id')
            self.items_table.setItem(row, self.col_ref_item_id_hidden, QTableWidgetItem(str(ref_id) if ref_id else ''))

            # عرض البيانات النصية
            self.items_table.setItem(row, self.col_item_code, QTableWidgetItem(item_data_row['item_code']))
            self.items_table.setItem(row, self.col_item_name, QTableWidgetItem(item_data_row.get('item_name', item_data_row.get('description', ''))))
            self.items_table.setItem(row, self.col_uom, QTableWidgetItem(item_data_row.get('unit_of_measure_name', '')))
            
            # --- بداية الحل: عرض المخزن كنص ثابت وتخزين الـ ID ---
            warehouse_name = item_data_row.get('warehouse_name', 'غير محدد')
            warehouse_id = item_data_row.get('warehouse_id')
            warehouse_item = QTableWidgetItem(warehouse_name)
            # جعل الخلية غير قابلة للتعديل
            warehouse_item.setFlags(warehouse_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            # تخزين الـ ID في الخلية لاستخدامه لاحقاً عند الحفظ
            warehouse_item.setData(Qt.ItemDataRole.UserRole, warehouse_id)
            self.items_table.setItem(row, self.col_warehouse, warehouse_item)
            # --- نهاية الحل ---

            # ودجت الكمية
            max_qty = float(item_data_row.get('returnable_quantity', item_data_row.get('quantity_returned', 1.0)))
            qty_spin = QDoubleSpinBox()
            qty_spin.setRange(0.001, max_qty)
            qty_spin.setDecimals(2)
            qty_spin.setValue(max_qty)
            qty_spin.valueChanged.connect(lambda value, r=row: self.update_line_total(r))
            self.items_table.setCellWidget(row, self.col_quantity, qty_spin)

            # ودجت السعر
            price_val = float(item_data_row.get('unit_price', 0.0))
            price_spin = QDoubleSpinBox()
            price_spin.setRange(0.00, 999999999.00)
            price_spin.setDecimals(2)
            price_spin.setValue(price_val)
            price_spin.valueChanged.connect(lambda value, r=row: self.update_line_total(r))
            self.items_table.setCellWidget(row, self.col_unit_price, price_spin)
            
            self.update_line_total(row)
        self.items_table.blockSignals(False)
        self.calculate_overall_totals()
        self.items_table.resizeColumnsToContents()
        
    # In file: sales_return_widget.py

    def _collect_data_for_return(self):
        # تم حذف المخزن من بيانات الرأس
        header = {
            'return_date': self.return_date_edit.date().toString("yyyy-MM-dd"),
            'customer_id': self.customer_combo.currentData(),
            'sales_invoice_id': self.linked_invoice_id,
            'currency_id': self.currency_combo.currentData(),
            'reason': self.reason_edit.text().strip(),
            'restock_items': self.restock_items_checkbox.isChecked(),
        }
        
        items = []
        for r in range(self.items_table.rowCount()):
            item_id_str = self.items_table.item(r, self.col_item_id_hidden).text()
            qty_w = self.items_table.cellWidget(r, self.col_quantity)
            price_w = self.items_table.cellWidget(r, self.col_unit_price)
            
            if not item_id_str or not qty_w or qty_w.value() <= 0: continue
            
            # --- بداية الحل: قراءة المخزن من الخلية الثابتة ---
            warehouse_id = None
        # الحالة الأولى: مرتجع مباشر (الخلية تحتوي على QComboBox)
            warehouse_widget = self.items_table.cellWidget(r, self.col_warehouse)
            if isinstance(warehouse_widget, QComboBox):
                warehouse_id = warehouse_widget.currentData()
            # الحالة الثانية: مرتجع من فاتورة (الخلية تحتوي على QTableWidgetItem)
            else:
                warehouse_item = self.items_table.item(r, self.col_warehouse)
                if warehouse_item:
                    warehouse_id = warehouse_item.data(Qt.ItemDataRole.UserRole)
            # --- نهاية الحل ---


            if not warehouse_id: # التحقق من وجود المخزن
                QMessageBox.warning(self, "خطأ", f"لم يتم تحديد المخزن للبند في السطر {r+1}."); return None, None
            
            item_id = int(item_id_str)
            item_master = self.sales_manager.get_item_details_for_so_by_id(item_id)
            uom_id = item_master['base_unit_of_measure_id'] if item_master else None
            ref_item_id_str = self.items_table.item(r, self.col_ref_item_id_hidden).text()
            
            items.append({
                'item_id': item_id,
                'sales_invoice_item_id': int(ref_item_id_str) if self.linked_invoice_id and ref_item_id_str.isdigit() else None,
                'quantity_returned': qty_w.value(),
                'unit_of_measure_id': uom_id,
                'unit_price': price_w.value(),
                'total_line_amount': qty_w.value() * price_w.value(),
                'warehouse_id': warehouse_id # إضافة المخزن لبيانات البند
            })
            
        # التحقق من البيانات الأساسية
        if not header['customer_id']: QMessageBox.warning(self,"خطأ","يجب اختيار العميل."); return None, None
        if not header['currency_id']: QMessageBox.warning(self,"خطأ","يجب اختيار العملة."); return None, None
        if not items: QMessageBox.warning(self,"خطأ","يجب إضافة بنود للمرتجع."); return None, None
        
        return header, items
    # Other methods like `save_return_action`, `approve_return_action`, etc. remain the same.
    # The rest of the file (SalesReturnWidget class and __main__ block) also remains the same.
    # The following methods are provided for completeness but are unchanged.

    def _set_reference_data(self, ref_header):
        if not ref_header: return
        customer_idx = self.customer_combo.findData(ref_header['customer_id'])
        if customer_idx != -1: self.customer_combo.setCurrentIndex(customer_idx)
        self.customer_combo.setEnabled(False)
        currency_idx = self.currency_combo.findData(ref_header['currency_id'])
        if currency_idx != -1: self.currency_combo.setCurrentIndex(currency_idx)
        self.currency_combo.setEnabled(False)

    def _load_from_invoice(self):
        if not self.linked_invoice_id: return
        try:
            self.return_number_label.setText(self.sales_manager.generate_sales_return_number())
            invoice_details, _ = self.sales_manager.get_sales_invoice_details(self.linked_invoice_id)
            if not invoice_details:
                QMessageBox.critical(self, "خطأ", "فشل تحميل تفاصيل الفاتورة."); self.reject(); return
            self.invoice_ref_label.setText(invoice_details.get('invoice_number','N/A'))
            self._set_reference_data(invoice_details)
            items_from_invoice = self.sales_manager.get_invoice_items_for_return(self.linked_invoice_id)
            self._populate_return_items_table(items_from_invoice)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل التحميل من الفاتورة: {e}"); self.reject()

    def _prepare_new_direct_return(self):
        try:
            self.return_number_label.setText(self.sales_manager.generate_sales_return_number())
        except Exception: self.return_number_label.setText("خطأ!")
        self.status_label.setText("مسودة"); self.invoice_ref_label.setText("غير مرتبط")
        self.customer_combo.setEnabled(True); self.customer_combo.setCurrentIndex(0)
        self.currency_combo.setCurrentIndex(0); self.items_table.setRowCount(0); self.calculate_overall_totals()

    def update_line_total(self, row: int):
        self.items_table.blockSignals(True)
        try:
            qty_w = self.items_table.cellWidget(row, self.col_quantity)
            price_w = self.items_table.cellWidget(row, self.col_unit_price)
            if not (qty_w and price_w): return
            line_total = qty_w.value() * price_w.value()
            total_item = self.items_table.item(row, self.col_line_total)
            if not total_item: total_item = QTableWidgetItem(); self.items_table.setItem(row, self.col_line_total, total_item)
            total_item.setText(f"{line_total:.2f}")
            total_item.setFlags(total_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        finally: self.items_table.blockSignals(False)
        self.calculate_overall_totals()

    def calculate_overall_totals(self):
        total = 0.0
        for r in range(self.items_table.rowCount()):
            try: total += float(self.items_table.item(r, self.col_line_total).text())
            except (ValueError, AttributeError): pass
        self.total_label.setText(f"<b>{total:.2f}</b>")

    def open_item_selection_for_direct_return(self):
        if self.current_return_type != 'direct': QMessageBox.information(self, "تنبيه", "إضافة أصناف يدوياً مخصصة للمرتجعات المباشرة فقط."); return
        dialog = ItemSelectionDialog(self.sales_manager, self, multi_select=True)
        dialog.items_selected_signal.connect(self._add_items_to_return_table)
        dialog.exec()

    def _add_items_to_return_table(self, items):
        for item_data in items: self._add_single_item_to_return_table(item_data)
        self.calculate_overall_totals()

    def _add_single_item_to_return_table(self, item_data_row):
        self.items_table.blockSignals(True)
        row = self.items_table.rowCount(); self.items_table.insertRow(row)
        self.items_table.setItem(row, self.col_item_id_hidden, QTableWidgetItem(str(item_data_row['id'])))
        self.items_table.setItem(row, self.col_ref_item_id_hidden, QTableWidgetItem(''))
        self.items_table.setItem(row, self.col_item_code, QTableWidgetItem(item_data_row['item_code']))
        self.items_table.setItem(row, self.col_item_name, QTableWidgetItem(item_data_row['name_ar']))
        self.items_table.setItem(row, self.col_uom, QTableWidgetItem(item_data_row['unit_name']))
        warehouse_combo = QComboBox(self)
        warehouse_combo.addItem("-- اختر --", None)
        if self.active_warehouses:
            for wh in self.active_warehouses: warehouse_combo.addItem(wh['name'], wh['id'])
        self.items_table.setCellWidget(row, self.col_warehouse, warehouse_combo)
        qty_spin = QDoubleSpinBox(); qty_spin.setRange(0.001, 9999999.0); qty_spin.setDecimals(2); qty_spin.setValue(1.0)
        qty_spin.valueChanged.connect(lambda val, r=row: self.update_line_total(r)); self.items_table.setCellWidget(row, self.col_quantity, qty_spin)
        price_spin = QDoubleSpinBox(); price_spin.setRange(0.0, 999999999.00); price_spin.setDecimals(2)
        price_spin.setValue(float(item_data_row.get('default_sale_price', 0.0)))
        price_spin.valueChanged.connect(lambda val, r=row: self.update_line_total(r)); self.items_table.setCellWidget(row, self.col_unit_price, price_spin)
        self.update_line_total(row); self.items_table.blockSignals(False)

    def remove_selected_item_row(self):
        current_row = self.items_table.currentRow()
        if current_row >= 0: self.items_table.removeRow(current_row); self.calculate_overall_totals()
        else: QMessageBox.warning(self, "تنبيه", "الرجاء تحديد صف لحذفه.")

    def _apply_dialog_permissions_and_state(self):
        # --- بداية التعديل: تطبيق الصلاحيات التفصيلية داخل النافذة ---
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_edit = SessionManager.has_permission(self.PERMISSION_EDIT)
        can_approve = SessionManager.has_permission(self.PERMISSION_APPROVE)
        
        is_draft = (self.current_return_status.lower() == 'draft')
        is_new = self.current_return_id is None
        
        # التعديل مسموح فقط للمسودات ومع وجود الصلاحية
        is_editable = (is_new or is_draft) and (can_edit or can_manage)
        
        for widget in [self.return_date_edit, self.reason_edit, self.restock_items_checkbox, self.items_table, self.add_item_direct_button, self.remove_item_button]:
            widget.setEnabled(is_editable)
            
        self.customer_combo.setEnabled(is_editable and self.current_return_type == 'direct')
        self.currency_combo.setEnabled(is_editable and self.current_return_type == 'direct')
        self.add_item_direct_button.setEnabled(is_editable and self.current_return_type == 'direct')
        
        # زر الحفظ يعمل فقط إذا كانت الواجهة قابلة للتعديل
        self.save_button.setEnabled(is_editable)
        
        # زر الاعتماد يعمل فقط للمسودات ومع وجود صلاحية الاعتماد
        self.approve_button.setEnabled(is_draft and (can_approve or can_manage))
        
        if not is_editable:
            self.setWindowTitle(f"عرض مرتجع (ID: {self.current_return_id}) - {self._translate_status(self.current_return_status)}")
        # --- نهاية التعديل ---

    def _translate_status(self, status_code):
        status_map = {"Draft": "مسودة", "Approved": "معتمد", "Cancelled": "ملغى"}
        return status_map.get(status_code, status_code)
        
    

    def save_return_action(self):
        header_data, items_data = self._collect_data_for_return()
        if not header_data or not items_data: return
        try:
            if self.current_return_id:
                return_id, msg = self.sales_manager.update_sales_return(self.current_return_id, header_data, items_data, self.user_id)
                if return_id: QMessageBox.information(self,"نجاح", msg); self.return_saved_signal.emit(self.current_return_id); self._load_return_data()
                else: QMessageBox.critical(self,"فشل", msg)
            else:
                return_id, return_no = self.sales_manager.add_sales_return(header_data, items_data, self.user_id)
                if return_id:
                    self.current_return_id = return_id; self.return_number_label.setText(str(return_no)) # Convert return_no to string
                    QMessageBox.information(self,"نجاح",f"تم حفظ المرتجع برقم {return_no} كمسودة.")
                    self.return_saved_signal.emit(return_id); self._load_return_data(); self._apply_dialog_permissions_and_state()
                else: QMessageBox.critical(self,"فشل","فشل إنشاء مرتجع المبيعات.")
        except (ValidationError, DatabaseError) as e: QMessageBox.critical(self, "خطأ في الحفظ", str(e))
        except Exception as e: QMessageBox.critical(self, "خطأ غير متوقع", f"حدث خطأ: {e}")

    def approve_return_action(self):
        if not self.current_return_id: QMessageBox.warning(self, "تنبيه", "يجب حفظ المرتجع أولاً قبل اعتماده."); return
        reply = QMessageBox.question(self, "تأكيد الاعتماد", "هل أنت متأكد من اعتماد هذا المرتجع؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No: return
        try:
            success, message = self.sales_manager.approve_sales_return(self.current_return_id, self.user_id)
            if success: QMessageBox.information(self,"نجاح", message); self.return_saved_signal.emit(self.current_return_id); self.accept()
            else: QMessageBox.critical(self,"فشل", message)
        except (ValidationError, DatabaseError, WorkflowError, PermissionError) as e: QMessageBox.critical(self, "خطأ في الاعتماد", str(e))
        except Exception as e: QMessageBox.critical(self,"خطأ غير متوقع", f"حدث خطأ أثناء الاعتماد: {e}")


# The SalesReturnWidget class and __main__ block remain the same as the user provided.
# They are included here for completeness of the file.
class SalesReturnWidget(QWidget):
    PERMISSION_MANAGE = "sales.returns.manage"
    PERMISSION_VIEW = "sales.returns.view"
    PERMISSION_CREATE = "sales.returns.create"
    PERMISSION_EDIT = "sales.returns.edit"
    PERMISSION_APPROVE = "sales.returns.approve"
    PERMISSION_CANCEL = "sales.returns.cancel"
    PERMISSION_PRINT = "sales.returns.print"   


    def __init__(self, parent=None):
        super().__init__(parent); self.sales_manager = SalesManager(); self.user_id = SessionManager.get_current_user_id(); self.current_return_id = None
        self.setWindowTitle("مرتجعات المبيعات"); self.setMinimumSize(800, 600); self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._init_ui(); self._connect_signals(); self._apply_permissions(); self.refresh_current_tab()
    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        toolbar_layout = QHBoxLayout()
        self.btn_return_from_invoice = QPushButton("مرتجع من فاتورة")
        self.btn_direct_return = QPushButton("مرتجع مباشر")
        self.btn_view_edit_return = QPushButton("عرض/تعديل")
        self.btn_approve_return = QPushButton("اعتماد")
        self.btn_cancel_return = QPushButton("إلغاء") # زر جديد للإلغاء
        self.btn_print_return = QPushButton("طباعة")
        
        toolbar_layout.addWidget(self.btn_return_from_invoice)
        toolbar_layout.addWidget(self.btn_direct_return)
        toolbar_layout.addStretch()
        toolbar_layout.addWidget(self.btn_view_edit_return)
        toolbar_layout.addWidget(self.btn_approve_return)
        toolbar_layout.addWidget(self.btn_cancel_return)
        toolbar_layout.addWidget(self.btn_print_return)
        main_layout.addLayout(toolbar_layout)
        
        
        self.tab_widget = QTabWidget()
        self.invoices_for_return_tab = QWidget(); invoices_layout = QVBoxLayout(self.invoices_for_return_tab)
        self.customer_filter_combo = QComboBox(editable=True); self.customer_filter_combo.setPlaceholderText("اختر عميلاً لعرض فواتيره...")
        invoices_layout.addWidget(self.customer_filter_combo)
        self.invoices_table = QTableWidget(); self.invoices_table.setColumnCount(4); self.invoices_table.setHorizontalHeaderLabels(["الإجمالي", "التاريخ", "رقم الفاتورة", "ID"])
        self.invoices_table.setColumnHidden(3, True); self._setup_table_props(self.invoices_table); invoices_layout.addWidget(self.invoices_table)
        self.tab_widget.addTab(self.invoices_for_return_tab, "فواتير قابلة للإرجاع")
        self.all_returns_tab = QWidget(); returns_layout = QVBoxLayout(self.all_returns_tab)
        self.returns_table = QTableWidget(); self.returns_table.setColumnCount(7); self.returns_table.setHorizontalHeaderLabels(["الحالة", "الإجمالي", "الفاتورة المرجعية", "العميل", "التاريخ", "رقم المرتجع", "ID"])
        self.returns_table.setColumnHidden(6, True); self._setup_table_props(self.returns_table); returns_layout.addWidget(self.returns_table)
        self.tab_widget.addTab(self.all_returns_tab, "جميع مرتجعات المبيعات"); main_layout.addWidget(self.tab_widget); self._update_action_buttons_state()

    def _setup_table_props(self, table: QTableWidget):
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows); table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(True); table.setAlternatingRowColors(True)
    def _connect_signals(self):
        self.btn_return_from_invoice.clicked.connect(self.create_return_from_selected_invoice)
        self.btn_direct_return.clicked.connect(self.create_direct_return)
        self.btn_view_edit_return.clicked.connect(self.view_edit_selected_return)
        self.btn_approve_return.clicked.connect(self.approve_selected_return)
        self.btn_cancel_return.clicked.connect(self.cancel_selected_return) # ربط زر الإلغاء
        self.btn_print_return.clicked.connect(self.print_selected_return)
        self.tab_widget.currentChanged.connect(self.refresh_current_tab)
        self.customer_filter_combo.currentIndexChanged.connect(self.load_invoices_for_return)
        self.returns_table.selectionModel().selectionChanged.connect(self._update_action_buttons_state)
        self.invoices_table.selectionModel().selectionChanged.connect(self._update_action_buttons_state)
        self.returns_table.doubleClicked.connect(self.view_edit_selected_return)

    def _apply_permissions(self):
        # --- بداية التعديل: تطبيق الصلاحيات عند تحميل الواجهة ---
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        if not can_view:
            for i in range(self.layout().count()): self.layout().itemAt(i).widget().hide()
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك صلاحية لعرض هذه الشاشة.")
            return

        can_create = SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        self.btn_return_from_invoice.setEnabled(can_create)
        self.btn_direct_return.setEnabled(can_create)
        
        # التحكم في رؤية التبويبات
        self.tab_widget.setTabVisible(0, can_create) # تبويب إنشاء من فاتورة يتطلب صلاحية إنشاء
        self.tab_widget.setTabVisible(1, can_view)   # تبويب عرض المرتجعات يتطلب صلاحية عرض
        
        self._update_action_buttons_state()
        # --- نهاية التعديل --
    def refresh_current_tab(self, *args):
        if self.tab_widget.currentIndex() == 0: self.load_customers_for_filter()
        elif self.tab_widget.currentIndex() == 1: self.load_all_sales_returns()
    def _update_action_buttons_state(self):
        # --- بداية التعديل: تطبيق الصلاحيات عند تحديد صف ---
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)
        can_create = SessionManager.has_permission(self.PERMISSION_CREATE)
        can_edit = SessionManager.has_permission(self.PERMISSION_EDIT)
        can_approve = SessionManager.has_permission(self.PERMISSION_APPROVE)
        can_cancel = SessionManager.has_permission(self.PERMISSION_CANCEL)
        can_print = SessionManager.has_permission(self.PERMISSION_PRINT)
        
        current_tab_index = self.tab_widget.currentIndex()
        
        # أزرار الإنشاء
        self.btn_return_from_invoice.setEnabled((can_create or can_manage) and current_tab_index == 0 and self.invoices_table.selectionModel().hasSelection())
        self.btn_direct_return.setEnabled(can_create or can_manage)

        # أزرار الإجراءات على المرتجعات
        is_return_selected = (current_tab_index == 1 and self.returns_table.selectionModel().hasSelection())
        status = ""
        if is_return_selected:
            status = self.returns_table.item(self.returns_table.currentRow(), 0).text().lower()
            self.current_return_id = int(self.returns_table.item(self.returns_table.currentRow(), 6).text())
        else:
            self.current_return_id = None

        self.btn_view_edit_return.setEnabled(is_return_selected and (can_view or can_edit or can_manage))
        self.btn_approve_return.setEnabled(is_return_selected and status == 'draft' and (can_approve or can_manage))
        self.btn_cancel_return.setEnabled(is_return_selected and status in ['draft', 'approved'] and (can_cancel or can_manage))
        self.btn_print_return.setEnabled(is_return_selected and status != 'draft' and (can_print or can_view or can_manage))
        # --- نهاية التعديل ---

    def load_customers_for_filter(self):
        try:
            customers = self.sales_manager.get_active_customers_for_selection(); self.customer_filter_combo.blockSignals(True); self.customer_filter_combo.clear()
            self.customer_filter_combo.addItem("-- اختر عميلاً --", None)
            if customers:
                for c in customers: self.customer_filter_combo.addItem(c['name'], c['id'])
            self.customer_filter_combo.setCurrentIndex(0); self.customer_filter_combo.blockSignals(False); self.load_invoices_for_return()
        except Exception as e: QMessageBox.critical(self, "خطأ", f"فشل تحميل العملاء: {e}")
    def load_invoices_for_return(self):
        customer_id = self.customer_filter_combo.currentData(); self.invoices_table.setRowCount(0);
        if not customer_id: return
        try:
            invoices = self.sales_manager.get_invoices_for_return(customer_id); self.invoices_table.setRowCount(len(invoices))
            for row, inv in enumerate(invoices):
                self.invoices_table.setItem(row, 0, QTableWidgetItem(f"{inv['total_amount']:.2f}")); self.invoices_table.setItem(row, 1, QTableWidgetItem(inv['invoice_date']))
                self.invoices_table.setItem(row, 2, QTableWidgetItem(inv['invoice_number'])); self.invoices_table.setItem(row, 3, QTableWidgetItem(str(inv['id'])))
        except Exception as e: QMessageBox.critical(self, "خطأ", f"فشل تحميل الفواتير: {e}")
    def load_all_sales_returns(self):
        try:
            returns = self.sales_manager.get_all_sales_returns_summary(); self.returns_table.setRowCount(len(returns))
            for row, ret in enumerate(returns):
                self.returns_table.setItem(row, 0, QTableWidgetItem(ret['status'])); self.returns_table.setItem(row, 1, QTableWidgetItem(f"{ret['total_amount']:.2f} {ret['currency_code']}"))
                self.returns_table.setItem(row, 2, QTableWidgetItem(ret.get('invoice_number', ''))); self.returns_table.setItem(row, 3, QTableWidgetItem(ret['customer_name']))
                self.returns_table.setItem(row, 4, QTableWidgetItem(ret['return_date'])); self.returns_table.setItem(row, 5, QTableWidgetItem(ret['return_number']))
                self.returns_table.setItem(row, 6, QTableWidgetItem(str(ret['id'])))
        except Exception as e: QMessageBox.critical(self, "خطأ", f"فشل تحميل المرتجعات: {e}")
    def create_return_from_selected_invoice(self):
        if not (SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self,"صلاحية مرفوضة","ليس لديك الصلاحية لإنشاء مرتجع من فاتورة."); return
        selected_rows = self.invoices_table.selectionModel().selectedRows()
        if not selected_rows: QMessageBox.warning(self,"تنبيه","اختر فاتورة أولاً."); return
        invoice_id = int(self.invoices_table.item(selected_rows[0].row(), 3).text())
        dialog = SalesReturnDialog(self.sales_manager, self.user_id, from_invoice_id=invoice_id, parent=self)
        dialog.return_saved_signal.connect(self.refresh_and_select_return); dialog.exec()
    def create_direct_return(self):
        if not (SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self,"صلاحية مرفوضة","ليس لديك الصلاحية لإنشاء مرتجع مباشر."); return
        # ... (باقي الكود كما هو)
        dialog = SalesReturnDialog(self.sales_manager, self.user_id, parent=self)
        dialog.return_saved_signal.connect(self.refresh_and_select_return); dialog.exec()

    def view_edit_selected_return(self):
        can_view_or_edit = (SessionManager.has_permission(self.PERMISSION_VIEW) or 
                            SessionManager.has_permission(self.PERMISSION_EDIT) or 
                            SessionManager.has_permission(self.PERMISSION_MANAGE))
        if not can_view_or_edit:
            QMessageBox.warning(self,"صلاحية مرفوضة","ليس لديك الصلاحية لعرض أو تعديل المرتجعات."); return
        if not self.current_return_id: QMessageBox.warning(self,"تنبيه","اختر مرتجعًا للعرض/التعديل."); return
        dialog = SalesReturnDialog(self.sales_manager, self.user_id, return_id=self.current_return_id, parent=self)
        dialog.return_saved_signal.connect(self.refresh_and_select_return); dialog.exec()

    def approve_selected_return(self):
        if not (SessionManager.has_permission(self.PERMISSION_APPROVE) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self,"صلاحية مرفوضة","ليس لديك الصلاحية لاعتماد المرتجعات."); return
        if not self.current_return_id: QMessageBox.warning(self,"تنبيه", "اختر مرتجعًا للاعتماد."); return
        reply = QMessageBox.question(self, "تأكيد الاعتماد", "هل أنت متأكد من اعتماد هذا المرتجع؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No: return
        try:
            success, message = self.sales_manager.approve_sales_return(self.current_return_id, self.user_id)
            if success: QMessageBox.information(self, "نجاح", message); self.refresh_and_select_return(self.current_return_id)
            else: QMessageBox.critical(self, "فشل", message)
        except Exception as e: QMessageBox.critical(self, "خطأ غير متوقع", f"فشل اعتماد المرتجع: {e}")
    def cancel_selected_return(self): # دالة جديدة للإلغاء
        if not (SessionManager.has_permission(self.PERMISSION_CANCEL) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self,"صلاحية مرفوضة","ليس لديك الصلاحية لإلغاء المرتجعات."); return
        if not self.current_return_id: return
        
        reply = QMessageBox.question(self, "تأكيد الإلغاء", "هل أنت متأكد من إلغاء هذا المرتجع؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No: return
        
        try:
            # نفترض وجود دالة للإلغاء في sales_manager
            success, message = self.sales_manager.cancel_sales_return(self.current_return_id, self.user_id)
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.refresh_and_select_return(self.current_return_id)
            else:
                QMessageBox.critical(self, "فشل", message)
        except Exception as e:
            QMessageBox.critical(self, "خطأ غير متوقع", f"فشل إلغاء المرتجع: {e}")

    def print_selected_return(self):
        if not (SessionManager.has_permission(self.PERMISSION_PRINT) or SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لطباعة المرتجعات."); return
        # ... (باقي الكود كما هو)
        if not self.current_return_id: QMessageBox.warning(self, "خطأ", "الرجاء تحديد مرتجع للطباعة."); return
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.sales_manager.generate_sales_return_pdf(self.current_return_id)
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if file_path: QDesktopServices.openUrl(QUrl.fromLocalFile(file_path)); QMessageBox.information(self, "نجاح", f"تم إنشاء ملف PDF:\n{file_path}")
            else: QMessageBox.critical(self, "فشل الطباعة", message)
        except Exception as e: self.setCursor(Qt.CursorShape.ArrowCursor); QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ أثناء الطباعة: {e}\n{traceback.format_exc()}")
    def refresh_and_select_return(self, return_id):
        self.tab_widget.setCurrentIndex(1); self.load_all_sales_returns()
        for r in range(self.returns_table.rowCount()):
            if self.returns_table.item(r, 6).text() == str(return_id):
                self.returns_table.selectRow(r); break
        self._update_action_buttons_state()