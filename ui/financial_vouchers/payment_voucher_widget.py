# ui/financial_vouchers/payment_voucher_widget.py
# الإصدار النهائي المصحح

import sys
import traceback
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QDateEdit,
    QDoubleSpinBox, QHeaderView, QTextEdit, QGroupBox, QApplication,
    QAbstractItemView, QFrame, QCheckBox, QCompleter,
    QAbstractSpinBox, QStyledItemDelegate,
    QDialog, QDialogButtonBox, QMenu, QInputDialog, QSizePolicy, QScrollArea, QSpinBox
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal, QLocale
from PyQt6.QtGui import QIcon, QFont, QColor
from PyQt6.QtWidgets import QFileDialog
from PyQt6.QtGui import QDesktopServices, QIcon
from PyQt6.QtCore import QUrl
import os
from modules.financial_vouchers.financial_voucher_manager import FinancialVoucherManager
from core.session_manager import SessionManager

# ... (كلاس AmountDelegate يبقى كما هو) ...
class AmountDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.locale = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)

    def createEditor(self, parent, option, index):
        editor = QDoubleSpinBox(parent)
        editor.setDecimals(2)
        editor.setRange(0.0, 999999999.99)
        editor.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        editor.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return editor

    def setEditorData(self, editor, index):
        value_str = str(index.model().data(index, Qt.ItemDataRole.EditRole)).strip()
        try:
            value_float = self.locale.toFloat(value_str)[0]
            editor.setValue(value_float)
        except (ValueError, TypeError):
            editor.setValue(0.0)

    def setModelData(self, editor, model, index):
        model.setData(index, editor.value(), Qt.ItemDataRole.EditRole)


