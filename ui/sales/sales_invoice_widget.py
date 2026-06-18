# accounting_system/ui/sales/sales_invoice_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QDateEdit,
    QDoubleSpinBox, QHeaderView, QTextEdit, QGroupBox, QApplication,
    QAbstractItemView, QScrollArea, QSizePolicy, QTabWidget,
    QDialog, QDialogButtonBox, QCompleter, QTextBrowser,QFileDialog
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal, QModelIndex,QUrl
from PyQt6.QtGui import QIcon, QFont, QTextDocument,QDesktopServices
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
import traceback
# --- استيراد الكلاسات الحقيقية من المشروع ---
from modules.sales.sales_manager import SalesManager
from core.session_manager import SessionManager
# --- نهاية استيراد الكلاسات الحقيقية ---
import os
from datetime import datetime
import sys
import shutil

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller. """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class SalesInvoiceHeaderWidget(QWidget):
    # This class is for read-only display in pop-up windows and does not require changes.
    def __init__(self, sales_manager, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        self.header_form_layout = QFormLayout()
        self.header_form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.header_form_layout.setFormAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        self.header_form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.header_form_layout.setHorizontalSpacing(15)
        self.header_form_layout.setVerticalSpacing(10)

        self.invoice_number_label = QLabel("...")
        self.invoice_status_label = QLabel("")
        inv_number_status_layout = QHBoxLayout()
        inv_number_status_layout.addWidget(QLabel("رقم الفاتورة:"))
        inv_number_status_layout.addWidget(self.invoice_number_label)
        inv_number_status_layout.addSpacing(20)
        inv_number_status_layout.addWidget(QLabel("الحالة:"))
        self.invoice_status_label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        inv_number_status_layout.addWidget(self.invoice_status_label)
        inv_number_status_layout.addStretch()
        self.header_form_layout.addRow(inv_number_status_layout)

        self.customer_label = QLabel("...")
        self.header_form_layout.addRow("العميل:", self.customer_label)
        self.sales_order_ref_label = QLabel("...")
        self.header_form_layout.addRow("أمر البيع المرجعي:", self.sales_order_ref_label)
        self.invoice_date_edit = QDateEdit()
        self.invoice_date_edit.setCalendarPopup(True)
        self.invoice_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.header_form_layout.addRow("تاريخ الفاتورة*:", self.invoice_date_edit)
        self.due_date_edit = QDateEdit()
        self.due_date_edit.setCalendarPopup(True)
        self.due_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.header_form_layout.addRow("تاريخ الاستحقاق:", self.due_date_edit)
        self.currency_label = QLabel("...")
        self.header_form_layout.addRow("العملة:", self.currency_label)
        self.notes_input = QTextEdit()
        self.notes_input.setFixedHeight(60)
        self.header_form_layout.addRow("ملاحظات الفاتورة:", self.notes_input)
        layout.addLayout(self.header_form_layout)

    def set_header_data(self, invoice_header_data, status_text="مسودة"):
        self.invoice_number_label.setText(invoice_header_data.get('invoice_number', "..."))
        self.invoice_status_label.setText(status_text)
        self.customer_label.setText(invoice_header_data.get('customer_name', "..."))
        self.sales_order_ref_label.setText(invoice_header_data.get('sales_order_number', "..."))
        inv_date_str = invoice_header_data.get('invoice_date')
        self.invoice_date_edit.setDate(QDate.fromString(inv_date_str, "yyyy-MM-dd") if inv_date_str else QDate.currentDate())
        due_date_str = invoice_header_data.get('due_date')
        self.due_date_edit.setDate(QDate.fromString(due_date_str, "yyyy-MM-dd") if due_date_str else QDate.currentDate().addDays(30))
        self.currency_label.setText(invoice_header_data.get('currency_code', "..."))
        self.notes_input.setPlainText(invoice_header_data.get('notes', ''))
        status = status_text.lower()
        if 'draft' in status or 'مسودة' in status : self.invoice_status_label.setStyleSheet("color: blue; font-weight: bold;")
        elif 'posted' in status or 'مرحّلة' in status : self.invoice_status_label.setStyleSheet("color: green; font-weight: bold;")
        elif 'cancelled' in status or 'ملغاة' in status : self.invoice_status_label.setStyleSheet("color: red; font-weight: bold;")
        else: self.invoice_status_label.setStyleSheet("font-weight: bold;")

    def get_header_data(self):
        return {'invoice_date': self.invoice_date_edit.date().toString("yyyy-MM-dd"),
                'due_date': self.due_date_edit.date().toString("yyyy-MM-dd"),
                'notes': self.notes_input.toPlainText().strip()}

    def set_editable(self, editable: bool):
        self.invoice_date_edit.setEnabled(editable)
        self.due_date_edit.setEnabled(editable)
        self.notes_input.setReadOnly(not editable)

class SalesInvoiceItemsWidget(QWidget):
    # This class is for read-only display in pop-up windows and does not require changes.
    items_changed = pyqtSignal()
    def __init__(self, sales_manager, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        items_layout = QVBoxLayout(self); items_layout.setContentsMargins(0,0,0,0)
        self.invoice_items_table = QTableWidget(); self.invoice_items_table.setColumnCount(8)
        self.invoice_items_table.setHorizontalHeaderLabels(["كود الصنف", "اسم الصنف", "الكمية للفوترة", "الوحدة", "سعر الوحدة", "خصم %", "ضريبة %", "الإجمالي"])
        self.invoice_items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.invoice_items_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.invoice_items_table.setAlternatingRowColors(True)
        header = self.invoice_items_table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for i in [0,2,3,4,5,6,7]: header.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self.invoice_items_table.verticalHeader().setDefaultSectionSize(25)
        self.invoice_items_table.setMinimumHeight(150); items_layout.addWidget(self.invoice_items_table)

 

    def set_items_data(self, items_data: list[dict]):
        # --- بداية التعديل: إزالة عمود الضريبة وتحديث الأعمدة ---
        self.invoice_items_table.setColumnCount(8)
        self.invoice_items_table.setHorizontalHeaderLabels(["كود الصنف", "اسم الصنف", "الكمية للفوترة", "المخزن", "الوحدة", "سعر الوحدة", "خصم %", "الإجمالي"])
        # --- نهاية التعديل ---

        self.invoice_items_table.setRowCount(0)
        if not items_data:
            self.items_changed.emit()
            return
            
        for item_data in items_data:
            r = self.invoice_items_table.rowCount()
            self.invoice_items_table.insertRow(r)
            
            # إعادة ترتيب الأعمدة بعد حذف الضريبة
            col = 0
            self.invoice_items_table.setItem(r, col, QTableWidgetItem(item_data.get('item_code', ''))); col += 1
            self.invoice_items_table.setItem(r, col, QTableWidgetItem(item_data.get('description', item_data.get('item_name', '')))); col += 1
            qty_disp = item_data.get('quantity', item_data.get('quantity_ordered', 0.0))
            self.invoice_items_table.setItem(r, col, QTableWidgetItem(str(qty_disp))); col += 1
            
            warehouse_name = item_data.get('warehouse_name', 'غير محدد')
            self.invoice_items_table.setItem(r, col, QTableWidgetItem(warehouse_name)); col += 1
            
            self.invoice_items_table.setItem(r, col, QTableWidgetItem(item_data.get('unit_name', ''))); col += 1
            self.invoice_items_table.setItem(r, col, QTableWidgetItem(f"{item_data.get('unit_price', 0.0):.2f}")); col += 1
            self.invoice_items_table.setItem(r, col, QTableWidgetItem(f"{item_data.get('discount_percentage', 0.0):.2f}")); col += 1
            
            # تم حذف عمود الضريبة من هنا
            
            line_total = item_data.get('total_line_amount')
            total_item = QTableWidgetItem(f"{float(line_total):.2f}")
            total_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.invoice_items_table.setItem(r, col, total_item)
            
            self.invoice_items_table.item(r, 0).setData(Qt.ItemDataRole.UserRole, item_data)
            
        self.items_changed.emit()
        self.invoice_items_table.resizeColumnsToContents()

class SalesInvoiceTotalsWidget(QWidget):
    # This class does not require changes.
    def __init__(self,parent=None): super().__init__(parent); self.init_ui()

    def init_ui(self):
        totals_layout=QFormLayout(self); totals_layout.setContentsMargins(10,10,10,10)
        totals_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight); totals_layout.setFormAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
        totals_layout.setHorizontalSpacing(15); totals_layout.setVerticalSpacing(10)
        self.subtotal_label=QLabel("0.00"); self.subtotal_label.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
        totals_layout.addRow("الإجمالي الفرعي:",self.subtotal_label)
        self.total_discount_label=QLabel("0.00"); self.total_discount_label.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
        totals_layout.addRow("إجمالي الخصم:",self.total_discount_label)
        
       
        
        self.grand_total_label=QLabel("0.00"); font=self.grand_total_label.font(); font.setBold(True); font.setPointSize(font.pointSize()+2)
        self.grand_total_label.setFont(font); self.grand_total_label.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
        self.grand_total_label.setStyleSheet("color: darkgreen; border-top: 1px solid gray; padding-top: 5px;")
        totals_layout.addRow("المجموع الكلي للفاتورة:",self.grand_total_label)


    def update_display_totals(self,subtotal:float,discount:float,tax:float,grand_total:float):
        # <<< تعديل: الدالة لا تزال تستقبل قيمة الضريبة (لتجنب الأخطاء) ولكن لا تعرضها >>>
        self.subtotal_label.setText(f"{subtotal:,.2f}"); self.total_discount_label.setText(f"{discount:,.2f}")
        # self.total_tax_label.setText(f"{tax:,.2f}"); # السطر المعطل
        self.grand_total_label.setText(f"{grand_total:,.2f}")

class ViewSalesOrderDialog(QDialog):
    # This class does not require changes.
    def __init__(self, so_id, sales_manager, parent=None):
        super().__init__(parent)
        self.so_id = so_id
        self.sales_manager = sales_manager
        self.setWindowTitle(f"عرض تفاصيل أمر البيع")
        self.setModal(True)
        self.setMinimumSize(800, 600)
        self._init_ui()
        self._load_so_details()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        self.details_area = QScrollArea(); self.details_area.setWidgetResizable(True)
        container = QWidget(); self.details_area.setWidget(container); details_layout = QVBoxLayout(container)
        self.so_header_group = QGroupBox("معلومات أمر البيع"); self.so_header_layout = QFormLayout(); self.so_header_group.setLayout(self.so_header_layout)
        details_layout.addWidget(self.so_header_group)
        self.lbl_so_number = QLabel("..."); self.lbl_customer_name = QLabel("..."); self.lbl_order_date = QLabel("...")
        self.lbl_expected_ship_date = QLabel("..."); self.lbl_shipping_street = QLabel("..."); self.lbl_shipping_city = QLabel("...")
        self.lbl_shipping_country = QLabel("..."); self.lbl_currency = QLabel("..."); self.lbl_total_amount = QLabel("...")
        self.lbl_status = QLabel("..."); self.txt_notes = QTextEdit(); self.txt_notes.setReadOnly(True); self.txt_notes.setMaximumHeight(80)
        self.so_header_layout.addRow("رقم أمر البيع:", self.lbl_so_number); self.so_header_layout.addRow("العميل:", self.lbl_customer_name)
        self.so_header_layout.addRow("تاريخ الأمر:", self.lbl_order_date); self.so_header_layout.addRow("تاريخ الشحن المتوقع:", self.lbl_expected_ship_date)
        self.so_header_layout.addRow("عنوان الشحن (شارع):", self.lbl_shipping_street); self.so_header_layout.addRow("عنوان الشحن (مدينة):", self.lbl_shipping_city)
        self.so_header_layout.addRow("عنوان الشحن (دولة):", self.lbl_shipping_country); self.so_header_layout.addRow("العملة:", self.lbl_currency)
        self.so_header_layout.addRow("الإجمالي:", self.lbl_total_amount); self.so_header_layout.addRow("الحالة:", self.lbl_status)
        self.so_header_layout.addRow("ملاحظات:", self.txt_notes)
        self.so_items_group = QGroupBox("بنود أمر البيع"); so_items_group_layout = QVBoxLayout(self.so_items_group)
        self.items_table = QTableWidget(); self.items_table.setColumnCount(8)
        self.items_table.setHorizontalHeaderLabels(["كود الصنف", "اسم الصنف/الوصف", "الكمية المطلوبة", "الوحدة", "سعر الوحدة", "خصم %", "ضريبة %", "الإجمالي"])
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.items_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        so_items_group_layout.addWidget(self.items_table); details_layout.addWidget(self.so_items_group)
        layout.addWidget(self.details_area)
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close); self.button_box.button(QDialogButtonBox.StandardButton.Close).setText("إغلاق")
        self.button_box.rejected.connect(self.reject); layout.addWidget(self.button_box)
        self.setLayout(layout)

    def _load_so_details(self):
        try:
            header, items = self.sales_manager.get_sales_order_details(self.so_id)
            if not header: QMessageBox.warning(self, "خطأ", "لم يتم العثور على تفاصيل أمر البيع."); self.reject(); return
            self.setWindowTitle(f"عرض تفاصيل أمر البيع: {header.get('order_number', '')}")
            self.lbl_so_number.setText(str(header.get('order_number', 'N/A'))); self.lbl_customer_name.setText(str(header.get('customer_name', 'N/A')))
            self.lbl_order_date.setText(str(header.get('order_date', 'N/A'))); self.lbl_expected_ship_date.setText(str(header.get('expected_ship_date', 'N/A') or 'غير محدد'))
            self.lbl_shipping_street.setText(str(header.get('shipping_address_street', 'N/A') or 'غير محدد')); self.lbl_shipping_city.setText(str(header.get('shipping_address_city', 'N/A') or 'غير محدد'))
            self.lbl_shipping_country.setText(str(header.get('shipping_address_country', 'N/A') or 'غير محدد')); self.lbl_currency.setText(str(header.get('currency_code', 'N/A')))
            self.lbl_total_amount.setText(f"{header.get('total_amount', 0.0):,.2f}"); self.lbl_status.setText(str(header.get('status', 'N/A')))
            self.txt_notes.setPlainText(str(header.get('notes', '')))
            self.items_table.setRowCount(0)
            if items:
                for item_data in items:
                    r = self.items_table.rowCount(); self.items_table.insertRow(r)
                    self.items_table.setItem(r,0,QTableWidgetItem(item_data.get('item_code',''))); self.items_table.setItem(r,1,QTableWidgetItem(item_data.get('description',item_data.get('item_name',''))))
                    self.items_table.setItem(r,2,QTableWidgetItem(str(item_data.get('quantity_ordered',0)))); self.items_table.setItem(r,3,QTableWidgetItem(item_data.get('unit_name','')))
                    self.items_table.setItem(r,4,QTableWidgetItem(f"{item_data.get('unit_price',0.0):,.2f}")); self.items_table.setItem(r,5,QTableWidgetItem(f"{item_data.get('discount_percentage',0.0):.2f}%"))
                    self.items_table.setItem(r,6,QTableWidgetItem(f"{item_data.get('tax_rate',0.0):.2f}%")); self.items_table.setItem(r,7,QTableWidgetItem(f"{item_data.get('total_line_amount',0.0):,.2f}"))
        except Exception as e: QMessageBox.critical(self, "خطأ تحميل التفاصيل", f"فشل تحميل تفاصيل أمر البيع: {e}\n{traceback.format_exc()}"); self.reject()

class CreateInvoiceFromSODialog(QDialog):
    invoice_created_signal = pyqtSignal(int)

    def __init__(self, so_ids: list, sales_manager, user_id, parent=None):
        super().__init__(parent)
        self.so_ids = so_ids
        self.sales_manager = sales_manager
        self.user_id = user_id
        self.consolidated_header_data = None
        self.consolidated_items_data = []
        self.setWindowTitle("إنشاء فاتورة مبيعات مجمعة"); self.setModal(True); self.setMinimumSize(800, 600)
        self._init_ui_with_scroll()
        if not self._load_data_for_consolidated_invoice():
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(0, self.reject)

    def _init_ui_with_scroll(self):
        # ... (نفس تصميم الواجهة بدون تغيير) ...
        main_dialog_layout = QVBoxLayout(self); scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True); main_dialog_layout.addWidget(scroll_area)
        scroll_content_widget = QWidget(); scroll_area.setWidget(scroll_content_widget); form_container_layout = QVBoxLayout(scroll_content_widget)
        self.header_widget=SalesInvoiceHeaderWidget(self.sales_manager); form_container_layout.addWidget(self.header_widget)
        items_group=QGroupBox("بنود الفاتورة المجمعة"); items_layout=QVBoxLayout(items_group)
        self.items_widget=SalesInvoiceItemsWidget(self.sales_manager); items_layout.addWidget(self.items_widget); form_container_layout.addWidget(items_group)
        self.totals_widget=SalesInvoiceTotalsWidget(); totals_group=QGroupBox("الإجماليات"); tl=QVBoxLayout(totals_group); tl.addWidget(self.totals_widget); form_container_layout.addWidget(totals_group,0, Qt.AlignmentFlag.AlignRight)
        form_container_layout.addStretch(1)
        self.button_box=QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Save).setText("إنشاء وحفظ الفاتورة"); self.button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        self.button_box.accepted.connect(self._save_invoice_from_so); self.button_box.rejected.connect(self.reject); main_dialog_layout.addWidget(self.button_box)

    def _load_data_for_consolidated_invoice(self):
        try:
            # استخدام دالة جديدة من المانجر (سنقوم بإنشائها في الخطوة التالية)
            header, items = self.sales_manager.get_data_for_consolidated_invoice(self.so_ids)
            if not header or not items:
                QMessageBox.warning(self, "خطأ", "فشل تجميع البيانات من أوامر البيع المحددة. تأكد من تطابق العميل والعملة وأنه توجد بنود قابلة للفوترة.")
                return False

            self.consolidated_header_data = header
            self.consolidated_items_data = items

            new_invoice_number = self.sales_manager.generate_invoice_number()
            order_numbers_ref = ", ".join(header['source_order_numbers'])
            self.setWindowTitle(f"فاتورة مجمعة من الأوامر: {order_numbers_ref}")
            
            inv_header_display_data = {
                'invoice_number': new_invoice_number,
                'customer_name': header.get('customer_name', 'N/A'),
                'sales_order_number': order_numbers_ref, # عرض كل أرقام الأوامر
                'invoice_date': QDate.currentDate().toString("yyyy-MM-dd"),
                'due_date': QDate.currentDate().addDays(30).toString("yyyy-MM-dd"),
                'currency_code': header.get('currency_code', 'N/A'),
                'notes': f"فاتورة مجمعة من أوامر البيع: {order_numbers_ref}"
            }
            self.header_widget.set_header_data(inv_header_display_data, status_text="مسودة (جديدة)")
            self.items_widget.set_items_data(self.consolidated_items_data)
            self._calculate_and_display_totals()
            return True
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل البيانات", f"فشل تجميع بيانات الفاتورة: {e}\n{traceback.format_exc()}")
            return False

    def _calculate_and_display_totals(self):
        subtotal=sum(float(i['quantity_ordered']) * float(i['unit_price']) for i in self.consolidated_items_data)
        discount=sum(float(i['discount_amount']) for i in self.consolidated_items_data)
        # <<< تعديل: تم تعيين الضريبة إلى صفر حيث أنها غير مستخدمة >>>
        tax = 0.0 # sum(float(i['tax_amount']) for i in self.consolidated_items_data)
        grand_total=sum(float(i['total_line_amount']) for i in self.consolidated_items_data)
        self.totals_widget.update_display_totals(subtotal, discount, tax, grand_total)

    def _save_invoice_from_so(self):
        header_form_data = self.header_widget.get_header_data()
        try:
            # استخدام دالة جديدة من المانجر
            inv_id, message = self.sales_manager.create_invoice_from_multiple_so(
                so_ids=self.so_ids,
                invoice_date_str=header_form_data['invoice_date'],
                due_date_str=header_form_data['due_date'],
                notes=header_form_data['notes'],
                user_id=self.user_id
            )
            if inv_id:
                QMessageBox.information(self, "نجاح", message)
                self.invoice_created_signal.emit(inv_id)
                self.accept()
            else:
                QMessageBox.critical(self, "فشل الحفظ", message)
        except Exception as e:
            QMessageBox.critical(self, "خطأ جسيم", f"حدث خطأ أثناء إنشاء الفاتورة: {e}\n{traceback.format_exc()}")

class SelectItemDialog(QDialog):
    # This class is updated to support multi-selection.
    items_selected_signal = pyqtSignal(list)
    def __init__(self, sales_manager, parent=None):
        super().__init__(parent); self.sales_manager=sales_manager; self.available_items_details_list=[]
        self.setWindowTitle("اختيار الأصناف"); self.setModal(True); self.setMinimumSize(700,500); self._init_ui(); self._load_items()

    def _init_ui(self):
        layout=QVBoxLayout(self); search_layout=QHBoxLayout(); self.search_input=QLineEdit(); self.search_input.setPlaceholderText("ابحث بالكود أو اسم الصنف...")
        self.search_input.textChanged.connect(self._filter_items_table); search_layout.addWidget(QLabel("بحث:")); search_layout.addWidget(self.search_input); layout.addLayout(search_layout)
        
        self.items_table=QTableWidget(); self.items_table.setColumnCount(5); self.items_table.setHorizontalHeaderLabels(["ID","كود الصنف","اسم الصنف","السعر","الوحدة"])
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.items_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.items_table.setColumnHidden(0,True); self.items_table.doubleClicked.connect(self._accept_selection); layout.addWidget(self.items_table)
        
        self.button_box=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("إضافة المحدد"); self.button_box.accepted.connect(self._accept_selection); self.button_box.rejected.connect(self.reject); layout.addWidget(self.button_box)
    
    def _load_items(self):
        try:
            self.available_items_details_list=self.sales_manager.get_active_items_for_so()
            if not self.available_items_details_list: QMessageBox.information(self,"لا أصناف","لم يتم العثور على أصناف متاحة."); return
            self._populate_items_table(self.available_items_details_list)
        except Exception as e: QMessageBox.critical(self,"خطأ تحميل الأصناف",f"{e}")
    
    def _populate_items_table(self,items_to_display):
        self.items_table.setRowCount(0)
        for item_data in items_to_display:
            r=self.items_table.rowCount(); self.items_table.insertRow(r)
            self.items_table.setItem(r,0,QTableWidgetItem(str(item_data.get('id')))); self.items_table.setItem(r,1,QTableWidgetItem(item_data.get('item_code')))
            self.items_table.setItem(r,2,QTableWidgetItem(item_data.get('name_ar'))); self.items_table.setItem(r,3,QTableWidgetItem(f"{item_data.get('default_sale_price',0.0):.2f}"))
            self.items_table.setItem(r,4,QTableWidgetItem(item_data.get('unit_name','')))
            self.items_table.item(r, 0).setData(Qt.ItemDataRole.UserRole, item_data)
        self.items_table.resizeColumnsToContents()
    
    def _filter_items_table(self):
        f=self.search_input.text().lower().strip()
        if not f: self._populate_items_table(self.available_items_details_list); return
        filtered=[i for i in self.available_items_details_list if f in i.get('name_ar','').lower() or f in i.get('item_code','').lower()]
        self._populate_items_table(filtered)

    def _accept_selection(self):
        selected_rows=self.items_table.selectionModel().selectedRows()
        if not selected_rows: QMessageBox.warning(self,"تنبيه","الرجاء تحديد صنف واحد على الأقل."); return
        
        selected_items_list = [self.items_table.item(row_index.row(), 0).data(Qt.ItemDataRole.UserRole) for row_index in selected_rows if self.items_table.item(row_index.row(), 0)]
        
        if selected_items_list:
            self.items_selected_signal.emit(selected_items_list)
            self.accept()
        else:
            QMessageBox.warning(self,"خطأ","لم يتم العثور على تفاصيل الأصناف المحددة.")

class DirectInvoiceHeaderWidget(QWidget):
    payee_type_changed = pyqtSignal(str)

    def __init__(self, sales_manager, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        layout = QFormLayout(self)
        layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        layout.setContentsMargins(5, 5, 5, 5)

        self.payee_type_combo = QComboBox()
        self.payee_type_combo.addItems(["عميل", "مورد", "أخرى (نقدي/حساب)"])
        layout.addRow("نوع المستفيد*:", self.payee_type_combo)

        self.payee_combo = QComboBox()
        self.payee_combo.setEditable(True)
        self.payee_combo.setPlaceholderText("اختر المستفيد...")
        self.payee_completer = QCompleter()
        self.payee_combo.setCompleter(self.payee_completer)
        layout.addRow("المستفيد*:", self.payee_combo)
        
        self.invoice_date_edit = QDateEdit(QDate.currentDate(), calendarPopup=True, displayFormat="yyyy-MM-dd")
        layout.addRow("تاريخ الفاتورة*:", self.invoice_date_edit)
        self.due_date_edit = QDateEdit(QDate.currentDate().addDays(30), calendarPopup=True, displayFormat="yyyy-MM-dd")
        layout.addRow("تاريخ الاستحقاق:", self.due_date_edit)
        self.currency_combo = QComboBox()
        self.currency_combo.setPlaceholderText("اختر عملة")
        layout.addRow("العملة*:", self.currency_combo)
        self.notes_input = QTextEdit()
        self.notes_input.setFixedHeight(60)
        layout.addRow("ملاحظات:", self.notes_input)

    def _connect_signals(self):
        self.payee_type_combo.currentTextChanged.connect(self.payee_type_changed.emit)
        self.payee_type_combo.currentTextChanged.connect(self._on_payee_type_changed)

    def _on_payee_type_changed(self, payee_type_text):
        self.payee_combo.clear()
        payee_type_map = {
            "عميل": "customer",
            "مورد": "vendor",
            "أخرى (نقدي/حساب)": "account"
        }
        payee_type = payee_type_map.get(payee_type_text)

        data_list = []
        if payee_type == 'customer':
            data_list = self.sales_manager.get_active_customers_for_selection()
        elif payee_type == 'vendor':
            data_list = self.sales_manager.get_active_vendors_for_selection()
        elif payee_type == 'account':
            data_list = self.sales_manager.get_payable_accounts_for_direct_invoice()
        
        self.payee_combo.addItem("", None)
        for item in data_list:
            self.payee_combo.addItem(item['name'], item['id'])
            
        self.payee_completer.setModel(self.payee_combo.model())
        self.payee_completer.setCompletionColumn(0)

    def _load_dependencies(self):
        try:
            currencies = self.sales_manager.get_currencies_for_selection()
            self.currency_combo.addItem("", None)
            for c in currencies: self.currency_combo.addItem(c['name'], c['id'])
            # Initial load for the default payee type (Customer)
            self._on_payee_type_changed(self.payee_type_combo.currentText())
        except Exception as e:
            print(f"Error loading dependencies for direct invoice header: {e}")
            
    def get_data(self):
        payee_type_text = self.payee_type_combo.currentText()
        payee_type_map = {"عميل": "customer", "مورد": "vendor", "أخرى (نقدي/حساب)": "account"}
        payee_type = payee_type_map.get(payee_type_text)

        payee_id = self.payee_combo.currentData()
        cur_id = self.currency_combo.currentData()
        if not payee_id:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء اختيار المستفيد."); return None
        if not cur_id:
            QMessageBox.warning(self, "بيانات ناقصة", "الرجاء اختيار العملة."); return None
            
        return {
            'payee_type': payee_type,
            'payee_id': payee_id,
            'invoice_date': self.invoice_date_edit.date().toString("yyyy-MM-dd"),
            'due_date': self.due_date_edit.date().toString("yyyy-MM-dd"),
            'currency_id': cur_id,
            'notes': self.notes_input.toPlainText().strip(),
            'status': 'Draft'
        }
    
    def clear_form(self):
        """
        (دالة مكتملة)
        مسح جميع الحقول وإعادتها للحالة الافتراضية.
        """
        self.payee_type_combo.setCurrentIndex(0)
        # استدعاء الدالة لملء قائمة المستفيدين الافتراضية (العملاء)
        self._on_payee_type_changed(self.payee_type_combo.currentText())
        self.payee_combo.setCurrentIndex(0)
        
        self.invoice_date_edit.setDate(QDate.currentDate())
        self.due_date_edit.setDate(QDate.currentDate().addDays(30))
        self.currency_combo.setCurrentIndex(0)
        self.notes_input.clear()

    def set_editable(self, editable: bool):
        """
        (دالة مكتملة)
        تمكين أو تعطيل حقول الإدخال في ودجت الرأس.
        """
        self.payee_type_combo.setEnabled(editable)
        self.payee_combo.setEnabled(editable)
        self.invoice_date_edit.setEnabled(editable)
        self.due_date_edit.setEnabled(editable)
        self.currency_combo.setEnabled(editable)
        self.notes_input.setReadOnly(not editable)


class EditableDirectInvoiceItemsWidget(QWidget):
    items_changed_signal = pyqtSignal()
    # <<< تعديل: تم إعادة تعريف ثوابت الأعمدة بشكل صحيح ونهائي >>>
    COL_SEQ = 0; COL_CODE = 1; COL_NAME_DESC = 2; COL_QTY = 3; COL_UOM = 4; 
    COL_WAREHOUSE = 5; COL_PRICE = 6; COL_DISC_PERC = 7; 
    COL_LINE_TOTAL = 8; COL_DELETE_BTN = 9; COL_ITEM_ID_HIDDEN = 10

    def __init__(self, sales_manager, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.item_details_cache = {}
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        btns_layout = QHBoxLayout()
        self.add_btn = QPushButton(QIcon.fromTheme("list-add"), "إضافة بنود...")
        btns_layout.addWidget(self.add_btn)
        btns_layout.addStretch()
        layout.addLayout(btns_layout)

        self.items_table = QTableWidget()
        # <<< تعديل: تم تثبيت عدد الأعمدة على 11 وحذف "ضريبة %" نهائياً >>>
        self.items_table.setColumnCount(11)
        self.items_table.setHorizontalHeaderLabels(["م", "الكود", "الصنف/الوصف", "الكمية*", "الوحدة", "المخزن*", "السعر*", "خصم %", "الإجمالي", "حذف", "ID"])
        
        self.items_table.setColumnHidden(self.COL_ITEM_ID_HIDDEN, True)
        self.items_table.horizontalHeader().setSectionResizeMode(self.COL_NAME_DESC, QHeaderView.ResizeMode.Stretch)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        layout.addWidget(self.items_table)
        
        self.add_btn.clicked.connect(self._open_select_item_dialog)

    def _open_select_item_dialog(self):
        dialog = SelectItemDialog(self.sales_manager, self)
        dialog.items_selected_signal.connect(self._add_items_to_table)
        dialog.exec()

    def _add_items_to_table(self, selected_items: list):
        for item_data in selected_items:
            if not any(self.items_table.item(r, self.COL_ITEM_ID_HIDDEN).text() == str(item_data.get('id')) for r in range(self.items_table.rowCount())):
                self._add_item_row(item_data)
        
        # <<< تصحيح: إرسال الإشارة بعد الإضافة لتحديث الإجماليات الكلية >>>
        self.items_changed_signal.emit()

    def _add_item_row(self, item_data, saved_item_data=None):
        r = self.items_table.rowCount()
        self.items_table.insertRow(r)
        self.item_details_cache[item_data.get('id')] = item_data

        # الأعمدة الثابتة
        self.items_table.setItem(r, self.COL_SEQ, QTableWidgetItem(str(r + 1)))
        self.items_table.setItem(r, self.COL_CODE, QTableWidgetItem(item_data.get('item_code', '')))
        self.items_table.setItem(r, self.COL_ITEM_ID_HIDDEN, QTableWidgetItem(str(item_data.get('id'))))
        
        desc_text = saved_item_data.get('description') if saved_item_data else item_data.get('name_ar', '')
        self.items_table.setItem(r, self.COL_NAME_DESC, QTableWidgetItem(desc_text))

        # ودجت الكمية
        qty_spin = QDoubleSpinBox(); qty_spin.setRange(0.01, 999999.99); qty_spin.setDecimals(2)
        # استخدام quantity_in_selected_unit إذا وجد، وإلا quantity
        saved_qty = float(saved_item_data.get('quantity_in_selected_unit', saved_item_data.get('quantity', 1.0))) if saved_item_data else 1.0
        qty_spin.setValue(saved_qty)
        self.items_table.setCellWidget(r, self.COL_QTY, qty_spin)
        
        # --- ودجت الوحدة (ComboBox) - إضافة جديدة ---
        uom_combo = QComboBox()
        uom_options = self.sales_manager.get_uoms_for_item(item_data.get('id'))
        for uom in uom_options:
            uom_combo.addItem(uom['uom_name'], uom) # تخزين كامل بيانات الوحدة في الـ Data
        
        # تحديد الوحدة المحفوظة
        if saved_item_data and saved_item_data.get('unit_of_measure_id'):
            saved_uom_id = saved_item_data['unit_of_measure_id']
            for i in range(uom_combo.count()):
                if uom_combo.itemData(i).get('uom_id') == saved_uom_id:
                    uom_combo.setCurrentIndex(i); break
        
        self.items_table.setCellWidget(r, self.COL_UOM, uom_combo)
        # -----------------------------------------------

        # ودجت المخزن
        warehouse_combo = QComboBox()
        warehouse_combo.addItem("-- اختر المخزن --", None)
        item_type = item_data.get('item_type')
        if item_type == 'Stockable':
             warehouses = self.sales_manager.get_item_stock_across_warehouses(item_data.get('id'))
             if warehouses:
                 for wh in warehouses: warehouse_combo.addItem(f"{wh.get('warehouse_name')} (الرصيد: {wh.get('current_quantity')})", wh.get('warehouse_id'))
                 if len(warehouses) == 1: warehouse_combo.setCurrentIndex(1)
             else: warehouse_combo.addItem("لا يوجد رصيد بأي مخزن", None); warehouse_combo.setEnabled(False)
        else:
            warehouses = self.sales_manager.get_active_warehouses_for_selection()
            for wh in warehouses: warehouse_combo.addItem(wh.get('name'), wh.get('id'))

        if saved_item_data and 'warehouse_id' in saved_item_data:
             idx = warehouse_combo.findData(saved_item_data['warehouse_id'])
             if idx != -1: warehouse_combo.setCurrentIndex(idx)
        self.items_table.setCellWidget(r, self.COL_WAREHOUSE, warehouse_combo)

        # ودجت السعر
        price_spin = QDoubleSpinBox(); price_spin.setDecimals(2); price_spin.setRange(0.00, 99999999.99);
        # استخدام price_in_selected_unit إذا وجد
        saved_price = float(saved_item_data.get('price_in_selected_unit', saved_item_data.get('unit_price', item_data.get('default_sale_price', 0.0)))) if saved_item_data else item_data.get('default_sale_price', 0.0)
        price_spin.setValue(saved_price)
        self.items_table.setCellWidget(r, self.COL_PRICE, price_spin)
        
        # ودجت الخصم
        disc_spin = QDoubleSpinBox(); disc_spin.setRange(0.0, 100.0); disc_spin.setDecimals(2)
        disc_spin.setValue(float(saved_item_data.get('discount_percentage', 0.0)) if saved_item_data else 0.0)
        self.items_table.setCellWidget(r, self.COL_DISC_PERC, disc_spin)
        
        # حقل الإجمالي المحسوب
        total_item = QTableWidgetItem("0.00"); total_item.setFlags(total_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.items_table.setItem(r, self.COL_LINE_TOTAL, total_item)
        
        # زر الحذف
        delete_btn = QPushButton(QIcon.fromTheme("edit-delete"), ""); delete_btn.setToolTip("حذف البند")
        delete_btn.clicked.connect(lambda ch, row=r: self._remove_selected_item(row))
        self.items_table.setCellWidget(r, self.COL_DELETE_BTN, delete_btn)
        
        # ربط الإشارات
        for widget in [qty_spin, price_spin, disc_spin]:
            widget.valueChanged.connect(lambda v, row=r: self._calculate_row_and_totals(row))
        
        # ربط إشارة تغيير الوحدة لتحديث السعر
        uom_combo.currentIndexChanged.connect(lambda i, row=r: self._on_uom_changed(row))

        self._calculate_row_and_totals(r)
        self.items_table.resizeColumnsToContents()

    def _on_uom_changed(self, row):
        """(دالة جديدة) تحديث السعر عند تغيير الوحدة."""
        uom_combo = self.items_table.cellWidget(row, self.COL_UOM)
        price_spin = self.items_table.cellWidget(row, self.COL_PRICE)
        if not uom_combo or not price_spin: return
        
        selected_uom_data = uom_combo.currentData() # هذا يحتوي على dict كامل مع sale_price
        
        if selected_uom_data and 'sale_price' in selected_uom_data and selected_uom_data['sale_price'] is not None:
            price_spin.setValue(float(selected_uom_data['sale_price']))
        else:
            # العودة للسعر الافتراضي للصنف إذا لم يكن للوحدة سعر خاص
            item_id_str = self.items_table.item(row, self.COL_ITEM_ID_HIDDEN).text()
            item_data = self.item_details_cache.get(int(item_id_str))
            if item_data:
                price_spin.setValue(float(item_data.get('default_sale_price', 0.0)))
        
        # إعادة الحساب ستتم تلقائياً لأن setValue يطلق إشارة valueChanged

    def _calculate_row_and_totals(self, row):
        if row < 0 or row >= self.items_table.rowCount(): return
        try:
            qty_w = self.items_table.cellWidget(row, self.COL_QTY)
            price_w = self.items_table.cellWidget(row, self.COL_PRICE)
            disc_w = self.items_table.cellWidget(row, self.COL_DISC_PERC)
            if not all([qty_w, price_w, disc_w]): return
            
            q = qty_w.value(); p = price_w.value(); d_p = disc_w.value()
            sub = q * p; d_a = round(sub * (d_p / 100.0), 2); line_total = round(sub - d_a, 2)
            
            self.items_table.item(row, self.COL_LINE_TOTAL).setText(f"{line_total:,.2f}")
            self.items_changed_signal.emit()
        except Exception:
            pass

    def _remove_selected_item(self, row_to_remove):
        self.items_table.removeRow(row_to_remove)
        for r in range(self.items_table.rowCount()): self.items_table.item(r, self.COL_SEQ).setText(str(r + 1))
        self.items_changed_signal.emit()

    def get_items_data(self):
        items = []
        for r in range(self.items_table.rowCount()):
            item_id_cell = self.items_table.item(r, self.COL_ITEM_ID_HIDDEN)
            if not item_id_cell: continue
            
            item_id_str = item_id_cell.text()
            cached_details = self.item_details_cache.get(int(item_id_str), {})

            desc_item = self.items_table.item(r, self.COL_NAME_DESC)
            qty_w = self.items_table.cellWidget(r, self.COL_QTY)
            warehouse_w = self.items_table.cellWidget(r, self.COL_WAREHOUSE)
            price_w = self.items_table.cellWidget(r, self.COL_PRICE)
            disc_w = self.items_table.cellWidget(r, self.COL_DISC_PERC)
            uom_w = self.items_table.cellWidget(r, self.COL_UOM) # الوحدة
            
            if not all([desc_item, qty_w, warehouse_w, price_w, disc_w, uom_w]): continue

            warehouse_id = warehouse_w.currentData()
            uom_data = uom_w.currentData() # dict
            
            desc = desc_item.text().strip()
            q = qty_w.value(); p = price_w.value(); d_p = disc_w.value()
            sub = q * p; d_a = round(sub * (d_p / 100.0), 2)
            line_total = float(self.items_table.item(r, self.COL_LINE_TOTAL).text().replace(',', ''))
            
            items.append({
                'item_id': int(item_id_str), 'description': desc, 
                'quantity': q, # الكمية بالوحدة المختارة
                'unit_of_measure_id': uom_data.get('uom_id') if uom_data else cached_details.get('base_unit_of_measure_id'),
                'unit_price': p, 'discount_percentage': d_p, 'discount_amount': d_a,
                'total_line_amount': line_total, 'warehouse_id': warehouse_id,
                'item_type': cached_details.get('item_type', 'Service')
            })
        return items

    def clear_items(self):
        self.items_table.setRowCount(0)
        self.item_details_cache.clear()
        self.items_changed_signal.emit()

    def set_editable(self, editable):
        self.add_btn.setEnabled(editable)
        for r in range(self.items_table.rowCount()):
            for col_idx in [self.COL_QTY, self.COL_PRICE, self.COL_DISC_PERC, self.COL_WAREHOUSE, self.COL_DELETE_BTN]:
                widget = self.items_table.cellWidget(r, col_idx)
                if widget: widget.setEnabled(editable)
            
            desc_item = self.items_table.item(r, self.COL_NAME_DESC)
            if desc_item:
                flags = desc_item.flags()
                if editable:
                    desc_item.setFlags(flags | Qt.ItemFlag.ItemIsEditable)
                else:
                    desc_item.setFlags(flags & ~Qt.ItemFlag.ItemIsEditable)

class CreateDirectInvoiceDialog(QDialog):
    # This class is updated with corrected validation logic.
    invoice_created_signal=pyqtSignal(int)
    def __init__(self,sales_manager,user_id,parent=None):
        super().__init__(parent); self.sales_manager=sales_manager; self.user_id=user_id
        self.setWindowTitle("إنشاء فاتورة مبيعات يدوية"); self.setModal(True); self.setMinimumSize(900,700); self._init_ui_with_scroll()

    def _init_ui_with_scroll(self):
        main_dialog_layout=QVBoxLayout(self); scroll_area=QScrollArea(); scroll_area.setWidgetResizable(True); main_dialog_layout.addWidget(scroll_area)
        scroll_content_widget=QWidget(); scroll_area.setWidget(scroll_content_widget); form_container_layout=QVBoxLayout(scroll_content_widget)
        
        header_group=QGroupBox("معلومات الفاتورة الأساسية"); header_l=QVBoxLayout(header_group)
        self.header_widget=DirectInvoiceHeaderWidget(self.sales_manager); header_l.addWidget(self.header_widget)
        form_container_layout.addWidget(header_group)
        
        items_group=QGroupBox("بنود الفاتورة"); items_l=QVBoxLayout(items_group)
        self.items_widget=EditableDirectInvoiceItemsWidget(self.sales_manager)
        items_l.addWidget(self.items_widget); form_container_layout.addWidget(items_group)
        
        # --- بداية إضافة قسم الخصم الإجمالي ---
        summary_layout = QHBoxLayout()
        
        discount_group = QGroupBox("الخصم الإجمالي للفاتورة")
        discount_form = QFormLayout(discount_group)
        self.overall_discount_perc_spin = QDoubleSpinBox()
        self.overall_discount_perc_spin.setRange(0.0, 100.0)
        self.overall_discount_perc_spin.setSuffix(" %")
        discount_form.addRow("نسبة الخصم:", self.overall_discount_perc_spin)
        self.overall_discount_amt_spin = QDoubleSpinBox()
        self.overall_discount_amt_spin.setRange(0.0, 999999999.0)
        discount_form.addRow("مبلغ الخصم:", self.overall_discount_amt_spin)
        summary_layout.addWidget(discount_group, 1)
        # --- نهاية إضافة قسم الخصم الإجمالي ---

        totals_group=QGroupBox("الإجماليات"); totals_l=QVBoxLayout(totals_group)
        self.totals_widget=SalesInvoiceTotalsWidget(); totals_l.addWidget(self.totals_widget)
        summary_layout.addWidget(totals_group, 1) # إضافة الإجماليات بجانب الخصم
        form_container_layout.addLayout(summary_layout)
        
        form_container_layout.addStretch(1);
        self.button_box=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ الفاتورة اليدوية")
        self.button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        
        # --- ربط الإشارات الجديدة ---
        self.button_box.accepted.connect(self._save_direct_invoice)
        self.button_box.rejected.connect(self.reject)
        self.items_widget.items_changed_signal.connect(self._calculate_and_display_totals)
        self.overall_discount_perc_spin.valueChanged.connect(self._update_discount_amount)
        self.overall_discount_amt_spin.valueChanged.connect(self._update_discount_percentage)
        
        main_dialog_layout.addWidget(self.button_box)
        self.setLayout(main_dialog_layout)
        
        # تحميل البيانات بعد إنشاء كل شيء
        self.header_widget._load_dependencies()

    def _calculate_and_display_totals(self):
        items_data = self.items_widget.get_items_data()
        subtotal = sum(i['quantity'] * i['unit_price'] for i in items_data)
        items_discount = sum(i['discount_amount'] for i in items_data)
        
        # --- منطق الخصم الإجمالي الجديد ---
        overall_discount = self.overall_discount_amt_spin.value()
        grand_total = subtotal - items_discount - overall_discount
        
        # تمرير صفر للضريبة
        self.totals_widget.update_display_totals(subtotal, items_discount + overall_discount, 0.0, grand_total)

    def _update_discount_amount(self):
        """(دالة جديدة) تحديث مبلغ الخصم عند تغيير النسبة."""
        if not self.overall_discount_perc_spin.signalsBlocked():
            items_data = self.items_widget.get_items_data()
            subtotal = sum(i['quantity'] * i['unit_price'] for i in items_data)
            items_discount = sum(i['discount_amount'] for i in items_data)
            base_for_discount = subtotal - items_discount
            
            perc = self.overall_discount_perc_spin.value()
            amount = base_for_discount * (perc / 100.0)
            
            self.overall_discount_amt_spin.blockSignals(True)
            self.overall_discount_amt_spin.setValue(amount)
            self.overall_discount_amt_spin.blockSignals(False)
            self._calculate_and_display_totals()

    def _update_discount_percentage(self):
        """(دالة جديدة) تحديث نسبة الخصم عند تغيير المبلغ."""
        if not self.overall_discount_amt_spin.signalsBlocked():
            items_data = self.items_widget.get_items_data()
            subtotal = sum(i['quantity'] * i['unit_price'] for i in items_data)
            items_discount = sum(i['discount_amount'] for i in items_data)
            base_for_discount = subtotal - items_discount
            
            if base_for_discount == 0: return

            amount = self.overall_discount_amt_spin.value()
            perc = (amount / base_for_discount) * 100.0
            
            self.overall_discount_perc_spin.blockSignals(True)
            self.overall_discount_perc_spin.setValue(perc)
            self.overall_discount_perc_spin.blockSignals(False)
            self._calculate_and_display_totals()


    def _save_direct_invoice(self):
        h_data = self.header_widget.get_data()
        if not h_data: return
        i_data = self.items_widget.get_items_data()
        
        if not i_data:
            QMessageBox.warning(self, "بيانات ناقصة", "يجب إضافة بند واحد على الأقل للفاتورة."); return
            
        # إضافة الخصم الإجمالي لبيانات الرأس
        h_data['overall_discount_amount'] = self.overall_discount_amt_spin.value()

            
        for idx, item in enumerate(i_data):
            if item.get('item_type') == 'Stockable' and not item.get('warehouse_id'):
                QMessageBox.warning(self, "بيانات ناقصة", f"الرجاء تحديد مخزن للبند المخزني في السطر {idx + 1}."); return
            if item.get('quantity') <= 0:
                QMessageBox.warning(self, "بيانات غير صالحة", f"الكمية في السطر {idx + 1} يجب أن تكون أكبر من صفر."); return
                
        try:
            inv_id, msg = self.sales_manager.add_direct_sales_invoice(
                invoice_header_data=h_data,
                invoice_items_data=i_data,
                user_id=self.user_id
            )
            if inv_id:
                QMessageBox.information(self, "نجاح", msg)
                self.invoice_created_signal.emit(inv_id)
                self.accept()
            else:
                QMessageBox.critical(self, "فشل الحفظ", msg)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في حفظ الفاتورة اليدوية: {e}\n{traceback.format_exc()}")

class EditSalesInvoiceDialog(QDialog):
    # This class is updated to handle per-item warehouse loading.
    invoice_updated_signal = pyqtSignal(int)
    def __init__(self, invoice_id, sales_manager, user_id, parent=None):
        super().__init__(parent); self.invoice_id = invoice_id; self.sales_manager = sales_manager; self.user_id = user_id
        self.original_invoice_header = None
        self.setWindowTitle(f"تعديل فاتورة مبيعات رقم: {invoice_id}"); self.setModal(True); self.setMinimumSize(900, 700); self._init_ui_with_scroll()
        if not self._load_invoice_data():
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(0, self.reject)

    def _init_ui_with_scroll(self):
        main_dialog_layout = QVBoxLayout(self); scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True); main_dialog_layout.addWidget(scroll_area)
        scroll_content_widget = QWidget(); scroll_area.setWidget(scroll_content_widget); scroll_content_layout = QVBoxLayout(scroll_content_widget)
        header_group = QGroupBox("معلومات الفاتورة الأساسية"); header_layout = QVBoxLayout(header_group); self.header_widget = DirectInvoiceHeaderWidget(self.sales_manager); header_layout.addWidget(self.header_widget); scroll_content_layout.addWidget(header_group)
        items_group = QGroupBox("بنود الفاتورة"); items_main_layout = QVBoxLayout(items_group); self.items_widget = EditableDirectInvoiceItemsWidget(self.sales_manager); self.items_widget.items_changed_signal.connect(self._calculate_and_display_totals); items_main_layout.addWidget(self.items_widget); scroll_content_layout.addWidget(items_group)
        totals_group = QGroupBox("الإجماليات"); totals_main_layout = QVBoxLayout(totals_group); self.totals_widget = SalesInvoiceTotalsWidget(); totals_main_layout.addWidget(self.totals_widget); scroll_content_layout.addWidget(totals_group, 0, Qt.AlignmentFlag.AlignRight)
        scroll_content_layout.addStretch(1);
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ التعديلات"); self.button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        self.button_box.accepted.connect(self._save_updated_invoice); self.button_box.rejected.connect(self.reject); main_dialog_layout.addWidget(self.button_box)
        self.setLayout(main_dialog_layout)

    # في ملف: sales_invoice_widget.py
# داخل كلاس: EditSalesInvoiceDialog

    def _load_invoice_data(self):
        try:
            # أولاً، نقوم بتحميل القوائم المنسدلة (العملاء، الموردين، الحسابات)
            self.header_widget._load_dependencies()

            header, items = self.sales_manager.get_sales_invoice_details(self.invoice_id)
            if not header:
                QMessageBox.warning(self, "خطأ", "لم يتم العثور على تفاصيل الفاتورة.")
                return False
            
            self.original_invoice_header = header
            self.setWindowTitle(f"تعديل فاتورة: {header.get('invoice_number', self.invoice_id)}")

            # تفعيل الحقول للتعديل
            self.button_box.button(QDialogButtonBox.StandardButton.Save).setEnabled(True)
            self.items_widget.set_editable(True)
            self.header_widget.set_editable(True)

            # --- بداية الكود الجديد والصحيح لتعبئة بيانات المستفيد ---

            # 1. تحديد نوع المستفيد من البيانات المحفوظة
            payee_type = header.get('payee_type')
            payee_id = header.get('payee_id')

            # 2. ضبط القائمة المنسدلة الأولى (نوع المستفيد)
            payee_type_map_reverse = {'customer': 'عميل', 'vendor': 'مورد', 'account': 'أخرى (نقدي/حساب)'}
            payee_text_to_find = payee_type_map_reverse.get(payee_type)
            
            if payee_text_to_find:
                index = self.header_widget.payee_type_combo.findText(payee_text_to_find)
                if index != -1:
                    self.header_widget.payee_type_combo.setCurrentIndex(index)
            
            # 3. بعد تحديث نوع المستفيد، سيتم ملء القائمة الثانية تلقائياً. الآن نختار المستفيد الصحيح.
            payee_index = self.header_widget.payee_combo.findData(payee_id)
            self.header_widget.payee_combo.setCurrentIndex(payee_index if payee_index != -1 else 0)

            # --- نهاية الكود الجديد ---

            # تعبئة باقي بيانات الرأس
            currency_idx = self.header_widget.currency_combo.findData(header.get('currency_id'))
            self.header_widget.currency_combo.setCurrentIndex(currency_idx if currency_idx != -1 else 0)
            self.header_widget.invoice_date_edit.setDate(QDate.fromString(header.get('invoice_date'), "yyyy-MM-dd"))
            self.header_widget.due_date_edit.setDate(QDate.fromString(header.get('due_date'), "yyyy-MM-dd"))
            self.header_widget.notes_input.setPlainText(header.get('notes', ''))
            
            # تعبئة البنود
            self.items_widget.clear_items()
            if items:
                for item_detail in items:
                    base_item_info = self.sales_manager.get_item_details_for_so(item_detail['item_id'])
                    if base_item_info:
                        self.items_widget._add_item_row(base_item_info, saved_item_data=item_detail)
            
            self._calculate_and_display_totals()
            return True
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل الفاتورة", f"فشل تحميل بيانات الفاتورة: {e}\n{traceback.format_exc()}")
            return False

    def _calculate_and_display_totals(self):
        items_data = self.items_widget.get_items_data()
        subtotal = sum(i['quantity'] * i['unit_price'] for i in items_data)
        discount = sum(i['discount_amount'] for i in items_data)
        
        # <<< بداية التصحيح: تم حذف الجزء الذي يسبب الخطأ >>>
        # تم استبدال السطر الذي يحاول جمع 'tax_amount' بقيمة صفر ثابتة
        tax = 0.0 
        # <<< نهاية التصحيح >>>
        
        grand_total = sum(i['total_line_amount'] for i in items_data)
        self.totals_widget.update_display_totals(subtotal, discount, tax, grand_total)

    def _save_updated_invoice(self):
        header_data_from_form = self.header_widget.get_data()
        if not header_data_from_form: return
        
        items_data_from_form = self.items_widget.get_items_data()
        if not items_data_from_form: 
            QMessageBox.warning(self, "بيانات ناقصة", "يجب أن تحتوي الفاتورة على بند واحد على الأقل."); return

        try:
            # --- بداية التعديل هنا ---
            # تم تغيير أسماء الحقول لتطابق الدالة في sales_manager.py
            inv_id, message = self.sales_manager.update_sales_invoice(
                invoice_id=self.invoice_id, 
                new_header_data=header_data_from_form, 
                new_items_data=items_data_from_form, 
                user_id=self.user_id
            )
            # --- نهاية التعديل هنا ---

            if inv_id:
                QMessageBox.information(self, "نجاح", message)
                self.invoice_updated_signal.emit(inv_id)
                self.accept()
            else:
                QMessageBox.critical(self, "فشل التحديث", message)
        except Exception as e:
            QMessageBox.critical(self, "خطأ جسيم", f"فشل في تحديث الفاتورة: {e}")
            
class ViewSalesInvoiceDialog(QDialog):
    # This class does not require changes.
    def __init__(self, invoice_id, sales_manager, parent=None):
        super().__init__(parent); self.invoice_id = invoice_id; self.sales_manager = sales_manager
        self.setWindowTitle(f"عرض تفاصيل الفاتورة رقم: {invoice_id}"); self.setModal(True); self.setMinimumSize(800, 600); self._init_ui()
        if not self._load_invoice_data():
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(0, self.reject)

    def _init_ui(self):
        layout = QVBoxLayout(self); scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True); layout.addWidget(scroll_area)
        scroll_content_widget = QWidget(); scroll_area.setWidget(scroll_content_widget); scroll_content_layout = QVBoxLayout(scroll_content_widget)
        self.header_widget = SalesInvoiceHeaderWidget(self.sales_manager); self.header_widget.set_editable(False); scroll_content_layout.addWidget(self.header_widget)
        items_group = QGroupBox("بنود الفاتورة"); items_layout = QVBoxLayout(items_group); self.items_widget = SalesInvoiceItemsWidget(self.sales_manager); items_layout.addWidget(self.items_widget); scroll_content_layout.addWidget(items_group)
        self.totals_widget = SalesInvoiceTotalsWidget(); totals_group=QGroupBox("الإجماليات"); totals_layout=QVBoxLayout(totals_group); totals_layout.addWidget(self.totals_widget); scroll_content_layout.addWidget(totals_group)
        scroll_content_layout.addStretch(1);
        self.button_box = QDialogButtonBox(); self.print_button = self.button_box.addButton("طباعة", QDialogButtonBox.ButtonRole.ActionRole); self.close_button = self.button_box.addButton(QDialogButtonBox.StandardButton.Close); self.close_button.setText("إغلاق")
        self.print_button.clicked.connect(self._print_invoice_content); self.close_button.clicked.connect(self.reject); layout.addWidget(self.button_box)
        self.setLayout(layout)

    def _load_invoice_data(self):
        try:
            header, items = self.sales_manager.get_sales_invoice_details(self.invoice_id)
            if not header: QMessageBox.warning(self, "خطأ", "لم يتم العثور على تفاصيل الفاتورة."); return False
            self.setWindowTitle(f"عرض تفاصيل الفاتورة رقم: {header.get('invoice_number', self.invoice_id)}")
            self.header_widget.set_header_data(header, header.get('status', 'N/A'))
            self.items_widget.set_items_data(items); self._calculate_and_display_totals(items); return True
        except Exception as e: QMessageBox.critical(self, "خطأ", f"فشل تحميل بيانات الفاتورة: {e}\n{traceback.format_exc()}"); return False

    def _calculate_and_display_totals(self, items_data):
        subtotal=0.0; discount=0.0; tax=0.0; grand_total=0.0
        for item_data in items_data:
            qty = float(item_data.get('quantity', 0.0)); price = float(item_data.get('unit_price', 0.0));
            gross_line = qty * price;
            discount_amount = float(item_data.get('discount_amount', 0.0))
            tax_amount = float(item_data.get('tax_amount', 0.0))
            subtotal += gross_line; discount += discount_amount; tax += tax_amount; grand_total += float(item_data.get('total_line_amount', 0.0))
        self.totals_widget.update_display_totals(subtotal, discount, tax, grand_total)

    def _print_invoice_content(self):
        if not self.invoice_id: QMessageBox.warning(self, "خطأ", "لا يوجد ID للفاتورة الحالية."); return
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.sales_manager.generate_invoice_pdf(self.invoice_id, SessionManager.get_current_user_id())
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if file_path:
                suggested_filename = os.path.basename(file_path)
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ الفاتورة كـ PDF", suggested_filename, "PDF Files (*.pdf)")
                if save_path:
                    shutil.copy(file_path, save_path)
                    msg_box = QMessageBox(self); msg_box.setIcon(QMessageBox.Icon.Information); msg_box.setText(f"تم حفظ الفاتورة بنجاح في:\n{save_path}")
                    msg_box.setWindowTitle("نجاح الطباعة"); open_button = msg_box.addButton("فتح الملف", QMessageBox.ButtonRole.ActionRole)
                    msg_box.addButton("موافق", QMessageBox.ButtonRole.AcceptRole); msg_box.exec()
                    if msg_box.clickedButton() == open_button: QDesktopServices.openUrl(QUrl.fromLocalFile(save_path))
            else: QMessageBox.critical(self, "فشل الطباعة", message)
        except Exception as e: self.setCursor(Qt.CursorShape.ArrowCursor); QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع أثناء الطباعة: {e}")

# In sales_invoice_widget.py

# In file: sales_invoice_widget.py

class SalesOrderFilterDialog(QDialog):
    """(النسخة المحدثة) نافذة منبثقة لفرز أوامر البيع مع خيارات متقدمة."""
    filters_applied = pyqtSignal(dict)

    def __init__(self, sales_manager, parent=None):
        super().__init__(parent)
        self.sales_manager = sales_manager
        self.setWindowTitle("فرز أوامر البيع")
        self.setModal(True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.customer_combo = QComboBox(self)
        self.customer_combo.setPlaceholderText("عرض الكل")
        form_layout.addRow("العميل:", self.customer_combo)

        self.date_from_edit = QDateEdit(self)
        self.date_from_edit.setCalendarPopup(True)
        self.date_from_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_from_edit.setDate(QDate.currentDate().addMonths(-3))
        form_layout.addRow("من تاريخ:", self.date_from_edit)

        self.date_to_edit = QDateEdit(self)
        self.date_to_edit.setCalendarPopup(True)
        self.date_to_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_to_edit.setDate(QDate.currentDate())
        form_layout.addRow("إلى تاريخ:", self.date_to_edit)
        
        # --- بداية الإضافة الجديدة ---
        self.invoicing_status_combo = QComboBox(self)
        self.invoicing_status_combo.addItem("عرض الكل", "all")
        self.invoicing_status_combo.addItem("جاهز للفوترة (تم التسليم)", "ready_for_invoicing")
        self.invoicing_status_combo.addItem("تمت فوترته جزئياً", "partially_invoiced")
        self.invoicing_status_combo.addItem("لم تتم فوترته بعد", "not_invoiced")
        self.invoicing_status_combo.setCurrentIndex(1) # جعل "جاهز للفوترة" هو الخيار الافتراضي
        form_layout.addRow("حالة الفوترة:", self.invoicing_status_combo)
        # --- نهاية الإضافة الجديدة ---

        layout.addLayout(form_layout)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("تطبيق الفرز")
        self.button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        self.button_box.accepted.connect(self.apply_filters)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

        self._load_customers()

    def _load_customers(self):
        self.customer_combo.addItem("كل العملاء", None)
        try:
            customers = self.sales_manager.get_active_customers_for_selection()
            for customer in customers:
                self.customer_combo.addItem(customer['name'], customer['id'])
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل العملاء: {e}")

    def apply_filters(self):
        filters = {
            "customer_id": self.customer_combo.currentData(),
            "start_date": self.date_from_edit.date().toString("yyyy-MM-dd"),
            "end_date": self.date_to_edit.date().toString("yyyy-MM-dd"),
            "invoicing_status": self.invoicing_status_combo.currentData() # إضافة الفلتر الجديد
        }
        self.filters_applied.emit(filters)
        self.accept()

# In file: sales_invoice_widget.py

# In file: sales_invoice_widget.py

class SalesInvoiceWidget(QWidget):
    sales_invoice_saved = pyqtSignal(int)
    PERMISSION_MANAGE = "sales.invoices.manage"
    PERMISSION_VIEW = "sales.invoices.view"
    PERMISSION_CREATE_MANUAL = "sales.invoices.create_manual"
    PERMISSION_CREATE_FROM_SO = "sales.invoices.create_from_so"
    PERMISSION_EDIT = "sales.invoices.edit"
    PERMISSION_POST = "sales.invoices.post"
    PERMISSION_CANCEL = "sales.invoices.cancel"
    PERMISSION_PRINT = "sales.invoices.print"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = SessionManager.get_current_user_id()
        self.sales_manager = SalesManager()
        self.init_ui()
        self._connect_signals()
        self._apply_permissions_to_ui() # تطبيق الصلاحيات قبل تحميل البيانات
        self.load_initial_lookups()
        self.setWindowTitle("إدارة فواتير المبيعات")

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        top_panel_layout = QHBoxLayout()
        top_panel_layout.setSpacing(8)
        
        self.filter_so_button = QPushButton(" فرز أوامر البيع"); self.filter_so_button.setIcon(QIcon.fromTheme("system-search"))
        self.create_invoice_from_so_button=QPushButton(" فاتورة من أمر بيع"); self.create_invoice_from_so_button.setIcon(QIcon(resource_path("assets/icons/invoice_add.png")))
        self.create_direct_invoice_button=QPushButton(" فاتورة يدوية"); self.create_direct_invoice_button.setIcon(QIcon(resource_path("assets/icons/invoice_manual.png")))
        self.edit_invoice_button = QPushButton(" تعديل الفاتورة"); self.edit_invoice_button.setIcon(QIcon.fromTheme("document-edit", QIcon(resource_path("assets/icons/edit.png"))))
        self.post_invoice_button=QPushButton(" ترحيل الفاتورة"); self.post_invoice_button.setIcon(QIcon(resource_path("assets/icons/post.png")))
        self.cancel_invoice_button=QPushButton(" إلغاء الفاتورة"); self.cancel_invoice_button.setIcon(QIcon(resource_path("assets/icons/cancel.png")))
        self.print_invoice_button=QPushButton(" طباعة الفاتورة"); self.print_invoice_button.setIcon(QIcon.fromTheme("document-print", QIcon(resource_path("assets/icons/print.png"))))
        
        for btn in [self.filter_so_button, self.create_invoice_from_so_button, self.create_direct_invoice_button, self.edit_invoice_button, self.post_invoice_button, self.cancel_invoice_button, self.print_invoice_button]:
            top_panel_layout.addWidget(btn)
        top_panel_layout.addStretch()
        main_layout.addLayout(top_panel_layout)

        self.list_tabs = QTabWidget()
        
        # تبويب أوامر البيع
        self.so_list_tab = QWidget()
        so_list_layout = QVBoxLayout(self.so_list_tab)
        self.so_for_invoice_table = QTableWidget()
        self.so_for_invoice_table.setColumnCount(7)
        self.so_for_invoice_table.setHorizontalHeaderLabels(["ID", "رقم أمر البيع", "العميل", "التاريخ", "الإجمالي", "العملة", "الحالة"])
        self.so_for_invoice_table.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.so_for_invoice_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        self.so_for_invoice_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.so_for_invoice_table.setColumnHidden(0, True)
        self.so_for_invoice_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        so_list_layout.addWidget(self.so_for_invoice_table)
        self.list_tabs.addTab(self.so_list_tab, "أوامر البيع للفوترة")

        # تبويب قائمة الفواتير
        self.invoices_list_tab = QWidget()
        invoices_list_layout = QVBoxLayout(self.invoices_list_tab)
        
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("فرز حسب النوع:"))
        self.invoice_type_filter_combo = QComboBox()
        self.invoice_type_filter_combo.addItem("الكل", "all")
        self.invoice_type_filter_combo.addItem("فواتير يدوية", "Standard")
        self.invoice_type_filter_combo.addItem("فواتير أوامر البيع", "SO_Based")
        filter_layout.addWidget(self.invoice_type_filter_combo)
        filter_layout.addStretch()
        invoices_list_layout.addLayout(filter_layout)

        self.invoices_table = QTableWidget()
        self.invoices_table.setColumnCount(8)
        self.invoices_table.setHorizontalHeaderLabels(["ID", "رقم الفاتورة", "العميل", "التاريخ", "الإجمالي", "العملة", "الحالة", "النوع"])
        self.invoices_table.setColumnHidden(0, True)
        self.invoices_table.setColumnHidden(7, True)
        self.invoices_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.invoices_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.invoices_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.invoices_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        invoices_list_layout.addWidget(self.invoices_table)
        self.list_tabs.addTab(self.invoices_list_tab, "قائمة الفواتير")

        main_layout.addWidget(self.list_tabs)
        self.setLayout(main_layout)

    def _connect_signals(self):
        self.invoice_type_filter_combo.currentIndexChanged.connect(self._filter_invoices_list)
        self.filter_so_button.clicked.connect(self.open_so_filter_dialog)
        self.create_invoice_from_so_button.clicked.connect(self.open_create_invoice_from_so_dialog)
        self.create_direct_invoice_button.clicked.connect(self.open_create_direct_invoice_dialog)
        self.edit_invoice_button.clicked.connect(self.open_edit_sales_invoice_dialog)
        self.post_invoice_button.clicked.connect(lambda: self._update_invoice_status_from_list('Posted'))
        self.cancel_invoice_button.clicked.connect(lambda: self._update_invoice_status_from_list('Cancelled'))
        self.print_invoice_button.clicked.connect(self._print_selected_invoice)
        self.invoices_table.selectionModel().selectionChanged.connect(self._update_list_action_buttons_state)
        self.invoices_table.doubleClicked.connect(self.open_view_sales_invoice_dialog)
        self.so_for_invoice_table.selectionModel().selectionChanged.connect(self._update_list_action_buttons_state)
        self.so_for_invoice_table.doubleClicked.connect(self.open_view_sales_order_dialog)

    def _filter_invoices_list(self):
        filter_type = self.invoice_type_filter_combo.currentData()
        for row in range(self.invoices_table.rowCount()):
            row_type_item = self.invoices_table.item(row, 7)
            if not row_type_item: continue
            is_visible = (filter_type == "all" or row_type_item.text() == filter_type)
            self.invoices_table.setRowHidden(row, not is_visible)

        # In file: sales_invoice_widget.py, inside SalesInvoiceWidget class

    def _update_list_action_buttons_state(self):
        # --- بداية الكود المصحح ---
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        
        # أولاً: التعامل مع زر "فاتورة من أمر بيع"
        can_create_from_so = SessionManager.has_permission(self.PERMISSION_CREATE_FROM_SO) or can_manage
        selected_sos = self.so_for_invoice_table.selectionModel().selectedRows()
        # تفعيل الزر فقط في حال وجود تحديد وصلاحية
        self.create_invoice_from_so_button.setEnabled(bool(selected_sos) and can_create_from_so)
        
        # ثانياً: التعامل مع أزرار قائمة الفواتير (المنطق السابق)
        selected_invoices = self.invoices_table.selectionModel().selectedRows()
        if selected_invoices:
            row = selected_invoices[0].row()
            status_item = self.invoices_table.item(row, 6)
            type_item = self.invoices_table.item(row, 7)
            current_status = status_item.text().lower() if status_item else ""
            invoice_type = type_item.text() if type_item else "Standard"

            is_manual_invoice = (invoice_type == 'Standard')
            
            can_edit = SessionManager.has_permission(self.PERMISSION_EDIT) or can_manage
            self.edit_invoice_button.setEnabled(is_manual_invoice and can_edit)

            can_post = SessionManager.has_permission(self.PERMISSION_POST) or can_manage
            self.post_invoice_button.setEnabled(current_status == 'draft' and can_post)
            
            can_cancel = SessionManager.has_permission(self.PERMISSION_CANCEL) or can_manage
            self.cancel_invoice_button.setEnabled(current_status in ['draft', 'posted'] and can_cancel)

            can_print = SessionManager.has_permission(self.PERMISSION_PRINT) or SessionManager.has_permission(self.PERMISSION_VIEW) or can_manage
            self.print_invoice_button.setEnabled(can_print)
        else:
            # تعطيل أزرار الفواتير إذا لم يكن هناك تحديد
            self.edit_invoice_button.setEnabled(False)
            self.post_invoice_button.setEnabled(False)
            self.cancel_invoice_button.setEnabled(False)
            self.print_invoice_button.setEnabled(False)
        # --- نهاية الكود المصحح ---

    def load_existing_invoices_table(self):
        try:
            invoices_summary = self.sales_manager.get_all_sales_invoices_summary()
            self.invoices_table.setRowCount(0)
            if invoices_summary:
                for r, d in enumerate(invoices_summary):
                    self.invoices_table.insertRow(r)
                    self.invoices_table.setItem(r, 0, QTableWidgetItem(str(d.get('id', ''))))
                    self.invoices_table.setItem(r, 1, QTableWidgetItem(d.get('invoice_number', '')))
                    self.invoices_table.setItem(r, 2, QTableWidgetItem(d.get('customer_name', '')))
                    self.invoices_table.setItem(r, 3, QTableWidgetItem(d.get('invoice_date', '')))
                    ti = QTableWidgetItem(f"{d.get('total_amount', 0.0):,.2f}"); ti.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.invoices_table.setItem(r, 4, ti)
                    self.invoices_table.setItem(r, 5, QTableWidgetItem(d.get('currency_code', '')))
                    self.invoices_table.setItem(r, 6, QTableWidgetItem(d.get('status', '')))
                    self.invoices_table.setItem(r, 7, QTableWidgetItem(d.get('invoice_type', 'Standard')))
            self._filter_invoices_list()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل الفواتير: {e}")

 
    # ... (باقي دوال الكلاس تبقى كما هي بدون تغيير)
    def open_so_filter_dialog(self):
        dialog = SalesOrderFilterDialog(self.sales_manager, self)
        dialog.filters_applied.connect(self.load_sales_orders_to_invoice)
        dialog.exec()
        
    def load_initial_lookups(self):
        if SessionManager.has_permission(self.PERMISSION_VIEW): self.load_sales_orders_to_invoice()
        if SessionManager.has_permission(self.PERMISSION_VIEW): self.load_existing_invoices_table()

    def load_sales_orders_to_invoice(self, filters: dict = None):
        if not SessionManager.has_permission(self.PERMISSION_VIEW): self.so_for_invoice_table.setRowCount(0); return
        self.so_for_invoice_table.setSortingEnabled(False)
        self.so_for_invoice_table.setRowCount(0)
        try:
            sales_orders = self.sales_manager.get_sales_orders_for_invoicing(filters)
            if not sales_orders: return
            self.so_for_invoice_table.setRowCount(len(sales_orders))
            for r, d in enumerate(sales_orders):
                self.so_for_invoice_table.setItem(r, 0, QTableWidgetItem(str(d['id'])))
                self.so_for_invoice_table.setItem(r, 1, QTableWidgetItem(d['order_number']))
                self.so_for_invoice_table.setItem(r, 2, QTableWidgetItem(d['customer_name']))
                self.so_for_invoice_table.setItem(r, 3, QTableWidgetItem(d['order_date']))
                ti = QTableWidgetItem(f"{d['total_amount']:.2f}"); ti.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.so_for_invoice_table.setItem(r, 4, ti)
                self.so_for_invoice_table.setItem(r, 5, QTableWidgetItem(d['currency_code']))
                self.so_for_invoice_table.setItem(r, 6, QTableWidgetItem(d.get('status', '')))
        except Exception as e: QMessageBox.critical(self, "خطأ", f"فشل تحميل أوامر البيع: {e}")
        self.so_for_invoice_table.setSortingEnabled(True); self.so_for_invoice_table.resizeColumnsToContents()

    def open_create_invoice_from_so_dialog(self):
        if not (SessionManager.has_permission(self.PERMISSION_CREATE_FROM_SO) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
                    QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء فاتورة من أمر بيع."); return
        selected_rows = self.so_for_invoice_table.selectionModel().selectedRows()
        if not selected_rows: QMessageBox.information(self, "تنبيه", "الرجاء تحديد أمر بيع واحد على الأقل."); return
        so_ids = [int(self.so_for_invoice_table.item(row.row(), 0).text()) for row in selected_rows]
        try:
            dialog = CreateInvoiceFromSODialog(so_ids, self.sales_manager, self.user_id, self)
            dialog.invoice_created_signal.connect(self._handle_invoice_creation_success)
            dialog.exec()
        except Exception as e: QMessageBox.critical(self, "خطأ غير متوقع", f"حدث خطأ: {e}")
        
    def _apply_permissions_to_ui(self):
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        if not can_view:
            for i in range(self.layout().count()): self.layout().itemAt(i).widget().hide()
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض هذه الشاشة.")
            return

        can_create_manual = SessionManager.has_permission(self.PERMISSION_CREATE_MANUAL) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        self.create_direct_invoice_button.setEnabled(can_create_manual)
        
        # صلاحية إنشاء فاتورة من أمر بيع سيتم التحكم بها ديناميكيًا في _update_list_action_buttons_state
        self._update_list_action_buttons_state()


    def open_view_sales_order_dialog(self, model_index):
        if not model_index.isValid(): return
        so_id_item=self.so_for_invoice_table.item(model_index.row(),0)
        if so_id_item and so_id_item.text():
            try: so_id=int(so_id_item.text()); dialog=ViewSalesOrderDialog(so_id,self.sales_manager,self); dialog.exec()
            except ValueError: QMessageBox.warning(self,"خطأ","معرف أمر البيع غير صالح.")
    
    def open_create_direct_invoice_dialog(self):
        if not (SessionManager.has_permission(self.PERMISSION_CREATE_MANUAL) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self,"صلاحية مرفوضة","ليس لديك الصلاحية لإنشاء فاتورة يدوية."); return
        dialog=CreateDirectInvoiceDialog(self.sales_manager,self.user_id,self)
        dialog.invoice_created_signal.connect(self._handle_invoice_creation_success)
        dialog.exec()

    def open_edit_sales_invoice_dialog(self):
        if not (SessionManager.has_permission(self.PERMISSION_EDIT) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل الفواتير."); return
        
        selected_rows = self.invoices_table.selectionModel().selectedRows()
        if not selected_rows: return

        row = selected_rows[0].row()
        invoice_id = int(self.invoices_table.item(row, 0).text())
        status = self.invoices_table.item(row, 6).text()
        
        if status.lower() == 'posted':
            reply = QMessageBox.warning(self, "تأكيد التعديل", 
                "هذه الفاتورة مرحّلة.\n"
                "تعديلها سيؤدي إلى إنشاء قيد عكسي كامل للعمليات المحاسبية والمخزنية السابقة، ثم إنشاء قيود جديدة.\n\n"
                "هل تريد المتابعة؟",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.No: return

        dialog = EditSalesInvoiceDialog(invoice_id, self.sales_manager, self.user_id, self)
        dialog.invoice_updated_signal.connect(self._handle_invoice_update_success)
        dialog.exec()

    def _handle_invoice_creation_success(self, new_invoice_id):
        self.load_existing_invoices_table(); self.load_sales_orders_to_invoice()
        self.list_tabs.setCurrentWidget(self.invoices_list_tab)
        for row in range(self.invoices_table.rowCount()):
            if self.invoices_table.item(row, 0).text() == str(new_invoice_id):
                self.invoices_table.selectRow(row); break

    def _handle_invoice_update_success(self, updated_invoice_id):
        self.load_existing_invoices_table()
        self.list_tabs.setCurrentWidget(self.invoices_list_tab)
        for row in range(self.invoices_table.rowCount()):
            if self.invoices_table.item(row, 0).text() == str(updated_invoice_id):
                self.invoices_table.selectRow(row); break

    def open_view_sales_invoice_dialog(self, model_index):
        if not model_index.isValid(): return
        invoice_id_item = self.invoices_table.item(model_index.row(), 0)
        if invoice_id_item and invoice_id_item.text():
            try:
                invoice_id = int(invoice_id_item.text())
                dialog = ViewSalesInvoiceDialog(invoice_id, self.sales_manager, self)
                dialog.exec()
            except ValueError: QMessageBox.warning(self, "خطأ", "معرف الفاتورة غير صالح.")
            except Exception as e: QMessageBox.critical(self, "خطأ", f"فشل في فتح نافذة عرض الفاتورة: {e}")
    
    def _update_invoice_status_from_list(self, new_status_key: str):
        selected_rows = self.invoices_table.selectionModel().selectedRows()
        if not selected_rows: return
        
        # >> التحقق من الصلاحية قبل أي شيء آخر
        permission_needed = self.PERMISSION_POST if new_status_key == 'Posted' else self.PERMISSION_CANCEL
        if not (SessionManager.has_permission(permission_needed) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتنفيذ هذا الإجراء."); return

        invoice_id = int(self.invoices_table.item(selected_rows[0].row(), 0).text())
        invoice_number = self.invoices_table.item(selected_rows[0].row(), 1).text()
        current_status = self.invoices_table.item(selected_rows[0].row(), 6).text().lower()
        
        action_map = {'Posted': {'method': self.sales_manager.post_sales_invoice, 'permission': self.PERMISSION_POST, 'allowed_states': ['draft'], 'message': f"هل أنت متأكد من ترحيل الفاتورة {invoice_number}؟ سيؤثر هذا على المخزون والحسابات."},
                      'Cancelled': {'method': self.sales_manager.cancel_sales_invoice, 'permission': self.PERMISSION_CANCEL, 'allowed_states': ['draft', 'posted'], 'message': f"هل أنت متأكد من إلغاء الفاتورة {invoice_number}؟ سيتم عكس أي عمليات مرتبطة."}}
        
        action = action_map.get(new_status_key)
        if not action: QMessageBox.critical(self, "خطأ برمجي", f"الحالة المستهدفة غير معروفة: {new_status_key}"); return
        if current_status not in action['allowed_states']: QMessageBox.warning(self, "غير مسموح", f"لا يمكن تنفيذ هذا الإجراء على فاتورة بحالة '{current_status}'."); return
        
        reply = QMessageBox.question(self, f"تأكيد الإجراء", action['message'], QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                if new_status_key == 'Cancelled': success, message = action['method'](invoice_id, self.user_id, "إلغاء من المستخدم")
                else: success, message = action['method'](invoice_id, self.user_id)
                
                if success: QMessageBox.information(self, "نجاح", message); self.load_initial_lookups()
                else: QMessageBox.critical(self, "فشل", message)
            except Exception as e: QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء تنفيذ العملية: {e}")

    def _print_selected_invoice(self):
        if not (SessionManager.has_permission(self.PERMISSION_PRINT) or SessionManager.has_permission(self.PERMISSION_VIEW) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لطباعة الفواتير."); return
        
        if self.list_tabs.currentIndex() != 1: QMessageBox.warning(self, "تنبيه", "يرجى الانتقال إلى تبويب 'قائمة الفواتير' وتحديد فاتورة للطباعة."); return
        selected_rows = self.invoices_table.selectionModel().selectedRows()
        if not selected_rows: QMessageBox.warning(self, "لم يتم التحديد", "الرجاء تحديد فاتورة من القائمة أولاً لطباعتها."); return
        try:
            invoice_id = int(self.invoices_table.item(selected_rows[0].row(), 0).text())
        except (ValueError, AttributeError): QMessageBox.critical(self, "خطأ", "لا يمكن الحصول على معرف الفاتورة المحدد."); return

        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.sales_manager.generate_invoice_pdf(invoice_id, self.user_id)
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if file_path:
                suggested_filename = os.path.basename(file_path)
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ الفاتورة كـ PDF", suggested_filename, "PDF Files (*.pdf)")
                if save_path:
                    shutil.copy(file_path, save_path)
                    msg_box = QMessageBox(self); msg_box.setIcon(QMessageBox.Icon.Information); msg_box.setText(f"تم حفظ الفاتورة بنجاح في:\n{save_path}")
                    msg_box.setWindowTitle("نجاح الطباعة"); open_button = msg_box.addButton("فتح الملف", QMessageBox.ButtonRole.ActionRole)
                    msg_box.addButton("موافق", QMessageBox.ButtonRole.AcceptRole); msg_box.exec()
                    if msg_box.clickedButton() == open_button:
                        from PyQt6.QtGui import QDesktopServices
                        from PyQt6.QtCore import QUrl
                        QDesktopServices.openUrl(QUrl.fromLocalFile(save_path))
            else:
                QMessageBox.critical(self, "فشل الطباعة", message)
        except Exception as e: self.setCursor(Qt.CursorShape.ArrowCursor); QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع أثناء الطباعة: {e}")
        # --- (الكود الخاص بالتشغيل للاختبار) ---
if __name__ == '__main__':
    # This mock setup is for standalone testing of the widget.
    # In a real application, these would be managed by the main app.
    if 'SessionManager' not in globals():
        class SessionManager:
            _current_user = {"id": 1, "username": "test_user", "full_name": "Test User"}
            _permissions = { "sales.invoices.view": True, "sales.invoices.manage": True, "sales.invoices.manage": True, "sales.invoices.cancel": True }
            @staticmethod
            def get_current_user_id(): return SessionManager._current_user["id"]
            @staticmethod
            def has_permission(key): return SessionManager._permissions.get(key, False)
    
    if 'SalesManager' not in globals():
        class SalesManager: # Mock SalesManager for testing
            def get_active_customers_for_selection(self): return [{'id': 1, 'name': 'عميل نقدي'}, {'id': 2, 'name': 'شركة الأمل'}]
            def get_currencies_for_selection(self): return [{'id': 1, 'name': 'SAR'}, {'id': 2, 'name': 'USD'}]
            def get_active_items_for_so(self): return [{'id':101, 'item_code':'P001', 'name_ar':'منتج مخزني أ', 'default_sale_price':100, 'base_unit_of_measure_id':1, 'unit_name':'قطعة', 'item_type': 'Stockable'}, {'id':102, 'item_code':'S001', 'name_ar':'خدمة ب', 'default_sale_price':250, 'base_unit_of_measure_id':2, 'unit_name':'ساعة', 'item_type': 'Service'}]
            def get_item_stock_across_warehouses(self, item_id): return [{'warehouse_id': 1, 'warehouse_name': 'المخزن الرئيسي', 'current_quantity': 50}, {'warehouse_id': 2, 'warehouse_name': 'مخزن فرعي', 'current_quantity': 10}]
            def get_active_warehouses_for_selection(self): return [{'id': 1, 'name': 'المخزن الرئيسي'}, {'id': 2, 'name': 'مخزن فرعي'}]
            def get_confirmed_unbilled_sales_orders(self): return []
            def get_all_sales_invoices_summary(self): return []
            def get_sales_invoice_details(self, inv_id): return None, None
            def add_direct_sales_invoice(self, invoice_header_data, invoice_items_data, user_id):
                print("--- Mock Save ---")
                print("Header:", invoice_header_data)
                print("Items:", invoice_items_data)
                print("User ID:", user_id)
                return 123, "تمت محاكاة حفظ الفاتورة بنجاح."
            def update_sales_invoice(self, invoice_id, invoice_header_data, invoice_items_data, user_id):
                 print("--- Mock Update ---")
                 print("Invoice ID:", invoice_id)
                 print("Header:", invoice_header_data)
                 print("Items:", invoice_items_data)
                 return invoice_id, "تمت محاكاة تحديث الفاتورة."

    app=QApplication(sys.argv)
    # To test the dialog directly:
    sm_mock = SalesManager()
    # Test Create Dialog
    # dialog = CreateDirectInvoiceDialog(sm_mock, 1)
    # dialog.exec()

    # Test Main Widget
    inv_widget=SalesInvoiceWidget()
    inv_widget.showMaximized()
    
    sys.exit(app.exec())