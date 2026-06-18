# accounting_system/ui/purchases/vendor_bill_widget.py
import sys
import os
import subprocess
import traceback
import datetime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QDateEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QTabWidget, QTextEdit, QDoubleSpinBox,
    QDialog, QDialogButtonBox, QGroupBox, QApplication, QGridLayout,
    QCompleter, QFileDialog, QAbstractItemView,QCheckBox,QStackedWidget
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal, pyqtSlot, QModelIndex, QStringListModel
from PyQt6.QtGui import QIcon

from modules.purchases.purchase_manager import PurchaseManager
from core.session_manager import SessionManager
from modules.purchases.purchase_exceptions import ValidationError, DatabaseError, WorkflowError
from modules.purchases.item_selection_dialog import ItemSelectionDialog
from modules.inventory.item_manager import ItemManager # <<< إضافة جديدة

class CustomDoubleSpinBox(QDoubleSpinBox):
    """
    أداة إدخال رقمية مخصصة تقوم بإزالة الأصفار العشرية غير الضرورية تلقائيًا.
    """
    def textFromValue(self, value: float) -> str:
        # إذا كانت القيمة عددًا صحيحًا (مثل 50.0)
        if value == int(value):
            return str(int(value))
        # إذا كانت عددًا عشريًا (مثل 50.25)
        return super().textFromValue(value)

# --- DIALOG TO SHOW PDF PATH ---
class PdfPathDialog(QDialog):
    def __init__(self, file_path, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.setWindowTitle("تم إنشاء الملف")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        layout = QVBoxLayout(self)
        message = QLabel(f"تم حفظ الملف بنجاح في المسار التالي:\n\n{self.file_path}")
        message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(message)
        button_box = QDialogButtonBox()
        self.view_file_button = button_box.addButton("عرض الملف", QDialogButtonBox.ButtonRole.ActionRole)
        self.ok_button = button_box.addButton("موافق", QDialogButtonBox.ButtonRole.AcceptRole)
        layout.addWidget(button_box)
        self.ok_button.clicked.connect(self.accept)
        self.view_file_button.clicked.connect(self.view_file)

    def view_file(self):
        try:
            if sys.platform == "win32": os.startfile(self.file_path)
            elif sys.platform == "darwin": subprocess.run(["open", self.file_path], check=True)
            else: subprocess.run(["xdg-open", self.file_path], check=True)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"لا يمكن فتح الملف: {e}")


# --- NEW: DIALOG FOR ADVANCED GRN FILTERING ---
# في ملف: ui/purchases/vendor_bill_widget.py

# في ملف: ui/purchases/vendor_bill_widget.py

class GRNFilterDialog(QDialog):
    def __init__(self, purchase_manager: PurchaseManager, parent=None):
        super().__init__(parent)
        self.purchase_manager = purchase_manager
        self.setWindowTitle("فلترة مستندات الاستلام")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        # <<< بداية التعديل: استخدام ComboBox مع Completer للبحث الديناميكي >>>
        self.payee_combo = QComboBox()
        self.payee_combo.setEditable(True)
        self.payee_combo.setPlaceholderText("اكتب للبحث عن مستفيد...")
        self.payee_completer = QCompleter(self)
        self.payee_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.payee_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.payee_combo.setCompleter(self.payee_completer)
        self.payee_model = QStringListModel(self)
        self.payee_completer.setModel(self.payee_model)
        # <<< نهاية التعديل >>>

        self.from_date_edit = QDateEdit(QDate.currentDate().addMonths(-3), calendarPopup=True, displayFormat="yyyy-MM-dd")
        self.to_date_edit = QDateEdit(QDate.currentDate(), calendarPopup=True, displayFormat="yyyy-MM-dd")
        
        self.billing_status_combo = QComboBox()
        self.billing_status_combo.addItem("الكل", "all")
        self.billing_status_combo.addItem("لم تتم فوترته", "not_billed")
        self.billing_status_combo.addItem("تم فوترته جزئياً", "partially_billed")

        form_layout.addRow("اسم المستفيد:", self.payee_combo)
        form_layout.addRow("من تاريخ:", self.from_date_edit)
        form_layout.addRow("إلى تاريخ:", self.to_date_edit)
        form_layout.addRow("حالة الفوترة:", self.billing_status_combo)
        
        layout.addLayout(form_layout)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(self.button_box)

        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        
        self._load_payee_filter_data()

    def _load_payee_filter_data(self):
        """دالة جديدة لتحميل كل أسماء المستفيدين في نموذج الإكمال التلقائي."""
        try:
            payee_names = self.purchase_manager.get_all_payee_names_for_filter()
            self.payee_model.setStringList(payee_names)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة المستفيدين للفلترة: {e}")

    def get_filters(self):
        filters = {
            "vendor_id": self.payee_combo.currentText().strip() or None,
            "from_date": self.from_date_edit.date().toString("yyyy-MM-dd"),
            "to_date": self.to_date_edit.date().toString("yyyy-MM-dd"),
            "billing_status": self.billing_status_combo.currentData()
        }
        return filters
# --- DIALOG TO VIEW BILL DETAILS (READ-ONLY) ---
class VendorBillViewerDialog(QDialog):
    def __init__(self, purchase_manager: PurchaseManager, bill_id: int, parent=None):
        super().__init__(parent)
        self.purchase_manager = purchase_manager
        self.bill_id = bill_id
        self.user_id = SessionManager.get_current_user_id()
        
        self.setWindowTitle("عرض تفاصيل الفاتورة")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumSize(900, 700)

        self._init_ui()
        self._connect_signals()
        self._load_and_display_data()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        
        header_group = QGroupBox("بيانات الفاتورة")
        header_layout = QGridLayout(header_group)

        self.vendor_label = QLineEdit(); self.vendor_label.setReadOnly(True)
        self.bill_date_label = QLineEdit(); self.bill_date_label.setReadOnly(True)
        self.due_date_label = QLineEdit(); self.due_date_label.setReadOnly(True)
        self.currency_label = QLineEdit(); self.currency_label.setReadOnly(True)
        self.system_bill_no_label = QLineEdit(); self.system_bill_no_label.setReadOnly(True)
        self.vendor_bill_no_label = QLineEdit(); self.vendor_bill_no_label.setReadOnly(True)
        self.status_label = QLineEdit(); self.status_label.setReadOnly(True)
        self.grn_ref_label = QLineEdit(); self.grn_ref_label.setReadOnly(True)

        header_layout.addWidget(QLabel("المستفيد:"), 0, 0); header_layout.addWidget(self.vendor_label, 0, 1)
        header_layout.addWidget(QLabel("تاريخ الفاتورة:"), 1, 0); header_layout.addWidget(self.bill_date_label, 1, 1)
        header_layout.addWidget(QLabel("تاريخ الاستحقاق:"), 2, 0); header_layout.addWidget(self.due_date_label, 2, 1)
        header_layout.addWidget(QLabel("رقم الفاتورة (النظام):"), 0, 2); header_layout.addWidget(self.system_bill_no_label, 0, 3)
        header_layout.addWidget(QLabel("رقم فاتورة المورد:"), 1, 2); header_layout.addWidget(self.vendor_bill_no_label, 1, 3)
        header_layout.addWidget(QLabel("الحالة:"), 2, 2); header_layout.addWidget(self.status_label, 2, 3)
        header_layout.addWidget(QLabel("العملة:"), 0, 4); header_layout.addWidget(self.currency_label, 0, 5)
        header_layout.addWidget(QLabel("مرجع الاستلام:"), 1, 4); header_layout.addWidget(self.grn_ref_label, 1, 5, 2, 1)
        main_layout.addWidget(header_group)

        items_group = QGroupBox("بنود الفاتورة")
        items_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        self.items_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        # تم تقليل عدد الأعمدة إلى 8 وحذف "الضريبة"
        self.items_table.setColumnCount(8)
        self.items_table.setHorizontalHeaderLabels(["الإجمالي", "الخصم", "سعر الوحدة", "الكمية", "الوحدة", "اسم الصنف", "كود الصنف", "المخزن"])
        # --- نهاية التعديل ---

        header = self.items_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch) # Stretch item name column
        items_layout.addWidget(self.items_table)
        main_layout.addWidget(items_group)

        bottom_layout = QHBoxLayout()
        totals_group = QGroupBox("الإجماليات والملاحظات")
        totals_form_layout = QFormLayout(totals_group)

        self.subtotal_label = QLineEdit("0.00"); self.subtotal_label.setReadOnly(True)
        self.discount_label = QLineEdit("0.00"); self.discount_label.setReadOnly(True)
        # self.tax_label تم حذفه
        self.total_label = QLineEdit("0.00"); self.total_label.setReadOnly(True)
        self.notes_text = QTextEdit(); self.notes_text.setReadOnly(True)
        
        totals_form_layout.addRow("المجموع الفرعي:", self.subtotal_label)
        totals_form_layout.addRow("الخصم الإجمالي:", self.discount_label)
        # تم حذف سطر عرض إجمالي الضريبة
        totals_form_layout.addRow("<b>الإجمالي العام:</b>", self.total_label)
        totals_form_layout.addRow("الملاحظات:", self.notes_text)
        
        bottom_layout.addWidget(totals_group, 2)
        main_layout.addLayout(bottom_layout)

        button_box = QDialogButtonBox()
        self.print_button = button_box.addButton("طباعة", QDialogButtonBox.ButtonRole.ActionRole)
        self.ok_button = button_box.addButton("موافق", QDialogButtonBox.ButtonRole.AcceptRole)
        main_layout.addWidget(button_box)

        
    def _connect_signals(self):
        self.ok_button.clicked.connect(self.accept)
        self.print_button.clicked.connect(self.print_bill)
        
    def _load_and_display_data(self):
        try:
            data = self.purchase_manager.get_vendor_bill_details(self.bill_id)
            if not data or not data['header']:
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على بيانات الفاتورة.")
                self.reject(); return
            
            header = data['header']
            def format_number(value):
                """دالة مساعدة لإزالة الأصفار العشرية غير الضرورية."""
                if value is None:
                    return "0"
                # تحويل القيمة إلى عدد عشري ثم إلى سلسلة نصية
                num = float(value)
                # إذا كان العدد صحيحًا، يتم عرضه بدون فاصلة عشرية
                if num == int(num):
                    return str(int(num))
                # إذا كان عشريًا، يتم عرضه بالشكل الطبيعي
                else:
                    return f"{num:.2f}" # يمكن إبقاء خانتين عشريتين للأرقام غير الصحيحة
            # ▲▲▲ نهاية التعديل ▲▲▲
            self.setWindowTitle(f"عرض تفاصيل الفاتورة - {header.get('vendor_bill_number', '')}")
            self.vendor_label.setText(header.get('payee_name', ''))
            self.bill_date_label.setText(header.get('bill_date', ''))
            self.due_date_label.setText(header.get('due_date', ''))
            self.currency_label.setText(header.get('currency_code', ''))
            self.system_bill_no_label.setText(header.get('bill_number', ''))
            self.vendor_bill_no_label.setText(header.get('vendor_bill_number', ''))
            self.status_label.setText(header.get('status', ''))
            self.grn_ref_label.setText(header.get('grn_numbers_display', 'فاتورة مباشرة'))

            items = data.get('items', [])
            self.items_table.setRowCount(len(items))
            for row_num, item in enumerate(items):
                # تم تحديث فهارس الأعمدة لتتطابق مع الجدول الجديد (8 أعمدة)
                # ▼▼▼ بداية التعديل ▼▼▼
                self.items_table.setItem(row_num, 7, QTableWidgetItem(item.get('warehouse_name', 'N/A')))
                self.items_table.setItem(row_num, 6, QTableWidgetItem(item.get('item_code', '')))
                self.items_table.setItem(row_num, 5, QTableWidgetItem(item.get('item_name', '')))
                self.items_table.setItem(row_num, 4, QTableWidgetItem(item.get('unit_of_measure_name', '')))
                self.items_table.setItem(row_num, 3, QTableWidgetItem(format_number(item.get('quantity_in_selected_unit', 0))))
                self.items_table.setItem(row_num, 2, QTableWidgetItem(format_number(item.get('price_in_selected_unit', 0))))
                discount_str = f"{format_number(item.get('discount_amount', 0))} ({format_number(item.get('discount_percentage',0))}%)"
                self.items_table.setItem(row_num, 1, QTableWidgetItem(discount_str))
                self.items_table.setItem(row_num, 0, QTableWidgetItem(format_number(item.get('total_line_amount', 0))))
                # ▲▲▲ نهاية التعديل ▲▲▲
            # ▼▼▼ بداية التعديل ▼▼▼
            self.subtotal_label.setText(format_number(header.get('subtotal_amount', 0)))
            self.discount_label.setText(format_number(header.get('discount_amount', 0)))
            self.total_label.setText(format_number(header.get('total_amount', 0)))
            # ▲▲▲ نهاية التعديل ▲▲▲
            self.notes_text.setText(header.get('notes', ''))
        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ في تحميل البيانات", f"حدث خطأ أثناء تحميل تفاصيل الفاتورة:\n{e}")

    @pyqtSlot()
    def print_bill(self):
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.purchase_manager.generate_vendor_bill_pdf(self.bill_id)
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if file_path:
                dialog = PdfPathDialog(file_path, self)
                dialog.exec()
            else:
                QMessageBox.warning(self, "فشل الطباعة", message)
        except Exception as e:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            QMessageBox.critical(self, "خطأ طباعة", f"حدث خطأ أثناء إنشاء ملف PDF: {e}")


