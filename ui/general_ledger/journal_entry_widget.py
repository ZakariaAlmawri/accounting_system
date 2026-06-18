# ui/general_ledger/journal_entry_widget.py

import os
import sys
from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QCheckBox,
    QGroupBox, QHeaderView, QAbstractItemView, QApplication, QDateEdit,
    QTextEdit, QDoubleSpinBox, QAbstractSpinBox, QScrollArea, QDialog, QDialogButtonBox,
    QCompleter # <-- بداية التعديل: إضافة استيراد QCompleter
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal
from PyQt6.QtGui import QIcon, QFont, QColor, QDoubleValidator

# --- Adjust sys.path to allow imports from the project root ---
CURRENT_FILE_PATH = os.path.abspath(__file__)
JOURNAL_ENTRY_WIDGET_UI_DIR = os.path.dirname(CURRENT_FILE_PATH) # .../ui/general_ledger
UI_DIR = os.path.dirname(JOURNAL_ENTRY_WIDGET_UI_DIR)             # .../ui
PROJECT_ROOT_DIR = os.path.dirname(UI_DIR)                       # .../accounting_system

if PROJECT_ROOT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_ROOT_DIR)
    # print(f"JOURNAL_ENTRY_WIDGET: Added to sys.path: {PROJECT_ROOT_DIR}")
# --- End of sys.path adjustment ---

from modules.general_ledger.journal_manager import JournalManager
from core.accounting_data import AccountingData
from core.session_manager import SessionManager
from core.auth_manager import AuthManager # سنحتاجها للتحقق من الصلاحيات
from modules.general_ledger.gl_manager import GeneralLedgerManager


