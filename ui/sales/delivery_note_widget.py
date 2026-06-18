# accounting_system/ui/sales/delivery_note_widget_v3.py

import datetime
import traceback # Import traceback for detailed error messages
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QComboBox, QDateEdit, QMessageBox,
    QGridLayout, QGroupBox, QAbstractItemView, QHeaderView, QTextEdit,
    QSizePolicy, QDialog, QScrollArea, QFrame, QSplitter, QDialogButtonBox,
    QSpinBox, QDoubleSpinBox, QInputDialog, QCompleter, QAbstractSpinBox,QFileDialog
)
from PyQt6.QtCore import Qt, QDate, QStringListModel
from PyQt6.QtGui import QIcon
import os
# --- استيراد الكلاسات الحقيقية ---
# تأكد من أن هذه المسارات صحيحة بالنسبة لمشروعك
from modules.sales.sales_manager import SalesManager
from core.session_manager import SessionManager
# --- نهاية قسم استيراد الكlasses الحقيقية ---
import sys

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


# Basic function for number formatting
def format_number(value, decimals=2):
    try:
        return f"{float(value):,.{decimals}f}"
    except (ValueError, TypeError):
        return str(value)

# --- Dialog for Selecting Sales Order ---
class SelectSalesOrderDialog(QDialog):
    def __init__(self, sales_manager, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.selected_so_id = None
        self.selected_so_number = None
        self.selected_customer_name = None
        self.selected_customer_id = None
        self.selected_shipping_address = None
        self.selected_warehouse_id = None # <<-- إضافة جديدة
        self.selected_warehouse_name = None

        self.setWindowTitle("اختيار أمر بيع لإنشاء مذكرة تسليم")
        self.setMinimumWidth(600)
        layout = QVBoxLayout(self)

        self.so_table = QTableWidget()
        self.so_table.setColumnCount(7) 
        self.so_table.setHorizontalHeaderLabels(["المعرف", "رقم أمر البيع", "العميل", "تاريخ الأمر", "معرف العميل", "Warehouse ID", "Warehouse Name"])
        self.so_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.so_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.so_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.so_table.doubleClicked.connect(self.accept_selection)

        self.so_table.setColumnHidden(0, True) # ID
        self.so_table.setColumnHidden(4, True) # Customer ID
        self.so_table.setColumnHidden(5, True) # Warehouse ID
        self.so_table.setColumnHidden(6, True) # Warehouse Name

        self.so_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.so_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.so_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        layout.addWidget(self.so_table)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.accept_selection) # Renamed to avoid conflict
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

        self._load_sales_orders()

    def _load_sales_orders(self):
        try:
            orders = self.sales_manager.get_all_sales_orders_summary()
            # <<-- تعديل: تغيير معايير الأهلية لتشمل الأوامر المشحونة جزئياً -->>
            eligible_orders = [o for o in orders if o["status"] in ["Confirmed", "Partially Shipped"]]

            self.so_table.setRowCount(len(eligible_orders))
            for row, order_data in enumerate(eligible_orders):
                so_id = order_data["id"]
                so_number = order_data["order_number"]
                customer_name = order_data["customer_name"]
                order_date = order_data["order_date"]
                customer_id = order_data["customer_id"]
                # <<-- إضافة جديدة: جلب بيانات المخزن -->>
                warehouse_id = order_data["warehouse_id"]
                warehouse_name = order_data["warehouse_name"]
                
                # ... (كود جلب عنوان الشحن يبقى كما هو) ...
                header, _ = self.sales_manager.get_sales_order_details(so_id)
                shipping_street = header.get("shipping_address_street", "") if header else ""
                shipping_city = header.get("shipping_address_city", "") if header else ""
                shipping_country = header.get("shipping_address_country", "") if header else ""
                full_address = f"{shipping_street}\n{shipping_city}, {shipping_country}".strip()

                self.so_table.setItem(row, 0, QTableWidgetItem(str(so_id)))
                self.so_table.setItem(row, 1, QTableWidgetItem(so_number))
                self.so_table.setItem(row, 2, QTableWidgetItem(customer_name))
                self.so_table.setItem(row, 3, QTableWidgetItem(str(order_date)))
                self.so_table.setItem(row, 4, QTableWidgetItem(str(customer_id)))
                # <<-- إضافة جديدة: تعبئة خلايا المخزن -->>
                self.so_table.setItem(row, 5, QTableWidgetItem(str(warehouse_id)))
                self.so_table.setItem(row, 6, QTableWidgetItem(str(warehouse_name)))

                self.so_table.item(row, 0).setData(Qt.ItemDataRole.UserRole, full_address)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل أوامر البيع: {e}\n{traceback.format_exc()}")
            self.so_table.setRowCount(0)

    # في ملف delivery_note_widget.py، داخل كلاس SelectSalesOrderDialog

    def accept_selection(self):
        selected_rows = self.so_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء اختيار أمر بيع أولاً.")
            return
        
        selected_row = selected_rows[0].row()
        try:
            # --- بداية التعديل ---

            # التحقق من معرف المخزن أولاً لأنه سبب الخطأ
            warehouse_id_item = self.so_table.item(selected_row, 5)
            if warehouse_id_item is None or warehouse_id_item.text() == 'None' or not warehouse_id_item.text().strip():
                so_number_for_msg = self.so_table.item(selected_row, 1).text()
                QMessageBox.critical(self, "بيانات ناقصة", 
                                    f"أمر البيع المحدد ({so_number_for_msg}) لا يحتوي على مخزن مرتبط به.\n\n"
                                    "الرجاء تعديل أمر البيع أولاً وتحديد مخزن له قبل إنشاء مذكرة تسليم.")
                return

            # إذا كان معرف المخزن موجودًا، نستكمل باقي العمليات بأمان
            self.selected_warehouse_id = int(warehouse_id_item.text())
            
            # جلب باقي البيانات
            self.selected_so_id = int(self.so_table.item(selected_row, 0).text())
            self.selected_so_number = self.so_table.item(selected_row, 1).text()
            self.selected_customer_name = self.so_table.item(selected_row, 2).text()
            self.selected_customer_id = int(self.so_table.item(selected_row, 4).text())
            self.selected_shipping_address = self.so_table.item(selected_row, 0).data(Qt.ItemDataRole.UserRole)
            self.selected_warehouse_name = self.so_table.item(selected_row, 6).text()
            
            # --- نهاية التعديل ---
            
            super().accept() # إغلاق النافذة بنجاح بعد التأكد من صحة كل البيانات

        except (ValueError, TypeError) as ve:
            # هذا القسم سيلتقط أي أخطاء تحويل أخرى قد تحدث
            QMessageBox.critical(self, "خطأ", f"فشل في تحويل البيانات المحددة: {ve}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ عند اختيار أمر البيع: {e}")
    # --- Dialog for Selecting Items (Not primary for DN creation from SO) ---
    
