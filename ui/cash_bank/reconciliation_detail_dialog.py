# ui/cash_bank/reconciliation_detail_dialog.py

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QTableWidget,
    QTableWidgetItem, QCheckBox, QAbstractItemView, QHeaderView, QGroupBox,
    QPushButton, QMessageBox, QDialogButtonBox, QComboBox, QDateEdit, QLineEdit, QDoubleSpinBox
)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QColor, QIcon
from modules.cash_bank.cash_bank_manager import CashBankManager
from core.session_manager import SessionManager

class AddAdjustmentDialog(QDialog):
    """نافذة منبثقة صغيرة لإضافة بند تسوية يدوي."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("إضافة بند تسوية يدوي")
        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.item_type_combo = QComboBox()
        self.item_type_combo.addItems(['Bank Fee', 'Interest Earned', 'Bank Debit Memo', 'Bank Credit Memo'])
        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.desc_edit = QLineEdit()
        self.amount_spinbox = QDoubleSpinBox()
        self.amount_spinbox.setRange(0.01, 9999999.99)

        form_layout.addRow("نوع البند:", self.item_type_combo)
        form_layout.addRow("التاريخ:", self.date_edit)
        form_layout.addRow("الوصف:", self.desc_edit)
        form_layout.addRow("المبلغ:", self.amount_spinbox)
        layout.addLayout(form_layout)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

    def get_data(self):
        return {
            'type': self.item_type_combo.currentText(),
            'date': self.date_edit.date().toString("yyyy-MM-dd"),
            'desc': self.desc_edit.text(),
            'amount': self.amount_spinbox.value()
        }

class ReconciliationDetailDialog(QDialog):
    """الواجهة الكاملة لإدارة تفاصيل التسوية البنكية."""
    def __init__(self, reconciliation_id, manager: CashBankManager, parent=None):
        super().__init__(parent)
        self.reconciliation_id = reconciliation_id
        self.manager = manager
        self.user_id = SessionManager.get_current_user_id()

        self.setWindowTitle(f"تفاصيل التسوية رقم: {self.reconciliation_id}")
        self.setMinimumSize(800, 500)
        self._setup_ui()
        self._load_data()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)

        # 1. Summary Group
        summary_group = QGroupBox("ملخص التسوية")
        summary_layout = QFormLayout(summary_group)
        self.account_name_label = QLabel()
        self.statement_date_label = QLabel()
        self.statement_balance_label = QLabel()
        self.adjusted_balance_label = QLabel()
        self.difference_label = QLabel()
        summary_layout.addRow("الحساب البنكي:", self.account_name_label)
        summary_layout.addRow("تاريخ الكشف:", self.statement_date_label)
        summary_layout.addRow("رصيد كشف البنك:", self.statement_balance_label)
        summary_layout.addRow("الرصيد الدفتري المعدل:", self.adjusted_balance_label)
        summary_layout.addRow("الفرق:", self.difference_label)
        main_layout.addWidget(summary_group)

        # 2. Unreconciled Transactions from GL
        unreconciled_group = QGroupBox("الحركات الدفترية غير المسواة")
        unreconciled_layout = QVBoxLayout(unreconciled_group)
        self.unreconciled_table = QTableWidget()
        self.unreconciled_table.setColumnCount(6)
        self.unreconciled_table.setHorizontalHeaderLabels(["", "ID", "التاريخ", "الوصف", "مدين", "دائن"])
        self.unreconciled_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        header = self.unreconciled_table.horizontalHeader()
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        unreconciled_layout.addWidget(self.unreconciled_table)
        self.save_cleared_button = QPushButton("حفظ التحديدات في الحركات الدفترية")
        self.save_cleared_button.setIcon(QIcon(":/icons/save.png"))
        unreconciled_layout.addWidget(self.save_cleared_button)
        main_layout.addWidget(unreconciled_group)

        # 3. Manual Adjustments
        adjustments_group = QGroupBox("تسويات وتعديلات يدوية (من كشف البنك)")
        adjustments_layout = QVBoxLayout(adjustments_group)
        self.adjustments_table = QTableWidget()
        self.adjustments_table.setColumnCount(5)
        self.adjustments_table.setHorizontalHeaderLabels(["ID", "النوع", "التاريخ", "الوصف", "المبلغ"])
        self.adjustments_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.adjustments_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        adjustments_layout.addWidget(self.adjustments_table)
        
        adj_button_layout = QHBoxLayout()
        self.add_adjustment_button = QPushButton("إضافة بند يدوي")
        self.remove_adjustment_button = QPushButton("حذف البند المحدد")
        adj_button_layout.addWidget(self.add_adjustment_button)
        adj_button_layout.addWidget(self.remove_adjustment_button)
        adj_button_layout.addStretch()
        adjustments_layout.addLayout(adj_button_layout)
        main_layout.addWidget(adjustments_group)

        # Connect signals to slots
        self.save_cleared_button.clicked.connect(self._save_cleared_items)
        self.add_adjustment_button.clicked.connect(self._add_adjustment)
        self.remove_adjustment_button.clicked.connect(self._remove_adjustment)

    def _load_data(self):
        # Load all data from the manager
        self.details = self.manager.get_reconciliation_details(self.reconciliation_id)
        if not self.details:
            QMessageBox.critical(self, "خطأ", "ไม่สามารถ تحميل تفاصيل التسوية.")
            self.close()
            return
            
        self.unreconciled_trans = self.manager.get_unreconciled_transactions(self.details['bank_account_id'], self.details['statement_date'])
        
        # Populate UI
        self._update_summary()
        self._populate_unreconciled_table()
        self._populate_adjustments_table()

    def _update_summary(self):
        # Update summary labels
        self.account_name_label.setText(self.details.get('account_name', ''))
        self.statement_date_label.setText(self.details.get('statement_date', ''))
        statement_balance = self.details.get('statement_ending_balance', 0.0) or 0.0
        adjusted_balance = self.details.get('adjusted_book_balance', 0.0) or 0.0
        difference = statement_balance - adjusted_balance
        
        self.statement_balance_label.setText(f"{statement_balance:,.2f}")
        self.adjusted_balance_label.setText(f"{adjusted_balance:,.2f}")
        self.difference_label.setText(f"{difference:,.2f}")

        # Update difference label color
        if abs(difference) < 0.01:
            self.difference_label.setStyleSheet("color: green; font-weight: bold;")
        else:
            self.difference_label.setStyleSheet("color: red; font-weight: bold;")

    # استبدل هذه الدالة بالكامل في reconciliation_detail_dialog.py

    def _populate_unreconciled_table(self):
        """
        تم تحديث هذه الدالة لإصلاح خطأ .get() عند ملء جدول الحركات الدفترية.
        """
        self.unreconciled_table.setRowCount(0)
        if not self.unreconciled_trans: return
        
        self.unreconciled_table.setRowCount(len(self.unreconciled_trans))
        cleared_ids = {item['journal_entry_line_id'] for item in self.details.get('items', []) if item.get('journal_entry_line_id')}

        for row, trans in enumerate(self.unreconciled_trans):
            chk_box_item = QTableWidgetItem()
            chk_box_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            
            # --- <<< بداية التصحيح >>> ---
            # استخدام الأقواس المربعة بدلاً من .get()
            if trans['journal_entry_line_id'] in cleared_ids:
                chk_box_item.setCheckState(Qt.CheckState.Checked)
            else:
                chk_box_item.setCheckState(Qt.CheckState.Unchecked)
            
            self.unreconciled_table.setItem(row, 0, chk_box_item)
            self.unreconciled_table.setItem(row, 1, QTableWidgetItem(str(trans['journal_entry_line_id'])))
            self.unreconciled_table.setItem(row, 2, QTableWidgetItem(trans['journal_date'] or ''))
            self.unreconciled_table.setItem(row, 3, QTableWidgetItem(trans['description'] or ''))
            debit = trans['debit_amount'] or 0.0
            credit = trans['credit_amount'] or 0.0
            self.unreconciled_table.setItem(row, 4, QTableWidgetItem(f"{debit:,.2f}" if debit else ""))
            self.unreconciled_table.setItem(row, 5, QTableWidgetItem(f"{credit:,.2f}" if credit else ""))
            # --- <<< نهاية التصحيح >>> ---
        
        self.unreconciled_table.resizeColumnsToContents()
        self.unreconciled_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

    # استبدل هذه الدالة بالكامل أيضاً في reconciliation_detail_dialog.py

    def _populate_adjustments_table(self):
        """
        تم تحديث هذه الدالة لإصلاح خطأ .get() عند ملء جدول التسويات اليدوية.
        """
        self.adjustments_table.setRowCount(0)
        # استخدام .get() هنا آمن لأنه على قاموس بايثون العادي (self.details)
        adjustments = [item for item in self.details.get('items', []) if not item.get('journal_entry_line_id')]
        if not adjustments: return

        self.adjustments_table.setRowCount(len(adjustments))
        for row, adj in enumerate(adjustments):
            # adj هنا هو قاموس عادي، لكن من الأفضل توحيد طريقة الوصول للبيانات
            # لتجنب الأخطاء المستقبلية لو تغير مصدر البيانات.
            
            # --- <<< بداية التصحيح >>> ---
            # استخدام الأقواس المربعة بدلاً من .get() للاتساق
            id_item = QTableWidgetItem(str(adj['id']))
            id_item.setData(Qt.ItemDataRole.UserRole, adj['id'])
            self.adjustments_table.setItem(row, 0, id_item)
            self.adjustments_table.setItem(row, 1, QTableWidgetItem(adj['transaction_type'] or ''))
            self.adjustments_table.setItem(row, 2, QTableWidgetItem(adj['transaction_date'] or ''))
            self.adjustments_table.setItem(row, 3, QTableWidgetItem(adj['description'] or ''))
            amount = adj['amount'] or 0.0
            self.adjustments_table.setItem(row, 4, QTableWidgetItem(f"{amount:,.2f}"))
            # --- <<< نهاية التصحيح >>> ---

        self.adjustments_table.resizeColumnsToContents()
        self.adjustments_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        
    def _save_cleared_items(self):
        cleared_ids = []
        for row in range(self.unreconciled_table.rowCount()):
            if self.unreconciled_table.item(row, 0).checkState() == Qt.CheckState.Checked:
                line_id = int(self.unreconciled_table.item(row, 1).text())
                cleared_ids.append(line_id)

        success, msg = self.manager.sync_cleared_items(self.reconciliation_id, cleared_ids, self.user_id)
        if success:
            QMessageBox.information(self, "نجاح", msg)
            self._load_data() # Reload all data to reflect changes
        else:
            QMessageBox.critical(self, "خطأ", f"فشل في حفظ التحديدات: {msg}")

    def _add_adjustment(self):
        dialog = AddAdjustmentDialog(self)
        if dialog.exec():
            data = dialog.get_data()
            success, msg = self.manager.add_reconciliation_item(self.reconciliation_id, data)
            if success:
                self._load_data()
            else:
                QMessageBox.critical(self, "خطأ", f"فشل في إضافة البند: {msg}")

    def _remove_adjustment(self):
        selected_rows = self.adjustments_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد بند يدوي لحذفه.")
            return

        item_id = self.adjustments_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        reply = QMessageBox.question(self, "تأكيد الحذف", "هل أنت متأكد من حذف هذا البند؟")
        if reply == QMessageBox.StandardButton.Yes:
            success, msg = self.manager.delete_reconciliation_item(item_id)
            if success:
                self._load_data()
            else:
                QMessageBox.critical(self, "خطأ", f"فشل في حذف البند: {msg}")