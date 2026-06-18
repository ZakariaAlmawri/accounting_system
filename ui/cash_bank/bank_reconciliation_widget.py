# ui/cash_bank/bank_reconciliation_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QCheckBox,
    QGroupBox, QHeaderView, QAbstractItemView, QApplication, QTabWidget, QDateEdit,
    QTextEdit, QSpinBox, QDoubleSpinBox, QDialog, QRadioButton, QButtonGroup, QSplitter,
    QDialogButtonBox,QAbstractSpinBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QDate
from PyQt6.QtGui import QIcon, QFont, QColor
from .reconciliation_detail_dialog import ReconciliationDetailDialog 

from modules.cash_bank.cash_bank_manager import CashBankManager
from core.session_manager import SessionManager
from core.auth_manager import AuthManager

# تعريف الصلاحيات
PERMISSION_VIEW_RECONCILIATIONS = "cashbank.reconciliations.view"
PERMISSION_CREATE_RECONCILIATION = "cashbank.reconciliations.create"
PERMISSION_APPROVE_RECONCILIATION = "cashbank.reconciliations.approve"

class NewReconciliationDialog(QDialog):
    """
    نافذة منبثقة لإنشاء تسوية بنكية جديدة.
    تم تحديثها لتتوافق مع الدالة الجديدة في المدير.
    """
    reconciliation_created = pyqtSignal()

    def __init__(self, manager: CashBankManager, user_id, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.user_id = user_id
        
        self.setWindowTitle("إنشاء تسوية بنكية جديدة")
        self.setMinimumSize(500, 350)
        self.setModal(True)

        self._setup_ui()
        self._load_bank_accounts()
        
    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.account_combo = QComboBox()
        form_layout.addRow("الحساب البنكي/النقدي:", self.account_combo)

        self.statement_date_edit = QDateEdit(QDate.currentDate())
        self.statement_date_edit.setCalendarPopup(True)
        self.statement_date_edit.setDisplayFormat("yyyy-MM-dd")
        form_layout.addRow("تاريخ كشف البنك:", self.statement_date_edit)

        self.bank_statement_balance_input = QDoubleSpinBox()
        self.bank_statement_balance_input.setSingleStep(0.01)
        self.bank_statement_balance_input.setRange(-999999999.99, 999999999.99)
        self.bank_statement_balance_input.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        form_layout.addRow("الرصيد في كشف البنك:", self.bank_statement_balance_input)

        self.reconciliation_date_edit = QDateEdit(QDate.currentDate())
        self.reconciliation_date_edit.setCalendarPopup(True)
        self.reconciliation_date_edit.setDisplayFormat("yyyy-MM-dd")
        form_layout.addRow("تاريخ إجراء التسوية:", self.reconciliation_date_edit)
        
        self.notes_input = QTextEdit()
        self.notes_input.setPlaceholderText("ملاحظات حول التسوية (اختياري)")
        form_layout.addRow("الملاحظات:", self.notes_input)

        main_layout.addLayout(form_layout)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self._create_reconciliation)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def _load_bank_accounts(self):
        self.account_combo.clear()
        self.account_combo.addItem("اختر حساب...", -1)
        accounts = self.manager.get_all_cash_bank_accounts()
        if accounts:
            for acc in accounts:
                self.account_combo.addItem(f"{acc['account_name']} ({acc['account_code']})", acc['id'])

    def _create_reconciliation(self):
        account_id = self.account_combo.currentData()
        statement_date = self.statement_date_edit.date().toString("yyyy-MM-dd")
        statement_balance = self.bank_statement_balance_input.value()
        reconciliation_date = self.reconciliation_date_edit.date().toString("yyyy-MM-dd")
        notes = self.notes_input.toPlainText().strip()

        if account_id == -1:
            QMessageBox.warning(self, "إدخال غير صالح", "الرجاء اختيار حساب بنكي/نقدي.")
            return

        success, message = self.manager.create_bank_reconciliation(
            account_id=account_id,
            statement_date=statement_date,
            statement_balance=statement_balance,
            reconciliation_date=reconciliation_date,
            notes=notes,
            user_id=self.user_id
        )
        if success:
            QMessageBox.information(self, "نجاح", "تم إنشاء التسوية بنجاح.")
            self.reconciliation_created.emit()
            self.accept()
        else:
            QMessageBox.critical(self, "خطأ", f"فشل في إنشاء التسوية: {message}")