class SelectItemDialog(QDialog):
    def __init__(self, sales_manager, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.selected_item = None

        self.setWindowTitle("اختيار / بحث عن صنف")
        self.setMinimumWidth(700)
        layout = QVBoxLayout(self)

        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("بحث:"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("أدخل كود الصنف أو جزء من الاسم...")
        self.search_edit.textChanged.connect(self._filter_items)
        search_layout.addWidget(self.search_edit)
        layout.addLayout(search_layout)

        self.items_table = QTableWidget()
        self.items_table.setColumnCount(5)
        self.items_table.setHorizontalHeaderLabels(["المعرف", "كود الصنف", "اسم الصنف", "الوحدة", "السعر الافتراضي"])
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.items_table.doubleClicked.connect(self.accept_selection) # Renamed
        self.items_table.setColumnHidden(0, True)
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.items_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.items_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        layout.addWidget(self.items_table)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.accept_selection) # Renamed
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

        self._load_all_items()

    def _load_all_items(self):
        try:
            self.all_items_data = self.sales_manager.get_active_items_for_so()
            if not self.all_items_data:
                self.all_items_data = []
            self._populate_items_table(self.all_items_data)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل الأصناف: {e}\n{traceback.format_exc()}")
            self.all_items_data = []
            self.items_table.setRowCount(0)

    def _populate_items_table(self, items_list):
        self.items_table.setRowCount(len(items_list))
        for row, item in enumerate(items_list):
            item_id = item.get("id")
            item_code = item.get("item_code", "N/A")
            item_name = item.get("name_ar", "N/A")
            uom_name = item.get("unit_name", "N/A")
            price = item.get("default_sale_price", 0.0)

            self.items_table.setItem(row, 0, QTableWidgetItem(str(item_id)))
            self.items_table.setItem(row, 1, QTableWidgetItem(item_code))
            self.items_table.setItem(row, 2, QTableWidgetItem(item_name))
            self.items_table.setItem(row, 3, QTableWidgetItem(uom_name))
            price_item = QTableWidgetItem(format_number(price))
            price_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.items_table.setItem(row, 4, price_item)
            self.items_table.item(row, 0).setData(Qt.ItemDataRole.UserRole, item)

    def _filter_items(self):
        search_text = self.search_edit.text().strip().lower()
        if not search_text:
            self._populate_items_table(self.all_items_data)
            return
        filtered_items = [
            item for item in self.all_items_data
            if search_text in str(item.get("item_code", "")).lower() or \
               search_text in str(item.get("name_ar", "")).lower()
        ]
        self._populate_items_table(filtered_items)

    def accept_selection(self): # Renamed
        selected_rows = self.items_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء اختيار صنف أولاً.")
            return
        selected_row = selected_rows[0].row()
        self.selected_item = self.items_table.item(selected_row, 0).data(Qt.ItemDataRole.UserRole)
        if isinstance(self.selected_item, dict):
            super().accept() # Call QDialog.accept()
        else:
            QMessageBox.critical(self, "خطأ", "فشل في استرداد بيانات الصنف المحدد.")


# --- Dialog for Creating Delivery Note (Modal) ---
class DeliveryNoteDialog(QDialog):
    def __init__(self, sales_manager, user_id, so_id, so_number, customer_id, customer_name, shipping_address,initial_warehouse_id=None, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.user_id = user_id
        self.so_id = so_id
        self.so_number = so_number
        self.customer_id = customer_id
        self.customer_name = customer_name
        self.initial_shipping_address = shipping_address
        self.initial_warehouse_id = initial_warehouse_id 

        self.dn_data = None

        self.setWindowTitle(f"إنشاء مذكرة تسليم جديدة من أمر البيع: {so_number}")
        self.setMinimumSize(800, 600) 
        self.setModal(True)

        self._init_ui()
        # <<< بداية التعديل: استدعاء دالة لتعبئة رقم المذكرة >>>
        self._prepare_new_note_fields()
        # <<< نهاية التعديل >>>
        self._load_warehouses()
        self._set_initial_warehouse() 

        self._load_so_items()


    def _init_ui(self):
        layout = QVBoxLayout(self)

        header_group = QGroupBox("بيانات رأس مذكرة التسليم")
        header_grid = QGridLayout(header_group)

        header_grid.addWidget(QLabel("رقم المذكرة:"), 0, 0)
        self.dn_number_edit = QLineEdit()
        self.dn_number_edit.setReadOnly(True)
        # <<< تعديل: تم حذف النص الثابت من هنا >>>
        # self.dn_number_edit.setText("(سيتم إنشاؤه تلقائياً)")
        header_grid.addWidget(self.dn_number_edit, 0, 1)

        # ... (باقي كود الدالة _init_ui يبقى كما هو بدون تغيير) ...
        header_grid.addWidget(QLabel("تاريخ المذكرة:"), 0, 2)
        self.dn_date_edit = QDateEdit(QDate.currentDate())
        self.dn_date_edit.setCalendarPopup(True)
        self.dn_date_edit.setDisplayFormat("yyyy-MM-dd")
        header_grid.addWidget(self.dn_date_edit, 0, 3)

        header_grid.addWidget(QLabel("أمر البيع المصدر:"), 1, 0)
        self.so_number_label = QLabel(self.so_number)
        header_grid.addWidget(self.so_number_label, 1, 1)

        header_grid.addWidget(QLabel("العميل:"), 1, 2)
        self.customer_name_label = QLabel(self.customer_name)
        header_grid.addWidget(self.customer_name_label, 1, 3)

        header_grid.addWidget(QLabel("مخزن الشحن:*"), 2, 0)
        self.warehouse_combo = QComboBox()
        header_grid.addWidget(self.warehouse_combo, 2, 1, 1, 3) 
        self.warehouse_combo.currentIndexChanged.connect(self._on_warehouse_changed)


        header_grid.addWidget(QLabel("عنوان الشحن:"), 3, 0) 
        self.shipping_address_edit = QTextEdit(self.initial_shipping_address)
        self.shipping_address_edit.setFixedHeight(60)
        header_grid.addWidget(self.shipping_address_edit, 3, 1, 1, 3)

        header_grid.addWidget(QLabel("تاريخ الشحن المتوقع:"), 4, 0) 
        self.shipping_date_edit = QDateEdit(QDate.currentDate())
        self.shipping_date_edit.setCalendarPopup(True)
        self.shipping_date_edit.setDisplayFormat("yyyy-MM-dd")
        header_grid.addWidget(self.shipping_date_edit, 4, 1)

        header_grid.addWidget(QLabel("شركة الشحن:"), 4, 2) 
        self.carrier_name_edit = QLineEdit()
        header_grid.addWidget(self.carrier_name_edit, 4, 3)

        header_grid.addWidget(QLabel("رقم التتبع:"), 5, 0) 
        self.tracking_number_edit = QLineEdit()
        header_grid.addWidget(self.tracking_number_edit, 5, 1)

        layout.addWidget(header_group)

        items_group = QGroupBox("بنود مذكرة التسليم")
        items_layout = QVBoxLayout(items_group)
        items_buttons_layout = QHBoxLayout()
        self.remove_item_button = QPushButton(QIcon.fromTheme("list-remove"), "حذف البند المحدد")
        self.remove_item_button.clicked.connect(self._remove_item)
        items_buttons_layout.addWidget(self.remove_item_button)
        items_buttons_layout.addStretch()
        items_layout.addLayout(items_buttons_layout)
        self.dn_items_table = QTableWidget()
        self.dn_items_table.setColumnCount(10)
        self.dn_items_table.setHorizontalHeaderLabels([
            "item_id", "so_item_id", "كود الصنف", "اسم الصنف", "الوحدة",
            "الكمية المطلوبة", "تم تسليمه سابقاً", "الكمية للتسليم الآن",
            "warehouse_id", "المخزن"
        ])
        self.dn_items_table.setColumnHidden(0, True)
        self.dn_items_table.setColumnHidden(1, True)
        self.dn_items_table.setColumnHidden(8, True)
        for i in range(2, 7):
            self.dn_items_table.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
        self.dn_items_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.dn_items_table.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        self.dn_items_table.horizontalHeader().setSectionResizeMode(9, QHeaderView.ResizeMode.Interactive)
        self.dn_items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.dn_items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        items_layout.addWidget(self.dn_items_table)
        layout.addWidget(items_group)

        notes_group = QGroupBox("ملاحظات")
        notes_layout = QVBoxLayout(notes_group)
        self.notes_edit = QTextEdit()
        self.notes_edit.setFixedHeight(80)
        notes_layout.addWidget(self.notes_edit)
        layout.addWidget(notes_group)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ المذكرة")
        button_box.accepted.connect(self._save_delivery_note)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        self.setLayout(layout)

    def _prepare_new_note_fields(self):
        """
        (دالة جديدة)
        تقوم بتوليد وتعبئة رقم مذكرة التسليم عند فتح النافذة.
        """
        try:
            new_dn_number = self.sales_manager.generate_delivery_note_number()
            self.dn_number_edit.setText(new_dn_number)
        except Exception as e:
            QMessageBox.warning(self, "خطأ", f"فشل في توليد رقم مذكرة التسليم: {e}")
            self.dn_number_edit.setText("ERROR-GEN")


    def _load_warehouses(self):
        """تحميل المخازن النشطة في الكومبو بوكس."""
        try:
            warehouses = self.sales_manager.get_active_warehouses_for_selection()
            self.warehouse_combo.clear()
            if warehouses:
                self.warehouse_combo.addItem("-- اختر المخزن --", None)
                for wh in warehouses:
                    self.warehouse_combo.addItem(wh["name"], wh["id"])
            else:
                self.warehouse_combo.addItem("لا توجد مخازن معرفة", None)
                self.warehouse_combo.setEnabled(False)
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل المخازن", f"فشل في تحميل قائمة المخازن: {e}")
            self.warehouse_combo.addItem("خطأ في التحميل", None)
            self.warehouse_combo.setEnabled(False)

    def _set_initial_warehouse(self):
        if self.initial_warehouse_id is not None:
            index = self.warehouse_combo.findData(self.initial_warehouse_id)
            if index != -1:
                self.warehouse_combo.setCurrentIndex(index)
            else:
                QMessageBox.warning(self, "تحذير", "المخزن المحدد في أمر البيع غير موجود أو غير نشط.")


    def _on_warehouse_changed(self):
        """
        يتم استدعاؤها عند تغيير اختيار المخزن.
        يمكن استخدامها لتحديث جدول البنود إذا كان المخزن يؤثر على الكميات المتاحة (غير مطبق حاليًا).
        الأهم هو أن جدول البنود سيعرض اسم المخزن المختار.
        """
        selected_warehouse_id = self.warehouse_combo.currentData()
        selected_warehouse_name = self.warehouse_combo.currentText()

        if selected_warehouse_id is None:
            # إذا لم يتم اختيار مخزن، يمكن مسح عمود المخزن في الجدول أو إظهار رسالة
            for row in range(self.dn_items_table.rowCount()):
                self.dn_items_table.setItem(row, 8, QTableWidgetItem("None")) # warehouse_id
                self.dn_items_table.setItem(row, 9, QTableWidgetItem("اختر مخزن الشحن")) # warehouse_name
            return

        # تحديث عمود المخزن في الجدول لجميع الصفوف ليعكس الاختيار الجديد
        for row in range(self.dn_items_table.rowCount()):
            self.dn_items_table.setItem(row, 8, QTableWidgetItem(str(selected_warehouse_id)))
            item_wh_name = QTableWidgetItem(selected_warehouse_name)
            item_wh_name.setFlags(item_wh_name.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.dn_items_table.setItem(row, 9, item_wh_name)


    def _load_so_items(self):
        """
        (نسخة محدثة) تحميل بنود أمر البيع وعرض الكميات بالوحدة المختارة (Selected Unit).
        """
        try:
            # هذه الدالة في SalesManager تجلب بالفعل balance_quantity بالوحدة المختارة
            items_data = self.sales_manager.get_sales_order_items_for_delivery(self.so_id)

            self.dn_items_table.setRowCount(0)
            self.dn_items_table.blockSignals(True)

            if not items_data:
                print(f"لا توجد بنود متاحة للتسليم لأمر البيع ID: {self.so_id}")
                self.dn_items_table.blockSignals(False)
                return

            # جلب المخزن المختار
            current_selected_warehouse_id = self.warehouse_combo.currentData()
            current_selected_warehouse_name = self.warehouse_combo.currentText()
            warehouse_id_str = str(current_selected_warehouse_id) if current_selected_warehouse_id else "None"
            warehouse_name_str = current_selected_warehouse_name if current_selected_warehouse_id else "اختر مخزناً"

            for row_idx, item_detail in enumerate(items_data):
                self.dn_items_table.insertRow(row_idx)

                so_item_id = str(item_detail.get("so_item_id"))
                item_id = str(item_detail.get("item_id"))
                
                # --- تخزين unit_of_measure_id (هام جداً) ---
                uom_id = item_detail.get("unit_of_measure_id")
                
                # تعبئة الأعمدة
                item_id_cell = QTableWidgetItem(item_id)
                # تخزين unit_of_measure_id كبيانات مخفية في العمود الأول
                item_id_cell.setData(Qt.ItemDataRole.UserRole, uom_id) 
                
                self.dn_items_table.setItem(row_idx, 0, item_id_cell)
                self.dn_items_table.setItem(row_idx, 1, QTableWidgetItem(so_item_id))
                self.dn_items_table.setItem(row_idx, 2, QTableWidgetItem(item_detail.get("item_code", "N/A")))
                self.dn_items_table.setItem(row_idx, 3, QTableWidgetItem(item_detail.get("item_name", "N/A")))
                self.dn_items_table.setItem(row_idx, 4, QTableWidgetItem(item_detail.get("uom_name", "N/A"))) # عرض اسم الوحدة المختارة

                # الكميات هنا هي بالوحدة المختارة (Selected Unit)
                ordered_qty = float(item_detail.get("quantity_ordered_in_selected_unit", 0.0))
                # حساب المسلم سابقاً بالوحدة المختارة (يتطلب أن تعيد الدالة في sales_manager هذا الحقل بدقة)
                # نفترض هنا أن balance_quantity محسوب صحيحاً في SalesManager
                balance_qty = float(item_detail.get("balance_quantity", 0.0))
                delivered_prev = ordered_qty - balance_qty # حساب تقريبي للعرض

                ordered_item = QTableWidgetItem(format_number(ordered_qty))
                ordered_item.setFlags(ordered_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.dn_items_table.setItem(row_idx, 5, ordered_item)

                delivered_prev_item = QTableWidgetItem(format_number(delivered_prev))
                delivered_prev_item.setFlags(delivered_prev_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.dn_items_table.setItem(row_idx, 6, delivered_prev_item)

                # حقل الإدخال "الكمية للتسليم الآن"
                deliver_now_spinbox = QDoubleSpinBox()
                deliver_now_spinbox.setDecimals(2)
                deliver_now_spinbox.setMinimum(0.0)
                deliver_now_spinbox.setMaximum(balance_qty) # الحد الأقصى هو الرصيد المتبقي
                deliver_now_spinbox.setValue(balance_qty)
                deliver_now_spinbox.setProperty("balance_qty", balance_qty)
                self.dn_items_table.setCellWidget(row_idx, 7, deliver_now_spinbox)

                # المخزن
                self.dn_items_table.setItem(row_idx, 8, QTableWidgetItem(warehouse_id_str))
                warehouse_display = QTableWidgetItem(warehouse_name_str)
                warehouse_display.setFlags(warehouse_display.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.dn_items_table.setItem(row_idx, 9, warehouse_display)

            self.dn_items_table.blockSignals(False)

        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل البنود", f"فشل في تحميل بنود أمر البيع: {e}\n{traceback.format_exc()}")
            self.dn_items_table.setRowCount(0)
            
    def _save_delivery_note(self):
        """
        (نسخة محدثة) جمع البيانات وإرسالها للحفظ.
        """
        selected_warehouse_id = self.warehouse_combo.currentData()
        if selected_warehouse_id is None:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء اختيار مخزن الشحن أولاً.")
            self.warehouse_combo.setFocus()
            return

        items_to_deliver = []
        has_items_with_quantity = False

        for row in range(self.dn_items_table.rowCount()):
            deliver_now_widget = self.dn_items_table.cellWidget(row, 7)
            deliver_now_qty = deliver_now_widget.value()
            balance_qty = deliver_now_widget.property("balance_qty")
            
            if deliver_now_qty > balance_qty:
                QMessageBox.warning(self, "تجاوز الكمية", f"الكمية في الصف {row+1} تتجاوز المتبقي.")
                return

            if deliver_now_qty > 0:
                has_items_with_quantity = True
                
                item_id_item = self.dn_items_table.item(row, 0)
                so_item_id_item = self.dn_items_table.item(row, 1)
                
                # --- استخراج unit_of_measure_id المخزن سابقاً ---
                uom_id = item_id_item.data(Qt.ItemDataRole.UserRole)

                items_to_deliver.append({
                    "so_item_id": int(so_item_id_item.text()), 
                    "item_id": int(item_id_item.text()),
                    "quantity_shipped": deliver_now_qty, # هذه هي الكمية بالوحدة المختارة
                    "unit_of_measure_id": uom_id,        # نرسل معرف الوحدة ليتم التحويل في الخلفية
                    "warehouse_id": selected_warehouse_id
                })

        if not has_items_with_quantity:
             QMessageBox.warning(self, "خطأ", "يجب تحديد كمية للتسليم لبند واحد على الأقل.")
             return

        dn_header_data = {
            "sales_order_id": self.so_id,
            "ship_date": self.dn_date_edit.date().toString("yyyy-MM-dd"),
            "status": "Draft",
            "shipping_details": self.shipping_address_edit.toPlainText().strip(),
            "notes": self.notes_edit.toPlainText().strip() or None,
            "warehouse_id": selected_warehouse_id, 
        }

        try:
            # استدعاء SalesManager
            success, result = self.sales_manager.create_delivery_note(dn_header_data, items_to_deliver, self.user_id)
            if success:
                self.dn_data = result
                QMessageBox.information(self, "نجاح", f"تم إنشاء مذكرة التسليم رقم {result.get('dn_number')} بنجاح.")
                super().accept()
            else:
                QMessageBox.critical(self, "خطأ إنشاء", str(result))
        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ: {e}\n{traceback.format_exc()}")
    def _remove_item(self): # <--- الدالة موجودة هنا
        selected_rows = self.dn_items_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد البند المراد حذفه.")
            return
        reply = QMessageBox.question(self, "تأكيد الحذف", "هل أنت متأكد من رغبتك في حذف البند المحدد من المذكرة؟",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            for item in sorted(selected_rows, key=lambda x: x.row(), reverse=True):
                self.dn_items_table.removeRow(item.row())

# --- Main Delivery Note Widget ---
class DeliveryNoteWidget(QWidget):
    PERMISSION_MANAGE = "sales.deliverynotes.manage"
    PERMISSION_VIEW = "sales.deliverynotes.view"
    PERMISSION_CREATE = "sales.deliverynotes.create"
    PERMISSION_EDIT = "sales.deliverynotes.edit" # For editing drafts
    PERMISSION_SHIP = "sales.deliverynotes.ship" # Critical permission for inventory
    PERMISSION_CANCEL = "sales.deliverynotes.cancel"
    PERMISSION_PRINT = "sales.deliverynotes.print"
    # A new permission for the final delivery confirmation step
    PERMISSION_MARK_DELIVERED = "sales.deliverynotes.manage" 

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = SessionManager.get_current_user_id()
        self.sales_manager = SalesManager() # استخدام الكلاس الحقيقي
        self.current_dn_id: int | None = None
        self.current_dn_status: str | None = None

        self.setWindowIcon(QIcon(resource_path("assets/icons/dlivary.png"))) # تأكد من صحة المسار
        self.setWindowTitle("إدارة مذكرات التسليم")
        self.setMinimumSize(800, 500)

        self._init_ui()
        self._connect_signals()
        self._apply_permissions() # Apply permissions first
        self._load_delivery_notes_summary()
        self._update_action_buttons_state()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        buttons_layout = QHBoxLayout()
        self.new_dn_button = QPushButton(QIcon.fromTheme("document-new"), "مذكرة تسليم جديدة")
        self.confirm_dn_button = QPushButton(QIcon.fromTheme("object-select"), "تأكيد الشحن")
        self.deliver_dn_button = QPushButton(QIcon.fromTheme("emblem-ok"), "تم التسليم")
        self.cancel_dn_button = QPushButton(QIcon.fromTheme("edit-delete"), "إلغاء المذكرة") # زر جديد للإلغاء
        self.print_dn_button = QPushButton(QIcon.fromTheme("document-print"), "طباعة")
        self.refresh_list_button = QPushButton(QIcon.fromTheme("view-refresh"), "تحديث")

        buttons_layout.addWidget(self.new_dn_button)
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.confirm_dn_button)
        buttons_layout.addWidget(self.deliver_dn_button)
        buttons_layout.addWidget(self.cancel_dn_button)
        buttons_layout.addWidget(self.print_dn_button)
        buttons_layout.addWidget(self.refresh_list_button)
        main_layout.addLayout(buttons_layout)

        self.dn_list_table = QTableWidget()
        self.dn_list_table.setColumnCount(7)
        self.dn_list_table.setHorizontalHeaderLabels(["المعرف", "رقم المذكرة", "التاريخ", "العميل", "أمر البيع", "Status", "الحالة"])
        self.dn_list_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.dn_list_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.dn_list_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.dn_list_table.setColumnHidden(0, True); self.dn_list_table.setColumnHidden(5, True)
        self.dn_list_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        main_layout.addWidget(self.dn_list_table)
        self.setLayout(main_layout)

    def _connect_signals(self):
        self.new_dn_button.clicked.connect(self._launch_new_delivery_note_dialog)
        self.confirm_dn_button.clicked.connect(lambda: self._update_status("Shipped"))
        self.deliver_dn_button.clicked.connect(lambda: self._update_status("Delivered"))
        self.cancel_dn_button.clicked.connect(lambda: self._update_status("Cancelled"))
        self.print_dn_button.clicked.connect(self._print_delivery_note)
        self.refresh_list_button.clicked.connect(self._load_delivery_notes_summary)
        self.dn_list_table.selectionModel().selectionChanged.connect(self._on_dn_selection_changed)


    def _apply_permissions(self):
        # --- بداية التعديل: تطبيق الصلاحيات عند تحميل الواجهة ---
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        if not can_view:
            for i in range(self.layout().count()): self.layout().itemAt(i).widget().hide()
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك صلاحية لعرض هذه الشاشة.")
            return

        can_create = SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        self.new_dn_button.setEnabled(can_create)
        self._update_action_buttons_state()
        
    def _translate_status(self, status_code):
        status_map = {"Draft": "مسودة", "Prepared": "تم التجهيز", "Shipped": "تم الشحن", "Delivered": "تم التسليم", "Cancelled": "ملغاة"}
        return status_map.get(status_code, status_code)

    def _load_delivery_notes_summary(self):
        self.current_dn_id = None; self.current_dn_status = None
        self.dn_list_table.clearSelection(); self._update_action_buttons_state()
        if not (SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض قائمة مذكرات التسليم.")
            self.dn_list_table.setRowCount(0); return
        try:
            summaries = self.sales_manager.get_all_delivery_notes_summary()
            self.dn_list_table.setRowCount(0)
            if summaries:
                for row, summary in enumerate(summaries):
                    self.dn_list_table.insertRow(row)
                    dn_id = summary["id"] # اسم الحقل قد يختلف في البيانات الحقيقية (كان dn_id في الـ mock)
                    dn_number = summary["delivery_note_number"]
                    dn_date = str(summary["ship_date"]) # اسم الحقل قد يختلف (كان dn_date في الـ mock)
                    customer_name = summary["customer_name"]
                    so_number = summary["sales_order_number"] # اسم الحقل قد يختلف (كان so_number في الـ mock)
                    status_code = summary["status"]
                    status_display = self._translate_status(status_code)
                    self.dn_list_table.setItem(row, 0, QTableWidgetItem(str(dn_id)))
                    self.dn_list_table.setItem(row, 1, QTableWidgetItem(dn_number))
                    self.dn_list_table.setItem(row, 2, QTableWidgetItem(dn_date))
                    self.dn_list_table.setItem(row, 3, QTableWidgetItem(customer_name))
                    self.dn_list_table.setItem(row, 4, QTableWidgetItem(so_number))
                    self.dn_list_table.setItem(row, 5, QTableWidgetItem(status_code))
                    self.dn_list_table.setItem(row, 6, QTableWidgetItem(status_display))
            else: self.dn_list_table.setRowCount(0)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل ملخص مذكرات التسليم: {e}\n{traceback.format_exc()}")
            self.dn_list_table.setRowCount(0)

    def _on_dn_selection_changed(self, selected, deselected):
        selected_indexes = self.dn_list_table.selectionModel().selectedRows()
        if selected_indexes:
            selected_row = selected_indexes[0].row()
            dn_id_item = self.dn_list_table.item(selected_row, 0)
            status_item = self.dn_list_table.item(selected_row, 5)
            if dn_id_item and dn_id_item.text() and status_item and status_item.text():
                try: self.current_dn_id = int(dn_id_item.text()); self.current_dn_status = status_item.text()
                except ValueError: self.current_dn_id = None; self.current_dn_status = None; print(f"Warning: Could not parse DN ID from '{dn_id_item.text()}'")
            else: self.current_dn_id = None; self.current_dn_status = None
        else: self.current_dn_id = None; self.current_dn_status = None
        self._update_action_buttons_state()

    def _update_action_buttons_state(self):
        # --- بداية التعديل: تطبيق الصلاحيات عند تحديد صف ---
        dn_selected = self.current_dn_id is not None
        
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_ship = SessionManager.has_permission(self.PERMISSION_SHIP)
        can_mark_delivered = SessionManager.has_permission(self.PERMISSION_MARK_DELIVERED)
        can_cancel = SessionManager.has_permission(self.PERMISSION_CANCEL)
        can_print = SessionManager.has_permission(self.PERMISSION_PRINT)
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)

        can_ship_now = dn_selected and self.current_dn_status in ["Draft", "Prepared"] and (can_ship or can_manage)
        can_deliver_now = dn_selected and self.current_dn_status == "Shipped" and (can_mark_delivered or can_manage)
        can_cancel_now = dn_selected and self.current_dn_status in ["Draft", "Prepared", "Shipped"] and (can_cancel or can_manage)
        can_print_now = dn_selected and (can_print or can_view or can_manage)

        self.confirm_dn_button.setEnabled(can_ship_now)
        self.deliver_dn_button.setEnabled(can_deliver_now)
        self.cancel_dn_button.setEnabled(can_cancel_now)
        self.print_dn_button.setEnabled(can_print_now)
        # --- نهاية التعديل ---

    def _launch_new_delivery_note_dialog(self):
        if not (SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء مذكرة تسليم جديدة.")
            return
        so_dialog = SelectSalesOrderDialog(self.sales_manager, self)
        if so_dialog.exec():
            so_id = so_dialog.selected_so_id
            so_number = so_dialog.selected_so_number
            customer_id = so_dialog.selected_customer_id
            customer_name = so_dialog.selected_customer_name
            shipping_address = so_dialog.selected_shipping_address
            # <<-- إضافة جديدة: جلب المخزن من نافذة الاختيار -->>
            warehouse_id = so_dialog.selected_warehouse_id
            
            if so_id:
                # <<-- تعديل: تمرير warehouse_id إلى نافذة المذكرة -->>
                dn_dialog = DeliveryNoteDialog(self.sales_manager, self.user_id, so_id, so_number, 
                                               customer_id, customer_name, shipping_address, 
                                               initial_warehouse_id=warehouse_id, parent=self)
                if dn_dialog.exec():
                    self._load_delivery_notes_summary()

                    new_dn_data = dn_dialog.dn_data
                    if new_dn_data and new_dn_data.get("dn_id"):
                        new_dn_id_to_select = new_dn_data["dn_id"]
                        for row in range(self.dn_list_table.rowCount()):
                            if self.dn_list_table.item(row, 0).text() == str(new_dn_id_to_select):
                                self.dn_list_table.selectRow(row); break

    def _update_status(self, new_status):
        if not self.current_dn_id: QMessageBox.warning(self, "تنبيه", "الرجاء تحديد مذكرة تسليم أولاً."); return

        permission_needed = None
        if new_status == "Shipped":
            permission_needed = self.PERMISSION_SHIP
        elif new_status == "Delivered":
            permission_needed = self.PERMISSION_MARK_DELIVERED
        elif new_status == "Cancelled":
            permission_needed = self.PERMISSION_CANCEL
        
        has_permission = (SessionManager.has_permission(self.PERMISSION_MANAGE) or 
                          (permission_needed and SessionManager.has_permission(permission_needed)))

        if not has_permission:
            QMessageBox.warning(self, "صلاحية مرفوضة", f"ليس لديك الصلاحية لتغيير الحالة إلى '{self._translate_status(new_status)}'.")
            return
        confirm_msg = f"هل أنت متأكد من رغبتك في تغيير حالة المذكرة إلى '{self._translate_status(new_status)}'؟"
        reply = QMessageBox.question(self, "تأكيد التحديث", confirm_msg, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                success, message = self.sales_manager.update_delivery_note_status(self.current_dn_id, new_status, self.user_id)
                if success: QMessageBox.information(self, "نجاح", message); self._load_delivery_notes_summary()
                else: QMessageBox.critical(self, "خطأ", message)
            except Exception as e: QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع عند تحديث الحالة: {e}\n{traceback.format_exc()}")


    def _print_delivery_note(self):
        can_print_or_view = (SessionManager.has_permission(self.PERMISSION_PRINT) or 
                             SessionManager.has_permission(self.PERMISSION_VIEW) or 
                             SessionManager.has_permission(self.PERMISSION_MANAGE))
        if not can_print_or_view:
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لطباعة مذكرات التسليم.")
            return
        if not self.current_dn_id:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد مذكرة تسليم لطباعتها.")
            return

        # استدعاء دالة الطباعة الجديدة من المدير
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.sales_manager.generate_delivery_note_pdf(
                self.current_dn_id, 
                self.user_id
            )
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path:
                # سؤال المستخدم أين يريد حفظ الملف
                suggested_filename = os.path.basename(file_path)
                save_path, _ = QFileDialog.getSaveFileName(
                    self, "حفظ مذكرة التسليم كـ PDF", suggested_filename, "PDF Files (*.pdf)"
                )
                
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    
                    # عرض رسالة نجاح مع خيار لفتح الملف
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ مذكرة التسليم بنجاح في:\n{save_path}")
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

# --- قسم التشغيل للاختبار ---
if __name__ == '__main__':
    import sys
    from PyQt6.QtWidgets import QApplication

    # --- استخدام الكلاسات الحقيقية ---
    # يفترض أن SalesManager و SessionManager يتم استيرادهما بشكل صحيح
    # وأن قاعدة البيانات مهيأة ويعمل الاتصال بها.
    # لا حاجة لتعريف Mock classes هنا.

    app = QApplication(sys.argv)
    try:
        # تأكد من أن SalesManager و SessionManager مهيأان بشكل صحيح
        # إذا كانا يعتمدان على تهيئة معينة عند بدء تشغيل التطبيق الرئيسي،
        # قد تحتاج إلى محاكاة هذا التهيئة هنا بشكل مبسط إذا لزم الأمر،
        # أو يفضل تشغيل هذا الجزء من خلال نقطة الدخول الرئيسية للتطبيق
        # التي تقوم بجميع التهيئة اللازمة.

        # على سبيل المثال، إذا كان DBManager يحتاج لمسار قاعدة بيانات:
        # from core.db_manager import DBManager
        # DBManager.initialize_db_path("path/to/your/database.db") # مثال

        widget = DeliveryNoteWidget()
        widget.show()
    except Exception as e:
        print(f"خطأ في تهيئة الواجهة الرئيسية لمذكرات التسليم: {e}")
        error_dialog = QMessageBox()
        error_dialog.setIcon(QMessageBox.Icon.Critical)
        error_dialog.setText(f"فشل في تشغيل واجهة مذكرات التسليم: {e}\n{traceback.format_exc()}")
        error_dialog.setWindowTitle("خطأ في التشغيل")
        error_dialog.exec()
        sys.exit(1)

    sys.exit(app.exec())