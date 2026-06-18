# accounting_system/ui/purchases/purchase_order_widget.py

import datetime
from functools import partial
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QDateEdit,
    QDoubleSpinBox, QSpinBox, QHeaderView, QTextEdit, QGroupBox, QApplication,
    QAbstractItemView, QScrollArea, QFrame, QSizePolicy, QMenu,
    QDialog, QDialogButtonBox,QCompleter,QFileDialog, QSplitter, QGridLayout,QCheckBox,QStackedWidget
)
import traceback
from PyQt6.QtCore import Qt, QDate, pyqtSignal, QStringListModel, QVariant
from PyQt6.QtCore import Qt, QDate, pyqtSignal, QSize,QUrl
from PyQt6.QtGui import QIcon, QFont, QAction
from PyQt6.QtGui import QIcon, QFont, QDesktopServices
from ui.purchases.purchase_ui_styles import PurchaseUIStyles
from modules.purchases.purchase_manager import PurchaseManager
from core.session_manager import SessionManager
from modules.purchases.item_selection_dialog import ItemSelectionDialog # Import the new dialog
import os
import sys


# أضف هذا الكلاس وهذه الدالة في بداية الملف

class CustomDoubleSpinBox(QDoubleSpinBox):
    """حقل رقمي مخصص يزيل الأصفار العشرية غير الضرورية."""
    def textFromValue(self, value: float) -> str:
        s = f'{value:.{self.decimals()}f}'
        return s.rstrip('0').rstrip('.')

def format_decimal_string(value: float) -> str:
    """دالة مساعدة لتنسيق الأرقام كنص بدون أصفار عشرية زائدة."""
    s = f'{value:,.2f}'
    if '.' in s:
        s = s.rstrip('0').rstrip('.')
    return s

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
# --- Fallback for PurchaseUIStyles if not available ---
class PurchaseUIStyles:
    HEADER_FONT = QFont("Arial", 12, QFont.Weight.Bold)
    @staticmethod
    def get_status_style_sheet(status_text):
        # Basic styling, can be expanded
        if status_text.lower() in ["draft", "مسودة"]:
            return "color: #E67E22; font-weight: bold;" # Orange
        elif status_text.lower() in ["approved", "معتمدة"]:
            return "color: #2ECC71; font-weight: bold;" # Green
        elif status_text.lower() in ["cancelled", "ملغاة"]:
            return "color: #E74C3C; font-weight: bold;" # Red
        elif status_text.lower() in ["fully received", "partially received", "closed"]:
            return "color: #3498DB; font-weight: bold;" # Blue
        return "font-weight: bold;"
