# accounting_system/ui/customers_suppliers/customers_suppliers_widget.py

import sys
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QDateEdit,
    QDoubleSpinBox, QHeaderView, QTextEdit, QGroupBox, QApplication,
    QAbstractItemView, QScrollArea, QTabWidget, QCheckBox, QDialog,
    QDialogButtonBox, QStackedWidget, QButtonGroup
)
from PyQt6.QtCore import Qt, pyqtSignal, QRegularExpression
from PyQt6.QtGui import QIcon, QFont, QRegularExpressionValidator
from PyQt6.QtWidgets import QStyledItemDelegate

# --- استيراد المدراء والواجهات ---
from modules.customers_suppliers.customers_suppliers_manager import CustomerSupplierManager
from core.session_manager import SessionManager
from modules.customers_suppliers.customer_category_manager import CustomerCategoryManager
from modules.customers_suppliers.vendor_category_manager import VendorCategoryManager
from modules.common.currency_manager import CurrencyManager
from modules.common.payment_term_manager import PaymentTermManager


# =================================================================
# Helper Dialogs (Preserved and New)
# =================================================================

class CurrencyComboBoxDelegate(QStyledItemDelegate):
    # This class remains unchanged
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
    # This class remains unchanged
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
        row_count = self.table.rowCount()
        self.table.insertRow(row_count)
        primary_item = QTableWidgetItem()
        primary_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
        primary_item.setCheckState(Qt.CheckState.Unchecked)
        self.table.setItem(row_count, 0, QTableWidgetItem(""))
        self.table.setItem(row_count, 1, QTableWidgetItem())
        self.table.setItem(row_count, 2, primary_item)
        self.table.editItem(self.table.item(row_count, 1))

    def _populate_table(self, data_list):
        self.table.setRowCount(0)
        for currency_data in data_list:
            row_count = self.table.rowCount()
            self.table.insertRow(row_count)
            db_id_item = QTableWidgetItem(str(currency_data.get("id", "")))
            currency_name = ""
            for ac in self.all_available_currencies:
                if ac["id"] == currency_data.get("currency_id"):
                    currency_name = ac["currency_name"]
                    break
            currency_item = QTableWidgetItem(currency_name)
            currency_item.setData(Qt.ItemDataRole.UserRole, currency_data.get("currency_id"))
            primary_item = QTableWidgetItem()
            primary_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            primary_item.setCheckState(Qt.CheckState.Checked if currency_data.get("is_primary") else Qt.CheckState.Unchecked)
            self.table.setItem(row_count, 0, db_id_item)
            self.table.setItem(row_count, 1, currency_item)
            self.table.setItem(row_count, 2, primary_item)

    def _collect_data_from_table(self):
        collected, used_currencies, primary_count = [], set(), 0
        # --- الكود المعدّل والآمن ---
        for row in range(self.table.rowCount()):
            currency_id_item = self.table.item(row, 1)
            primary_item = self.table.item(row, 2)
            if not currency_id_item or currency_id_item.data(Qt.ItemDataRole.UserRole) is None:
                QMessageBox.warning(self, "بيانات ناقصة", f"الرجاء اختيار عملة للسطر {row + 1}."); return None
            
            currency_id = currency_id_item.data(Qt.ItemDataRole.UserRole)
            if currency_id in used_currencies:
                QMessageBox.warning(self, "بيانات مكررة", f"العملة '{currency_id_item.text()}' مكررة."); return None
            used_currencies.add(currency_id)
            
            is_primary = primary_item.checkState() == Qt.CheckState.Checked
            if is_primary: primary_count += 1

            # --- بداية التعديل ---
            # احصل على النص من خلية الـ ID
            id_item = self.table.item(row, 0)
            id_text = id_item.text() if id_item else ""

            # حوّل النص إلى رقم فقط إذا كان يحتوي على أرقام، وإلا اعتبره None
            # هذا يحل مشكلة قيمة "None" النصية
            db_id = int(id_text) if id_text.isdigit() else None
            
            data = {"id": db_id, "currency_id": currency_id, "is_primary": is_primary}
            # --- نهاية التعديل ---

            collected.append(data)
        if primary_count != 1 and collected:
            QMessageBox.warning(self, "بيانات خاطئة", "يجب تحديد عملة رئيسية واحدة فقط."); return None
        return collected

