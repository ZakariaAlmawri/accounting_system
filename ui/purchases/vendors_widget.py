# accounting_system/ui/purchases/vendors_widget.py

import sys
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox,
    QDoubleSpinBox, QHeaderView, QTextEdit, QGroupBox, QApplication,
    QAbstractItemView, QScrollArea, QDialog, QDialogButtonBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QRegularExpression
from PyQt6.QtGui import QIcon, QFont, QRegularExpressionValidator
from PyQt6.QtWidgets import QStyledItemDelegate

# --- استيراد المدراء والواجهات ---
from modules.customers_suppliers.customers_suppliers_manager import CustomerSupplierManager
from modules.customers_suppliers.vendor_category_manager import VendorCategoryManager
from modules.common.currency_manager import CurrencyManager
from modules.common.payment_term_manager import PaymentTermManager

# =================================================================
# النوافذ المنبثقة المساعدة (تم الإبقاء عليها لأنها ضرورية)
# =================================================================

class CurrencyComboBoxDelegate(QStyledItemDelegate):
    def __init__(self, currencies, parent=None): super().__init__(parent); self.currencies = currencies
    def createEditor(self, parent, option, index):
        editor = QComboBox(parent)
        if self.currencies:
            for currency_data in self.currencies: editor.addItem(str(currency_data["currency_name"]), currency_data["id"])
        return editor
    def setEditorData(self, editor, index):
        currency_id = index.model().data(index, Qt.ItemDataRole.UserRole)
        if currency_id is not None:
            idx = editor.findData(currency_id)
            if idx >= 0: editor.setCurrentIndex(idx)
    def setModelData(self, editor, model, index):
        model.setData(index, editor.currentText(), Qt.ItemDataRole.DisplayRole)
        model.setData(index, editor.currentData(), Qt.ItemDataRole.UserRole)

class ManageRelatedDataDialog(QDialog):
    def __init__(self, parent=None, window_title="إدارة البيانات"):
        super().__init__(parent); self.setWindowTitle(window_title); self.setMinimumSize(600, 400); self._edited_data = []
        self.main_layout = QVBoxLayout(self); self.table = QTableWidget(); self.main_layout.addWidget(self.table)
        buttons_layout = QHBoxLayout(); self.add_row_button = QPushButton("إضافة"); self.add_row_button.clicked.connect(self._add_row_handler)
        buttons_layout.addWidget(self.add_row_button); self.remove_row_button = QPushButton("حذف المحدد")
        self.remove_row_button.clicked.connect(self._remove_row_handler); buttons_layout.addWidget(self.remove_row_button); buttons_layout.addStretch()
        self.main_layout.addLayout(buttons_layout); dialog_buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        dialog_buttons.accepted.connect(self._save_data_and_accept); dialog_buttons.rejected.connect(self.reject)
        dialog_buttons.button(QDialogButtonBox.StandardButton.Save).setText("حفظ التغييرات"); dialog_buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        self.main_layout.addWidget(dialog_buttons)
    def _add_row_handler(self): raise NotImplementedError()
    def _remove_row_handler(self):
        selected_rows = self.table.selectionModel().selectedRows()
        if not selected_rows: QMessageBox.warning(self, "تنبيه", "الرجاء تحديد صف لحذفه."); return
        for index in sorted(selected_rows, key=lambda idx: idx.row(), reverse=True): self.table.removeRow(index.row())
    def _configure_table_headers(self, headers):
        self.table.setColumnCount(len(headers)); self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    def _populate_table(self, data_list): raise NotImplementedError()
    def _collect_data_from_table(self): raise NotImplementedError()
    def _save_data_and_accept(self):
        collected_data = self._collect_data_from_table()
        if collected_data is not None: self._edited_data = collected_data; self.accept()
    def get_data(self): return self._edited_data
    def set_data(self, data_list): self._edited_data = [dict(item) for item in data_list] if data_list else []; self._populate_table(self._edited_data)

