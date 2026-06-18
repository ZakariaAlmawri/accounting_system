import sys
import os
import traceback # لإضافة تتبع الخطأ الكامل

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QDateEdit,
    QDoubleSpinBox, QHeaderView, QTextEdit, QGroupBox, QApplication,
    QAbstractItemView, QScrollArea, QSizePolicy, QDialog,
    QDialogButtonBox, QCompleter, QAbstractScrollArea
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal
from PyQt6.QtGui import QIcon, QFont

# استيراد من ملف عرض السعر لاستخدام نافذة اختيار الأصناف المحسنة
from ui.sales.sales_quotation_widget import SelectItemForSQDialog
from modules.sales.sales_manager import SalesManager
from core.session_manager import SessionManager

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller. """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# --- نافذة اختيار الأصناف (مُستبدلة بالنسخة المحسنة من عروض الأسعار) ---
# تم حذف SelectItemDialog القديمة، وسنستخدم SelectItemForSQDialog مباشرة

# --- الودجت الفرعية لرأس أمر البيع (SalesOrderHeaderWidget) ---
# (لا تغييرات جوهرية هنا متعلقة بالوحدات المتعددة، المخزن موجود بالفعل)
class SalesOrderHeaderWidget(QWidget):
    def __init__(self, sales_manager, auth_manager=None, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.sales_manager = sales_manager
        self.init_ui()
        self._load_dependencies()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)

        self.header_form_layout = QFormLayout()
        self.header_form_layout.setSpacing(10)
        self.header_form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.so_number_label = QLabel("رقم أمر البيع:")
        self.so_number_input = QLineEdit()
        self.so_number_input.setReadOnly(True)
        font_bold = QFont(); font_bold.setBold(True); self.so_number_input.setFont(font_bold)
        self.header_form_layout.addRow(self.so_number_label, self.so_number_input)

        self.customer_label = QLabel("العميل:*")
        self.customer_combo = QComboBox()
        self.customer_combo.setEditable(True)
        self.customer_combo.lineEdit().setPlaceholderText("اختر أو ابحث عن عميل")
        self.customer_completer = QCompleter(); self.customer_combo.setCompleter(self.customer_completer)
        self.customer_combo.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.customer_combo.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        self.header_form_layout.addRow(self.customer_label, self.customer_combo)

        self.so_date_label = QLabel("تاريخ أمر البيع:*")
        self.so_date_edit = QDateEdit(QDate.currentDate())
        self.so_date_edit.setCalendarPopup(True)
        self.so_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.header_form_layout.addRow(self.so_date_label, self.so_date_edit)

        self.delivery_date_label = QLabel("تاريخ التسليم المتوقع:")
        self.delivery_date_edit = QDateEdit()
        self.delivery_date_edit.setCalendarPopup(True)
        self.delivery_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.delivery_date_edit.setDate(QDate())
        self.delivery_date_edit.setSpecialValueText(" ")
        self.header_form_layout.addRow(self.delivery_date_label, self.delivery_date_edit)

        self.warehouse_label = QLabel("مخزن الصرف:*")
        self.warehouse_combo = QComboBox()
        self.warehouse_combo.setPlaceholderText("اختر المخزن")
        self.header_form_layout.addRow(self.warehouse_label, self.warehouse_combo)

        self.currency_label = QLabel("العملة:*")
        self.currency_combo = QComboBox()
        self.header_form_layout.addRow(self.currency_label, self.currency_combo)

        self.notes_label = QLabel("ملاحظات:")
        self.notes_input = QTextEdit()
        self.notes_input.setFixedHeight(60)
        notes_layout = QHBoxLayout()
        notes_layout.addWidget(self.notes_input)
        self.header_form_layout.addRow(self.notes_label, notes_layout)

        self.shipping_address_street_label = QLabel("عنوان الشحن (شارع):")
        self.shipping_address_street_input = QLineEdit()
        self.header_form_layout.addRow(self.shipping_address_street_label, self.shipping_address_street_input)

        self.shipping_address_city_label = QLabel("عنوان الشحن (مدينة):")
        self.shipping_address_city_input = QLineEdit()
        self.header_form_layout.addRow(self.shipping_address_city_label, self.shipping_address_city_input)

        self.shipping_address_country_label = QLabel("عنوان الشحن (دولة):")
        self.shipping_address_country_input = QLineEdit()
        self.header_form_layout.addRow(self.shipping_address_country_label, self.shipping_address_country_input)


        layout.addLayout(self.header_form_layout)
        layout.addStretch()

    def _load_dependencies(self):
        self._load_customers()
        self._load_currencies()
        self._load_warehouses()

    def _load_warehouses(self):
        self.warehouse_combo.clear()
        self.warehouse_combo.addItem("", None) # For placeholder
        try:
            warehouses = self.sales_manager.get_active_warehouses_for_selection()
            if warehouses:
                for wh in warehouses:
                    self.warehouse_combo.addItem(wh['name'], wh['id'])
        except Exception as e:
            print(f"Error loading warehouses: {e}")
            QMessageBox.warning(self, "خطأ تحميل", f"فشل في تحميل قائمة المخازن: {e}")


    def _load_customers(self):
        self.customer_combo.clear()
        self.customer_combo.addItem("", None)
        try:
            customers = self.sales_manager.get_active_customers_for_selection()
            if customers:
                customer_names = [customer['name'] for customer in customers]
                self.customer_completer.setModel(self.customer_combo.model()) # Share model
                for customer in customers:
                    self.customer_combo.addItem(customer['name'], customer['id'])
        except Exception as e:
            print(f"Error loading customers: {e}")
            QMessageBox.warning(self, "خطأ تحميل", f"فشل في تحميل قائمة العملاء: {e}")

    def _load_currencies(self):
        self.currency_combo.clear()
        self.currency_combo.addItem("", None)
        try:
            currencies = self.sales_manager.get_currencies_for_selection()
            if currencies:
                for currency in currencies:
                    self.currency_combo.addItem(currency['name'], currency['id'])
        except Exception as e:
            print(f"Error loading currencies: {e}")
            QMessageBox.warning(self, "خطأ تحميل", f"فشل في تحميل قائمة العملات: {e}")

    def set_editable(self, editable):
        self.customer_combo.setEnabled(editable)
        self.warehouse_combo.setEnabled(editable)
        self.so_date_edit.setEnabled(editable)
        self.delivery_date_edit.setEnabled(editable)
        self.currency_combo.setEnabled(editable)
        self.notes_input.setReadOnly(not editable)
        self.shipping_address_street_input.setReadOnly(not editable)
        self.shipping_address_city_input.setReadOnly(not editable)
        self.shipping_address_country_input.setReadOnly(not editable)

    def clear_form(self):
        self.so_number_input.clear()
        self.customer_combo.setCurrentIndex(0)
        self.warehouse_combo.setCurrentIndex(0)
        self.so_date_edit.setDate(QDate.currentDate())
        self.delivery_date_edit.setDate(QDate())
        self.delivery_date_edit.setSpecialValueText(" ")
        self.currency_combo.setCurrentIndex(0)
        self.notes_input.clear()
        self.shipping_address_street_input.clear()
        self.shipping_address_city_input.clear()
        self.shipping_address_country_input.clear()

    def get_data(self):
        customer_id = self.customer_combo.currentData()
        warehouse_id = self.warehouse_combo.currentData()
        order_date = self.so_date_edit.date().toString("yyyy-MM-dd")
        expected_ship_date = self.delivery_date_edit.date().toString("yyyy-MM-dd") if not self.delivery_date_edit.date().isNull() and self.delivery_date_edit.text().strip() else None
        currency_id = self.currency_combo.currentData()
        notes = self.notes_input.toPlainText().strip()
        shipping_address_street = self.shipping_address_street_input.text().strip()
        shipping_address_city = self.shipping_address_city_input.text().strip()
        shipping_address_country = self.shipping_address_country_input.text().strip()

        if not customer_id:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء اختيار العميل.")
            self.customer_combo.setFocus()
            return None
        if not warehouse_id:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء اختيار مخزن الصرف.")
            self.warehouse_combo.setFocus()
            return None

        if not order_date:
            QMessageBox.warning(self, "بيانات ناقصة", "تاريخ أمر البيع مطلوب.")
            self.so_date_edit.setFocus()
            return None
        if not currency_id:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء اختيار العملة.")
            self.currency_combo.setFocus()
            return None

        return {
            "order_number": self.so_number_input.text(),
            "customer_id": customer_id,
            "warehouse_id": warehouse_id,
            "order_date": order_date,
            "expected_ship_date": expected_ship_date,
            "currency_id": currency_id,
            "notes": notes,
            "shipping_address_street": shipping_address_street if shipping_address_street else None,
            "shipping_address_city": shipping_address_city if shipping_address_city else None,
            "shipping_address_country": shipping_address_country if shipping_address_country else None,
        }

    def fill_data(self, header_data):
        self.so_number_input.setText(header_data.get("order_number", ""))

        customer_id_to_select = header_data.get("customer_id")
        if customer_id_to_select is not None:
            index = self.customer_combo.findData(customer_id_to_select)
            if index != -1: self.customer_combo.setCurrentIndex(index)
            else: self.customer_combo.setCurrentIndex(0)
        else: self.customer_combo.setCurrentIndex(0)

        warehouse_id_to_select = header_data.get("warehouse_id")
        if warehouse_id_to_select is not None:
            index = self.warehouse_combo.findData(warehouse_id_to_select)
            if index != -1: self.warehouse_combo.setCurrentIndex(index)
            else: self.warehouse_combo.setCurrentIndex(0)
        else: self.warehouse_combo.setCurrentIndex(0)

        self.so_date_edit.setDate(QDate.fromString(header_data.get("order_date"), "yyyy-MM-dd") if header_data.get("order_date") else QDate.currentDate())

        expected_ship_date_str = header_data.get("expected_ship_date")
        if expected_ship_date_str:
            self.delivery_date_edit.setDate(QDate.fromString(expected_ship_date_str, "yyyy-MM-dd"))
        else:
            self.delivery_date_edit.setDate(QDate())
            self.delivery_date_edit.setSpecialValueText(" ")

        currency_id_to_select = header_data.get("currency_id")
        if currency_id_to_select is not None:
            index = self.currency_combo.findData(currency_id_to_select)
            if index != -1: self.currency_combo.setCurrentIndex(index)
            else: self.currency_combo.setCurrentIndex(0)
        else: self.currency_combo.setCurrentIndex(0)

        self.notes_input.setPlainText(header_data.get("notes", "") or "")
        self.shipping_address_street_input.setText(header_data.get("shipping_address_street", "") or "")
        self.shipping_address_city_input.setText(header_data.get("shipping_address_city", "") or "")
        self.shipping_address_country_input.setText(header_data.get("shipping_address_country", "") or "")

# --- الودجت الفرعية لبنود أمر البيع (SalesOrderItemsWidget) ---
# --- مُعدلة بالكامل لدعم الوحدات المتعددة ---
class SalesOrderItemsWidget(QWidget):
    total_changed = pyqtSignal(float)

    # --- تعريف ثوابت للأعمدة (مُعدلة) ---
    COL_ITEM_ID_HIDDEN = 0
    COL_SEQ = 1
    COL_ITEM_CODE_NAME = 2 # دمج الكود والاسم للعرض
    COL_DESC = 3
    COL_QTY = 4           # الكمية بالوحدة المختارة
    COL_UOM = 5           # قائمة منسدلة للوحدة
    COL_PRICE = 6         # السعر بالوحدة المختارة
    COL_DISC_PERC = 7
    COL_DISC_AMT = 8      # سيتم حسابه
    COL_LINE_SUBTOTAL = 9 # سيتم حسابه
    COL_LINE_TOTAL = 10     # سيتم حسابه (الإجمالي الصافي)
    COL_DELETE_BTN = 11   # عمود جديد لزر الحذف

    # العدد الإجمالي للأعمدة
    TOTAL_COLUMNS = 12

    def __init__(self, sales_manager, auth_manager=None, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.sales_manager = sales_manager
        self.item_details_cache = {} # إضافة كاش لتخزين تفاصيل الأصناف المحملة
        self.available_items_details = {} # لتخزين الأصناف المحملة لنافذة الاختيار
        self.init_ui()
        # لا حاجة لتحميل الأصناف هنا، سيتم تحميلها عند فتح نافذة الاختيار لأول مرة

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        self.setMinimumHeight(300)

        items_buttons_layout = QHBoxLayout()
        # تعديل زر الإضافة لاستخدام النافذة المحسنة (مثل عروض الأسعار)
        self.add_items_button = QPushButton(QIcon.fromTheme("list-add"), "إضافة أصناف...")
        # لا نحتاج لزر حذف منفصل، سنضيف زر لكل صف
        # self.remove_item_button = QPushButton(QIcon.fromTheme("list-remove"), "حذف الصنف المحدد")
        items_buttons_layout.addWidget(self.add_items_button)
        # items_buttons_layout.addWidget(self.remove_item_button) # إزالة الزر القديم
        items_buttons_layout.addStretch()
        layout.addLayout(items_buttons_layout)

        self.items_table = QTableWidget()
        self.items_table.setColumnCount(self.TOTAL_COLUMNS) # استخدام الثابت الجديد
        self.items_table.setHorizontalHeaderLabels([
            "ID الصنف", "م", "الصنف", "الوصف", "الكمية*", "الوحدة*", "سعر الوحدة*",
            "خصم (%)", "مبلغ الخصم", "الإجمالي الفرعي", "الإجمالي", "حذف"
        ])
        self.items_table.setColumnHidden(self.COL_ITEM_ID_HIDDEN, True)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        # تعديل وضع التحديد إذا لم نعد بحاجة لتحديد صف لحذفه
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.items_table.horizontalHeader().setSectionResizeMode(self.COL_ITEM_CODE_NAME, QHeaderView.ResizeMode.Stretch)
        self.items_table.horizontalHeader().setSectionResizeMode(self.COL_DESC, QHeaderView.ResizeMode.Stretch)
        self.items_table.setAlternatingRowColors(True)
        layout.addWidget(self.items_table)

        total_layout = QHBoxLayout()
        self.total_label = QLabel("الإجمالي الكلي:")
        self.total_value_label = QLabel("0.00")
        self.total_value_label.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        total_layout.addStretch()
        total_layout.addWidget(self.total_label)
        total_layout.addWidget(self.total_value_label)
        layout.addLayout(total_layout)

        # --- ربط الإشارات ---
        self.add_items_button.clicked.connect(self.open_select_items_dialog)
        # self.remove_item_button.clicked.connect(self.remove_selected_item_row) # إزالة الربط القديم

    def _load_available_items(self): # دالة مساعدة جديدة لتحميل تفاصيل الأصناف مرة واحدة
        self.available_items_details.clear()
        try:
            # استخدام نفس الدالة التي تستخدمها عروض الأسعار
            items = self.sales_manager.get_active_items_for_so()
            if items:
                # تخزين التفاصيل في الكاش للاستخدام لاحقاً
                self.item_details_cache = {item['id']: item for item in items}
                # يمكن استخدام item_details_cache مباشرة في نافذة الاختيار إذا كانت تتوقع قاموسًا
                self.available_items_details = self.item_details_cache # للتوافق مع النافذة الحالية
        except Exception as e:
            QMessageBox.warning(self, "خطأ تحميل", f"فشل في تحميل قائمة الأصناف للاختيار: {e}")

    def open_select_items_dialog(self):
        # التأكد من تحميل الأصناف أولاً
        if not self.available_items_details:
            self._load_available_items() # تحميل الأصناف إذا لم تكن محملة

        if not self.available_items_details:
             QMessageBox.information(self, "لا توجد أصناف", "لم يتم تحميل أي أصناف متاحة للاختيار.")
             return

        # استخدام نفس نافذة الحوار المحسنة من عروض الأسعار
        dialog = SelectItemForSQDialog(self.sales_manager, self) # تمرير sales_manager
        dialog.items_selected_signal.connect(self._handle_selected_items_from_dialog)
        dialog.exec()

    def _handle_selected_items_from_dialog(self, selected_items: list):
        # نفس منطق عروض الأسعار لإضافة بنود متعددة
        for item_data in selected_items:
            item_exists = any(
                self.items_table.item(row, self.COL_ITEM_ID_HIDDEN).text() == str(item_data.get('id'))
                for row in range(self.items_table.rowCount())
            )
            if not item_exists:
                # استدعاء دالة إضافة الصف الجديدة (سيتم تعريفها لاحقًا)
                self.add_item_row(item_data)
        self.update_row_numbers() # تحديث أرقام التسلسل
        self.calculate_total_order_amount() # إعادة حساب الإجمالي

    def add_item_row(self, item_data, saved_data=None):
        """
        يضيف صفًا جديدًا للصنف مع دعم الوحدات المتعددة.
        item_data: القاموس الأساسي للصنف من get_active_items_for_so.
        saved_data: القاموس المحفوظ من قاعدة البيانات (عند التعديل).
        """
        row = self.items_table.rowCount()
        self.items_table.insertRow(row)
        # تخزين تفاصيل الصنف الأساسية في الكاش إذا لم تكن موجودة
        item_id_str = str(item_data['id'])
        if item_id_str not in self.item_details_cache:
             self.item_details_cache[item_id_str] = item_data

        # --- الأعمدة الأساسية ---
        self.items_table.setItem(row, self.COL_ITEM_ID_HIDDEN, QTableWidgetItem(item_id_str))
        self.items_table.setItem(row, self.COL_SEQ, QTableWidgetItem(str(row + 1)))
        # عرض الكود والاسم معاً
        item_display_name = f"{item_data.get('item_code', '')} - {item_data.get('name_ar', '')}"
        name_item = QTableWidgetItem(item_display_name)
        name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable) # للقراءة فقط
        self.items_table.setItem(row, self.COL_ITEM_CODE_NAME, name_item)

        # --- الوصف (Editable) ---
        desc_text = saved_data.get('description') if saved_data else item_data.get('name_ar', '')
        desc_edit = QLineEdit(desc_text)
        self.items_table.setCellWidget(row, self.COL_DESC, desc_edit)

        # --- الكمية (Editable) ---
        # استخدام quantity_ordered_in_selected_unit عند التحميل
        qty_val = float(saved_data.get('quantity_ordered_in_selected_unit', 1.0)) if saved_data else 1.0
        qty_spin = QDoubleSpinBox(); qty_spin.setRange(0.01, 999999.99); qty_spin.setValue(qty_val); qty_spin.setDecimals(2)
        self.items_table.setCellWidget(row, self.COL_QTY, qty_spin)

        # --- الوحدة (QComboBox) ---
        uom_combo = QComboBox()
        uom_options = self.sales_manager.get_uoms_for_item(item_data['id'])
        default_uom_index = -1
        for index, uom in enumerate(uom_options):
            uom_combo.addItem(uom['uom_name'], uom) # تخزين القاموس الكامل
            if uom.get('is_base'):
                 default_uom_index = index # تحديد الوحدة الأساسية كافتراضي

        # تحديد الوحدة المحفوظة إذا كانت موجودة، وإلا استخدم الوحدة الأساسية
        selected_uom_index = default_uom_index
        if saved_data and saved_data.get('unit_of_measure_id'):
            saved_uom_id = saved_data['unit_of_measure_id']
            for i in range(uom_combo.count()):
                combo_item_data = uom_combo.itemData(i)
                if isinstance(combo_item_data, dict) and combo_item_data.get('uom_id') == saved_uom_id:
                    selected_uom_index = i
                    break
        if selected_uom_index != -1:
             uom_combo.setCurrentIndex(selected_uom_index)
        else: # إذا لم يتم العثور على الوحدة المحفوظة ولم يكن هناك وحدة أساسية محددة
             if uom_combo.count() > 0: uom_combo.setCurrentIndex(0) # اختر أول وحدة متاحة

        self.items_table.setCellWidget(row, self.COL_UOM, uom_combo)

        # --- السعر (Editable) ---
        # استخدام price_in_selected_unit عند التحميل
        price_val = float(saved_data.get('price_in_selected_unit', 0.0)) if saved_data else 0.0
        # إذا كان السعر 0 عند التحميل، حاول جلب السعر من الوحدة المختارة أو الافتراضي
        if price_val == 0.0:
            current_uom_data = uom_combo.currentData()
            if current_uom_data and 'sale_price' in current_uom_data and current_uom_data['sale_price'] is not None:
                 price_val = float(current_uom_data['sale_price'])
            else:
                 price_val = float(item_data.get('default_sale_price', 0.0))

        price_spin = QDoubleSpinBox(); price_spin.setDecimals(2); price_spin.setRange(0.00, 99999999.99); price_spin.setValue(price_val)
        self.items_table.setCellWidget(row, self.COL_PRICE, price_spin)

        # --- الخصم % (Editable) ---
        disc_val = float(saved_data.get('discount_percentage', 0.0)) if saved_data else 0.0
        disc_perc_spin = QDoubleSpinBox(); disc_perc_spin.setRange(0.0, 100.0); disc_perc_spin.setDecimals(2); disc_perc_spin.setValue(disc_val)
        self.items_table.setCellWidget(row, self.COL_DISC_PERC, disc_perc_spin)

        # --- الأعمدة المحسوبة (Read-only) ---
        for col_idx in [self.COL_DISC_AMT, self.COL_LINE_SUBTOTAL, self.COL_LINE_TOTAL]:
            calc_item = QTableWidgetItem("0.00")
            calc_item.setFlags(calc_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            calc_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.items_table.setItem(row, col_idx, calc_item)

        # --- زر الحذف ---
        delete_btn = QPushButton(QIcon.fromTheme("edit-delete"), "")
        delete_btn.setToolTip("حذف البند")
        self.items_table.setCellWidget(row, self.COL_DELETE_BTN, delete_btn)

        # --- ربط الإشارات ---
        qty_spin.valueChanged.connect(lambda v, r=row: self.calculate_row_totals(r))
        price_spin.valueChanged.connect(lambda v, r=row: self.calculate_row_totals(r))
        disc_perc_spin.valueChanged.connect(lambda v, r=row: self.calculate_row_totals(r))
        uom_combo.currentIndexChanged.connect(lambda i, r=row: self._on_uom_changed(r))
        delete_btn.clicked.connect(lambda c, r=row: self.remove_item_row(r))

        # حساب الإجماليات الأولية للصف
        self.calculate_row_totals(row)

    def _on_uom_changed(self, row):
        """
        تُستدعى عند تغيير الوحدة في القائمة المنسدلة للصف المحدد.
        تقوم بتحديث السعر إذا كان هناك سعر محدد للوحدة المختارة.
        """
        uom_combo = self.items_table.cellWidget(row, self.COL_UOM)
        price_spin = self.items_table.cellWidget(row, self.COL_PRICE)
        if not uom_combo or not price_spin: return

        selected_uom_data = uom_combo.currentData() # الحصول على القاموس المخزن

        new_price = None
        # التحقق مما إذا كان للوحدة المختارة سعر خاص
        if selected_uom_data and 'sale_price' in selected_uom_data and selected_uom_data['sale_price'] is not None:
            new_price = float(selected_uom_data['sale_price'])
        else:
            # إذا لم يكن هناك سعر خاص، استخدم السعر الافتراضي للصنف الأساسي
            item_id_str = self.items_table.item(row, self.COL_ITEM_ID_HIDDEN).text()
            item_master_data = self.item_details_cache.get(item_id_str)
            if item_master_data:
                new_price = float(item_master_data.get('default_sale_price', 0.0))

        if new_price is not None:
             # تحديث حقل السعر (سيؤدي هذا تلقائيًا إلى إعادة حساب الصف بسبب الإشارة المرتبطة به)
            price_spin.setValue(new_price)
        else:
            # إذا لم نتمكن من تحديد سعر، ربما نضع 0 أو نترك السعر الحالي
            # price_spin.setValue(0.0) # أو اتركه كما هو
            self.calculate_row_totals(row) # إعادة الحساب حتى لو لم يتغير السعر

    def calculate_row_totals(self, row):
        """ (مُعدلة) حساب إجماليات الصف الواحد وتحديث الأعمدة """
        try:
            # استخدام الأعمدة الصحيحة
            qty_widget = self.items_table.cellWidget(row, self.COL_QTY)
            price_widget = self.items_table.cellWidget(row, self.COL_PRICE)
            disc_perc_widget = self.items_table.cellWidget(row, self.COL_DISC_PERC)

            # التحقق من أن الودجتس موجودة قبل الوصول لقيمتها
            if not qty_widget or not price_widget or not disc_perc_widget:
                print(f"Warning: Widget not found for calculation in row {row}")
                return

            qty = qty_widget.value()
            price = price_widget.value()
            disc_perc = disc_perc_widget.value()

            subtotal_before_discount = qty * price
            disc_amt = subtotal_before_discount * (disc_perc / 100.0)
            line_subtotal = subtotal_before_discount - disc_amt
            # حالياً لا توجد ضريبة على مستوى البند في هذا التصميم
            line_total = line_subtotal

            # تحديث الأعمدة المحسوبة
            disc_amt_item = self.items_table.item(row, self.COL_DISC_AMT)
            subtotal_item = self.items_table.item(row, self.COL_LINE_SUBTOTAL)
            total_item = self.items_table.item(row, self.COL_LINE_TOTAL)

            if disc_amt_item: disc_amt_item.setText(f"{disc_amt:.2f}")
            if subtotal_item: subtotal_item.setText(f"{line_subtotal:.2f}")
            if total_item: total_item.setText(f"{line_total:.2f}")

            self.calculate_total_order_amount() # إعادة حساب الإجمالي الكلي للأمر
        except Exception as e:
            print(f"Error calculating row totals for row {row}: {e}")
            # يمكن وضع قيم افتراضية مثل 0.00 في حالة الخطأ
            for col_idx in [self.COL_DISC_AMT, self.COL_LINE_SUBTOTAL, self.COL_LINE_TOTAL]:
                 item = self.items_table.item(row, col_idx)
                 if item: item.setText("Error")
            self.calculate_total_order_amount()

    def calculate_total_order_amount(self):
        """ (مُعدلة) حساب الإجمالي الكلي للأمر """
        total = 0.0
        for r in range(self.items_table.rowCount()):
            item = self.items_table.item(r, self.COL_LINE_TOTAL) # استخدام العمود الصحيح
            if item and item.text():
                try: total += float(item.text().replace(',','')) # التعامل مع الفواصل إن وجدت
                except ValueError: pass
        self.total_value_label.setText(f"{total:,.2f}") # استخدام فاصل الآلاف
        self.total_changed.emit(total)

    def remove_item_row(self, row):
        """ (جديدة) يحذف الصف المحدد من الجدول ويعيد حساب الإجمالي. """
        self.items_table.removeRow(row)
        # إعادة ترقيم الصفوف المتبقية
        self.update_row_numbers()
        # إعادة حساب الإجمالي الكلي
        self.calculate_total_order_amount()

    def update_row_numbers(self):
        """ (مُعدلة) تحديث أرقام التسلسل في العمود الصحيح """
        for r in range(self.items_table.rowCount()):
            seq_item = QTableWidgetItem(str(r + 1))
            seq_item.setFlags(seq_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.items_table.setItem(r, self.COL_SEQ, seq_item) # استخدام العمود الصحيح

    def set_editable(self, editable):
        """ (مُعدلة) تمكين/تعطيل حقول الإدخال وأزرار الحذف """
        self.add_items_button.setEnabled(editable)
        # self.remove_item_button.setEnabled(editable) # لا يوجد زر عام للحذف الآن

        for row in range(self.items_table.rowCount()):
            # تمكين/تعطيل حقول الإدخال والكومبوبوكس
            for col_idx in [self.COL_DESC, self.COL_QTY, self.COL_UOM, self.COL_PRICE, self.COL_DISC_PERC]:
                widget = self.items_table.cellWidget(row, col_idx)
                if widget:
                    widget.setEnabled(editable)
            # تمكين/تعطيل زر الحذف في الصف
            delete_btn_widget = self.items_table.cellWidget(row, self.COL_DELETE_BTN)
            if delete_btn_widget:
                 delete_btn_widget.setEnabled(editable)

    def clear_form(self):
        """ (مُعدلة) مسح الجدول والكاش """
        self.items_table.setRowCount(0)
        self.item_details_cache.clear() # مسح الكاش عند مسح الجدول
        self.calculate_total_order_amount()

    def get_data(self):
        """ (مُعدلة) تجميع بيانات البنود للحفظ """
        items_data = []
        for r in range(self.items_table.rowCount()):
            try:
                item_id = int(self.items_table.item(r, self.COL_ITEM_ID_HIDDEN).text())
                description = self.items_table.cellWidget(r, self.COL_DESC).text().strip()
                qty_selected = self.items_table.cellWidget(r, self.COL_QTY).value()

                uom_combo = self.items_table.cellWidget(r, self.COL_UOM)
                uom_data = uom_combo.currentData() # الحصول على القاموس المخزن {uom_id: ..., uom_name: ...}
                if not uom_data or 'uom_id' not in uom_data:
                    QMessageBox.warning(self, "بيانات ناقصة", f"الرجاء اختيار وحدة قياس صالحة في السطر {r+1}.")
                    return None
                uom_id = uom_data['uom_id']

                price_selected = self.items_table.cellWidget(r, self.COL_PRICE).value()
                disc_perc = self.items_table.cellWidget(r, self.COL_DISC_PERC).value()

                # جلب القيم المحسوبة من الجدول (للتأكيد)
                disc_amt_str = self.items_table.item(r, self.COL_DISC_AMT).text().replace(',','')
                line_total_str = self.items_table.item(r, self.COL_LINE_TOTAL).text().replace(',','')
                disc_amt = float(disc_amt_str) if disc_amt_str else 0.0
                line_total = float(line_total_str) if line_total_str else 0.0


                if not description:
                     QMessageBox.warning(self, "بيانات ناقصة", f"الرجاء إدخال الوصف في السطر {r+1}.")
                     return None
                if qty_selected <= 0:
                    QMessageBox.warning(self, "بيانات غير صالحة", f"الكمية يجب أن تكون أكبر من صفر في السطر {r+1}.")
                    return None
                if price_selected < 0:
                     QMessageBox.warning(self, "بيانات غير صالحة", f"السعر لا يمكن أن يكون سالباً في السطر {r+1}.")
                     return None


                items_data.append({
                    "item_id": item_id,
                    "description": description,
                    "unit_of_measure_id": uom_id,
                    "quantity_ordered_in_selected_unit": qty_selected, # اسم الحقل الجديد لقاعدة البيانات
                    "price_in_selected_unit": price_selected,       # اسم الحقل الجديد لقاعدة البيانات
                    "discount_percentage": disc_perc,
                    "discount_amount": round(disc_amt, 2), # تقريب لمبلغ الخصم
                    "tax_rate": 0.0, # لا يوجد حالياً
                    "tax_amount": 0.0, # لا يوجد حالياً
                    "total_line_amount": round(line_total, 2) # تقريب لإجمالي السطر
                })
            except Exception as e:
                 QMessageBox.critical(self, "خطأ تجميع البيانات", f"حدث خطأ عند قراءة بيانات السطر {r+1}: {e}")
                 traceback.print_exc() # طباعة الخطأ للمطور
                 return None # إيقاف العملية عند حدوث خطأ

        if not items_data:
            QMessageBox.warning(self, "بيانات ناقصة", "يجب إضافة بند واحد على الأقل.")
            return None
        return items_data

    def fill_data(self, items_data_list):
        """ (مُعدلة) تملأ الجدول بالبيانات عند التعديل """
        self.clear_form() # مسح الجدول والكاش أولاً
        if not items_data_list:
             return

        # تحميل تفاصيل الأصناف الأساسية إذا لم تكن محملة (تحسين للأداء)
        if not self.item_details_cache:
            all_item_ids = {item_data.get("item_id") for item_data in items_data_list if item_data.get("item_id")}
            try:
                # افتراض أن هذه الدالة تجلب تفاصيل كل الأصناف النشطة
                items_details_list = self.sales_manager.get_active_items_for_so()
                self.item_details_cache = {item['id']: item for item in items_details_list if item['id'] in all_item_ids}
            except Exception as e:
                print(f"Warning: Could not pre-load item details in fill_data: {e}")
                # سنحاول جلب التفاصيل لكل صنف على حدة إذا فشل التحميل المسبق

        for item_db_data in items_data_list:
            item_id_to_fill = item_db_data.get("item_id")
            if not item_id_to_fill: continue # تخطي إذا لم يكن هناك ID

            # محاولة الحصول على التفاصيل الأساسية من الكاش
            item_master_details = self.item_details_cache.get(item_id_to_fill)

            # إذا لم يكن في الكاش، حاول جلبه من قاعدة البيانات (كحل احتياطي)
            if not item_master_details:
                try:
                    # افتراض وجود هذه الدالة لجلب تفاصيل صنف واحد
                    item_master_details = self.sales_manager.get_item_details_for_so(item_id_to_fill)
                    if item_master_details:
                         self.item_details_cache[item_id_to_fill] = item_master_details # أضفه للكاش
                except Exception as e:
                    print(f"Error fetching details for item {item_id_to_fill} during fill_data: {e}")

            if item_master_details:
                # استدعاء دالة add_item_row الجديدة مع البيانات الأساسية والبيانات المحفوظة
                self.add_item_row(item_master_details, saved_data=item_db_data)
            else:
                print(f"Warning: Could not find master details for item ID {item_id_to_fill}. Skipping row in fill_data.")

        self.update_row_numbers()
        self.calculate_total_order_amount()


# --- نافذة إضافة/تعديل أمر البيع (SalesOrderDialog) ---
# (لا تغييرات جوهرية هنا، تعتمد على الودجتس المحدثة)
class SalesOrderDialog(QDialog):
    save_requested = pyqtSignal(dict, object) # الإشارة تحمل بيانات الأمر، ومعرف الأمر (None للجديد)

    def __init__(self, sales_manager, auth_manager, user_id, so_id=None, so_details=None, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.auth_manager = auth_manager
        self.user_id = user_id
        self.so_id_for_edit = so_id
        self.so_details_for_edit = so_details # { "header": {...}, "items": [...] }

        self.setWindowTitle("إضافة أمر بيع جديد" if self.so_id_for_edit is None else f"تعديل أمر البيع")
        self.setModal(True)
        self.setMinimumWidth(850) # زيادة العرض لاستيعاب الأعمدة الجديدة
        self.setMinimumHeight(650) # زيادة الارتفاع

        self._init_ui()

        if self.so_id_for_edit and self.so_details_for_edit:
            self._fill_form_for_edit()
        else:
            self._prepare_form_for_new()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        form_container_widget = QWidget()
        form_layout = QVBoxLayout(form_container_widget)
        form_layout.setContentsMargins(10, 10, 10, 10); form_layout.setSpacing(15)

        self.header_widget = SalesOrderHeaderWidget(self.sales_manager, self.auth_manager, parent=self)
        header_groupbox = QGroupBox("معلومات أساسية"); header_gb_layout = QVBoxLayout(header_groupbox)
        header_gb_layout.addWidget(self.header_widget); form_layout.addWidget(header_groupbox)

        # استخدام الودجت المحدثة للبنود
        self.items_widget = SalesOrderItemsWidget(self.sales_manager, self.auth_manager, parent=self)
        items_groupbox = QGroupBox("بنود أمر البيع"); items_gb_layout = QVBoxLayout(items_groupbox)
        items_gb_layout.addWidget(self.items_widget)

        items_groupbox.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        form_layout.addWidget(items_groupbox, 1) # معامل التمدد 1

        # لا نحتاج لربط الإشارة هنا، الودجت الفرعية تقوم بذلك داخلياً
        # self.items_widget.total_changed.connect(self.update_header_total_display)


        scroll_area.setWidget(form_container_widget)
        main_layout.addWidget(scroll_area)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ")
        self.button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        self.button_box.accepted.connect(self.accept_dialog)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)

    def _prepare_form_for_new(self):
        self.header_widget.clear_form()
        self.items_widget.clear_form()
        try:
            new_so_number = self.sales_manager.generate_so_number()
            self.header_widget.so_number_input.setText(new_so_number)
        except Exception as e:
            QMessageBox.warning(self, "خطأ", f"فشل في توليد رقم أمر البيع: {e}")
            self.header_widget.so_number_input.setText("ERROR-GEN")

        self.header_widget.set_editable(True)
        self.items_widget.set_editable(True)

    def _fill_form_for_edit(self):
        if not self.so_details_for_edit: return
        header_data = self.so_details_for_edit.get("header", {})
        items_data = self.so_details_for_edit.get("items", [])

        self.header_widget.fill_data(header_data)
        if header_data.get("order_number"):
             self.setWindowTitle(f"تعديل أمر البيع رقم: {header_data.get('order_number','')}")

        # استدعاء دالة التعبئة المحدثة في ودجت البنود
        self.items_widget.fill_data(items_data)

        is_draft = header_data.get("status", "Draft").lower() == "draft"
        can_edit = SessionManager.has_permission(SalesOrderWidget.PERMISSION_EDIT) or SessionManager.has_permission(SalesOrderWidget.PERMISSION_MANAGE)
        is_editable = is_draft and can_edit

        self.header_widget.set_editable(is_editable)
        self.items_widget.set_editable(is_editable)
        self.button_box.button(QDialogButtonBox.StandardButton.Save).setEnabled(is_editable)

    def accept_dialog(self):
        header_data = self.header_widget.get_data()
        if header_data is None: return

        # استدعاء دالة جلب البيانات المحدثة من ودجت البنود
        items_data = self.items_widget.get_data()
        if items_data is None: return

        # الإجمالي الكلي يُحسب الآن داخل ودجت البنود، ويمكن جلبه منها
        calculated_total_amount = float(self.items_widget.total_value_label.text().replace(',',''))
        header_data["total_amount"] = round(calculated_total_amount, 2)

        so_payload = {
            "header": header_data,
            "items": items_data
        }
        self.save_requested.emit(so_payload, self.so_id_for_edit)


# --- واجهة أمر البيع الرئيسية (SalesOrderWidget) ---
# (لا تغييرات جوهرية هنا، تعتمد على الودجتس المحدثة)
class MockAuthManager: # تعريف وهمي إذا لم يتم توفيره
        def __init__(self):
            pass
class SalesOrderWidget(QWidget):
    PERMISSION_MANAGE = "sales.orders.manage"
    PERMISSION_VIEW = "sales.orders.view"
    PERMISSION_CREATE = "sales.orders.create"
    PERMISSION_EDIT = "sales.orders.edit"
    PERMISSION_CONFIRM = "sales.orders.confirm"
    PERMISSION_CANCEL = "sales.orders.cancel"

    def __init__(self, auth_manager=None, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager if auth_manager else MockAuthManager()
        self.user_id = SessionManager.get_current_user_id() if 'SessionManager' in globals() and hasattr(SessionManager, 'get_current_user_id') else 1 # قيمة افتراضية
        self.setWindowTitle("أوامر البيع"); self.setMinimumSize(800, 600)
        self.parent = parent
        self.sales_manager = SalesManager()
        self.current_so_id_for_dialog_edit = None
        self._init_ui()
        self._connect_signals()
        self.load_sales_orders_data()
        self.apply_permissions_to_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self); main_layout.setContentsMargins(10,10,10,10); main_layout.setSpacing(10)

        self.main_buttons_layout = QHBoxLayout()
        self.new_so_button = QPushButton(QIcon.fromTheme("document-new"), "أمر بيع جديد")
        self.edit_so_button = QPushButton(QIcon.fromTheme("document-edit"), "عرض/تعديل المحدد")
        self.confirm_so_button = QPushButton(QIcon.fromTheme("dialog-ok"), "تأكيد المحدد")
        self.cancel_so_button = QPushButton(QIcon.fromTheme("edit-delete"), "إلغاء المحدد")

        self.main_buttons_layout.addWidget(self.new_so_button)
        self.main_buttons_layout.addWidget(self.edit_so_button)
        self.main_buttons_layout.addStretch()
        self.main_buttons_layout.addWidget(self.confirm_so_button)
        self.main_buttons_layout.addWidget(self.cancel_so_button)
        main_layout.addLayout(self.main_buttons_layout)

        self.sos_table = QTableWidget()
        self.sos_table.setColumnCount(7)
        self.sos_table.setHorizontalHeaderLabels(["ID", "رقم الأمر", "التاريخ", "العميل", "الإجمالي", "العملة", "الحالة"])
        self.sos_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sos_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sos_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.sos_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.sos_table.setAlternatingRowColors(True); self.sos_table.setSortingEnabled(True)
        self.sos_table.setColumnHidden(0, True)

        self.sos_table.doubleClicked.connect(self.open_edit_so_dialog_for_selected)
        self.sos_table.selectionModel().selectionChanged.connect(self.update_action_buttons_state)

        main_layout.addWidget(self.sos_table)
        self.update_action_buttons_state()

    def _connect_signals(self):
        self.new_so_button.clicked.connect(self.open_new_so_dialog)
        self.edit_so_button.clicked.connect(self.open_edit_so_dialog_for_selected)
        self.cancel_so_button.clicked.connect(self.handle_cancel_selected_so)
        self.confirm_so_button.clicked.connect(self.handle_confirm_selected_so)

    def apply_permissions_to_ui(self):
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        if not can_view:
            for i in range(self.layout().count()):
                 widget = self.layout().itemAt(i).widget()
                 if widget: widget.hide() # إخفاء كل الودجتس
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض أوامر البيع.")
            return

        can_create = SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        self.new_so_button.setEnabled(can_create)
        self.update_action_buttons_state()

    def update_action_buttons_state(self):
        selected_rows = self.sos_table.selectionModel().selectedRows()
        has_selection = bool(selected_rows)

        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)
        can_edit = SessionManager.has_permission(self.PERMISSION_EDIT)
        can_confirm = SessionManager.has_permission(self.PERMISSION_CONFIRM)
        can_cancel = SessionManager.has_permission(self.PERMISSION_CANCEL)

        # زر العرض/التعديل يعتمد على صلاحية العرض أو التعديل
        self.edit_so_button.setEnabled(has_selection and (can_view or can_edit or can_manage))

        if has_selection:
            row = selected_rows[0].row()
            status_item = self.sos_table.item(row, 6)
            status = status_item.text().lower() if status_item else ""

            # يمكن تعديل المسودة فقط إذا كان لدى المستخدم صلاحية تعديل
            can_actually_edit = status == "draft" and (can_edit or can_manage)
            # زر العرض/التعديل يتم تفعيله للعرض حتى لو لم تكن مسودة (إذا كان لديه صلاحية عرض)
            self.edit_so_button.setEnabled(has_selection and (can_view or can_actually_edit))


            self.confirm_so_button.setEnabled(status == "draft" and (can_confirm or can_manage))
            self.cancel_so_button.setEnabled(status in ["draft", "confirmed"] and (can_cancel or can_manage))
        else:
            self.edit_so_button.setEnabled(False) # تعطيل إذا لم يكن هناك تحديد
            self.confirm_so_button.setEnabled(False)
            self.cancel_so_button.setEnabled(False)

    def load_sales_orders_data(self):
        """ Loads the summary of sales orders and populates the table. """
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        if not can_view:
            self.sos_table.setRowCount(0)
            # QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض أوامر البيع.") # تم عرضه في apply_permissions_to_ui
            return

        self.sos_table.setSortingEnabled(False)
        self.sos_table.setRowCount(0)
        try:
            sales_orders = self.sales_manager.get_all_sales_orders_summary()

            if sales_orders:
                self.sos_table.setRowCount(len(sales_orders))
                for row_idx, so_data in enumerate(sales_orders):
                    # Column 0: ID (Hidden)
                    id_val = str(so_data["id"])
                    id_item = QTableWidgetItem(id_val)
                    self.sos_table.setItem(row_idx, 0, id_item)

                    # Column 1: Order Number
                    order_num_val = str(so_data["order_number"])
                    order_num_item = QTableWidgetItem(order_num_val)
                    self.sos_table.setItem(row_idx, 1, order_num_item)

                    # Column 2: Order Date
                    order_date_val = str(so_data["order_date"])
                    order_date_item = QTableWidgetItem(order_date_val)
                    self.sos_table.setItem(row_idx, 2, order_date_item)

                    # Column 3: Customer Name
                    customer_name_val = str(so_data["customer_name"])
                    customer_item = QTableWidgetItem(customer_name_val)
                    self.sos_table.setItem(row_idx, 3, customer_item)

                    # Column 4: Total Amount (Formatted)
                    total_val = so_data['total_amount']
                    total_str = f"{float(total_val):,.2f}" if total_val is not None else "0.00" # استخدام فاصل الآلاف
                    total_item = QTableWidgetItem(total_str)
                    total_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.sos_table.setItem(row_idx, 4, total_item)

                    # Column 5: Currency Code
                    currency_code_val = str(so_data.get("currency_code", "N/A")) # التعامل مع القيمة المفقودة
                    currency_code_item = QTableWidgetItem(currency_code_val)
                    self.sos_table.setItem(row_idx, 5, currency_code_item)

                    # Column 6: Status
                    status_val = str(so_data["status"])
                    status_item = QTableWidgetItem(status_val)
                    self.sos_table.setItem(row_idx, 6, status_item)

            self.sos_table.resizeColumnsToContents()
            self.sos_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
            self.sos_table.setColumnHidden(0, True)

        except Exception as e:
             print(f"Error in load_sales_orders_data: {e}")
             QMessageBox.critical(self, "خطأ تحميل البيانات", f"فشل في تحميل قائمة أوامر البيع: {e}")
             traceback.print_exc() # طباعة الخطأ الكامل للمطور
        finally:
            self.sos_table.setSortingEnabled(True)
            self.update_action_buttons_state()

    def open_new_so_dialog(self):
        if not (SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء أوامر بيع جديدة.")
             return
        dialog = SalesOrderDialog(self.sales_manager, self.auth_manager, self.user_id, parent=self)
        dialog.save_requested.connect(self.handle_so_save_from_dialog)
        dialog.exec()

    def open_edit_so_dialog_for_selected(self):
        can_view_or_edit = (SessionManager.has_permission(self.PERMISSION_VIEW) or
                            SessionManager.has_permission(self.PERMISSION_EDIT) or
                            SessionManager.has_permission(self.PERMISSION_MANAGE))
        if not can_view_or_edit:
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض أو تعديل أوامر البيع.")
            return
        selected_rows = self.sos_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.information(self, "تنبيه", "الرجاء تحديد أمر بيع لعرضه أو تعديله.")
            return

        so_id_item = self.sos_table.item(selected_rows[0].row(), 0)
        if not so_id_item: return

        self.current_so_id_for_dialog_edit = int(so_id_item.text())

        try:
            header_details, items_details = self.sales_manager.get_sales_order_details(self.current_so_id_for_dialog_edit)
            if not header_details:
                QMessageBox.warning(self, "خطأ", "لم يتم العثور على تفاصيل أمر البيع المحدد.")
                return

            so_full_details = {"header": header_details, "items": items_details}
            dialog = SalesOrderDialog(self.sales_manager, self.auth_manager, self.user_id,
                                      so_id=self.current_so_id_for_dialog_edit,
                                      so_details=so_full_details, parent=self)
            dialog.save_requested.connect(self.handle_so_save_from_dialog)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل تفاصيل أمر البيع: {e}")
            traceback.print_exc()

    def handle_so_save_from_dialog(self, so_payload, so_id_from_dialog):
        """معالجة الحفظ من نافذة الحوار (للإنشاء أو التحديث)."""
        try:
            created_or_updated_id = None
            message_to_show = ""
            sender_dialog = self.sender() # الحصول على الحوار الذي أرسل الإشارة

            if so_id_from_dialog is None: # إنشاء جديد
                if not (SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
                    QMessageBox.warning(sender_dialog, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء أوامر بيع."); return

                so_id, message = self.sales_manager.add_sales_order(
                    so_payload["header"],
                    so_payload["items"],
                    self.user_id
                )
                created_or_updated_id = so_id
                message_to_show = message
                if so_id:
                    QMessageBox.information(sender_dialog, "نجاح", message)
                else:
                    QMessageBox.critical(sender_dialog, "فشل الإنشاء", message)

            else: # تحديث موجود
                if not (SessionManager.has_permission(self.PERMISSION_EDIT) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
                    QMessageBox.warning(sender_dialog, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل أوامر البيع."); return

                updated_so_id, message = self.sales_manager.update_sales_order(
                    so_id_from_dialog,
                    so_payload["header"],
                    so_payload["items"],
                    self.user_id
                )
                created_or_updated_id = updated_so_id
                message_to_show = message
                if updated_so_id:
                    QMessageBox.information(sender_dialog, "نجاح", message)
                else:
                    QMessageBox.critical(sender_dialog, "فشل التحديث", message)

            # إغلاق الحوار فقط إذا كانت العملية ناجحة
            if created_or_updated_id and isinstance(sender_dialog, QDialog):
                sender_dialog.accept() # إغلاق الحوار
                self.load_sales_orders_data() # تحديث الجدول في الواجهة الرئيسية

        except Exception as e:
            QMessageBox.critical(self.sender() if isinstance(self.sender(), QDialog) else self,
                                 "خطأ فادح", f"حدث خطأ غير متوقع أثناء معالجة أمر البيع: {e}")
            traceback.print_exc()

    def handle_cancel_selected_so(self):
        if not (SessionManager.has_permission(self.PERMISSION_CANCEL) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإلغاء أوامر البيع."); return
        selected_rows = self.sos_table.selectionModel().selectedRows()
        if not selected_rows: return
        so_id_item = self.sos_table.item(selected_rows[0].row(), 0)
        so_number_item = self.sos_table.item(selected_rows[0].row(), 1)
        if not so_id_item or not so_number_item: return

        so_id_to_cancel = int(so_id_item.text())
        so_number_to_cancel = so_number_item.text()

        reply = QMessageBox.question(self, "تأكيد الإلغاء", f"هل أنت متأكد أنك تريد إلغاء أمر البيع رقم {so_number_to_cancel}؟",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                success, message = self.sales_manager.cancel_sales_order(so_id_to_cancel, self.user_id)
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_sales_orders_data()
                else:
                     QMessageBox.critical(self, "فشل الإلغاء", message)
            except Exception as e:
                 QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء إلغاء أمر البيع: {e}")
                 traceback.print_exc()

    def handle_confirm_selected_so(self):
        if not (SessionManager.has_permission(self.PERMISSION_CONFIRM) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتأكيد أوامر البيع."); return
        selected_rows = self.sos_table.selectionModel().selectedRows()
        if not selected_rows: return
        so_id_item = self.sos_table.item(selected_rows[0].row(), 0)
        so_number_item = self.sos_table.item(selected_rows[0].row(), 1)
        if not so_id_item or not so_number_item: return

        so_id_to_confirm = int(so_id_item.text())
        so_number_to_confirm = so_number_item.text()

        reply = QMessageBox.question(self, "تأكيد أمر البيع", f"هل أنت متأكد أنك تريد تأكيد أمر البيع رقم {so_number_to_confirm}؟",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                success, message = self.sales_manager.confirm_sales_order(so_id_to_confirm, self.user_id)
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_sales_orders_data()
                else:
                     QMessageBox.critical(self, "فشل التأكيد", message)
            except Exception as e:
                 QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء تأكيد أمر البيع: {e}")
                 traceback.print_exc()

# --- قسم التشغيل الرئيسي للاختبار (يبقى كما هو) ---
if __name__ == '__main__':
    # استخدام SessionManager الوهمي إذا لم يتم توفيره من الخارج
    if 'SessionManager' not in globals():
        class SessionManager: # تعريف وهمي إذا لم يكن موجودًا
            @staticmethod
            def get_current_user_id(): return 1 # مستخدم افتراضي للاختبار
            @staticmethod
            def has_permission(permission_code):
                # print(f"Checking permission (Mock): {permission_code} -> Granted")
                return True # منح جميع الصلاحيات للاختبار

    app = QApplication(sys.argv)
    auth_manager_instance = MockAuthManager() # استخدام النسخة الوهمية للاختبار
    main_widget = SalesOrderWidget(auth_manager=auth_manager_instance)
    main_widget.show()
    sys.exit(app.exec())