# accounting_system/ui/inventory/opening_balance_widget.py

import sys
from functools import partial # <<< إضافة جديدة

from PyQt6.QtWidgets import  (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox,
    QDateEdit, QDoubleSpinBox, QHeaderView, QApplication, QGroupBox, QAbstractItemView,
    QDialog, QDialogButtonBox, QScrollArea, QToolButton
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal
from PyQt6.QtGui import QIcon, QFont

from modules.inventory.item_manager import ItemManager
from core.session_manager import SessionManager

# --- [إضافة جديدة] كلاس مخصص لتنسيق الأرقام العشرية ---
class CustomDoubleSpinBox(QDoubleSpinBox):
    """
    A custom QDoubleSpinBox that removes unnecessary trailing zeros from the display.
    Example: 1.50 will be displayed as "1.5", and 2.00 as "2".
    """
    def textFromValue(self, value: float) -> str:
        # Format the value to a string with the maximum number of decimals
        s = f'{value:.{self.decimals()}f}'
        # Remove trailing zeros, and then the decimal point if it's the last character
        return s.rstrip('0').rstrip('.')

def format_decimal_string(value: float) -> str:
    """Helper function to format a float into a string with no trailing zeros."""
    s = f'{value:,.2f}' # Format with commas and 2 decimal places initially
    if '.' in s:
        s = s.rstrip('0').rstrip('.')
    return s


# --- [مُعدَّل] نافذة لاختيار أصناف متعددة ---
class SelectMultipleItemsDialog(QDialog):
    items_selected_signal = pyqtSignal(list)

    def __init__(self, item_manager, parent=None):
        super().__init__(parent)
        self.item_manager = item_manager
        self.setWindowTitle("اختيار أصناف متعددة")
        self.setModal(True)
        self.setMinimumSize(800, 500) # زيادة العرض لاستيعاب العمود الجديد
        self._init_ui()
        self._load_categories()
        self._load_items()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        
        # --- فلترة وبحث ---
        filters_layout = QHBoxLayout()
        self.category_filter_combo = QComboBox()
        self.category_filter_combo.setPlaceholderText("فلترة حسب المجموعة...")
        self.category_filter_combo.currentIndexChanged.connect(self._load_items)
        filters_layout.addWidget(QLabel("المجموعة:"))
        filters_layout.addWidget(self.category_filter_combo, 1)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بالكود أو اسم الصنف...")
        self.search_input.textChanged.connect(self._filter_items_table)
        filters_layout.addWidget(QLabel("بحث:"))
        filters_layout.addWidget(self.search_input, 2)
        layout.addLayout(filters_layout)
        
        # --- أزرار تحديد الكل/إلغاء التحديد ---
        selection_actions_layout = QHBoxLayout()
        self.select_all_button = QPushButton("تحديد الكل")
        self.select_all_button.clicked.connect(self._select_all_items)
        self.deselect_all_button = QPushButton("إلغاء تحديد الكل")
        self.deselect_all_button.clicked.connect(self._deselect_all_items)
        selection_actions_layout.addWidget(self.select_all_button)
        selection_actions_layout.addWidget(self.deselect_all_button)
        selection_actions_layout.addStretch()
        layout.addLayout(selection_actions_layout)

        # --- جدول الأصناف ---
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(5) # <<< تعديل: زيادة عدد الأعمدة
        self.items_table.setHorizontalHeaderLabels(["ID", "كود الصنف", "اسم الصنف", "سعر الشراء", "الوحدة الأساسية"])
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows) # <<< تعديل: لتحديد الصف بالكامل
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.setColumnHidden(0, True)
        self.items_table.doubleClicked.connect(self._accept_selection)
        layout.addWidget(self.items_table)

        # --- أزرار النافذة ---
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("اختيار الأصناف المحددة")
        self.button_box.accepted.connect(self._accept_selection)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

    def _load_categories(self):
        try:
            self.category_filter_combo.blockSignals(True)
            self.category_filter_combo.clear()
            self.category_filter_combo.addItem("كل المجموعات", None)
            categories = self.item_manager.get_item_categories()
            if categories:
                for cat in categories:
                    self.category_filter_combo.addItem(cat['name'], cat['id'])
            self.category_filter_combo.blockSignals(False)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل المجموعات: {e}")

    def _load_items(self):
        try:
            category_id = self.category_filter_combo.currentData()
            # نفترض أن الدالة التالية تم تعديلها لتجلب اسم الوحدة الأساسية
            items = self.item_manager.get_stockable_items_for_bulk_ob(category_id=category_id)
            self._populate_items_table(items)
            self._filter_items_table() 
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل الأصناف", f"فشل في تحميل قائمة الأصناف: {e}")

    def _populate_items_table(self, items_to_display):
        self.items_table.setRowCount(0)
        if items_to_display:
            for item_data in items_to_display:
                row_pos = self.items_table.rowCount()
                self.items_table.insertRow(row_pos)
                
                id_item = QTableWidgetItem(str(item_data.get('id')))
                id_item.setData(Qt.ItemDataRole.UserRole, item_data)
                self.items_table.setItem(row_pos, 0, id_item)
                
                self.items_table.setItem(row_pos, 1, QTableWidgetItem(item_data.get('item_code')))
                self.items_table.setItem(row_pos, 2, QTableWidgetItem(item_data.get('name_ar')))
                
                purchase_price = item_data.get('default_purchase_price', 0.0)
                price_str = format_decimal_string(float(purchase_price if purchase_price else 0.0))
                price_item = QTableWidgetItem(price_str)
                self.items_table.setItem(row_pos, 3, price_item)
                
                # <<< تعديل: إضافة اسم الوحدة الأساسية
                self.items_table.setItem(row_pos, 4, QTableWidgetItem(item_data.get('base_unit_name', 'N/A')))

        self.items_table.resizeColumnsToContents()

    def _filter_items_table(self):
        filter_text = self.search_input.text().strip().lower()
        for row in range(self.items_table.rowCount()):
            item_text = self.items_table.item(row, 2).text().lower()
            item_code = self.items_table.item(row, 1).text().lower()
            if filter_text in item_text or filter_text in item_code:
                self.items_table.setRowHidden(row, False)
            else:
                self.items_table.setRowHidden(row, True)

    def _select_all_items(self):
        for row in range(self.items_table.rowCount()):
            if not self.items_table.isRowHidden(row):
                self.items_table.selectRow(row)

    def _deselect_all_items(self):
        self.items_table.clearSelection()

    def _accept_selection(self):
        selected_rows = self.items_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد صنف واحد على الأقل.")
            return
        
        selected_items_list = []
        for row_model_index in selected_rows:
            item_data = self.items_table.item(row_model_index.row(), 0).data(Qt.ItemDataRole.UserRole)
            selected_items_list.append(item_data)
            
        if selected_items_list:
            self.items_selected_signal.emit(selected_items_list)
            self.accept()