# --- الودجت الفرعية لرأس أمر الشراء ---
class PurchaseOrderHeaderWidget(QWidget):
    landed_costs_changed = pyqtSignal()

    def __init__(self, purchase_manager, parent=None):
        super().__init__(parent)
        self.purchase_manager = purchase_manager
        self.all_accounts = [] 

        self.init_ui()
        self.currency_combo.currentIndexChanged.connect(self._on_currency_changed)
        # <<-- ربط الإشارة الجديدة
        self.payee_type_combo.currentIndexChanged.connect(self._on_payee_type_changed)

    def init_ui(self):
        # The layout of this widget is intentionally empty.
        
        # --- تعريف الأدوات ---
        self.po_number_label = QLabel("...")
        self.po_status_label = QLabel("")
        
        # <<-- بداية أدوات المستفيد الجديدة
        self.payee_type_combo = QComboBox()
        self.payee_type_combo.addItems(["اختر النوع...", "مورد", "عميل", "حساب آخر", "مستفيد خارجي"])
        self.payee_type_combo.setPlaceholderText("اختر نوع المستفيد...")

        # حاوية لتبديل حقول الإدخال
        self.payee_input_stack = QStackedWidget()

        # الواجهة 0: فارغة (عندما لا يتم اختيار نوع)
        self.payee_input_stack.addWidget(QWidget())

        # الواجهة 1: الموردين
        self.vendor_combo = QComboBox()
        self.vendor_combo.setPlaceholderText("اختر موردًا...")
        self.payee_input_stack.addWidget(self.vendor_combo)
        
        # الواجهة 2: العملاء
        self.customer_combo = QComboBox()
        self.customer_combo.setPlaceholderText("اختر عميلاً...")
        self.payee_input_stack.addWidget(self.customer_combo)

        # الواجهة 3: الحسابات
        self.account_combo = QComboBox()
        self.account_combo.setPlaceholderText("اختر حسابًا...")
        self.payee_input_stack.addWidget(self.account_combo)
        
        # الواجهة 4: مستفيد خارجي
        self.external_payee_input = QLineEdit()
        self.external_payee_input.setPlaceholderText("ادخل اسم المستفيد الخارجي...")
        self.payee_input_stack.addWidget(self.external_payee_input)
        # <<-- نهاية أدوات المستفيد الجديدة

        self.is_international_checkbox = QCheckBox("مورد دولي؟")
        self.is_international_checkbox.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        
        self.order_date_edit = QDateEdit(QDate.currentDate())
        self.order_date_edit.setCalendarPopup(True)
        self.order_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.expected_delivery_date_edit = QDateEdit(QDate.currentDate().addDays(7))
        self.expected_delivery_date_edit.setCalendarPopup(True)
        self.expected_delivery_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.currency_combo = QComboBox()
        self.currency_combo.setPlaceholderText("اختر عملة...")
        self.payment_term_combo = QComboBox()
        self.payment_term_combo.setPlaceholderText("اختر شرط دفع...")
        self.shipping_address_input = QTextEdit()
        self.shipping_address_input.setFixedHeight(60)
        self.notes_input = QTextEdit()
        self.notes_input.setFixedHeight(60)
        self.exchange_rate_label = QLabel("سعر الصرف:")
        self.exchange_rate_spinbox = CustomDoubleSpinBox()
        self.exchange_rate_spinbox.setDecimals(4)
        self.exchange_rate_spinbox.setRange(0.0001, 1000000.0)
        self.exchange_rate_spinbox.setValue(1.0)
        
        self.landed_costs_group = QGroupBox("التكاليف الإضافية")
        self.landed_costs_group.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        landed_costs_layout = QFormLayout(self.landed_costs_group)
        landed_costs_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.shipping_fees_spinbox = CustomDoubleSpinBox(); self.shipping_fees_spinbox.setRange(0, 99999999)
        self.shipping_account_combo = QComboBox()
        shipping_layout = QHBoxLayout(); shipping_layout.addWidget(self.shipping_fees_spinbox, 1); shipping_layout.addWidget(self.shipping_account_combo, 2)
        landed_costs_layout.addRow("رسوم وحساب الشحن:", shipping_layout)
        self.customs_fees_spinbox = CustomDoubleSpinBox(); self.customs_fees_spinbox.setRange(0, 99999999)
        self.customs_account_combo = QComboBox()
        customs_layout = QHBoxLayout(); customs_layout.addWidget(self.customs_fees_spinbox, 1); customs_layout.addWidget(self.customs_account_combo, 2)
        landed_costs_layout.addRow("رسوم وحساب الجمارك:", customs_layout)
        self.insurance_fees_spinbox = CustomDoubleSpinBox(); self.insurance_fees_spinbox.setRange(0, 99999999)
        self.insurance_account_combo = QComboBox()
        insurance_layout = QHBoxLayout(); insurance_layout.addWidget(self.insurance_fees_spinbox, 1); insurance_layout.addWidget(self.insurance_account_combo, 2)
        landed_costs_layout.addRow("رسوم وحساب التأمين:", insurance_layout)
        self.other_taxes_fees_spinbox = CustomDoubleSpinBox(); self.other_taxes_fees_spinbox.setRange(0, 99999999)
        self.other_taxes_account_combo = QComboBox()
        other_layout = QHBoxLayout(); other_layout.addWidget(self.other_taxes_fees_spinbox, 1); other_layout.addWidget(self.other_taxes_account_combo, 2)
        landed_costs_layout.addRow("رسوم/ضرائب وحساب أخرى:", other_layout)
        for combo in [self.shipping_account_combo, self.customs_account_combo, self.insurance_account_combo, self.other_taxes_account_combo]:
            combo.setPlaceholderText("اختر حساب المصروف...")
        for spinbox in [self.shipping_fees_spinbox, self.customs_fees_spinbox, self.insurance_fees_spinbox, self.other_taxes_fees_spinbox]:
            spinbox.valueChanged.connect(self.landed_costs_changed.emit)
            spinbox.setDecimals(2)
            
        self.landed_costs_group.hide()
        self.po_number_label.setFont(PurchaseUIStyles.HEADER_FONT)
        self.po_status_label.setFont(PurchaseUIStyles.HEADER_FONT)
        self.exchange_rate_label.hide()
        self.exchange_rate_spinbox.hide()

    def _on_payee_type_changed(self, index):
        """
        (دالة جديدة)
        تتحكم في الواجهة التي تظهر للمستخدم بناءً على نوع المستفيد المختار.
        """
        self.payee_input_stack.setCurrentIndex(index)
        # إظهار وإخفاء مربع "مورد دولي" فقط إذا كان النوع "مورد"
        self.is_international_checkbox.setVisible(index == 1) # 1 هو فهرس "مورد"


    def load_initial_lookups(self):
        try:
            # <<-- بداية تعديل تحميل البيانات
            # تحميل الموردين
            self.vendor_combo.clear()
            self.vendor_combo.addItem("اختر موردًا...", None)
            vendors = self.purchase_manager.get_active_vendors_for_selection()
            if vendors:
                for v in vendors:
                    self.vendor_combo.addItem(v['full_name_company'], v['id'])
            
            # تحميل العملاء
            self.customer_combo.clear()
            self.customer_combo.addItem("اختر عميلاً...", None)
            customers = self.purchase_manager.get_customers_for_selection()
            if customers:
                for c in customers:
                    self.customer_combo.addItem(c['full_name_company'], c['id'])
            
            # تحميل الحسابات
            self.account_combo.clear()
            self.account_combo.addItem("اختر حسابًا...", None)
            accounts = self.purchase_manager.get_sub_accounts_for_po()
            if accounts:
                for acc in accounts:
                    self.account_combo.addItem(f"{acc['account_code']} - {acc['account_name']}", acc['id'])
            
            # <<-- نهاية تعديل تحميل البيانات
            
            self.payment_term_combo.clear()
            self.payment_term_combo.addItem("اختر شرط دفع...", None)
            payment_terms = self.purchase_manager.get_payment_terms_for_selection()
            if payment_terms:
                for pt in payment_terms: self.payment_term_combo.addItem(pt['name'], pt['id'])

            self.currency_combo.clear()
            self.currency_combo.addItem("اختر عملة...", None)
            currencies = self.purchase_manager.get_currencies_for_selection()
            if currencies:
                for currency in currencies: self.currency_combo.addItem(currency['currency_name'], currency)
            
            self.all_accounts = self.purchase_manager.get_active_expense_or_inventory_accounts()
            for combo in [self.shipping_account_combo, self.customs_account_combo, self.insurance_account_combo, self.other_taxes_account_combo]:
                combo.clear()
                combo.addItem("اختر حساب...", None)
                if self.all_accounts:
                    for acc in self.all_accounts:
                        combo.addItem(f"{acc['account_code']} - {acc['account_name']}", acc['id'])

        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل البيانات الأولية: {e}")


    def _on_currency_changed(self, index):
        currency_data = self.currency_combo.itemData(index)
        if currency_data and not currency_data.get('is_base_currency'):
            self.exchange_rate_label.show()
            self.exchange_rate_spinbox.show()
            self.exchange_rate_spinbox.setValue(float(currency_data.get('exchange_rate', 1.0)))
        else:
            self.exchange_rate_label.hide()
            self.exchange_rate_spinbox.hide()
            self.exchange_rate_spinbox.setValue(1.0)

    # استبدل هذه الدالة بالكامل داخل كلاس PurchaseOrderHeaderWidget

    def set_header_data(self, header_data: dict, status_text: str):
        self.po_number_label.setText(header_data.get('po_number', '...'))
        self.po_status_label.setText(status_text)
        self.po_status_label.setStyleSheet(PurchaseUIStyles.get_status_style_sheet(status_text))

        # تعيين بيانات المستفيد
        payee_type = header_data.get('payee_type')
        payee_id = header_data.get('payee_id')
        
        if payee_type == 'vendor':
            self.payee_type_combo.setCurrentIndex(1)
            vendor_idx = self.vendor_combo.findData(payee_id)
            self.vendor_combo.setCurrentIndex(vendor_idx if vendor_idx != -1 else 0)
        elif payee_type == 'customer':
            self.payee_type_combo.setCurrentIndex(2)
            customer_idx = self.customer_combo.findData(payee_id)
            self.customer_combo.setCurrentIndex(customer_idx if customer_idx != -1 else 0)
        elif payee_type == 'account':
            self.payee_type_combo.setCurrentIndex(3)
            account_idx = self.account_combo.findData(payee_id)
            self.account_combo.setCurrentIndex(account_idx if account_idx != -1 else 0)
        elif payee_type == 'external':
            self.payee_type_combo.setCurrentIndex(4)
            self.external_payee_input.setText(header_data.get('external_payee_name', ''))
        else:
            self.payee_type_combo.setCurrentIndex(0)
        
        self._on_payee_type_changed(self.payee_type_combo.currentIndex())
        
        # تعيين باقي بيانات الرأس
        payment_term_idx = self.payment_term_combo.findData(header_data.get('payment_term_id'))
        self.payment_term_combo.setCurrentIndex(payment_term_idx if payment_term_idx != -1 else 0)

        currency_id_to_find = header_data.get('currency_id')
        for i in range(self.currency_combo.count()):
            c_data = self.currency_combo.itemData(i)
            if c_data and c_data.get('id') == currency_id_to_find:
                self.currency_combo.setCurrentIndex(i)
                break
        
        order_date_str = header_data.get('order_date', '')
        if order_date_str:
            self.order_date_edit.setDate(QDate.fromString(order_date_str.split(' ')[0], "yyyy-MM-dd"))

        delivery_date_str = header_data.get('expected_delivery_date', '')
        if delivery_date_str:
            self.expected_delivery_date_edit.setDate(QDate.fromString(delivery_date_str.split(' ')[0], "yyyy-MM-dd"))
            
        self.shipping_address_input.setPlainText(header_data.get('shipping_address', ''))
        self.notes_input.setPlainText(header_data.get('notes', ''))
        
        # تعيين قيم التكاليف الإضافية
        self.shipping_fees_spinbox.setValue(float(header_data.get('shipping_fees', 0.0)))
        self.customs_fees_spinbox.setValue(float(header_data.get('customs_fees', 0.0)))
        self.insurance_fees_spinbox.setValue(float(header_data.get('insurance_fees', 0.0)))
        self.other_taxes_fees_spinbox.setValue(float(header_data.get('other_taxes_fees', 0.0)))
        
        ship_acc_idx = self.shipping_account_combo.findData(header_data.get('shipping_account_id'))
        self.shipping_account_combo.setCurrentIndex(ship_acc_idx if ship_acc_idx != -1 else 0)
        
        customs_acc_idx = self.customs_account_combo.findData(header_data.get('customs_account_id'))
        self.customs_account_combo.setCurrentIndex(customs_acc_idx if customs_acc_idx != -1 else 0)
        
        ins_acc_idx = self.insurance_account_combo.findData(header_data.get('insurance_account_id'))
        self.insurance_account_combo.setCurrentIndex(ins_acc_idx if ins_acc_idx != -1 else 0)
        
        other_acc_idx = self.other_taxes_account_combo.findData(header_data.get('other_taxes_account_id'))
        self.other_taxes_account_combo.setCurrentIndex(other_acc_idx if other_acc_idx != -1 else 0)

        # <<< بداية الجزء المضاف لحل المشكلة >>>
        # تفعيل خيار "مورد دولي" وإظهار الحقول إذا كانت هناك تكاليف إضافية محفوظة
        total_landed_costs = (
            float(header_data.get('shipping_fees', 0.0)) +
            float(header_data.get('customs_fees', 0.0)) +
            float(header_data.get('insurance_fees', 0.0)) +
            float(header_data.get('other_taxes_fees', 0.0))
        )
        
        # نوقف الإشارات مؤقتًا لمنع استدعاء الدالة toggle_landed_costs_visibility بشكل غير ضروري
        self.is_international_checkbox.blockSignals(True)
        if total_landed_costs > 0:
            self.is_international_checkbox.setChecked(True)
            self.landed_costs_group.setVisible(True)
        else:
            self.is_international_checkbox.setChecked(False)
            self.landed_costs_group.setVisible(False)
        self.is_international_checkbox.blockSignals(False)
        



    def get_header_data(self) -> dict:
        currency_data = self.currency_combo.currentData()

        data = {
            'po_number': self.po_number_label.text().strip(),
            'order_date': self.order_date_edit.date().toString("yyyy-MM-dd"),
            'expected_delivery_date': self.expected_delivery_date_edit.date().toString("yyyy-MM-dd"),
            'payment_term_id': self.payment_term_combo.currentData(),
            'shipping_address': self.shipping_address_input.toPlainText().strip(),
            'notes': self.notes_input.toPlainText().strip(),
            'currency_id': currency_data['id'] if currency_data else None,
            'exchange_rate': self.exchange_rate_spinbox.value(),
            'payee_type': None,
            'payee_id': None,
            'external_payee_name': None,
        }
        
        payee_type_index = self.payee_type_combo.currentIndex()
        if payee_type_index == 1: # مورد
            data['payee_type'] = 'vendor'
            data['payee_id'] = self.vendor_combo.currentData()
        elif payee_type_index == 2: # عميل
            data['payee_type'] = 'customer'
            data['payee_id'] = self.customer_combo.currentData()
        elif payee_type_index == 3: # حساب
            data['payee_type'] = 'account'
            data['payee_id'] = self.account_combo.currentData()
        elif payee_type_index == 4: # خارجي
            data['payee_type'] = 'external'
            data['external_payee_name'] = self.external_payee_input.text().strip()

        # <<< تعديل: تم حذف التحقق من isVisible هنا >>>
        # ستقوم الدالة الآن بقراءة القيم من الحقول مباشرة في كل الحالات
        data.update({
            'shipping_fees': self.shipping_fees_spinbox.value(),
            'shipping_account_id': self.shipping_account_combo.currentData(),
            'customs_fees': self.customs_fees_spinbox.value(),
            'customs_account_id': self.customs_account_combo.currentData(),
            'insurance_fees': self.insurance_fees_spinbox.value(),
            'insurance_account_id': self.insurance_account_combo.currentData(),
            'other_taxes_fees': self.other_taxes_fees_spinbox.value(),
            'other_taxes_account_id': self.other_taxes_account_combo.currentData(),
        })
        
        return data

        # --- ⛔ نهاية الحل ---
    def clear_form(self, new_po_number: str):
        self.po_number_label.setText(new_po_number)
        self.po_status_label.setText("مسودة")
        self.po_status_label.setStyleSheet(PurchaseUIStyles.get_status_style_sheet("مسودة"))
        
        # <<-- تعديل تصفير حقول المستفيد
        self.payee_type_combo.setCurrentIndex(0)
        self.vendor_combo.setCurrentIndex(0)
        self.customer_combo.setCurrentIndex(0)
        self.account_combo.setCurrentIndex(0)
        self.external_payee_input.clear()

        self.order_date_edit.setDate(QDate.currentDate())
        self.expected_delivery_date_edit.setDate(QDate.currentDate().addDays(7))
        self.currency_combo.setCurrentIndex(0)
        self.payment_term_combo.setCurrentIndex(0)
        self.shipping_address_input.clear()
        self.notes_input.clear()
        self.payee_type_combo.setFocus()

    def set_editable(self, editable: bool):
        # <<-- تعديل الأدوات التي يتم تمكينها/تعطيلها
        widgets_to_toggle = [
            self.payee_type_combo, self.vendor_combo, self.customer_combo,
            self.account_combo, self.external_payee_input,
            self.order_date_edit, self.expected_delivery_date_edit,
            self.currency_combo, self.payment_term_combo, self.exchange_rate_spinbox,
            self.shipping_fees_spinbox, self.shipping_account_combo,
            self.customs_fees_spinbox, self.customs_account_combo,
            self.insurance_fees_spinbox, self.insurance_account_combo,
            self.other_taxes_fees_spinbox, self.other_taxes_account_combo
        ]
        for widget in widgets_to_toggle:
            widget.setEnabled(editable)
        
        self.shipping_address_input.setReadOnly(not editable)
        self.notes_input.setReadOnly(not editable)