class ManageBankAccountsDialog(ManageRelatedDataDialog):
    def __init__(self, parent, all_available_currencies):
        super().__init__(parent, window_title="إدارة الحسابات البنكية")
        self.all_available_currencies = all_available_currencies
        self._configure_table_headers(["ID", "اسم البنك*", "رقم الحساب*", "IBAN", "Swift", "عملة الحساب*"])
        self.table.setColumnHidden(0, True)
        self.currency_delegate = CurrencyComboBoxDelegate(self.all_available_currencies, self.table)
        self.table.setItemDelegateForColumn(5, self.currency_delegate)
        self.table.setMinimumWidth(700)

    def _add_row_handler(self):
        row_count = self.table.rowCount()
        self.table.insertRow(row_count)
        for col in range(self.table.columnCount()): self.table.setItem(row_count, col, QTableWidgetItem(""))
        self.table.editItem(self.table.item(row_count, 1))

    def _populate_table(self, data_list):
        self.table.setRowCount(0)
        for acc_data in data_list:
            row_count = self.table.rowCount()
            self.table.insertRow(row_count)
            self.table.setItem(row_count, 0, QTableWidgetItem(str(acc_data.get("id", ""))))
            self.table.setItem(row_count, 1, QTableWidgetItem(acc_data.get("bank_name", "")))
            self.table.setItem(row_count, 2, QTableWidgetItem(acc_data.get("account_number", "")))
            self.table.setItem(row_count, 3, QTableWidgetItem(acc_data.get("iban", "")))
            self.table.setItem(row_count, 4, QTableWidgetItem(acc_data.get("swift_code", "")))
            currency_name, currency_id = "", acc_data.get("currency_id")
            for ac in self.all_available_currencies:
                if ac["id"] == currency_id: currency_name = ac["currency_name"]; break
            currency_item = QTableWidgetItem(currency_name)
            currency_item.setData(Qt.ItemDataRole.UserRole, currency_id)
            self.table.setItem(row_count, 5, currency_item)

    def _collect_data_from_table(self):
        collected = []
        for row in range(self.table.rowCount()):
            bank_name, account_number = self.table.item(row, 1).text().strip(), self.table.item(row, 2).text().strip()
            currency_id = self.table.item(row, 5).data(Qt.ItemDataRole.UserRole)
            if not (bank_name and account_number and currency_id is not None):
                QMessageBox.warning(self, "بيانات ناقصة", f"بيانات الحساب البنكي في السطر {row + 1} غير مكتملة."); return None
            data = {"id": int(self.table.item(row, 0).text()) if self.table.item(row, 0).text() else None,
                    "bank_name": bank_name, "account_number": account_number, "iban": self.table.item(row, 3).text().strip(),
                    "swift_code": self.table.item(row, 4).text().strip(), "currency_id": currency_id}
            collected.append(data)
        return collected
    
