# ui/general_ledger/add_edit_period_dialog.py

import os
import sys
from datetime import datetime, date

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QDateEdit, QPushButton, QDialogButtonBox, QMessageBox, QTextEdit
)
from PyQt6.QtCore import Qt, QDate

CURRENT_FILE_PATH = os.path.abspath(__file__)
UI_GL_DIR = os.path.dirname(CURRENT_FILE_PATH)
UI_DIR = os.path.dirname(UI_GL_DIR)
PROJECT_ROOT_DIR = os.path.dirname(UI_DIR)

if PROJECT_ROOT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_ROOT_DIR)

from modules.general_ledger.gl_manager import GeneralLedgerManager

class AddEditPeriodDialog(QDialog):
    def __init__(self, gl_manager: GeneralLedgerManager, parent=None, period_data=None):
        super().__init__(parent)
        self.gl_manager = gl_manager
        self.period_data = period_data
        self.setWindowTitle("إضافة فترة محاسبية جديدة" if period_data is None else "تعديل فترة محاسبية")
        self.setMinimumWidth(450) # Use minimum width instead of fixed size
        self.init_ui()
        if self.period_data:
            self._load_period_data()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        form_layout = QFormLayout()
        form_layout.setContentsMargins(15, 15, 15, 15)
        form_layout.setSpacing(15)

        self.period_name_input = QLineEdit()
        self.period_name_input.setPlaceholderText("مثال: الربع الأول 2024")
        form_layout.addRow("اسم الفترة:", self.period_name_input)

        self.start_date_input = QDateEdit(calendarPopup=True)
        self.start_date_input.setMinimumDate(QDate(2000, 1, 1))
        self.start_date_input.setDate(QDate.currentDate())
        self.start_date_input.setDisplayFormat("yyyy-MM-dd")
        form_layout.addRow("تاريخ البدء:", self.start_date_input)

        self.end_date_input = QDateEdit(calendarPopup=True)
        self.end_date_input.setMinimumDate(QDate(2000, 1, 1))
        self.end_date_input.setDate(QDate.currentDate().addMonths(3).addDays(-1)) # Default to end of a quarter
        self.end_date_input.setDisplayFormat("yyyy-MM-dd")
        form_layout.addRow("تاريخ الانتهاء:", self.end_date_input)

        self.notes_input = QTextEdit()
        self.notes_input.setPlaceholderText("ملاحظات حول الفترة (اختياري)")
        self.notes_input.setFixedHeight(70)
        form_layout.addRow("الملاحظات:", self.notes_input)

        main_layout.addLayout(form_layout)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.accepted.connect(self._validate_and_accept)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)

    def _load_period_data(self):
        """Loads existing period data into the form fields."""
        self.period_name_input.setText(self.period_data.get('period_name', ''))
        
        start_date_str = self.period_data.get('start_date')
        if start_date_str:
            self.start_date_input.setDate(QDate.fromString(start_date_str, "yyyy-MM-dd"))
        
        end_date_str = self.period_data.get('end_date')
        if end_date_str:
            self.end_date_input.setDate(QDate.fromString(end_date_str, "yyyy-MM-dd"))

        self.notes_input.setText(self.period_data.get('description', ''))

    def _validate_and_accept(self):
        period_name = self.period_name_input.text().strip()
        start_date = self.start_date_input.date()
        end_date = self.end_date_input.date()

        if not period_name:
            QMessageBox.warning(self, "خطأ في الإدخال", "الرجاء إدخال اسم الفترة.")
            self.period_name_input.setFocus()
            return

        if start_date >= end_date:
            QMessageBox.warning(self, "خطأ التاريخ", "تاريخ البدء يجب أن يكون قبل تاريخ الانتهاء.")
            self.start_date_input.setFocus()
            return
        
        start_date_str = start_date.toString("yyyy-MM-dd")
        end_date_str = end_date.toString("yyyy-MM-dd")
        
        exclude_id = self.period_data['id'] if self.period_data else None
        overlapping_periods = self.gl_manager.get_overlapping_accounting_periods(
            start_date_str, end_date_str, exclude_period_id=exclude_id
        )
        if overlapping_periods:
            overlap_names = [p['period_name'] for p in overlapping_periods]
            QMessageBox.critical(self, "خطأ التداخل", 
                                 f"الفترة المدخلة تتداخل مع فترات موجودة:\n{', '.join(overlap_names)}")
            return

        self.accept()

    def get_period_data(self):
        """Returns a dictionary of the entered period data."""
        return {
            'period_name': self.period_name_input.text().strip(),
            'start_date': self.start_date_input.date().toString("yyyy-MM-dd"),
            'end_date': self.end_date_input.date().toString("yyyy-MM-dd"),
            'notes': self.notes_input.toPlainText().strip()
        }