class JournalEntryWidget(QWidget):
    """
    واجهة إدخال القيود اليومية.
    تسمح للمستخدم بإضافة رأس قيد وبنود متعددة (مدين/دائن).
    """

    # الصلاحيات المطلوبة لهذه الواجهة
    PERMISSION_ADD_JOURNAL = "gl.journal.add"
    PERMISSION_VIEW_JOURNALS = "gl.journal.view"
    PERMISSION_EDIT_JOURNAL = "gl.journal.edit" # صلاحية جديدة للتعديل
    journal_saved = pyqtSignal(int)

    # يمكن إضافة صلاحيات للتعديل والحذف لاحقًا

    def __init__(self, journal_manager: JournalManager, auth_manager: AuthManager, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.journal_manager = journal_manager
        self.user_id = SessionManager.get_current_user_id()
        self.accounting_data = AccountingData()
        self.all_accounts = {} 
        self.all_account_names = [] 
        self.account_name_to_id = {}
        self._last_error = None
        self._load_accounts()
        self.edit_mode = False
        self.current_journal_id = None
        self.setWindowTitle("إدخال / تعديل قيد يومية")
        self._init_ui()
        self._apply_permissions()
        self._update_total_debit_credit()
    def _set_error(self, message):
        self._last_error = message
        print(f"JournalEntryWidget Error: {message}")

    def get_last_error(self):
        err = self._last_error
        self._last_error = None # مسح الخطأ بعد قراءته
        return err
    

    def _load_accounts(self):
        accounts = self.accounting_data.get_all_accounts()
        linkable_accounts = []
        if accounts:
            all_parent_ids = {acc['parent_account_id'] for acc in accounts if acc['parent_account_id'] is not None}
            linkable_accounts = [acc for acc in accounts if acc['id'] not in all_parent_ids]

        if linkable_accounts:
            for acc in linkable_accounts:
                self.all_accounts[acc['id']] = acc
                display_name = f"{acc['account_code']} - {acc['account_name']}"
                self.all_account_names.append(display_name)
                self.account_name_to_id[display_name] = acc['id']
            self.all_account_names.sort()
        else:
            QMessageBox.warning(self, "خطأ", "لم يتم تحميل دليل الحسابات القابلة للربط بنجاح.")
            self._set_error("Failed to load linkable chart of accounts.")


    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # --- قسم رأس القيد ---
        header_group_box = QGroupBox("بيانات رأس القيد")
        header_layout = QFormLayout()
        header_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        header_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

        self.journal_number_label = QLabel("رقم القيد:") # لعرض رقم القيد في وضع التعديل
        self.journal_number_value = QLabel("-") # القيمة ستكون للقراءة فقط
        self.journal_number_value.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        header_layout.addRow(self.journal_number_label, self.journal_number_value)
        self.journal_number_label.setVisible(False) # إخفاؤه في وضع الإضافة
        self.journal_number_value.setVisible(False)


        self.entry_date_input = QDateEdit(self)
        self.entry_date_input.setDate(QDate.currentDate())
        self.entry_date_input.setCalendarPopup(True)
        self.entry_date_input.setDisplayFormat("yyyy-MM-dd")
        header_layout.addRow(QLabel("تاريخ القيد:"), self.entry_date_input)

        self.description_input = QTextEdit(self)
        self.description_input.setPlaceholderText("وصف عام للقيد اليومية...")
        self.description_input.setFixedHeight(60)
        header_layout.addRow(QLabel("الوصف العام:"), self.description_input)
        
        header_group_box.setLayout(header_layout)
        main_layout.addWidget(header_group_box)

        # --- قسم بنود القيد ---
        items_group_box = QGroupBox("بنود القيد")
        items_layout = QVBoxLayout()

        self.items_table = QTableWidget()
        self.items_table.setColumnCount(5)
        self.items_table.setHorizontalHeaderLabels(["الحساب", "الوصف", "مدين", "دائن", "إجراء"])
        self.items_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.items_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.items_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        self.items_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        self.items_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.items_table.setColumnWidth(2, 120)
        self.items_table.setColumnWidth(3, 120)
        self.items_table.setColumnWidth(4, 60)

        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)

        items_layout.addWidget(self.items_table)
        
        items_buttons_layout = QHBoxLayout()
        self.add_item_button = QPushButton("إضافة بند")
        if os.path.exists(os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'add.png')):
            self.add_item_button.setIcon(QIcon(os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'add.png')))
        self.add_item_button.clicked.connect(self._add_journal_item_row)
        items_buttons_layout.addWidget(self.add_item_button)
        items_buttons_layout.addStretch(1)
        
        items_layout.addLayout(items_buttons_layout)
        items_group_box.setLayout(items_layout)
        main_layout.addWidget(items_group_box)

        # --- قسم المجاميع ---
        totals_group_box = QGroupBox("ملخص القيد")
        totals_layout = QGridLayout()
        self.total_debit_label = QLabel("إجمالي المدين:")
        self.total_debit_value = QLabel("0.00")
        self.total_debit_value.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.total_debit_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        totals_layout.addWidget(self.total_debit_label, 0, 0)
        totals_layout.addWidget(self.total_debit_value, 0, 1)

        self.total_credit_label = QLabel("إجمالي الدائن:")
        self.total_credit_value = QLabel("0.00")
        self.total_credit_value.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.total_credit_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        totals_layout.addWidget(self.total_credit_label, 1, 0)
        totals_layout.addWidget(self.total_credit_value, 1, 1)

        self.balance_label = QLabel("الفرق:")
        self.balance_value = QLabel("0.00")
        self.balance_value.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.balance_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        totals_layout.addWidget(self.balance_label, 2, 0)
        totals_layout.addWidget(self.balance_value, 2, 1)

        totals_layout.setColumnStretch(1, 1) 
        totals_group_box.setLayout(totals_layout)
        main_layout.addWidget(totals_group_box)
        
        # --- أزرار الحفظ والإلغاء ---
        action_buttons_layout = QHBoxLayout()
        self.save_button = QPushButton("حفظ القيد") 
        if os.path.exists(os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'save.png')):
            self.save_button.setIcon(QIcon(os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'save.png')))
        self.save_button.clicked.connect(self._save_journal_entry)
        
        self.clear_button = QPushButton("مسح / جديد")
        if os.path.exists(os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'clear.png')):
            self.clear_button.setIcon(QIcon(os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'clear.png')))
        self.clear_button.clicked.connect(self._clear_form)
        
        action_buttons_layout.addStretch(1)
        action_buttons_layout.addWidget(self.save_button)
        action_buttons_layout.addWidget(self.clear_button)
        action_buttons_layout.addStretch(1)
        main_layout.addLayout(action_buttons_layout)
        
        self._add_initial_rows()

    def _add_initial_rows(self):
        """يضيف صفين فارغين افتراضيًا إذا لم يكن هناك صفوف."""
        if self.items_table.rowCount() == 0:
            self._add_journal_item_row()
            self._add_journal_item_row()



    def _add_journal_item_row(self):
        row_position = self.items_table.rowCount()
        self.items_table.insertRow(row_position)
        account_combo = QComboBox(self)
        account_combo.setEditable(True)
        account_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        
        # --- بداية التعديل: تصحيح استدعاء setCompletionMode ---
        account_combo.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        # --- نهاية التعديل ---
        
        account_combo.addItems(["", *self.all_account_names])
        self.items_table.setCellWidget(row_position, 0, account_combo)

        # عمود الوصف (QLineEdit)
        description_line = QLineEdit(self)
        description_line.setPlaceholderText("وصف سطر القيد")
        self.items_table.setCellWidget(row_position, 1, description_line)

        # عمود المدين (QDoubleSpinBox)
        debit_spinbox = QDoubleSpinBox(self)
        debit_spinbox.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        debit_spinbox.setRange(0.00, 999999999.99)
        debit_spinbox.setDecimals(2)
        debit_spinbox.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.items_table.setCellWidget(row_position, 2, debit_spinbox)

        # عمود الدائن (QDoubleSpinBox)
        credit_spinbox = QDoubleSpinBox(self)
        credit_spinbox.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        credit_spinbox.setRange(0.00, 999999999.99)
        credit_spinbox.setDecimals(2)
        credit_spinbox.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.items_table.setCellWidget(row_position, 3, credit_spinbox)

        # زر الحذف
        delete_button = QPushButton()
        delete_icon_path = os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'delete.png')
        if os.path.exists(delete_icon_path):
            delete_button.setIcon(QIcon(delete_icon_path))
        else:
            delete_button.setText("X")
        delete_button.setFixedSize(30, 30)
        delete_button.clicked.connect(lambda: self._delete_journal_item_row(delete_button))
        self.items_table.setCellWidget(row_position, 4, delete_button)

        # ربط قيم المدين/الدائن في نفس السطر
        debit_spinbox.valueChanged.connect(lambda val, csb=credit_spinbox: self._on_debit_credit_change(val, csb, is_debit=True))
        credit_spinbox.valueChanged.connect(lambda val, dsb=debit_spinbox: self._on_debit_credit_change(val, dsb, is_debit=False))
        # ربط التحديث الإجمالي
        debit_spinbox.valueChanged.connect(self._update_total_debit_credit)
        credit_spinbox.valueChanged.connect(self._update_total_debit_credit)

    def _on_debit_credit_change(self, value, other_spinbox, is_debit):
        """عندما تتغير قيمة المدين، تصفر الدائن، والعكس."""
        if value > 0:
            other_spinbox.blockSignals(True)
            other_spinbox.setValue(0.0)
            other_spinbox.blockSignals(False)

    def _delete_journal_item_row(self, button):
        """يحذف صفًا من بنود القيد من الجدول."""
        if self.items_table.rowCount() <= 2:
            QMessageBox.warning(self, "تحذير", "يجب أن يحتوي القيد على بندين على الأقل.")
            return
        
        # Find the row of the button that was clicked
        button_index = self.items_table.indexAt(button.pos())
        if button_index.isValid():
            self.items_table.removeRow(button_index.row())
            self._update_total_debit_credit()

    def _update_total_debit_credit(self):
        """
        يحسب ويحدث إجمالي المدين والدائن والفرق.
        """
        total_debit = 0.0
        total_credit = 0.0

        for row in range(self.items_table.rowCount()):
            debit_spinbox = self.items_table.cellWidget(row, 2)
            credit_spinbox = self.items_table.cellWidget(row, 3)

            if debit_spinbox:
                total_debit += debit_spinbox.value()
            if credit_spinbox:
                total_credit += credit_spinbox.value()

        self.total_debit_value.setText(f"{total_debit:,.2f}")
        self.total_credit_value.setText(f"{total_credit:,.2f}")

        balance = total_debit - total_credit
        self.balance_value.setText(f"{balance:,.2f}")

        if abs(balance) < 0.01:
            self.balance_value.setStyleSheet("color: green; font-weight: bold;")
        else:
            self.balance_value.setStyleSheet("color: red; font-weight: bold;")


    def _save_journal_entry(self):
        if self.edit_mode:
            if not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_EDIT_JOURNAL):
                QMessageBox.warning(self, "صلاحيات", "ليس لديك صلاحية لتعديل قيود يومية.")
                return
        else:
            if not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_ADD_JOURNAL):
                QMessageBox.warning(self, "صلاحيات", "ليس لديك صلاحية لإضافة قيود يومية.")
                return

        journal_date = self.entry_date_input.date().toString("yyyy-MM-dd")
        description = self.description_input.toPlainText().strip()

        if not description:
            QMessageBox.warning(self, "إدخال غير مكتمل", "الرجاء إدخال وصف عام للقيد.")
            return
        
        gl_manager = GeneralLedgerManager()
        period = gl_manager.get_accounting_period_by_date(journal_date)

        if not period:
            QMessageBox.critical(self, "خطأ في الفترة", f"لا توجد فترة محاسبية معرفة للتاريخ {journal_date}.")
            return
        
        if period['status'] != 'Open':
            QMessageBox.critical(self, "فترة مغلقة", f"الفترة المحاسبية للتاريخ {journal_date} مغلقة ولا يمكن الحفظ فيها.")
            return

        journal_items = []
        total_debit_check = 0.0
        total_credit_check = 0.0

        for row in range(self.items_table.rowCount()):
            account_combo = self.items_table.cellWidget(row, 0)
            description_line = self.items_table.cellWidget(row, 1)
            debit_spinbox = self.items_table.cellWidget(row, 2)
            credit_spinbox = self.items_table.cellWidget(row, 3)
            
            debit = debit_spinbox.value()
            credit = credit_spinbox.value()

            if account_combo.currentText() == "" and debit == 0 and credit == 0:
                continue

            selected_account_name = account_combo.currentText()
            account_id = self.account_name_to_id.get(selected_account_name)
            line_description = description_line.text().strip()

            if not account_id:
                QMessageBox.warning(self, "إدخال غير مكتمل", f"الرجاء اختيار حساب في السطر {row + 1}.")
                return
            
            if debit == 0 and credit == 0:
                QMessageBox.warning(self, "إدخال غير مكتمل", f"الرجاء إدخال مبلغ مدين أو دائن في السطر {row + 1}.")
                return

            if debit > 0 and credit > 0:
                QMessageBox.warning(self, "خطأ في البند", f"لا يمكن أن يكون هناك مبلغ في خانتي المدين والدائن في نفس السطر {row + 1}.")
                return

            journal_items.append({
                'account_id': account_id,
                'debit': debit,
                'credit': credit,
                'line_description': line_description
            })
            total_debit_check += debit
            total_credit_check += credit

        if not journal_items or len(journal_items) < 2:
            QMessageBox.warning(self, "إدخال غير مكتمل", "يجب أن يحتوي القيد على بندين على الأقل.")
            return

        if abs(total_debit_check - total_credit_check) > 0.01:
            QMessageBox.warning(self, "خطأ في التوازن", "إجمالي المدين لا يساوي إجمالي الدائن. يرجى تصحيح القيد.")
            return

        action_word = "تعديل" if self.edit_mode else "حفظ"
        confirm = QMessageBox.question(self, f"تأكيد {action_word}", f"هل أنت متأكد من {action_word} هذا القيد؟",
                                       QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if confirm == QMessageBox.StandardButton.No:
            return

        if self.edit_mode and self.current_journal_id:
            success, result = self.journal_manager.update_journal_entry(
                journal_entry_id=self.current_journal_id,
                journal_date=journal_date,
                description=description,
                journal_items=journal_items,
                modified_by_user_id=self.user_id,
            )
            message_verb = "تعديل"
        else:
            # ---<<< بداية الإضافة: تحديد المصدر عند إنشاء قيد يدوي جديد >>>---
            success, result = self.journal_manager.add_journal_entry(
                journal_date=journal_date,
                description=description,
                journal_items=journal_items,
                created_by_user_id=self.user_id,
                source_document_type='ManualJournalEntry'  # تحديد المصدر كقيد يدوي
            )
            # ---<<< نهاية الإضافة >>>---
            message_verb = "حفظ"

        if success:
            journal_id_for_signal = self.current_journal_id if self.edit_mode else result
            final_message = f"تم {message_verb} القيد بنجاح."
            if not self.edit_mode and result:
                new_entry_details = self.journal_manager.get_journal_entry_by_id(result)
                if new_entry_details:
                    final_message += f" رقم القيد: {new_entry_details['journal_number']}"
            
            QMessageBox.information(self, "نجاح", final_message)
            self.journal_saved.emit(journal_id_for_signal)
            self._clear_form(called_explicitly=False) 
        else:
            error_message = self.journal_manager.get_last_error() or str(result)
            QMessageBox.critical(self, "خطأ", f"فشل {message_verb} القيد: {error_message}")

    def _clear_form(self, called_explicitly=True):
        """يمسح جميع حقول النموذج ويعود لوضع الإضافة."""
        self.edit_mode = False
        self.current_journal_id = None
        
        self.journal_number_label.setVisible(False)
        self.journal_number_value.setVisible(False)
        self.journal_number_value.setText("-")

        self.entry_date_input.setDate(QDate.currentDate())
        self.description_input.clear()
        
        self.items_table.setRowCount(0)
        self._add_initial_rows()
        self._update_total_debit_credit()
        
        self.save_button.setText("حفظ القيد")
        save_icon_path = os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'save.png')
        if os.path.exists(save_icon_path):
             self.save_button.setIcon(QIcon(save_icon_path))
        
        self.setWindowTitle("إدخال قيد يومية")
        if called_explicitly:
             QMessageBox.information(self, "نموذج جديد", "تم تجهيز النموذج لإدخال قيد جديد.")

    def load_journal_entry_for_edit(self, journal_id):
        """تحميل بيانات قيد موجود في الواجهة لوضع التعديل."""
        can_view = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW_JOURNALS)
        if not can_view:
            QMessageBox.warning(self, "صلاحيات", "ليس لديك صلاحية لعرض أو تعديل قيود يومية.")
            return

        entry_data = self.journal_manager.get_journal_entry_by_id(journal_id)
        if not entry_data:
            QMessageBox.critical(self, "خطأ", f"لم يتم العثور على القيد رقم: {journal_id}")
            return

        if entry_data.get('is_reversed'):
            QMessageBox.warning(self, "تنبيه", f"القيد رقم {entry_data.get('journal_number', journal_id)} تم عكسه ولا يمكن تعديله.")
            self._set_form_read_only(True)
            return
            
        if entry_data.get('is_posted'):
            QMessageBox.warning(self, "تنبيه", f"القيد رقم {entry_data.get('journal_number', journal_id)} تم ترحيله ولا يمكن تعديله.")
            self._set_form_read_only(True)
            return

        self._clear_form(called_explicitly=False)

        self.edit_mode = True
        self.current_journal_id = journal_id

        self.journal_number_value.setText(entry_data.get('journal_number', str(journal_id)))
        self.journal_number_label.setVisible(True)
        self.journal_number_value.setVisible(True)

        try:
            entry_qdate = QDate.fromString(entry_data['journal_date'], "yyyy-MM-dd")
            if entry_qdate.isValid():
                self.entry_date_input.setDate(entry_qdate)
        except Exception as e:
            print(f"Error parsing journal_date for edit: {e}")
            self.entry_date_input.setDate(QDate.currentDate())

        self.description_input.setPlainText(entry_data.get('description', ''))

        self.items_table.setRowCount(0)
        for item in entry_data.get('items', []):
            self._add_journal_item_row()
            row = self.items_table.rowCount() - 1
            
            account_combo = self.items_table.cellWidget(row, 0)
            description_line = self.items_table.cellWidget(row, 1)
            debit_spinbox = self.items_table.cellWidget(row, 2)
            credit_spinbox = self.items_table.cellWidget(row, 3)

            account_display_name = f"{item['account_code']} - {item['account_name']}"
            if account_display_name in self.account_name_to_id:
                account_combo.setCurrentText(account_display_name)
            
            description_line.setText(item.get('description', ''))
            debit_spinbox.setValue(item.get('debit_amount', 0.0))
            credit_spinbox.setValue(item.get('credit_amount', 0.0))
        
        self._add_initial_rows() 
        self._update_total_debit_credit()

        self.save_button.setText("حفظ التعديلات")
        edit_icon_path = os.path.join(PROJECT_ROOT_DIR, 'assets', 'icons', 'edit.png')
        if os.path.exists(edit_icon_path):
             self.save_button.setIcon(QIcon(edit_icon_path))
        
        self.setWindowTitle(f"تعديل القيد رقم: {entry_data.get('journal_number', journal_id)}")

        can_edit = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_EDIT_JOURNAL)
        self.save_button.setEnabled(can_edit)
        self._set_form_read_only(not can_edit)


    def _set_form_read_only(self, read_only_state):
        """يجعل حقول النموذج للقراءة فقط أو قابلة للكتابة."""
        self.entry_date_input.setReadOnly(read_only_state)
        self.description_input.setReadOnly(read_only_state)
        self.add_item_button.setEnabled(not read_only_state)
        self.save_button.setEnabled(not read_only_state)

        for row in range(self.items_table.rowCount()):
            self.items_table.cellWidget(row, 0).setEnabled(not read_only_state) # Account ComboBox
            self.items_table.cellWidget(row, 1).setReadOnly(read_only_state)    # Description LineEdit
            self.items_table.cellWidget(row, 2).setReadOnly(read_only_state)    # Debit SpinBox
            self.items_table.cellWidget(row, 3).setReadOnly(read_only_state)    # Credit SpinBox
            delete_btn = self.items_table.cellWidget(row, 4)
            if delete_btn:
                delete_btn.setEnabled(not read_only_state)



    def _apply_permissions(self):
        """تطبيق الصلاحيات على عناصر واجهة المستخدم عند الفتح الأولي."""
        can_add = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_ADD_JOURNAL)
        can_view = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW_JOURNALS)
        
        # If user can't add or view, the widget is useless.
        if not can_add and not can_view:
             self.setEnabled(False)
             return

        # In add mode, enable/disable save button based on 'add' permission.
        if not self.edit_mode:
            self.save_button.setEnabled(can_add)
            if not can_add and can_view:
                 # If user can view but not add, disable editing fields
                 self._set_form_read_only(True)