class DetailsDisplayDialog(QDialog):
    """نافذة منبثقة لعرض تفاصيل سجل (عميل أو مورد) للقراءة فقط."""
    def __init__(self, title, data_dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(500, 450)

        main_layout = QVBoxLayout(self)
        
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        main_layout.addWidget(scroll_area)

        content_widget = QWidget()
        scroll_area.setWidget(content_widget)
        
        self.details_layout = QVBoxLayout(content_widget)
        self.populate_details(data_dict)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.button(QDialogButtonBox.StandardButton.Close).setText("إغلاق")
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def populate_details(self, data_dict):
        # البيانات الأساسية
        basic_group = QGroupBox("البيانات الأساسية")
        form_layout = QFormLayout(basic_group)
        form_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        
        display_map = {
            "customer_code": "كود العميل", "vendor_code": "كود المورد",
            "full_name_company": "الاسم / الشركة", "ar_account_name": "حساب الذمم المدينة",
            "ap_account_name": "حساب الذمم الدائنة", "primary_phone": "الهاتف", "email": "البريد الإلكتروني",
            "credit_limit": "حد الائتمان", "category_name": "الفئة",
            "contact_person_name": "جهة الاتصال", "is_active": "نشط"
        }

        for key, label in display_map.items():
            if key in data_dict:
                value = data_dict[key]
                if key == 'is_active':
                    value_str = "نعم" if value else "لا"
                else:
                    value_str = str(value) if value is not None else "-"
                
                value_display = QLineEdit(value_str)
                value_display.setReadOnly(True)
                value_display.setStyleSheet("background-color: #f0f0f0;")
                form_layout.addRow(QLabel(f"<b>{label}:</b>"), value_display)

        self.details_layout.addWidget(basic_group)

        # العنوان
        address_group = QGroupBox("العنوان")
        address_layout = QFormLayout(address_group)
        address_data = {
            "address_street": "الشارع", "address_city": "المدينة",
            "address_country": "الدولة", "address_postal_code": "الرمز البريدي"
        }
        has_address = False
        for key, label in address_data.items():
            if data_dict.get(key):
                has_address = True
                value_display = QLineEdit(str(data_dict[key]))
                value_display.setReadOnly(True)
                value_display.setStyleSheet("background-color: #f0f0f0;")
                address_layout.addRow(QLabel(f"<b>{label}:</b>"), value_display)
        
        if has_address:
            self.details_layout.addWidget(address_group)

        # العملات
        if "currencies" in data_dict and data_dict["currencies"]:
            currencies_group = QGroupBox("العملات المتعامل بها")
            currencies_layout = QVBoxLayout(currencies_group)
            for currency in data_dict["currencies"]:
                primary_text = " (رئيسية)" if currency.get("is_primary") else ""
                currencies_layout.addWidget(QLabel(f"- {currency.get('name', '')}{primary_text}"))
            self.details_layout.addWidget(currencies_group)

        # الحسابات البنكية (للموردين)
        if "bank_accounts" in data_dict and data_dict["bank_accounts"]:
            banks_group = QGroupBox("الحسابات البنكية")
            banks_layout = QVBoxLayout(banks_group)
            for bank in data_dict["bank_accounts"]:
                bank_details = (f"<b>{bank.get('bank_name', '')}</b>: "
                                f"{bank.get('account_number', '')} (IBAN: {bank.get('iban', '-')})")
                banks_layout.addWidget(QLabel(bank_details))
            self.details_layout.addWidget(banks_group)
            
        # الملاحظات
        if data_dict.get("notes"):
            notes_group = QGroupBox("ملاحظات")
            notes_layout = QVBoxLayout(notes_group)
            notes_display = QTextEdit(data_dict["notes"])
            notes_display.setReadOnly(True)
            notes_layout.addWidget(notes_display)
            self.details_layout.addWidget(notes_group)
            
        self.details_layout.addStretch()

# =================================================================
# New Helper Dialog for Account Selection
# =================================================================
class AccountSelectionDialog(QDialog):
    """
    نافذة منبثقة جديدة لاختيار حساب من قائمة قابلة للبحث.
    """
    account_selected = pyqtSignal(dict)

    def __init__(self, accounts, parent=None):
        super().__init__(parent)
        self.setWindowTitle("اختر حساب")
        self.setMinimumSize(500, 400)
        self.all_accounts = accounts
        
        layout = QVBoxLayout(self)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بالكود أو الاسم...")
        self.search_input.textChanged.connect(self.filter_accounts)
        layout.addWidget(self.search_input)
        
        self.accounts_table = QTableWidget()
        self.accounts_table.setColumnCount(3)
        self.accounts_table.setHorizontalHeaderLabels(["ID", "كود الحساب", "اسم الحساب"])
        self.accounts_table.setColumnHidden(0, True)
        self.accounts_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.accounts_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.accounts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.accounts_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.accounts_table.doubleClicked.connect(self.accept_selection)
        layout.addWidget(self.accounts_table)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept_selection)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
        self.populate_table(self.all_accounts)

    # customers_suppliers_widget.py
# داخل الكلاس AccountSelectionDialog

    def populate_table(self, accounts):
        self.accounts_table.setRowCount(0)
        # حلقة التكرار التي تمر على الحسابات
        for account in accounts:
            # ==========================================================
            # === أضف هذا السطر الهام للطباعة والتشخيص ===
            print(f"جاري معالجة وعرض الحساب: {account}")
            # ==========================================================

            row_position = self.accounts_table.rowCount()
            self.accounts_table.insertRow(row_position)
            
            # بقية الكود كما هو
            self.accounts_table.setItem(row_position, 0, QTableWidgetItem(str(account.get('id', ''))))
            self.accounts_table.setItem(row_position, 1, QTableWidgetItem(str(account.get('code', ''))))
            self.accounts_table.setItem(row_position, 2, QTableWidgetItem(str(account.get('name', ''))))
            
    def filter_accounts(self):
        search_text = self.search_input.text().lower()
        if not search_text:
            self.populate_table(self.all_accounts); return
        # --- بداية التعديل: استخدم .get() لتجنب الخطأ أثناء البحث ---
        filtered_accounts = [
            acc for acc in self.all_accounts 
            if search_text in acc.get('account_code', '').lower() or \
            search_text in acc.get('account_name', '').lower()
        ]
        # --- نهاية التعديل ---
        self.populate_table(filtered_accounts)

    def accept_selection(self):
        selected_rows = self.accounts_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد حساب من القائمة.")
            return
        
        row = selected_rows[0].row()
        self.account_selected.emit({
            "id": int(self.accounts_table.item(row, 0).text()),
            "name": self.accounts_table.item(row, 2).text(),
            "code": self.accounts_table.item(row, 1).text()
        })
        self.accept()


