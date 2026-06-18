# ui/general_ledger/general_ledger_report_widget.py

import os
import sys
import shutil
import traceback
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QMessageBox, QHeaderView, QDateEdit, QGroupBox, QGridLayout,
    QSizePolicy, QAbstractItemView, QLineEdit, QHBoxLayout, QDialog, QDialogButtonBox,
    QFileDialog
)
from PyQt6.QtCore import Qt, QDate, QUrl
from PyQt6.QtGui import QColor, QFont, QIcon, QDesktopServices

# --- ضبط مسار المشروع (لا حاجة لتعديله) ---
CURRENT_FILE_PATH = os.path.abspath(__file__)
UI_GL_DIR = os.path.dirname(CURRENT_FILE_PATH)
UI_DIR = os.path.dirname(UI_GL_DIR)
PROJECT_ROOT_DIR = os.path.dirname(UI_DIR)
if PROJECT_ROOT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_ROOT_DIR)
# -----------------------------------------

from modules.general_ledger.gl_manager import GeneralLedgerManager
from core.accounting_data import AccountingData
from core.session_manager import SessionManager
from core.auth_manager import AuthManager

# --- بداية التعديل 1: تعديل نافذة اختيار الحساب ---
class AccountSelectionDialog(QDialog):
    """
    نافذة منبثقة لاختيار حساب من قائمة قابلة للبحث.
    """
    # تعديل: استقبال gl_manager بدلاً من accounting_data
    def __init__(self, gl_manager: GeneralLedgerManager, parent=None):
        super().__init__(parent)
        self.setWindowTitle("اختيار حساب")
        self.setMinimumSize(500, 400)
        self.gl_manager = gl_manager # استخدام gl_manager
        self.selected_account = None

        # --- واجهة النافذة ---
        layout = QVBoxLayout(self)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بالكود أو اسم الحساب...")
        layout.addWidget(self.search_input)

        self.accounts_table = QTableWidget()
        self.accounts_table.setColumnCount(2)
        self.accounts_table.setHorizontalHeaderLabels(["كود الحساب", "اسم الحساب"])
        self.accounts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.accounts_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.accounts_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.accounts_table.setAlternatingRowColors(True)
        layout.addWidget(self.accounts_table)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(button_box)

        # --- ربط الإشارات ---
        self.search_input.textChanged.connect(self._filter_table)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        self.accounts_table.itemDoubleClicked.connect(self.accept)

        self._populate_table()

    def _populate_table(self):
        """ تحميل الحسابات الفرعية (غير الرئيسية) في الجدول """
        self.accounts_table.setRowCount(0)
        # تعديل: استدعاء الدالة الصحيحة من gl_manager
        accounts = self.gl_manager.get_all_accounts()

        
        if not accounts:
            return

        self.accounts_table.setRowCount(len(accounts))
        for row, account in enumerate(sorted(accounts, key=lambda x: x['account_code'])):
            code_item = QTableWidgetItem(account['account_code'])
            code_item.setData(Qt.ItemDataRole.UserRole, account) 
            
            name_item = QTableWidgetItem(account['account_name'])

            self.accounts_table.setItem(row, 0, code_item)
            self.accounts_table.setItem(row, 1, name_item)

    def _filter_table(self):
        """ فلترة الجدول بناءً على نص البحث """
        search_text = self.search_input.text().lower()
        for row in range(self.accounts_table.rowCount()):
            code_item = self.accounts_table.item(row, 0)
            name_item = self.accounts_table.item(row, 1)
            match = (search_text in code_item.text().lower() or 
                     search_text in name_item.text().lower())
            self.accounts_table.setRowHidden(row, not match)
    
    def accept(self):
        """ عند تأكيد الاختيار، يتم تخزين بيانات الحساب المحدد """
        current_row = self.accounts_table.currentRow()
        if current_row > -1:
            self.selected_account = self.accounts_table.item(current_row, 0).data(Qt.ItemDataRole.UserRole)
        super().accept()

    def get_selection(self):
        """ إرجاع بيانات الحساب المختار """
        return self.selected_account
# --- نهاية التعديل 1 ---


