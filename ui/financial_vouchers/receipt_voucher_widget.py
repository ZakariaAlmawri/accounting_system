# ui/financial_vouchers/receipt_voucher_widget.py
# الإصدار النهائي المصحح

import sys
import os
import traceback
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QDateEdit,
    QDoubleSpinBox, QHeaderView, QTextEdit, QGroupBox, QApplication, QInputDialog,
    QAbstractItemView, QDialog, QDialogButtonBox, QCompleter, QCheckBox
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal, QLocale
from PyQt6.QtGui import QIcon, QFont, QColor, QDesktopServices
from decimal import Decimal
from PyQt6.QtCore import QUrl

from modules.financial_vouchers.financial_voucher_manager import FinancialVoucherManager
from core.session_manager import SessionManager

class InvoiceAllocationDialog(QDialog):
    def __init__(self, manager, customer_id, currency_id, amount_to_allocate, parent=None):
        super().__init__(parent)
        self.setWindowTitle("توزيع المبلغ على الفواتير")
        self.setMinimumSize(600, 400)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        
        self.manager = manager
        self.customer_id = customer_id
        self.currency_id = currency_id
        self.amount_to_allocate = Decimal(str(amount_to_allocate))
        self.allocations = {}
        self.overpayment = Decimal('0.0')

        self._setup_ui()
        self._load_invoices()
        self.invoices_table.itemChanged.connect(self._update_totals)
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        self.amount_label = QLabel(f"المبلغ المتاح للتوزيع: {self.amount_to_allocate:,.2f}")
        self.amount_label.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        layout.addWidget(self.amount_label)
        
        self.invoices_table = QTableWidget(0, 5)
        self.invoices_table.setHorizontalHeaderLabels(["رقم الفاتورة", "التاريخ", "الإجمالي", "المتبقي", "المبلغ المسدد"])
        self.invoices_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.invoices_table)
        
        totals_layout = QHBoxLayout()
        self.total_allocated_label = QLabel("الإجمالي الموزع: 0.00")
        self.remaining_label = QLabel(f"المتبقي: {self.amount_to_allocate:,.2f}")
        totals_layout.addWidget(self.total_allocated_label)
        totals_layout.addStretch()
        totals_layout.addWidget(self.remaining_label)
        layout.addLayout(totals_layout)
        
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

    def _load_invoices(self):
        try:
            invoices = self.manager.get_unpaid_or_partially_paid_sales_invoices(self.customer_id, self.currency_id)
            self.invoices_table.setRowCount(len(invoices))
            
            amount_left = self.amount_to_allocate
            for row, inv in enumerate(invoices):
                balance_due = Decimal(str(inv['balance_due']))
                payment = min(amount_left, balance_due)
                self._set_table_item(row, 0, inv['invoice_number'], False, inv['id'])
                self._set_table_item(row, 1, inv['invoice_date'], False)
                self._set_table_item(row, 2, f"{inv['total_amount']:,.2f}", False)
                self._set_table_item(row, 3, f"{balance_due:,.2f}", False)
                self._set_table_item(row, 4, f"{payment:.2f}", True)
                amount_left -= payment
            self._update_totals()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل فواتير العميل: {e}")

    def _set_table_item(self, row, col, text, editable=True, data=None):
        item = QTableWidgetItem(str(text))
        if not editable: item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        if data: item.setData(Qt.ItemDataRole.UserRole, data)
        self.invoices_table.setItem(row, col, item)

    def _update_totals(self, item=None):
        total_allocated = sum(Decimal(self.invoices_table.item(row, 4).text() or '0') for row in range(self.invoices_table.rowCount()))
        remaining = self.amount_to_allocate - total_allocated
        self.total_allocated_label.setText(f"الإجمالي الموزع: {total_allocated:,.2f}")
        self.remaining_label.setText(f"المتبقي (سيضاف كرصيد): {remaining:,.2f}")
        self.remaining_label.setStyleSheet("color: green;" if remaining >= 0 else "color: red;")

    def accept(self):
        self.allocations.clear()
        total_allocated = Decimal('0')
        for row in range(self.invoices_table.rowCount()):
            paid_amount = Decimal(self.invoices_table.item(row, 4).text() or '0')
            if paid_amount > 0:
                balance_due = Decimal(self.invoices_table.item(row, 3).text().replace(',', ''))
                if paid_amount > balance_due + Decimal('0.01'):
                    QMessageBox.warning(self, "خطأ", "المبلغ المسدد لأحد الفواتير أكبر من الرصيد المتبقي.")
                    return
                inv_id = self.invoices_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
                self.allocations[inv_id] = float(paid_amount)
                total_allocated += paid_amount
        
        self.overpayment = self.amount_to_allocate - total_allocated
        super().accept()

    def get_results(self):
        return self.allocations, self.overpayment

