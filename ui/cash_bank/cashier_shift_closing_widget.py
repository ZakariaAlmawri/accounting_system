# ui/cash_bank/cashier_shift_closing_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox,
    QGroupBox, QHeaderView, QAbstractItemView, QApplication, QTabWidget, QDateEdit,
    QTextEdit, QDoubleSpinBox, QSplitter, QAbstractSpinBox
)
from PyQt6.QtCore import Qt, QDate, QDateTime
from PyQt6.QtGui import QIcon, QFont, QColor

from modules.cash_bank.cash_bank_manager import CashBankManager
from core.session_manager import SessionManager
from core.auth_manager import AuthManager
from core.accounting_data import AccountingData

# تعريف الصلاحيات
PERMISSION_VIEW_SHIFT = "cashbank.cashier_shift.view"
PERMISSION_MANAGE_SHIFT = "cashbank.cashier_shift.manage"
PERMISSION_APPROVE_SHIFT = "cashbank.cashier_shift.approve"

class CashierShiftClosingWidget(QWidget):
    """
    واجهة جرد الصناديق النقدية / إقفال الوردية
    تم تحديثها بالكامل لتتوافق مع منطق العمل الجديد في المدير.
    """
    
    def __init__(self, auth_manager, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.cash_bank_manager = CashBankManager()
        self.accounting_data = AccountingData()
        
        self.user_id = SessionManager.get_current_user_id()
        self.is_usable = True

        if self.user_id is None:
            QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
            self.is_usable = False
            return
        
        self.current_shift_id = None
        self.current_shift_id_for_history = None
        self.expected_balance_for_current_shift = 0.0

        self.setWindowTitle("جرد الصناديق النقدية / إقفال الوردية")
        self.setMinimumSize(800, 600)
        
        self._setup_ui()
        self._load_initial_data()
        self._apply_permissions()
        
        if self.is_usable:
            self._load_current_shift()
            self.load_shifts_history()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)

        # --- Tab 1: الوردية الحالية ---
        current_shift_tab = QWidget()
        current_shift_layout = QVBoxLayout(current_shift_tab)
        
        # Group for Current Shift Details
        current_shift_details_group = QGroupBox("تفاصيل الوردية الحالية")
        details_layout = QFormLayout(current_shift_details_group)
        self.shift_id_label = QLabel("-")
        self.cashier_name_label = QLabel("-")
        self.cash_account_label = QLabel("-")
        self.start_time_label = QLabel("-")
        self.starting_amount_label = QLabel("0.00")
        self.expected_balance_label = QLabel("0.00")
        details_layout.addRow("رقم الوردية:", self.shift_id_label)
        details_layout.addRow("الصراف:", self.cashier_name_label)
        details_layout.addRow("حساب الصندوق:", self.cash_account_label)
        details_layout.addRow("وقت الفتح:", self.start_time_label)
        details_layout.addRow("المبلغ الافتتاحي:", self.starting_amount_label)
        details_layout.addRow("الرصيد المتوقع:", self.expected_balance_label)

        # Transaction Table for current shift
        transactions_group = QGroupBox("حركات الوردية الحالية")
        transactions_layout = QVBoxLayout(transactions_group)
        self.current_shift_transactions_table = QTableWidget()
        self.current_shift_transactions_table.setColumnCount(5)
        self.current_shift_transactions_table.setHorizontalHeaderLabels(["التاريخ", "الوصف", "النوع", "مقبوضات", "مدفوعات"])
        self.current_shift_transactions_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.current_shift_transactions_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.current_shift_transactions_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        transactions_layout.addWidget(self.current_shift_transactions_table)

        # Splitter to manage space
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(current_shift_details_group)
        splitter.addWidget(transactions_group)
        splitter.setSizes([200, 400])
        current_shift_layout.addWidget(splitter)
        self.tab_widget.addTab(current_shift_tab, "الوردية الحالية")

        # --- Tab 2: إجراءات الوردية ---
        self.shift_action_tab = QWidget()
        shift_action_tab_layout = QVBoxLayout(self.shift_action_tab)
        
        # Opening Shift Group
        self.open_shift_group = QGroupBox("فتح وردية جديدة")
        open_shift_layout = QFormLayout(self.open_shift_group)
        self.new_cashier_combo = QComboBox()
        self.new_cash_account_combo = QComboBox()
        self.new_initial_amount_input = QDoubleSpinBox()
        self.new_initial_amount_input.setRange(0.00, 999999999.99)
        self.new_initial_amount_input.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.open_shift_button = QPushButton("فتح وردية")
        open_shift_layout.addRow("الصراف:", self.new_cashier_combo)
        open_shift_layout.addRow("حساب الصندوق:", self.new_cash_account_combo)
        open_shift_layout.addRow("المبلغ الافتتاحي:", self.new_initial_amount_input)
        open_shift_layout.addRow(self.open_shift_button)
        shift_action_tab_layout.addWidget(self.open_shift_group)

        # Closing Shift Group
        self.close_shift_group = QGroupBox("إغلاق الوردية الحالية")
        close_shift_layout = QFormLayout(self.close_shift_group)
        self.actual_amount_input = QDoubleSpinBox()
        self.actual_amount_input.setRange(0.00, 999999999.99)
        self.actual_amount_input.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.actual_amount_input.valueChanged.connect(self._update_difference_display)
        self.difference_label = QLabel("0.00")
        self.difference_label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.reason_input = QTextEdit()
        self.close_shift_button = QPushButton("إغلاق وتأكيد الجرد")
        close_shift_layout.addRow("المبلغ الفعلي في الصندوق:", self.actual_amount_input)
        close_shift_layout.addRow("الفرق (عجز/زيادة):", self.difference_label)
        close_shift_layout.addRow("ملاحظات الإغلاق:", self.reason_input)
        close_shift_layout.addRow(self.close_shift_button)
        shift_action_tab_layout.addWidget(self.close_shift_group)
        
        shift_action_tab_layout.addStretch()
        self.tab_widget.addTab(self.shift_action_tab, "إجراءات الوردية")

        # --- Tab 3: سجل الورديات ---
        shift_history_tab = QWidget()
        shift_history_layout = QVBoxLayout(shift_history_tab)
        history_buttons_layout = QHBoxLayout()
        self.approve_button = QPushButton("اعتماد الوردية المحددة")
        history_buttons_layout.addWidget(self.approve_button)
        history_buttons_layout.addStretch()
        shift_history_layout.addLayout(history_buttons_layout)
        self.shifts_history_table = QTableWidget()
        self.shifts_history_table.setColumnCount(9)
        self.shifts_history_table.setHorizontalHeaderLabels(["م", "الصراف", "حساب الصندوق", "تاريخ الفتح", "تاريخ الإغلاق", "المتوقع", "الفعلي", "الفرق", "الحالة"])
        self.shifts_history_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.shifts_history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.shifts_history_table.itemSelectionChanged.connect(self._on_history_shift_selected)
        shift_history_layout.addWidget(self.shifts_history_table)
        self.tab_widget.addTab(shift_history_tab, "سجل الورديات")

        # --- Connect Signals ---
        self.open_shift_button.clicked.connect(self._open_shift)
        self.close_shift_button.clicked.connect(self._close_shift)
        self.approve_button.clicked.connect(self._approve_shift)

    def _load_initial_data(self):
        # تحميل المستخدمين (الكاشير)
        users = self.accounting_data.get_users()
        self.new_cashier_combo.addItem("اختر الكاشير...", -1)
        for user in users:
            self.new_cashier_combo.addItem(user['full_name'], user['id'])
        # تحديد المستخدم الحالي كافتراضي
        current_user_index = self.new_cashier_combo.findData(self.user_id)
        if current_user_index != -1:
            self.new_cashier_combo.setCurrentIndex(current_user_index)

        # تحميل حسابات الصناديق
        cash_accounts = self.cash_bank_manager.get_cash_accounts()
        self.new_cash_account_combo.addItem("اختر حساب الصندوق...", -1)
        for account in cash_accounts:
            self.new_cash_account_combo.addItem(account['account_name'], account['id'])

    def _apply_permissions(self):
        if not self.is_usable: self.setEnabled(False); return
        can_view = self.auth_manager.user_has_permission(self.user_id, PERMISSION_VIEW_SHIFT)
        can_manage = self.auth_manager.user_has_permission(self.user_id, PERMISSION_MANAGE_SHIFT)
        can_approve = self.auth_manager.user_has_permission(self.user_id, PERMISSION_APPROVE_SHIFT)
        self.tab_widget.setTabEnabled(0, can_view)
        self.tab_widget.setTabEnabled(1, can_manage)
        self.tab_widget.setTabEnabled(2, can_view)
        self.approve_button.setEnabled(can_approve)
        self._on_history_shift_selected() # لتحديث حالة الزر

    def _load_current_shift(self):
        shift_data = self.cash_bank_manager.get_current_open_cashier_shift(self.user_id)
        self._update_ui_for_shift_status(shift_data)

    def _update_ui_for_shift_status(self, shift_data):
        """
        تم تحديث هذه الدالة لتستخدم الوصول المباشر للحقول وإصلاح خطأ 'get'.
        """
        is_shift_open = shift_data is not None
        self.current_shift_id = shift_data['id'] if is_shift_open else None
        
        if is_shift_open:
            # استدعاء دالة حساب الرصيد المتوقع
            self.expected_balance_for_current_shift = self.cash_bank_manager.get_cashier_shift_balance(self.current_shift_id)
            
            # استخدام الوصول المباشر للحقول مع التحقق من None
            self.shift_id_label.setText(str(shift_data['id']))
            self.cashier_name_label.setText(shift_data['cashier_full_name'] or '')
            self.cash_account_label.setText(shift_data['cash_account_name'] or '')
            start_date = shift_data['shift_date'] or ''
            start_time = shift_data['start_time'] or ''
            self.start_time_label.setText(f"{start_date} {start_time}")
            starting_amount = shift_data['starting_amount'] or 0.0
            self.starting_amount_label.setText(f"{starting_amount:,.2f}")
            self.expected_balance_label.setText(f"{self.expected_balance_for_current_shift:,.2f}")
            
            self._load_current_shift_transactions(self.current_shift_id)
            self._update_difference_display()
        else:
            # إعادة تعيين الحقول في حالة عدم وجود وردية مفتوحة
            self.expected_balance_for_current_shift = 0.0
            for label in [self.shift_id_label, self.cashier_name_label, self.cash_account_label, self.start_time_label]:
                label.setText("-")
            for label in [self.starting_amount_label, self.expected_balance_label, self.difference_label]:
                label.setText("0.00")
            self.current_shift_transactions_table.setRowCount(0)
        
        # إظهار وإخفاء مجموعات الفتح والإغلاق
        self.open_shift_group.setVisible(not is_shift_open)
        self.close_shift_group.setVisible(is_shift_open)
        
    def _load_current_shift_transactions(self, shift_id):
        """
        تم تحديث هذه الدالة أيضاً لتستخدم الوصول المباشر للحقول وإصلاح خطأ 'get'.
        """
        self.current_shift_transactions_table.setRowCount(0)
        transactions = self.cash_bank_manager.get_cashier_shift_transactions(shift_id)
        if transactions:
            self.current_shift_transactions_table.setRowCount(len(transactions))
            for row, tr in enumerate(transactions):
                self.current_shift_transactions_table.setItem(row, 0, QTableWidgetItem(tr['transaction_date'] or ''))
                self.current_shift_transactions_table.setItem(row, 1, QTableWidgetItem(tr['description'] or ''))
                self.current_shift_transactions_table.setItem(row, 2, QTableWidgetItem(tr['transaction_type_name'] or ''))
                debit = tr['debit'] or 0.0
                credit = tr['credit'] or 0.0
                self.current_shift_transactions_table.setItem(row, 3, QTableWidgetItem(f"{debit:,.2f}" if debit else ""))
                self.current_shift_transactions_table.setItem(row, 4, QTableWidgetItem(f"{credit:,.2f}" if credit else ""))
                
    def _open_shift(self):
        cashier_id = self.new_cashier_combo.currentData()
        cash_account_id = self.new_cash_account_combo.currentData()
        initial_amount = self.new_initial_amount_input.value()
        if cashier_id == -1 or cash_account_id == -1:
            QMessageBox.warning(self, "إدخال غير صالح", "الرجاء اختيار الصراف وحساب الصندوق.")
            return

        start_datetime = QDateTime.currentDateTime()
        success, message = self.cash_bank_manager.create_cashier_shift(
            cashier_id=cashier_id,
            cash_account_id=cash_account_id,
            initial_cash=initial_amount,
            start_datetime=start_datetime.toPyDateTime()
        )
        if success:
            QMessageBox.information(self, "نجاح", message)
            self._load_current_shift()
            self.load_shifts_history()
        else:
            QMessageBox.critical(self, "خطأ", f"فشل فتح الوردية: {message}")

    def _close_shift(self):
        if not self.current_shift_id: return
        actual_amount = self.actual_amount_input.value()
        closing_notes = self.reason_input.toPlainText().strip()
        difference = actual_amount - self.expected_balance_for_current_shift
        
        confirm_msg = (f"سيتم إغلاق الوردية بالمبلغ الفعلي: {actual_amount:,.2f}\n"
                       f"الرصيد المتوقع هو: {self.expected_balance_for_current_shift:,.2f}\n"
                       f"الفرق هو: {difference:,.2f}\n\nهل أنت متأكد من المتابعة؟")
        
        reply = QMessageBox.question(self, "تأكيد الإغلاق", confirm_msg, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            end_datetime = QDateTime.currentDateTime()
            success, message = self.cash_bank_manager.close_cashier_shift(
                shift_id=self.current_shift_id,
                actual_cash=actual_amount,
                difference=difference,
                closing_notes=closing_notes,
                end_datetime=end_datetime.toPyDateTime()
            )
            if success:
                QMessageBox.information(self, "نجاح", message)
                self._load_current_shift()
                self.load_shifts_history()
            else:
                QMessageBox.critical(self, "خطأ", f"فشل إغلاق الوردية: {message}")

    def _approve_shift(self):
        if not self.current_shift_id_for_history: return
        reply = QMessageBox.question(self, "تأكيد الاعتماد", "هل تريد اعتماد الوردية المحددة؟ سيتم إنشاء قيد بالفروقات.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            success, message = self.cash_bank_manager.approve_cashier_shift(self.current_shift_id_for_history, self.user_id)
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.load_shifts_history()
            else:
                QMessageBox.critical(self, "خطأ", f"فشل اعتماد الوردية: {message}")
    
    def _update_difference_display(self):
        actual_amount = self.actual_amount_input.value()
        difference = actual_amount - self.expected_balance_for_current_shift
        self.difference_label.setText(f"{difference:,.2f}")
        if abs(difference) > 0.01:
            self.difference_label.setStyleSheet("color: red;")
        else:
            self.difference_label.setStyleSheet("color: green;")

    def load_shifts_history(self):
        """
        تم تحديث هذه الدالة لتستخدم الوصول المباشر للحقول بدلاً من .get()
        لإصلاح خطأ 'sqlite3.Row' object has no attribute 'get'.
        """
        self.shifts_history_table.setRowCount(0)
        try:
            shifts = self.cash_bank_manager.get_cashier_shifts()
            if not shifts: return

            self.shifts_history_table.setRowCount(len(shifts))
            for row, shift in enumerate(shifts):
                id_item = QTableWidgetItem(str(shift['id']))
                id_item.setData(Qt.ItemDataRole.UserRole, shift['id'])
                
                status = shift['status'] or 'Unknown'
                if status == 'Approved':
                    status_text, status_color = ("معتمدة", "green")
                elif status == 'Closed':
                    status_text, status_color = ("مغلقة", "orange")
                else: # 'Open'
                    status_text, status_color = ("مفتوحة", "blue")
                
                status_item = QTableWidgetItem(status_text)
                status_item.setForeground(QColor(status_color))

                discrepancy = shift['discrepancy'] or 0.0
                discrepancy_item = QTableWidgetItem(f"{discrepancy:,.2f}")
                if abs(discrepancy) > 0.01:
                    discrepancy_item.setForeground(QColor("red"))

                self.shifts_history_table.setItem(row, 0, id_item)
                self.shifts_history_table.setItem(row, 1, QTableWidgetItem(shift['cashier_full_name'] or ''))
                self.shifts_history_table.setItem(row, 2, QTableWidgetItem(shift['cash_account_name'] or ''))
                self.shifts_history_table.setItem(row, 3, QTableWidgetItem(shift['start_datetime'] or ''))
                self.shifts_history_table.setItem(row, 4, QTableWidgetItem(shift['end_datetime'] or ''))
                self.shifts_history_table.setItem(row, 5, QTableWidgetItem(f"{shift['expected_cash'] or 0.0:,.2f}"))
                self.shifts_history_table.setItem(row, 6, QTableWidgetItem(f"{shift['actual_cash'] or 0.0:,.2f}"))
                self.shifts_history_table.setItem(row, 7, discrepancy_item)
                self.shifts_history_table.setItem(row, 8, status_item)

            self.shifts_history_table.resizeColumnsToContents()
        except Exception as e:
            QMessageBox.critical(self, "خطأ في تحميل البيانات", f"حدث خطأ أثناء تحميل سجل الورديات: {e}")

    def _on_history_shift_selected(self):
        """
        تم تحديث هذه الدالة لإضافة تحقق من وجود العنصر في الخلية
        قبل محاولة قراءة البيانات منه، لمنع خطأ 'NoneType' object has no attribute 'data'.
        """
        can_approve = self.auth_manager.user_has_permission(self.user_id, PERMISSION_APPROVE_SHIFT)
        selected_rows = self.shifts_history_table.selectionModel().selectedRows()
        
        if not selected_rows:
            self.current_shift_id_for_history = None
            self.approve_button.setEnabled(False)
            return

        row = selected_rows[0].row()
        
        # --- <<< بداية التصحيح: إضافة التحقق من وجود العنصر >>> ---
        id_item = self.shifts_history_table.item(row, 0)
        status_item = self.shifts_history_table.item(row, 8) # العمود 8 هو عمود الحالة

        # إذا كانت الخلية فارغة لأي سبب، أوقف التنفيذ بأمان
        if not id_item or not status_item:
            self.current_shift_id_for_history = None
            self.approve_button.setEnabled(False)
            return
        # --- <<< نهاية التصحيح >>> ---

        self.current_shift_id_for_history = id_item.data(Qt.ItemDataRole.UserRole)
        status_text = status_item.text()
        
        # تفعيل زر الاعتماد فقط إذا كانت الحالة "مغلقة" والمستخدم لديه الصلاحية
        is_closed = (status_text == "مغلقة")
        self.approve_button.setEnabled(is_closed and can_approve)

if __name__ == '__main__':
    import sys
    import os
    current_file_dir = os.path.dirname(os.path.abspath(__file__))
    project_root_dir = os.path.abspath(os.path.join(current_file_dir, '..', '..'))
    if project_root_dir not in sys.path:
        sys.path.insert(0, project_root_dir)

    from core.database_setup_updated import DATABASE_NAME, setup_database
    if not os.path.exists(DATABASE_NAME):
        setup_database()

    app = QApplication(sys.argv)
    auth_manager_instance = AuthManager()
    test_user_id = 1 
    SessionManager.login(user_id=test_user_id, username="admin_test", full_name="Test Administrator", 
                         roles_details=[{"role_name": "Admin", "permissions": [
                             PERMISSION_VIEW_SHIFT, PERMISSION_MANAGE_SHIFT, PERMISSION_APPROVE_SHIFT
                         ]}])

    main_widget = CashierShiftClosingWidget(auth_manager=auth_manager_instance)
    main_widget.show()
    sys.exit(app.exec())