# --- DIALOG FOR BILL ENTRY/EDIT ---

class VendorBillEntryDialog(QDialog):
    bill_saved_or_approved_signal = pyqtSignal(int)

    PERMISSION_CREATE_BILL = "purchases.bill.create"
    PERMISSION_EDIT_BILL = "purchases.bill.edit"
    PERMISSION_APPROVE_BILL = "purchases.bill.approve"

    def format_number(self, value):
        """دالة مساعدة لإزالة الأصفار العشرية غير الضرورية للعرض."""
        if value is None:
            return "0"
        num = float(value)
        if num == int(num):
            return str(int(num))
        else:
            # الحفاظ على خانتين عشريتين إذا كان الرقم عشريًا
            return f"{num:.2f}"

    def __init__(self, purchase_manager: PurchaseManager, user_id: int,
                 bill_id: int | None = None,
                 from_grn_ids: list | None = None,
                 is_direct_bill: bool = False,
                 parent=None):
        super().__init__(parent)
        self.purchase_manager = purchase_manager
        self.item_manager = ItemManager()

        self.user_id = user_id
        self.current_bill_id = bill_id
        self.linked_grn_ids = from_grn_ids if from_grn_ids else []
        self.is_direct_purchase_mode = is_direct_bill
        self.current_bill_status = "Draft"
        self.current_bill_type = 'DirectPurchase' if is_direct_bill else 'Standard'
        self.is_edit_approved_mode = False
        self.vendors_data = []

        self.setWindowTitle("فاتورة مورد")
        try:
            screen_geometry = QApplication.primaryScreen().availableGeometry()
            self.resize(int(screen_geometry.width() * 0.80), int(screen_geometry.height() * 0.85))
        except:
            self.resize(1100, 800)
        
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._init_ui()
        self._connect_signals()
        self.load_initial_lookups()
        self._populate_landed_cost_accounts() # <-- استدعاء الدالة الجديدة لملء حسابات التكاليف

        if self.current_bill_id:
            self._load_bill_data()
        elif self.linked_grn_ids:
            self.setWindowTitle(f"إنشاء فاتورة من {len(self.linked_grn_ids)} مستند(ات) استلام")
            self._load_from_grns()
        else:
            self.is_direct_purchase_mode = True
            self.current_bill_type = 'DirectPurchase'
            self.setWindowTitle("إنشاء فاتورة مباشرة")
            self._prepare_new_direct_bill()
        
        self._apply_dialog_permissions_and_state()
        self.calculate_overall_totals()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        
        # --- تعديل: تم تغيير "رقم فاتورة المورد" ليكون اختياريًا ---
        header_group = QGroupBox("البيانات الأساسية للفاتورة")
        header_layout = QGridLayout(header_group)

        # --- تعريف أدوات المستفيد الجديدة ---
        self.payee_type_combo = QComboBox()
        self.payee_type_combo.addItems(["اختر النوع...", "مورد", "عميل", "حساب آخر", "مستفيد خارجي"])
        
        self.payee_input_stack = QStackedWidget()
        self.payee_input_stack.addWidget(QWidget()) # Index 0: فارغ
        self.vendor_combo = QComboBox(); self.vendor_combo.setEditable(True); self.vendor_combo.setPlaceholderText("اختر موردًا...")
        self.payee_input_stack.addWidget(self.vendor_combo) # Index 1
        self.customer_combo = QComboBox(); self.customer_combo.setPlaceholderText("اختر عميلاً...")
        self.payee_input_stack.addWidget(self.customer_combo) # Index 2
        self.account_combo = QComboBox(); self.account_combo.setPlaceholderText("اختر حسابًا...")
        self.payee_input_stack.addWidget(self.account_combo) # Index 3
        self.external_payee_input = QLineEdit(); self.external_payee_input.setPlaceholderText("ادخل اسم المستفيد الخارجي...")
        self.payee_input_stack.addWidget(self.external_payee_input) # Index 4

        # --- تعريف باقي الأدوات ---
        self.vendor_bill_number_edit = QLineEdit()
        self.bill_date_edit = QDateEdit(QDate.currentDate(), calendarPopup=True, displayFormat="yyyy-MM-dd")
        self.due_date_edit = QDateEdit(QDate.currentDate().addDays(30), calendarPopup=True, displayFormat="yyyy-MM-dd")
        self.currency_combo = QComboBox()
        self.payment_term_combo = QComboBox()
        self.is_international_checkbox = QCheckBox("مستفيد دولي؟ (إظهار التكاليف الإضافية)")

        # --- بناء تخطيط الشبكة ---
        header_layout.addWidget(QLabel("نوع المستفيد*:"), 0, 0); header_layout.addWidget(self.payee_type_combo, 0, 1)
        header_layout.addWidget(QLabel("المستفيد*:"), 1, 0); header_layout.addWidget(self.payee_input_stack, 1, 1)
        header_layout.addWidget(QLabel("رقم فاتورة المصدر:"), 2, 0); header_layout.addWidget(self.vendor_bill_number_edit, 2, 1)
        header_layout.addWidget(QLabel("تاريخ الفاتورة*:"), 0, 2); header_layout.addWidget(self.bill_date_edit, 0, 3)
        header_layout.addWidget(QLabel("تاريخ الاستحقاق*:"), 1, 2); header_layout.addWidget(self.due_date_edit, 1, 3)
        header_layout.addWidget(QLabel("العملة*:"), 2, 2); header_layout.addWidget(self.currency_combo, 2, 3)
        header_layout.addWidget(QLabel("شروط الدفع:"), 0, 4); header_layout.addWidget(self.payment_term_combo, 0, 5)
        header_layout.addWidget(self.is_international_checkbox, 1, 4, 1, 2)
        
        main_layout.addWidget(header_group)


        # --- بداية التعديل: إعادة بناء قسم التكاليف الإضافية بالكامل ---
        self.landed_costs_group = QGroupBox("التكاليف الإضافية")
        landed_costs_layout = QGridLayout(self.landed_costs_group)
        
        # حقول الشحن
        self.shipping_fees_spinbox = CustomDoubleSpinBox(); self.shipping_fees_spinbox.setDecimals(2); self.shipping_fees_spinbox.setMaximum(99999999.99)
        self.shipping_account_combo = QComboBox()
        landed_costs_layout.addWidget(QLabel("رسوم الشحن:"), 0, 0); landed_costs_layout.addWidget(self.shipping_fees_spinbox, 0, 1)
        landed_costs_layout.addWidget(QLabel("حساب الشحن:"), 0, 2); landed_costs_layout.addWidget(self.shipping_account_combo, 0, 3)

        # حقول الجمارك
        self.customs_fees_spinbox = CustomDoubleSpinBox(); self.customs_fees_spinbox.setDecimals(2); self.customs_fees_spinbox.setMaximum(99999999.99)
        self.customs_account_combo = QComboBox()
        landed_costs_layout.addWidget(QLabel("رسوم الجمارك:"), 1, 0); landed_costs_layout.addWidget(self.customs_fees_spinbox, 1, 1)
        landed_costs_layout.addWidget(QLabel("حساب الجمارك:"), 1, 2); landed_costs_layout.addWidget(self.customs_account_combo, 1, 3)

        # حقول التأمين
        self.insurance_fees_spinbox = CustomDoubleSpinBox(); self.insurance_fees_spinbox.setDecimals(2); self.insurance_fees_spinbox.setMaximum(99999999.99)
        self.insurance_account_combo = QComboBox()
        landed_costs_layout.addWidget(QLabel("رسوم التأمين:"), 2, 0); landed_costs_layout.addWidget(self.insurance_fees_spinbox, 2, 1)
        landed_costs_layout.addWidget(QLabel("حساب التأمين:"), 2, 2); landed_costs_layout.addWidget(self.insurance_account_combo, 2, 3)

        # حقول الرسوم الأخرى
        self.other_fees_spinbox = CustomDoubleSpinBox(); self.other_fees_spinbox.setDecimals(2); self.other_fees_spinbox.setMaximum(99999999.99)
        self.other_account_combo = QComboBox()
        landed_costs_layout.addWidget(QLabel("رسوم أخرى:"), 3, 0); landed_costs_layout.addWidget(self.other_fees_spinbox, 3, 1)
        landed_costs_layout.addWidget(QLabel("حساب الرسوم الأخرى:"), 3, 2); landed_costs_layout.addWidget(self.other_account_combo, 3, 3)

        # زر تحديث الأسعار
        self.update_costs_button = QPushButton("تحديث أسعار البنود"); self.update_costs_button.setIcon(QIcon.fromTheme("view-refresh"))
        landed_costs_layout.addWidget(self.update_costs_button, 4, 0, 1, 4)
        main_layout.addWidget(self.landed_costs_group)
        self.landed_costs_group.setVisible(False)
        # --- نهاية التعديل ---

        # ... (بقية الواجهة تبقى كما هي) ...
        items_group = QGroupBox("بنود الفاتورة")
        items_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(11)
        self.items_table.setHorizontalHeaderLabels([
            "إجمالي السطر", "المخزن*", "حساب المصروف*", "خصم %", "سعر الوحدة*", 
            "الكمية*", "الوحدة*", "اسم الصنف", "كود الصنف", 
            "ID_Item_Hidden", "ID_UOM_Hidden"
        ])
        
        self.col_line_total = 0
        self.col_warehouse = 1
        self.col_account = 2
        self.col_disc_pct = 3
        self.col_unit_price = 4
        self.col_quantity = 5
        self.col_uom = 6
        self.col_item_name = 7
        self.col_item_code = 8
        self.col_item_id_hidden = 9
        self.col_ref_item_id_hidden = 10 # سيُستخدم الآن لتخزين ID الوحدة
        # --- نهاية التعديل ---

        self.items_table.setColumnHidden(self.col_item_id_hidden, True); self.items_table.setColumnHidden(self.col_ref_item_id_hidden, True)
        header = self.items_table.horizontalHeader(); header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents); header.setSectionResizeMode(self.col_item_name, QHeaderView.ResizeMode.Stretch); header.setSectionResizeMode(self.col_account, QHeaderView.ResizeMode.Stretch)
        items_layout.addWidget(self.items_table)
        item_actions_layout = QHBoxLayout()
        self.add_item_button = QPushButton("إضافة صنف يدويًا"); self.add_item_button.setIcon(QIcon.fromTheme("list-add"))
        self.remove_item_button = QPushButton("حذف الصنف المحدد"); self.remove_item_button.setIcon(QIcon.fromTheme("list-remove"))
        item_actions_layout.addWidget(self.add_item_button); item_actions_layout.addWidget(self.remove_item_button); item_actions_layout.addStretch()
        items_layout.addLayout(item_actions_layout)
        main_layout.addWidget(items_group)
        summary_notes_layout = QHBoxLayout()
        summary_group = QGroupBox("إجماليات الفاتورة")
        summary_form = QFormLayout(summary_group)
        self.subtotal_amount_display = QLineEdit("0.00"); self.subtotal_amount_display.setReadOnly(True)
        self.discount_amount_input = CustomDoubleSpinBox(); self.discount_amount_input.setDecimals(2); self.discount_amount_input.setMaximum(99999999.99)
        # self.tax_amount_display تم حذفه
        self.total_amount_display = QLineEdit("0.00"); self.total_amount_display.setReadOnly(True)
        summary_form.addRow("المجموع الفرعي:", self.subtotal_amount_display)
        summary_form.addRow("الخصم الإجمالي:", self.discount_amount_input)
        # summary_form.addRow("إجمالي الضريبة:", self.tax_amount_display) تم حذف هذا السطر
        summary_form.addRow("<b>الإجمالي العام:</b>", self.total_amount_display)
        summary_notes_layout.addWidget(summary_group)
        notes_group = QGroupBox("ملاحظات وحالة الفاتورة")
        notes_layout = QFormLayout(notes_group)
        self.bill_notes_edit = QTextEdit()
        self.system_bill_number_label = QLabel("سيتم توليده عند الحفظ") # النص الافتراضي
        self.status_label = QLabel("مسودة")
        notes_layout.addRow("رقم الفاتورة (النظام):", self.system_bill_number_label)
        notes_layout.addRow("الحالة:", self.status_label)
        notes_layout.addRow("الملاحظات:", self.bill_notes_edit)
        summary_notes_layout.addWidget(notes_group)
        main_layout.addLayout(summary_notes_layout)
        self.button_box = QDialogButtonBox(); self.save_button = self.button_box.addButton("حفظ", QDialogButtonBox.ButtonRole.AcceptRole); self.approve_button = self.button_box.addButton("حفظ وترحيل", QDialogButtonBox.ButtonRole.ApplyRole); self.close_button = self.button_box.addButton("إغلاق", QDialogButtonBox.ButtonRole.RejectRole)
        main_layout.addWidget(self.button_box)

    def _connect_signals(self):
        self.save_button.clicked.connect(self.save_bill)
        self.approve_button.clicked.connect(self.approve_bill_action)
        self.close_button.clicked.connect(self.reject)
        self.add_item_button.clicked.connect(self.open_item_selection_for_direct_bill)
        self.remove_item_button.clicked.connect(self.remove_selected_item_from_table)
        self.discount_amount_input.valueChanged.connect(self.calculate_overall_totals)
        
        # ربط الإشارات الجديدة
        self.is_international_checkbox.stateChanged.connect(self.toggle_landed_costs_visibility)
        self.update_costs_button.clicked.connect(self._recalculate_landed_costs)
        self.payee_type_combo.currentIndexChanged.connect(self._on_payee_type_changed)
        self.items_table.cellWidget(0, self.col_uom)
        # --- نهاية الإضافة ---
        self.is_international_checkbox.stateChanged.connect(self.toggle_landed_costs_visibility)
        self.update_costs_button.clicked.connect(self._recalculate_landed_costs)
        # --- نهاية إضافة الإشارات الجديدة ---

    def on_warehouse_changed(self, row):
        """
        يتم استدعاؤها عند تغيير المخزن في صف معين بالجدول.
        تقوم بتحديث حساب المصروف/المخزون تلقائيًا.
        """
        warehouse_combo = self.items_table.cellWidget(row, self.col_warehouse)
        account_combo = self.items_table.cellWidget(row, self.col_account)

        if not warehouse_combo or not account_combo:
            return

        warehouse_id = warehouse_combo.currentData()
        if not warehouse_id:
            return

        try:
            # استدعاء الدالة الجديدة من الـ Backend
            account_id = self.purchase_manager.get_account_for_warehouse(warehouse_id)
            if account_id:
                # البحث عن الحساب في القائمة المنسدلة وتحديده
                index = account_combo.findData(account_id)
                if index != -1:
                    account_combo.setCurrentIndex(index)
        except Exception as e:
            print(f"فشل في تحديث الحساب بناءً على المخزن: {e}")

    def on_uom_changed(self, index, row):
        """
        يتم استدعاؤها عند تغيير الوحدة في القائمة المنسدلة لصف معين.
        تقوم بتحديث سعر الوحدة بناءً على الوحدة الجديدة المختارة.
        """
        uom_combo = self.items_table.cellWidget(row, self.col_uom)
        if not uom_combo:
            return

        uom_id = uom_combo.itemData(index)
        item_id = int(self.items_table.item(row, self.col_item_id_hidden).text())

        if not uom_id or not item_id:
            return

        try:
            # جلب سعر الشراء المرتبط بهذه الوحدة
            price_info = self.item_manager.get_purchase_price_for_uom(item_id, uom_id)
            new_price = price_info.get('purchase_price', 0.0) if price_info else 0.0
            
            price_spinbox = self.items_table.cellWidget(row, self.col_unit_price)
            if price_spinbox:
                price_spinbox.setValue(new_price)
            
            # تحديث السعر الأصلي المخزن في الخلية لضمان أن التكاليف الإضافية تُحسب بشكل صحيح
            name_item = self.items_table.item(row, self.col_item_name)
            if name_item:
                name_item.setData(Qt.ItemDataRole.UserRole, new_price)

        except Exception as e:
            QMessageBox.warning(self, "خطأ", f"فشل في تحديث سعر الوحدة: {e}")


    def _on_payee_type_changed(self, index): # <-- دالة جديدة
        """تتحكم في الواجهة التي تظهر للمستخدم بناءً على نوع المستفيد المختار."""
        self.payee_input_stack.setCurrentIndex(index)

    def _populate_landed_cost_accounts(self):
        """
        دالة مساعدة جديدة لملء جميع القوائم المنسدلة الخاصة بحسابات التكاليف.
        """
        try:
            accounts = self.purchase_manager.get_active_expense_or_inventory_accounts()
            account_combos = [
                self.shipping_account_combo,
                self.customs_account_combo,
                self.insurance_account_combo,
                self.other_account_combo
            ]
            for combo in account_combos:
                combo.clear()
                combo.addItem("-- اختر حساب --", None)
                if accounts:
                    for acc in accounts:
                        combo.addItem(f"{acc['account_code']} - {acc['account_name']}", acc['id'])
        except Exception as e:
            QMessageBox.warning(self, "خطأ", f"فشل في تحميل حسابات التكاليف: {e}")



    @pyqtSlot(int)
    def toggle_landed_costs_visibility(self, state):
        """
        تُظهر أو تُخفي قسم التكاليف الإضافية بناءً على مربع الاختيار.
        """
        is_visible = bool(state)
        self.landed_costs_group.setVisible(is_visible)
        # إعادة تعيين القيم إذا تم إخفاء القسم
        if not is_visible:
            self.shipping_fees_spinbox.setValue(0.0)
            self.customs_fees_spinbox.setValue(0.0)
            self.insurance_fees_spinbox.setValue(0.0)
            self.other_fees_spinbox.setValue(0.0)
            self._recalculate_landed_costs() # تحديث الأسعار لإلغاء تأثير التكاليف


    def load_initial_lookups(self):
        try:
            # 1. الموردون
            self.vendors_data = self.purchase_manager.get_active_vendors_for_selection()
            self.vendor_combo.clear()
            self.vendor_combo.addItem("-- اختر موردًا --", None)
            if self.vendors_data:
                for v in self.vendors_data:
                    self.vendor_combo.addItem(v['full_name_company'], v['id'])
            
            # 2. العملاء
            self.customer_combo.clear()
            self.customer_combo.addItem("-- اختر عميلاً --", None)
            customers = self.purchase_manager.get_customers_for_selection()
            if customers:
                for c in customers:
                    self.customer_combo.addItem(c['full_name_company'], c['id'])

            # 3. الحسابات
            self.account_combo.clear()
            self.account_combo.addItem("-- اختر حسابًا --", None)
            accounts = self.purchase_manager.get_sub_accounts_for_po() # يمكن إعادة استخدامها
            if accounts:
                for acc in accounts:
                    self.account_combo.addItem(f"{acc['account_code']} - {acc['account_name']}", acc['id'])
            # --- نهاية التعديل ---
            currencies = self.purchase_manager.get_currencies_for_selection()
            self.currency_combo.clear()
            if currencies:
                for c in currencies: self.currency_combo.addItem(f"{c['currency_code']} - {c['currency_name']}", c['id'])

            payment_terms = self.purchase_manager.get_payment_terms_for_selection()
            self.payment_term_combo.clear()
            self.payment_term_combo.addItem("--", None)
            if payment_terms:
                for pt in payment_terms: self.payment_term_combo.addItem(pt['name'], pt['id'])
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل البيانات", f"فشل تحميل البيانات الأولية: {e}")

    def _load_bill_data(self):
        if not self.current_bill_id: return
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            data = self.purchase_manager.get_vendor_bill_details(self.current_bill_id)
            if not data or not data.get('header'):
                raise ValueError("لم يتم العثور على بيانات الفاتورة.")
            
            header = data['header']
            items = data.get('items', [])
            
            # تحديد حالة النافذة (تعديل مسودة أو تعديل فاتورة مرحّلة)
            self.current_bill_status = header.get('status', 'Draft')
            self.current_bill_type = header.get('bill_type', 'Standard')
            self.is_direct_purchase_mode = (self.current_bill_type == 'DirectPurchase')
            
            if self.current_bill_status == 'Approved':
                self.is_edit_approved_mode = True
                self.setWindowTitle(f"تعديل فاتورة مرحّلة (ID: {self.current_bill_id})")
            else:
                self.setWindowTitle(f"تعديل فاتورة مسودة (ID: {self.current_bill_id})")

            # --- تحميل بيانات رأس الفاتورة في حقول الواجهة ---
            self.system_bill_number_label.setText(header.get('bill_number', ''))
            self.status_label.setText(self.current_bill_status)
            self.vendor_bill_number_edit.setText(header.get('vendor_bill_number', ''))
            self.bill_date_edit.setDate(QDate.fromString(header.get('bill_date', ''), "yyyy-MM-dd"))
            self.due_date_edit.setDate(QDate.fromString(header.get('due_date', ''), "yyyy-MM-dd"))
            self.bill_notes_edit.setPlainText(header.get('notes', ''))

            # ضبط القوائم المنسدلة
            payee_type = header.get('payee_type')
            payee_id = header.get('payee_id')
            
            if payee_type == 'vendor':
                self.payee_type_combo.setCurrentIndex(1)
                idx = self.vendor_combo.findData(payee_id)
                if idx != -1: self.vendor_combo.setCurrentIndex(idx)
            elif payee_type == 'customer':
                self.payee_type_combo.setCurrentIndex(2)
                idx = self.customer_combo.findData(payee_id)
                if idx != -1: self.customer_combo.setCurrentIndex(idx)
            elif payee_type == 'account':
                self.payee_type_combo.setCurrentIndex(3)
                idx = self.account_combo.findData(payee_id)
                if idx != -1: self.account_combo.setCurrentIndex(idx)
            elif payee_type == 'external':
                self.payee_type_combo.setCurrentIndex(4)
                self.external_payee_input.setText(header.get('external_payee_name', ''))
            
            # إذا كانت الفاتورة مربوطة باستلام، لا تسمح بتغيير المستفيد
            if self.linked_grn_ids:
                self.payee_type_combo.setEnabled(False)
                self.payee_input_stack.setEnabled(False)
            # --- نهاية تعديل تحميل بيانات المستفيد ---

            
            currency_idx = self.currency_combo.findData(header.get('currency_id'))
            if currency_idx != -1: self.currency_combo.setCurrentIndex(currency_idx)

            pt_idx = self.payment_term_combo.findData(header.get('payment_term_id'))
            if pt_idx != -1: self.payment_term_combo.setCurrentIndex(pt_idx)

            # --- التحميل الكامل لبيانات التكاليف الإضافية (القيم والحسابات) ---
            has_landed_costs = any(float(header.get(key, 0.0)) > 0 for key in 
                                   ['shipping_fees', 'customs_fees', 'insurance_fees', 'other_taxes_fees'])
            
            if has_landed_costs:
                self.is_international_checkbox.setChecked(True)
                self.shipping_fees_spinbox.setValue(float(header.get('shipping_fees', 0.0)))
                self.customs_fees_spinbox.setValue(float(header.get('customs_fees', 0.0)))
                self.insurance_fees_spinbox.setValue(float(header.get('insurance_fees', 0.0)))
                self.other_fees_spinbox.setValue(float(header.get('other_taxes_fees', 0.0)))

                # ضبط حسابات التكاليف
                ship_acc_idx = self.shipping_account_combo.findData(header.get('shipping_account_id'))
                if ship_acc_idx != -1: self.shipping_account_combo.setCurrentIndex(ship_acc_idx)

                customs_acc_idx = self.customs_account_combo.findData(header.get('customs_account_id'))
                if customs_acc_idx != -1: self.customs_account_combo.setCurrentIndex(customs_acc_idx)
                
                ins_acc_idx = self.insurance_account_combo.findData(header.get('insurance_account_id'))
                if ins_acc_idx != -1: self.insurance_account_combo.setCurrentIndex(ins_acc_idx)

                other_acc_idx = self.other_account_combo.findData(header.get('other_taxes_account_id'))
                if other_acc_idx != -1: self.other_account_combo.setCurrentIndex(other_acc_idx)

            self.discount_amount_input.setValue(float(header.get('discount_amount', 0.0)))

            # --- تحميل بنود الفاتورة في الجدول ---
            self._populate_items_table(items)
            
        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ", f"فشل تحميل بيانات الفاتورة: {e}")
            self.reject()
        finally:
            self.setCursor(Qt.CursorShape.ArrowCursor)


    def _load_from_grns(self):
        if not self.linked_grn_ids: return
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            # جلب تفاصيل أول مستند استلام لتحديد المستفيد
            first_grn_details = self.purchase_manager.get_goods_receipt_details(self.linked_grn_ids[0])
            if not first_grn_details or not first_grn_details.get('header'):
                raise ValueError("لا يمكن تحميل بيانات مستند الاستلام.")
            
            header = first_grn_details['header']
            
            # --- بداية تعديل سحب بيانات المستفيد من مستند الاستلام ---
            payee_type = header.get('payee_type')
            payee_id = header.get('payee_id')
            
            if payee_type == 'vendor':
                self.payee_type_combo.setCurrentIndex(1)
                idx = self.vendor_combo.findData(payee_id)
                if idx != -1: self.vendor_combo.setCurrentIndex(idx)
            elif payee_type == 'customer':
                self.payee_type_combo.setCurrentIndex(2)
                idx = self.customer_combo.findData(payee_id)
                if idx != -1: self.customer_combo.setCurrentIndex(idx)
            elif payee_type == 'account':
                self.payee_type_combo.setCurrentIndex(3)
                idx = self.account_combo.findData(payee_id)
                if idx != -1: self.account_combo.setCurrentIndex(idx)
            elif payee_type == 'external':
                self.payee_type_combo.setCurrentIndex(4)
                self.external_payee_input.setText(header.get('external_payee_name', ''))
            
            # تعطيل حقول المستفيد لأنها موروثة من مستند الاستلام ولا يمكن تغييرها
            self.payee_type_combo.setEnabled(False)
            self.payee_input_stack.setEnabled(False)
            # --- نهاية التعديل ---
            
            # جلب البنود القابلة للفوترة من كل مستندات الاستلام المحددة
            items_to_bill = self.purchase_manager.get_items_from_multiple_grns(self.linked_grn_ids)
            self._populate_items_table(items_to_bill)
        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ", f"فشل تحميل البيانات من مستندات الاستلام: {e}")
            self.reject()
        finally:
            self.setCursor(Qt.CursorShape.ArrowCursor)
    
    def _prepare_new_direct_bill(self):
        try:
            # --- تعديل: جلب الرقم الجديد وعرضه فورًا ---
            new_bill_number = self.purchase_manager.generate_vendor_bill_system_number()
            self.system_bill_number_label.setText(new_bill_number)
        except Exception as e:
            QMessageBox.warning(self, "خطأ", f"فشل في توليد رقم الفاتورة: {e}")
            self.system_bill_number_label.setText("خطأ!")

        self.status_label.setText("مسودة")
        self.vendor_combo.setEnabled(True)
        self.items_table.setRowCount(0)
        self.calculate_overall_totals()
        
    def _populate_items_table(self, items_data):
        """
        تقوم بمسح الجدول ثم إضافة كل البنود من البيانات المستلمة.
        """
        self.items_table.setRowCount(0)
        for item_data_row in items_data:
            self._add_item_to_table(item_data_row, calculate_totals=False)
        self.calculate_overall_totals()

    def _add_item_to_table(self, item_data_row, calculate_totals=True):
        """
        (دالة معدلة - المرحلة 3)
        تضيف صفًا إلى الجدول مع قائمة منسدلة تفاعلية للوحدات.
        """
        self.items_table.blockSignals(True)
        
        row = self.items_table.rowCount()
        self.items_table.insertRow(row)

        warehouses = self.purchase_manager.get_active_warehouses_for_selection()
        accounts = self.purchase_manager.get_active_expense_or_inventory_accounts()

        item_id = item_data_row.get('item_id')
        self.items_table.setItem(row, self.col_item_id_hidden, QTableWidgetItem(str(item_id)))
        # استخدام العمود المخفي الثاني لتخزين ID المرجع الأصلي (من GRN مثلاً)
        ref_item_id = item_data_row.get('goods_receipt_note_item_id') or item_data_row.get('vendor_bill_item_id')
        self.items_table.setItem(row, self.col_ref_item_id_hidden, QTableWidgetItem(str(ref_item_id) if ref_item_id else ''))

        self.items_table.setItem(row, self.col_item_code, QTableWidgetItem(item_data_row.get('item_code', '')))
        
        name_item = QTableWidgetItem(item_data_row.get('item_name', item_data_row.get('description', '')))
        original_price = float(item_data_row.get('price_in_selected_unit', item_data_row.get('unit_price', 0.0)))
        name_item.setData(Qt.ItemDataRole.UserRole, original_price)
        self.items_table.setItem(row, self.col_item_name, name_item)
        
        for col in [self.col_item_code, self.col_item_name]:
            if self.items_table.item(row, col):
                self.items_table.item(row, col).setFlags(self.items_table.item(row, col).flags() & ~Qt.ItemFlag.ItemIsEditable)

        # --- بداية التعديل (المرحلة 3): إنشاء قائمة وحدات تفاعلية ---
        uom_combo = QComboBox()
        try:
            uoms = self.item_manager.get_units_for_item(item_id)
            if uoms:
                for uom in uoms:
                    uom_combo.addItem(uom['name'], uom['id'])
        except Exception as e:
            print(f"Could not load UoMs for item {item_id}: {e}")
        
        # ربط الإشارة بالتحديث التلقائي للسعر
        uom_combo.currentIndexChanged.connect(lambda index, r=row: self.on_uom_changed(index, r))
        self.items_table.setCellWidget(row, self.col_uom, uom_combo)
        
        # تعيين الوحدة الافتراضية إذا كانت متوفرة
        default_uom_id = item_data_row.get('unit_of_measure_id')
        if default_uom_id:
            idx = uom_combo.findData(default_uom_id)
            if idx != -1: uom_combo.setCurrentIndex(idx)
        # --- نهاية التعديل ---

        warehouse_combo = QComboBox()
        if warehouses:
            for wh in warehouses: warehouse_combo.addItem(f"{wh['name']}", wh['id'])
        
        # ▼▼▼ بداية التعديل ▼▼▼
        # 1. ربط إشارة تغيير المخزن بالدالة الجديدة
        warehouse_combo.currentIndexChanged.connect(lambda index, r=row: self.on_warehouse_changed(r))
        self.items_table.setCellWidget(row, self.col_warehouse, warehouse_combo)
        
        if item_data_row.get('warehouse_id'):
            idx = warehouse_combo.findData(item_data_row['warehouse_id'])
            if idx != -1: warehouse_combo.setCurrentIndex(idx)
        
        warehouse_combo.setEnabled(self.is_direct_purchase_mode)

        account_combo = QComboBox()
        if accounts:
            for acc in accounts: account_combo.addItem(f"{acc['account_code']} - {acc['account_name']}", acc['id'])
        self.items_table.setCellWidget(row, self.col_account, account_combo)

        # 2. استدعاء الدالة يدويًا لأول مرة لضبط الحساب الافتراضي بناءً على المخزن المحدد
        self.on_warehouse_changed(row) 
        # --- بداية التعديل (المرحلة 3): استخدام الاسم الجديد للكمية والسعر ---
        qty_spin = CustomDoubleSpinBox(); qty_spin.setRange(0.001, 9999999.0); qty_spin.setDecimals(3)
        qty_spin.setValue(float(item_data_row.get('quantity_in_selected_unit', item_data_row.get('quantity', 1.0))))
        qty_spin.valueChanged.connect(lambda: self.update_line_total())
        self.items_table.setCellWidget(row, self.col_quantity, qty_spin)

        price_spin = CustomDoubleSpinBox(); price_spin.setRange(0.00, 99999999.99); price_spin.setDecimals(2)
        price_spin.setValue(original_price)
        price_spin.valueChanged.connect(lambda: self.update_line_total())
        self.items_table.setCellWidget(row, self.col_unit_price, price_spin)
        # --- نهاية التعديل ---

        disc_spin = CustomDoubleSpinBox(); disc_spin.setRange(0.00, 100.00); disc_spin.setDecimals(2)
        disc_spin.setValue(float(item_data_row.get('discount_percentage', 0.0)))
        disc_spin.valueChanged.connect(lambda: self.update_line_total())
        self.items_table.setCellWidget(row, self.col_disc_pct, disc_spin)
       
        self.items_table.blockSignals(False)
        self.update_line_total(row)
        if calculate_totals:
            self.calculate_overall_totals()

    def _recalculate_landed_costs(self):
        items_for_dist = []
        for r in range(self.items_table.rowCount()):
            # --- قراءة السعر الأصلي المحفوظ (لا تغيير هنا) ---
            name_item = self.items_table.item(r, self.col_item_name)
            base_price = name_item.data(Qt.ItemDataRole.UserRole)
            if base_price is None:
                base_price = self.items_table.cellWidget(r, self.col_unit_price).value()
            
            # ▼▼▼ بداية التعديل: استخدام أسماء الحقول الصحيحة ▼▼▼
            items_for_dist.append({
                'quantity_in_selected_unit': self.items_table.cellWidget(r, self.col_quantity).value(),
                'price_in_selected_unit': base_price # استخدام السعر الأصلي دائمًا للحساب
            })
            # ▲▲▲ نهاية التعديل ▲▲▲
        
        landed_costs = {
            'shipping_fees': self.shipping_fees_spinbox.value(),
            'customs_fees': self.customs_fees_spinbox.value(),
            'insurance_fees': self.insurance_fees_spinbox.value(),
            'other_taxes_fees': self.other_fees_spinbox.value()
        }
        
        # استدعاء الدالة المنطقية بالبيانات الصحيحة الآن
        updated_items = self.purchase_manager._distribute_landed_costs(items_for_dist, landed_costs)

        self.items_table.blockSignals(True)
        for row, item in enumerate(updated_items):
            price_spinbox = self.items_table.cellWidget(row, self.col_unit_price)
            # تحديث القيمة الظاهرة في حقل سعر الوحدة
            price_spinbox.setValue(item.get('landed_unit_cost', item.get('price_in_selected_unit', 0.0)))
        self.items_table.blockSignals(False)
        self.calculate_overall_totals()

    def update_line_total(self, row=None):
        if row is None:
            sender = self.sender()
            if sender:
                for r in range(self.items_table.rowCount()):
                    for c in range(self.items_table.columnCount()):
                        if self.items_table.cellWidget(r, c) == sender:
                            row = r; break
                    if row is not None: break
        if row is None: return

        try:
            qty = self.items_table.cellWidget(row, self.col_quantity).value()
            price = self.items_table.cellWidget(row, self.col_unit_price).value()
            disc_pct = self.items_table.cellWidget(row, self.col_disc_pct).value()
            tax_pct = 0.0 # الضريبة دائمًا صفر
            calcs = self.purchase_manager._calculate_item_line_totals(qty, price, disc_pct, tax_pct)
            total_item = self.items_table.item(row, self.col_line_total)
            if not total_item:
                total_item = QTableWidgetItem()
                self.items_table.setItem(row, self.col_line_total, total_item)
            total_item.setText(self.format_number(calcs['total_line_amount']))

            total_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            total_item.setFlags(total_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        except Exception as e:
            print(f"Error updating line total for row {row}: {e}")
        self.calculate_overall_totals()

    def calculate_overall_totals(self):
        subtotal = 0.0
        # تم حذف tax_total
        for row in range(self.items_table.rowCount()):
            try:
                qty = self.items_table.cellWidget(row, self.col_quantity).value()
                price = self.items_table.cellWidget(row, self.col_unit_price).value()
                disc_pct = self.items_table.cellWidget(row, self.col_disc_pct).value()
                tax_pct = 0.0 # الضريبة دائمًا صفر
                calcs = self.purchase_manager._calculate_item_line_totals(qty, price, disc_pct, tax_pct)
                subtotal += calcs['subtotal_after_discount']
                # تم حذف tax_total += calcs['tax_amount']
            except Exception: continue

        self.subtotal_amount_display.setText(self.format_number(subtotal))
        grand_total = subtotal - self.discount_amount_input.value()
        self.total_amount_display.setText(self.format_number(grand_total))

    def open_item_selection_for_direct_bill(self):
        dialog = ItemSelectionDialog(self.purchase_manager, self, multi_select=True)
        if dialog.exec():
            # احصل على قائمة الأصناف المحددة مرة واحدة
            selected_items = dialog.get_selected_items()
            if not selected_items:
                return # لا تفعل شيئًا إذا لم يتم تحديد أي صنف

            # قم بالمرور على كل صنف محدد وأضفه إلى الجدول
            for item_data in selected_items:
                item_dict_to_add = {
                    'item_id': item_data.get('id'), 
                    'item_code': item_data.get('item_code'), 
                    'item_name': item_data.get('name_ar'), 
                    'unit_of_measure_name': item_data.get('unit_name'), 
                    'unit_price': item_data.get('default_purchase_price', 0.0), 
                    'quantity': 1.0
                }
                # استدعِ الدالة التي تضيف صفًا واحدًا فقط، وليس التي تمسح الجدول بأكمله
                # calculate_totals=False لمنع إعادة حساب الإجمالي بعد إضافة كل صنف
                self._add_item_to_table(item_dict_to_add, calculate_totals=False)

            # بعد إضافة كل الأصناف، قم بحساب الإجماليات مرة واحدة في النهاية لتحسين الأداء
            self.calculate_overall_totals()
    def remove_selected_item_from_table(self):
        current_row = self.items_table.currentRow()
        if current_row >= 0:
            self.items_table.removeRow(current_row); self.calculate_overall_totals()
        else: QMessageBox.warning(self, "تنبيه", "الرجاء تحديد صف لحذفه.")

    def _apply_dialog_permissions_and_state(self):
        can_edit = SessionManager.has_permission(self.PERMISSION_EDIT_BILL)
        can_approve = SessionManager.has_permission(self.PERMISSION_APPROVE_BILL)
        is_editable = (self.current_bill_status == 'Draft' or self.is_edit_approved_mode) and can_edit

        for widget in [self.vendor_bill_number_edit, self.bill_date_edit, self.due_date_edit, self.currency_combo, self.payment_term_combo, self.bill_notes_edit, self.discount_amount_input] + self.landed_costs_group.findChildren(CustomDoubleSpinBox):
            widget.setEnabled(is_editable)

        self.vendor_combo.setEnabled(is_editable and not self.linked_grn_ids)
        self.items_table.setEnabled(is_editable)
        self.add_item_button.setEnabled(is_editable and self.is_direct_purchase_mode)
        self.remove_item_button.setEnabled(is_editable)
        
        if self.is_edit_approved_mode:
            self.save_button.setText("حفظ التعديلات"); self.approve_button.setText("حفظ وترحيل التعديلات")
            self.save_button.setEnabled(False) # No draft saving for an approved bill edit
            self.approve_button.setEnabled(can_edit and can_approve)
        else:
            self.save_button.setText("حفظ كمسودة"); self.approve_button.setText("حفظ وترحيل")
            self.save_button.setEnabled(is_editable)
            self.approve_button.setEnabled(is_editable and can_approve)



    def _collect_data_for_save(self):
        """
        (النسخة المعدلة - المرحلة 3)
        تجمع كل البيانات من حقول الواجهة وتجهزها للإرسال إلى الطبقة المنطقية،
        مع قراءة الوحدة المختارة من القائمة المنسدلة لكل بند.
        """
        header_data = {
            'payee_type': None,
            'payee_id': None,
            'external_payee_name': None
        }
        
        # --- 1. تجميع بيانات المستفيد (لا تغيير هنا) ---
        payee_type_index = self.payee_type_combo.currentIndex()
        if payee_type_index == 1:
            header_data['payee_type'] = 'vendor'
            header_data['payee_id'] = self.vendor_combo.currentData()
        elif payee_type_index == 2:
            header_data['payee_type'] = 'customer'
            header_data['payee_id'] = self.customer_combo.currentData()
        elif payee_type_index == 3:
            header_data['payee_type'] = 'account'
            header_data['payee_id'] = self.account_combo.currentData()
        elif payee_type_index == 4:
            header_data['payee_type'] = 'external'
            header_data['external_payee_name'] = self.external_payee_input.text().strip()
        
        if not header_data.get('payee_type'):
            QMessageBox.warning(self, "بيانات ناقصة", "يجب اختيار نوع المستفيد."); return None, None
        if header_data['payee_type'] != 'external' and not header_data.get('payee_id'):
            QMessageBox.warning(self, "بيانات ناقصة", "يجب اختيار المستفيد."); return None, None

        # --- 2. تجميع باقي بيانات الرأس (لا تغيير هنا) ---
        vendor_bill_no = self.vendor_bill_number_edit.text().strip()
        header_data.update({
            'vendor_bill_number': vendor_bill_no if vendor_bill_no else None,
            'bill_date': self.bill_date_edit.date().toString("yyyy-MM-dd"),
            'due_date': self.due_date_edit.date().toString("yyyy-MM-dd"),
            'currency_id': self.currency_combo.currentData(),
            'payment_term_id': self.payment_term_combo.currentData(),
            'notes': self.bill_notes_edit.toPlainText().strip(),
            'bill_type': self.current_bill_type,
            'discount_amount': self.discount_amount_input.value(),
            'grn_ids': self.linked_grn_ids,
            'shipping_fees': self.shipping_fees_spinbox.value(),
            'shipping_account_id': self.shipping_account_combo.currentData(),
            'customs_fees': self.customs_fees_spinbox.value(),
            'customs_account_id': self.customs_account_combo.currentData(),
            'insurance_fees': self.insurance_fees_spinbox.value(),
            'insurance_account_id': self.insurance_account_combo.currentData(),
            'other_taxes_fees': self.other_fees_spinbox.value(),
            'other_taxes_account_id': self.other_account_combo.currentData()
        })

        # --- 3. تجميع بيانات البنود (مع التعديلات المطلوبة) ---
        items_data = []
        for row in range(self.items_table.rowCount()):
            item_id_item = self.items_table.item(row, self.col_item_id_hidden)
            if not item_id_item or not item_id_item.text(): continue
            item_id = int(item_id_item.text())

            qty_w = self.items_table.cellWidget(row, self.col_quantity)
            price_w = self.items_table.cellWidget(row, self.col_unit_price)
            disc_w = self.items_table.cellWidget(row, self.col_disc_pct)
            account_w = self.items_table.cellWidget(row, self.col_account)
            warehouse_w = self.items_table.cellWidget(row, self.col_warehouse)
            
            # --- بداية التعديل (المرحلة 3): قراءة الوحدة من القائمة المنسدلة ---
            uom_w = self.items_table.cellWidget(row, self.col_uom)
            uom_id = uom_w.currentData() if uom_w else None
            # --- نهاية التعديل ---

            if not (qty_w and price_w and disc_w and account_w and warehouse_w and uom_id) or qty_w.value() <= 0: continue
            
            account_id = account_w.currentData()
            if not account_id:
                QMessageBox.warning(self, "بيانات ناقصة", f"الرجاء تحديد حساب للبند '{self.items_table.item(row, self.col_item_name).text()}' في الصف {row + 1}.")
                return None, None
                
            ref_item_id_item = self.items_table.item(row, self.col_ref_item_id_hidden)
            ref_item_id = int(ref_item_id_item.text()) if ref_item_id_item and ref_item_id_item.text().isdigit() else None
            
            calcs = self.purchase_manager._calculate_item_line_totals(qty_w.value(), price_w.value(), disc_w.value(), 0.0)
            
            # --- بداية التعديل (المرحلة 3): تجهيز القاموس بالأسماء الجديدة ---
            item_dict = {
                'item_id': item_id,
                'description': self.items_table.item(row, self.col_item_name).text(),
                'quantity_in_selected_unit': qty_w.value(),
                'unit_of_measure_id': uom_id,
                'price_in_selected_unit': price_w.value(),
                'account_id': account_id,
                'warehouse_id': warehouse_w.currentData() if self.is_direct_purchase_mode else None,
                'goods_receipt_note_item_id': ref_item_id if self.current_bill_type == 'Standard' else None,
                'purchase_order_item_id': None,
                'discount_percentage': disc_w.value(),
                'discount_amount': calcs['discount_amount'],
                'tax_rate': 0.0, 'tax_amount': 0.0,
                'subtotal': calcs['subtotal_after_discount'],
                'total_line_amount': calcs['total_line_amount']
            }
            items_data.append(item_dict)
            # --- نهاية التعديل ---
        
        if not items_data:
            QMessageBox.warning(self, "بيانات ناقصة", "يجب إضافة بند واحد على الأقل."); return None, None
                
        return header_data, items_data

    @pyqtSlot()
    def save_bill(self):
        header_data, items_data = self._collect_data_for_save()
        if header_data is None: return

        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            if self.is_edit_approved_mode:
                QMessageBox.information(self, "تنبيه", "لا يمكن حفظ فاتورة مرحّلة كمسودة. استخدم زر 'حفظ وترحيل التعديلات' لتطبيق التغييرات.")
                return

            if self.current_bill_id:
                success, message = self.purchase_manager.update_vendor_bill(self.current_bill_id, header_data, items_data, self.user_id)
            else:
                bill_id, message = self.purchase_manager.add_vendor_bill(header_data, items_data, self.user_id)
                success = bool(bill_id)
                if success: self.current_bill_id = bill_id
            
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.bill_saved_or_approved_signal.emit(self.current_bill_id)
                self.accept()
            else:
                QMessageBox.critical(self, "فشل", message)
        except (ValidationError, DatabaseError, WorkflowError) as e:
            QMessageBox.critical(self, "خطأ في البيانات", str(e))
        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ غير متوقع", f"حدث خطأ: {e}")
        finally:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    @pyqtSlot()
    def approve_bill_action(self):
        header_data, items_data = self._collect_data_for_save()
        if header_data is None: return
        
        confirm_msg = "هل أنت متأكد من ترحيل هذه الفاتورة؟ سيتم إنشاء القيود اللازمة."
        if self.is_edit_approved_mode:
            confirm_msg = "هل أنت متأكد من ترحيل التعديلات؟\nسيتم إنشاء قيود عكسية للعملية السابقة ثم قيود جديدة."
        
        if QMessageBox.question(self, "تأكيد الترحيل", confirm_msg) == QMessageBox.StandardButton.No:
            return

        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            if self.is_edit_approved_mode:
                success, message = self.purchase_manager.update_approved_vendor_bill(self.current_bill_id, header_data, items_data, self.user_id)
            else:
                if not self.current_bill_id:
                    bill_id, _ = self.purchase_manager.add_vendor_bill(header_data, items_data, self.user_id)
                    if not bill_id: raise WorkflowError("فشل حفظ الفاتورة الأولية قبل الترحيل.")
                    self.current_bill_id = bill_id
                
                success, message = self.purchase_manager.approve_vendor_bill(self.current_bill_id, self.user_id)

            if success:
                QMessageBox.information(self, "نجاح", message)
                self.bill_saved_or_approved_signal.emit(self.current_bill_id)
                self.accept()
            else:
                QMessageBox.critical(self, "فشل", message)
        except (ValidationError, DatabaseError, WorkflowError) as e:
            QMessageBox.critical(self, "خطأ في الترحيل", str(e))
        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ غير متوقع", f"حدث خطأ أثناء الترحيل: {e}")
        finally:
            self.setCursor(Qt.CursorShape.ArrowCursor)

# --- MAIN WIDGET FOR VENDOR BILLS ---
class VendorBillWidget(QWidget):
    PERMISSION_VIEW_GRN = "purchases.grn.view"; PERMISSION_VIEW_BILL = "purchases.bill.view"
    PERMISSION_CREATE_BILL = "purchases.bill.create"; PERMISSION_EDIT_BILL = "purchases.bill.edit"
    PERMISSION_CANCEL_BILL = "purchases.bill.cancel"
    PERMISSION_APPROVE_BILL = "purchases.bill.approve"


    def __init__(self, parent=None):
        super().__init__(parent)
        self.purchase_manager = PurchaseManager()
        self.user_id = SessionManager.get_current_user_id()
        self.setWindowTitle("فواتير الموردين")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        
        self._init_ui()
        self._connect_signals()
        self._apply_permissions_to_main_widget()
        self._load_bill_filter_data() # <<< أضف هذا السطر
        self._on_tab_changed(self.tab_widget.currentIndex())

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        
        toolbar_layout = QHBoxLayout()
        self.btn_bill_from_grn = QPushButton("إنشاء فاتورة من استلام"); self.btn_bill_from_grn.setIcon(QIcon.fromTheme("document-new"))
        self.btn_direct_bill = QPushButton("فاتورة مباشرة جديدة"); self.btn_direct_bill.setIcon(QIcon.fromTheme("document-new"))
        self.btn_view_edit_bill = QPushButton("عرض / تعديل"); self.btn_view_edit_bill.setIcon(QIcon.fromTheme("document-edit"))
        self.btn_approve_bill = QPushButton("اعتماد المحدد"); self.btn_approve_bill.setIcon(QIcon.fromTheme("dialog-ok-apply"))

        self.btn_print_bill = QPushButton("طباعة"); self.btn_print_bill.setIcon(QIcon.fromTheme("document-print"))
        self.btn_cancel_bill = QPushButton("إلغاء المحدد"); self.btn_cancel_bill.setIcon(QIcon.fromTheme("dialog-cancel"))
        
        toolbar_layout.addWidget(self.btn_bill_from_grn)
        toolbar_layout.addWidget(self.btn_direct_bill)
        toolbar_layout.addStretch()
        toolbar_layout.addWidget(self.btn_view_edit_bill)
        toolbar_layout.addWidget(self.btn_print_bill)
        toolbar_layout.addWidget(self.btn_approve_bill) # <-- إضافة الزر هنا

        toolbar_layout.addWidget(self.btn_cancel_bill)
        main_layout.addLayout(toolbar_layout)

        self.tab_widget = QTabWidget()
        
        self.grn_for_billing_tab = QWidget()
        grn_layout = QVBoxLayout(self.grn_for_billing_tab)
        self.btn_filter_grn = QPushButton("فلترة وفرز مستندات الاستلام"); self.btn_filter_grn.setIcon(QIcon.fromTheme("edit-find"))
        grn_layout.addWidget(self.btn_filter_grn, 0, Qt.AlignmentFlag.AlignLeft)
        self.grn_table = QTableWidget()
        self.grn_table.setColumnCount(6)
        self.grn_table.setHorizontalHeaderLabels(["المورد", "أمر الشراء", "تاريخ الاستلام", "المخزن", "رقم الاستلام", "ID"])
        self.grn_table.setColumnHidden(5, True)
        self._setup_table_properties(self.grn_table)
        self.grn_table.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        grn_layout.addWidget(self.grn_table)
        self.tab_widget.addTab(self.grn_for_billing_tab, "مستندات استلام للفوترة")

        self.all_bills_tab = self._create_all_bills_tab()
        self.vendor_bills_table = self.all_bills_tab.findChild(QTableWidget)
        self.tab_widget.addTab(self.all_bills_tab, "جميع فواتير الموردين")
        
        main_layout.addWidget(self.tab_widget)



    def _create_all_bills_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        filter_group = QGroupBox("البحث والفلترة")
        filter_layout = QGridLayout(filter_group)
        
        # <<< بداية التعديل: استخدام ComboBox مع Completer للبحث الديناميكي >>>
        self.bill_search_payee_combo = QComboBox()
        self.bill_search_payee_combo.setEditable(True)
        self.bill_search_payee_combo.setPlaceholderText("اكتب للبحث عن مستفيد...")
        self.bill_payee_completer = QCompleter(self)
        self.bill_payee_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.bill_payee_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.bill_search_payee_combo.setCompleter(self.bill_payee_completer)
        self.bill_payee_model = QStringListModel(self)
        self.bill_payee_completer.setModel(self.bill_payee_model)
        # <<< نهاية التعديل >>>

        self.bill_status_combo = QComboBox(); self.bill_status_combo.addItems(["الكل", "Draft", "Approved", "Paid", "Partially Paid", "Cancelled"])
        self.bill_type_combo = QComboBox(); self.bill_type_combo.addItems(["الكل", "Standard", "DirectPurchase"])
        self.bill_from_date = QDateEdit(QDate.currentDate().addMonths(-3), calendarPopup=True, displayFormat="yyyy-MM-dd")
        self.bill_to_date = QDateEdit(QDate.currentDate(), calendarPopup=True, displayFormat="yyyy-MM-dd")
        self.bill_search_btn = QPushButton("بحث"); self.bill_search_btn.setIcon(QIcon.fromTheme("edit-find"))

        filter_layout.addWidget(QLabel("المستفيد:"), 0, 0); filter_layout.addWidget(self.bill_search_payee_combo, 0, 1)
        filter_layout.addWidget(QLabel("الحالة:"), 0, 2); filter_layout.addWidget(self.bill_status_combo, 0, 3)
        filter_layout.addWidget(QLabel("النوع:"), 0, 4); filter_layout.addWidget(self.bill_type_combo, 0, 5)
        filter_layout.addWidget(QLabel("من:"), 1, 0); filter_layout.addWidget(self.bill_from_date, 1, 1)
        filter_layout.addWidget(QLabel("إلى:"), 1, 2); filter_layout.addWidget(self.bill_to_date, 1, 3)
        filter_layout.addWidget(self.bill_search_btn, 1, 4, 1, 2)
        layout.addWidget(filter_group)

        table = QTableWidget()
        table.setColumnCount(9)
        table.setHorizontalHeaderLabels(["الحالة", "النوع", "الإجمالي", "العملة", "تاريخ الاستحقاق", "تاريخ الفاتورة", "المستفيد", "رقم فاتورة المصدر", "ID"])
        table.setColumnHidden(8, True)
        self._setup_table_properties(table)
        layout.addWidget(table)
        return tab

    def _setup_table_properties(self, table: QTableWidget):
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)
        table.setAlternatingRowColors(True)
        table.doubleClicked.connect(self.handle_table_double_click)


    def _connect_signals(self):
        self.btn_bill_from_grn.clicked.connect(self.create_bill_from_selected_grn)
        self.btn_direct_bill.clicked.connect(self.create_direct_purchase_bill)
        self.btn_view_edit_bill.clicked.connect(self.view_edit_selected_bill)
        self.btn_print_bill.clicked.connect(self.print_selected_bill)
        self.btn_cancel_bill.clicked.connect(self.cancel_selected_bill)
        self.tab_widget.currentChanged.connect(self._on_tab_changed)
        self.btn_filter_grn.clicked.connect(self.open_grn_filter_dialog)
        self.bill_search_btn.clicked.connect(self.load_all_vendor_bills)
        self.btn_approve_bill.clicked.connect(self.approve_selected_bill)
        self.grn_table.selectionModel().selectionChanged.connect(self._update_action_buttons_state)
        self.vendor_bills_table.selectionModel().selectionChanged.connect(self._update_action_buttons_state)


    def _apply_permissions_to_main_widget(self):
        self.btn_bill_from_grn.setEnabled(SessionManager.has_permission(self.PERMISSION_CREATE_BILL) and SessionManager.has_permission(self.PERMISSION_VIEW_GRN))
        self.btn_direct_bill.setEnabled(SessionManager.has_permission(self.PERMISSION_CREATE_BILL))
        can_view_bills = SessionManager.has_permission(self.PERMISSION_VIEW_BILL)
        self.btn_view_edit_bill.setEnabled(can_view_bills)
        self.btn_print_bill.setEnabled(can_view_bills)
        self.btn_cancel_bill.setEnabled(can_view_bills and SessionManager.has_permission(self.PERMISSION_CANCEL_BILL))
        self.tab_widget.setTabVisible(0, SessionManager.has_permission(self.PERMISSION_VIEW_GRN))
        self.tab_widget.setTabVisible(1, SessionManager.has_permission(self.PERMISSION_VIEW_BILL))

    
    def _load_bill_filter_data(self):
        """تحمل أسماء المستفيدين لفلتر الفواتير."""
        try:
            payee_names = self.purchase_manager.get_all_payee_names_for_filter()
            self.bill_payee_model.setStringList(payee_names)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة المستفيدين للفلترة: {e}")


    @pyqtSlot(int)
    def _on_tab_changed(self, index):
        if index == 0: self.load_grns_for_billing()
        elif index == 1: self.load_all_vendor_bills()
        
    @pyqtSlot()
    def open_grn_filter_dialog(self):
        dialog = GRNFilterDialog(self.purchase_manager, self)
        if dialog.exec():
            filters = dialog.get_filters()
            self.load_grns_for_billing(filters)
    @pyqtSlot()
    def _update_action_buttons_state(self):
        """
        تُحدّث حالة أزرار الإجراءات (تفعيل/تعطيل) بناءً على التبويب الحالي والصف المحدد.
        """
        # تحديد التبويب النشط حاليًا
        current_tab_index = self.tab_widget.currentIndex()
        
        # التحقق مما إذا كان هناك تحديد في الجداول
        grn_is_selected = self.grn_table.selectionModel().hasSelection()
        bill_is_selected = self.vendor_bills_table.selectionModel().hasSelection()

        # تعيين قيم افتراضية (تعطيل الكل)
        can_create_from_grn = False
        can_view_edit = False
        can_print = False
        can_approve = False
        can_cancel = False

        # المنطق الخاص بتبويب "مستندات استلام للفوترة"
        if current_tab_index == 0:
            can_create_from_grn = grn_is_selected and SessionManager.has_permission(self.PERMISSION_CREATE_BILL)

        # المنطق الخاص بتبويب "جميع فواتير الموردين"
        elif current_tab_index == 1:
            if bill_is_selected:
                bill_id, status = self._get_selected_bill_id_and_status()
                if bill_id and status:
                    status = status.lower()
                    # يمكن عرض أو تعديل أي فاتورة محددة
                    can_view_edit = SessionManager.has_permission(self.PERMISSION_VIEW_BILL)
                    # يمكن طباعة أي فاتورة غير ملغاة
                    can_print = status != 'cancelled'
                    # يمكن اعتماد الفاتورة فقط إذا كانت "مسودة"
                    can_approve = (status == 'draft' and SessionManager.has_permission(self.PERMISSION_APPROVE_BILL))
                    # يمكن إلغاء الفاتورة إذا كانت "مسودة" أو "معتمدة"
                    can_cancel = (status in ['draft', 'approved'] and SessionManager.has_permission(self.PERMISSION_CANCEL_BILL))

        # تطبيق الحالات على الأزرار
        self.btn_bill_from_grn.setEnabled(can_create_from_grn)
        self.btn_view_edit_bill.setEnabled(can_view_edit)
        self.btn_print_bill.setEnabled(can_print)
        self.btn_approve_bill.setEnabled(can_approve)
        self.btn_cancel_bill.setEnabled(can_cancel)

    def load_grns_for_billing(self, filters=None):
        if not SessionManager.has_permission(self.PERMISSION_VIEW_GRN): self.grn_table.setRowCount(0); return
        try:
            grns_data = self.purchase_manager.get_approved_goods_receipts_not_fully_billed(filters)
            self.grn_table.setRowCount(0)
            for grn in grns_data:
                row = self.grn_table.rowCount(); self.grn_table.insertRow(row)
                self.grn_table.setItem(row, 5, QTableWidgetItem(str(grn['id'])))
                self.grn_table.setItem(row, 4, QTableWidgetItem(grn['grn_number']))
                self.grn_table.setItem(row, 3, QTableWidgetItem(grn['warehouse_name']))
                self.grn_table.setItem(row, 2, QTableWidgetItem(grn['receipt_date']))
                self.grn_table.setItem(row, 1, QTableWidgetItem(grn.get('po_number', 'N/A')))
                self.grn_table.setItem(row, 0, QTableWidgetItem(grn['payee_name']))
        except Exception as e: QMessageBox.critical(self, "خطأ", f"فشل تحميل مستندات الاستلام: {e}")



    @pyqtSlot()
    def load_all_vendor_bills(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW_BILL): 
            self.vendor_bills_table.setRowCount(0)
            return
        try:
            def format_number(value):
                """دالة مساعدة لإزالة الأصفار العشرية غير الضرورية."""
                if value is None:
                    return "0"
                num = float(value)
                if num == int(num):
                    return str(int(num))
                else:
                    return f"{num:.2f}"
            # ▲▲▲ نهاية التعديل ▲▲▲
            # <<< بداية التعديل: استخدام اسم المتغير الجديد والصحيح >>>
            filters = {
                "payee_name_like": self.bill_search_payee_combo.currentText(), # تم تصحيح اسم المتغير هنا
                "status": self.bill_status_combo.currentText(),
                "bill_type": self.bill_type_combo.currentText(),
                "from_date": self.bill_from_date.date().toString("yyyy-MM-dd"),
                "to_date": self.bill_to_date.date().toString("yyyy-MM-dd"),
            }
            # <<< نهاية التعديل >>>
            
            bills = self.purchase_manager.get_all_vendor_bills_summary(filters)
            self.vendor_bills_table.setRowCount(0)
            for bill in bills:
                row = self.vendor_bills_table.rowCount()
                self.vendor_bills_table.insertRow(row)
                self.vendor_bills_table.setItem(row, 8, QTableWidgetItem(str(bill['id'])))
                self.vendor_bills_table.setItem(row, 7, QTableWidgetItem(bill.get('vendor_bill_number', '')))
                self.vendor_bills_table.setItem(row, 6, QTableWidgetItem(bill.get('payee_name', '')))
                self.vendor_bills_table.setItem(row, 5, QTableWidgetItem(bill['bill_date']))
                self.vendor_bills_table.setItem(row, 4, QTableWidgetItem(bill.get('due_date', '')))
                self.vendor_bills_table.setItem(row, 3, QTableWidgetItem(bill.get('currency_code', '')))
                self.vendor_bills_table.setItem(row, 2, QTableWidgetItem(format_number(bill.get('total_amount', 0))))
                self.vendor_bills_table.setItem(row, 1, QTableWidgetItem("مباشرة" if bill['bill_type'] == 'DirectPurchase' else "قياسية"))
                self.vendor_bills_table.setItem(row, 0, QTableWidgetItem(bill['status']))
        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ", f"فشل تحميل فواتير الموردين: {e}")
            
            
    @pyqtSlot(QModelIndex)
    def handle_table_double_click(self, model_index):
        if self.tab_widget.currentIndex() == 1 and model_index.isValid():
            self.view_edit_selected_bill()

    @pyqtSlot()
    def create_bill_from_selected_grn(self):
        selected_rows = self.grn_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد مستند استلام واحد على الأقل.")
            return

        # --- بداية منطق التحقق الجديد ---
        
        first_vendor_id = None
        all_vendors_are_the_same = True
        grn_ids = []
        
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            # المرور على كل المستندات المحددة للتحقق من المورد
            for row_model in selected_rows:
                row = row_model.row()
                grn_id = int(self.grn_table.item(row, 5).text())
                grn_ids.append(grn_id)

                # جلب تفاصيل المستند للحصول على معرّف المورد
                # ملاحظة: هذا الاستدعاء قد يكون بطيئًا إذا تم تحديد عدد كبير جدًا.
                # يمكن تحسينه في المستقبل بدالة مخصصة في purchase_manager.
                details = self.purchase_manager.get_goods_receipt_details(grn_id)
                if not details or not details['header']:
                    QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل المستند رقم {grn_id}.")
                    self.setCursor(Qt.CursorShape.ArrowCursor)
                    return

                current_vendor_id = details['header']['vendor_id']

                # إذا كان هذا هو أول مستند، قم بتخزين معرّف المورد الخاص به
                if first_vendor_id is None:
                    first_vendor_id = current_vendor_id
                # إذا لم يكن الأول، قارنه مع الأول
                elif first_vendor_id != current_vendor_id:
                    all_vendors_are_the_same = False
                    break # لا داعي لإكمال الحلقة، وجدنا اختلافًا
        
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء التحقق من بيانات الموردين: {e}")
            self.setCursor(Qt.CursorShape.ArrowCursor)
            return
        finally:
            self.setCursor(Qt.CursorShape.ArrowCursor)

        # إذا وجدنا اختلافًا في الموردين، نعرض رسالة خطأ ونوقف العملية
        if not all_vendors_are_the_same:
            QMessageBox.warning(self, "خطأ في التحديد", 
                                "لا يمكن إنشاء فاتورة واحدة لموردين مختلفين.\n\n"
                                "الرجاء تحديد مستندات استلام تابعة لنفس المورد فقط.")
            return
            
        # --- نهاية منطق التحقق ---

        # إذا كان كل شيء سليمًا، نفتح نافذة إنشاء الفاتورة
        dialog = VendorBillEntryDialog(self.purchase_manager, self.user_id, from_grn_ids=grn_ids, parent=self)
        dialog.bill_saved_or_approved_signal.connect(self.refresh_all_lists)
        dialog.exec()

    @pyqtSlot()
    def approve_selected_bill(self):
        bill_id, status = self._get_selected_bill_id_and_status()
        if not bill_id:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد فاتورة لاعتمادها.")
            return

        if status.lower() != 'draft':
            QMessageBox.information(self, "تنبيه", "يمكن اعتماد الفواتير التي في حالة 'مسودة' فقط.")
            return

        reply = QMessageBox.question(self, "تأكيد الاعتماد", f"هل أنت متأكد من اعتماد الفاتورة رقم {bill_id}؟\nسيتم إنشاء قيد محاسبي.", 
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.setCursor(Qt.CursorShape.WaitCursor)
                success, message = self.purchase_manager.approve_vendor_bill(bill_id, self.user_id)
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.refresh_all_lists(bill_id)
                else:
                    QMessageBox.warning(self, "فشل", message)
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"فشل اعتماد الفاتورة: {e}")
            finally:
                self.setCursor(Qt.CursorShape.ArrowCursor)

    @pyqtSlot()
    def create_direct_purchase_bill(self):
        dialog = VendorBillEntryDialog(self.purchase_manager, self.user_id, is_direct_bill=True, parent=self)
        dialog.bill_saved_or_approved_signal.connect(self.refresh_all_lists)
        dialog.exec()

    @pyqtSlot()
    def view_edit_selected_bill(self):
        bill_id, status = self._get_selected_bill_id_and_status()
        if not bill_id: return
        
        if status.lower() in ['draft', 'approved'] and SessionManager.has_permission(self.PERMISSION_EDIT_BILL):
            dialog = VendorBillEntryDialog(self.purchase_manager, self.user_id, bill_id=bill_id, parent=self)
            dialog.bill_saved_or_approved_signal.connect(self.refresh_all_lists)
            dialog.exec()
        else:
            dialog = VendorBillViewerDialog(self.purchase_manager, bill_id=bill_id, parent=self)
            dialog.exec()

    @pyqtSlot()
    def print_selected_bill(self):
        bill_id, _ = self._get_selected_bill_id_and_status()
        if not bill_id: QMessageBox.warning(self, "تنبيه", "الرجاء تحديد فاتورة لطباعتها."); return
        
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.purchase_manager.generate_vendor_bill_pdf(bill_id)
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if file_path:
                dialog = PdfPathDialog(file_path, self)
                dialog.exec()
            else:
                QMessageBox.warning(self, "فشل الطباعة", message)
        except Exception as e:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع أثناء الطباعة: {e}")

    @pyqtSlot()
    def cancel_selected_bill(self):
        bill_id, status = self._get_selected_bill_id_and_status()
        if not bill_id: QMessageBox.warning(self, "تنبيه", "الرجاء تحديد فاتورة."); return
        if status.lower() not in ['draft', 'approved']: QMessageBox.information(self, "تنبيه", "يمكن إلغاء الفواتير 'المسودة' أو 'المعتمدة'."); return
        
        reply = QMessageBox.question(self, "تأكيد", "هل أنت متأكد من إلغاء هذه الفاتورة؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                success, message = self.purchase_manager.cancel_vendor_bill(bill_id, self.user_id)
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.refresh_all_lists(bill_id)
                else:
                    QMessageBox.warning(self, "فشل", message)
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"فشل إلغاء الفاتورة: {e}")

    def _get_selected_bill_id_and_status(self):
        if self.tab_widget.currentIndex() != 1: return None, None
        selected = self.vendor_bills_table.selectionModel().selectedRows()
        if not selected: return None, None
        row = selected[0].row()
        id_item = self.vendor_bills_table.item(row, 8)
        status_item = self.vendor_bills_table.item(row, 0)
        return int(id_item.text()), status_item.text()

    @pyqtSlot(int)
    def refresh_all_lists(self, bill_id=None):
        current_tab_index = self.tab_widget.currentIndex()
        self._on_tab_changed(current_tab_index)
        if bill_id and current_tab_index == 1:
            for r in range(self.vendor_bills_table.rowCount()):
                if self.vendor_bills_table.item(r, 8).text() == str(bill_id):
                    self.vendor_bills_table.selectRow(r); break

if __name__ == '__main__':
    app = QApplication(sys.argv)
    # The dummy classes would need to be updated to support the new logic (multi-grn, vendor categories etc)
    # For now, we assume a real PurchaseManager is available.
    main_window = VendorBillWidget()
    main_window.show()
    sys.exit(app.exec())