class ReceiptVoucherDialog(QDialog):
    """
    النافذة الحوارية الجديدة لإنشاء وتعديل سندات القبض.
    """
    save_requested = pyqtSignal()

    def __init__(self, manager: FinancialVoucherManager, user_id: int, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.user_id = user_id
        
        self.customers_data = []
        self.currencies_data = []
        self.deposit_accounts_data = []
        self.income_accounts_data = []
        self.base_currency_info = {}

        self.locale_ar = QLocale(QLocale.Language.Arabic, QLocale.Country.SaudiArabia)

        self._load_initial_data()
        self._init_ui()
        self._connect_signals()
        self.setWindowTitle("إنشاء / تعديل سند قبض")
        self._prepare_for_new()

    def _load_initial_data(self):
        try:
            self.customers_data = self.manager.get_customers_for_vouchers()
            self.currencies_data = self.manager.get_all_currencies_for_selection()
            self.deposit_accounts_data = self.manager.get_payment_accounts_for_selection()
            self.income_accounts_data = self.manager.get_income_accounts()
            self.base_currency_info = self.manager.get_base_currency()
        except Exception as e:
            QMessageBox.critical(self, "خطأ في التحميل", f"فشل تحميل البيانات الأولية: {e}")

    def _init_ui(self):
        self.setMinimumSize(750, 550)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        main_layout = QFormLayout(self)
        
        # --- الحقول الأساسية ---
        self.purpose_combo = QComboBox()
        self.purpose_combo.addItems(["سداد فواتير عميل", "إيراد مباشر"])
        main_layout.addRow("الغرض من السند*:", self.purpose_combo)

        self.payer_combo = QComboBox()
        self.payer_combo.setPlaceholderText("اختر العميل...")
        self.payer_combo.setEditable(True)
        main_layout.addRow("العميل*:", self.payer_combo)
        
        self.amount_received_spinbox = QDoubleSpinBox()
        self.amount_received_spinbox.setDecimals(2)
        self.amount_received_spinbox.setRange(0.01, 999999999.99)
        self.amount_received_spinbox.setGroupSeparatorShown(True)
        main_layout.addRow("المبلغ المستلم*:", self.amount_received_spinbox)
        
        currency_layout = QHBoxLayout()
        self.currency_combo = QComboBox()
        self.exchange_rate_spinbox = QDoubleSpinBox()
        self.exchange_rate_spinbox.setDecimals(6)
        self.exchange_rate_spinbox.setRange(0.000001, 999999.0)
        currency_layout.addWidget(self.currency_combo, 1)
        currency_layout.addWidget(QLabel("سعر الصرف:"), 0, Qt.AlignmentFlag.AlignRight)
        currency_layout.addWidget(self.exchange_rate_spinbox)
        main_layout.addRow("العملة*:", currency_layout)
        
        self.deposit_account_combo = QComboBox()
        main_layout.addRow("حساب الإيداع*:", self.deposit_account_combo)
        
        self.voucher_date_edit = QDateEdit(QDate.currentDate())
        self.voucher_date_edit.setCalendarPopup(True)
        self.voucher_date_edit.setDisplayFormat("yyyy-MM-dd")
        main_layout.addRow("تاريخ السند*:", self.voucher_date_edit)

        # --- حقول الإيراد المباشر (مخفية مبدئياً) ---
        self.direct_income_account_label = QLabel("حساب الإيراد*:")
        self.direct_income_account_combo = QComboBox()
        main_layout.addRow(self.direct_income_account_label, self.direct_income_account_combo)
        
        self.description_edit = QTextEdit()
        main_layout.addRow("الوصف/البيان:", self.description_edit)
        
        # --- زر تخصيص الفواتير ---
        self.allocate_button = QPushButton("تخصيص المبلغ على الفواتير")
        main_layout.addRow(self.allocate_button)
        
        # --- الأزرار النهائية ---
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        main_layout.addRow(self.button_box)

    def _connect_signals(self):
        self.button_box.accepted.connect(self._on_save)
        self.button_box.rejected.connect(self.reject)
        self.purpose_combo.currentIndexChanged.connect(self._on_purpose_changed)
        self.currency_combo.currentIndexChanged.connect(self._on_currency_changed)
        self.allocate_button.clicked.connect(self._open_invoice_allocation)

    def _prepare_for_new(self):
        # ملء القوائم المنسدلة
        self.payer_combo.clear()
        self.payer_combo.addItem("اختر عميل...", None)
        for customer in self.customers_data:
            self.payer_combo.addItem(customer["full_name_company"], customer["id"])

        self.currency_combo.clear()
        base_curr_index = 0
        for i, curr in enumerate(self.currencies_data):
            self.currency_combo.addItem(f"{curr['currency_code']} ({curr['symbol']})", curr)
            if curr['is_base_currency']: base_curr_index = i
        self.currency_combo.setCurrentIndex(base_curr_index)
        
        self.deposit_account_combo.clear()
        self.deposit_account_combo.addItem("اختر حساب الإيداع...", None)
        for acc in self.deposit_accounts_data:
            self.deposit_account_combo.addItem(acc['bank_account_name'], acc['bank_account_id'])
        
        self.direct_income_account_combo.clear()
        for acc in self.income_accounts_data:
            self.direct_income_account_combo.addItem(f"{acc['account_code']} - {acc['account_name']}", acc['id'])
            
        self._on_purpose_changed()
        
    def _on_purpose_changed(self):
        is_invoice_payment = self.purpose_combo.currentIndex() == 0
        self.payer_combo.setEnabled(is_invoice_payment)
        self.allocate_button.setVisible(is_invoice_payment)
        self.direct_income_account_label.setVisible(not is_invoice_payment)
        self.direct_income_account_combo.setVisible(not is_invoice_payment)

    def _on_currency_changed(self):
        currency_data = self.currency_combo.currentData()
        # <<< تم التصحيح هنا: استخدام الأقواس المربعة بدلاً من .get()
        is_base = not currency_data or currency_data['is_base_currency']
        self.exchange_rate_spinbox.setValue(1.0 if is_base else float(currency_data['exchange_rate']))


    def _open_invoice_allocation(self):
        customer_id = self.payer_combo.currentData()
        currency_data = self.currency_combo.currentData()
        if not currency_data:
            QMessageBox.warning(self, "بيانات ناقصة", "يرجى تحديد العملة أولاً.")
            return
        currency_id = currency_data['id']
        
        amount = self.amount_received_spinbox.value()
        if not all([customer_id, currency_id, amount > 0]):
            QMessageBox.warning(self, "بيانات ناقصة", "يجب تحديد العميل والعملة وإدخال المبلغ المقبوض أولاً.")
            return

        dialog = InvoiceAllocationDialog(self.manager, customer_id, currency_id, amount, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            allocations, overpayment = dialog.get_results()
            self.allocations_data = allocations
            self.overpayment_data = overpayment
            desc = "تخصيص المبالغ:\n"
            for inv_id, amt in allocations.items():
                desc += f"- فاتورة ID {inv_id}: {amt:,.2f}\n"
            if overpayment > 0:
                desc += f"- رصيد مقدم على الحساب: {overpayment:,.2f}"
            self.description_edit.setText(desc)
            QMessageBox.information(self, "نجاح", "تم تخصيص المبالغ. سيتم الحفظ عند الضغط على 'Save'.")

    def _on_save(self):
        try:
            is_invoice_payment = self.purpose_combo.currentIndex() == 0
            
            header_data = {
                "voucher_date": self.voucher_date_edit.date().toString("yyyy-MM-dd"),
                "currency_id": self.currency_combo.currentData()['id'],
                "cash_bank_account_id": self.deposit_account_combo.currentData(),
                "amount_received": self.amount_received_spinbox.value(),
                "exchange_rate": self.exchange_rate_spinbox.value(),
                "description": self.description_edit.toPlainText().strip(),
                "created_by_id": self.user_id,
                "payment_method": "Mixed"
            }
            
            invoice_allocations = {}
            direct_income_lines = []

            if is_invoice_payment:
                customer_id = self.payer_combo.currentData()
                if not customer_id: raise ValueError("يجب تحديد العميل عند سداد الفواتير.")
                header_data["customer_id"] = customer_id
                header_data["payer_name"] = self.payer_combo.currentText()
                if not hasattr(self, 'allocations_data'):
                     raise ValueError("يجب الضغط على زر 'تخصيص المبلغ على الفواتير' أولاً.")
                invoice_allocations = self.allocations_data
            else:
                income_acc_id = self.direct_income_account_combo.currentData()
                if not income_acc_id: raise ValueError("يجب تحديد حساب الإيراد.")
                header_data["payer_name"] = "إيراد مباشر"
                direct_income_lines.append({
                    "chart_of_account_id": income_acc_id,
                    "amount": header_data["amount_received"],
                    "description": header_data["description"]
                })
            
            payload = { "header": header_data, "invoice_allocations": invoice_allocations, "direct_income_lines": direct_income_lines }
            
            voucher_id = self.manager.create_receipt_voucher(payload)
            QMessageBox.information(self, "نجاح", f"تم حفظ سند القبض كمسودة بنجاح. يمكنك ترحيله من القائمة الرئيسية.")
            self.save_requested.emit()
            super().accept()

        except Exception as e:
            QMessageBox.critical(self, "خطأ في الحفظ", str(e))

class ReceiptVoucherWidget(QWidget):
    def __init__(self, auth_manager=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("سندات القبض")
        self.auth_manager = auth_manager 
        self.manager = FinancialVoucherManager()
        self.user_id = SessionManager.get_current_user_id()

        self._init_ui()
        self._connect_signals()
        self.refresh_vouchers_list()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        toolbar_layout = QHBoxLayout()
        
        self.new_voucher_button = QPushButton(QIcon.fromTheme("document-new"), " سند قبض جديد")
        self.post_voucher_button = QPushButton(QIcon.fromTheme("document-send"), " ترحيل المحدد") 
        self.cancel_voucher_button = QPushButton(QIcon.fromTheme("process-stop"), " إلغاء المحدد")
        self.print_voucher_button = QPushButton(QIcon.fromTheme("document-print"), " طباعة")
        self.refresh_button = QPushButton(QIcon.fromTheme("view-refresh"), " تحديث")

        toolbar_layout.addWidget(self.new_voucher_button)
        toolbar_layout.addWidget(self.post_voucher_button)
        toolbar_layout.addWidget(self.cancel_voucher_button)
        toolbar_layout.addWidget(self.print_voucher_button)
        toolbar_layout.addStretch()
        toolbar_layout.addWidget(self.refresh_button)
        main_layout.addLayout(toolbar_layout)
        
        self.vouchers_table = QTableWidget()
        self.vouchers_table.setColumnCount(7)
        self.vouchers_table.setHorizontalHeaderLabels(["ID", "رقم السند", "التاريخ", "المستلم منه", "المبلغ", "العملة", "الحالة"])
        self.vouchers_table.setColumnHidden(0, True)
        self.vouchers_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.vouchers_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.vouchers_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        
        main_layout.addWidget(self.vouchers_table)
        self._update_action_buttons_state()

    def _connect_signals(self):
        self.new_voucher_button.clicked.connect(self._show_new_voucher_dialog)
        self.post_voucher_button.clicked.connect(self._post_selected_voucher)
        self.cancel_voucher_button.clicked.connect(self._cancel_selected_voucher)
        self.print_voucher_button.clicked.connect(self._print_selected_voucher)
        self.refresh_button.clicked.connect(self.refresh_vouchers_list)
        self.vouchers_table.itemSelectionChanged.connect(self._update_action_buttons_state)
    
    def refresh_vouchers_list(self):
        try:
            vouchers = self.manager.get_receipt_vouchers_list()
            self.vouchers_table.setRowCount(0)
            locale = QLocale(QLocale.Language.Arabic, QLocale.Country.SaudiArabia)
            for row, voucher in enumerate(vouchers):
                self.vouchers_table.insertRow(row)
                self.vouchers_table.setItem(row, 0, QTableWidgetItem(str(voucher["id"])))
                self.vouchers_table.setItem(row, 1, QTableWidgetItem(voucher["voucher_number"]))
                self.vouchers_table.setItem(row, 2, QTableWidgetItem(voucher["voucher_date"]))
                self.vouchers_table.setItem(row, 3, QTableWidgetItem(voucher["payer_entity_name"]))
                amount_item = QTableWidgetItem(locale.toString(float(voucher["amount_received"]), 'f', 2))
                amount_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.vouchers_table.setItem(row, 4, amount_item)
                self.vouchers_table.setItem(row, 5, QTableWidgetItem(voucher["currency_symbol"]))
                status_item = QTableWidgetItem(voucher["status"])
                status_item.setData(Qt.ItemDataRole.UserRole, voucher["status"])
                self.vouchers_table.setItem(row, 6, status_item)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحديث قائمة السندات: {e}\n{traceback.format_exc()}")
        self._update_action_buttons_state()

    def _show_new_voucher_dialog(self):
        dialog = ReceiptVoucherDialog(manager=self.manager, user_id=self.user_id, parent=self)
        dialog.save_requested.connect(self.refresh_vouchers_list)
        dialog.exec()

    def _get_selected_voucher_info(self):
        selected = self.vouchers_table.selectedItems()
        if not selected: return None, None
        row = selected[0].row()
        voucher_id = int(self.vouchers_table.item(row, 0).text())
        status = self.vouchers_table.item(row, 6).data(Qt.ItemDataRole.UserRole)
        return voucher_id, status

    def _edit_selected_voucher(self):
        voucher_id, status = self._get_selected_voucher_info()
        if not voucher_id: return
        
        is_posted = (status == 'Posted') 
        if is_posted or status == 'Cancelled':
            QMessageBox.warning(self, "غير مسموح", "لا يمكن تعديل سند مرحل أو ملغي.")
            return
        
        QMessageBox.information(self, "ملاحظة", "خاصية التعديل قيد التطوير.")


    def _post_selected_voucher(self):
        voucher_id, status = self._get_selected_voucher_info()
        if not voucher_id: return
        
        is_posted = (status == 'Posted')
        if is_posted or status != 'Draft':
            QMessageBox.warning(self, "غير مسموح", "يمكن ترحيل السندات في حالة 'مسودة' فقط.")
            return

        reply = QMessageBox.question(self, "تأكيد الترحيل", "سيتم إنشاء قيد محاسبي. هل أنت متأكد؟",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.manager.confirm_receipt_voucher(voucher_id, self.user_id)
                QMessageBox.information(self, "نجاح", "تم ترحيل السند بنجاح.")
                self.refresh_vouchers_list()
            except Exception as e:
                QMessageBox.critical(self, "خطأ في الترحيل", f"فشل ترحيل السند: {e}\n{traceback.format_exc()}")
                
    def _cancel_selected_voucher(self):
        voucher_id, status = self._get_selected_voucher_info()
        if not voucher_id: return
        if status == 'Cancelled':
            QMessageBox.information(self, "تنبيه", "السند ملغي بالفعل.")
            return

        reason, ok = QInputDialog.getText(self, "سبب الإلغاء", "أدخل سبب الإلغاء:")
        if ok and reason.strip():
            try:
                self.manager.cancel_receipt_voucher(voucher_id, reason, self.user_id)
                QMessageBox.information(self, "نجاح", "تم إلغاء السند بنجاح.")
                self.refresh_vouchers_list()
            except Exception as e:
                QMessageBox.critical(self, "خطأ في الإلغاء", f"فشل إلغاء السند: {e}")

    def _print_selected_voucher(self):
        voucher_id, _ = self._get_selected_voucher_info()
        if not voucher_id:
            QMessageBox.information(self, "تنبيه", "يرجى تحديد سند للطباعة.")
            return
        try:
            file_path, msg = self.manager.generate_receipt_voucher_pdf(voucher_id)
            if file_path:
                QMessageBox.information(self, "نجاح", f"تم إنشاء الملف بنجاح:\n{file_path}")
                QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))
            else:
                QMessageBox.critical(self, "فشل الطباعة", msg)
        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ أثناء الطباعة: {e}\n{traceback.format_exc()}")


    def _update_action_buttons_state(self):
        voucher_id, status = self._get_selected_voucher_info()
        if not voucher_id:
            self.post_voucher_button.setEnabled(False)
            self.cancel_voucher_button.setEnabled(False)
            self.print_voucher_button.setEnabled(False)
            # self.edit_voucher_button.setEnabled(False)
            return

        has_selection = voucher_id is not None
        is_posted = (status == 'Posted')
        
        can_post = has_selection and not is_posted and status == 'Draft'
        can_cancel = has_selection and status != 'Cancelled'
        
        # افترض أن لديك زر تعديل
        # self.edit_voucher_button.setEnabled(can_post)
        self.post_voucher_button.setEnabled(can_post)
        self.cancel_voucher_button.setEnabled(can_cancel)
        self.print_voucher_button.setEnabled(has_selection)

if __name__ == '__main__':
    class MockSessionManager:
        @staticmethod
        def get_current_user_id(): return 1
        @staticmethod
        def has_permission(permission_code): return True
    
    SessionManager = MockSessionManager
    
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app.setFont(QFont("Segoe UI", 9))
    main_window = ReceiptVoucherWidget(auth_manager=None)
    main_window.show()
    sys.exit(app.exec())