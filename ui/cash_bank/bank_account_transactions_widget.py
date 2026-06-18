# ui/cash_bank/bank_account_transactions_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QCheckBox,
    QGroupBox, QHeaderView, QAbstractItemView, QApplication, QTabWidget, QDateEdit,
    QTextEdit, QSpinBox, QDoubleSpinBox, QDialog, QRadioButton, QButtonGroup, QSplitter,QAbstractSpinBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QDate
from PyQt6.QtGui import QIcon, QFont, QColor

from modules.cash_bank.cash_bank_manager import CashBankManager
from core.session_manager import SessionManager
from core.auth_manager import AuthManager # << استيراد AuthManager الحقيقي

class BankAccountTransactionsWidget(QWidget):
    """واجهة عرض حركات الحساب البنكي أو النقدي"""
    
    # الصلاحيات
    PERMISSION_VIEW = "cashbank.transactions.view" # صلاحية لعرض الحركات
    PERMISSION_MANAGE = "cashbank.transactions.manage" # صلاحية لإدارة (قد لا تكون مطلوبة هنا إذا كانت الحركات تنشأ من أماكن أخرى)
    
    def __init__(self, parent=None, account_id=None, auth_manager=None):
        super().__init__(parent)
        
        self.auth_manager = auth_manager
        if self.auth_manager is None:
            print("تحذير: لم يتم تمرير AuthManager إلى BankAccountTransactionsWidget. قد لا تعمل الصلاحيات بشكل صحيح.")
            class DummyAuthManager:
                def user_has_permission(self, user_id, permission_name): return True
            self.auth_manager = DummyAuthManager()

        self.user_id = SessionManager.get_current_user_id()
        self.is_usable = True # افتراضيًا

        if self.user_id is None:
            QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
            self.is_usable = False
            return
        
        self.cash_bank_manager = CashBankManager()
        self.current_account_id = account_id # الحساب الذي سيتم عرض معاملاته
        
        self.setWindowTitle("حركات الحساب")
        self.setMinimumSize(700, 500)
        
        self._setup_ui()
        self._apply_permissions()

        if self.is_usable:
            if self.current_account_id:
                self.load_account_details(self.current_account_id)
                self.load_transactions(self.current_account_id)
            else:
                # إذا لم يتم تمرير account_id، ربما نسمح باختياره أو نبلغ المستخدم
                QMessageBox.warning(self, "تحذير", "لم يتم تحديد حساب لعرض معاملاته. الرجاء تحديد حساب.")
                # يمكن هنا إضافة ComboBox للسماح باختيار الحساب
                self.setEnabled(False) # تعطيل الواجهة إذا لم يكن هناك حساب محدد

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)

        # Account Info Group
        account_info_group = QGroupBox("تفاصيل الحساب")
        account_info_layout = QFormLayout()
        account_info_group.setLayout(account_info_layout)

        self.account_name_label = QLabel("الاسم:")
        self.account_name_value = QLabel("غير محدد")
        account_info_layout.addRow(self.account_name_label, self.account_name_value)

        self.account_number_label = QLabel("الرقم:")
        self.account_number_value = QLabel("غير محدد")
        account_info_layout.addRow(self.account_number_label, self.account_number_value)

        self.current_balance_label = QLabel("الرصيد الحالي:")
        self.current_balance_value = QLabel("0.00")
        self.current_balance_value.setStyleSheet("font-weight: bold; color: blue;") # تلوين مميز
        account_info_layout.addRow(self.current_balance_label, self.current_balance_value)

        main_layout.addWidget(account_info_group)

        # Filters Group
        filters_group = QGroupBox("تصفية الحركات")
        filters_layout = QHBoxLayout()
        filters_group.setLayout(filters_layout)

        form_filter_layout = QFormLayout() # استخدام QFormLayout داخل QHBoxLayout
        
        self.from_date_edit = QDateEdit(QDate.currentDate().addYears(-1))
        self.from_date_edit.setCalendarPopup(True)
        self.from_date_edit.setDisplayFormat("yyyy-MM-dd")
        form_filter_layout.addRow("من تاريخ:", self.from_date_edit)

        self.to_date_edit = QDateEdit(QDate.currentDate())
        self.to_date_edit.setCalendarPopup(True)
        self.to_date_edit.setDisplayFormat("yyyy-MM-dd")
        form_filter_layout.addRow("إلى تاريخ:", self.to_date_edit)

        # Combo box for transaction type (optional, if manager supports it)
        self.transaction_type_combo = QComboBox()
        self.transaction_type_combo.addItem("الكل", "")
        self.transaction_type_combo.addItem("إيداع", "deposit")
        self.transaction_type_combo.addItem("سحب", "withdrawal")
        self.transaction_type_combo.addItem("تحويل داخلي", "internal_transfer")
        self.transaction_type_combo.addItem("تحويل خارجي", "external_transfer")
        self.transaction_type_combo.addItem("تسوية", "reconciliation")
        self.transaction_type_combo.addItem("إقفال وردية", "cashier_shift_close")
        form_filter_layout.addRow("نوع الحركة:", self.transaction_type_combo)

        filters_layout.addLayout(form_filter_layout) # إضافة QFormLayout إلى QHBoxLayout

        # Adding amount filters
        amount_filter_layout = QFormLayout()
        self.min_amount_input = QDoubleSpinBox()
        self.min_amount_input.setSingleStep(0.01)
        self.min_amount_input.setRange(0.00, 999999999.99)
        self.min_amount_input.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        amount_filter_layout.addRow("الحد الأدنى للمبلغ:", self.min_amount_input)

        self.max_amount_input = QDoubleSpinBox()
        self.max_amount_input.setSingleStep(0.01)
        self.max_amount_input.setRange(0.00, 999999999.99)
        self.max_amount_input.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.max_amount_input.setValue(999999999.99) # Default to max value
        amount_filter_layout.addRow("الحد الأقصى للمبلغ:", self.max_amount_input)
        
        filters_layout.addLayout(amount_filter_layout)

        # Search/Filter button
        filter_button_layout = QVBoxLayout()
        self.apply_filter_button = QPushButton("تطبيق الفلتر")
        self.apply_filter_button.setIcon(QIcon(":/icons/search.png")) # أيقونة البحث
        self.apply_filter_button.clicked.connect(lambda: self.load_transactions(self.current_account_id))
        filter_button_layout.addWidget(self.apply_filter_button)
        filters_layout.addLayout(filter_button_layout)


        main_layout.addWidget(filters_group)

        # Transactions Table
        transactions_group = QGroupBox("سجل الحركات")
        transactions_layout = QVBoxLayout()
        transactions_group.setLayout(transactions_layout)

        self.transactions_table = QTableWidget()
        self.transactions_table.setColumnCount(8) # Date, Description, Type, Debit, Credit, Balance, Reference, User
        self.transactions_table.setHorizontalHeaderLabels([
            "التاريخ", "الوصف", "النوع", "مدين", "دائن", "الرصيد", "المرجع", "المستخدم"
        ])
        self.transactions_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents) # Date
        self.transactions_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch) # Description
        self.transactions_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents) # Type
        self.transactions_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # Debit
        self.transactions_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # Credit
        self.transactions_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents) # Balance
        self.transactions_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents) # Reference
        self.transactions_table.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents) # User
        
        self.transactions_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.transactions_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        transactions_layout.addWidget(self.transactions_table)
        main_layout.addWidget(transactions_group)

        self.setLayout(main_layout)

    def _apply_permissions(self):
        """تطبيق الصلاحيات على الواجهة."""
        if not self.is_usable:
            self.setEnabled(False)
            return

        can_view = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW)
        can_manage = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE) # يمكن استخدامه لتمكين/تعطيل زر الإضافة/التعديل إذا كانت هذه الواجهة تدعمها

        self.setEnabled(can_view)
        # إذا كان لديه صلاحية العرض فقط، قد لا يمكنه التعديل على الفلاتر
        self.from_date_edit.setEnabled(can_view)
        self.to_date_edit.setEnabled(can_view)
        self.transaction_type_combo.setEnabled(can_view)
        self.min_amount_input.setEnabled(can_view)
        self.max_amount_input.setEnabled(can_view)
        self.apply_filter_button.setEnabled(can_view)
        self.transactions_table.setEnabled(can_view)

        if not can_view:
            QMessageBox.warning(self, "صلاحيات", "ليس لديك صلاحية لعرض حركات الحسابات البنكية/النقدية.")
            self.setEnabled(False)

    # استبدل هذه الدالة بالكامل في الكلاس BankAccountTransactionsWidget

    def load_account_details(self, account_id):
        """
        جلب وعرض تفاصيل الحساب المحدد.
        CORRECTED: Calls get_cash_bank_account to get all details including currency symbol.
        """
        if not account_id: return
        
        # --- <<< بداية التصحيح >>> ---
        # استدعاء الدالة الصحيحة التي تجلب كل البيانات المطلوبة
        account_details = self.cash_bank_manager.get_cash_bank_account(account_id)
        # --- <<< نهاية التصحيح >>> ---
        
        if account_details:
            self.account_name_value.setText(account_details['account_name'])
            self.account_number_value.setText(account_details['account_code'])
            
            current_balance = self.cash_bank_manager.get_account_balance(account_id)
            
            # --- <<< بداية التصحيح >>> ---
            # استخدام حقل currency_symbol الصحيح من نتيجة الاستعلام
            currency_symbol = account_details['currency_symbol'] or ''
            self.current_balance_value.setText(f"{current_balance:,.2f} {currency_symbol}")
            # --- <<< نهاية التصحيح >>> ---

            if current_balance < 0:
                self.current_balance_value.setStyleSheet("font-weight: bold; color: red;")
            else:
                self.current_balance_value.setStyleSheet("font-weight: bold; color: green;")
        else:
            self.account_name_value.setText("غير متوفر")
            self.account_number_value.setText("غير متوفر")
            self.current_balance_value.setText("غير متوفر")
            QMessageBox.critical(self, "خطأ", "فشل في جلب تفاصيل الحساب.")
            
    def load_transactions(self, account_id):
        """تحميل وعرض حركات حساب بنكي أو نقدي في الجدول."""
        if not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW):
            self.transactions_table.setRowCount(0)
            return

        self.transactions_table.setRowCount(0) # مسح الصفوف القديمة

        if not account_id:
            QMessageBox.warning(self, "تحذير", "الرجاء تحديد حساب لعرض معاملاته.")
            return

        from_date = self.from_date_edit.date().toString("yyyy-MM-dd")
        to_date = self.to_date_edit.date().toString("yyyy-MM-dd")
        transaction_type = self.transaction_type_combo.currentData()
        min_amount = self.min_amount_input.value()
        max_amount = self.max_amount_input.value()

        filters = {
            'from_date': from_date,
            'to_date': to_date,
            'transaction_type': transaction_type if transaction_type else None,
            'min_amount': min_amount,
            'max_amount': max_amount
        }
        
        try:
            transactions = self.cash_bank_manager.get_account_transactions(account_id, filters)
            if not transactions:
                return

            self.transactions_table.setRowCount(len(transactions))
            for row_idx, transaction in enumerate(transactions):
                # --- <<< بداية التصحيح: استبدال .get() بالوصول المباشر >>> ---
                self.transactions_table.setItem(row_idx, 0, QTableWidgetItem(transaction['transaction_date'] or ''))
                self.transactions_table.setItem(row_idx, 1, QTableWidgetItem(transaction['description'] or ''))
                self.transactions_table.setItem(row_idx, 2, QTableWidgetItem(transaction['transaction_type_name'] or ''))
                
                debit_val = transaction['debit'] or 0.0
                debit_item = QTableWidgetItem(f"{debit_val:,.2f}" if debit_val > 0 else "")
                debit_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.transactions_table.setItem(row_idx, 3, debit_item)
                
                credit_val = transaction['credit'] or 0.0
                credit_item = QTableWidgetItem(f"{credit_val:,.2f}" if credit_val > 0 else "")
                credit_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.transactions_table.setItem(row_idx, 4, credit_item)
                
                balance_val = transaction['balance'] or 0.0
                balance_item = QTableWidgetItem(f"{balance_val:,.2f}")
                balance_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if balance_val < 0:
                    balance_item.setForeground(QColor("red"))
                else:
                    balance_item.setForeground(QColor("green"))
                self.transactions_table.setItem(row_idx, 5, balance_item)
                
                reference_text = ""
                ref_type = transaction['reference_type']
                ref_id = transaction['reference_id']
                if ref_type and ref_id:
                    reference_text = f"{ref_type} #{ref_id}"
                self.transactions_table.setItem(row_idx, 6, QTableWidgetItem(reference_text))

                user_name = transaction['user_full_name'] or ''
                self.transactions_table.setItem(row_idx, 7, QTableWidgetItem(user_name))
                # --- <<< نهاية التصحيح >>> ---
            
            self.load_account_details(account_id) # تحديث الرصيد الإجمالي المعروض
            
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل حركات الحساب: {e}")
            error_msg = self.cash_bank_manager.get_last_error()
            if error_msg:
                QMessageBox.critical(self, "خطأ قاعدة البيانات", f"خطأ: {error_msg}")

    # دالة مساعدة لـ pack، فقط للتشغيل المستقل.



