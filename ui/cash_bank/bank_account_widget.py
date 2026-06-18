# ui/cash_bank/bank_account_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QCheckBox,
    QGroupBox, QHeaderView, QAbstractItemView, QApplication, QDateEdit, QTextEdit, QDoubleSpinBox, QAbstractSpinBox,
    QScrollArea, QMenu, QGridLayout, QDialog, QDialogButtonBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QDate, QSize
from PyQt6.QtGui import QIcon, QFont, QColor, QDoubleValidator

from modules.cash_bank.cash_bank_manager import CashBankManager
from core.session_manager import SessionManager
from core.auth_manager import AuthManager
from core.accounting_data import AccountingData
from .bank_account_transactions_widget import BankAccountTransactionsWidget

# --- تعريفات ثابتة وموحدة للأنواع ---
COA_TYPE_NAME_BANK_OPERATIONAL = "Bank Operational Account"
COA_TYPE_NAME_CASH_OPERATIONAL = "Cash Operational Account" # <<< تم التعديل هنا ليتطابق مع المدير وقاعدة البيانات

class BankAccountDialog(QDialog):
    account_saved_signal = pyqtSignal()

    def __init__(self, auth_manager: AuthManager, account_data_dict=None, account_mode='bank', parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.user_id = SessionManager.get_current_user_id()
        self.cash_bank_manager = CashBankManager()
        self.accounting_data_manager = AccountingData()
        
        self.account_id = None
        self.account_data = account_data_dict
        self.account_mode = account_mode

        title = "إضافة/تعديل حساب "
        title += "بنكي" if self.account_mode == 'bank' else "نقدي"
        self.setWindowTitle(title)
        self.setMinimumWidth(500)
        self.init_ui()

        if self.account_data:
            self.account_id = self.account_data['id']
            self.populate_dialog_data()
        
        self.load_linkable_chart_of_accounts()

        if self.account_id and self.account_data:
            coa_id = self.account_data['chart_of_account_id']
            if coa_id:
                self.select_coa_in_combo(coa_id)

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.account_name_edit = QLineEdit()
        self.bank_name_edit = QLineEdit()
        self.account_number_edit = QLineEdit()
        self.iban_edit = QLineEdit()
        
        self.currency_combo = QComboBox()
        self.load_currencies()

        self.opening_balance_edit = QLineEdit("0.0")
        self.opening_balance_edit.setValidator(QDoubleValidator(0, 999999999.99, 2))
        
        self.opening_balance_date_edit = QDateEdit(QDate.currentDate())
        self.opening_balance_date_edit.setCalendarPopup(True)
        self.opening_balance_date_edit.setDisplayFormat("yyyy-MM-dd")

        self.coa_combo = QComboBox()
        self.notes_edit = QTextEdit()
        self.active_checkbox = QCheckBox("فعال")
        self.active_checkbox.setChecked(True)

        form_layout.addRow("اسم الحساب:", self.account_name_edit)
        
        self.bank_name_label = QLabel("اسم البنك:")
        form_layout.addRow(self.bank_name_label, self.bank_name_edit)
        self.account_number_label = QLabel("رقم الحساب:")
        form_layout.addRow(self.account_number_label, self.account_number_edit)
        self.iban_label = QLabel("IBAN:")
        form_layout.addRow(self.iban_label, self.iban_edit)

        if self.account_mode == 'cash':
            self.bank_name_edit.hide()
            self.account_number_edit.hide()
            self.iban_edit.hide()
            self.bank_name_label.hide()
            self.account_number_label.hide()
            self.iban_label.hide()

        form_layout.addRow("العملة:", self.currency_combo)
        form_layout.addRow("الرصيد الافتتاحي:", self.opening_balance_edit)
        form_layout.addRow("تاريخ الرصيد الافتتاحي:", self.opening_balance_date_edit)
        form_layout.addRow("ربط بحساب (دليل الحسابات):", self.coa_combo)
        form_layout.addRow("ملاحظات:", self.notes_edit)
        form_layout.addRow("", self.active_checkbox)
        
        main_layout.addLayout(form_layout)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.accepted.connect(self.save_account_wrapper)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)

    def load_currencies(self):
        self.currency_combo.clear()
        try:
            currency_rows = self.cash_bank_manager.get_currencies()
            if not currency_rows:
                QMessageBox.warning(self, "تحذير", "لم يتم العثور على عملات نشطة.")
            else:
                for row in currency_rows:
                    self.currency_combo.addItem(f"{row['currency_name']} ({row['currency_code']})", row['id'])
        except Exception as e:
            QMessageBox.critical(self, "خطأ في تحميل العملات", f"حدث خطأ: {e}")

    # استبدل هذه الدالة بالكامل في الكلاس BankAccountDialog
    def populate_dialog_data(self):
        if not self.account_data: return
        self.account_name_edit.setText(self.account_data['account_name'])
        self.bank_name_edit.setText(self.account_data['bank_name'] or '') # استخدام or '' لتجنب None
        self.account_number_edit.setText(self.account_data['account_number'] or '')
        self.iban_edit.setText(self.account_data['iban'] or '')
        
        currency_id = self.account_data['currency_id']
        if currency_id is not None:
            index = self.currency_combo.findData(currency_id)
            if index != -1: self.currency_combo.setCurrentIndex(index)

        self.opening_balance_edit.setText(str(self.account_data['opening_balance']))
        
        ob_date_str = self.account_data['opening_balance_date']
        if ob_date_str:
            self.opening_balance_date_edit.setDate(QDate.fromString(ob_date_str, "yyyy-MM-dd"))
        
        self.notes_edit.setPlainText(self.account_data['notes'] or '')
        self.active_checkbox.setChecked(self.account_data['is_active'])

        # --- <<< بداية التصحيح: تعطيل حقول الرصيد الافتتاحي في وضع التعديل >>> ---
        self.opening_balance_edit.setEnabled(False)
        self.opening_balance_date_edit.setEnabled(False)
        self.opening_balance_edit.setToolTip("لا يمكن تعديل الرصيد الافتتاحي بعد إنشاء الحساب.")
        self.opening_balance_date_edit.setToolTip("لا يمكن تعديل الرصيد الافتتاحي بعد إنشاء الحساب.")
        # --- <<< نهاية التصحيح >>> ---

    def select_coa_in_combo(self, coa_id_to_select):
        if coa_id_to_select is None: return
        index = self.coa_combo.findData(coa_id_to_select)
        if index != -1:
            self.coa_combo.setCurrentIndex(index)
        else:
            print(f"Warning: COA ID {coa_id_to_select} not found in combo.")

    def load_linkable_chart_of_accounts(self):
        self.coa_combo.clear()
        self.coa_combo.addItem("اختر حساب الربط...", None)

        if self.account_mode == 'bank':
            target_coa_type_name = COA_TYPE_NAME_BANK_OPERATIONAL
        elif self.account_mode == 'cash':
            target_coa_type_name = COA_TYPE_NAME_CASH_OPERATIONAL
        else:
            QMessageBox.critical(self, "خطأ برمجي", f"نوع حساب غير معروف: {self.account_mode}")
            return
        
        try:
            op_type_id = self.accounting_data_manager._find_account_type_id(target_coa_type_name)
            if not op_type_id:
                QMessageBox.warning(self, "خطأ في الإعداد", f"لم يتم العثور على نوع الحساب المطلوب: {target_coa_type_name}")
                return

            possible_link_accounts = self.accounting_data_manager.get_linkable_operational_accounts(op_type_id)
            if not possible_link_accounts: return

            for acc_detail in possible_link_accounts:
                coa_id = acc_detail['id']
                if coa_id is None: continue
                
                linked_bank_id = self.cash_bank_manager.get_bank_account_id_by_coa_id(coa_id)
                is_linked_elsewhere = linked_bank_id is not None and (self.account_id is None or linked_bank_id != self.account_id)

                if not is_linked_elsewhere:
                    self.coa_combo.addItem(f"{acc_detail['account_code']} - {acc_detail['account_name']}", coa_id)

        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل حسابات دليل الحسابات للربط: {e}")

    # استبدل هذه الدالة بالكامل في الكلاس BankAccountDialog
    def save_account_wrapper(self):
        account_name = self.account_name_edit.text().strip()
        bank_name = self.bank_name_edit.text().strip() if self.account_mode == 'bank' else None
        account_number = self.account_number_edit.text().strip() if self.account_mode == 'bank' else None
        iban = self.iban_edit.text().strip() if self.account_mode == 'bank' else None
        currency_id = self.currency_combo.currentData()
        opening_balance_str = self.opening_balance_edit.text().strip()

        if not account_name or currency_id is None:
            QMessageBox.warning(self, "خطأ في الإدخال", "يرجى ملء اسم الحساب واختيار العملة.")
            return

        try:
            opening_balance = float(opening_balance_str) if opening_balance_str else 0.0
        except ValueError:
            QMessageBox.warning(self, "خطأ في الإدخال", "الرصيد الافتتاحي يجب أن يكون رقمًا.")
            return

        opening_balance_date_str = self.opening_balance_date_edit.date().toString("yyyy-MM-dd")
        
        chart_of_account_id = self.coa_combo.currentData()
        if chart_of_account_id is None:
            QMessageBox.warning(self, "خطأ في الإدخال", "يجب ربط الحساب بحساب من دليل الحسابات.")
            return

        # --- <<< بداية التصحيح: فصل منطق الإضافة عن التعديل >>> ---
        if self.account_id:  # وضع التعديل
            # في وضع التعديل، لا نرسل الرصيد الافتتاحي أو تاريخه
            self.perform_save_account(
                is_edit=True,
                account_name=account_name, bank_name=bank_name, account_number=account_number, iban=iban,
                currency_id=currency_id,
                chart_of_account_id=chart_of_account_id, notes=self.notes_edit.toPlainText().strip(),
                is_active=self.active_checkbox.isChecked()
            )
        else:  # وضع الإضافة
            # في وضع الإضافة، نرسل كل شيء بما في ذلك الرصيد الافتتاحي
            if opening_balance != 0 and not opening_balance_date_str:
                QMessageBox.warning(self, "خطأ في الإدخال", "يرجى تحديد تاريخ الرصيد الافتتاحي.")
                return
                
            self.perform_save_account(
                is_edit=False,
                account_name=account_name, bank_name=bank_name, account_number=account_number, iban=iban,
                currency_id=currency_id, opening_balance=opening_balance, opening_balance_date=opening_balance_date_str,
                chart_of_account_id=chart_of_account_id, notes=self.notes_edit.toPlainText().strip(),
                is_active=self.active_checkbox.isChecked()
            )
        # --- <<< نهاية التصحيح >>> ---

        # استبدل هذه الدالة بالكامل في الكلاس BankAccountDialog
    def perform_save_account(self, is_edit, **data):
        try:
            if is_edit: # وضع التعديل
                success, message = self.cash_bank_manager.update_bank_account(account_id=self.account_id, **data)
                if success:
                    QMessageBox.information(self, "نجاح", "تم تحديث الحساب بنجاح.")
                    self.account_saved_signal.emit()
                    self.accept()
                else:
                    QMessageBox.critical(self, "خطأ", f"فشل تحديث الحساب: {message}")
            else: # وضع الإضافة
                new_account_id = self.cash_bank_manager.add_bank_account(user_id=self.user_id, **data)
                if new_account_id:
                    QMessageBox.information(self, "نجاح", "تمت إضافة الحساب بنجاح.")
                    self.account_saved_signal.emit()
                    self.accept()
                else:
                    error_message = self.cash_bank_manager.get_last_error()
                    QMessageBox.critical(self, "خطأ", f"فشل إضافة الحساب: {error_message}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع: {e}")
            