# --- الودجت الفرعية لبنود أمر الشراء ---
class PurchaseOrderItemsWidget(QWidget):
    items_changed = pyqtSignal()

    def __init__(self, purchase_manager, parent=None):
        super().__init__(parent)
        self.purchase_manager = purchase_manager
        self.warehouses_list = [] 
        self.current_po_id: int | None = None
        self.current_po_status: str = "Draft"
        self._load_warehouses() 
        self.init_ui()

    def _load_warehouses(self):
        try:
            self.warehouses_list = self.purchase_manager.get_active_warehouses_for_selection()
        except Exception as e:
            self.warehouses_list = []
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة المخازن: {e}")


    def init_ui(self):
        items_layout = QVBoxLayout(self)
        items_layout.setContentsMargins(0, 0, 0, 0)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.po_items_table = QTableWidget()
        self.po_items_table.setObjectName("poItemsTable")
        self.po_items_table.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        
        # <<< تعديل: تم تحديث عدد ورؤوس الأعمدة >>>
        self.po_items_table.setColumnCount(12)
        self.po_items_table.setHorizontalHeaderLabels([
            "الإجمالي", "التكلفة النهائية للوحدة", "خصم %", "سعر الوحدة*", "الوحدة*", "المخزن*",
            "الكمية*", "اسم الصنف", "كود الصنف", "حذف",
            "ItemID_hidden", "WarehouseID_hidden"
        ])

        # <<< تعديل: إعادة فهرسة الأعمدة >>>
        self.col_total = 0
        self.col_landed_cost = 1 # <<< عمود جديد
        self.col_discount = 2
        self.col_price = 3
        self.col_uom = 4
        self.col_warehouse = 5 
        self.col_qty = 6
        self.col_name = 7
        self.col_code = 8
        self.col_delete = 9
        self.col_item_id_hidden = 10
        self.col_warehouse_id_hidden = 11

        self.po_items_table.setColumnHidden(self.col_item_id_hidden, True)
        self.po_items_table.setColumnHidden(self.col_warehouse_id_hidden, True)
        
        header = self.po_items_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.col_name, QHeaderView.ResizeMode.Interactive); header.resizeSection(self.col_name, 250)
        header.setSectionResizeMode(self.col_code, QHeaderView.ResizeMode.Interactive); header.resizeSection(self.col_code, 120) 
        header.setSectionResizeMode(self.col_qty, QHeaderView.ResizeMode.Interactive); header.resizeSection(self.col_qty, 80) 
        header.setSectionResizeMode(self.col_uom, QHeaderView.ResizeMode.Interactive); header.resizeSection(self.col_uom, 100)
        header.setSectionResizeMode(self.col_warehouse, QHeaderView.ResizeMode.Interactive); header.resizeSection(self.col_warehouse, 150)
        header.setSectionResizeMode(self.col_delete, QHeaderView.ResizeMode.Fixed); header.resizeSection(self.col_delete, 50)
        
        items_layout.addWidget(self.po_items_table)

        item_actions_layout = QHBoxLayout()
        self.search_add_item_button = QPushButton("إضافة/بحث عن صنف")
        self.search_add_item_button.setObjectName("searchAddItemPOButton")
        self.search_add_item_button.setIcon(QIcon.fromTheme("list-add", QIcon(resource_path("assets/icons/add_item.png"))))
        self.search_add_item_button.clicked.connect(self.open_item_selection_dialog)
        item_actions_layout.addWidget(self.search_add_item_button)
        item_actions_layout.addStretch()
        items_layout.addLayout(item_actions_layout)

    
    # أضف هذه الدالة الجديدة داخل كلاس PurchaseOrderItemsWidget

    def _on_uom_changed(self, row, index):
        uom_combo = self.po_items_table.cellWidget(row, self.col_uom)
        price_spinbox = self.po_items_table.cellWidget(row, self.col_price)
        
        if not uom_combo or not price_spinbox:
            return

        unit_data = uom_combo.itemData(index)
        if unit_data and 'purchase_price' in unit_data:
            price = unit_data.get('purchase_price')
            price_spinbox.setValue(float(price) if price is not None else 0.0)
        
        self.update_po_line_total(row)

    def open_item_selection_dialog(self):
        if not (self.current_po_status.lower() == 'draft' or self.current_po_status.lower() == 'مسودة' or self.current_po_id is None):
            QMessageBox.warning(self, "غير مسموح", "لا يمكن إضافة بنود إلا إذا كان أمر الشراء في حالة 'مسودة' أو جديدًا.")
            return

        dialog = ItemSelectionDialog(self.purchase_manager, self, multi_select=True) 
        if dialog.exec():
            selected_items = dialog.get_selected_items()
            for item_data_from_dialog in selected_items:
                existing_row = -1
                for r in range(self.po_items_table.rowCount()):
                    id_cell = self.po_items_table.item(r, self.col_item_id_hidden) 
                    if id_cell and id_cell.text() == str(item_data_from_dialog.get('id')):
                        existing_row = r
                        break
                
                if existing_row != -1:
                    qty_widget = self.po_items_table.cellWidget(existing_row, self.col_qty)
                    if qty_widget:
                        current_qty = qty_widget.value()
                        qty_widget.setValue(current_qty + 1) 
                else:
                    self.add_item_row_to_po(item_data_from_dialog, from_dialog=True)
            self.items_changed.emit()


    # استبدل هذه الدالة بالكامل داخل كلاس PurchaseOrderItemsWidget

    def add_item_row_to_po(self, item_data: dict | None = None, from_dialog=False):
        row_position = self.po_items_table.rowCount()
        self.po_items_table.insertRow(row_position)

        # الأعمدة التي لا تتطلب تفاعل مباشر
        item_code_label = QLabel(item_data.get("item_code", ""))
        self.po_items_table.setCellWidget(row_position, self.col_code, item_code_label)

        item_name_label = QLabel(item_data.get("name_ar", ""))
        self.po_items_table.setCellWidget(row_position, self.col_name, item_name_label)
        
        line_total_label = QLabel("0.00")
        self.po_items_table.setCellWidget(row_position, self.col_total, line_total_label)
        
        # <<< بداية التعديل: إنشاء قائمة منسدلة للوحدة >>>
        uom_combo = QComboBox()
        units = self.purchase_manager.item_manager.get_units_for_item(item_data['id'])
        base_unit_id = item_data.get('base_unit_of_measure_id')
        default_index = 0
        if units:
            for i, unit in enumerate(units):
                uom_combo.addItem(unit['name'], unit)
                if unit['id'] == base_unit_id:
                    default_index = i
        uom_combo.currentIndexChanged.connect(partial(self._on_uom_changed, row_position))
        self.po_items_table.setCellWidget(row_position, self.col_uom, uom_combo)
        
        # حقل الكمية
        qty_spinbox = CustomDoubleSpinBox()
        qty_spinbox.setRange(0.001, 999999.999)
        qty_spinbox.setDecimals(3)
        qty_val = 1.0 if from_dialog else float(item_data.get('quantity_in_selected_unit', 1.0))
        qty_spinbox.setValue(qty_val)
        qty_spinbox.valueChanged.connect(lambda: self.update_po_line_total(row_position))
        self.po_items_table.setCellWidget(row_position, self.col_qty, qty_spinbox)

        # حقل السعر
        price_spinbox = CustomDoubleSpinBox()
        price_spinbox.setRange(0.00, 99999999.99)
        price_spinbox.setDecimals(2)
        price_val = float(item_data.get('price_in_selected_unit', item_data.get('default_purchase_price', 0.0)))
        price_spinbox.setValue(price_val)
        price_spinbox.valueChanged.connect(lambda: self.update_po_line_total(row_position))
        self.po_items_table.setCellWidget(row_position, self.col_price, price_spinbox)
        
        # حقل الخصم
        disc_perc_spinbox = CustomDoubleSpinBox()
        disc_perc_spinbox.setRange(0.00, 100.00)
        disc_perc_spinbox.setDecimals(2)
        disc_val = float(item_data.get('discount_percentage', 0.0))
        disc_perc_spinbox.setValue(disc_val)
        disc_perc_spinbox.valueChanged.connect(lambda: self.update_po_line_total(row_position))
        self.po_items_table.setCellWidget(row_position, self.col_discount, disc_perc_spinbox)

        # قائمة المخازن
        warehouse_combo = QComboBox()
        if self.warehouses_list:
            for w in self.warehouses_list:
                warehouse_combo.addItem(w['name'], w['id'])
        wh_idx = warehouse_combo.findData(item_data.get('warehouse_id'))
        if wh_idx != -1:
            warehouse_combo.setCurrentIndex(wh_idx)
        self.po_items_table.setCellWidget(row_position, self.col_warehouse, warehouse_combo)

        # زر الحذف
        delete_row_button = QPushButton("حذف")
        delete_row_button.clicked.connect(lambda checked=False, r=row_position: self.remove_item_row_from_po(r))
        self.po_items_table.setCellWidget(row_position, self.col_delete, delete_row_button)

        # البيانات المخفية
        self.po_items_table.setItem(row_position, self.col_item_id_hidden, QTableWidgetItem(str(item_data.get('id', ''))))
        self.po_items_table.setItem(row_position, self.col_warehouse_id_hidden, QTableWidgetItem(str(warehouse_combo.currentData())))
        
        # تحديث السعر والإجمالي لأول مرة
        uom_combo.setCurrentIndex(default_index)
        self._on_uom_changed(row_position, default_index)
        
        self.set_row_editable_state(row_position, True)

    def set_row_editable_state(self, row, editable):
    # --- التصحيح ---
    # تم حذف self.col_tax من هذه القائمة
        for col_idx in [self.col_qty, self.col_price, self.col_discount, self.col_warehouse]:
            widget = self.po_items_table.cellWidget(row, col_idx)
            if widget:
                widget.setEnabled(editable)
        del_btn = self.po_items_table.cellWidget(row, self.col_delete)
        if del_btn:
            del_btn.setEnabled(editable)



    def update_po_line_total(self, row: int):
        try:
            qty_widget = self.po_items_table.cellWidget(row, self.col_qty)
            price_widget = self.po_items_table.cellWidget(row, self.col_price)
            disc_perc_widget = self.po_items_table.cellWidget(row, self.col_discount)
            total_widget = self.po_items_table.cellWidget(row, self.col_total) 

            if not (qty_widget and price_widget and disc_perc_widget and total_widget):
                if total_widget: total_widget.setText("0.00")
                return

            quantity = qty_widget.value()
            unit_price = price_widget.value()
            discount_percentage = disc_perc_widget.value()
            tax_percentage = 0.0 # الضريبة الآن دائمًا صفر

            line_calcs = self.purchase_manager._calculate_item_line_totals(quantity, unit_price, discount_percentage, tax_percentage)
            total_widget.setText(f"{line_calcs['total_line_amount']:.2f}")
            
        except Exception as e:
            print(f"Error calculating line total for PO item at row {row}: {e}")
            total_label_error = self.po_items_table.cellWidget(row, self.col_total)
            if total_label_error: total_label_error.setText("خطأ")
        self.items_changed.emit()


    def get_all_items_data(self) -> list[dict] | None:
        po_items = []
        for row in range(self.po_items_table.rowCount()):
            try:
                item_id_cell = self.po_items_table.item(row, self.col_item_id_hidden)
                if not (item_id_cell and item_id_cell.text()): continue

                item_id = int(item_id_cell.text())
                
                uom_combo = self.po_items_table.cellWidget(row, self.col_uom)
                qty_spinbox = self.po_items_table.cellWidget(row, self.col_qty)
                price_spinbox = self.po_items_table.cellWidget(row, self.col_price)
                disc_perc_spinbox = self.po_items_table.cellWidget(row, self.col_discount)
                warehouse_combo = self.po_items_table.cellWidget(row, self.col_warehouse)
                desc_widget = self.po_items_table.cellWidget(row, self.col_name)

                if not all([uom_combo, qty_spinbox, price_spinbox, disc_perc_spinbox, warehouse_combo, desc_widget]):
                    QMessageBox.warning(self, "خطأ في البند", f"بيانات البند غير كاملة في الصف {row+1}.")
                    return None
                
                unit_data = uom_combo.currentData()
                if not unit_data:
                    QMessageBox.warning(self, "خطأ في البند", f"الرجاء اختيار وحدة في الصف {row+1}.")
                    return None

                quantity = qty_spinbox.value()
                if quantity <= 0: continue 

                po_items.append({
                    'item_id': item_id,
                    'description': desc_widget.text().strip(), 
                    'quantity_in_selected_unit': quantity,
                    'price_in_selected_unit': price_spinbox.value(),
                    'unit_of_measure_id': unit_data['id'],
                    'warehouse_id': warehouse_combo.currentData(),
                    'discount_percentage': disc_perc_spinbox.value(),
                    'tax_rate': 0.0 # الضريبة دائمًا صفر
                })
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"خطأ في تجميع بيانات الصف {row+1}: {e}")
                return None
        return po_items


    def set_items_data(self, items_data_db: list[dict], current_po_id_main: int | None, current_po_status_main: str):
        self.current_po_id = current_po_id_main
        self.current_po_status = current_po_status_main
        self.po_items_table.setRowCount(0)

        if items_data_db:
            for item_db in items_data_db:
                # تجهيز البيانات للدالة add_item_row_to_po
                mapped_item_data = {
                    'id': item_db.get('item_id'),
                    'item_code': item_db.get('item_code', ''),
                    'name_ar': item_db.get('item_name', item_db.get('description', '')),
                    'quantity_in_selected_unit': item_db.get('quantity_in_selected_unit', 0.0),
                    'price_in_selected_unit': item_db.get('price_in_selected_unit', 0.0),
                    'unit_of_measure_id': item_db.get('unit_of_measure_id'),
                    'discount_percentage': item_db.get('discount_percentage', 0.0),
                    'warehouse_id': item_db.get('warehouse_id')
                }
                self.add_item_row_to_po(mapped_item_data, from_dialog=False)

                # --- تحديد الوحدة الصحيحة في القائمة المنسدلة ---
                row_idx = self.po_items_table.rowCount() - 1
                uom_combo = self.po_items_table.cellWidget(row_idx, self.col_uom)
                uom_id_to_find = item_db.get('unit_of_measure_id')
                if uom_combo and uom_id_to_find:
                    for i in range(uom_combo.count()):
                        unit_data = uom_combo.itemData(i)
                        if unit_data and unit_data.get('id') == uom_id_to_find:
                            uom_combo.setCurrentIndex(i)
                            break
        
        is_editable_po = current_po_status_main.lower() in ['draft', 'مسودة']
        self.set_editable(is_editable_po)
        self.items_changed.emit()
        
    def set_editable(self, editable: bool):
        self.search_add_item_button.setEnabled(editable)
        for row in range(self.po_items_table.rowCount()):
            self.set_row_editable_state(row, editable)

    def remove_item_row_from_po(self, row_to_remove: int):
        if 0 <= row_to_remove < self.po_items_table.rowCount():
            self.po_items_table.removeRow(row_to_remove)
            self.items_changed.emit()


class PurchaseOrderTotalsWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        totals_frame = QFrame()
        totals_frame.setFrameShape(QFrame.Shape.StyledPanel)
        
        grid_layout = QGridLayout(totals_frame)
        grid_layout.setColumnStretch(1, 1)
        grid_layout.setVerticalSpacing(10)
        
        self.subtotal_label = QLabel("0.00")
        self.total_discount_label = QLabel("0.00")
        # تم حذف total_tax_label
        self.landed_costs_label = QLabel("0.00") 
        self.grand_total_label = QLabel("0.00")
        
        # (بقية كود إعداد الخطوط يبقى كما هو)
        bold_font = self.font()
        bold_font.setBold(True)

        self.subtotal_label.setFont(bold_font)
        self.subtotal_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.total_discount_label.setFont(bold_font)
        self.total_discount_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.landed_costs_label.setFont(bold_font)
        self.landed_costs_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        grand_total_font = QFont("Arial", 14, QFont.Weight.Bold)
        self.grand_total_label.setFont(grand_total_font)
        self.grand_total_label.setStyleSheet("color: #2E7D32;")
        self.grand_total_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        
        grand_total_title = QLabel("المجموع الكلي:")
        grand_total_title.setFont(grand_total_font)
        
        # تحديث إضافة العناصر للشبكة بعد حذف الضريبة
        grid_layout.addWidget(QLabel("الإجمالي الفرعي:"), 0, 1)
        grid_layout.addWidget(self.subtotal_label, 0, 0)
        
        grid_layout.addWidget(QLabel("إجمالي الخصم:"), 1, 1)
        grid_layout.addWidget(self.total_discount_label, 1, 0)

        grid_layout.addWidget(QLabel("تكاليف إضافية:"), 2, 1)
        grid_layout.addWidget(self.landed_costs_label, 2, 0)
        
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        grid_layout.addWidget(separator, 3, 0, 1, 2)
        
        grid_layout.addWidget(grand_total_title, 4, 1)
        grid_layout.addWidget(self.grand_total_label, 4, 0)

        main_layout.addWidget(totals_frame)
    
        
    def update_display_totals(self, subtotal: float, discount: float, landed_costs: float, grand_total: float):
        self.subtotal_label.setText(format_decimal_string(subtotal))
        self.total_discount_label.setText(format_decimal_string(discount))
        self.landed_costs_label.setText(format_decimal_string(landed_costs))
        self.grand_total_label.setText(format_decimal_string(grand_total))
