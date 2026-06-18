# ui/general_ledger/accounting_periods_widget.py

import os
import sys
from datetime import datetime, date

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QDateEdit, QScrollArea, QAbstractItemView, QFrame, QGroupBox, QDialog,
    QDialogButtonBox, QTextEdit, QApplication, QMainWindow
)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QColor, QFont, QIcon


def resource_path(relative_path):
    """
    Get absolute path to resource, works for dev and for PyInstaller.
    """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        # Not running in a bundle, so the path is relative to the script
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

CURRENT_FILE_PATH = os.path.abspath(__file__)
UI_GL_DIR = os.path.dirname(CURRENT_FILE_PATH)
UI_DIR = os.path.dirname(UI_GL_DIR)
PROJECT_ROOT_DIR = os.path.dirname(UI_DIR)

if PROJECT_ROOT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_ROOT_DIR)

from modules.general_ledger.gl_manager import GeneralLedgerManager
from core.session_manager import SessionManager
from core.auth_manager import AuthManager
from ui.general_ledger.add_edit_period_dialog import AddEditPeriodDialog

class AccountingPeriodsWidget(QWidget):
    PERMISSION_VIEW_PERIODS = "gl.periods.view"
    PERMISSION_MANAGE_PERIODS = "gl.periods.manage"

    def __init__(self, auth_manager=None, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager if auth_manager else AuthManager()
        self.user_id = SessionManager.get_current_user_id() 
        self.gl_manager = GeneralLedgerManager()
        self._last_error = None

        self.init_ui()
        self.load_periods()
        self._apply_permissions()

    def _set_error(self, message):
        self._last_error = message
        print(f"AccountingPeriodsWidget Error: {message}")

    def get_last_error(self):
        err = self._last_error
        self._last_error = None
        return err

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        self.setWindowTitle("إدارة الفترات المحاسبية")

        buttons_layout = QHBoxLayout()
        self.add_period_btn = QPushButton("إضافة فترة")
        self.add_period_btn.setIcon(QIcon(resource_path("assets/icons/add.png")))
        self.add_period_btn.clicked.connect(self._add_period)
        
        self.edit_period_btn = QPushButton("تعديل فترة")
        self.edit_period_btn.setIcon(QIcon(resource_path("assets/icons/edit.png")))
        self.edit_period_btn.clicked.connect(self._edit_period)
        
        self.open_period_btn = QPushButton("فتح فترة")
        self.open_period_btn.setIcon(QIcon(resource_path("assets/icons/open.png")))
        self.open_period_btn.clicked.connect(self._open_selected_period)
        
        self.close_period_btn = QPushButton("إغلاق فترة")
        self.close_period_btn.setIcon(QIcon(resource_path("assets/icons/close.png")))
        self.close_period_btn.clicked.connect(self._close_selected_period)
        
        self.archive_period_btn = QPushButton("أرشفة فترة")
        self.archive_period_btn.setIcon(QIcon(resource_path("assets/icons/archive.png")))
        self.archive_period_btn.clicked.connect(self._archive_selected_period)
        
        buttons_layout.addWidget(self.add_period_btn)
        buttons_layout.addWidget(self.edit_period_btn)
        buttons_layout.addWidget(self.open_period_btn)
        buttons_layout.addWidget(self.close_period_btn)
        buttons_layout.addWidget(self.archive_period_btn)
        buttons_layout.addStretch()

        main_layout.addLayout(buttons_layout)

        self.accounting_periods_table = QTableWidget()
        self.accounting_periods_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.accounting_periods_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.accounting_periods_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

        column_headers = ["المعرف", "اسم الفترة", "تاريخ البدء", "تاريخ الانتهاء", "الحالة", "الوصف"]
        self.accounting_periods_table.setColumnCount(len(column_headers))
        self.accounting_periods_table.setHorizontalHeaderLabels(column_headers)
        
        self.accounting_periods_table.setSortingEnabled(True)

        # --- بداية التعديل: تحسين مقاسات أعمدة الجدول ---
        header = self.accounting_periods_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents) # ID
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)     # Period Name
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)     # Start Date
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)     # End Date
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # Status
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)         # Description
        self.accounting_periods_table.hideColumn(0) # Hide ID column
        # --- نهاية التعديل ---

        main_layout.addWidget(self.accounting_periods_table)

    def _apply_permissions(self):
        can_view = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW_PERIODS)
        can_manage = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE_PERIODS)

        self.add_period_btn.setEnabled(can_manage)
        self.edit_period_btn.setEnabled(can_manage)
        self.open_period_btn.setEnabled(can_manage)
        self.close_period_btn.setEnabled(can_manage)
        self.archive_period_btn.setEnabled(can_manage)
        self.accounting_periods_table.setVisible(can_view)

        if not can_view:
            self.setEnabled(False) # Disable the whole widget if no view permission
        
        if not can_manage:
            try:
                self.accounting_periods_table.doubleClicked.disconnect() 
            except TypeError:
                pass

    def load_periods(self):
        """يحمل قائمة الفترات المحاسبية ويعرضها في الجدول."""
        self.accounting_periods_table.setSortingEnabled(False) # Disable sorting during load
        self.accounting_periods_table.setRowCount(0)
        
        periods = self.gl_manager.get_all_accounting_periods()
        if periods:
            self.accounting_periods_table.setRowCount(len(periods))
            for row_idx, period in enumerate(periods):
                self.accounting_periods_table.setItem(row_idx, 0, QTableWidgetItem(str(period['id'])))
                self.accounting_periods_table.setItem(row_idx, 1, QTableWidgetItem(period['period_name']))
                self.accounting_periods_table.setItem(row_idx, 2, QTableWidgetItem(period['start_date']))
                self.accounting_periods_table.setItem(row_idx, 3, QTableWidgetItem(period['end_date']))
                
                status_value = period['status']
                status_text, status_color = self.get_status_display(status_value)
                
                status_item = QTableWidgetItem(status_text)
                status_item.setForeground(status_color)
                status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.accounting_periods_table.setItem(row_idx, 4, status_item) 

                self.accounting_periods_table.setItem(row_idx, 5, QTableWidgetItem(period['description']))
        
        self.accounting_periods_table.setSortingEnabled(True)

    def get_status_display(self, status_value):
        if status_value == "Open":
            return "مفتوحة", QColor("green")
        elif status_value == "Closed":
            return "مغلقة", QColor("red")
        elif status_value == "Archived":
            return "مؤرشفة", QColor("blue")
        else:
            return status_value, QColor("orange")


    def _get_selected_period_data(self):
        selected_rows = self.accounting_periods_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تحديد", "الرجاء تحديد فترة أولاً.")
            return None

        row_idx = selected_rows[0].row()
        period_id_item = self.accounting_periods_table.item(row_idx, 0)
        if period_id_item is None:
            QMessageBox.critical(self, "خطأ", "لم يتم العثور على معرف الفترة المحددة.")
            return None
        
        try:
            period_id = int(period_id_item.text())
        except ValueError:
            QMessageBox.critical(self, "خطأ", "معرف الفترة غير صالح.")
            return None

        period_data = self.gl_manager.get_accounting_period(period_id)
        
        if not period_data:
            QMessageBox.critical(self, "خطأ", "لم يتم العثور على بيانات الفترة.")
            self._set_error(self.gl_manager.get_last_error())
            return None
            
        return period_data

    def _open_selected_period(self):
        period_data = self._get_selected_period_data()
        if not period_data: return

        if period_data['status'] == 'Closed':
            reply = QMessageBox.question(self, "تأكيد الفتح",
                                         f"هل أنت متأكد أنك تريد فتح الفترة '{period_data['period_name']}'؟",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                success, msg = self.gl_manager.open_accounting_period(period_data['id'], self.user_id)
                if success:
                    QMessageBox.information(self, "نجاح", msg)
                    self.load_periods()
                else:
                    QMessageBox.critical(self, "خطأ", msg)
        elif period_data['status'] == 'Open':
            QMessageBox.information(self, "حالة الفترة", "الفترة مفتوحة بالفعل.")
        elif period_data['status'] == 'Archived':
            QMessageBox.warning(self, "حالة الفترة", "لا يمكن فتح الفترات المؤرشفة.")

    def _close_selected_period(self):
        period_data = self._get_selected_period_data()
        if not period_data: return

        if period_data['status'] == 'Open':
            reply = QMessageBox.question(self, "تأكيد الإغلاق", 
                                         f"هل أنت متأكد أنك تريد إغلاق الفترة '{period_data['period_name']}'؟\nهذا الإجراء لا يمكن التراجع عنه بسهولة.",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                success, msg = self.gl_manager.close_accounting_period(period_data['id'], self.user_id)
                if success:
                    QMessageBox.information(self, "نجاح", msg)
                    self.load_periods()
                else:
                    QMessageBox.critical(self, "خطأ", msg)
        elif period_data['status'] == 'Closed':
            QMessageBox.information(self, "حالة الفترة", "الفترة مغلقة بالفعل.")
        elif period_data['status'] == 'Archived':
            QMessageBox.warning(self, "حالة الفترة", "الفترة مؤرشفة بالفعل ولا يمكن إغلاقها.")

    def _archive_selected_period(self):
        period_data = self._get_selected_period_data()
        if not period_data: return

        if period_data['status'] == 'Closed':
            reply = QMessageBox.question(self, "تأكيد الأرشفة",
                                         f"هل أنت متأكد أنك تريد أرشفة الفترة '{period_data['period_name']}'؟",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                success, msg = self.gl_manager.archive_accounting_period(period_data['id'], self.user_id)
                if success:
                    QMessageBox.information(self, "نجاح", msg)
                    self.load_periods()
                else:
                    QMessageBox.critical(self, "خطأ", msg)
        elif period_data['status'] == 'Archived':
            QMessageBox.information(self, "حالة الفترة", "الفترة مؤرشفة بالفعل.")
        else:
            QMessageBox.warning(self, "حالة الفترة", "يمكن فقط أرشفة الفترات المغلقة.")

    def _edit_period(self):
        period_data = self._get_selected_period_data()
        if not period_data: return

        if period_data['status'] != 'Open':
            status_text, _ = self.get_status_display(period_data['status'])
            QMessageBox.warning(self, "تعديل", f"لا يمكن تعديل الفترة لأن حالتها '{status_text}'.\nيجب أن تكون الفترة مفتوحة للسماح بالتعديلات.")
            return

        dialog = AddEditPeriodDialog(self.gl_manager, self, period_data=period_data)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated_data = dialog.get_period_data()
            success, msg = self.gl_manager.update_accounting_period(
                period_id=period_data['id'], 
                period_name=updated_data['period_name'], 
                start_date=updated_data['start_date'], 
                end_date=updated_data['end_date'], 
                description=updated_data.get('notes', ''),
                status='Open' # Status remains open on edit
            )
            if success:
                QMessageBox.information(self, "نجاح", "تم تعديل الفترة بنجاح.")
                self.load_periods()
            else:
                QMessageBox.critical(self, "خطأ", f"فشل تعديل الفترة: {msg}")
                self._set_error(msg)

    def _add_period(self):
        dialog = AddEditPeriodDialog(self.gl_manager, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            period_data = dialog.get_period_data()
            
            success, result_message = self.gl_manager.add_accounting_period(
                period_name=period_data['period_name'],
                start_date=period_data['start_date'],
                end_date=period_data['end_date'],
                description=period_data.get('notes', ''),
                status="Open" # New periods are always open
            )

            if success:
                QMessageBox.information(self, "نجاح", f"تمت إضافة الفترة المحاسبية بنجاح.")
                self.load_periods()
            else:
                QMessageBox.critical(self, "خطأ", f"فشل إضافة الفترة: {result_message}")
                self._set_error(result_message)