class PaymentVoucherDialog(QDialog):
    save_requested = pyqtSignal()

    def __init__(self, manager: FinancialVoucherManager, user_id: int, debit_accounts: list, payment_accounts: list, vendors_data: list, currencies_data: list, voucher_id: int = None, duplicate_data: dict = None, parent=None):
        super().__init__(parent)
        # ... (باقي كود __init__ يبقى كما هو) ...
        self.manager = manager
        self.user_id = user_id
        self.debit_accounts_data = debit_accounts
        self.payment_accounts_data = payment_accounts
        self.vendors_data = vendors_data
        self.currencies_data = currencies_data
        self.voucher_id = voucher_id
        self.base_currency_info = self.manager.get_base_currency() or {}

        self.locale_en = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
        self.locale_ar = QLocale(QLocale.Language.Arabic, QLocale.Country.SaudiArabia)
        
        self.setModal(True)
        self.setMinimumWidth(700)
        self.setMinimumHeight(500)

        self._init_ui()
        self._load_lookup_data()
        self._connect_signals()
        
        if self.voucher_id:
            self.setWindowTitle(f"تعديل سند صرف")
            self._load_voucher_data_for_edit()
        elif duplicate_data:
            self.setWindowTitle("إنشاء سند جديد (مكرر)")
            self._load_data_for_duplication(duplicate_data)
        else:
            self.setWindowTitle("إنشاء سند صرف جديد")
            self._prepare_form_for_new()
        
        self.adjustSize()

    # ... (دوال _init_ui و _create_*_section تبقى كما هي) ...
    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        self._create_top_section(main_layout)
        self._create_debit_lines_section(main_layout)
        self._create_payment_details_section(main_layout)
        
        summary_layout = QHBoxLayout()
        summary_layout.addStretch()
        self.total_amount_label = QLabel("الإجمالي: 0")
        self.total_amount_label.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        summary_layout.addWidget(self.total_amount_label)
        summary_layout.addStretch()
        main_layout.addLayout(summary_layout)
        
        self.button_box = QDialogButtonBox()
        self.save_button = self.button_box.addButton("حفظ السند", QDialogButtonBox.ButtonRole.AcceptRole)
        self.cancel_button = self.button_box.addButton("إلغاء", QDialogButtonBox.ButtonRole.RejectRole)
        
        template_layout = QHBoxLayout()
        self.save_as_template_checkbox = QCheckBox("حفظ كقالب جديد")
        template_layout.addWidget(self.save_as_template_checkbox)
        template_layout.addStretch()
        template_layout.addWidget(self.button_box)
        main_layout.addLayout(template_layout)

    def _create_top_section(self, parent_layout):
        top_group = QGroupBox()
        top_layout = QGridLayout(top_group)
        
        self.template_combo = QComboBox()
        self.template_combo.setPlaceholderText("ابدأ من قالب محفوظ (اختياري)...")
        top_layout.addWidget(QLabel("قالب محفوظ:"), 0, 0)
        top_layout.addWidget(self.template_combo, 0, 1)

        self.voucher_number_edit = QLineEdit("(تلقائي)")
        self.voucher_number_edit.setReadOnly(True)
        top_layout.addWidget(QLabel("رقم السند:"), 0, 2)
        top_layout.addWidget(self.voucher_number_edit, 0, 3)

        self.payee_type_combo = QComboBox()
        self.payee_type_combo.addItems(["مورد", "جهة أخرى"])
        self.payee_combo = QComboBox()
        self.payee_combo.setPlaceholderText("اختر مورد...")
        self.payee_combo.setEditable(True)
        self.payee_other_edit = QLineEdit()
        self.payee_other_edit.setPlaceholderText("أدخل اسم الجهة...")
        self.payee_other_edit.setVisible(False)
        payee_layout = QHBoxLayout()
        payee_layout.addWidget(self.payee_type_combo)
        payee_layout.addWidget(self.payee_combo, 1)
        payee_layout.addWidget(self.payee_other_edit, 1)
        top_layout.addWidget(QLabel("المستفيد*:"), 1, 0)
        top_layout.addLayout(payee_layout, 1, 1)

        self.voucher_date_edit = QDateEdit(QDate.currentDate())
        self.voucher_date_edit.setCalendarPopup(True)
        self.voucher_date_edit.setDisplayFormat("yyyy-MM-dd")
        top_layout.addWidget(QLabel("تاريخ السند*:"), 1, 2)
        top_layout.addWidget(self.voucher_date_edit, 1, 3)
        
        self.currency_combo = QComboBox()
        self.currency_combo.setPlaceholderText("اختر عملة...")
        
        self.exchange_rate_spinbox = QDoubleSpinBox()
        self.exchange_rate_spinbox.setDecimals(4)
        self.exchange_rate_spinbox.setRange(0.0001, 999999.0)
        self.exchange_rate_spinbox.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.exchange_rate_label = QLabel("سعر الصرف:")
        
        currency_layout = QHBoxLayout()
        currency_layout.addWidget(self.currency_combo, 1)
        currency_layout.addWidget(self.exchange_rate_label)
        currency_layout.addWidget(self.exchange_rate_spinbox)
        self.exchange_rate_label.hide()
        self.exchange_rate_spinbox.hide()
        top_layout.addWidget(QLabel("العملة*:"), 2, 0)
        top_layout.addLayout(currency_layout, 2, 1)

        self.description_input = QTextEdit()
        self.description_input.setFixedHeight(60)
        top_layout.addWidget(QLabel("الوصف العام:"), 3, 0, Qt.AlignmentFlag.AlignTop)
        top_layout.addWidget(self.description_input, 3, 1, 1, 3)

        parent_layout.addWidget(top_group)

    def _create_debit_lines_section(self, parent_layout):
        debit_group = QGroupBox("تفاصيل الصرف (مقابل ماذا؟)")
        debit_main_layout = QVBoxLayout(debit_group)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        self.lines_layout = QVBoxLayout(scroll_content)
        self.lines_layout.setSpacing(5)
        self.lines_layout.addStretch()
        scroll.setWidget(scroll_content)
        
        debit_main_layout.addWidget(scroll)

        self.add_line_button = QPushButton(QIcon.fromTheme("list-add"), "إضافة بند آخر")
        debit_main_layout.addWidget(self.add_line_button, 0, Qt.AlignmentFlag.AlignLeft)

        parent_layout.addWidget(debit_group)

    def _create_payment_details_section(self, parent_layout):
        payment_group = QGroupBox("طريقة السداد (كيف تم الدفع؟)")
        layout = QFormLayout(payment_group)
        layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        
        self.payment_method_combo = QComboBox()
        self.payment_method_combo.addItems(["نقداً", "تحويل بنكي"])
        layout.addRow("طريقة الدفع*:", self.payment_method_combo)

        self.payment_account_combo = QComboBox()
        self.payment_account_combo.setPlaceholderText("اختر حساب الدفع...")
        self.payment_account_combo.setEditable(True)
        layout.addRow("حساب الدفع*:", self.payment_account_combo)

        self.ref_num_edit = QLineEdit()
        self.ref_notes_edit = QLineEdit()
        self.ref_num_label = QLabel("رقم المرجع:")
        self.ref_notes_label = QLabel("ملاحظات الدفع:")
        
        layout.addRow(self.ref_num_label, self.ref_num_edit)
        layout.addRow(self.ref_notes_label, self.ref_notes_edit)

        self._toggle_ref_fields(False)
        parent_layout.addWidget(payment_group)


    def _add_new_line_widget(self, account_id=None, description="", amount=0):
        """
        [مُصحَّح] ليعمل مع أرقام صحيحة QSpinBox ويربط تحديث الإجمالي.
        """
        line_widget = QWidget()
        line_layout = QHBoxLayout(line_widget)
        line_layout.setContentsMargins(0, 0, 0, 0)
        line_layout.setSpacing(10)

        account_combo = QComboBox()
        account_combo.setPlaceholderText("اختر الحساب المدين...")
        account_combo.setEditable(True)
        account_list = []
        for acc in self.debit_accounts_data:
            display_text = f"{acc['account_code']} - {acc['account_name']}"
            account_combo.addItem(display_text, acc['id'])
            account_list.append(display_text)
        
        completer = QCompleter(account_list)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        account_combo.setCompleter(completer)
        if account_id:
            index = account_combo.findData(account_id)
            if index > -1:
                account_combo.setCurrentIndex(index)
        account_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        line_layout.addWidget(account_combo, 3)

        desc_edit = QLineEdit(description)
        desc_edit.setPlaceholderText("وصف البند (اختياري)")
        desc_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        line_layout.addWidget(desc_edit, 2)
        
        # vvvvvvvvvvvvv [ التغيير إلى QSpinBox ] vvvvvvvvvvvvv
        amount_spin = QSpinBox()
        amount_spin.setRange(1, 999999999)
        amount_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        amount_spin.setValue(int(amount))
        amount_spin.setGroupSeparatorShown(True) # لعرض الفاصلة الألفية
        line_layout.addWidget(amount_spin, 1)
        # ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

        base_currency_symbol = self.base_currency_info.get('symbol', 'الأساسية')
        base_amount_label = QLabel(f"(= 0 {base_currency_symbol})")
        base_amount_label.setFont(QFont("Arial", 9, QFont.Weight.Bold))
        base_amount_label.setStyleSheet("color: #005A9C;")
        base_amount_label.setMinimumWidth(120)
        line_layout.addWidget(base_amount_label, 1)

        remove_btn = QPushButton(QIcon.fromTheme("list-remove"), "")
        remove_btn.setToolTip("حذف هذا البند")
        remove_btn.clicked.connect(lambda: self._remove_line_widget(line_widget))
        line_layout.addWidget(remove_btn)
        
        # vvvvvvvvvvvvv [ ربط الأحداث بشكل كامل ] vvvvvvvvvvvvv
        amount_spin.valueChanged.connect(lambda: self._update_line_base_amount(line_widget))
        amount_spin.valueChanged.connect(self._update_total_amount_label) # تحديث الإجمالي
        # ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        
        self.lines_layout.insertWidget(self.lines_layout.count() - 1, line_widget)
        self._update_line_base_amount(line_widget)
        self._update_remove_buttons_state()
        self._update_total_amount_label()

    def _update_total_amount_label(self):
        """[مُصحَّح] لحساب الإجمالي من QSpinBox."""
        total_debit = 0
        for i in range(self.lines_layout.count()):
            widget = self.lines_layout.itemAt(i).widget()
            if widget:
                amount_spin = widget.findChild(QSpinBox) # التغيير هنا
                if amount_spin:
                    total_debit += amount_spin.value()
        
        currency_data = self.currency_combo.currentData()
        currency_code = currency_data['currency_code'] if currency_data else ''

        # عرض الرقم الصحيح بدون كسور
        self.total_amount_label.setText(f"الإجمالي: {self.locale_ar.toString(total_debit)} {currency_code}")

    def _update_line_base_amount(self, line_widget):
        """[مُصحَّح] للتعامل مع QSpinBox."""
        currency_data = self.currency_combo.currentData()
        if not currency_data: return

        amount_spin = line_widget.findChild(QSpinBox) # التغيير هنا
        base_amount_label = line_widget.findChild(QLabel)

        if not amount_spin or not base_amount_label:
            return

        if currency_data['is_base_currency']:
            base_amount_label.hide()
            return
        else:
            base_amount_label.show()

        exchange_rate = self.exchange_rate_spinbox.value()
        foreign_amount = amount_spin.value()
        base_amount = foreign_amount * exchange_rate
        
        base_currency_symbol = self.base_currency_info.get('symbol', '')
        # عرض الرقم مع كسور عشرية لأنه ناتج ضرب
        base_amount_label.setText(f"(= {self.locale_ar.toString(base_amount, 'f', 2)} {base_currency_symbol})")

    # ... باقي الدوال في PaymentVoucherDialog تبقى كما هي ...
    # ... The rest of the functions in PaymentVoucherDialog remain the same ...
    def _update_all_lines_base_amount(self):
        """[جديد] تحديث القيمة المعادلة لكل الأسطر عند تغيير سعر الصرف."""
        for i in range(self.lines_layout.count()):
            widget = self.lines_layout.itemAt(i).widget()
            if widget and isinstance(widget, QWidget):
                self._update_line_base_amount(widget)
    def _remove_line_widget(self, line_widget_to_remove):
        # ... (نفس الكود من الإصدار السابق)
        line_widget_to_remove.deleteLater()
        self._update_total_amount_label()
        self._update_remove_buttons_state()


    def _update_remove_buttons_state(self):
        # ... (نفس الكود من الإصدار السابق)
        # The remove button is always enabled if there is more than one line
        is_removable = self.lines_layout.count() > 2 # 1 line + 1 stretch = 2
        
        for i in range(self.lines_layout.count()):
            widget = self.lines_layout.itemAt(i).widget()
            if widget and isinstance(widget, QWidget):
                # Find the remove button within the line widget
                remove_btn = widget.findChild(QPushButton)
                if remove_btn:
                    remove_btn.setVisible(is_removable)
    def _connect_signals(self):
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        self.add_line_button.clicked.connect(lambda: self._add_new_line_widget())
        self.payee_type_combo.currentIndexChanged.connect(self._on_payee_type_changed)
        self.currency_combo.currentIndexChanged.connect(self._on_currency_changed)
        self.payment_method_combo.currentIndexChanged.connect(self._on_payment_method_changed)
        # [تعديل] ربط إشارة اختيار القالب
        self.template_combo.currentIndexChanged.connect(self._on_template_selected)
        self.exchange_rate_spinbox.valueChanged.connect(self._update_all_lines_base_amount)


    def _load_lookup_data(self):
        # ... (نفس كود تحميل الموردين والعملات وحسابات الدفع)
        # [تعديل] إضافة تحميل القوالب
        self.template_combo.clear()
        self.template_combo.addItem("اختر قالبًا...", None)
        try:
            templates = self.manager.get_user_payment_voucher_templates(self.user_id)
            for template in templates:
                self.template_combo.addItem(template['template_name'], template['id'])
        except Exception as e:
            QMessageBox.warning(self, "خطأ", f"فشل تحميل قوالب سندات الصرف: {e}")
        # Load vendors
        self.payee_combo.clear()
        self.payee_combo.addItem("اختر مورد...", None)
        vendor_list = []
        for vendor in self.vendors_data:
            self.payee_combo.addItem(vendor["full_name_company"], vendor["id"])
            vendor_list.append(vendor["full_name_company"])
        self.payee_combo.setCompleter(QCompleter(vendor_list))

        # Load currencies and set base currency as default
        self.currency_combo.clear()
        base_currency_index = -1
        for i, curr in enumerate(self.currencies_data):
            self.currency_combo.addItem(f"{curr['currency_code']} - {curr['currency_name']}", curr)
            if curr['is_base_currency']:
                base_currency_index = i
        if base_currency_index > -1:
            self.currency_combo.setCurrentIndex(base_currency_index)

        # Load payment accounts
        self.payment_account_combo.clear()
        self.payment_account_combo.addItem("اختر حساب الدفع...", None)
        payment_account_list = []
        for acc in self.payment_accounts_data:
            display_text = f"{acc['account_code']} - {acc['chart_of_account_name']}"
            self.payment_account_combo.addItem(display_text, acc['chart_of_account_id'])
            payment_account_list.append(display_text)
        self.payment_account_combo.setCompleter(QCompleter(payment_account_list))

    def _prepare_form_for_new(self):
        # ... (نفس الكود من الإصدار السابق)
        self.voucher_id = None
        self.voucher_number_edit.setText("(تلقائي)")
        self.voucher_date_edit.setDate(QDate.currentDate())
        self.payee_type_combo.setCurrentIndex(0)
        self.payee_combo.setCurrentIndex(0)
        self.payee_other_edit.clear()
        self.description_input.clear()
        
        # Reset currency to base
        base_currency_data = next((c for c in self.currencies_data if c['is_base_currency']), None)
        if base_currency_data:
            base_idx = self.currency_combo.findData(base_currency_data)
            if base_idx > -1:
                self.currency_combo.setCurrentIndex(base_idx)
        
        self.payment_method_combo.setCurrentIndex(0)
        self.payment_account_combo.setCurrentIndex(0)
        
        # Clear all existing debit lines
        while self.lines_layout.count() > 1: # Keep the stretch
            item = self.lines_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Add a single blank line to start with
        self._add_new_line_widget()
        self.payee_combo.setFocus()
        

    def _load_voucher_data_for_edit(self):
        # [تعديل] إكمال هذه الدالة
        try:
            details = self.manager.get_payment_voucher_details(self.voucher_id)
            if not details or not details.get('voucher'):
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على بيانات السند.")
                self.reject()
                return

            voucher = details['voucher']
            self.voucher_number_edit.setText(voucher['voucher_number'])
            self.voucher_date_edit.setDate(QDate.fromString(voucher['voucher_date'], "yyyy-MM-dd"))
            
            payee_type_index = 0 if voucher['payee_type'] == 'vendor' else 1
            self.payee_type_combo.setCurrentIndex(payee_type_index)
            if payee_type_index == 0:
                payee_index = self.payee_combo.findData(voucher['vendor_id'])
                self.payee_combo.setCurrentIndex(payee_index if payee_index > -1 else 0)
            else:
                self.payee_other_edit.setText(voucher['payee_name'])
            
            currency_data = next((c for c in self.currencies_data if c['id'] == voucher['currency_id']), None)
            if currency_data:
                currency_index = self.currency_combo.findData(currency_data)
                self.currency_combo.setCurrentIndex(currency_index if currency_index > -1 else 0)

            self.exchange_rate_spinbox.setValue(float(voucher['exchange_rate']))
            
            self.description_input.setText(voucher['description'])
            
            # تحميل طريقة الدفع
            if details.get('payment_methods'):
                method = details['payment_methods'][0]
                method_index = 0 if method['payment_type']== 'cash' else 1
                self.payment_method_combo.setCurrentIndex(method_index)
                
                account_index = self.payment_account_combo.findData(method['account_id'])
                self.payment_account_combo.setCurrentIndex(account_index if account_index > -1 else 0)
                
                self.ref_num_edit.setText(method['reference_number'])
                self.ref_notes_edit.setText(method['notes'])
            
            # تحميل البنود
            self._clear_lines()
            if details.get('lines'):
                for line in details['lines']:
                    self._add_new_line_widget(
                        account_id=line['account_id'],
                        description=line['description'],
                        amount=float(line['amount'])
                    )
            else:
                self._add_new_line_widget() # Add one blank line if none exist

        except Exception as e:
            QMessageBox.critical(self, "خطأ في التحميل", f"فشل تحميل بيانات السند للتعديل: {e}")

    def _load_data_for_duplication(self, data):
        # [جديد] دالة لتحميل بيانات سند مكرر
        self._prepare_form_for_new() # Start with a clean slate
        voucher = data['voucher']
        
        self.voucher_date_edit.setDate(QDate.fromString(voucher['voucher_date'], "yyyy-MM-dd"))
        # ... (تكملة تعبئة باقي الحقول بنفس طريقة دالة التعديل)
        payee_type_index = 0 if voucher['payee_type'] == 'vendor' else 1
        self.payee_type_combo.setCurrentIndex(payee_type_index)
        if payee_type_index == 0:
            payee_index = self.payee_combo.findData(voucher['vendor_id'])
            self.payee_combo.setCurrentIndex(payee_index if payee_index > -1 else 0)
        else:
            self.payee_other_edit.setText(voucher['payee_name'])
        
        self.description_input.setText(voucher['description'])
        
        # تحميل البنود
        self._clear_lines()
        if data.get('lines'):
            for line in data['lines']:
                self._add_new_line_widget(
                    account_id=line['account_id'],
                    description=line['description'],
                    amount=float(line['amount'])
                )
        else:
            self._add_new_line_widget()

    def _on_template_selected(self, index):
        # [جديد] دالة تتفعل عند اختيار قالب
        template_id = self.template_combo.itemData(index)
        if not template_id:
            return

        try:
            details = self.manager.get_payment_voucher_template_details(template_id)
            if not details: return

            header = details.get('header', {})
            payee_type_index = 0 if header['payee_type'] == 'vendor' else 1
            self.payee_type_combo.setCurrentIndex(payee_type_index)
            if payee_type_index == 0:
                payee_index = self.payee_combo.findData(header['vendor_id'])
                self.payee_combo.setCurrentIndex(payee_index if payee_index > -1 else 0)
            else:
                self.payee_other_edit.setText(header['payee_name'])

            self.description_input.setText(header['description'])
            
            method_index = 0 if header['payment_method_type'] == 'cash' else 1
            self.payment_method_combo.setCurrentIndex(method_index)

            account_index = self.payment_account_combo.findData(header['payment_account_id'])
            self.payment_account_combo.setCurrentIndex(account_index if account_index > -1 else 0)

            self._clear_lines()
            lines = details.get('lines', [])
            if lines:
                for line in lines:
                    self._add_new_line_widget(account_id=line['account_id'], description=line.get('description', ''))
            else:
                self._add_new_line_widget()
                
            QMessageBox.information(self, "نجاح", f"تم تحميل بيانات القالب '{self.template_combo.currentText()}' بنجاح.")

        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل القالب: {e}")
        finally:
            self.template_combo.setCurrentIndex(0) # إعادة التعيين لتجنب التحميل المتكرر

    def _clear_lines(self):
        while self.lines_layout.count() > 1:
            item = self.lines_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
    
    def _on_payee_type_changed(self, index):
        # ... (نفس الكود من الإصدار السابق)
        is_vendor = index == 0
        self.payee_combo.setVisible(is_vendor)
        self.payee_other_edit.setVisible(not is_vendor)


    def _on_currency_changed(self):
        # ... (نفس الكود من الإصدار السابق)
        currency_data = self.currency_combo.currentData()
        if not currency_data or currency_data['is_base_currency']:
            self.exchange_rate_label.hide()
            self.exchange_rate_spinbox.hide()
            self.exchange_rate_spinbox.setValue(1.0)
        else:
            self.exchange_rate_label.show()
            self.exchange_rate_spinbox.show()
            # Set the exchange rate from the currency data
            self.exchange_rate_spinbox.setValue(float(currency_data['exchange_rate']))
        self._update_all_lines_base_amount()
        self._update_total_amount_label()

    def _on_payment_method_changed(self, index):
        # ... (نفس الكود من الإصدار السابق)
        is_bank_transfer = self.payment_method_combo.currentText() == "تحويل بنكي"
        self._toggle_ref_fields(is_bank_transfer)

    def _toggle_ref_fields(self, show):
        # ... (نفس الكود من الإصدار السابق)
        self.ref_num_label.setVisible(show)
        self.ref_num_edit.setVisible(show)
        self.ref_notes_label.setVisible(show)
        self.ref_notes_edit.setVisible(show)

    def accept(self):
        """[مُصحَّح] للتعامل مع QSpinBox."""
        try:
            currency_data = self.currency_combo.currentData()
            if not currency_data: raise ValueError("يجب اختيار العملة.")
            payee_name_str = self.payee_combo.currentText() if self.payee_type_combo.currentIndex() == 0 else self.payee_other_edit.text().strip()
            if not payee_name_str or (self.payee_type_combo.currentIndex() == 0 and payee_name_str == "اختر مورد..."):
                raise ValueError("يجب تحديد المستفيد.")
            payment_account_id = self.payment_account_combo.currentData()
            if not payment_account_id: raise ValueError("يجب تحديد حساب الدفع.")
            
            lines_data = []
            total_amount_val = 0.0
            for i in range(self.lines_layout.count() - 1):
                line_widget = self.lines_layout.itemAt(i).widget()
                if not line_widget: continue

                account_combo = line_widget.findChild(QComboBox)
                desc_edit = line_widget.findChild(QLineEdit)
                amount_spin = line_widget.findChild(QSpinBox) # التغيير هنا
                if account_combo and desc_edit and amount_spin:
                    account_id = account_combo.currentData()
                    amount = amount_spin.value()
                    if account_id and amount > 0:
                        lines_data.append({"account_id": account_id, "description": desc_edit.text().strip(), "amount": amount})
                        total_amount_val += amount
            if not lines_data: raise ValueError("يجب إضافة بند مدين واحد على الأقل بمبلغ صحيح.")

            exchange_rate_val = self.exchange_rate_spinbox.value()
            total_base_currency = total_amount_val * exchange_rate_val

            voucher_data = {
                "voucher_id": self.voucher_id, "voucher_number": self.voucher_number_edit.text() if self.voucher_id else None,
                "voucher_date": self.voucher_date_edit.date().toString("yyyy-MM-dd"), "payee_name": payee_name_str,
                "payee_type": "vendor" if self.payee_type_combo.currentIndex() == 0 else "other",
                "vendor_id": self.payee_combo.currentData() if self.payee_type_combo.currentIndex() == 0 else None,
                "description": self.description_input.toPlainText().strip(), "currency_id": currency_data['id'],
                "total_amount": total_amount_val, "exchange_rate": exchange_rate_val, "total_amount_base_currency": total_base_currency,
                "is_multi_payment": len(lines_data) > 1, "user_id": self.user_id
            }
            payment_method_data = {
                "account_id": payment_account_id, "payment_type": "cash" if self.payment_method_combo.currentText() == "نقداً" else "bank_transfer",
                "amount": total_amount_val, "reference_number": self.ref_num_edit.text(), "notes": self.ref_notes_edit.text()
            }
            invoices_data = []

            saved_voucher_id, saved_voucher_number = self.manager.save_payment_voucher(
                voucher_data=voucher_data, lines_data=lines_data,
                payment_method_data=payment_method_data, invoices_data=invoices_data
            )

            if self.save_as_template_checkbox.isChecked():
                template_name, ok = QInputDialog.getText(self, "حفظ كقالب", "أدخل اسمًا مميزًا لهذا القالب:")
                if ok and template_name:
                    template_data = { "voucher_data": voucher_data, "lines_data": lines_data, "payment_method_data": payment_method_data }
                    self.manager.save_payment_voucher_template(self.user_id, template_name, template_data)
                    QMessageBox.information(self, "نجاح", f"تم حفظ القالب باسم '{template_name}' بنجاح.")

            QMessageBox.information(self, "نجاح", f"تم حفظ السند بنجاح برقم: {saved_voucher_number}.")
            self.save_requested.emit()
            super().accept()

        except ValueError as ve: 
            QMessageBox.warning(self, "بيانات غير مكتملة", str(ve))
        except Exception as e: 
            error_details = traceback.format_exc()
            QMessageBox.critical(self, "خطأ في الحفظ", f"حدث خطأ غير متوقع: {e}\n\nالتفاصيل:\n{error_details}")