# --- نافذة إدخال/تعديل أمر الشراء ---
class PurchaseOrderEntryDialog(QDialog):
    purchase_order_saved_signal = pyqtSignal(int)

    PERMISSION_MANAGE = "purchases.po.create"

    def __init__(self, purchase_manager: PurchaseManager, user_id: int, current_po_id: int | None = None, parent=None):
        super().__init__(parent)
        self.purchase_manager = purchase_manager
        self.user_id = user_id
        self.current_po_id = current_po_id
        self.current_po_status = "Draft"

        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        # إنشاء الودجت الفرعية أولاً
        self.header_widget = PurchaseOrderHeaderWidget(self.purchase_manager, self)
        self.items_widget = PurchaseOrderItemsWidget(self.purchase_manager, self)
        self.totals_widget = PurchaseOrderTotalsWidget(self)
        
        self._init_ui()
        self._connect_signals()
        self.load_initial_lookups()

        if self.current_po_id:
            self.setWindowTitle("تعديل أمر شراء")
            self._load_po_data()
        else:
            self.setWindowTitle("إنشاء أمر شراء جديد")
            self._prepare_new_po_form()

        self._apply_dialog_permissions_and_state()
        self.resize(1000, 700) 

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)

        header_section_group = QGroupBox("تفاصيل أمر الشراء")
        header_section_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        header_section_layout = QVBoxLayout(header_section_group)

        row1_layout = QHBoxLayout()
        row1_layout.addWidget(QLabel("<b>رقم أمر الشراء:</b>"))
        row1_layout.addWidget(self.header_widget.po_number_label)
        row1_layout.addSpacing(40)
        row1_layout.addWidget(QLabel("<b>الحالة:</b>"))
        row1_layout.addWidget(self.header_widget.po_status_label)
        row1_layout.addStretch()
        header_section_layout.addLayout(row1_layout)

        header_section_layout.addWidget(QFrame(frameShape=QFrame.Shape.HLine, frameShadow=QFrame.Shadow.Sunken))

        # <<-- بداية تعديل تخطيط صف المستفيد
        # الصف الثاني: الحقول الرئيسية
        row2_layout = QHBoxLayout()
        row2_layout.setSpacing(10)

        def create_field_box(title, widget):
            box = QGroupBox(title)
            box_layout = QVBoxLayout(box)
            box_layout.addWidget(widget)
            box_layout.setContentsMargins(5, 5, 5, 5)
            return box

        # صندوق المستفيد
        payee_box = QGroupBox("المستفيد*")
        payee_layout = QVBoxLayout(payee_box)
        payee_layout.setContentsMargins(5, 5, 5, 5)
        # إضافة قائمة اختيار النوع أولاً
        payee_layout.addWidget(self.header_widget.payee_type_combo) 
        # إضافة الحاوية المكدسة التي تظهر حقل الإدخال المناسب
        payee_layout.addWidget(self.header_widget.payee_input_stack)
        # إضافة مربع "مورد دولي" هنا
        payee_layout.addWidget(self.header_widget.is_international_checkbox)
        row2_layout.addWidget(payee_box, 2)
        # <<-- نهاية تعديل تخطيط صف المستفيد

        row2_layout.addWidget(create_field_box("تاريخ الطلب*", self.header_widget.order_date_edit), 1)
        row2_layout.addWidget(create_field_box("تاريخ التسليم المتوقع", self.header_widget.expected_delivery_date_edit), 1)
        row2_layout.addWidget(create_field_box("شروط الدفع", self.header_widget.payment_term_combo), 1)
        row2_layout.addWidget(create_field_box("العملة*", self.header_widget.currency_combo), 1)
        exchange_rate_layout = QHBoxLayout()
        exchange_rate_layout.addWidget(self.header_widget.exchange_rate_label)
        exchange_rate_layout.addWidget(self.header_widget.exchange_rate_spinbox)
        row2_layout.addLayout(exchange_rate_layout)

        header_section_layout.addLayout(row2_layout)

        row3_layout = QHBoxLayout()
        row3_layout.addWidget(create_field_box("عنوان الشحن ان وجد", self.header_widget.shipping_address_input), 1)
        row3_layout.addWidget(create_field_box("ملاحظات", self.header_widget.notes_input), 1)
        header_section_layout.addLayout(row3_layout)

        main_layout.addWidget(header_section_group)
        
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        items_group = QGroupBox("بنود امر الشراء")
        items_group.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        items_group_layout = QVBoxLayout(items_group)
        items_group_layout.addWidget(self.items_widget)
        splitter.addWidget(items_group)

        bottom_pane_container = QWidget()
        bottom_pane_layout = QHBoxLayout(bottom_pane_container)
        bottom_pane_layout.setContentsMargins(0, 0, 0, 0)
        bottom_pane_layout.setSpacing(15)

        bottom_pane_layout.addWidget(self.totals_widget, 1)
        bottom_pane_layout.addWidget(self.header_widget.landed_costs_group, 2)
        
        splitter.addWidget(bottom_pane_container)

        splitter.setSizes([400, 200])
        main_layout.addWidget(splitter)

        self.button_box = QDialogButtonBox()
        self.button_box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.save_po_button = self.button_box.addButton("حفظ أمر الشراء", QDialogButtonBox.ButtonRole.AcceptRole)
        self.print_single_po_button = self.button_box.addButton("طباعة", QDialogButtonBox.ButtonRole.ActionRole)
        self.close_button = self.button_box.addButton("إغلاق", QDialogButtonBox.ButtonRole.RejectRole)
        main_layout.addWidget(self.button_box)

    def _connect_signals(self):
        self.items_widget.items_changed.connect(self.update_po_totals) 
        self.header_widget.landed_costs_changed.connect(self.update_po_totals)
        self.header_widget.is_international_checkbox.stateChanged.connect(self.toggle_landed_costs_visibility)

        self.save_po_button.clicked.connect(self.save_purchase_order)
        self.print_single_po_button.clicked.connect(self._print_single_po)
        self.close_button.clicked.connect(self.reject)

    def load_initial_lookups(self):
        self.header_widget.load_initial_lookups() 


    def toggle_landed_costs_visibility(self):
        """
        تتحكم في إظهار وإخفاء قسم التكاليف الإضافية بناءً على مربع الاختيار.
        """
        is_checked = self.header_widget.is_international_checkbox.isChecked()
        self.header_widget.landed_costs_group.setVisible(is_checked)

        if not is_checked:
            # تصفير القيم عند الإخفاء
            self.header_widget.shipping_fees_spinbox.setValue(0.0)
            self.header_widget.customs_fees_spinbox.setValue(0.0)
            self.header_widget.insurance_fees_spinbox.setValue(0.0)
            self.header_widget.other_taxes_fees_spinbox.setValue(0.0)
        
        # تحديث الإجماليات
        self.update_po_totals()
# ----------------------------------------------------

    def _prepare_new_po_form(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE): 
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء أمر شراء جديد.") 
            self.save_po_button.setEnabled(False)
            self.print_single_po_button.setEnabled(False)
            return

        self.current_po_id = None 
        self.current_po_status = "Draft" 
        try:
            new_po_number = self.purchase_manager.generate_po_number() 
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في توليد رقم أمر شراء جديد: {e}") 
            return
        
        self.header_widget.clear_form(new_po_number) 
        self.items_widget.set_items_data([], None, "Draft") 
        self.update_po_totals() 
        self.header_widget.vendor_combo.setFocus() 

    def _load_po_data(self):
        if not SessionManager.has_permission(PurchaseOrderWidget.PERMISSION_VIEW): 
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض تفاصيل أمر الشراء.") 
            return
        try:
            po_details = self.purchase_manager.get_purchase_order_details(self.current_po_id) 
            if not po_details or not po_details.get('header'): 
                QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل أمر الشراء رقم: {self.current_po_id}.") 
                return

            po_header_dict = po_details['header'] 
            po_items_list = po_details.get('items', []) 
            self.current_po_status = po_header_dict.get('status', 'Draft') 

            self.header_widget.set_header_data(po_header_dict, self.current_po_status) 
            self.items_widget.set_items_data(po_items_list, self.current_po_id, self.current_po_status) 
            self.update_po_totals() 

        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء تحميل تفاصيل أمر الشراء: {e}") 
            
    def _apply_dialog_permissions_and_state(self):
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE) 
        can_edit = SessionManager.has_permission(PurchaseOrderWidget.PERMISSION_EDIT)
        
        status_lower = self.current_po_status.lower()
        is_editable = False

        # --- بداية التعديل: منطق جديد لتحديد قابلية التعديل ---
        if self.current_po_id is None: # حالة إنشاء جديد
            is_editable = can_manage
        elif status_lower in ['draft', 'مسودة']:
            is_editable = can_edit or can_manage
        elif status_lower in ['approved', 'معتمدة']:
            # بما أننا وصلنا إلى هنا، فهذا يعني أن التحقق قد تم بالفعل في الواجهة الرئيسية
            is_editable = can_edit or can_manage
        # --- نهاية التعديل ---
        
        self.header_widget.set_editable(is_editable) 
        self.items_widget.set_editable(is_editable) 
        
        self.save_po_button.setEnabled(is_editable)
        # تغيير نص زر الحفظ إذا كان الأمر معتمدًا
        if is_editable and status_lower in ['approved', 'معتمدة']:
            self.save_po_button.setText("حفظ وتحديث")
        else:
            self.save_po_button.setText("حفظ أمر الشراء")

        self.print_single_po_button.setEnabled(self.current_po_id is not None and (SessionManager.has_permission(PurchaseOrderWidget.PERMISSION_VIEW) or can_manage))


    def update_po_totals(self):
        items_data_for_calc = self.items_widget.get_all_items_data()
        if not items_data_for_calc:
            self.totals_widget.update_display_totals(0, 0, 0, 0)
            return
                
        header_data = self.header_widget.get_header_data()
        
        # <<< تعديل: التحقق من حالة مربع الاختيار لتحديد ما إذا كانت التكاليف ستُستخدم >>>
        is_international = self.header_widget.is_international_checkbox.isChecked()
        
        landed_costs = {}
        if is_international:
            landed_costs = {
                'shipping_fees': header_data.get('shipping_fees', 0.0),
                'customs_fees': header_data.get('customs_fees', 0.0),
                'insurance_fees': header_data.get('insurance_fees', 0.0),
                'other_taxes_fees': header_data.get('other_taxes_fees', 0.0)
            }
        else:
            # إذا لم يكن الخيار مفعلًا، فإن التكاليف صفر
            landed_costs = {'shipping_fees': 0.0, 'customs_fees': 0.0, 'insurance_fees': 0.0, 'other_taxes_fees': 0.0}

        items_with_landed_cost = self.purchase_manager._distribute_landed_costs(items_data_for_calc, landed_costs)
        
        overall_subtotal = 0.0
        overall_discount = 0.0
        base_grand_total = 0.0
        
        table = self.items_widget.po_items_table
        for row, item in enumerate(items_with_landed_cost):
            qty = float(item.get('quantity_in_selected_unit', 0))
            price = float(item.get('price_in_selected_unit', 0))
            disc_perc = float(item.get('discount_percentage', 0))
            subtotal = qty * price
            discount_amount = subtotal * (disc_perc / 100.0)
            line_total = subtotal - discount_amount
            
            overall_subtotal += subtotal
            overall_discount += discount_amount
            base_grand_total += line_total

            landed_cost_widget = table.cellWidget(row, self.items_widget.col_landed_cost)
            if not landed_cost_widget:
                landed_cost_widget = QLabel()
                landed_cost_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setCellWidget(row, self.items_widget.col_landed_cost, landed_cost_widget)
            
            # عرض التكلفة النهائية المحسوبة
            final_unit_cost = item.get('landed_unit_cost', price)
            landed_cost_widget.setText(format_decimal_string(final_unit_cost))
            
            total_widget = table.cellWidget(row, self.items_widget.col_total)
            total_widget.setText(format_decimal_string(line_total))
                
        total_landed_costs = sum(landed_costs.values())
        final_grand_total = base_grand_total + total_landed_costs

        self.totals_widget.update_display_totals(
            overall_subtotal, 
            overall_discount, 
            total_landed_costs,
            final_grand_total
        )


    def validate_form(self):
        errors = [] 
        header_data = self.header_widget.get_header_data() 
        
        # (التحقق من بيانات الرأس يبقى كما هو) ...
        payee_type = header_data.get('payee_type')
        if not payee_type:
            errors.append("يجب اختيار نوع المستفيد.")
        elif payee_type in ['vendor', 'customer', 'account'] and not header_data.get('payee_id'):
            errors.append("يجب اختيار مستفيد من القائمة.")
        if not header_data.get('currency_id'): errors.append("يجب اختيار العملة") 
        
        items_data = self.items_widget.get_all_items_data() 
        
        if items_data is None: 
            errors.append("خطأ في بيانات أحد البنود المدخلة. يرجى المراجعة.") 
        elif not items_data: 
            errors.append("يجب إضافة بند واحد على الأقل بكمية صالحة.") 
        else: 
            for i, item in enumerate(items_data): 
                if not item.get('warehouse_id'):
                    errors.append(f"البند {i+1}: يجب تحديد المخزن.")
                
                # <<< تعديل: استخدام اسم الحقل الصحيح 'price_in_selected_unit' >>>
                if item.get('price_in_selected_unit') is None or float(item.get('price_in_selected_unit', 0)) < 0: 
                    errors.append(f"البند {i+1}: يجب أن يكون السعر صفر أو أكبر") 

        if errors: 
            error_message = "يرجى تصحيح الأخطاء التالية:\n\n" + "\n".join([f"- {error}" for error in errors]) 
            QMessageBox.warning(self, "أخطاء في النموذج", error_message) 
            return False
        return True

    def save_purchase_order(self): 
        if not self.validate_form(): 
            return

        is_new_po = (self.current_po_id is None) 
        po_header_form_data = self.header_widget.get_header_data() 
        po_items_data = self.items_widget.get_all_items_data() 

        if po_items_data is None: return

        try:
            if is_new_po: 
                po_id, message = self.purchase_manager.create_purchase_order( 
                    po_header_form_data, po_items_data, self.user_id
                )
                if po_id: 
                    QMessageBox.information(self, "نجاح", message) 
                    self.purchase_order_saved_signal.emit(po_id) 
                    self.accept() 
                else:
                    QMessageBox.critical(self, "فشل الحفظ", message) 
            else: 
                success, message = self.purchase_manager.update_purchase_order( 
                    self.current_po_id, po_header_form_data, po_items_data, self.user_id
                )
                if success: 
                    QMessageBox.information(self, "نجاح", message) 
                    self.purchase_order_saved_signal.emit(self.current_po_id) 
                    self.accept() 
                else:
                    QMessageBox.critical(self, "فشل التحديث", message) 
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حفظ أمر الشراء: {e}\n{traceback.format_exc()}")

    def _print_single_po(self): 
        if not self.current_po_id: 
            QMessageBox.warning(self, "خطأ", "لا يوجد أمر شراء محمل حاليًا لطباعته.")
            return
        
        try:
            file_path, message = self.purchase_manager.generate_po_pdf(self.current_po_id)
            if file_path:
                msg_box = QMessageBox(self)
                msg_box.setIcon(QMessageBox.Icon.Information)
                msg_box.setText(f"تم إنشاء ملف PDF بنجاح.\nالمسار: {file_path}")
                msg_box.setWindowTitle("نجاح الطباعة")
                open_button = msg_box.addButton("فتح الملف", QMessageBox.ButtonRole.ActionRole)
                msg_box.addButton("موافق", QMessageBox.ButtonRole.AcceptRole)
                msg_box.exec()

                if msg_box.clickedButton() == open_button:
                    QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))
            else:
                QMessageBox.critical(self, "فشل الطباعة", message)
        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع أثناء إنشاء PDF: {e}")