class BankReconciliationWidget(QWidget):
    """
    واجهة إدارة تسويات البنوك.
    تم تحديثها بالكامل لتتوافق مع منطق العمل الجديد.
    """
    def __init__(self, auth_manager, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.manager = CashBankManager()
        self.user_id = SessionManager.get_current_user_id()
        self.is_usable = True

        if self.user_id is None:
            QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
            self.is_usable = False
            return
            
        self.current_reconciliation_id = None

        self._setup_ui()
        self._apply_permissions()

        if self.is_usable:
            self.load_reconciliations()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        self.setLayout(main_layout)
        self.setWindowTitle("إدارة التسويات البنكية")
        self.setMinimumSize(800, 600)

        button_layout = QHBoxLayout()
        self.new_reconciliation_button = QPushButton("إنشاء تسوية جديدة")
        self.new_reconciliation_button.setIcon(QIcon(":/icons/add.png"))
        self.new_reconciliation_button.clicked.connect(self._open_new_reconciliation_dialog)
        button_layout.addWidget(self.new_reconciliation_button)

        self.approve_button = QPushButton("اعتماد التسوية")
        self.approve_button.setIcon(QIcon(":/icons/approve.png"))
        self.approve_button.clicked.connect(self._approve_reconciliation)
        button_layout.addWidget(self.approve_button)

        button_layout.addStretch()
        main_layout.addLayout(button_layout)

        table_group_box = QGroupBox("قائمة التسويات البنكية")
        table_layout = QVBoxLayout(table_group_box)
        main_layout.addWidget(table_group_box)

        self.reconciliations_table = QTableWidget()
        self.reconciliations_table.setColumnCount(8)
        self.reconciliations_table.setHorizontalHeaderLabels([
            "م", "الحساب", "تاريخ الكشف", "رصيد الكشف", "الرصيد الدفتري المعدل", "الفرق", "الحالة", "المستخدم"
        ])
        
        header = self.reconciliations_table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        
        self.reconciliations_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.reconciliations_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.reconciliations_table.itemSelectionChanged.connect(self._on_reconciliation_selected)
        self.reconciliations_table.cellDoubleClicked.connect(self._open_reconciliation_details)

        
        table_layout.addWidget(self.reconciliations_table)

    def _apply_permissions(self):
        if not self.is_usable:
            self.setEnabled(False)
            return

        can_view = self.auth_manager.user_has_permission(self.user_id, PERMISSION_VIEW_RECONCILIATIONS)
        can_create = self.auth_manager.user_has_permission(self.user_id, PERMISSION_CREATE_RECONCILIATION)
        
        self.setEnabled(can_view)
        self.new_reconciliation_button.setEnabled(can_create)
        self._on_reconciliation_selected() # لتحديث حالة زر الاعتماد

        if not can_view:
            QMessageBox.warning(self, "صلاحيات", "ليس لديك صلاحية لعرض التسويات البنكية.")

    def load_reconciliations(self):
        """
        تم تحديث هذه الدالة لتستخدم الوصول المباشر للحقول بدلاً من .get()
        لإصلاح خطأ 'sqlite3.Row' object has no attribute 'get'.
        """
        self.reconciliations_table.setRowCount(0)
        try:
            reconciliations = self.manager.get_bank_reconciliations()
            if not reconciliations:
                return

            self.reconciliations_table.setRowCount(len(reconciliations))
            for row_idx, rec in enumerate(reconciliations):
                # الوصول المباشر باستخدام الأقواس المربعة
                statement_balance = rec['statement_ending_balance'] or 0.0
                adjusted_balance = rec['adjusted_book_balance'] or 0.0
                difference = statement_balance - adjusted_balance
                status_text = rec['status'] or 'Pending'
                
                if status_text == 'Approved':
                    status_display_text, status_color = ("معتمدة", "green")
                elif status_text == 'Rejected':
                    status_display_text, status_color = ("مرفوضة", "red")
                else:
                    status_display_text, status_color = ("معلقة", "orange")

                id_item = QTableWidgetItem(str(rec['id']))
                id_item.setData(Qt.ItemDataRole.UserRole, rec['id'])
                
                diff_item = QTableWidgetItem(f"{difference:,.2f}")
                if abs(difference) > 0.01:
                    diff_item.setForeground(QColor("red"))
                
                status_item = QTableWidgetItem(status_display_text)
                status_item.setForeground(QColor(status_color))

                self.reconciliations_table.setItem(row_idx, 0, id_item)
                self.reconciliations_table.setItem(row_idx, 1, QTableWidgetItem(rec['account_name'] or ''))
                self.reconciliations_table.setItem(row_idx, 2, QTableWidgetItem(rec['statement_date'] or ''))
                self.reconciliations_table.setItem(row_idx, 3, QTableWidgetItem(f"{statement_balance:,.2f}"))
                self.reconciliations_table.setItem(row_idx, 4, QTableWidgetItem(f"{adjusted_balance:,.2f}"))
                self.reconciliations_table.setItem(row_idx, 5, diff_item)
                self.reconciliations_table.setItem(row_idx, 6, status_item)
                self.reconciliations_table.setItem(row_idx, 7, QTableWidgetItem(rec['reconciled_by_user_name'] or ''))

            self.reconciliations_table.resizeColumnsToContents()
            self._on_reconciliation_selected()
        except Exception as e:
            QMessageBox.critical(self, "خطأ في تحميل البيانات", f"حدث خطأ أثناء تحميل التسويات: {e}")

    def _on_reconciliation_selected(self):
        selected_rows = self.reconciliations_table.selectionModel().selectedRows()
        can_approve = self.auth_manager.user_has_permission(self.user_id, PERMISSION_APPROVE_RECONCILIATION)
        
        if not selected_rows:
            self.current_reconciliation_id = None
            self.approve_button.setEnabled(False)
            return

        row = selected_rows[0].row()
        self.current_reconciliation_id = self.reconciliations_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        status_text = self.reconciliations_table.item(row, 6).text()
        
        # تفعيل زر الاعتماد فقط إذا كانت الحالة "معلقة" والمستخدم لديه الصلاحية
        is_pending = (status_text == "معلقة")
        self.approve_button.setEnabled(is_pending and can_approve)

    def _open_new_reconciliation_dialog(self):
        dialog = NewReconciliationDialog(self.manager, self.user_id, self)
        dialog.reconciliation_created.connect(self.load_reconciliations) #
        dialog.exec()

    def _approve_reconciliation(self):
        if not self.current_reconciliation_id:
            QMessageBox.warning(self, "تحديد", "الرجاء تحديد تسوية لاعتمادها.")
            return

        confirm = QMessageBox.question(
            self,
            "تأكيد الاعتماد",
            "هل أنت متأكد من اعتماد هذه التسوية؟ سيتم إنشاء القيود المحاسبية اللازمة وتثبيت الحالة.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if confirm == QMessageBox.StandardButton.Yes:
            success, message = self.manager.approve_bank_reconciliation(self.current_reconciliation_id, self.user_id)
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.load_reconciliations()
            else:
                QMessageBox.critical(self, "خطأ", f"فشل في اعتماد التسوية: {message}")


    # أضف هذه الدالة داخل الكلاس BankReconciliationWidget
    def _open_reconciliation_details(self, row, column):
        rec_id = self.reconciliations_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        rec_status = self.reconciliations_table.item(row, 6).text()
        
        # لا تسمح بفتح التفاصيل إلا إذا كانت التسوية "معلقة"
        if rec_status != "معلقة":
            QMessageBox.information(self, "معلومة", "يمكن عرض وتعديل تفاصيل التسويات المعلقة فقط.")
            return

        dialog = ReconciliationDetailDialog(rec_id, self.manager, self)
        # بعد إغلاق الحوار، قم بتحديث القائمة الرئيسية لتعكس أي تغييرات (مثل الاعتماد)
        dialog.finished.connect(self.load_reconciliations)
        dialog.exec()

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
                             PERMISSION_VIEW_RECONCILIATIONS, 
                             PERMISSION_CREATE_RECONCILIATION, 
                             PERMISSION_APPROVE_RECONCILIATION
                         ]}])

    main_widget = BankReconciliationWidget(auth_manager=auth_manager_instance)
    main_widget.show()
    sys.exit(app.exec())