class ManageCurrenciesDialog(ManageRelatedDataDialog):
    def __init__(self, parent, all_available_currencies):
        super().__init__(parent, window_title="إدارة العملات المتعامل بها")
        self.all_available_currencies = all_available_currencies
        self._configure_table_headers(["ID", "العملة*", "الرئيسية؟"])
        self.table.setColumnHidden(0, True)
        self.currency_delegate = CurrencyComboBoxDelegate(self.all_available_currencies, self.table)
        self.table.setItemDelegateForColumn(1, self.currency_delegate)
        self.table.setMinimumWidth(400)

    def _add_row_handler(self):
        row_count = self.table.rowCount(); self.table.insertRow(row_count)
        primary_item = QTableWidgetItem(); primary_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
        primary_item.setCheckState(Qt.CheckState.Unchecked); self.table.setItem(row_count, 0, QTableWidgetItem(""))
        self.table.setItem(row_count, 1, QTableWidgetItem()); self.table.setItem(row_count, 2, primary_item)
        self.table.editItem(self.table.item(row_count, 1))
    
    def _populate_table(self, data_list):
        self.table.setRowCount(0)
        for currency_data in data_list:
            row_count = self.table.rowCount(); self.table.insertRow(row_count)
            db_id_item = QTableWidgetItem(str(currency_data.get("id", ""))); currency_name = ""
            for ac in self.all_available_currencies:
                if ac["id"] == currency_data.get("currency_id"): currency_name = ac["currency_name"]; break
            currency_item = QTableWidgetItem(currency_name); currency_item.setData(Qt.ItemDataRole.UserRole, currency_data.get("currency_id"))
            primary_item = QTableWidgetItem(); primary_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            primary_item.setCheckState(Qt.CheckState.Checked if currency_data.get("is_primary") else Qt.CheckState.Unchecked)
            self.table.setItem(row_count, 0, db_id_item); self.table.setItem(row_count, 1, currency_item); self.table.setItem(row_count, 2, primary_item)

    def _collect_data_from_table(self):
        collected, used_currencies, primary_count = [], set(), 0
        for row in range(self.table.rowCount()):
            currency_id_item = self.table.item(row, 1); primary_item = self.table.item(row, 2)
            if not currency_id_item or currency_id_item.data(Qt.ItemDataRole.UserRole) is None: QMessageBox.warning(self, "بيانات ناقصة", f"الرجاء اختيار عملة للسطر {row + 1}."); return None
            currency_id = currency_id_item.data(Qt.ItemDataRole.UserRole)
            if currency_id in used_currencies: QMessageBox.warning(self, "بيانات مكررة", f"العملة '{currency_id_item.text()}' مكررة."); return None
            used_currencies.add(currency_id)
            is_primary = primary_item.checkState() == Qt.CheckState.Checked
            if is_primary: primary_count += 1
            id_item = self.table.item(row, 0); id_text = id_item.text() if id_item else ""
            db_id = int(id_text) if id_text.isdigit() else None
            data = {"id": db_id, "currency_id": currency_id, "is_primary": is_primary}; collected.append(data)
        if primary_count != 1 and collected: QMessageBox.warning(self, "بيانات خاطئة", "يجب تحديد عملة رئيسية واحدة فقط."); return None
        return collected