class PurchaseOrderViewDialog(QDialog):
    def __init__(self, po_id, purchase_manager, parent=None):
        super().__init__(parent)
        self.po_id = po_id
        self.purchase_manager = purchase_manager

        self.setWindowTitle(f"عرض تفاصيل أمر الشراء")
        self.setMinimumSize(800, 650)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        
        self.totals_widget = PurchaseOrderTotalsWidget() # Use the simplified totals widget

        self._init_ui()
        self._load_and_display_data()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content_widget = QWidget()
        scroll.setWidget(content_widget)
        layout = QVBoxLayout(content_widget)
        layout.setSpacing(15)

        header_group = QGroupBox("تفاصيل أمر الشراء")
        header_group.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        header_layout = QFormLayout(header_group)
        header_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        header_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        
        self.po_number_label = QLabel("...")
        self.status_label = QLabel("...")
        self.payee_label = QLabel("...") 
        self.order_date_label = QLabel("...")
        self.delivery_date_label = QLabel("...")
        self.currency_label = QLabel("...")
        self.payment_term_label = QLabel("...")
        self.shipping_address_label = QLabel("...")
        self.shipping_address_label.setWordWrap(True)
        self.notes_label = QLabel("...")
        self.notes_label.setWordWrap(True)
        
        header_layout.addRow("<b>رقم أمر الشراء:</b>", self.po_number_label)
        header_layout.addRow("<b>الحالة:</b>", self.status_label)
        header_layout.addRow("<b>المستفيد:</b>", self.payee_label)
        header_layout.addRow("<b>تاريخ الطلب:</b>", self.order_date_label)
        header_layout.addRow("<b>تاريخ التسليم المتوقع:</b>", self.delivery_date_label)
        header_layout.addRow("<b>العملة:</b>", self.currency_label)
        header_layout.addRow("<b>شروط الدفع:</b>", self.payment_term_label)
        header_layout.addRow("<b>عنوان الشحن:</b>", self.shipping_address_label)
        header_layout.addRow("<b>ملاحظات:</b>", self.notes_label)
        
        layout.addWidget(header_group)

        items_group = QGroupBox("بنود أمر الشراء")
        items_group.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        items_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.setAlternatingRowColors(True)
        self.items_table.setColumnCount(8) 
        self.items_table.setHorizontalHeaderLabels([
            "الصنف", "الكمية", "الوحدة", "المخزن", "سعر الوحدة", "الخصم", "التكلفة النهائية", "الإجمالي"
        ])
        header = self.items_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        items_layout.addWidget(self.items_table)
        layout.addWidget(items_group)

        layout.addWidget(self.totals_widget)
        main_layout.addWidget(scroll)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("موافق")
        self.button_box.accepted.connect(self.accept)
        self.button_box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        main_layout.addWidget(self.button_box)

    def _load_and_display_data(self):
        try:
            details = self.purchase_manager.get_purchase_order_details(self.po_id)
            if not details or not details['header']:
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على تفاصيل أمر الشراء.")
                self.reject(); return

            header = details['header']
            items = details.get('items', [])

            self.setWindowTitle(f"عرض تفاصيل أمر الشراء - {header.get('po_number', '')}")
            self.po_number_label.setText(f"<b>{header.get('po_number', 'N/A')}</b>")
            status = header.get('status', 'N/A')
            self.status_label.setText(status)
            self.status_label.setStyleSheet(PurchaseUIStyles.get_status_style_sheet(status))
            self.payee_label.setText(header.get('payee_name', 'N/A'))
            self.order_date_label.setText(header.get('order_date', 'N/A'))
            self.delivery_date_label.setText(header.get('expected_delivery_date', 'N/A'))
            self.currency_label.setText(f"{header.get('currency_full_name', 'N/A')} ({header.get('currency_code', 'N/A')})")
            self.payment_term_label.setText(header.get('payment_term_name', 'غير محدد'))
            self.shipping_address_label.setText(header.get('shipping_address') or 'لا يوجد')
            self.notes_label.setText(header.get('notes') or 'لا يوجد')

            self.items_table.setRowCount(0)
            overall_subtotal = 0
            overall_discount = 0
           
            for row, item in enumerate(items):
                self.items_table.insertRow(row)
                item_name = f"{item.get('item_code')} - {item.get('description') or item.get('item_name')}"
                
                # <<< تعديل: استخدام أسماء الحقول الصحيحة ودالة التنسيق >>>
                qty = float(item.get('quantity_in_selected_unit', 0))
                price = float(item.get('price_in_selected_unit', 0))
                disc_amount = float(item.get('discount_amount', 0))
                landed_cost = float(item.get('landed_unit_cost', price))
                line_total = float(item.get('total_line_amount', 0))

                overall_subtotal += qty * price
                overall_discount += disc_amount
                
                self.items_table.setItem(row, 0, QTableWidgetItem(item_name))
                self.items_table.setItem(row, 1, QTableWidgetItem(format_decimal_string(qty)))
                self.items_table.setItem(row, 2, QTableWidgetItem(item.get('unit_name', 'N/A')))
                self.items_table.setItem(row, 3, QTableWidgetItem(item.get('warehouse_name', 'N/A')))
                self.items_table.setItem(row, 4, QTableWidgetItem(format_decimal_string(price)))
                self.items_table.setItem(row, 5, QTableWidgetItem(format_decimal_string(disc_amount)))
                self.items_table.setItem(row, 6, QTableWidgetItem(format_decimal_string(landed_cost)))
                self.items_table.setItem(row, 7, QTableWidgetItem(format_decimal_string(line_total)))
            
            self.items_table.resizeRowsToContents()

            total_landed_costs = (
                float(header.get('shipping_fees', 0.0)) +
                float(header.get('customs_fees', 0.0)) +
                float(header.get('insurance_fees', 0.0)) +
                float(header.get('other_taxes_fees', 0.0))
            )
            
            grand_total = float(header.get('total_amount', 0.0))

            self.totals_widget.update_display_totals(
                overall_subtotal, 
                overall_discount, 
                total_landed_costs,
                grand_total
            )

        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ في التحميل", f"فشل في تحميل البيانات: {e}")
            self.reject()