# =================================================================
# Main Dialogs for Customer/Vendor (Updated to use new selection dialog)
# =================================================================

class CustomerDialog(QDialog):
    def __init__(self, parent, customer_data=None, categories=None, payment_terms=None, currencies_lookup=None, ar_accounts=None):
        super().__init__(parent)
        self.setWindowTitle("إضافة عميل جديد" if not customer_data else "تعديل بيانات العميل")
        self.setMinimumSize(650, 580)
        
        self.customer_data_original = customer_data or {}
        self.categories = categories or []
        self.payment_terms = payment_terms or []
        self.currencies_lookup = currencies_lookup or []
        self.ar_accounts = ar_accounts or []
        self.edited_customer_currencies = [dict(c) for c in self.customer_data_original.get("currencies", [])]
        self.selected_ar_account = None

        self.setup_ui()
        if customer_data: self.load_customer_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True); layout.addWidget(scroll_area)
        scroll_content_widget = QWidget(); scroll_area.setWidget(scroll_content_widget)
        main_form_layout = QVBoxLayout(scroll_content_widget)

        basic_group = QGroupBox("البيانات الأساسية")
        form_layout = QFormLayout(basic_group)
        
        self.name_label = QLabel("الاسم / اسم الشركة*:")
        self.name_input = QLineEdit()
        form_layout.addRow(self.name_label, self.name_input)
        
        self.ar_account_label = QLabel("حساب الذمم المدينة*:")
        ar_account_layout = QHBoxLayout()
        self.ar_account_display = QLineEdit(); self.ar_account_display.setReadOnly(True); self.ar_account_display.setPlaceholderText("انقر للاختيار...")
        self.ar_account_button = QPushButton("..."); self.ar_account_button.setFixedWidth(40)
        self.ar_account_button.clicked.connect(self.open_ar_account_selection)
        ar_account_layout.addWidget(self.ar_account_display); ar_account_layout.addWidget(self.ar_account_button)
        form_layout.addRow(self.ar_account_label, ar_account_layout)

        self.phone_input = QLineEdit(); self.phone_input.setValidator(QRegularExpressionValidator(QRegularExpression(r"^[0-9\s\+\-\(\)]*?$")))
        form_layout.addRow("الهاتف:", self.phone_input)
        self.email_input = QLineEdit(); self.email_input.setValidator(QRegularExpressionValidator(QRegularExpression(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")))
        form_layout.addRow("البريد الإلكتروني:", self.email_input)
        main_form_layout.addWidget(basic_group)
        
        address_group = QGroupBox("العنوان (اختياري)"); address_layout = QFormLayout(address_group)
        self.address_street_input = QLineEdit()
        address_layout.addRow("الشارع:", self.address_street_input)
        city_country_layout = QHBoxLayout()
        self.address_city_input = QLineEdit(); self.address_country_input = QLineEdit()
        city_country_layout.addWidget(self.address_city_input); city_country_layout.addWidget(self.address_country_input)
        address_layout.addRow("المدينة / الدولة:", city_country_layout)
        self.address_postal_code_input = QLineEdit()
        address_layout.addRow("الرمز البريدي:", self.address_postal_code_input)
        main_form_layout.addWidget(address_group)
        
        other_group = QGroupBox("معلومات إضافية"); other_layout = QFormLayout(other_group)
        self.credit_limit_input = QDoubleSpinBox(); self.credit_limit_input.setMaximum(999999999.99)
        other_layout.addRow("حد الائتمان:", self.credit_limit_input)
        self.category_label = QLabel("فئة العميل:")
        self.category_combo = QComboBox(); self.category_combo.addItem("-- لا يوجد --", None)
        for cat in self.categories: self.category_combo.addItem(cat['name'], cat['id'])
        other_layout.addRow(self.category_label, self.category_combo)
        self.contact_name_input = QLineEdit()
        other_layout.addRow("جهة الاتصال:", self.contact_name_input)
        self.notes_input = QTextEdit(); self.notes_input.setFixedHeight(60)
        other_layout.addRow("ملاحظات:", self.notes_input)
        main_form_layout.addWidget(other_group)

        self.manage_currencies_button = QPushButton("إدارة العملات المتعامل بها")
        self.manage_currencies_button.clicked.connect(self._open_manage_currencies_dialog)
        main_form_layout.addWidget(self.manage_currencies_button)
        main_form_layout.addStretch()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept_dialog); buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def open_ar_account_selection(self):
        dialog = AccountSelectionDialog(self.ar_accounts, self)
        dialog.account_selected.connect(self.set_selected_ar_account)
        dialog.exec()
        
    def set_selected_ar_account(self, account_data):
        self.selected_ar_account = account_data
        self.ar_account_display.setText(f"{account_data['code']} - {account_data['name']}")

    def load_customer_data(self):
        data = self.customer_data_original;
        if not data: return
        self.name_input.setText(data.get("full_name_company", ""))
        self.phone_input.setText(data.get("primary_phone", ""))
        self.email_input.setText(data.get("email", ""))
        self.credit_limit_input.setValue(float(data.get("credit_limit", 0.0)))
        self.address_street_input.setText(data.get("address_street", ""))
        self.address_city_input.setText(data.get("address_city", ""))
        self.address_country_input.setText(data.get("address_country", ""))
        self.address_postal_code_input.setText(data.get("address_postal_code", ""))
        self.contact_name_input.setText(data.get("contact_person_name", ""))
        self.notes_input.setPlainText(data.get("notes", ""))
        ar_id = data.get("ar_account_id")
        if ar_id is not None:
            for acc in self.ar_accounts:
                if acc['id'] == ar_id: self.set_selected_ar_account(acc); break
        cat_id = data.get("customer_category_id")
        if cat_id is not None: self.category_combo.setCurrentIndex(self.category_combo.findData(cat_id))

    def _open_manage_currencies_dialog(self):
        dialog = ManageCurrenciesDialog(self, self.currencies_lookup)
        dialog.set_data(self.edited_customer_currencies)
        if dialog.exec() == QDialog.DialogCode.Accepted: self.edited_customer_currencies = dialog.get_data()
    
    def accept_dialog(self):
        if not self.name_input.text().strip(): QMessageBox.warning(self, "بيانات ناقصة", "اسم العميل حقل إلزامي."); return
        if not self.selected_ar_account: QMessageBox.warning(self, "بيانات ناقصة", "حساب الذمم المدينة حقل إلزامي."); return
        if self.email_input.text() and not self.email_input.hasAcceptableInput(): QMessageBox.warning(self, "بيانات غير صحيحة", "الرجاء إدخال بريد إلكتروني صالح."); return
        if not self.edited_customer_currencies: QMessageBox.warning(self, "بيانات ناقصة", "يجب تحديد عملة واحدة على الأقل للعميل."); return
        self.accept()

    def get_customer_data(self):
        return {"full_name_company": self.name_input.text().strip(),
                "ar_account_id": self.selected_ar_account['id'],
                "address_street": self.address_street_input.text().strip(),
                "address_city": self.address_city_input.text().strip(),
                "address_country": self.address_country_input.text().strip(),
                "address_postal_code": self.address_postal_code_input.text().strip(),
                "phone": self.phone_input.text().strip(), "email": self.email_input.text().strip(),
                "credit_limit": self.credit_limit_input.value(),
                "customer_category_id": self.category_combo.currentData(),
                "contact_person_name": self.contact_name_input.text().strip(),
                "notes": self.notes_input.toPlainText().strip(),
                "associated_currencies": self.edited_customer_currencies,
                "is_active": True}



class VendorDialog(CustomerDialog):
    def __init__(self, parent, vendor_data=None, categories=None, payment_terms=None, currencies_lookup=None, ap_accounts=None):
        super().__init__(parent, customer_data=vendor_data, categories=categories, payment_terms=payment_terms, currencies_lookup=currencies_lookup, ar_accounts=ap_accounts)
        self.setWindowTitle("إضافة مورد جديد" if not vendor_data else "تعديل بيانات المورد")
        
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
        dialog = ManageBankAccountsDialog(self, self.currencies_lookup)
        dialog.set_data(self.edited_vendor_bank_accounts)
        if dialog.exec() == QDialog.DialogCode.Accepted: self.edited_vendor_bank_accounts = dialog.get_data()

    def get_customer_data(self):
        data = super().get_customer_data()
        if data:
            data['ap_account_id'] = data.pop('ar_account_id')
            data['vendor_category_id'] = data.pop('customer_category_id')
            data['bank_accounts'] = self.edited_vendor_bank_accounts
        return data


# =================================================================
# Main Widget Class
# =================================================================
class CustomerSupplierWidget(QWidget):
    PERMISSION_CUSTOMER_VIEW = "customers.view"
    PERMISSION_CUSTOMER_MANAGE = "customers.manage"
    PERMISSION_VENDOR_VIEW = "vendors.view"
    PERMISSION_VENDOR_MANAGE = "vendors.manage"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("إدارة العملاء والموردين")
        self.setMinimumSize(800, 600)

        self.cs_manager = CustomerSupplierManager()
        self.customer_category_manager = CustomerCategoryManager()
        self.vendor_category_manager = VendorCategoryManager()
        self.payment_term_manager = PaymentTermManager()
        self.currency_manager = CurrencyManager()
        
        self.ar_accounts_list = []
        self.ap_accounts_list = []
        self.currencies_lookup = []
        self.customer_categories = []
        self.vendor_categories = []
        self.payment_terms_lookup = []
        
        self.current_view = "customers"
        self._init_ui()
        self._load_initial_lookups()
        self._switch_view("customers")

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        view_switch_panel = QWidget()
        view_switch_layout = QHBoxLayout(view_switch_panel)
        view_switch_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.show_customers_button = QPushButton("العملاء"); self.show_customers_button.setCheckable(True)
        self.show_vendors_button = QPushButton("الموردين"); self.show_vendors_button.setCheckable(True)
        self.button_group = QButtonGroup(self); self.button_group.setExclusive(True)
        self.button_group.addButton(self.show_customers_button); self.button_group.addButton(self.show_vendors_button)
        view_switch_layout.addWidget(self.show_customers_button); view_switch_layout.addWidget(self.show_vendors_button)
        view_switch_layout.addStretch()
        main_layout.addWidget(view_switch_panel)
        
        actions_layout = QHBoxLayout()
        self.add_button = QPushButton("إضافة"); self.edit_button = QPushButton("تعديل"); self.delete_button = QPushButton("حذف")
        self.refresh_button = QPushButton("تحديث")
        actions_layout.addWidget(self.add_button); actions_layout.addWidget(self.edit_button); actions_layout.addWidget(self.delete_button)
        actions_layout.addStretch(); actions_layout.addWidget(self.refresh_button)
        main_layout.addLayout(actions_layout)

        self.data_display_stack = QStackedWidget()
        main_layout.addWidget(self.data_display_stack)

        customer_widget = QWidget()
        customer_layout = QVBoxLayout(customer_widget); customer_layout.setContentsMargins(0,0,0,0)
        self.customers_table = QTableWidget(); self._configure_customers_table()
        customer_layout.addWidget(self.customers_table)
        self.data_display_stack.addWidget(customer_widget)

        vendor_widget = QWidget()
        vendor_layout = QVBoxLayout(vendor_widget); vendor_layout.setContentsMargins(0,0,0,0)
        self.vendors_table = QTableWidget(); self._configure_vendors_table()
        vendor_layout.addWidget(self.vendors_table)
        self.data_display_stack.addWidget(vendor_widget)

        self.show_customers_button.clicked.connect(lambda: self._switch_view("customers"))
        self.show_vendors_button.clicked.connect(lambda: self._switch_view("vendors"))
        self.add_button.clicked.connect(self._add_item)
        self.edit_button.clicked.connect(self._edit_item)
        self.delete_button.clicked.connect(self._delete_item)
        self.refresh_button.clicked.connect(self._load_current_data)
        
    def _configure_customers_table(self):
        self.customers_table.setColumnCount(7)
        self.customers_table.setHorizontalHeaderLabels(["ID", "الكود", "الاسم / الشركة", "الفئة", "الهاتف", "البريد", "نشط؟"])
        self.customers_table.setColumnHidden(0, True)
        self.customers_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.customers_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        # ربط حدث النقر المزدوج بفتح نافذة عرض التفاصيل
        self.customers_table.doubleClicked.connect(self._show_item_details)

        # تحسين طريقة عرض الأعمدة
        header = self.customers_table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents) # الكود
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch) # الاسم / الشركة
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # الفئة
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # الهاتف
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch) # البريد
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents) # نشط؟

    def _configure_vendors_table(self):
        self.vendors_table.setColumnCount(7)
        self.vendors_table.setHorizontalHeaderLabels(["ID", "الكود", "الاسم / الشركة", "الفئة", "الهاتف", "البريد", "نشط؟"])
        self.vendors_table.setColumnHidden(0, True)
        self.vendors_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.vendors_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        # ربط حدث النقر المزدوج بفتح نافذة عرض التفاصيل
        self.vendors_table.doubleClicked.connect(self._show_item_details)

        # تحسين طريقة عرض الأعمدة
        header = self.vendors_table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents) # الكود
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch) # الاسم / الشركة
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # الفئة
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # الهاتف
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch) # البريد
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents) # نشط؟
        
    # في الكلاس CustomerSupplierWidget

    def _load_initial_lookups(self):
        try:
            self.customer_categories = self.customer_category_manager.get_all_customer_categories() or []
            self.vendor_categories = self.vendor_category_manager.get_all_vendor_categories() or []
            self.payment_terms_lookup = self.payment_term_manager.get_all_payment_terms() or []
            self.currencies_lookup = self.currency_manager.get_all_currencies() or []
            
            # Updated to use parent account codes
            ar_rows = self.cs_manager.get_ar_ap_accounts('112000')
            # تحويل كل صف sqlite3.Row إلى قاموس dict
            self.ar_accounts_list = [dict(row) for row in ar_rows] if ar_rows else []

            ap_rows = self.cs_manager.get_ar_ap_accounts('211000')
            self.ap_accounts_list = [dict(row) for row in ap_rows] if ap_rows else []
            
            # --- أضف هذا السطر للتحقق ---
            print(f"تم العثور على عدد {len(self.ar_accounts_list)} من حسابات العملاء.")
            print(f"تم العثور على عدد {len(self.ap_accounts_list)} من حسابات الموردين.")
            # ---------------------------

        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل البيانات المساعدة: {e}")
            
    def _switch_view(self, view):
        self.current_view = view
        if view == "customers": self.data_display_stack.setCurrentIndex(0); self.show_customers_button.setChecked(True)
        else: self.data_display_stack.setCurrentIndex(1); self.show_vendors_button.setChecked(True)
        self._load_current_data()
        
    def _load_current_data(self):
        if self.current_view == "customers": self._load_customers_data()
        else: self._load_vendors_data()

    def _load_customers_data(self):
        self.customers_table.setRowCount(0); data = self.cs_manager.get_all_customers_summary()
        if data:
            for row, record in enumerate(data):
                self.customers_table.insertRow(row)
                self.customers_table.setItem(row, 0, QTableWidgetItem(str(record['id'])))
                self.customers_table.setItem(row, 1, QTableWidgetItem(record['customer_code']))
                self.customers_table.setItem(row, 2, QTableWidgetItem(record['full_name_company']))
                self.customers_table.setItem(row, 3, QTableWidgetItem(record['category_name']))
                self.customers_table.setItem(row, 4, QTableWidgetItem(record['primary_phone']))
                self.customers_table.setItem(row, 5, QTableWidgetItem(record['email']))
                self.customers_table.setItem(row, 6, QTableWidgetItem("نعم" if record['is_active'] else "لا"))
        self.customers_table.resizeColumnsToContents()
    
    def _load_vendors_data(self):
        self.vendors_table.setRowCount(0); data = self.cs_manager.get_all_vendors_summary()
        if data:
            for row, record in enumerate(data):
                self.vendors_table.insertRow(row)
                self.vendors_table.setItem(row, 0, QTableWidgetItem(str(record['id'])))
                self.vendors_table.setItem(row, 1, QTableWidgetItem(record['vendor_code']))
                self.vendors_table.setItem(row, 2, QTableWidgetItem(record['full_name_company']))
                self.vendors_table.setItem(row, 3, QTableWidgetItem(record['category_name']))
                self.vendors_table.setItem(row, 4, QTableWidgetItem(record['primary_phone']))
                self.vendors_table.setItem(row, 5, QTableWidgetItem(record['email']))
                self.vendors_table.setItem(row, 6, QTableWidgetItem("نعم" if record['is_active'] else "لا"))
        self.vendors_table.resizeColumnsToContents()

    def _add_item(self):
        if self.current_view == "customers": self._add_customer_dialog()
        else: self._add_vendor_dialog()
    def _edit_item(self):
        if self.current_view == "customers": self._edit_customer_dialog()
        else: self._edit_vendor_dialog()
    def _delete_item(self):
        if self.current_view == "customers": self.delete_selected_customer()
        else: self.delete_selected_vendor()

    def _add_customer_dialog(self):
        dialog = CustomerDialog(self, categories=self.customer_categories, payment_terms=self.payment_terms_lookup, currencies_lookup=self.currencies_lookup, ar_accounts=self.ar_accounts_list)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_customer_data();
            if data:
                customer_id, msg = self.cs_manager.add_customer(data)
                if customer_id: QMessageBox.information(self, "نجاح", msg); self._load_customers_data()
                else: QMessageBox.critical(self, "فشل", msg or "فشلت عملية الإضافة.")

    def _edit_customer_dialog(self):
        selected_rows = self.customers_table.selectionModel().selectedRows();
        if not selected_rows: return
        customer_id = int(self.customers_table.item(selected_rows[0].row(), 0).text())
        customer_data = self.cs_manager.get_customer_by_id(customer_id)
        if not customer_data: QMessageBox.critical(self, "خطأ", "لم يتم العثور على بيانات العميل."); return
        dialog = CustomerDialog(self, customer_data=customer_data, categories=self.customer_categories, payment_terms=self.payment_terms_lookup, currencies_lookup=self.currencies_lookup, ar_accounts=self.ar_accounts_list)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated_data = dialog.get_customer_data()
            if updated_data:
                success, msg = self.cs_manager.update_customer(customer_id, updated_data)
                if success: QMessageBox.information(self, "نجاح", msg); self._load_customers_data()
                else: QMessageBox.critical(self, "فشل", msg or "فشلت عملية التحديث.")

    def _add_vendor_dialog(self):
        dialog = VendorDialog(self, categories=self.vendor_categories, payment_terms=self.payment_terms_lookup, currencies_lookup=self.currencies_lookup, ap_accounts=self.ap_accounts_list)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_customer_data()
            if data:
                vendor_id, msg = self.cs_manager.add_vendor(data)
                if vendor_id: QMessageBox.information(self, "نجاح", msg); self._load_vendors_data()
                else: QMessageBox.critical(self, "فشل", msg or "فشلت عملية الإضافة.")

    def _edit_vendor_dialog(self):
        selected_rows = self.vendors_table.selectionModel().selectedRows()
        if not selected_rows: return
        vendor_id = int(self.vendors_table.item(selected_rows[0].row(), 0).text())
        vendor_data, currencies, bank_accounts = self.cs_manager.get_vendor_details(vendor_id)
        if not vendor_data: QMessageBox.critical(self, "خطأ", "لم يتم العثور على بيانات المورد."); return
        vendor_data["currencies"] = currencies; vendor_data["bank_accounts"] = bank_accounts
        dialog = VendorDialog(self, vendor_data=vendor_data, categories=self.vendor_categories, payment_terms=self.payment_terms_lookup, currencies_lookup=self.currencies_lookup, ap_accounts=self.ap_accounts_list)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated_data = dialog.get_customer_data()
            if updated_data:
                success, msg = self.cs_manager.update_vendor(vendor_id, updated_data)
                if success: QMessageBox.information(self, "نجاح", msg); self._load_vendors_data()
                else: QMessageBox.critical(self, "فشل", msg or "فشلت عملية التحديث.")

    def delete_selected_customer(self):
        selected_rows = self.customers_table.selectionModel().selectedRows();
        if not selected_rows: return
        customer_id = int(self.customers_table.item(selected_rows[0].row(), 0).text()); customer_name = self.customers_table.item(selected_rows[0].row(), 2).text()
        reply = QMessageBox.question(self, "تأكيد الحذف", f"هل أنت متأكد من حذف العميل '{customer_name}'؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            success, message = self.cs_manager.delete_customer(customer_id)
            if success: QMessageBox.information(self, "نجاح", message); self._load_customers_data()
            else: QMessageBox.warning(self, "فشل الحذف", message)

    def delete_selected_vendor(self):
        selected_rows = self.vendors_table.selectionModel().selectedRows();
        if not selected_rows: return
        vendor_id = int(self.vendors_table.item(selected_rows[0].row(), 0).text()); vendor_name = self.vendors_table.item(selected_rows[0].row(), 2).text()
        reply = QMessageBox.question(self, "تأكيد الحذف", f"هل أنت متأكد من حذف المورد '{vendor_name}'؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            success, message = self.cs_manager.delete_vendor(vendor_id)
            if success: QMessageBox.information(self, "نجاح", message); self._load_vendors_data()
            else: QMessageBox.warning(self, "فشل الحذف", message)

    def _show_item_details(self):
        table = self.customers_table if self.current_view == "customers" else self.vendors_table
        selected_rows = table.selectionModel().selectedRows()
        if not selected_rows:
            return

        item_id = int(table.item(selected_rows[0].row(), 0).text())
        
        details_data = None
        window_title = ""

        try:
            if self.current_view == "customers":
                window_title = "تفاصيل العميل"
                details_data = self.cs_manager.get_customer_by_id(item_id)
            else:
                window_title = "تفاصيل المورد"
                # get_vendor_details returns a tuple
                vendor_info, currencies, bank_accounts = self.cs_manager.get_vendor_details(vendor_id=item_id)
                if vendor_info:
                    details_data = vendor_info
                    details_data["currencies"] = currencies
                    details_data["bank_accounts"] = bank_accounts

            if details_data:
                dialog = DetailsDisplayDialog(window_title, details_data, self)
                dialog.exec()
            else:
                QMessageBox.critical(self, "خطأ", f"فشل في جلب تفاصيل {window_title}.")

        except Exception as e:
            QMessageBox.critical(self, "خطأ في العرض", f"حدث خطأ أثناء محاولة عرض التفاصيل: {e}")