class ManageBankAccountsDialog(ManageRelatedDataDialog):
    def __init__(self, parent, all_available_currencies):
        super().__init__(parent, window_title="إدارة الحسابات البنكية"); self.all_available_currencies = all_available_currencies
        self._configure_table_headers(["ID", "اسم البنك*", "رقم الحساب*", "IBAN", "Swift", "عملة الحساب*"]); self.table.setColumnHidden(0, True)
        self.currency_delegate = CurrencyComboBoxDelegate(self.all_available_currencies, self.table); self.table.setItemDelegateForColumn(5, self.currency_delegate); self.table.setMinimumWidth(700)
    
    def _add_row_handler(self):
        row_count = self.table.rowCount(); self.table.insertRow(row_count)
        for col in range(self.table.columnCount()): self.table.setItem(row_count, col, QTableWidgetItem(""))
        self.table.editItem(self.table.item(row_count, 1))

    def _populate_table(self, data_list):
        self.table.setRowCount(0)
        for acc_data in data_list:
            row_count = self.table.rowCount(); self.table.insertRow(row_count)
            self.table.setItem(row_count, 0, QTableWidgetItem(str(acc_data.get("id", ""))))
            self.table.setItem(row_count, 1, QTableWidgetItem(acc_data.get("bank_name", ""))); self.table.setItem(row_count, 2, QTableWidgetItem(acc_data.get("account_number", "")))
            self.table.setItem(row_count, 3, QTableWidgetItem(acc_data.get("iban", ""))); self.table.setItem(row_count, 4, QTableWidgetItem(acc_data.get("swift_code", "")))
            currency_name, currency_id = "", acc_data.get("currency_id")
            for ac in self.all_available_currencies:
                if ac["id"] == currency_id: currency_name = ac["currency_name"]; break
            currency_item = QTableWidgetItem(currency_name); currency_item.setData(Qt.ItemDataRole.UserRole, currency_id); self.table.setItem(row_count, 5, currency_item)

    def _collect_data_from_table(self):
        collected = []
        for row in range(self.table.rowCount()):
            bank_name, account_number = self.table.item(row, 1).text().strip(), self.table.item(row, 2).text().strip()
            currency_id = self.table.item(row, 5).data(Qt.ItemDataRole.UserRole)
            if not (bank_name and account_number and currency_id is not None): QMessageBox.warning(self, "بيانات ناقصة", f"بيانات الحساب البنكي في السطر {row + 1} غير مكتملة."); return None
            data = {"id": int(self.table.item(row, 0).text()) if self.table.item(row, 0).text() else None, "bank_name": bank_name, "account_number": account_number, "iban": self.table.item(row, 3).text().strip(),
                    "swift_code": self.table.item(row, 4).text().strip(), "currency_id": currency_id}; collected.append(data)
        return collected

class DetailsDisplayDialog(QDialog):
    def __init__(self, title, data_dict, parent=None):
        super().__init__(parent); self.setWindowTitle(title); self.setMinimumSize(500, 450)
        main_layout = QVBoxLayout(self); scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True); main_layout.addWidget(scroll_area)
        content_widget = QWidget(); scroll_area.setWidget(content_widget); self.details_layout = QVBoxLayout(content_widget)
        self.populate_details(data_dict); button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.button(QDialogButtonBox.StandardButton.Close).setText("إغلاق"); button_box.rejected.connect(self.reject); main_layout.addWidget(button_box)
    def populate_details(self, data_dict):
        basic_group = QGroupBox("البيانات الأساسية"); form_layout = QFormLayout(basic_group)
        display_map = {"vendor_code": "كود المورد", "full_name_company": "الاسم / الشركة", "ap_account_name": "حساب الذمم الدائنة", "primary_phone": "الهاتف", "email": "البريد الإلكتروني", "category_name": "الفئة", "contact_person_name": "جهة الاتصال", "is_active": "نشط"}
        for key, label in display_map.items():
            if key in data_dict:
                value = data_dict[key]; value_str = "نعم" if key == 'is_active' and value else str(value if value is not None else "-")
                value_display = QLineEdit(value_str); value_display.setReadOnly(True); value_display.setStyleSheet("background-color: #f0f0f0;"); form_layout.addRow(QLabel(f"<b>{label}:</b>"), value_display)
        self.details_layout.addWidget(basic_group)
        if "bank_accounts" in data_dict and data_dict["bank_accounts"]:
            banks_group = QGroupBox("الحسابات البنكية"); banks_layout = QVBoxLayout(banks_group)
            for bank in data_dict["bank_accounts"]:
                bank_details = (f"<b>{bank.get('bank_name', '')}</b>: {bank.get('account_number', '')} (IBAN: {bank.get('iban', '-')})")
                banks_layout.addWidget(QLabel(bank_details))
            self.details_layout.addWidget(banks_group)
        if data_dict.get("notes"):
            notes_group = QGroupBox("ملاحظات"); notes_layout = QVBoxLayout(notes_group); notes_display = QTextEdit(data_dict["notes"])
            notes_display.setReadOnly(True); notes_layout.addWidget(notes_display); self.details_layout.addWidget(notes_group)
        self.details_layout.addStretch()