# ... (لا تغيير في BulkOpeningBalanceDialog سوى استخدام SpinBox المخصص)
# --- نافذة الإدخال المجمع للأرصدة الافتتاحية (مع تعديل الحقول) ---
class BulkOpeningBalanceDialog(QDialog):
    def __init__(self, item_manager, user_id, parent_widget, parent=None):
        super().__init__(parent)
        self.item_manager = item_manager
        self.user_id = user_id
        self.parent_widget = parent_widget
        self.selected_equity_account_data = None
        
        self.setWindowTitle("إضافة أرصدة افتتاحية (إدخال مجمع)")
        self.setMinimumSize(950, 700) # زيادة العرض
        self.setModal(True)
        
        self._init_ui()
        self._load_combos()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        
        header_group = QGroupBox("البيانات الأساسية")
        form_layout = QFormLayout(header_group)
        self.opening_date_edit = QDateEdit(QDate.currentDate())
        self.warehouse_combo = QComboBox()
        
        equity_layout = QHBoxLayout()
        self.selected_equity_account_label = QLabel("لم يتم اختيار حساب...")
        self.select_equity_account_button = QPushButton("اختيار حساب")
        equity_layout.addWidget(self.selected_equity_account_label, 1)
        equity_layout.addWidget(self.select_equity_account_button)

        form_layout.addRow("تاريخ الأرصدة*:", self.opening_date_edit)
        form_layout.addRow("المخزن*:", self.warehouse_combo)
        form_layout.addRow("الحساب المقابل (دائن)*:", equity_layout)
        main_layout.addWidget(header_group)

        grid_group = QGroupBox("الأصناف وكمياتها")
        grid_layout = QVBoxLayout(grid_group)
        
        table_actions_layout = QHBoxLayout()
        self.add_items_button = QPushButton("إضافة أصناف")
        self.remove_row_button = QPushButton("حذف السطر المحدد")
        table_actions_layout.addWidget(self.add_items_button)
        table_actions_layout.addWidget(self.remove_row_button)
        table_actions_layout.addStretch()
        grid_layout.addLayout(table_actions_layout)

        self.items_grid = QTableWidget()
        # <<< تعديل: زيادة عدد الأعمدة وإضافة "الوحدة" >>>
        self.items_grid.setColumnCount(8)
        self.items_grid.setHorizontalHeaderLabels(["", "ID", "كود الصنف", "اسم الصنف", "الوحدة", "الكمية", "تكلفة الوحدة", "الإجمالي"])
        grid_layout.addWidget(self.items_grid)
        
        total_layout = QHBoxLayout()
        total_layout.addStretch()
        total_layout.addWidget(QLabel("الإجمالي الكلي:"))
        self.total_value_label = QLabel("0")
        total_layout.addWidget(self.total_value_label)
        grid_layout.addLayout(total_layout)
        main_layout.addWidget(grid_group)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.save_bulk_data)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)
        
        self.select_equity_account_button.clicked.connect(self._open_select_account_dialog)
        self.add_items_button.clicked.connect(self._open_select_items_dialog)
        self.remove_row_button.clicked.connect(self._remove_selected_row)
        self.items_grid.setColumnHidden(1, True)

    def _load_combos(self):
        """[مُصحح] تحميل المخازن وتخزين بياناتها كاملة."""
        try:
            warehouses = self.item_manager.get_active_warehouses()
            if warehouses:
                for wh in warehouses:
                    # wh الآن يحتوي على id, name, chart_of_account_id
                    self.warehouse_combo.addItem(wh['name'], wh) 
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل المخازن: {e}")

    def _open_select_account_dialog(self):
        dialog = SelectAccountDialog(self.item_manager, self)
        dialog.account_selected_signal.connect(self._handle_equity_account_selected)
        dialog.exec()

    def _handle_equity_account_selected(self, account_data):
        self.selected_equity_account_data = account_data
        self.selected_equity_account_label.setText(f"{account_data.get('code')} - {account_data.get('name')}")

    def _open_select_items_dialog(self):
        dialog = SelectMultipleItemsDialog(self.item_manager, self)
        dialog.items_selected_signal.connect(self._add_items_to_grid)
        dialog.exec()

    def _add_items_to_grid(self, items_list):
        existing_item_ids = {int(self.items_grid.item(row, 1).text()) for row in range(self.items_grid.rowCount())}
        for item_data in items_list:
            if item_data['id'] in existing_item_ids: continue

            row_pos = self.items_grid.rowCount()
            self.items_grid.insertRow(row_pos)
            
            # عمود الحذف
            delete_button = QToolButton(); delete_button.setIcon(QIcon.fromTheme("edit-delete"))
            delete_button.clicked.connect(self._remove_this_row)
            self.items_grid.setCellWidget(row_pos, 0, delete_button)

            # بيانات الصنف الأساسية
            self.items_grid.setItem(row_pos, 1, QTableWidgetItem(str(item_data['id'])))
            self.items_grid.setItem(row_pos, 2, QTableWidgetItem(item_data['item_code']))
            self.items_grid.setItem(row_pos, 3, QTableWidgetItem(item_data['name_ar']))
            
            # <<< تعديل: إضافة قائمة منسدلة للوحدات >>>
            uom_combo = QComboBox()
            units = self.item_manager.get_units_for_item(item_data['id'])
            base_unit_id = self.item_manager.get_item_details(item_data['id']).get('base_unit_of_measure_id')
            default_index = 0
            if units:
                for i, unit in enumerate(units):
                    uom_combo.addItem(unit['name'], unit)
                    if unit['id'] == base_unit_id:
                        default_index = i
            
            uom_combo.setCurrentIndex(default_index)
            # ربط الإشارة مع إرسال رقم الصف
            uom_combo.currentIndexChanged.connect(partial(self._on_grid_uom_changed, row_pos))
            self.items_grid.setCellWidget(row_pos, 4, uom_combo)

            # حقل الكمية
            quantity_spinbox = CustomDoubleSpinBox()
            quantity_spinbox.setRange(0.01, 9999999.99); quantity_spinbox.setDecimals(4)
            quantity_spinbox.setValue(1.0)
            quantity_spinbox.valueChanged.connect(partial(self._on_grid_value_changed, row_pos))
            self.items_grid.setCellWidget(row_pos, 5, quantity_spinbox)
            
            # حقل التكلفة
            cost_spinbox = CustomDoubleSpinBox()
            cost_spinbox.setRange(0.00, 9999999.99); cost_spinbox.setDecimals(4)
            cost_spinbox.valueChanged.connect(partial(self._on_grid_value_changed, row_pos))
            self.items_grid.setCellWidget(row_pos, 6, cost_spinbox)

            # الإجمالي
            total_item = QTableWidgetItem("0")
            total_item.setFlags(total_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.items_grid.setItem(row_pos, 7, total_item)
            
            # تحديث التكلفة لأول مرة بناءً على الوحدة الافتراضية
            self._on_grid_uom_changed(row_pos, default_index)
        
        self.items_grid.resizeColumnsToContents()
        self.items_grid.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

    def _on_grid_uom_changed(self, row, index):
        """يتم استدعاؤها عند تغيير الوحدة في أحد صفوف الجدول"""
        uom_combo = self.items_grid.cellWidget(row, 4)
        cost_spinbox = self.items_grid.cellWidget(row, 6)
        if not uom_combo or not cost_spinbox: return
        
        unit_data = uom_combo.itemData(index)
        if unit_data:
            cost = unit_data.get('purchase_price')
            cost_spinbox.setValue(float(cost) if cost is not None else 0.0)
        
        self._update_row_total(row)
        self._update_grand_total()

    def _on_grid_value_changed(self, row):
        """يتم استدعاؤها عند تغيير الكمية أو السعر"""
        self._update_row_total(row)
        self._update_grand_total()
        
    def _update_row_total(self, row):
        try:
            quantity = self.items_grid.cellWidget(row, 5).value()
            cost = self.items_grid.cellWidget(row, 6).value()
            total = quantity * cost
            self.items_grid.item(row, 7).setText(format_decimal_string(total))
        except Exception: pass

    def _update_grand_total(self):
        grand_total = 0.0
        for row in range(self.items_grid.rowCount()):
            total_text = self.items_grid.item(row, 7).text().replace(",", "")
            grand_total += float(total_text)
        self.total_value_label.setText(format_decimal_string(grand_total))

    def _remove_this_row(self):
        button = self.sender()
        if button and self.items_grid.indexAt(button.pos()).isValid():
            self.items_grid.removeRow(self.items_grid.indexAt(button.pos()).row())
            self._update_grand_total()

    def _remove_selected_row(self):
        selected_rows = self.items_grid.selectionModel().selectedRows()
        if not selected_rows: return
        for index in sorted(selected_rows, reverse=True):
            self.items_grid.removeRow(index.row())
        self._update_grand_total()

    def save_bulk_data(self):
        """[مُصحح] إرسال معرّف حساب المخزن عند الحفظ."""
        warehouse_data = self.warehouse_combo.currentData()
        if not warehouse_data:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء تحديد المخزن."); return
        
        # التحقق من أن المخزن مرتبط بحساب
        warehouse_account_id = warehouse_data.get('chart_of_account_id')
        if not warehouse_account_id:
            QMessageBox.critical(self, "خطأ في الإعدادات", f"المخزن المحدد '{warehouse_data.get('name')}' غير مرتبط بحساب مخزون في شجرة الحسابات."); return

        if not self.selected_equity_account_data:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء تحديد الحساب المقابل."); return
        
        items_to_save = []
        # ... (باقي كود تجميع الأصناف كما هو)
        for r in range(self.items_grid.rowCount()):
            quantity = self.items_grid.cellWidget(r, 5).value()
            if quantity > 0:
                uom_combo = self.items_grid.cellWidget(r, 4)
                unit_data = uom_combo.currentData()
                if not unit_data:
                    QMessageBox.warning(self, "بيانات ناقصة", f"الرجاء تحديد وحدة للصنف في السطر {r+1}."); return
                
                item_dict = {
                    'item_id': int(self.items_grid.item(r, 1).text()),
                    'name_ar': self.items_grid.item(r, 3).text(),
                    'quantity': quantity,
                    'unit_cost': self.items_grid.cellWidget(r, 6).value(),
                    'unit_of_measure_id': unit_data['id']
                }
                items_to_save.append(item_dict)


        if not items_to_save:
            QMessageBox.warning(self, "لا توجد بيانات", "لم يتم إدخال كميات. لا يمكن الحفظ."); return

        common_data = {
            'warehouse_id': warehouse_data['id'],
            'warehouse_account_id': warehouse_account_id, # <<< إضافة مهمة
            'opening_date': self.opening_date_edit.date().toString("yyyy-MM-dd"),
            'equity_account_id': self.selected_equity_account_data['id'],
            'user_id': self.user_id
        }

        if QMessageBox.question(self, "تأكيد الحفظ", "هل تريد المتابعة؟") == QMessageBox.StandardButton.No:
            return
        
        success, message = self.item_manager.add_bulk_opening_balances(items_to_save, common_data)
        if success:
            QMessageBox.information(self, "نجاح", message)
            self.accept()
        else:
            QMessageBox.critical(self, "فشل", f"فشلت العملية: {message}")
            
# --- [لا تغيير] نافذة اختيار الحساب ---
class SelectAccountDialog(QDialog):
    account_selected_signal = pyqtSignal(dict) 

    def __init__(self, item_manager, parent=None):
        super().__init__(parent)
        self.item_manager = item_manager
        self.setWindowTitle("اختيار حساب")
        self.setModal(True)
        self.setMinimumSize(600, 400)
        self._init_ui()
        self._load_accounts()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث برقم أو اسم الحساب...")
        self.search_input.textChanged.connect(self._filter_accounts_table)
        search_layout.addWidget(QLabel("بحث:"))
        search_layout.addWidget(self.search_input)
        layout.addLayout(search_layout)

        self.accounts_table = QTableWidget()
        self.accounts_table.setColumnCount(3)
        self.accounts_table.setHorizontalHeaderLabels(["ID", "رقم الحساب", "اسم الحساب"])
        self.accounts_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.accounts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.accounts_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.accounts_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.accounts_table.setColumnHidden(0, True)
        self.accounts_table.doubleClicked.connect(self._accept_selection)
        layout.addWidget(self.accounts_table)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("اختيار الحساب")
        self.button_box.accepted.connect(self._accept_selection)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

    def _load_accounts(self):
        try:
            accounts = self.item_manager.get_chart_of_accounts_for_linking()
            self._populate_accounts_table(accounts)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل الحسابات: {e}")

    def _populate_accounts_table(self, accounts):
        self.accounts_table.setRowCount(0)
        if accounts:
            for acc in accounts:
                row_pos = self.accounts_table.rowCount()
                self.accounts_table.insertRow(row_pos)
                self.accounts_table.setItem(row_pos, 0, QTableWidgetItem(str(acc['id'])))
                self.accounts_table.setItem(row_pos, 1, QTableWidgetItem(acc['account_code']))
                self.accounts_table.setItem(row_pos, 2, QTableWidgetItem(acc['account_name']))
                self.accounts_table.item(row_pos, 0).setData(Qt.ItemDataRole.UserRole, acc)

    def _filter_accounts_table(self):
        filter_text = self.search_input.text().strip().lower()
        for row in range(self.accounts_table.rowCount()):
            acc_name = self.accounts_table.item(row, 2).text().lower()
            acc_code = self.accounts_table.item(row, 1).text().lower()
            if filter_text in acc_name or filter_text in acc_code:
                self.accounts_table.setRowHidden(row, False)
            else:
                self.accounts_table.setRowHidden(row, True)

    def _accept_selection(self):
        selected_rows = self.accounts_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد حساب.")
            return
        
        selected_row_index = selected_rows[0].row()
        selected_account_data = self.accounts_table.item(selected_row_index, 0).data(Qt.ItemDataRole.UserRole)
        
        account_to_send = {
            'id': selected_account_data['id'],
            'name': selected_account_data['account_name'],
            'code': selected_account_data['account_code']
        }
        self.account_selected_signal.emit(account_to_send)
        self.accept()


# --- [مُعدَّل بالكامل] نافذة الإدخال الفردي مع حقل وحدة القياس ---
class OpeningBalanceDialog(QDialog):
    def __init__(self, item_manager, user_id, parent_widget, ob_id=None, parent=None):
        super().__init__(parent)
        self.item_manager = item_manager
        self.user_id = user_id
        self.parent_widget = parent_widget
        self.current_opening_balance_id = ob_id
        self.is_new_entry = (ob_id is None)
        self.selected_item_data = None 
        self.selected_equity_account_data = None 
        self.setModal(True)
        self.setMinimumSize(600, 500)
        self._init_ui()
        self._load_warehouses_combo() 

        if self.is_new_entry:
            self.setWindowTitle("إضافة رصيد افتتاحي جديد")
            self.save_button.setText("حفظ الرصيد")
            self.opening_date_edit.setDate(QDate.currentDate())
            self.update_total_value()
            self._set_form_fields_enabled(True)
        else:
            self.setWindowTitle("تعديل الرصيد الافتتاحي")
            self.save_button.setText("تحديث الرصيد")
            self._load_data_for_editing()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(10)
        
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_content_widget = QWidget()
        form_layout_container = QVBoxLayout(scroll_content_widget)

        self.form_group_box = QGroupBox("بيانات الرصيد الافتتاحي")
        form_layout = QFormLayout(self.form_group_box)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form_layout.setHorizontalSpacing(15); form_layout.setVerticalSpacing(10)

        item_selection_layout = QHBoxLayout()
        self.selected_item_label = QLabel("لم يتم اختيار صنف")
        self.selected_item_label.setWordWrap(True)
        self.select_item_button = QPushButton("اختيار صنف...")
        self.select_item_button.setIcon(QIcon.fromTheme("document-open"))
        self.select_item_button.clicked.connect(self._open_select_item_for_ob_dialog)
        item_selection_layout.addWidget(self.selected_item_label, 1)
        item_selection_layout.addWidget(self.select_item_button)
        form_layout.addRow("الصنف*:", item_selection_layout)

        # ### بداية التعديل: إضافة حقل وحدة القياس ###
        self.uom_combo = QComboBox()
        self.uom_combo.setPlaceholderText("اختر وحدة القياس...")
        self.uom_combo.currentIndexChanged.connect(self._on_uom_changed)
        form_layout.addRow("وحدة القياس*:", self.uom_combo)
        # ### نهاية التعديل ###

        self.warehouse_combo = QComboBox(); self.warehouse_combo.setPlaceholderText("اختر مخزنًا...")
        form_layout.addRow("المخزن*:", self.warehouse_combo)
        self.opening_date_edit = QDateEdit(QDate.currentDate()); self.opening_date_edit.setCalendarPopup(True); self.opening_date_edit.setDisplayFormat("yyyy-MM-dd")
        form_layout.addRow("تاريخ الرصيد*:", self.opening_date_edit)

        self.quantity_input = CustomDoubleSpinBox(); self.quantity_input.setRange(0.00, 9999999.99); self.quantity_input.setDecimals(4)
        self.quantity_input.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form_layout.addRow("الكمية*:", self.quantity_input)
        
        self.unit_cost_input = CustomDoubleSpinBox(); self.unit_cost_input.setRange(0.00, 9999999.99); self.unit_cost_input.setDecimals(4)
        self.unit_cost_input.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form_layout.addRow("تكلفة الوحدة*:", self.unit_cost_input)
        
        self.quantity_input.valueChanged.connect(self.update_total_value)
        self.unit_cost_input.valueChanged.connect(self.update_total_value)
        
        self.total_value_label = QLabel("0"); self.total_value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        font = self.total_value_label.font(); font.setBold(True); font.setPointSize(12); self.total_value_label.setFont(font)
        self.total_value_label.setStyleSheet("color: blue; padding: 5px; border: 1px solid #c0c0c0; border-radius: 4px; background-color: #f0f0f0;")
        form_layout.addRow("القيمة الإجمالية:", self.total_value_label)

        equity_selection_layout = QHBoxLayout()
        self.selected_equity_account_label = QLabel("لم يتم اختيار حساب")
        self.selected_equity_account_label.setWordWrap(True)
        self.select_equity_account_button = QPushButton("اختيار حساب...")
        self.select_equity_account_button.clicked.connect(self._open_select_account_dialog)
        equity_selection_layout.addWidget(self.selected_equity_account_label, 1)
        equity_selection_layout.addWidget(self.select_equity_account_button)
        form_layout.addRow("الحساب المقابل (دائن)*:", equity_selection_layout)

        form_layout_container.addWidget(self.form_group_box)
        form_layout_container.addStretch(1)
        scroll_area.setWidget(scroll_content_widget)
        main_layout.addWidget(scroll_area)

        dialog_buttons_layout = QHBoxLayout(); dialog_buttons_layout.setSpacing(10)
        self.save_button = QPushButton(); self.save_button.clicked.connect(self._save_opening_balance_triggered)
        self.cancel_button = QPushButton("إلغاء"); self.cancel_button.clicked.connect(self.reject)
        dialog_buttons_layout.addStretch(); dialog_buttons_layout.addWidget(self.save_button); dialog_buttons_layout.addWidget(self.cancel_button)
        main_layout.addLayout(dialog_buttons_layout)

    def _open_select_item_for_ob_dialog(self):
        dialog = SelectMultipleItemsDialog(self.item_manager, self)
        dialog.items_selected_signal.connect(self._handle_item_selected_for_ob)
        dialog.exec()

    def _handle_item_selected_for_ob(self, items_list):
        if not items_list:
            return
        
        item_data = items_list[0]
        self.selected_item_data = item_data
        display_text = f"{item_data.get('item_code', '')} - {item_data.get('name_ar', 'N/A')}"
        self.selected_item_label.setText(display_text)
        self.selected_item_label.setToolTip(display_text)
        
        # ### بداية التعديل ###
        # تعبئة حقل وحدات القياس بناءً على الصنف المختار
        self._populate_uom_combobox(item_data.get('id'))
        # ### نهاية التعديل ###

    def _open_select_account_dialog(self):
        dialog = SelectAccountDialog(self.item_manager, self)
        dialog.account_selected_signal.connect(self._handle_equity_account_selected)
        dialog.exec()

    def _handle_equity_account_selected(self, account_data):
        self.selected_equity_account_data = account_data
        display_text = f"{account_data.get('code', '')} - {account_data.get('name', 'N/A')}"
        self.selected_equity_account_label.setText(display_text)
        self.selected_equity_account_label.setToolTip(display_text)

    def _set_form_fields_enabled(self, enabled: bool):
        self.select_item_button.setEnabled(enabled)
        self.uom_combo.setEnabled(enabled)
        self.warehouse_combo.setEnabled(enabled)
        self.opening_date_edit.setEnabled(enabled)
        self.quantity_input.setEnabled(enabled)
        self.unit_cost_input.setEnabled(enabled)
        self.select_equity_account_button.setEnabled(enabled)

    def _load_warehouses_combo(self):
        """[مُصحح] تحميل المخازن وتخزين بياناتها كاملة (ID, Name, Account ID)."""
        self.warehouse_combo.clear()
        self.warehouse_combo.addItem("اختر مخزنًا...", None)
        try:
            # الدالة التالية تجلب الآن بيانات المخزن كاملة
            warehouses = self.item_manager.get_active_warehouses()
            if warehouses:
                for wh in warehouses:
                    # هذا هو التعديل: نخزن القاموس الكامل للمخزن وليس فقط الـ ID
                    self.warehouse_combo.addItem(wh['name'], wh)
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل", f"فشل في تحميل المخازن: {e}")
            
    # ### بداية التعديل (دالة جديدة) ###
    def _populate_uom_combobox(self, item_id):
        """Populates the Unit of Measure ComboBox based on the selected item."""
        self.uom_combo.blockSignals(True)
        self.uom_combo.clear()
        self.uom_combo.addItem("اختر وحدة...", None)
        if not item_id:
            self.uom_combo.blockSignals(False)
            return
        try:
            # نفترض أن الدالة get_units_for_item تجلب ID, name, purchase_price
            units = self.item_manager.get_units_for_item(item_id)
            if units:
                for unit in units:
                    self.uom_combo.addItem(unit['name'], unit)
            
            # تحديد الوحدة الأساسية كخيار افتراضي
            item_details = self.item_manager.get_item_details(item_id)
            if item_details and 'base_unit_of_measure_id' in item_details:
                base_uom_id = item_details['base_unit_of_measure_id']
                index = self.uom_combo.findData(base_uom_id, role=Qt.ItemDataRole.UserRole, flags=Qt.MatchFlag.MatchFixedString | Qt.MatchFlag.MatchFixedString)
                if index != -1:
                    self.uom_combo.setCurrentIndex(index)

        except Exception as e:
            QMessageBox.warning(self, "خطأ تحميل الوحدات", f"فشل في تحميل وحدات القياس للصنف: {e}")
        finally:
            self.uom_combo.blockSignals(False)
            # استدعاء يدوي لتحديث السعر لأول مرة
            self._on_uom_changed(self.uom_combo.currentIndex())


    # ### بداية التعديل (دالة جديدة) ###
    def _on_uom_changed(self, index):
        """Updates the unit cost when the UoM is changed."""
        if index < 1 or not self.uom_combo.itemData(index):
            self.unit_cost_input.setValue(0.0)
            return

        unit_data = self.uom_combo.itemData(index)
        cost = unit_data.get('purchase_price')
        self.unit_cost_input.setValue(float(cost) if cost is not None else 0.0)
        self.update_total_value()




    def _load_data_for_editing(self):
        try:
            ob_details = self.item_manager.get_opening_balance_details(self.current_opening_balance_id)
            if not ob_details:
                QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل الرصيد {self.current_opening_balance_id}.")
                self.reject()
                return
            
            self._set_form_fields_enabled(True)
            
            # --- تحميل الصنف والوحدات (لا تغيير هنا) ---
            item_id_from_db = ob_details.get('item_id')
            if item_id_from_db:
                item_full_details = self.item_manager.get_item_details_for_ob_editing(item_id_from_db)
                if item_full_details:
                    self._handle_item_selected_for_ob([item_full_details])
                else:
                    self.selected_item_label.setText(f"صنف (ID: {item_id_from_db}) - تفاصيل غير متاحة")
                
                uom_id_from_db = ob_details.get('unit_of_measure_id')
                if uom_id_from_db:
                    for i in range(self.uom_combo.count()):
                        uom_data = self.uom_combo.itemData(i)
                        if uom_data and uom_data.get('id') == uom_id_from_db:
                            self.uom_combo.setCurrentIndex(i)
                            break
            
            # <<< بداية الكود المصحح لتحديد المخزن >>>
            warehouse_id_from_db = ob_details.get('warehouse_id')
            if warehouse_id_from_db:
                for i in range(self.warehouse_combo.count()):
                    warehouse_data = self.warehouse_combo.itemData(i)
                    # التحقق من أن البيانات المخزنة هي قاموس وأن المعرف يتطابق
                    if isinstance(warehouse_data, dict) and warehouse_data.get('id') == warehouse_id_from_db:
                        self.warehouse_combo.setCurrentIndex(i)
                        break # الخروج من الحلقة عند العثور على المخزن
            # <<< نهاية الكود المصحح >>>

            if ob_details.get('opening_date'):
                self.opening_date_edit.setDate(QDate.fromString(ob_details['opening_date'], "yyyy-MM-dd"))
            
            self.quantity_input.setValue(float(ob_details.get('quantity_in_selected_unit', 0.0)))
            self.unit_cost_input.setValue(float(ob_details.get('price_in_selected_unit', 0.0)))
            
            equity_id = ob_details.get('opening_balance_equity_account_id')
            if equity_id:
                all_accounts = self.item_manager.get_chart_of_accounts_for_linking()
                acc_details = next((acc for acc in all_accounts if acc['id'] == equity_id), None)
                if acc_details:
                    self._handle_equity_account_selected({
                        'id': equity_id,
                        'name': acc_details['account_name'],
                        'code': acc_details['account_code']
                    })

            self.update_total_value()
            # عند التعديل، لا نسمح بتغيير الصنف أو المخزن للحفاظ على سلامة البيانات
            self.select_item_button.setEnabled(False)
            self.warehouse_combo.setEnabled(False)
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل", f"Error loading OB details: {e}")
            self.reject()

    def update_total_value(self):
        try:
            total = self.quantity_input.value() * self.unit_cost_input.value()
            self.total_value_label.setText(format_decimal_string(total))
        except Exception:
            self.total_value_label.setText("خطأ")

    def _save_opening_balance_triggered(self):
        # --- جلب بيانات المخزن كاملة ---
        warehouse_data = self.warehouse_combo.currentData()
        if not warehouse_data:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء اختيار المخزن."); return

        # --- التحقق من وجود حساب مرتبط بالمخزن ---
        inventory_account_id = warehouse_data.get('chart_of_account_id')
        if not inventory_account_id:
            QMessageBox.critical(self, "خطأ في الإعدادات", f"المخزن المحدد '{warehouse_data.get('name')}' غير مرتبط بحساب مخزون."); return
        
        # --- باقي عمليات التحقق من البيانات ---
        if not self.selected_item_data or self.selected_item_data.get('id') is None:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء اختيار الصنف."); return
        
        uom_data = self.uom_combo.currentData()
        if not uom_data: 
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء اختيار وحدة القياس."); return

        if not self.selected_equity_account_data or self.selected_equity_account_data.get('id') is None:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء اختيار الحساب المقابل."); return

        opening_balance_data = {
            'item_id': self.selected_item_data['id'],
            'warehouse_id': warehouse_data['id'],
            'opening_date': self.opening_date_edit.date().toString("yyyy-MM-dd"),
            'quantity_in_selected_unit': self.quantity_input.value(),
            'price_in_selected_unit': self.unit_cost_input.value(),
            'unit_of_measure_id': uom_data.get('id'),
            'inventory_account_id': inventory_account_id, # <<< تم استخدام حساب المخزن هنا
            'opening_balance_equity_account_id': self.selected_equity_account_data.get('id'),
            'created_by_user_id': self.user_id,
            'modified_by_user_id': self.user_id
        }

        try:
            if self.is_new_entry:
                ob_id, message = self.item_manager.add_opening_balance(opening_balance_data)
            else:
                # دالة التحديث ستستقبل الآن البيانات الجديدة كاملة
                ob_id, message = self.item_manager.update_opening_balance(self.current_opening_balance_id, opening_balance_data, self.user_id)
            
            if ob_id:
                QMessageBox.information(self, "نجاح", message)
                self.accept()
            else:
                QMessageBox.critical(self, "فشل", f"فشلت العملية: {message}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل حفظ الرصيد: {e}")

# --- [لا تغيير] نافذة عرض التفاصيل ---
class ViewOpeningBalanceDetailsDialog(QDialog):
    def __init__(self, ob_id, item_manager, parent=None):
        super().__init__(parent)
        self.ob_id = ob_id
        self.item_manager = item_manager
        self.setWindowTitle(f"تفاصيل الرصيد الافتتاحي (ID: {ob_id})")
        self.setMinimumSize(550, 450)
        self.setModal(True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setFont(QFont("Tahoma", 10))
        self._init_ui()
        self._load_details()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)

        details_group = QGroupBox("بيانات السجل")
        main_layout.addWidget(details_group)

        self.form_layout = QFormLayout(details_group)
        self.form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.form_layout.setContentsMargins(15, 15, 15, 15)
        self.form_layout.setHorizontalSpacing(10)
        self.form_layout.setVerticalSpacing(12)
        
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.button(QDialogButtonBox.StandardButton.Close).setText("إغلاق")
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box, alignment=Qt.AlignmentFlag.AlignCenter)

    def _add_detail_row(self, label, value):
        label_widget = QLabel(f"{label}:")
        label_widget.setFont(QFont("Tahoma", 10, QFont.Weight.Bold))
        
        value_widget = QLabel(str(value))
        value_widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        value_widget.setWordWrap(True)
        
        self.form_layout.addRow(label_widget, value_widget)

    def _load_details(self):
        try:
            details = self.item_manager.get_opening_balance_details(self.ob_id)
            if not details:
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على التفاصيل.")
                self.reject(); return
            
            self._add_detail_row("المعرف (ID)", details.get('id', 'N/A'))
            self._add_detail_row("رقم القيد", details.get('journal_number', 'N/A'))
            self._add_detail_row("التاريخ", details.get('opening_date', 'N/A'))
            self.form_layout.addRow(QLabel("---"))
            self._add_detail_row("كود الصنف", details.get('item_code', 'N/A'))
            self._add_detail_row("اسم الصنف", details.get('name_ar', 'N/A'))
            self._add_detail_row("المخزن", details.get('warehouse_name', 'N/A'))
            self.form_layout.addRow(QLabel("---")) 
            # Displaying the values based on the selected unit at the time of entry
            self._add_detail_row("الكمية بالوحدة المدخلة", format_decimal_string(details.get('quantity_in_selected_unit', 0.0)))
            self._add_detail_row("السعر بالوحدة المدخلة", format_decimal_string(details.get('price_in_selected_unit', 0.0)))
            self.form_layout.addRow(QLabel("---")) 
            self._add_detail_row("الكمية بالوحدة الأساسية", format_decimal_string(details.get('quantity_in_base_unit', 0.0)))
            self._add_detail_row("تكلفة الوحدة الأساسية", format_decimal_string(details.get('unit_cost', 0.0)))
            self._add_detail_row("القيمة الإجمالية", format_decimal_string(details.get('total_value', 0.0)))
            
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل", f"فشل في تحميل التفاصيل: {e}")
            self.reject()