# --- الودجت الرئيسي لأوامر الشراء (معدل ليستخدم نافذة منبثقة للإنشاء/التعديل) ---
class PurchaseOrderWidget(QWidget):
    purchase_order_saved = pyqtSignal(int) 

    PERMISSION_VIEW = "purchases.po.view" 
    PERMISSION_MANAGE = "purchases.po.create" 
    PERMISSION_EDIT = "purchases.po.edit" 

    def __init__(self, parent=None, auth_manager=None,session_manager=None):
        super().__init__(parent)
        self.user_id = SessionManager.get_current_user_id() 
        self.purchase_manager = PurchaseManager()
        self.current_po_id: int | None = None
 
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self._init_ui()
        self._connect_signals()
        
        self._apply_permissions_to_ui() 
        if SessionManager.has_permission(self.PERMISSION_VIEW): 
            self.load_existing_pos_table() 

        self._load_filters_data()

        self._update_list_action_buttons_state() 

        self.setWindowTitle("إدارة أوامر الشراء") 
        self.setWindowIcon(QIcon(resource_path("assets/icons/purchase_order_module.png"))) 
        self.setMinimumSize(800, 600) 


    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10) 
        main_layout.setSpacing(10)

        top_panel_layout = QHBoxLayout() 
        top_panel_layout.setSpacing(10) 

        self.new_po_button = QPushButton("إنشاء أمر شراء جديد") 
        self.new_po_button.setObjectName("newPOButton") 
        self.new_po_button.setIcon(QIcon.fromTheme("document-new", QIcon(resource_path("assets/icons/new_purchase_order.png")))) 
        self.new_po_button.setIconSize(QSize(20, 20)) 
        top_panel_layout.addWidget(self.new_po_button) 

        self.edit_po_button = QPushButton("تعديل أمر الشراء")
        self.edit_po_button.setObjectName("editPOButton")
        self.edit_po_button.setIcon(QIcon.fromTheme("document-edit", QIcon(resource_path("assets/icons/edit.png"))))
        self.edit_po_button.setIconSize(QSize(20,20))
        top_panel_layout.addWidget(self.edit_po_button)

        self.approve_po_button = QPushButton("اعتماد أمر الشراء") 
        self.approve_po_button.setObjectName("approvePOButton") 
        self.approve_po_button.setIcon(QIcon.fromTheme("object-select", QIcon(resource_path("assets/icons/approve.png"))))
        top_panel_layout.addWidget(self.approve_po_button) 

        self.cancel_po_button = QPushButton("إلغاء أمر الشراء") 
        self.cancel_po_button.setObjectName("cancelPOButton") 
        self.cancel_po_button.setIcon(QIcon.fromTheme("edit-delete", QIcon(resource_path("assets/icons/cancel.png")))) 
        top_panel_layout.addWidget(self.cancel_po_button) 

        self.print_po_list_button = QPushButton("طباعة أمر الشراء المحدد")
        self.print_po_list_button.setObjectName("printPOListButton") 
        self.print_po_list_button.setIcon(QIcon.fromTheme("document-print", QIcon(resource_path("assets/icons/print.png")))) 
        top_panel_layout.addWidget(self.print_po_list_button) 

        top_panel_layout.addStretch() 
        main_layout.addLayout(top_panel_layout) 

        self.po_list_group = QGroupBox("أوامر الشراء المسجلة") 
        self.po_list_group.setObjectName("poListGroup") 
        self.po_list_group.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        po_list_layout = QVBoxLayout(self.po_list_group) 
        po_list_layout.setContentsMargins(10, 10, 10, 10) 
        po_list_layout.setSpacing(10) 

        filter_group = QGroupBox("البحث والفلترة")
        filter_layout = QHBoxLayout(filter_group)
        
        filter_layout.addWidget(QLabel("المستفيد:")) # <<-- تغيير النص
        self.payee_filter_combo = QComboBox() # <<-- تغيير اسم المتغير
        self.payee_filter_combo.setEditable(True)
        self.payee_filter_combo.setPlaceholderText("اكتب للبحث عن مستفيد...") # <<-- تغيير النص
        self.payee_completer = QCompleter(self) 
        self.payee_filter_combo.setCompleter(self.payee_completer) # <<-- تغيير اسم المتغير
        self.payee_model = QStringListModel(self) # <<-- تغيير اسم المتغير
        self.payee_completer.setModel(self.payee_model) # <<-- تغيير اسم المتغير
        filter_layout.addWidget(self.payee_filter_combo, 1)
        
        filter_layout.addWidget(QLabel("الحالة:"))
        self.status_filter_combo = QComboBox()
        self.status_filter_combo.addItems(["الكل", "Draft", "Approved", "Cancelled", "Partially Received", "Fully Received", "Closed"])
        filter_layout.addWidget(self.status_filter_combo)
        
        po_list_layout.addWidget(filter_group)

        self.pos_table = QTableWidget() 
        self.pos_table.setObjectName("posTable") 
        self.pos_table.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.pos_table.setColumnCount(7) 
        self.pos_table.setHorizontalHeaderLabels(["الحالة", "العملة", "الإجمالي", "التاريخ", "المستفيد", "رقم أمر الشراء", "ID"]) # <<-- تغيير عنوان العمود
        
        self.col_list_status = 0
        self.col_list_currency = 1
        self.col_list_total = 2
        self.col_list_date = 3
        self.col_list_payee = 4
        self.col_list_po_number = 5
        self.col_list_id_hidden = 6

        self.pos_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows) 
        self.pos_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection) 
        self.pos_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers) 
        self.pos_table.setColumnHidden(self.col_list_id_hidden,True) 
        
        header = self.pos_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch) 
        header.setSectionResizeMode(self.col_list_po_number, QHeaderView.ResizeMode.Interactive); header.resizeSection(self.col_list_po_number, 150) 
        header.setSectionResizeMode(self.col_list_payee, QHeaderView.ResizeMode.Interactive); header.resizeSection(self.col_list_payee, 200) 
        header.setSectionResizeMode(self.col_list_date, QHeaderView.ResizeMode.Interactive); header.resizeSection(self.col_list_date, 100) 
        header.setSectionResizeMode(self.col_list_total, QHeaderView.ResizeMode.Interactive); header.resizeSection(self.col_list_total, 100) 
        header.setSectionResizeMode(self.col_list_currency, QHeaderView.ResizeMode.ResizeToContents) 
        header.setSectionResizeMode(self.col_list_status, QHeaderView.ResizeMode.Interactive); header.resizeSection(self.col_list_status, 100) 
        self.pos_table.setAlternatingRowColors(True)

        po_list_layout.addWidget(self.pos_table) 
        main_layout.addWidget(self.po_list_group)

    def _connect_signals(self):
        self.new_po_button.clicked.connect(self.open_new_po_dialog)
        self.edit_po_button.clicked.connect(self.open_edit_po_dialog)
        self.pos_table.doubleClicked.connect(self.open_view_po_dialog)
        
        self.payee_filter_combo.currentTextChanged.connect(self.load_existing_pos_table) # <<-- تغيير اسم المتغير
        self.status_filter_combo.currentIndexChanged.connect(self.load_existing_pos_table)

        self.approve_po_button.clicked.connect(lambda: self._update_po_status('Approved'))
        self.cancel_po_button.clicked.connect(lambda: self._update_po_status('Cancelled'))
        self.print_po_list_button.clicked.connect(self.print_selected_po)
        self.pos_table.selectionModel().selectionChanged.connect(self._update_list_action_buttons_state)
        
    def _apply_permissions_to_ui(self): 
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW) 
        can_create = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_edit_specific = SessionManager.has_permission(self.PERMISSION_EDIT)
        
        can_approve = SessionManager.has_permission("purchases.po.approve") 
        can_cancel = SessionManager.has_permission("purchases.po.cancel")   
        
        self.setEnabled(can_view) 
        if not can_view: 
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض أوامر الشراء.") 
            self.po_list_group.setEnabled(False)
            self.new_po_button.setEnabled(False)
            self.edit_po_button.setEnabled(False)
            self.approve_po_button.setEnabled(False)
            self.cancel_po_button.setEnabled(False)
            self.print_po_list_button.setEnabled(False)
            return

        self.new_po_button.setEnabled(can_create) 
        self.edit_po_button.setEnabled(can_edit_specific or can_create)
        self.approve_po_button.setEnabled(can_approve or can_create) 
        self.cancel_po_button.setEnabled(can_cancel or can_create)   
        self.print_po_list_button.setEnabled(can_view or can_create) 

    def _load_filters_data(self):
        try:
            # يمكننا هنا جلب قائمة بالأسماء المجمعة ولكن للتبسيط سنبقيها للموردين حالياً
            # يمكن تطويرها لاحقاً لجلب كل أنواع المستفيدين
            vendors = self.purchase_manager.get_active_vendors_for_selection()
            payee_names = [v['full_name_company'] for v in vendors] if vendors else []
            self.payee_model.setStringList(payee_names) # <<-- تغيير اسم المتغير
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة المستفيدين للفلترة: {e}")


    def _update_list_action_buttons_state(self):
        can_manage_generic = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_edit_specific = SessionManager.has_permission(self.PERMISSION_EDIT)
        can_approve = SessionManager.has_permission("purchases.po.approve") or can_manage_generic
        can_cancel = SessionManager.has_permission("purchases.po.cancel") or can_manage_generic

        selected_rows = self.pos_table.selectionModel().selectedRows()
        has_selection = bool(selected_rows)

        self.current_po_id = None
        current_status = ""

        if has_selection:
            selected_row_index = selected_rows[0].row()
            id_item = self.pos_table.item(selected_row_index, self.col_list_id_hidden)
            status_item = self.pos_table.item(selected_row_index, self.col_list_status)

            if id_item and id_item.text().isdigit():
                self.current_po_id = int(id_item.text())

            if status_item:
                current_status = status_item.text().lower()

        is_draft = (current_status == 'draft' or current_status == 'مسودة')
        is_approved = (current_status == 'approved' or current_status == 'معتمدة')
        allowed_to_cancel = ['draft', 'مسودة', 'approved', 'معتمدة'] # <<-- تم حذف الحالات الأخرى

        self.edit_po_button.setEnabled(has_selection and (can_edit_specific or can_manage_generic) and (is_draft or is_approved))
        self.approve_po_button.setEnabled(has_selection and is_draft and can_approve)
        self.cancel_po_button.setEnabled(has_selection and current_status in allowed_to_cancel and can_cancel)
        self.print_po_list_button.setEnabled(has_selection)


    def load_existing_pos_table(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW):
            self.pos_table.setRowCount(0)
            return

        try:
            filters = {
                'payee_name_like': self.payee_filter_combo.currentText(), # <<-- تغيير اسم المتغير
                'status': self.status_filter_combo.currentText() if self.status_filter_combo.currentText() != "الكل" else None
            }

            pos_summary = self.purchase_manager.get_all_purchase_orders_summary(filters=filters)
            
            self.pos_table.setSortingEnabled(False)
            self.pos_table.setRowCount(0)

            if pos_summary:
                for row_idx, po_data in enumerate(pos_summary):
                    self.pos_table.insertRow(row_idx)

                    self.pos_table.setItem(row_idx, self.col_list_status, QTableWidgetItem(po_data['status']))
                    self.pos_table.setItem(row_idx, self.col_list_currency, QTableWidgetItem(po_data['currency_code']))
                    total_item = QTableWidgetItem(f"{po_data['total_amount']:,.2f}")
                    total_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.pos_table.setItem(row_idx, self.col_list_total, total_item)
                    self.pos_table.setItem(row_idx, self.col_list_date, QTableWidgetItem(po_data['order_date']))
                    self.pos_table.setItem(row_idx, self.col_list_payee, QTableWidgetItem(po_data['payee_name'])) # <<-- التعديل هنا
                    self.pos_table.setItem(row_idx, self.col_list_po_number, QTableWidgetItem(po_data['po_number']))

                    id_item = QTableWidgetItem(str(po_data['id']))
                    self.pos_table.setItem(row_idx, self.col_list_id_hidden, id_item)

            self.pos_table.setSortingEnabled(True)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة أوامر الشراء: {e}")
    

    def open_new_po_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE): 
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء أمر شراء جديد.") 
            return
        
        dialog = PurchaseOrderEntryDialog(self.purchase_manager, self.user_id, current_po_id=None, parent=self)
        dialog.purchase_order_saved_signal.connect(self._handle_po_saved_refresh_list)
        dialog.exec()

    def _get_selected_po_id(self):
        selected_rows = self.pos_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "لم يتم التحديد", "الرجاء تحديد أمر شراء من القائمة أولاً.")
            return None
        
        selected_row_index = selected_rows[0].row()
        po_id_item = self.pos_table.item(selected_row_index, self.col_list_id_hidden)
        if not po_id_item or not po_id_item.text():
            QMessageBox.critical(self, "خطأ", "معرف أمر الشراء المحدد غير صالح.")
            return None
        try:
            return int(po_id_item.text())
        except ValueError:
            QMessageBox.critical(self, "خطأ", "معرف أمر الشراء المحدد غير صالح (ليس رقمًا).")
            return None

    def open_edit_po_dialog(self):
        po_id = self._get_selected_po_id()
        if po_id is None:
            return

        if not (SessionManager.has_permission(self.PERMISSION_EDIT) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل أمر الشراء.")
            return

        # --- بداية التعديل: التحقق من الحالة قبل فتح النافذة ---
        try:
            details = self.purchase_manager.get_purchase_order_details(po_id)
            if not details:
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على أمر الشراء.")
                return
            
            status = details['header']['status']
            
            if status not in ['Draft', 'Approved']:
                QMessageBox.warning(self, "غير مسموح", f"لا يمكن تعديل أمر شراء في حالة '{status}'.")
                return

            if status == 'Approved':
                can_edit, reason = self.purchase_manager.can_edit_or_cancel_approved_po(po_id)
                if not can_edit:
                    QMessageBox.warning(self, "غير مسموح", reason)
                    return
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل التحقق من إمكانية تعديل أمر الشراء: {e}")
            return
        # --- نهاية التعديل ---

        dialog = PurchaseOrderEntryDialog(self.purchase_manager, self.user_id, current_po_id=po_id, parent=self)
        dialog.purchase_order_saved_signal.connect(self._handle_po_saved_refresh_list)
        dialog.exec()


    def open_view_po_dialog(self, model_index):
        if not model_index.isValid(): return 
        
        if not SessionManager.has_permission(self.PERMISSION_VIEW): 
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض تفاصيل أمر الشراء.") 
            self.pos_table.clearSelection() 
            return

        po_id = self._get_selected_po_id() 
        if po_id is None:
            return

        dialog = PurchaseOrderViewDialog(po_id, self.purchase_manager, self)
        dialog.exec()

    def _handle_po_saved_refresh_list(self, po_id: int):
        self.load_existing_pos_table()
        for row in range(self.pos_table.rowCount()):
            id_item = self.pos_table.item(row, self.col_list_id_hidden)
            if id_item and id_item.text() == str(po_id):
                self.pos_table.selectRow(row)
                break
        self._update_list_action_buttons_state()


    def _update_po_status(self, new_status_english: str): 
        po_id = self._get_selected_po_id()
        if po_id is None:
            return

        selected_row_index = self.pos_table.selectionModel().selectedRows()[0].row()
        status_item = self.pos_table.item(selected_row_index, self.col_list_status) 
        po_number_item = self.pos_table.item(selected_row_index, self.col_list_po_number)
        po_number_str = po_number_item.text() if po_number_item else "غير معروف"
        current_status_text = status_item.text() if status_item else ""
        
        can_manage_generic = SessionManager.has_permission(self.PERMISSION_MANAGE)
        confirm_message = ""
        action_callback = None

        if new_status_english == 'Approved':
            can_approve = SessionManager.has_permission("purchases.po.approve") or can_manage_generic
            if not can_approve: 
                   QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لاعتماد أوامر الشراء.") 
                   return
            if current_status_text.lower() not in ['draft', 'مسودة']: 
                    QMessageBox.warning(self, "غير مسموح", f"لا يمكن اعتماد أمر شراء حالته '{current_status_text}'. الاعتماد مسموح فقط للمسودات.") 
                    return
            confirm_message = f"هل أنت متأكد أنك تريد تغيير حالة أمر الشراء رقم {po_number_str} إلى 'معتمدة'؟"
            action_callback = lambda: self.purchase_manager.approve_purchase_order(po_id, self.user_id) 

        elif new_status_english == 'Cancelled':
            can_cancel = SessionManager.has_permission("purchases.po.cancel") or can_manage_generic
            if not can_cancel: 
                   QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإلغاء أوامر الشراء.") 
                   return
            allowed_statuses_for_cancel = ['draft', 'مسودة', 'approved', 'معتمدة', 'partially received', 'مستلمة جزئياً'] 
            if current_status_text.lower() not in allowed_statuses_for_cancel: 
                    QMessageBox.warning(self, "غير مسموح", f"لا يمكن إلغاء أمر شراء حالته '{current_status_text}'.") 
                    return
            confirm_message = f"هل أنت متأكد أنك تريد تغيير حالة أمر الشراء رقم {po_number_str} إلى 'ملغاة'؟"
            action_callback = lambda: self.purchase_manager.cancel_purchase_order(po_id, self.user_id) 
        else:
            QMessageBox.warning(self, "خطأ", f"حالة غير معروفة: {new_status_english}") 
            return

        reply = QMessageBox.question(self, "تأكيد تغيير الحالة", confirm_message, 
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                          QMessageBox.StandardButton.No)

        if reply == QMessageBox.StandardButton.Yes: 
            if self.user_id is None: 
                QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل.") 
                return
            try:
                success, message = action_callback() 
                if success: 
                    QMessageBox.information(self, "نجاح", message) 
                    self.load_existing_pos_table() 
                    self._update_list_action_buttons_state()
                else:
                    QMessageBox.critical(self, "فشل", message) 
            except Exception as e:
                   QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء تغيير حالة أمر الشراء: {e}") 

    def print_selected_po(self):
        if self.current_po_id is None:
            QMessageBox.warning(self, "خطأ", "الرجاء تحديد أمر شراء للطباعة.")
            return
            
        if not SessionManager.has_permission(self.PERMISSION_VIEW):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لطباعة أوامر الشراء.")
            return

        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.purchase_manager.generate_po_pdf(self.current_po_id)
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path:
                suggested_filename = os.path.basename(file_path)
                save_path, _ = QFileDialog.getSaveFileName(
                    self, "حفظ أمر الشراء كـ PDF", suggested_filename, "PDF Files (*.pdf)"
                )
                
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ أمر الشراء بنجاح في:\n{save_path}")
                    msg_box.setWindowTitle("نجاح الطباعة")
                    open_button = msg_box.addButton("فتح الملف", QMessageBox.ButtonRole.ActionRole)
                    msg_box.addButton("موافق", QMessageBox.ButtonRole.AcceptRole)
                    msg_box.exec()

                    if msg_box.clickedButton() == open_button:
                        from PyQt6.QtGui import QDesktopServices
                        from PyQt6.QtCore import QUrl
                        QDesktopServices.openUrl(QUrl.fromLocalFile(save_path))
            else:
                QMessageBox.critical(self, "فشل الطباعة", message)
                
        except Exception as e:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع أثناء الطباعة: {e}\n{traceback.format_exc()}")
            
# --- قسم التشغيل الرئيسي للاختبار (إذا لزم الأمر) ---
if __name__ == '__main__':
    import sys

    class SessionManager: 
        _current_user = {"id": 1, "username": "test_user"} 
        _permissions = { 
            "purchases.po.view": True, 
            "purchases.po.create": True, 
            "purchases.po.edit": True,
            "purchases.po.approve": True, 
            "purchases.po.cancel": True,  
        }
        @staticmethod
        def get_current_user_id(): return 1
        @staticmethod
        def has_permission(key): return SessionManager._permissions.get(key, False)

    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    
    try:
        po_widget_instance = PurchaseOrderWidget() 
        po_widget_instance.showMaximized() 
        sys.exit(app.exec())
    except Exception as e:
        print(f"Failed to start application: {e}")
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setText("فشل في تشغيل التطبيق")
        msg_box.setInformativeText(f"حدث خطأ: {e}\n\nتأكد من أن قاعدة البيانات متاحة وأن الإعدادات صحيحة.")
        msg_box.setWindowTitle("خطأ في التشغيل")
        msg_box.exec()