class AccountSelectionDialog(QDialog):
    account_selected = pyqtSignal(dict)
    def __init__(self, accounts, parent=None):
        super().__init__(parent); self.setWindowTitle("اختر حساب"); self.setMinimumSize(500, 400); self.all_accounts = accounts
        layout = QVBoxLayout(self); self.search_input = QLineEdit(); self.search_input.setPlaceholderText("ابحث بالكود أو الاسم...")
        self.search_input.textChanged.connect(self.filter_accounts); layout.addWidget(self.search_input)
        self.accounts_table = QTableWidget(); self.accounts_table.setColumnCount(3); self.accounts_table.setHorizontalHeaderLabels(["ID", "كود الحساب", "اسم الحساب"])
        self.accounts_table.setColumnHidden(0, True); header = self.accounts_table.horizontalHeader(); header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch); self.accounts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.accounts_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.accounts_table.doubleClicked.connect(self.accept_selection); layout.addWidget(self.accounts_table)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(self.accept_selection); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
        self.populate_table(self.all_accounts)
    def populate_table(self, accounts):
        self.accounts_table.setRowCount(0)
        for account in accounts:
            row_position = self.accounts_table.rowCount(); self.accounts_table.insertRow(row_position)
            self.accounts_table.setItem(row_position, 0, QTableWidgetItem(str(account.get('id', '')))); self.accounts_table.setItem(row_position, 1, QTableWidgetItem(str(account.get('code', ''))))
            self.accounts_table.setItem(row_position, 2, QTableWidgetItem(str(account.get('name', ''))))
    def filter_accounts(self):
        search_text = self.search_input.text().lower()
        if not search_text: self.populate_table(self.all_accounts); return
        filtered_accounts = [acc for acc in self.all_accounts if search_text in acc.get('code', '').lower() or search_text in acc.get('name', '').lower()]
        self.populate_table(filtered_accounts)
    def accept_selection(self):
        selected_rows = self.accounts_table.selectionModel().selectedRows()
        if not selected_rows: QMessageBox.warning(self, "تنبيه", "الرجاء تحديد حساب من القائمة."); return
        row = selected_rows[0].row()
        self.account_selected.emit({"id": int(self.accounts_table.item(row, 0).text()), "name": self.accounts_table.item(row, 2).text(), "code": self.accounts_table.item(row, 1).text()})
        self.accept()

# هذه الكلاسات موروثة من ملف العملاء ولكن تم تعديلها لتناسب الموردين
from ui.sales.customers_widget import CustomerDialog

# --- الكود الجديد ---
class VendorDialog(CustomerDialog):
    def __init__(self, parent, vendor_data=None, categories=None, payment_terms=None, currencies_lookup=None, ap_accounts=None, currency_manager=None, user_id=None):
        # تمرير المعلمات الجديدة إلى الكلاس الأب
        super().__init__(parent, customer_data=vendor_data, categories=categories, payment_terms=payment_terms, 
                         currencies_lookup=currencies_lookup, ar_accounts=ap_accounts, 
                         currency_manager=currency_manager, user_id=user_id)
        
        self.setWindowTitle("إضافة مورد جديد" if not vendor_data else "تعديل بيانات المورد")
        # ... باقي الكود في الدالة يبقى كما هو ...
        self.name_label.setText("الاسم / اسم الشركة*:")
        self.ar_account_label.setText("حساب الذمم الدائنة*:")
        self.category_label.setText("فئة المورد:")
        self.ar_account_display.setPlaceholderText("انقر لاختيار حساب الذمم الدائنة...")
        if vendor_data:
            ap_id = self.customer_data_original.get("ap_account_id")
            if ap_id is not None:
                for acc in self.ar_accounts: 
                    if acc['id'] == ap_id: self.set_selected_ar_account(acc); break
            cat_id = self.customer_data_original.get("vendor_category_id")
            if cat_id is not None: self.category_combo.setCurrentIndex(self.category_combo.findData(cat_id))
        self.manage_bank_button = QPushButton("إدارة الحسابات البنكية")
        self.manage_bank_button.clicked.connect(self._open_manage_bank_accounts_dialog)
        self.layout().itemAt(0).widget().widget().layout().addWidget(self.manage_bank_button)
        self.edited_vendor_bank_accounts = [dict(b) for b in self.customer_data_original.get("bank_accounts", [])]
        
    def _open_manage_bank_accounts_dialog(self):
        dialog = ManageBankAccountsDialog(self, self.currencies_lookup); dialog.set_data(self.edited_vendor_bank_accounts)
        if dialog.exec() == QDialog.DialogCode.Accepted: self.edited_vendor_bank_accounts = dialog.get_data()
    
    def get_customer_data(self):
        data = super().get_customer_data()
        if data:
            data['ap_account_id'] = data.pop('ar_account_id')
            data['vendor_category_id'] = data.pop('customer_category_id')
            data['bank_accounts'] = self.edited_vendor_bank_accounts
        return data