# استبدل الكلاس BankAccountWidget بالكامل بهذا الكود في bank_account_widget.py

class BankAccountWidget(QWidget):
    # --- تم حذف الإشارة القديمة request_open_transactions_tab من هنا ---
    
    PERMISSION_VIEW = "cashbank.accounts.view"
    PERMISSION_MANAGE = "cashbank.accounts.manage"

    def __init__(self, parent=None, auth_manager=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.user_id = SessionManager.get_current_user_id()
        self.is_usable = self.user_id is not None

        if not self.is_usable:
            QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
            return
        
        if not self.auth_manager or not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW):
            QMessageBox.warning(self, "صلاحيات", "لا تملك الصلاحية لعرض حسابات النقد والبنوك.")
            self.is_usable = False

        self.cash_bank_manager = CashBankManager()
        self.selected_account_id = None
        self.selected_account_name = None
        self.selected_account_type_name = None

        self._init_ui()
        if self.is_usable:
            self._load_accounts()
            self._apply_permissions()
        else:
            self.setEnabled(False)

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        
        buttons_layout = QHBoxLayout()
        self.add_bank_button = QPushButton("إضافة حساب بنكي")
        self.add_bank_button.clicked.connect(self._add_bank_account)
        buttons_layout.addWidget(self.add_bank_button)

        self.add_cash_button = QPushButton("إضافة حساب نقدي")
        self.add_cash_button.clicked.connect(self._add_cash_account)
        buttons_layout.addWidget(self.add_cash_button)

        self.edit_button = QPushButton("تعديل حساب")
        self.edit_button.clicked.connect(self._edit_account)
        buttons_layout.addWidget(self.edit_button)

        self.delete_button = QPushButton("حذف حساب")
        self.delete_button.clicked.connect(self._delete_account)
        buttons_layout.addWidget(self.delete_button)

        self.view_transactions_button = QPushButton("عرض الحركات")
        self.view_transactions_button.clicked.connect(self._view_transactions)
        buttons_layout.addWidget(self.view_transactions_button)
        buttons_layout.addStretch()
        main_layout.addLayout(buttons_layout)

        self.accounts_table = QTableWidget()
        self.accounts_table.setColumnCount(8)
        self.accounts_table.setHorizontalHeaderLabels([
            "الرمز", "الاسم", "النوع", "العملة", "الرصيد الافتتاحي", "اسم البنك", "رقم الحساب", "نشط"
        ])
        self.accounts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.accounts_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.accounts_table.itemSelectionChanged.connect(self._on_selection_changed)
        self.accounts_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        
        # --- <<< بداية التصحيح: تغيير سلوك النقر المزدوج >>> ---
        # الآن النقر المزدوج سيفتح شاشة الحركات أيضاً
        self.accounts_table.doubleClicked.connect(self._view_transactions)
        # --- <<< نهاية التصحيح >>> ---

        main_layout.addWidget(self.accounts_table)
        self.setLayout(main_layout)

    def _on_selection_changed(self):
        selected_rows = self.accounts_table.selectionModel().selectedRows()
        if selected_rows:
            row_index = selected_rows[0].row()
            id_item = self.accounts_table.item(row_index, 0)
            name_item = self.accounts_table.item(row_index, 1)
            type_item = self.accounts_table.item(row_index, 2)
            
            if id_item and name_item and type_item:
                # التأكد من أن id_item.data ليس None
                self.selected_account_id = id_item.data(Qt.ItemDataRole.UserRole)
                self.selected_account_name = name_item.text()
                self.selected_account_type_name = type_item.text() 
            else:
                self.selected_account_id = None
                self.selected_account_name = None
                self.selected_account_type_name = None
        else:
            self.selected_account_id = None
            self.selected_account_name = None
            self.selected_account_type_name = None
            
        self._update_button_states()

    def _update_button_states(self):
        has_selection = self.selected_account_id is not None
        can_manage = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE)
        can_view = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW)

        self.edit_button.setEnabled(has_selection and can_manage)
        self.delete_button.setEnabled(has_selection and can_manage)
        self.view_transactions_button.setEnabled(has_selection and can_view)

    def _load_accounts(self):
        self.accounts_table.setRowCount(0)
        try:
            accounts = self.cash_bank_manager.get_all_cash_bank_accounts()
            if accounts:
                self.accounts_table.setRowCount(len(accounts))
                for row_idx, account in enumerate(accounts):
                    # استخدام الوصول المباشر للحقول [] بدلاً من .get()
                    code_item = QTableWidgetItem(account['account_code'])
                    name_item = QTableWidgetItem(account['account_name'])
                    type_item = QTableWidgetItem(account['account_type_name'])
                    currency_item = QTableWidgetItem(account['currency_name'])
                    balance_item = QTableWidgetItem(f"{account['initial_balance'] or 0.0:,.2f}")
                    bank_name_item = QTableWidgetItem(account['bank_name'] or '')
                    acc_num_item = QTableWidgetItem(account['bank_account_number'] or '')
                    active_item = QTableWidgetItem("نعم" if account['is_active'] else "لا")
                    
                    self.accounts_table.setItem(row_idx, 0, code_item)
                    self.accounts_table.setItem(row_idx, 1, name_item)
                    self.accounts_table.setItem(row_idx, 2, type_item)
                    self.accounts_table.setItem(row_idx, 3, currency_item)
                    self.accounts_table.setItem(row_idx, 4, balance_item)
                    self.accounts_table.setItem(row_idx, 5, bank_name_item)
                    self.accounts_table.setItem(row_idx, 6, acc_num_item)
                    self.accounts_table.setItem(row_idx, 7, active_item)
                    
                    code_item.setData(Qt.ItemDataRole.UserRole, account['id'])
        except Exception as e:
             QMessageBox.critical(self, "خطأ", f"فشل في تحميل الحسابات: {e}")
        finally:
            self._on_selection_changed()

    # --- <<< بداية التصحيح: هذه هي الدالة الوحيدة التي يجب أن تفتح الواجهة >>> ---
    def _view_transactions(self):
        """
        هذه الدالة الآن هي المسؤولة عن فتح واجهة الحركات،
        سواء تم استدعاؤها من الزر أو من النقر المزدوج.
        """
        if not self.auth_manager.user_has_permission(self.user_id, BankAccountTransactionsWidget.PERMISSION_VIEW):
            QMessageBox.warning(self, "صلاحيات", "لا تملك الصلاحية لعرض الحركات.")
            return
            
        if not self.selected_account_id or not self.selected_account_name:
            QMessageBox.warning(self, "عرض الحركات", "الرجاء تحديد حساب أولاً.")
            return

        # الكود الصحيح لفتح الواجهة مباشرة
        # نقوم بإنشاء نافذة جديدة في كل مرة لضمان تحديث البيانات
        self.transactions_window = BankAccountTransactionsWidget(
            account_id=self.selected_account_id,
            auth_manager=self.auth_manager
        )
        self.transactions_window.setWindowTitle(f"حركات الحساب: {self.selected_account_name}")
        self.transactions_window.resize(700, 600)
        self.transactions_window.show()
    # --- <<< نهاية التصحيح >>> ---
    
    # الدوال الأخرى تبقى كما هي (عدا دالة الحذف، تم تصحيحها في ردود سابقة)
    def _add_bank_account(self):
        if not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحيات", "لا تملك الصلاحية لإضافة حسابات بنكية.")
            return
        dialog = BankAccountDialog(self.auth_manager, account_mode='bank', parent=self)
        dialog.account_saved_signal.connect(self._load_accounts)
        dialog.exec()

    def _add_cash_account(self):
        if not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحيات", "لا تملك الصلاحية لإضافة حسابات نقدية.")
            return
        dialog = BankAccountDialog(self.auth_manager, account_mode='cash', parent=self)
        dialog.account_saved_signal.connect(self._load_accounts)
        dialog.exec()

    def _edit_account(self):
        if not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحيات", "لا تملك الصلاحية لتعديل الحسابات.")
            return
        if not self.selected_account_id:
            QMessageBox.warning(self, "تعديل", "الرجاء تحديد حساب لتعديله.")
            return

        account_data = self.cash_bank_manager.get_cash_bank_account(self.selected_account_id)
        if account_data:
            # استخدام الوصول المباشر
            account_type_name_from_db = account_data['account_type_name']
            mode = 'bank' if account_type_name_from_db == COA_TYPE_NAME_BANK_OPERATIONAL else 'cash'
            
            dialog = BankAccountDialog(self.auth_manager, account_data_dict=account_data, account_mode=mode, parent=self)
            dialog.account_saved_signal.connect(self._load_accounts)
            dialog.exec()
        else:
            QMessageBox.critical(self, "خطأ", "لم يتم العثور على بيانات الحساب للتعديل.")

    def _delete_account(self):
        if not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحيات", "لا تملك الصلاحية لحذف الحسابات.")
            return
        if not self.selected_account_id:
            QMessageBox.warning(self, "حذف", "الرجاء تحديد حساب لحذفه.")
            return
        
        reply = QMessageBox.question(self, "تأكيد الحذف", "هل أنت متأكد من حذف الحساب المحدد؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            success, message = self.cash_bank_manager.delete_cash_bank_account(self.selected_account_id)
            if success:
                QMessageBox.information(self, "نجاح", message)
                self._load_accounts()
            else:
                QMessageBox.critical(self, "خطأ", message)
                    
    def _apply_permissions(self):
        can_manage = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE)
        self.add_bank_button.setEnabled(can_manage)
        self.add_cash_button.setEnabled(can_manage)
        self._update_button_states()