class GeneralLedgerReportWidget(QWidget):
    PERMISSION_VIEW_GL_REPORT = "gl.reports.view"

    def __init__(self, auth_manager: AuthManager, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.user_id = SessionManager.get_current_user_id()
        self.gl_manager = GeneralLedgerManager()
        self.is_usable = True
        self.selected_account_info = None

        self.setWindowTitle("تقرير الأستاذ العام")
        
        self._check_permissions()
        if not self.is_usable:
            self.setEnabled(False)
            error_layout = QVBoxLayout(self)
            error_label = QLabel("ليس لديك صلاحية لعرض هذا التقرير.")
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            error_label.setStyleSheet("color: red; font-size: 16px;")
            error_layout.addWidget(error_label)
            return
            
        self._setup_ui()

    def _check_permissions(self):
        if not self.user_id or not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW_GL_REPORT):
            self.is_usable = False

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        self.setLayout(main_layout)

        controls_group = QGroupBox("فلترة كشف الحساب")
        controls_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        controls_layout = QHBoxLayout(controls_group)
        
        form_layout = QFormLayout()
        
        self.account_display = QLineEdit()
        self.account_display.setReadOnly(True)
        self.account_display.setPlaceholderText("اختر حساباً لعرض الكشف...")
        self.select_account_btn = QPushButton("...")
        self.select_account_btn.setToolTip("فتح نافذة اختيار الحساب")
        
        account_layout = QHBoxLayout()
        account_layout.addWidget(self.account_display)
        account_layout.addWidget(self.select_account_btn)
        form_layout.addRow("الحساب:", account_layout)
        
        self.start_date_edit = QDateEdit(QDate.currentDate().addMonths(-3))
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDisplayFormat("yyyy-MM-dd")
        
        self.end_date_edit = QDateEdit(QDate.currentDate())
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDisplayFormat("yyyy-MM-dd")
        
        date_layout = QHBoxLayout()
        date_layout.addWidget(QLabel("من تاريخ:"))
        date_layout.addWidget(self.start_date_edit)
        date_layout.addWidget(QLabel("إلى تاريخ:"))
        date_layout.addWidget(self.end_date_edit)
        form_layout.addRow(date_layout)

        controls_layout.addLayout(form_layout)
        controls_layout.addStretch()
        
        buttons_v_layout = QVBoxLayout()
        self.generate_button = QPushButton("عرض الكشف")
        icon_path = os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'reporting.png')
        if os.path.exists(icon_path):
            self.generate_button.setIcon(QIcon(icon_path))
        
        self.print_button = QPushButton("طباعة")
        print_icon_path = os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'print.png')
        if os.path.exists(print_icon_path):
            self.print_button.setIcon(QIcon(print_icon_path))
            
        buttons_v_layout.addWidget(self.generate_button)
        buttons_v_layout.addWidget(self.print_button)
        buttons_v_layout.addStretch()
        controls_layout.addLayout(buttons_v_layout)
        
        self.generate_button.clicked.connect(self._generate_report)
        self.select_account_btn.clicked.connect(self._show_account_dialog)
        self.print_button.clicked.connect(self.print_report)
        
        main_layout.addWidget(controls_group)

        report_display_group = QGroupBox("تفاصيل الأستاذ العام")
        report_display_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        report_layout = QVBoxLayout(report_display_group)

        self.transactions_table = QTableWidget()
        self.transactions_table.setColumnCount(6)
        self.transactions_table.setHorizontalHeaderLabels(["التاريخ", "رقم القيد", "البيان", "مدين", "دائن", "الرصيد المرحل"])
        
        header = self.transactions_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for i in range(3, 6): header.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
        
        self.transactions_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.transactions_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        report_layout.addWidget(self.transactions_table)

        summary_layout = QFormLayout()
        bold_font = QFont(); bold_font.setBold(True)

        self.opening_balance_value = QLabel("0.00"); self.opening_balance_value.setFont(bold_font)
        self.closing_balance_value = QLabel("0.00"); self.closing_balance_value.setFont(bold_font); self.closing_balance_value.setStyleSheet("color: blue;")

        summary_layout.addRow("الرصيد الافتتاحي:", self.opening_balance_value)
        summary_layout.addRow("الرصيد الختامي:", self.closing_balance_value)

        report_layout.addLayout(summary_layout)
        main_layout.addWidget(report_display_group)

    # --- بداية التعديل 2: تمرير gl_manager إلى النافذة ---
    def _show_account_dialog(self):
        """
        يفتح نافذة اختيار الحساب وعند الاختيار، يحدّث الحقول المطلوبة.
        """
        # تعديل: تمرير self.gl_manager بدلاً من self.accounting_data
        dialog = AccountSelectionDialog(self.gl_manager, self)
        if dialog.exec():
            account = dialog.get_selection()
            if account:
                self.selected_account_info = account
                self.account_display.setText(f"{account['account_code']} - {account['account_name']}")
                self._generate_report()
            else:
                self.selected_account_info = None
                self.account_display.clear()
                self._clear_report()
    # --- نهاية التعديل 2 ---

    def get_filters(self):
        """Helper to gather all filter values."""
        if not self.selected_account_info:
            return None
        return {
            "account_id": self.selected_account_info['id'],
            "start_date": self.start_date_edit.date().toString("yyyy-MM-dd"),
            "end_date": self.end_date_edit.date().toString("yyyy-MM-dd"),
            "من تاريخ": self.start_date_edit.date().toString("yyyy-MM-dd"),
            "إلى تاريخ": self.end_date_edit.date().toString("yyyy-MM-dd")
        }

    def _generate_report(self):
        filters = self.get_filters()
        self._clear_report()
        
        if not filters:
            return

        opening_balance, transactions = self.gl_manager.get_account_ledger(
            filters['account_id'], filters['start_date'], filters['end_date']
        )

        if opening_balance is None:
            QMessageBox.critical(self, "خطأ", f"فشل في جلب بيانات التقرير: {self.gl_manager.get_last_error()}")
            return
            
        self.opening_balance_value.setText(f"{opening_balance:,.2f}")
        
        self.transactions_table.setRowCount(len(transactions))
        running_balance = opening_balance

        for row_idx, entry in enumerate(transactions):
            debit = entry.get('debit', 0.0) or 0.0
            credit = entry.get('credit', 0.0) or 0.0
            
            running_balance += (debit - credit)

            def create_num_item(value, zero_as_empty=False):
                if zero_as_empty and value == 0:
                    return QTableWidgetItem("")
                item = QTableWidgetItem(f"{value:,.2f}")
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if value < 0: item.setForeground(QColor("red"))
                return item

            description = entry.get('entry_line_description') or entry.get('journal_description', '')
            self.transactions_table.setItem(row_idx, 0, QTableWidgetItem(entry.get('journal_date', '')))
            self.transactions_table.setItem(row_idx, 1, QTableWidgetItem(entry.get('journal_number', '')))
            self.transactions_table.setItem(row_idx, 2, QTableWidgetItem(description))
            self.transactions_table.setItem(row_idx, 3, create_num_item(debit, zero_as_empty=True))
            self.transactions_table.setItem(row_idx, 4, create_num_item(credit, zero_as_empty=True))
            self.transactions_table.setItem(row_idx, 5, create_num_item(running_balance))

        self.transactions_table.resizeColumnsToContents()
        self.closing_balance_value.setText(f"{running_balance:,.2f}")

    def _clear_report(self):
        self.transactions_table.setRowCount(0)
        self.opening_balance_value.setText("0.00")
        self.closing_balance_value.setText("0.00")

    def handle_pdf_generation(self, pdf_generator_func, filters):
        """Generic handler for creating and showing a PDF report."""
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = pdf_generator_func(filters)
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path and os.path.exists(file_path):
                suggested_filename = os.path.basename(file_path)
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ التقرير كـ PDF", suggested_filename, "PDF Files (*.pdf)")
                
                if save_path:
                    shutil.copy(file_path, save_path)
                    
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ التقرير بنجاح في:\n{save_path}")
                    msg_box.setWindowTitle("نجاح الطباعة")
                    open_button = msg_box.addButton("فتح الملف", QMessageBox.ButtonRole.ActionRole)
                    msg_box.addButton("موافق", QMessageBox.ButtonRole.AcceptRole)
                    msg_box.exec()
                    
                    if msg_box.clickedButton() == open_button:
                        QDesktopServices.openUrl(QUrl.fromLocalFile(save_path))
            else:
                QMessageBox.warning(self, "لا توجد بيانات", message)
        except Exception as e:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ أثناء الطباعة: {e}\n{traceback.format_exc()}")

    def print_report(self):
        """Handles the print button click for the General Ledger report."""
        if self.transactions_table.rowCount() == 0:
            QMessageBox.information(self, "معلومات", "لا توجد بيانات للطباعة. يرجى عرض الكشف أولاً.")
            return
        
        filters = self.get_filters()
        if not filters:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار حساب للطباعة.")
            return

        self.handle_pdf_generation(self.gl_manager.generate_gl_report_pdf, filters)