# =================================================================
# الكلاس الرئيسي للواجهة (تم تعديله)
# =================================================================
class VendorsWidget(QWidget):
    PERMISSION_VENDOR_VIEW = "vendors.view"
    PERMISSION_VENDOR_MANAGE = "vendors.manage"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("إدارة الموردين")
        self.setMinimumSize(800, 600)

        self.cs_manager = CustomerSupplierManager()
        self.vendor_category_manager = VendorCategoryManager()
        self.payment_term_manager = PaymentTermManager()
        self.currency_manager = CurrencyManager()
        
        self.ap_accounts_list = []
        self.currencies_lookup = []
        self.vendor_categories = []
        self.payment_terms_lookup = []
        
        self._init_ui()
        self._load_initial_lookups()
        self._load_vendors_data()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        actions_layout = QHBoxLayout()
        self.add_button = QPushButton("إضافة مورد")
        self.edit_button = QPushButton("تعديل المورد")
        self.delete_button = QPushButton("حذف المورد")
        self.refresh_button = QPushButton("تحديث")
        actions_layout.addWidget(self.add_button); actions_layout.addWidget(self.edit_button); actions_layout.addWidget(self.delete_button)
        actions_layout.addStretch(); actions_layout.addWidget(self.refresh_button)
        main_layout.addLayout(actions_layout)

        self.vendors_table = QTableWidget()
        self._configure_vendors_table()
        main_layout.addWidget(self.vendors_table)

        self.add_button.clicked.connect(self._add_item)
        self.edit_button.clicked.connect(self._edit_item)
        self.delete_button.clicked.connect(self._delete_item)
        self.refresh_button.clicked.connect(self._load_vendors_data)
        
    def _configure_vendors_table(self):
        self.vendors_table.setColumnCount(7)
        self.vendors_table.setHorizontalHeaderLabels(["ID", "الكود", "الاسم / الشركة", "الفئة", "الهاتف", "البريد", "نشط؟"])
        self.vendors_table.setColumnHidden(0, True)
        self.vendors_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.vendors_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.vendors_table.doubleClicked.connect(self._show_item_details)
        header = self.vendors_table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)

    def _load_initial_lookups(self):
        try:
            self.vendor_categories = self.vendor_category_manager.get_all_vendor_categories() or []
            self.payment_terms_lookup = self.payment_term_manager.get_all_payment_terms() or []
            self.currencies_lookup = self.currency_manager.get_all_currencies() or []
            ap_rows = self.cs_manager.get_ar_ap_accounts('211000') # جلب حسابات الموردين فقط
            self.ap_accounts_list = [dict(row) for row in ap_rows] if ap_rows else []
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل البيانات المساعدة: {e}")
            
        # في VendorsWidget
    def _load_vendors_data(self):
        self.vendors_table.setRowCount(0)
        # استلام البيانات كقائمة من كائنات sqlite3.Row
        data = self.cs_manager.get_all_vendors_summary()
        if data:
            # === بداية التعديل ===
            for row, record_row in enumerate(data):
                record = dict(record_row) # <-- تحويل الصف إلى قاموس
                # === نهاية التعديل ===
                self.vendors_table.insertRow(row)
                self.vendors_table.setItem(row, 0, QTableWidgetItem(str(record['id'])))
                self.vendors_table.setItem(row, 1, QTableWidgetItem(record.get('vendor_code', '')))
                self.vendors_table.setItem(row, 2, QTableWidgetItem(record.get('full_name_company', '')))
                self.vendors_table.setItem(row, 3, QTableWidgetItem(record.get('category_name', '')))
                self.vendors_table.setItem(row, 4, QTableWidgetItem(record.get('primary_phone', '')))
                self.vendors_table.setItem(row, 5, QTableWidgetItem(record.get('email', '')))
                self.vendors_table.setItem(row, 6, QTableWidgetItem("نعم" if record.get('is_active') else "لا"))
        self.vendors_table.resizeColumnsToContents()

    def _add_item(self):
        dialog = VendorDialog(self, categories=self.vendor_categories, payment_terms=self.payment_terms_lookup, 
                              currencies_lookup=self.currencies_lookup, ap_accounts=self.ap_accounts_list,
                              currency_manager=self.currency_manager, user_id=1) # افترض أن user_id هو 1 مؤقتاً
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_customer_data()
            if data:
                vendor_id, msg = self.cs_manager.add_vendor(data)
                if vendor_id: 
                    QMessageBox.information(self, "نجاح", msg)
                    self._load_vendors_data()
                    self.currencies_lookup = self.currency_manager.get_all_currencies() # تحديث القائمة الرئيسية
                else: 
                    QMessageBox.critical(self, "فشل", msg or "فشلت عملية الإضافة.")

    def _edit_item(self):
        selected_rows = self.vendors_table.selectionModel().selectedRows()
        if not selected_rows: QMessageBox.warning(self, "تنبيه", "الرجاء تحديد مورد لتعديله."); return
        vendor_id = int(self.vendors_table.item(selected_rows[0].row(), 0).text())
        vendor_data, currencies, bank_accounts = self.cs_manager.get_vendor_details(vendor_id)
        if not vendor_data: QMessageBox.critical(self, "خطأ", "لم يتم العثور على بيانات المورد."); return
        vendor_data["currencies"] = currencies; vendor_data["bank_accounts"] = bank_accounts
        
        dialog = VendorDialog(self, vendor_data=vendor_data, categories=self.vendor_categories, 
                              payment_terms=self.payment_terms_lookup, currencies_lookup=self.currencies_lookup, 
                              ap_accounts=self.ap_accounts_list, currency_manager=self.currency_manager, user_id=1) # افترض أن user_id هو 1 مؤقتاً
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated_data = dialog.get_customer_data()
            if updated_data:
                success, msg = self.cs_manager.update_vendor(vendor_id, updated_data)
                if success: 
                    QMessageBox.information(self, "نجاح", msg)
                    self._load_vendors_data()
                    self.currencies_lookup = self.currency_manager.get_all_currencies() # تحديث القائمة الرئيسية
                else: 
                    QMessageBox.critical(self, "فشل", msg or "فشلت عملية التحديث.")

    def _delete_item(self):
        selected_rows = self.vendors_table.selectionModel().selectedRows()
        if not selected_rows: QMessageBox.warning(self, "تنبيه", "الرجاء تحديد مورد لحذفه."); return
        vendor_id = int(self.vendors_table.item(selected_rows[0].row(), 0).text()); vendor_name = self.vendors_table.item(selected_rows[0].row(), 2).text()
        reply = QMessageBox.question(self, "تأكيد الحذف", f"هل أنت متأكد من حذف المورد '{vendor_name}'؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            success, message = self.cs_manager.delete_vendor(vendor_id)
            if success: QMessageBox.information(self, "نجاح", message); self._load_vendors_data()
            else: QMessageBox.warning(self, "فشل الحذف", message)

    def _show_item_details(self):
        selected_rows = self.vendors_table.selectionModel().selectedRows()
        if not selected_rows: return
        item_id = int(self.vendors_table.item(selected_rows[0].row(), 0).text())
        vendor_info, currencies, bank_accounts = self.cs_manager.get_vendor_details(vendor_id=item_id)
        if vendor_info:
            details_data = vendor_info
            details_data["currencies"] = currencies
            details_data["bank_accounts"] = bank_accounts
            dialog = DetailsDisplayDialog("تفاصيل المورد", details_data, self); dialog.exec()
        else:
            QMessageBox.critical(self, "خطأ", "فشل في جلب تفاصيل المورد.")