class PaymentVoucherWidget(QWidget):
    # ... (باقي الكلاس يبقى كما هو في الإصدار السابق) ...
    def __init__(self, parent=None):
        super().__init__(parent)
        self.manager = FinancialVoucherManager()
        self.session_manager = SessionManager()
        self.user_id = self.session_manager.get_current_user_id()
        self.debit_accounts_data = []
        self.payment_accounts_data = []
        self.currencies_data = []
        self.vendors_data = []
        self.locale_ar = QLocale(QLocale.Language.Arabic, QLocale.Country.SaudiArabia)
        self._load_initial_data()
        self._init_ui()
        self._connect_signals()
        self.refresh_vouchers_list()

    def _load_initial_data(self):
        try:
            self.debit_accounts_data = self.manager.get_debit_accounts_for_selection()
            self.payment_accounts_data = self.manager.get_payment_accounts_for_selection()
            self.currencies_data = self.manager.get_all_currencies_for_selection()
            self.vendors_data = self.manager.get_all_vendors_for_selection()
        except Exception as e: 
             QMessageBox.critical(self, "خطأ", f"فشل تحميل البيانات الأولية: {e}")

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        toolbar_layout = QHBoxLayout()
        
        self.new_voucher_button = QPushButton(QIcon.fromTheme("document-new"), " سند صرف جديد")
        self.duplicate_voucher_button = QPushButton(QIcon.fromTheme("edit-copy"), " تكرار المحدد")
        self.edit_voucher_button = QPushButton(QIcon.fromTheme("document-edit"), " تعديل المحدد")
        self.post_voucher_button = QPushButton(QIcon.fromTheme("document-send"), " ترحيل المحدد") 
        self.delete_voucher_button = QPushButton(QIcon.fromTheme("edit-delete"), " حذف المحدد")
        self.refresh_button = QPushButton(QIcon.fromTheme("view-refresh"), " تحديث")
        self.print_voucher_button = QPushButton("طباعة") # افترض أن لديك زر طباعة

        
        toolbar_layout.addWidget(self.new_voucher_button)
        toolbar_layout.addWidget(self.duplicate_voucher_button)
        toolbar_layout.addWidget(self.edit_voucher_button)
        toolbar_layout.addWidget(self.post_voucher_button)
        toolbar_layout.addWidget(self.delete_voucher_button)
        toolbar_layout.addWidget(self.refresh_button)
        toolbar_layout.addWidget(self.print_voucher_button)
        toolbar_layout.addStretch()
        main_layout.addLayout(toolbar_layout)
        
        self.vouchers_table = QTableWidget()
        self.vouchers_table.setColumnCount(7)
        self.vouchers_table.setHorizontalHeaderLabels(["ID", "رقم السند", "التاريخ", "المستفيد", "المبلغ", "العملة", "مرحل"])
        self.vouchers_table.setColumnHidden(0, True)
        header = self.vouchers_table.horizontalHeader()
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.vouchers_table.setAlternatingRowColors(True)
        self.vouchers_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.vouchers_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.vouchers_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        
        main_layout.addWidget(self.vouchers_table)
        
        self._update_action_buttons_state()

    def _connect_signals(self):
        # ... (نفس الكود من الإصدار السابق)
        self.new_voucher_button.clicked.connect(lambda: self.show_new_voucher_dialog())
        self.duplicate_voucher_button.clicked.connect(self._duplicate_selected_voucher)
        self.edit_voucher_button.clicked.connect(self._edit_selected_voucher)
        self.delete_voucher_button.clicked.connect(self._delete_selected_voucher)
        self.refresh_button.clicked.connect(self.refresh_vouchers_list)
        self.post_voucher_button.clicked.connect(self._post_selected_voucher)
        self.vouchers_table.doubleClicked.connect(self._edit_selected_voucher)
        self.vouchers_table.itemSelectionChanged.connect(self._update_action_buttons_state)

        self.print_voucher_button.clicked.connect(self._print_selected_voucher)


    def refresh_vouchers_list(self):
        # [تعديل] تفعيل الاستدعاء الحقيقي
        try:
            vouchers = self.manager.get_payment_vouchers_for_selection() or []
            self.vouchers_table.setRowCount(0)
            self.vouchers_table.setRowCount(len(vouchers))
            for row, voucher in enumerate(vouchers):
                self.vouchers_table.setItem(row, 0, QTableWidgetItem(str(voucher["id"])))
                self.vouchers_table.setItem(row, 1, QTableWidgetItem(voucher["voucher_number"]))
                self.vouchers_table.setItem(row, 2, QTableWidgetItem(voucher["voucher_date"]))
                self.vouchers_table.setItem(row, 3, QTableWidgetItem(voucher["payee_name"]))
                
                amount_val = float(voucher["total_amount"])
                amount_item = QTableWidgetItem(self.locale_ar.toString(amount_val, 'f', 2))
                amount_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.vouchers_table.setItem(row, 4, amount_item)
                
                self.vouchers_table.setItem(row, 5, QTableWidgetItem(voucher["currency_code"]))
                
                is_posted = voucher["is_posted"]
                status_item = QTableWidgetItem("نعم" if is_posted else "لا")
                status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                status_item.setForeground(QColor("green") if is_posted else QColor("red"))
                status_item.setData(Qt.ItemDataRole.UserRole, is_posted)
                self.vouchers_table.setItem(row, 6, status_item)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحديث قائمة السندات: {e}")
        finally:
            self._update_action_buttons_state()

    def show_new_voucher_dialog(self, duplicate_data=None):
        # [تعديل] تحديث الدالة لتقبل بيانات التكرار
        self._load_initial_data()
        dialog = PaymentVoucherDialog(
            manager=self.manager, user_id=self.user_id,
            debit_accounts=self.debit_accounts_data, payment_accounts=self.payment_accounts_data,
            vendors_data=self.vendors_data, currencies_data=self.currencies_data,
            duplicate_data=duplicate_data, # تمرير البيانات هنا
            parent=self
        )
        dialog.save_requested.connect(self.refresh_vouchers_list)
        dialog.exec()

    def _get_selected_row_data(self):
        # ... (نفس الكود من الإصدار السابق)
        selected_indexes = self.vouchers_table.selectionModel().selectedRows()
        if not selected_indexes: return None, None, None
        
        row = selected_indexes[0].row()
        voucher_id = int(self.vouchers_table.item(row, 0).text())
        is_posted = self.vouchers_table.item(row, 6).data(Qt.ItemDataRole.UserRole)
        voucher_number = self.vouchers_table.item(row, 1).text()
        return voucher_id, is_posted, voucher_number

    def _duplicate_selected_voucher(self):
        # [تعديل] تفعيل الاستدعاء الحقيقي
        voucher_id, _, voucher_number = self._get_selected_row_data()
        if voucher_id is None:
            QMessageBox.information(self, "تنبيه", "يرجى تحديد سند لتكراره.")
            return

        try:
            duplicate_data = self.manager.get_voucher_data_for_duplication(voucher_id)
            self.show_new_voucher_dialog(duplicate_data=duplicate_data)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل استرجاع بيانات السند للتكرار: {e}")

    def _edit_selected_voucher(self):
        # ... (نفس الكود من الإصدار السابق مع تعديل بسيط لاستدعاء الديالوج)
        voucher_id, is_posted, voucher_number = self._get_selected_row_data()
        if voucher_id is None: return
        if is_posted:
            QMessageBox.warning(self, "غير مسموح", f"لا يمكن تعديل السند رقم {voucher_number} لأنه مرحل.")
            return
        
        self._load_initial_data()
        dialog = PaymentVoucherDialog(
            manager=self.manager, user_id=self.user_id,
            debit_accounts=self.debit_accounts_data, payment_accounts=self.payment_accounts_data,
            vendors_data=self.vendors_data, currencies_data=self.currencies_data,
            voucher_id=voucher_id, parent=self
        )
        dialog.save_requested.connect(self.refresh_vouchers_list)
        dialog.exec()

    def _post_selected_voucher(self):
        # ... (نفس الكود من الإصدار السابق)
        voucher_id, is_posted, voucher_number = self._get_selected_row_data()
        if voucher_id is None: return
        if is_posted:
            QMessageBox.information(self, "مرحل بالفعل", f"السند رقم {voucher_number} مرحل بالفعل.")
            return
        
        reply = QMessageBox.question(self, "تأكيد الترحيل", f"هل أنت متأكد من رغبتك في ترحيل السند رقم {voucher_number}؟",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.manager.post_payment_voucher(voucher_id, self.user_id)
                QMessageBox.information(self, "نجاح", "تم ترحيل السند بنجاح.")
                self.refresh_vouchers_list()
            except Exception as e:
                QMessageBox.critical(self, "خطأ في الترحيل", f"فشل ترحيل السند: {e}")


    def _delete_selected_voucher(self):
        # ... (نفس الكود من الإصدار السابق)
        voucher_id, is_posted, voucher_number = self._get_selected_row_data()
        if voucher_id is None: return
        if is_posted:
            QMessageBox.warning(self, "غير مسموح", f"لا يمكن حذف السند رقم {voucher_number} لأنه مرحل.")
            return

        reply = QMessageBox.question(self, "تأكيد الحذف", f"هل أنت متأكد من رغبتك في حذف السند رقم {voucher_number}؟",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.manager.delete_payment_voucher(voucher_id, self.user_id)
                QMessageBox.information(self, "نجاح", f"تم حذف السند بنجاح.")
                self.refresh_vouchers_list()
            except Exception as e:
                QMessageBox.critical(self, "خطأ في الحذف", f"فشل حذف السند: {e}")

    def _print_selected_voucher(self):
        voucher_id, is_posted, voucher_number = self._get_selected_row_data()
        if voucher_id is None:
            QMessageBox.information(self, "تنبيه", "يرجى تحديد سند لطباعته.")
            return

        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.manager.generate_payment_voucher_pdf(voucher_id)
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path:
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ سند الصرف", os.path.basename(file_path), "PDF Files (*.pdf)")
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    # ... كود عرض الرسالة مع زر فتح الملف ...
                    msg_box = QMessageBox(self)
                    msg_box.setText(f"تم حفظ السند بنجاح في:\n{save_path}")
                    open_button = msg_box.addButton("فتح الملف", QMessageBox.ButtonRole.ActionRole)
                    msg_box.addButton("موافق", QMessageBox.ButtonRole.AcceptRole)
                    msg_box.exec()
                    if msg_box.clickedButton() == open_button:
                        QDesktopServices.openUrl(QUrl.fromLocalFile(save_path))
            else:
                QMessageBox.critical(self, "فشل الطباعة", message)
        except Exception as e:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ أثناء الطباعة: {e}")



    def _update_action_buttons_state(self):
        # ... (نفس الكود من الإصدار السابق)
        voucher_id, is_posted, _ = self._get_selected_row_data()
        has_selection = voucher_id is not None
        can_edit_delete_post = has_selection and not is_posted

        self.duplicate_voucher_button.setEnabled(has_selection)
        self.edit_voucher_button.setEnabled(can_edit_delete_post)
        self.delete_voucher_button.setEnabled(can_edit_delete_post)
        self.post_voucher_button.setEnabled(can_edit_delete_post)



if __name__ == '__main__':
    app = QApplication(sys.argv)
    main_window = PaymentVoucherWidget()
    main_window.setWindowTitle("إدارة سندات الصرف")
    main_window.show()
    sys.exit(app.exec())