if __name__ == '__main__':
    # --- إعداد بيئة الاختبار الحقيقية ---
    import sys
    import os
    # تعديل مسار النظام لضمان العثور على الوحدات
    current_file_dir = os.path.dirname(os.path.abspath(__file__))
    project_root_dir = os.path.abspath(os.path.join(current_file_dir, '..', '..'))
    if project_root_dir not in sys.path:
        sys.path.insert(0, project_root_dir)
        print(f"Added to sys.path: {project_root_dir}")

    # تأكد من أن database_setup_updated.py قد تم تشغيله على الأقل مرة واحدة لإنشاء قاعدة البيانات والبيانات الأولية
    from core.database_setup_updated import DATABASE_NAME, setup_database
    if not os.path.exists(DATABASE_NAME):
        print(f"Database not found at {DATABASE_NAME}. Running setup...")
        setup_database()
    else:
        print(f"Database found at {DATABASE_NAME}. (Assuming setup_database() was run previously)")
    
    app = QApplication(sys.argv)

    # تسجيل دخول مستخدم حقيقي أو وهمي لغرض الاختبار المباشر
    # يجب أن يكون لديك مستخدم بـ ID=1 وصلاحيات "cashbank.transactions.view" في قاعدة البيانات لكي يعمل هذا بشكل صحيح.
    auth_manager_instance = AuthManager()

    # محاكاة تسجيل الدخول (يجب أن يتم هذا عادة عبر شاشة تسجيل الدخول الرئيسية)
    test_user_id = 1 
    SessionManager.login(user_id=test_user_id, username="admin_test", full_name="Test Administrator", 
                         roles_details=[{"role_name": "Admin", "permissions": [BankAccountTransactionsWidget.PERMISSION_VIEW, BankAccountTransactionsWidget.PERMISSION_MANAGE]}])

    # للعرض، سنحتاج إلى account_id موجود في قاعدة البيانات.
    # يمكننا البحث عن واحد أو افتراض وجوده بعد تشغيل setup_database.
    cash_bank_manager_for_test = CashBankManager()
    accounts = cash_bank_manager_for_test.get_all_cash_bank_accounts()
    
    selected_account_id = None
    if accounts:
        selected_account_id = accounts[0]['id'] # اختر أول حساب موجود
        print(f"Using account ID for test: {selected_account_id}")
    else:
        print("No cash/bank accounts found. Please add accounts via BankAccountWidget first.")
        QMessageBox.critical(None, "لا توجد حسابات", "لا توجد حسابات نقدية/بنكية. الرجاء إضافة حسابات أولاً.")
        sys.exit(1) # الخروج إذا لم يكن هناك حسابات للاختبار


    main_widget = BankAccountTransactionsWidget(account_id=selected_account_id, auth_manager=auth_manager_instance)
    main_widget.setWindowTitle(f"حركات الحساب: {selected_account_id} - اختبار مباشر")
    main_widget.resize(800, 600)
    main_widget.show()

    sys.exit(app.exec())