# --- [لا تغيير] الواجهة الرئيسية ---
# في ملف: opening_balance_widget.py
# استبدل الكلاس القديم بهذا الكلاس المصحح بالكامل

class OpeningBalanceWidget(QWidget):
    PERMISSION_VIEW = "inventory.view"
    PERMISSION_MANAGE = "inventory.openingbalance.manage"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.item_manager = ItemManager()
        self.user_id = SessionManager.get_current_user_id()
        if self.user_id is None:
            QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل.")
            return
        self.setMinimumSize(800, 600)
        self.setWindowTitle("إدارة الأرصدة الافتتاحية للمخزون")
        self._init_ui()
        self._apply_permissions()
        self.load_opening_balances_table()
        self._update_action_buttons_state()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        container_widget = QWidget()
        container_layout = QVBoxLayout(container_widget)
        container_layout.setContentsMargins(10, 10, 10, 10)
        container_layout.setSpacing(10)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(container_widget)
        main_layout.addWidget(scroll_area)

        actions_layout = QHBoxLayout()
        self.new_ob_button = QPushButton("إضافة أرصدة (إدخال مجمع)")
        self.new_ob_button.setIcon(QIcon.fromTheme("document-new"))
        self.new_ob_button.clicked.connect(self.open_bulk_opening_balance_dialog)
        
        self.edit_ob_button = QPushButton("تعديل المحدد")
        self.edit_ob_button.setIcon(QIcon.fromTheme("document-edit"))
        self.edit_ob_button.clicked.connect(self.open_edit_opening_balance_dialog)

        self.delete_ob_button = QPushButton("حذف المحدد")
        self.delete_ob_button.setIcon(QIcon.fromTheme("edit-delete"))
        self.delete_ob_button.clicked.connect(self.delete_selected_opening_balance)
        
        actions_layout.addWidget(self.new_ob_button)
        actions_layout.addWidget(self.edit_ob_button)
        actions_layout.addWidget(self.delete_ob_button)
        actions_layout.addStretch()
        container_layout.addLayout(actions_layout)

        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بالتاريخ، كود/اسم الصنف، أو المخزن...")
        self.search_input.textChanged.connect(self.filter_ob_table)
        search_layout.addWidget(QLabel("بحث:")); search_layout.addWidget(self.search_input)
        container_layout.addLayout(search_layout)

        self.ob_table = QTableWidget()
        # <<< تعديل: زيادة عدد الأعمدة إلى 10 وإضافة "الوحدة" >>>
        self.ob_table.setColumnCount(10)
        self.ob_table.setHorizontalHeaderLabels(["ID", "التاريخ", "كود الصنف", "اسم الصنف", "المخزن", "الكمية", "الوحدة", "تكلفة الوحدة", "الإجمالي", "رقم القيد"])
        self.ob_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.ob_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.ob_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.ob_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.ob_table.setColumnHidden(0, True)
        self.ob_table.setAlternatingRowColors(True)
        self.ob_table.doubleClicked.connect(self.open_view_details_dialog_from_double_click)
        self.ob_table.itemSelectionChanged.connect(self._update_action_buttons_state)
        container_layout.addWidget(self.ob_table, 1)

    def _apply_permissions(self):
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)
        if not can_view:
            self.setEnabled(False)
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض هذه الواجهة.")
            return
        self.search_input.setEnabled(True)
        self.ob_table.setEnabled(True)

    def _update_action_buttons_state(self):
        has_selection = bool(self.ob_table.selectedItems())
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        self.new_ob_button.setEnabled(can_manage)
        self.edit_ob_button.setEnabled(has_selection and can_manage)
        self.delete_ob_button.setEnabled(has_selection and can_manage)

    def load_opening_balances_table(self):
        """[مُصحح ونهائي] تحميل البيانات وعرضها بالحقول الصحيحة."""
        if not SessionManager.has_permission(self.PERMISSION_VIEW): 
            self.ob_table.setRowCount(0)
            return
            
        self.ob_table.setSortingEnabled(False)
        self.ob_table.setRowCount(0)
        try:
            # الدالة التالية تجلب البيانات بالأسماء الصحيحة (quantity, unit_cost, unit_name)
            balances = self.item_manager.get_all_opening_balances_summary()
            if balances:
                for r, balance_row in enumerate(balances):
                    bal = dict(balance_row)
                    self.ob_table.insertRow(r)
                    
                    id_item = QTableWidgetItem(str(bal.get('id', '')))
                    id_item.setData(Qt.ItemDataRole.UserRole, bal.get('id'))
                    
                    self.ob_table.setItem(r, 0, id_item)
                    self.ob_table.setItem(r, 1, QTableWidgetItem(str(bal.get('opening_date', ''))))
                    self.ob_table.setItem(r, 2, QTableWidgetItem(str(bal.get('item_code', ''))))
                    self.ob_table.setItem(r, 3, QTableWidgetItem(str(bal.get('name_ar', ''))))
                    self.ob_table.setItem(r, 4, QTableWidgetItem(str(bal.get('warehouse_name', ''))))
                    
                    # <<< تعديل: استخدام الحقول الصحيحة من قاعدة البيانات >>>
                    qty = float(bal.get('quantity', 0.0)) # كان 'quantity_in_base_unit'
                    qty_item = QTableWidgetItem(format_decimal_string(qty))
                    qty_item.setTextAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
                    self.ob_table.setItem(r, 5, qty_item)

                    # <<< تعديل: إضافة حقل الوحدة >>>
                    unit_name = str(bal.get('unit_name', 'N/A'))
                    self.ob_table.setItem(r, 6, QTableWidgetItem(unit_name))

                    # <<< تعديل: استخدام الحقول الصحيحة من قاعدة البيانات >>>
                    cost = float(bal.get('unit_cost', 0.0)) # كان 'unit_cost' الذي يمثل تكلفة الوحدة الأساسية
                    cost_item = QTableWidgetItem(format_decimal_string(cost))
                    cost_item.setTextAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
                    self.ob_table.setItem(r, 7, cost_item)

                    total = float(bal.get('total_value', 0.0))
                    total_item = QTableWidgetItem(format_decimal_string(total))
                    total_item.setTextAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
                    self.ob_table.setItem(r, 8, total_item)

                    self.ob_table.setItem(r, 9, QTableWidgetItem(str(bal.get('journal_number', ''))))
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل", f"فشل في تحميل الأرصدة الافتتاحية: {e}")
        finally:
            self.ob_table.setSortingEnabled(True)
            self._update_action_buttons_state()
            self.ob_table.resizeColumnsToContents()
            self.ob_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

    def filter_ob_table(self):
        search_text = self.search_input.text().strip().lower()
        for row in range(self.ob_table.rowCount()):
            match = False
            if not search_text:
                match = True
            else:
                # <<< تعديل: إضافة عمود الوحدة للبحث >>>
                for col_idx in [1, 2, 3, 4, 6, 9]: 
                    item = self.ob_table.item(row, col_idx)
                    if item and search_text in item.text().lower():
                        match = True
                        break
            self.ob_table.setRowHidden(row, not match)

    def open_bulk_opening_balance_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self,"صلاحية مرفوضة", "ليس لديك صلاحية الإضافة.")
            return
        if self.user_id is None:
            QMessageBox.critical(self,"خطأ المستخدم","لا يمكن تحديد المستخدم الحالي.")
            return
        
        dialog = BulkOpeningBalanceDialog(
            item_manager=self.item_manager, 
            user_id=self.user_id, 
            parent_widget=self, 
            parent=self
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_opening_balances_table()

    def open_view_details_dialog_from_double_click(self, model_index):
        selected_items = self.ob_table.selectedItems()
        if not selected_items: return
        try:
            ob_id_to_view = self.ob_table.item(model_index.row(), 0).data(Qt.ItemDataRole.UserRole)
            if ob_id_to_view is None: return
            
            dialog = ViewOpeningBalanceDetailsDialog(ob_id=ob_id_to_view, item_manager=self.item_manager, parent=self)
            dialog.exec()
        except (AttributeError, IndexError) as e:
            QMessageBox.critical(self, "خطأ", f"لا يمكن عرض التفاصيل: {e}")


    def open_edit_opening_balance_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self,"صلاحية مرفوضة","ليس لديك صلاحية التعديل.")
            return
        selected_items = self.ob_table.selectedItems()
        if not selected_items:
            QMessageBox.information(self,"لم يتم التحديد","الرجاء تحديد سجل لتعديله.")
            return
        
        ob_id_to_edit = self.ob_table.item(selected_items[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        if ob_id_to_edit is None:
            QMessageBox.critical(self,"خطأ", "خطأ في الحصول على معرف السجل.")
            return
        
        if self.user_id is None:
            QMessageBox.critical(self,"خطأ المستخدم","لا يمكن تحديد المستخدم الحالي.")
            return
            
        dialog = OpeningBalanceDialog(item_manager=self.item_manager, user_id=self.user_id, parent_widget=self, ob_id=ob_id_to_edit, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
             self.load_opening_balances_table()


    def delete_selected_opening_balance(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self,"صلاحية مرفوضة","ليس لديك صلاحية الحذف.")
            return
        selected_items = self.ob_table.selectedItems()
        if not selected_items:
            QMessageBox.information(self,"لم يتم التحديد","الرجاء تحديد سجل لحذفه.")
            return
        
        ob_id_to_delete = self.ob_table.item(selected_items[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        if ob_id_to_delete is None:
            QMessageBox.critical(self,"خطأ","خطأ في الحصول على معرف السجل.")
            return

        if self.user_id is None:
            QMessageBox.critical(self,"خطأ المستخدم","لا يمكن تحديد المستخدم الحالي.")
            return
        
        reply = QMessageBox.question(self, "تأكيد الحذف", f"هل أنت متأكد من رغبتك في حذف الرصيد الافتتاحي المحدد (ID: {ob_id_to_delete})؟\nسيؤدي هذا إلى عكس القيد المحاسبي وحركة المخزون المرتبطة به.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                success, message = self.item_manager.delete_opening_balance(ob_id_to_delete, self.user_id)
                if success:
                    QMessageBox.information(self, "نجاح الحذف", message)
                    self.load_opening_balances_table()
                else:
                    QMessageBox.critical(self, "فشل الحذف", message)
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء محاولة الحذف: {e}")