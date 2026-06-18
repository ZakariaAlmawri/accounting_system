# ui/general_ledger/trial_balance_report_widget.py

import os
import sys
from datetime import datetime, date
import shutil
import traceback

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QDateEdit, QScrollArea, QAbstractItemView, QFrame, QGroupBox,QFileDialog
)
from PyQt6.QtCore import Qt, QDate, QUrl
from PyQt6.QtGui import QColor, QFont, QIcon, QDesktopServices

# Adjust sys.path to allow imports from the project root
CURRENT_FILE_PATH = os.path.abspath(__file__)
UI_GL_DIR = os.path.dirname(CURRENT_FILE_PATH)
UI_DIR = os.path.dirname(UI_GL_DIR)
PROJECT_ROOT_DIR = os.path.dirname(UI_DIR)

if PROJECT_ROOT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_ROOT_DIR)

from modules.general_ledger.gl_manager import GeneralLedgerManager
from core.session_manager import SessionManager
from core.auth_manager import AuthManager

class TrialBalanceReportWidget(QWidget):
    PERMISSION_VIEW_TRIAL_BALANCE = "gl.reports.view"

    def __init__(self, auth_manager: AuthManager, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.user_id = SessionManager.get_current_user_id()
        self.gl_manager = GeneralLedgerManager()
        self.is_usable = True
        self._last_error = None

        self.setWindowTitle("ميزان المراجعة التفصيلي")
        
        self._check_permissions()
        if not self.is_usable:
            error_layout = QVBoxLayout(self)
            error_label = QLabel("ليس لديك صلاحية لعرض هذا التقرير.")
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            error_label.setStyleSheet("color: red; font-size: 16px;")
            error_layout.addWidget(error_label)
            self.setEnabled(False)
            return
            
        self._setup_ui()

    def _check_permissions(self):
        if self.user_id is None or not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW_TRIAL_BALANCE):
            self.is_usable = False
            
    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        
        # --- Filter Controls ---
        controls_group = QGroupBox("خيارات التقرير")
        controls_layout = QHBoxLayout(controls_group)
        
        form_layout = QFormLayout()
        self.start_date_edit = QDateEdit(QDate.currentDate().addMonths(-1))
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDisplayFormat("yyyy-MM-dd")
        form_layout.addRow("من تاريخ:", self.start_date_edit)
        
        self.end_date_edit = QDateEdit(QDate.currentDate())
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDisplayFormat("yyyy-MM-dd")
        form_layout.addRow("إلى تاريخ:", self.end_date_edit)
        
        controls_layout.addLayout(form_layout)
        controls_layout.addStretch()

        buttons_layout = QVBoxLayout()
        self.generate_button = QPushButton("توليد التقرير")
        icon_path = os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'reporting.png')
        if os.path.exists(icon_path):
            self.generate_button.setIcon(QIcon(icon_path))
        self.generate_button.clicked.connect(self._generate_report)
        
        self.print_button = QPushButton("طباعة")
        print_icon_path = os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'print.png')
        if os.path.exists(print_icon_path):
            self.print_button.setIcon(QIcon(print_icon_path))
        self.print_button.clicked.connect(self.print_report)

        buttons_layout.addWidget(self.generate_button)
        buttons_layout.addWidget(self.print_button)
        buttons_layout.addStretch()
        controls_layout.addLayout(buttons_layout)

        main_layout.addWidget(controls_group)

        # --- Report Display Area ---
        report_display_group = QGroupBox("ميزان المراجعة")
        report_layout = QVBoxLayout(report_display_group)

        self.trial_balance_table = QTableWidget()
        self.trial_balance_table.setColumnCount(6)
        self.trial_balance_table.setHorizontalHeaderLabels([
            "كود الحساب", "اسم الحساب", "رصيد افتتاحي", "حركة مدين", "حركة دائن", "رصيد نهائي"
        ])
        
        header = self.trial_balance_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)

        self.trial_balance_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.trial_balance_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        report_layout.addWidget(self.trial_balance_table)

        self.totals_table = QTableWidget()
        self.totals_table.setRowCount(1)
        self.totals_table.setColumnCount(6)
        self.totals_table.horizontalHeader().setVisible(False)
        self.totals_table.verticalHeader().setVisible(False)
        self.totals_table.setFixedHeight(40)
        
        self.trial_balance_table.horizontalHeader().sectionResized.connect(
            lambda index, oldSize, newSize: self.totals_table.setColumnWidth(index, newSize)
        )
        report_layout.addWidget(self.totals_table)
        main_layout.addWidget(report_display_group)
        self._clear_report()
        
        self._generate_report() # Load initial report

    def _set_error(self, message):
        self._last_error = message
        if message:
            print(f"TrialBalanceReportWidget Error: {message}")

    def _get_last_error(self):
        err = self._last_error
        self._last_error = None
        return err
        
    def get_filters(self):
        return {
            "start_date": self.start_date_edit.date().toString("yyyy-MM-dd"),
            "end_date": self.end_date_edit.date().toString("yyyy-MM-dd")
        }

    def _generate_report(self):
        filters = self.get_filters()
        self._clear_report()

        report_data = self.gl_manager.get_detailed_trial_balance(filters['start_date'], filters['end_date'])
        
        if report_data is None:
            QMessageBox.critical(self, "خطأ", f"فشل في جلب بيانات التقرير: {self.gl_manager.get_last_error()}")
            return
            
        if not report_data:
            QMessageBox.information(self, "لا توجد بيانات", "لم يتم العثور على حركات في الفترة المحددة.")
            return

        self.trial_balance_table.setRowCount(len(report_data))
        
        total_ob, total_mov_debit, total_mov_credit, total_cb = 0.0, 0.0, 0.0, 0.0

        for row_idx, entry in enumerate(report_data):
            total_ob += entry['opening_balance']
            total_mov_debit += entry['movement_debit']
            total_mov_credit += entry['movement_credit']
            total_cb += entry['closing_balance']

            self.trial_balance_table.setItem(row_idx, 0, QTableWidgetItem(entry['account_code']))
            self.trial_balance_table.setItem(row_idx, 1, QTableWidgetItem(entry['account_name']))
            
            def create_num_item(value):
                item = QTableWidgetItem(f"{value:,.2f}")
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if value < 0: item.setForeground(QColor("red"))
                return item

            self.trial_balance_table.setItem(row_idx, 2, create_num_item(entry['opening_balance']))
            self.trial_balance_table.setItem(row_idx, 3, create_num_item(entry['movement_debit']))
            self.trial_balance_table.setItem(row_idx, 4, create_num_item(entry['movement_credit']))
            self.trial_balance_table.setItem(row_idx, 5, create_num_item(entry['closing_balance']))

        self.trial_balance_table.resizeColumnsToContents()
        self._update_totals(total_ob, total_mov_debit, total_mov_credit, total_cb)

    def _update_totals(self, ob, mov_d, mov_c, cb):
        bold_font = QFont(); bold_font.setBold(True)

        def create_total_item(value, is_balanced_check=False, other_val=0):
            item = QTableWidgetItem(f"{value:,.2f}")
            item.setFont(bold_font)
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if is_balanced_check:
                if abs(value - other_val) > 0.01:
                    item.setForeground(QColor("red"))
                else:
                    item.setForeground(QColor("green"))
            return item

        total_label_item = QTableWidgetItem("الإجماليات")
        total_label_item.setFont(bold_font)
        
        self.totals_table.setItem(0, 1, total_label_item)
        self.totals_table.setItem(0, 2, create_total_item(ob))
        self.totals_table.setItem(0, 3, create_total_item(mov_d, True, mov_c))
        self.totals_table.setItem(0, 4, create_total_item(mov_c, True, mov_d))
        self.totals_table.setItem(0, 5, create_total_item(cb))
        
    def _clear_report(self):
        self.trial_balance_table.setRowCount(0)
        self._update_totals(0, 0, 0, 0)
        
    def handle_pdf_generation(self, pdf_generator_func, filters):
        """Generic handler for creating and showing a PDF report."""
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = pdf_generator_func(filters)
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path and os.path.exists(file_path):
                # Ask user where to save the file, suggesting a name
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
        """Handles the print button click for the trial balance report."""
        if self.trial_balance_table.rowCount() == 0:
            QMessageBox.information(self, "معلومات", "لا توجد بيانات للطباعة. يرجى توليد التقرير أولاً.")
            return
        
        filters = self.get_filters()
        self.handle_pdf_generation(self.gl_manager.generate_trial_balance_report_pdf, filters)