# (هذا الكود يضاف في نهاية ملف journal_entry_widget.py)

class ViewJournalEntryDialog(QDialog):
    """
    [جديد] نافذة منبثقة لعرض تفاصيل قيد يومية مرحّل (للقراءة فقط).
    """
    def __init__(self, journal_id, journal_manager, parent=None):
        super().__init__(parent)
        self.journal_id = journal_id
        self.journal_manager = journal_manager
        
        self.setWindowTitle("عرض تفاصيل القيد")
        self.setMinimumSize(750, 500)
        self.setModal(True)
        
        self._setup_ui()
        self._load_data()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        
        # 1. قسم بيانات الرأس
        header_group = QGroupBox("بيانات القيد الأساسية")
        form_layout = QFormLayout(header_group)
        
        self.number_label = QLabel()
        self.date_label = QLabel()
        self.description_label = QLabel()
        self.status_label = QLabel()
        
        form_layout.addRow("رقم القيد:", self.number_label)
        form_layout.addRow("التاريخ:", self.date_label)
        form_layout.addRow("الحالة:", self.status_label)
        form_layout.addRow("الوصف:", self.description_label)
        
        main_layout.addWidget(header_group)
        
        # 2. جدول بنود القيد
        self.lines_table = QTableWidget()
        self.lines_table.setColumnCount(5)
        self.lines_table.setHorizontalHeaderLabels(["رمز الحساب", "اسم الحساب", "الوصف", "مدين", "دائن"])
        self.lines_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.lines_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.lines_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        main_layout.addWidget(self.lines_table)

        # 3. قسم الإجماليات
        totals_layout = QHBoxLayout()
        totals_layout.addStretch()
        self.total_debit_label = QLabel("إجمالي المدين: 0.00")
        self.total_credit_label = QLabel("إجمالي الدائن: 0.00")
        font = QFont(); font.setBold(True)
        self.total_debit_label.setFont(font)
        self.total_credit_label.setFont(font)
        totals_layout.addWidget(self.total_debit_label)
        totals_layout.addSpacing(40)
        totals_layout.addWidget(self.total_credit_label)
        main_layout.addLayout(totals_layout)
        
        # 4. زر الإغلاق
        close_button = QPushButton("إغلاق")
        close_button.clicked.connect(self.accept)
        main_layout.addWidget(close_button, 0, Qt.AlignmentFlag.AlignCenter)

    def _load_data(self):
        journal_data = self.journal_manager.get_journal_entry_by_id(self.journal_id)
        
        if not journal_data:
            QMessageBox.critical(self, "خطأ", f"لم يتم العثور على القيد بالمعرف: {self.journal_id}")
            self.reject()
            return
            
        # تعبئة بيانات الرأس
        self.number_label.setText(journal_data.get('journal_number', 'N/A'))
        self.date_label.setText(journal_data.get('journal_date', 'N/A'))
        self.description_label.setText(journal_data.get('description', 'N/A'))
        self.description_label.setWordWrap(True)
        status = "مرحّل" if journal_data.get('is_posted') else "مسودة"
        if journal_data.get('is_reversed'):
            status += " (معكوس)"
        self.status_label.setText(status)
        
        # تعبئة بنود القيد
        lines = journal_data.get('items', [])
        self.lines_table.setRowCount(len(lines))
        
        total_debit = 0.0
        total_credit = 0.0
        
        for row, line in enumerate(lines):
            debit = float(line.get('debit_amount', 0.0))
            credit = float(line.get('credit_amount', 0.0))
            total_debit += debit
            total_credit += credit
            
            self.lines_table.setItem(row, 0, QTableWidgetItem(line.get('account_code', '')))
            self.lines_table.setItem(row, 1, QTableWidgetItem(line.get('account_name', '')))
            self.lines_table.setItem(row, 2, QTableWidgetItem(line.get('description', '')))
            self.lines_table.setItem(row, 3, QTableWidgetItem(f"{debit:,.2f}"))
            self.lines_table.setItem(row, 4, QTableWidgetItem(f"{credit:,.2f}"))
        
        # تحديث الإجماليات
        self.total_debit_label.setText(f"إجمالي المدين: {total_debit:,.2f}")
        self.total_credit_label.setText(f"إجمالي الدائن: {total_credit:,.2f}")

        self.lines_table.resizeColumnsToContents()