# Example usage for testing (if needed)
if __name__ == "__main__":
    import sys
    import os
    
    # Basic setup for running standalone
    current_file_dir = os.path.dirname(os.path.abspath(__file__))
    # Adjust path based on your project structure (e.g., go up two levels)
    project_root_dir = os.path.abspath(os.path.join(current_file_dir, '..', '..')) 
    if project_root_dir not in sys.path:
        sys.path.insert(0, project_root_dir)
        print(f"Added to sys.path: {project_root_dir}")

    # Ensure database exists or setup
    try:
        from core.database_setup_updated import DATABASE_NAME, setup_database
        if not os.path.exists(DATABASE_NAME):
            print(f"Database not found at {DATABASE_NAME}. Running setup...")
            setup_database()
        else:
            print(f"Database found at {DATABASE_NAME}.")
    except ImportError:
        print("Warning: Could not import database setup. Ensure DB exists.")
        DATABASE_NAME = 'accounting_system.db' # Default name
    except Exception as db_setup_e:
        print(f"Error during DB setup check: {db_setup_e}")
        DATABASE_NAME = 'accounting_system.db'

    app = QApplication(sys.argv)

    # Use a real or mock AuthManager
    auth_manager_instance = AuthManager() 

    # Simulate a logged-in user with permissions
    test_user_id = 1 
    # Make sure roles/permissions exist in your AuthManager setup
    # Example: Granting view and manage permissions directly for testing
    SessionManager.login(user_id=test_user_id, username="test_user", full_name="Test User", 
                         roles_details=[{"role_name": "Tester", "permissions": [BankAccountWidget.PERMISSION_VIEW, BankAccountWidget.PERMISSION_MANAGE]}])

    # Create and show the widget
    main_widget = BankAccountWidget(auth_manager=auth_manager_instance)
    main_widget.setWindowTitle("إدارة الحسابات النقدية والبنوك (اختبار)")
    main_widget.resize(800, 600)
    
    # --- Test Signal Connection --- 
    def handle_open_request(acc_id, acc_name):
        QMessageBox.information(main_widget, "طلب فتح الحركات", f"تم طلب فتح حركات الحساب:\nالمعرف: {acc_id}\nالاسم: {acc_name}")
    main_widget.request_open_transactions_tab.connect(handle_open_request)
    # --- End Test --- 
    
    main_widget.show()

    sys.exit(app.exec())

