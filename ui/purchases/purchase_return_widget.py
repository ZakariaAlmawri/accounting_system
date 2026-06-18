# accounting_system/ui/purchases/purchase_return_widget.py
import sys
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QDateEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QTabWidget, QTextEdit, QDoubleSpinBox,
    QDialog, QDialogButtonBox, QGroupBox, QScrollArea, QApplication, QCheckBox,
    QCompleter, QGridLayout,QFileDialog,QStackedWidget
)
import os
import traceback
from PyQt6.QtCore import Qt, QDate, pyqtSignal, pyqtSlot, QStringListModel
from PyQt6.QtGui import QIcon, QGuiApplication
from datetime import datetime
from PyQt6.QtGui import QFont, QIcon,QDesktopServices
from PyQt6.QtCore import QUrl

from modules.purchases.purchase_manager import PurchaseManager
from core.session_manager import SessionManager
from modules.purchases.purchase_exceptions import ValidationError, DatabaseError, WorkflowError, PermissionError
from modules.purchases.item_selection_dialog import ItemSelectionDialog
from ui.purchases.vendor_bill_widget import PdfPathDialog
from modules.inventory.item_manager import ItemManager

class PurchaseReturnViewerDialog(QDialog):
    """A dedicated dialog for viewing approved or cancelled purchase returns in a read-only format."""
    def __init__(self, purchase_manager: PurchaseManager, return_id: int, parent=None):
        super().__init__(parent)
        self.purchase_manager = purchase_manager
        self.return_id = return_id
        self.setWindowTitle(f"عرض تفاصيل المرتجع (ID: {self.return_id})")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumSize(800, 600)
        self._init_ui()
        self._load_data()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        header_group = QGroupBox("بيانات المرتجع الأساسية")
        header_layout = QGridLayout(header_group)
        self.lbl_return_number = QLabel("...")
        self.lbl_status = QLabel("...")
        self.lbl_payee = QLabel("...")
        self.lbl_return_date = QLabel("...")
        self.lbl_warehouse = QLabel("...")
        self.lbl_currency = QLabel("...")
        self.lbl_reason = QLabel("...")
        self.lbl_ref_number = QLabel("...")
        header_layout.addWidget(QLabel("<b>رقم المرتجع:</b>"), 0, 0); header_layout.addWidget(self.lbl_return_number, 0, 1)
        header_layout.addWidget(QLabel("<b>الحالة:</b>"), 0, 2); header_layout.addWidget(self.lbl_status, 0, 3)
        header_layout.addWidget(QLabel("<b>المستفيد:</b>"), 1, 0); header_layout.addWidget(self.lbl_payee, 1, 1, 1, 3)
        header_layout.addWidget(QLabel("<b>تاريخ المرتجع:</b>"), 2, 0); header_layout.addWidget(self.lbl_return_date, 2, 1)
        header_layout.addWidget(QLabel("<b>مرجع المصدر:</b>"), 2, 2); header_layout.addWidget(self.lbl_ref_number, 2, 3)
        header_layout.addWidget(QLabel("<b>المخزن:</b>"), 3, 0); header_layout.addWidget(self.lbl_warehouse, 3, 1)
        header_layout.addWidget(QLabel("<b>العملة:</b>"), 3, 2); header_layout.addWidget(self.lbl_currency, 3, 3)
        header_layout.addWidget(QLabel("<b>سبب الإرجاع:</b>"), 4, 0); header_layout.addWidget(self.lbl_reason, 4, 1, 1, 3)
        layout.addWidget(header_group)
        items_group = QGroupBox("البنود المرتجعة")
        items_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(7) 
        self.items_table.setHorizontalHeaderLabels(["إجمالي السطر", "الخصم", "سعر الوحدة", "الكمية", "الوحدة", "المخزن", "الصنف"])
        self.items_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = self.items_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        items_layout.addWidget(self.items_table)
        layout.addWidget(items_group)
        totals_group = QGroupBox("الإجماليات")
        totals_layout = QFormLayout(totals_group)
        self.lbl_subtotal = QLabel("0.00")
        self.lbl_discount = QLabel("0.00")
        self.lbl_total = QLabel("0.00")
        totals_layout.addRow("المجموع الفرعي:", self.lbl_subtotal)
        totals_layout.addRow("الخصم الإجمالي:", self.lbl_discount)
        totals_layout.addRow("<b>الإجمالي العام:</b>", self.lbl_total)
        layout.addWidget(totals_group)
        self.close_button = QPushButton("إغلاق")
        self.close_button.clicked.connect(self.accept)
        layout.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignCenter)

    def _load_data(self):
        try:
            data = self.purchase_manager.get_purchase_return_details(self.return_id)
            if not data:
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على بيانات المرتجع.")
                return
            header = data['header']
            self.lbl_return_number.setText(header.get('return_number', 'N/A'))
            self.lbl_status.setText(f"<b>{header.get('status', 'N/A')}</b>")
            self.lbl_payee.setText(header.get('payee_name', 'N/A'))
            self.lbl_return_date.setText(header.get('return_date', 'N/A'))
            self.lbl_warehouse.setText(header.get('warehouse_name', 'N/A'))
            self.lbl_currency.setText(header.get('currency_code', 'N/A'))
            self.lbl_reason.setText(header.get('reason', 'لا يوجد'))
            self.lbl_ref_number.setText(header.get('vendor_ref_number', 'لا يوجد'))
            self.lbl_subtotal.setText(f"{header.get('subtotal_amount', 0.0):.2f}")
            self.lbl_discount.setText(f"{header.get('discount_amount', 0.0):.2f}")
            self.lbl_total.setText(f"<b>{header.get('total_amount', 0.0):.2f}</b>")
            items = data.get('items', [])
            self.items_table.setRowCount(len(items))
            for row, item in enumerate(items):
                self.items_table.setItem(row, 0, QTableWidgetItem(f"{item.get('total_line_amount', 0.0):.2f}"))
                self.items_table.setItem(row, 1, QTableWidgetItem(f"{item.get('discount_percentage', 0.0):.2f}%"))
                self.items_table.setItem(row, 2, QTableWidgetItem(f"{item.get('price_in_selected_unit', 0.0):.2f}"))
                self.items_table.setItem(row, 3, QTableWidgetItem(f"{item.get('quantity_returned_in_selected_unit', 0.0)}"))
                self.items_table.setItem(row, 4, QTableWidgetItem(item.get('unit_of_measure_name', '')))
                self.items_table.setItem(row, 5, QTableWidgetItem(item.get('warehouse_name', '')))
                self.items_table.setItem(row, 6, QTableWidgetItem(f"{item.get('item_code')} - {item.get('item_name')}"))
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل البيانات", f"فشل تحميل التفاصيل: {e}")

class PurchaseReturnEntryDialog(QDialog):
    return_saved_signal = pyqtSignal(int)
    PERMISSION_CREATE = "purchases.return.create"
    PERMISSION_EDIT = "purchases.return.edit"
    PERMISSION_APPROVE = "purchases.return.approve"

    def __init__(self, purchase_manager: PurchaseManager, user_id: int,
                 return_id: int | None = None,
                 from_grn_id: int | None = None,
                 from_bill_id: int | None = None,
                 parent=None):
        super().__init__(parent)
        self.purchase_manager = purchase_manager
        self.item_manager = ItemManager()
        self.user_id = user_id
        self.current_return_id = return_id
        self.linked_grn_id = from_grn_id
        self.linked_bill_id = from_bill_id
        self.current_return_status = "Draft"
        
        if from_grn_id: self.current_return_type = 'grn_based'
        elif from_bill_id: self.current_return_type = 'bill_based'
        else: self.current_return_type = 'direct'

        self.setWindowTitle("مرتجع مشتريات")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        try:
            screen = QGuiApplication.primaryScreen()
            if screen:
                screen_geometry = screen.availableGeometry()
                self.resize(int(screen_geometry.width() * 0.8), int(screen_geometry.height() * 0.85))
            else: self.resize(900, 700)
        except Exception: self.resize(900, 700)
        self._init_ui()
        self._connect_signals()
        self.load_initial_lookups()
        if self.current_return_id:
            self.setWindowTitle(f"تعديل/عرض مرتجع مشتريات (ID: {self.current_return_id})")
            self._load_return_data()
        elif self.linked_grn_id:
            self.setWindowTitle(f"إنشاء مرتجع من مستند استلام (GRN ID: {self.linked_grn_id})")
            self._load_from_grn()
        elif self.linked_bill_id:
            self.setWindowTitle(f"إنشاء مرتجع من فاتورة مورد (Bill ID: {self.linked_bill_id})")
            self._load_from_bill()
        else:
            self.setWindowTitle("إنشاء مرتجع مشتريات مباشر")
            self._prepare_new_direct_return()
        self._apply_dialog_permissions_and_state()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True)
        content_widget = QWidget(); layout = QVBoxLayout(content_widget)
        scroll_area.setWidget(content_widget); main_layout.addWidget(scroll_area)
        top_info_group = QGroupBox()
        top_info_layout = QHBoxLayout(top_info_group)
        self.return_number_label = QLabel("...")
        self.status_label = QLabel("مسودة")
        top_info_layout.addWidget(QLabel("<b>رقم المرتجع (النظام):</b>")); top_info_layout.addWidget(self.return_number_label)
        top_info_layout.addStretch()
        top_info_layout.addWidget(QLabel("<b>حالة المرتجع:</b>")); top_info_layout.addWidget(self.status_label)
        layout.addWidget(top_info_group)
        main_data_layout = QHBoxLayout()
        essential_group = QGroupBox("بيانات أساسية")
        essential_form = QFormLayout(essential_group)
        essential_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.payee_type_combo = QComboBox()
        self.payee_type_combo.addItems(["اختر النوع...", "مورد", "عميل", "حساب آخر", "مستفيد خارجي"])
        self.payee_input_stack = QStackedWidget()
        self.payee_input_stack.addWidget(QWidget())
        self.vendor_combo = QComboBox(editable=True); self.vendor_combo.setPlaceholderText("اختر موردًا...")
        self.payee_input_stack.addWidget(self.vendor_combo)
        self.customer_combo = QComboBox(); self.customer_combo.setPlaceholderText("اختر عميلاً...")
        self.payee_input_stack.addWidget(self.customer_combo)
        self.account_combo = QComboBox(); self.account_combo.setPlaceholderText("اختر حسابًا...")
        self.payee_input_stack.addWidget(self.account_combo)
        self.external_payee_input = QLineEdit(); self.external_payee_input.setPlaceholderText("ادخل اسم المستفيد الخارجي...")
        self.payee_input_stack.addWidget(self.external_payee_input)
        essential_form.addRow("نوع المستفيد*:", self.payee_type_combo)
        essential_form.addRow("المستفيد*:", self.payee_input_stack)
        self.return_date_edit = QDateEdit(QDate.currentDate(), calendarPopup=True, displayFormat="yyyy-MM-dd")
        essential_form.addRow("تاريخ المرتجع*:", self.return_date_edit)
        self.currency_combo = QComboBox(); self.currency_combo.setPlaceholderText("اختر عملة...")
        essential_form.addRow("العملة*:", self.currency_combo)
        main_data_layout.addWidget(essential_group, 1)
        additional_group = QGroupBox("بيانات إضافية ومرجعية")
        additional_group.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        additional_layout = QVBoxLayout(additional_group)
        additional_form = QFormLayout()
        additional_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.vendor_ref_number_edit = QLineEdit()
        additional_form.addRow("رقم مرجع المورد:", self.vendor_ref_number_edit)
        self.reason_edit = QLineEdit();
        additional_form.addRow("سبب الإرجاع:", self.reason_edit)
        self.grn_ref_label = QLabel("غير مرتبط"); additional_form.addRow("مستند الاستلام المرتبط:", self.grn_ref_label)
        self.bill_ref_label = QLabel("غير مرتبط"); additional_form.addRow("فاتورة المورد المرتبطة:", self.bill_ref_label)
        self.restock_items_checkbox = QCheckBox("إعادة الأصناف إلى المخزون"); self.restock_items_checkbox.setChecked(True)
        additional_layout.addLayout(additional_form)
        additional_layout.addWidget(self.restock_items_checkbox)
        additional_layout.addStretch()
        main_data_layout.addWidget(additional_group, 1)
        layout.addLayout(main_data_layout)
        items_group = QGroupBox("بنود المرتجع")
        items_group.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        items_v_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(11) 
        self.items_table.setHorizontalHeaderLabels([
            "إجمالي السطر", "خصم %", "سعر الوحدة*", "الكمية المرتجعة*", "الكمية المتاحة",
            "الوحدة*", "المخزن*", "اسم الصنف", "كود الصنف", "ID_Item_Hidden", "ID_Ref_Item_Hidden"
        ])
        self.col_line_total_ret = 0; self.col_disc_pct_ret = 1;
        self.col_unit_price_ret = 2; self.col_quantity_ret = 3; self.col_qty_avail_ret = 4;
        self.col_uom_ret = 5; self.col_warehouse_ret = 6;
        self.col_item_name_ret = 7; self.col_item_code_ret = 8; 
        self.col_item_id_hidden_ret = 9; self.col_ref_item_id_hidden_ret = 10;
        self.items_table.setColumnHidden(self.col_item_id_hidden_ret, True)
        self.items_table.setColumnHidden(self.col_ref_item_id_hidden_ret, True)
        header = self.items_table.horizontalHeader(); header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(self.col_item_name_ret, QHeaderView.ResizeMode.Stretch)
        items_v_layout.addWidget(self.items_table)
        item_actions_layout = QHBoxLayout()
        self.add_item_direct_button = QPushButton("إضافة صنف"); self.add_item_direct_button.setIcon(QIcon.fromTheme("list-add"))
        self.remove_item_button = QPushButton("حذف الصنف المحدد"); self.remove_item_button.setIcon(QIcon.fromTheme("list-remove"))
        item_actions_layout.addWidget(self.add_item_direct_button)
        item_actions_layout.addWidget(self.remove_item_button)
        item_actions_layout.addStretch()
        items_v_layout.addLayout(item_actions_layout)
        layout.addWidget(items_group)
        summary_notes_layout = QHBoxLayout()
        notes_group = QGroupBox("ملاحظات عامة على المرتجع")
        notes_v_layout = QVBoxLayout(notes_group)
        self.return_notes_edit = QTextEdit()
        notes_v_layout.addWidget(self.return_notes_edit)
        summary_notes_layout.addWidget(notes_group, 2)
        summary_group = QGroupBox("إجماليات المرتجع")
        summary_form = QFormLayout(summary_group)
        self.subtotal_label_ret = QLabel("0.00"); summary_form.addRow("المجموع الفرعي:", self.subtotal_label_ret)
        self.discount_input_ret = QDoubleSpinBox(decimals=2, minimum=0); summary_form.addRow("خصم إجمالي:", self.discount_input_ret)
        self.total_label_ret = QLabel("0.00"); summary_form.addRow("<b>الإجمالي العام للمرتجع:</b>", self.total_label_ret)
        summary_notes_layout.addWidget(summary_group, 1)
        layout.addLayout(summary_notes_layout)
        self.button_box = QDialogButtonBox()
        self.button_box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.save_button = self.button_box.addButton("حفظ كمسودة", QDialogButtonBox.ButtonRole.AcceptRole); self.save_button.setIcon(QIcon.fromTheme("document-save"))
        self.approve_button = self.button_box.addButton("اعتماد المرتجع", QDialogButtonBox.ButtonRole.ApplyRole); self.approve_button.setIcon(QIcon.fromTheme("dialog-ok-apply"))
        self.close_button = self.button_box.addButton("إغلاق", QDialogButtonBox.ButtonRole.RejectRole)
        main_layout.addWidget(self.button_box)

    def _connect_signals(self):
        self.save_button.clicked.connect(self.save_return_action)
        self.approve_button.clicked.connect(self.approve_return_action)
        self.close_button.clicked.connect(self.reject)
        self.add_item_direct_button.clicked.connect(self.open_item_selection_for_direct_return)
        self.remove_item_button.clicked.connect(self.remove_selected_item_row)
        self.discount_input_ret.valueChanged.connect(self.calculate_overall_totals_return)
        self.payee_type_combo.currentIndexChanged.connect(self._on_payee_type_changed)
        self.items_table.cellChanged.connect(self._on_table_cell_changed)

    def _on_table_cell_changed(self, row, column):
        if column == self.col_uom_ret:
            self._update_available_qty_display(row)
    
    def _on_payee_type_changed(self, index):
        self.payee_input_stack.setCurrentIndex(index)

    def load_initial_lookups(self):
        try:
            vendors = self.purchase_manager.get_active_vendors_for_selection()
            self.vendor_combo.clear(); self.vendor_combo.addItem("-- اختر موردًا --", None)
            if vendors:
                for v in vendors: self.vendor_combo.addItem(v['full_name_company'], v['id'])
            customers = self.purchase_manager.get_customers_for_selection()
            self.customer_combo.clear(); self.customer_combo.addItem("-- اختر عميلاً --", None)
            if customers:
                for c in customers: self.customer_combo.addItem(c['full_name_company'], c['id'])
            accounts = self.purchase_manager.get_sub_accounts_for_po()
            self.account_combo.clear(); self.account_combo.addItem("-- اختر حسابًا --", None)
            if accounts:
                for acc in accounts: self.account_combo.addItem(f"{acc['account_code']} - {acc['account_name']}", acc['id'])
            currencies = self.purchase_manager.get_currencies_for_selection()
            self.currency_combo.clear(); self.currency_combo.addItem("-- اختر عملة --", None)
            if currencies:
                for c in currencies: self.currency_combo.addItem(c['currency_name'], c['id'])
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل", f"فشل تحميل بيانات أولية: {e}")

    def _set_reference_data(self, ref_header):
        if not ref_header: return
        payee_type = ref_header.get('payee_type')
        payee_id = ref_header.get('payee_id')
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
            self.external_payee_input.setText(ref_header.get('external_payee_name', ''))
        self.payee_type_combo.setEnabled(False)
        self.payee_input_stack.setEnabled(False)
        currency_idx = self.currency_combo.findData(ref_header.get('currency_id'))
        if currency_idx != -1: self.currency_combo.setCurrentIndex(currency_idx)
        self.currency_combo.setEnabled(False)

    def _load_return_data(self):
        if not self.current_return_id: return
        try:
            return_data = self.purchase_manager.get_purchase_return_details(self.current_return_id)
            if not return_data or not return_data.get('header'):
                QMessageBox.critical(self, "خطأ", f"مرتجع مشتريات ID: {self.current_return_id} غير موجود.")
                self.reject(); return
            
            header = return_data['header']
            self.current_return_status = header.get('status', 'Draft')
            self.current_return_type = header.get('return_type', 'direct')
            self.return_number_label.setText(header.get('return_number', ''))
            self.status_label.setText(self.current_return_status)
            self.vendor_ref_number_edit.setText(header.get('vendor_ref_number', ''))
            self.return_date_edit.setDate(QDate.fromString(header.get('return_date', QDate.currentDate().toString("yyyy-MM-dd")), "yyyy-MM-dd"))
            payee_type = header.get('payee_type')
            payee_id = header.get('payee_id')
            if payee_type == 'vendor':
                self.payee_type_combo.setCurrentIndex(1)
                idx = self.vendor_combo.findData(payee_id); self.vendor_combo.setCurrentIndex(idx if idx != -1 else 0)
            elif payee_type == 'customer':
                self.payee_type_combo.setCurrentIndex(2)
                idx = self.customer_combo.findData(payee_id); self.customer_combo.setCurrentIndex(idx if idx != -1 else 0)
            elif payee_type == 'account':
                self.payee_type_combo.setCurrentIndex(3)
                idx = self.account_combo.findData(payee_id); self.account_combo.setCurrentIndex(idx if idx != -1 else 0)
            elif payee_type == 'external':
                self.payee_type_combo.setCurrentIndex(4)
                self.external_payee_input.setText(header.get('external_payee_name', ''))
            curr_idx = self.currency_combo.findData(header.get('currency_id'))
            if curr_idx != -1: self.currency_combo.setCurrentIndex(curr_idx)
            self.linked_grn_id = header.get('goods_receipt_note_id')
            self.linked_bill_id = header.get('vendor_bill_id')
            self.grn_ref_label.setText(header.get('grn_number', 'غير مرتبط') if self.linked_grn_id else 'غير مرتبط')
            self.bill_ref_label.setText(header.get('vendor_bill_number_ref', 'غير مرتبط') if self.linked_bill_id else 'غير مرتبط')
            self.reason_edit.setText(header.get('reason',''))
            self.restock_items_checkbox.setChecked(bool(header.get('restock_items',1)))
            self.discount_input_ret.setValue(float(header.get('discount_amount',0.0)))
            self.return_notes_edit.setPlainText(header.get('notes',''))
            
            # ▼▼▼ بداية التعديل: منطق جديد لحساب الكميات المتاحة عند التعديل ▼▼▼
            saved_items = return_data.get('items', [])
            source_available_items = []
            if self.current_return_type == 'grn_based' and self.linked_grn_id:
                source_available_items = self.purchase_manager.get_items_from_grn_for_return(self.linked_grn_id)
            elif self.current_return_type == 'bill_based' and self.linked_bill_id:
                source_available_items = self.purchase_manager.get_items_from_bill_for_return(self.linked_bill_id)

            items_to_populate = []
            for saved_item in saved_items:
                ref_id_key = 'goods_receipt_note_item_id' if self.current_return_type == 'grn_based' else 'vendor_bill_item_id'
                saved_ref_id = saved_item.get(ref_id_key)
                
                # ابحث عن البند المطابق في قائمة البنود المتاحة حالياً من المصدر
                source_item_match = next((i for i in source_available_items if i.get(ref_id_key) == saved_ref_id), None)
                
                qty_currently_available = source_item_match.get('quantity_returned', 0.0) if source_item_match else 0
                qty_on_this_return = float(saved_item.get('quantity_returned_in_selected_unit', 0.0))

                # الكمية القصوى المتاحة هي مجموع ما هو متاح حالياً + ما هو موجود في هذا المرتجع
                total_available_qty = qty_currently_available + qty_on_this_return
                
                # دمج البيانات
                merged_item = saved_item.copy()
                merged_item['max_available_quantity'] = total_available_qty
                merged_item['quantity_to_display'] = qty_on_this_return
                items_to_populate.append(merged_item)
                
            self._populate_return_items_table(items_to_populate, is_editing=True)
            # ▲▲▲ نهاية التعديل ▲▲▲

        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل بيانات المرتجع: {e}")
            self.reject()

    def _load_from_grn(self):
        if not self.linked_grn_id: return
        try:
            self.return_number_label.setText(self.purchase_manager.generate_purchase_return_number())
            grn_details = self.purchase_manager.get_goods_receipt_details(self.linked_grn_id)
            if not grn_details or not grn_details.get('header'):
                QMessageBox.critical(self, "خطأ", "فشل تحميل تفاصيل مستند الاستلام."); self.reject(); return
            
            header = grn_details['header']
            self.grn_ref_label.setText(header.get('grn_number','N/A'))
            self._set_reference_data(header)
            
            items_from_grn = self.purchase_manager.get_items_from_grn_for_return(self.linked_grn_id)
            self._populate_return_items_table(items_from_grn)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل من مستند استلام: {e}"); self.reject()

    def _load_from_bill(self):
        if not self.linked_bill_id: return
        try:
            self.return_number_label.setText(self.purchase_manager.generate_purchase_return_number())
            bill_details = self.purchase_manager.get_vendor_bill_details(self.linked_bill_id)
            if not bill_details or not bill_details.get('header'):
                QMessageBox.critical(self, "خطأ", "فشل تحميل تفاصيل فاتورة."); self.reject(); return
            
            header = bill_details['header']
            self.bill_ref_label.setText(header.get('bill_number', 'N/A'))
            self._set_reference_data(header)
            
            items_from_bill = self.purchase_manager.get_items_from_bill_for_return(self.linked_bill_id)
            self._populate_return_items_table(items_from_bill)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل من فاتورة: {e}"); self.reject()

    def _prepare_new_direct_return(self):
        try:
            self.return_number_label.setText(self.purchase_manager.generate_purchase_return_number())
        except Exception as e:
            self.return_number_label.setText("خطأ!")
        self.status_label.setText("مسودة")
        self.grn_ref_label.setText("غير مرتبط")
        self.bill_ref_label.setText("غير مرتبط")
        self.payee_type_combo.setEnabled(True)
        self.payee_input_stack.setEnabled(True)
        self.payee_type_combo.setCurrentIndex(0)
        self.currency_combo.setEnabled(True)
        self.currency_combo.setCurrentIndex(0)
        self.items_table.setRowCount(0)
        self.calculate_overall_totals_return()
        
    def _populate_return_items_table(self, items_data, is_editing=False):
        self.items_table.setRowCount(0)
        self.items_table.blockSignals(True)
        for row, item_data_row in enumerate(items_data):
            self.items_table.insertRow(row)
            
            item_id = item_data_row.get('item_id')
            self.items_table.setItem(row, self.col_item_id_hidden_ret, QTableWidgetItem(str(item_id)))
            ref_id = item_data_row.get('goods_receipt_note_item_id') or item_data_row.get('vendor_bill_item_id') or item_data_row.get('id')
            self.items_table.setItem(row, self.col_ref_item_id_hidden_ret, QTableWidgetItem(str(ref_id) if ref_id else ''))
            self.items_table.setItem(row, self.col_item_code_ret, QTableWidgetItem(item_data_row.get('item_code', '')))
            self.items_table.setItem(row, self.col_item_name_ret, QTableWidgetItem(item_data_row.get('item_name', item_data_row.get('description', ''))))
            warehouse_name = item_data_row.get('warehouse_name', 'غير محدد')
            warehouse_cell = QTableWidgetItem(warehouse_name)
            warehouse_cell.setFlags(warehouse_cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            warehouse_cell.setData(Qt.ItemDataRole.UserRole, item_data_row.get('warehouse_id'))
            self.items_table.setItem(row, self.col_warehouse_ret, warehouse_cell)
            
            uom_combo = QComboBox()
            available_units = self.item_manager.get_item_units(item_id)
            if available_units:
                for unit in available_units:
                    uom_combo.addItem(unit['name'], unit['id'])
            
            source_uom_id = item_data_row.get('unit_of_measure_id')
            if source_uom_id:
                index = uom_combo.findData(source_uom_id)
                if index != -1:
                    uom_combo.setCurrentIndex(index)
            uom_combo.currentIndexChanged.connect(lambda idx, r=row: self._on_table_cell_changed(r, self.col_uom_ret))
            self.items_table.setCellWidget(row, self.col_uom_ret, uom_combo)

            # ▼▼▼ بداية التعديل: منطق جديد لتحديد الكمية المتاحة والكمية المعروضة ▼▼▼
            if is_editing:
                max_qty = float(item_data_row.get('max_available_quantity', 0.0))
                display_qty = float(item_data_row.get('quantity_to_display', 0.0))
            else:
                max_qty = float(item_data_row.get('quantity_returned', 0.0))
                display_qty = max_qty
            
            available_qty_item = QTableWidgetItem(f"{max_qty:.3f}")
            available_qty_item.setFlags(available_qty_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            available_qty_item.setData(Qt.ItemDataRole.UserRole, {'qty': max_qty, 'uom_id': source_uom_id})
            self.items_table.setItem(row, self.col_qty_avail_ret, available_qty_item)
            
            qty_spin = QDoubleSpinBox()
            qty_spin.setRange(0.00, max_qty)
            qty_spin.setDecimals(3)
            qty_spin.setValue(display_qty)
            qty_spin.valueChanged.connect(lambda value, r=row: self.update_return_line_total(r))
            self.items_table.setCellWidget(row, self.col_quantity_ret, qty_spin)
            # ▲▲▲ نهاية التعديل ▲▲▲

            price_val = float(item_data_row.get('price_in_selected_unit', item_data_row.get('unit_price', item_data_row.get('unit_cost', 0.0))))
            price_spin = QDoubleSpinBox()
            price_spin.setRange(0.00, 999999999.00); price_spin.setDecimals(2)
            price_spin.setValue(price_val)
            price_spin.valueChanged.connect(lambda value, r=row: self.update_return_line_total(r))
            self.items_table.setCellWidget(row, self.col_unit_price_ret, price_spin)
            disc_pct_val = float(item_data_row.get('discount_percentage', 0.0))
            disc_spin = QDoubleSpinBox()
            disc_spin.setRange(0.00, 100.00); disc_spin.setDecimals(2)
            disc_spin.setValue(disc_pct_val)
            disc_spin.valueChanged.connect(lambda value, r=row: self.update_return_line_total(r))
            self.items_table.setCellWidget(row, self.col_disc_pct_ret, disc_spin)
            self.update_return_line_total(row)
            
        self.items_table.blockSignals(False)
        self.calculate_overall_totals_return()

    def _update_available_qty_display(self, row):
        item_id_str = self.items_table.item(row, self.col_item_id_hidden_ret).text()
        available_qty_item = self.items_table.item(row, self.col_qty_avail_ret)
        uom_combo = self.items_table.cellWidget(row, self.col_uom_ret)
        qty_spin = self.items_table.cellWidget(row, self.col_quantity_ret)
        if not (item_id_str and available_qty_item and uom_combo and qty_spin): return
        original_data = available_qty_item.data(Qt.ItemDataRole.UserRole)
        if not original_data: return # Added safety check
        original_qty = original_data['qty']
        original_uom_id = original_data['uom_id']
        current_uom_id = uom_combo.currentData()
        if original_uom_id == current_uom_id:
            new_available_qty = original_qty
        else:
            factor = self.item_manager.get_conversion_factor_between_units(
                int(item_id_str), original_uom_id, current_uom_id
            )
            new_available_qty = original_qty * factor
        available_qty_item.setText(f"{new_available_qty:.3f}")
        qty_spin.setRange(0.00, new_available_qty)
    
    def update_return_line_total(self, row: int):
        self.items_table.blockSignals(True)
        try:
            qty_w = self.items_table.cellWidget(row, self.col_quantity_ret)
            price_w = self.items_table.cellWidget(row, self.col_unit_price_ret)
            disc_w = self.items_table.cellWidget(row, self.col_disc_pct_ret)
            if not (qty_w and price_w and disc_w): return
            calcs = self.purchase_manager._calculate_item_line_totals(qty_w.value(), price_w.value(), disc_w.value(), 0.0) 
            total_item = self.items_table.item(row, self.col_line_total_ret)
            if not total_item: total_item = QTableWidgetItem(); self.items_table.setItem(row, self.col_line_total_ret, total_item)
            total_item.setText(f"{calcs['total_line_amount']:.2f}")
            total_item.setFlags(total_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        except Exception:
            if self.items_table.item(row, self.col_line_total_ret): self.items_table.item(row, self.col_line_total_ret).setText("خطأ")
        finally:
            self.items_table.blockSignals(False)
        self.calculate_overall_totals_return()

    def calculate_overall_totals_return(self):
        items_subtotal = 0.0
        for r in range(self.items_table.rowCount()):
            try:
                qty_w = self.items_table.cellWidget(r, self.col_quantity_ret)
                price_w = self.items_table.cellWidget(r, self.col_unit_price_ret)
                disc_w = self.items_table.cellWidget(r, self.col_disc_pct_ret)
                if not (qty_w and price_w and disc_w): continue
                calcs = self.purchase_manager._calculate_item_line_totals(qty_w.value(), price_w.value(), disc_w.value(), 0.0)
                items_subtotal += calcs['subtotal_after_discount']
            except: pass
        return_level_discount = self.discount_input_ret.value()
        final_total_amount = items_subtotal - return_level_discount
        self.subtotal_label_ret.setText(f"{items_subtotal:.2f}")
        self.total_label_ret.setText(f"<b>{final_total_amount:.2f}</b>")

    def open_item_selection_for_direct_return(self):
        if self.current_return_type != 'direct':
            QMessageBox.information(self, "تنبيه", "إضافة أصناف يدوياً مخصصة للمرتجعات المباشرة فقط."); return
        dialog = ItemSelectionDialog(self.purchase_manager, self, multi_select=True)
        if dialog.exec():
            for item_data in dialog.get_selected_items():
                self._add_single_item_to_return_table(item_data)
            self.calculate_overall_totals_return()

    def _add_single_item_to_return_table(self, item_data_row):
        self.items_table.blockSignals(True)
        row = self.items_table.rowCount()
        self.items_table.insertRow(row)
        item_id = item_data_row.get('id')
        self.items_table.setItem(row, self.col_item_id_hidden_ret, QTableWidgetItem(str(item_id)))
        self.items_table.setItem(row, self.col_ref_item_id_hidden_ret, QTableWidgetItem(str(item_id)))
        self.items_table.setItem(row, self.col_item_code_ret, QTableWidgetItem(item_data_row.get('item_code','')))
        self.items_table.setItem(row, self.col_item_name_ret, QTableWidgetItem(item_data_row.get('name_ar','')))
        uom_combo = QComboBox()
        available_units = self.item_manager.get_item_units(item_id)
        if available_units:
            for unit in available_units:
                uom_combo.addItem(unit['name'], unit['id'])
        self.items_table.setCellWidget(row, self.col_uom_ret, uom_combo)
        warehouse_combo = QComboBox()
        try:
            warehouses = self.purchase_manager.get_active_warehouses_for_selection()
            if warehouses:
                for wh in warehouses: warehouse_combo.addItem(wh['name'], wh['id'])
        except Exception as e:
            print(f"Could not load warehouses for direct return item: {e}")
        self.items_table.setCellWidget(row, self.col_warehouse_ret, warehouse_combo)
        available_qty_item = QTableWidgetItem("N/A")
        available_qty_item.setFlags(available_qty_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.items_table.setItem(row, self.col_qty_avail_ret, available_qty_item)
        qty_spin = QDoubleSpinBox()
        qty_spin.setRange(0.001, 9999999.0); qty_spin.setDecimals(3)
        qty_spin.setValue(1.0)
        qty_spin.valueChanged.connect(lambda val, r=row: self.update_return_line_total(r))
        self.items_table.setCellWidget(row, self.col_quantity_ret, qty_spin)
        price_spin = QDoubleSpinBox()
        price_spin.setRange(0.0, 999999999.00); price_spin.setDecimals(2)
        price_spin.setValue(float(item_data_row.get('default_purchase_price', 0.0)))
        price_spin.valueChanged.connect(lambda val, r=row: self.update_return_line_total(r))
        self.items_table.setCellWidget(row, self.col_unit_price_ret, price_spin)
        disc_spin = QDoubleSpinBox()
        disc_spin.setRange(0, 100); disc_spin.setDecimals(2)
        disc_spin.setValue(0.0)
        disc_spin.valueChanged.connect(lambda val, r=row: self.update_return_line_total(r))
        self.items_table.setCellWidget(row, self.col_disc_pct_ret, disc_spin)
        self.update_return_line_total(row)
        self.items_table.blockSignals(False)

    def remove_selected_item_row(self):
        current_row = self.items_table.currentRow()
        if current_row >= 0:
            self.items_table.removeRow(current_row)
            self.calculate_overall_totals_return()
        else:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد صف لحذفه.")

    def _apply_dialog_permissions_and_state(self):
        can_create = SessionManager.has_permission(self.PERMISSION_CREATE)
        can_edit = SessionManager.has_permission(self.PERMISSION_EDIT)
        can_approve = SessionManager.has_permission(self.PERMISSION_APPROVE)
        is_draft = (self.current_return_status.lower() == 'draft')
        is_new = self.current_return_id is None
        is_editable = (is_new and can_create) or (not is_new and is_draft and can_edit)
        for widget in [self.vendor_ref_number_edit, self.return_date_edit, 
                    self.reason_edit, self.restock_items_checkbox, self.return_notes_edit, 
                    self.items_table, self.add_item_direct_button, self.remove_item_button, 
                    self.discount_input_ret]:
            if widget: 
                if isinstance(widget, (QLineEdit, QTextEdit, QDateEdit, QDoubleSpinBox)):
                    widget.setReadOnly(not is_editable)
                else:
                    widget.setEnabled(is_editable)
        self.vendor_combo.setEnabled(is_editable and (self.current_return_type == 'direct' or is_new))
        self.currency_combo.setEnabled(is_editable and (self.current_return_type == 'direct' or is_new))
        self.add_item_direct_button.setEnabled(is_editable and self.current_return_type == 'direct')
        self.save_button.setEnabled(is_editable)
        self.approve_button.setEnabled(is_editable and can_approve)
        if not is_editable:
            self.setWindowTitle(f"عرض مرتجع (ID: {self.current_return_id}) - {self.current_return_status}")

    def _collect_data_for_return(self):
        subtotal = 0.0
        for r in range(self.items_table.rowCount()):
            try:
                calcs = self.purchase_manager._calculate_item_line_totals(
                    self.items_table.cellWidget(r, self.col_quantity_ret).value(),
                    self.items_table.cellWidget(r, self.col_unit_price_ret).value(),
                    self.items_table.cellWidget(r, self.col_disc_pct_ret).value(),
                    0.0
                )
                subtotal += calcs['subtotal_after_discount']
            except Exception: continue
        discount_total = self.discount_input_ret.value()
        grand_total = subtotal - discount_total
        header = {'payee_type': None, 'payee_id': None, 'external_payee_name': None}
        payee_type_index = self.payee_type_combo.currentIndex()
        if payee_type_index == 1:
            header['payee_type'] = 'vendor'
            header['payee_id'] = self.vendor_combo.currentData()
        elif payee_type_index == 2:
            header['payee_type'] = 'customer'
            header['payee_id'] = self.customer_combo.currentData()
        elif payee_type_index == 3:
            header['payee_type'] = 'account'
            header['payee_id'] = self.account_combo.currentData()
        elif payee_type_index == 4:
            header['payee_type'] = 'external'
            header['external_payee_name'] = self.external_payee_input.text().strip()
        header.update({
            'vendor_ref_number': self.vendor_ref_number_edit.text(),
            'return_date': self.return_date_edit.date().toString("yyyy-MM-dd"),
            'return_type': self.current_return_type,
            'goods_receipt_note_id': self.linked_grn_id,
            'vendor_bill_id': self.linked_bill_id,
            'currency_id': self.currency_combo.currentData(),
            'notes': self.return_notes_edit.toPlainText().strip(),
            'reason': self.reason_edit.text().strip(),
            'restock_items': 1 if self.restock_items_checkbox.isChecked() else 0,
            'subtotal_amount': subtotal,
            'discount_amount': discount_total,
            'tax_amount': 0.0,
            'total_amount': grand_total,
        })
        items = []
        for r in range(self.items_table.rowCount()):
            item_id_str = self.items_table.item(r, self.col_item_id_hidden_ret).text()
            qty_w = self.items_table.cellWidget(r, self.col_quantity_ret)
            if not item_id_str or not qty_w or qty_w.value() <= 0: continue
            warehouse_id = None
            if self.current_return_type == 'direct':
                warehouse_widget = self.items_table.cellWidget(r, self.col_warehouse_ret)
                if warehouse_widget: warehouse_id = warehouse_widget.currentData()
            else:
                warehouse_cell = self.items_table.item(r, self.col_warehouse_ret)
                if warehouse_cell: warehouse_id = warehouse_cell.data(Qt.ItemDataRole.UserRole)
            if not warehouse_id:
                QMessageBox.warning(self, "خطأ", f"يجب تحديد المخزن للبند في الصف رقم {r+1}.")
                return None, None
            uom_combo = self.items_table.cellWidget(r, self.col_uom_ret)
            uom_id = uom_combo.currentData() if uom_combo else None
            if not uom_id:
                QMessageBox.warning(self, "خطأ", f"يجب تحديد وحدة للبند في الصف رقم {r+1}.")
                return None, None
            ref_item_id_str = self.items_table.item(r, self.col_ref_item_id_hidden_ret).text()
            calcs = self.purchase_manager._calculate_item_line_totals(
                qty_w.value(),
                self.items_table.cellWidget(r, self.col_unit_price_ret).value(),
                self.items_table.cellWidget(r, self.col_disc_pct_ret).value(),
                0.0
            )
            # ▼▼▼ بداية التعديل: إرسال الحقل الصحيح للكمية ▼▼▼
            items.append({
                'item_id': int(item_id_str),
                'description': self.items_table.item(r, self.col_item_name_ret).text(),
                'unit_of_measure_id': uom_id,
                'quantity_returned_in_selected_unit': qty_w.value(), # <-- تم التصحيح هنا
                'price_in_selected_unit': self.items_table.cellWidget(r, self.col_unit_price_ret).value(),
                'warehouse_id': warehouse_id,
                'discount_percentage': self.items_table.cellWidget(r, self.col_disc_pct_ret).value(),
                'discount_amount': calcs['discount_amount'],
                'tax_rate': 0.0,
                'total_line_amount': calcs['total_line_amount'],
                'goods_receipt_note_item_id': int(ref_item_id_str) if self.linked_grn_id and ref_item_id_str.isdigit() else None,
                'vendor_bill_item_id': int(ref_item_id_str) if self.linked_bill_id and ref_item_id_str.isdigit() else None,
            })
            # ▲▲▲ نهاية التعديل ▲▲▲
        if not header.get('payee_type'):
            QMessageBox.warning(self,"خطأ","يجب اختيار نوع المستفيد.")
            return None, None
        if header['payee_type'] != 'external' and not header.get('payee_id'):
            QMessageBox.warning(self,"خطأ","يجب اختيار المستفيد.")
            return None, None
        if not header.get('currency_id'):
            QMessageBox.warning(self,"خطأ","يجب اختيار العملة.")
            return None, None
        if not items:
            QMessageBox.warning(self,"خطأ","يجب إضافة بنود للمرتجع.")
            return None, None
        return header, items

    @pyqtSlot()
    def save_return_action(self):
        header_data, items_data = self._collect_data_for_return()
        if not header_data or not items_data: return
        try:
            if self.current_return_id:
                if self.current_return_status.lower() != 'draft':
                    QMessageBox.warning(self,"تنبيه","لا يمكن تعديل مرتجع ليس مسودة.")
                    return
                success, msg = self.purchase_manager.update_purchase_return(self.current_return_id, header_data, items_data, self.user_id)
                if success:
                    QMessageBox.information(self,"نجاح", msg)
                    self.return_saved_signal.emit(self.current_return_id)
                    self._load_return_data()
                else:
                    QMessageBox.critical(self,"فشل", msg)
            else:
                return_id, return_no = self.purchase_manager.add_purchase_return(header_data, items_data, self.user_id)
                if return_id:
                    self.current_return_id = return_id
                    QMessageBox.information(self,"نجاح",f"تم حفظ المرتجع برقم {return_no} كمسودة.")
                    self.return_saved_signal.emit(return_id)
                    self._load_return_data()
                else:
                    QMessageBox.critical(self,"فشل","فشل إنشاء مرتجع المشتريات.")
        except (ValidationError, DatabaseError, WorkflowError) as e:
            QMessageBox.critical(self, "خطأ في الحفظ", str(e))
        except Exception as e:
            QMessageBox.critical(self, "خطأ غير متوقع", f"حدث خطأ: {e}\n{traceback.format_exc()}")

    @pyqtSlot()
    def approve_return_action(self):
        if not self.current_return_id:
            self.save_return_action()
        if not self.current_return_id: return
        reply = QMessageBox.question(self, "تأكيد الاعتماد", "هل أنت متأكد من اعتماد هذا المرتجع؟\nسيتم تحديث المخزون وإنشاء المستندات المحاسبية.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No: return
        try:
            success, message, _ = self.purchase_manager.approve_purchase_return(self.current_return_id, self.user_id)
            if success:
                QMessageBox.information(self,"نجاح", message)
                self.return_saved_signal.emit(self.current_return_id)
                self.accept()
            else:
                QMessageBox.critical(self,"فشل", message)
        except (ValidationError, DatabaseError, WorkflowError, PermissionError) as e:
            QMessageBox.critical(self, "خطأ في الاعتماد", str(e))
        except Exception as e:
            QMessageBox.critical(self,"خطأ غير متوقع", f"حدث خطأ أثناء الاعتماد: {e}\n{traceback.format_exc()}")

class PurchaseReturnWidget(QWidget):
    PERMISSION_VIEW_GRN = "purchases.grn.view"
    PERMISSION_VIEW_BILL = "purchases.bill.view"
    PERMISSION_VIEW_RETURN = "purchases.return.view"
    PERMISSION_CREATE_RETURN = "purchases.return.create"
    PERMISSION_APPROVE_RETURN = "purchases.return.approve"
    PERMISSION_CANCEL_RETURN = "purchases.return.cancel"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.purchase_manager = PurchaseManager()
        self.user_id = SessionManager.get_current_user_id()
        self.current_return_id=None
        self.setWindowTitle("مرتجعات المشتريات")
        self.setMinimumSize(800, 600)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._init_ui()
        self._load_filter_lookups()
        self._connect_signals()
        self._apply_permissions()
        self.refresh_current_tab()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        toolbar_layout = QHBoxLayout()
        self.btn_return_from_grn = QPushButton("مرتجع من استلام")
        self.btn_return_from_grn.setIcon(QIcon.fromTheme("document-new"))
        self.btn_return_from_bill = QPushButton("مرتجع من فاتورة")
        self.btn_return_from_bill.setIcon(QIcon.fromTheme("document-new"))
        self.btn_direct_return = QPushButton("مرتجع مباشر")
        self.btn_direct_return.setIcon(QIcon.fromTheme("document-new"))
        self.btn_view_edit_return = QPushButton("عرض/تعديل")
        self.btn_view_edit_return.setIcon(QIcon.fromTheme("document-edit"))
        self.btn_approve_return = QPushButton("اعتماد")
        self.btn_approve_return.setIcon(QIcon.fromTheme("dialog-ok-apply"))
        self.btn_cancel_return = QPushButton("إلغاء")
        self.btn_cancel_return.setIcon(QIcon.fromTheme("dialog-cancel"))
        self.btn_print_return = QPushButton("طباعة")
        self.btn_print_return.setIcon(QIcon.fromTheme("document-print"))
        toolbar_layout.addWidget(self.btn_return_from_grn)
        toolbar_layout.addWidget(self.btn_return_from_bill)
        toolbar_layout.addWidget(self.btn_direct_return)
        toolbar_layout.addStretch()
        toolbar_layout.addWidget(self.btn_view_edit_return)
        toolbar_layout.addWidget(self.btn_approve_return)
        toolbar_layout.addWidget(self.btn_print_return)
        toolbar_layout.addWidget(self.btn_cancel_return)
        main_layout.addLayout(toolbar_layout)
        self.tab_widget = QTabWidget()
        self.tab_widget.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.grn_for_return_tab = QWidget()
        grn_layout = QVBoxLayout(self.grn_for_return_tab)
        self.grn_table = QTableWidget()
        self.grn_table.setColumnCount(7)
        self.grn_table.setHorizontalHeaderLabels(["الحالة","المخزن","تاريخ الاستلام","أمر الشراء","المستفيد","رقم الاستلام","ID"])
        self.grn_table.setColumnHidden(6,True)
        self._setup_table_props(self.grn_table)
        grn_layout.addWidget(self.grn_table)
        self.tab_widget.addTab(self.grn_for_return_tab, "مستندات استلام للإرجاع")
        self.bill_for_return_tab = QWidget()
        bill_layout = QVBoxLayout(self.bill_for_return_tab)
        self.bill_table = QTableWidget()
        self.bill_table.setColumnCount(8)
        self.bill_table.setHorizontalHeaderLabels(["الحالة","الإجمالي","تاريخ الفاتورة","المستفيد","رقم فاتورة المصدر","رقم الفاتورة (نظام)","النوع","ID"])
        self.bill_table.setColumnHidden(7,True)
        self._setup_table_props(self.bill_table)
        bill_layout.addWidget(self.bill_table)
        self.tab_widget.addTab(self.bill_for_return_tab, "فواتير للإرجاع")
        self.all_returns_tab = QWidget()
        returns_layout = QVBoxLayout(self.all_returns_tab)
        returns_filter_group = QGroupBox("فلترة")
        returns_filter_layout = QHBoxLayout(returns_filter_group)
        self.returns_payee_search_combo = QComboBox()
        self.returns_payee_search_combo.setEditable(True)
        self.returns_payee_search_combo.setPlaceholderText("اكتب للبحث عن مستفيد...")
        self.returns_payee_completer = QCompleter(self)
        self.returns_payee_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.returns_payee_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.returns_payee_search_combo.setCompleter(self.returns_payee_completer)
        self.returns_payee_model = QStringListModel(self)
        self.returns_payee_completer.setModel(self.returns_payee_model)
        self.returns_status_combo = QComboBox()
        self.returns_status_combo.addItems(["الكل", "Draft", "Approved", "Cancelled"])
        returns_filter_layout.addWidget(QLabel("المستفيد:"))
        returns_filter_layout.addWidget(self.returns_payee_search_combo, 1)
        returns_filter_layout.addWidget(QLabel("الحالة:"))
        returns_filter_layout.addWidget(self.returns_status_combo)
        returns_layout.addWidget(returns_filter_group)
        self.returns_table = QTableWidget()
        self.returns_table.setColumnCount(7)
        self.returns_table.setHorizontalHeaderLabels(["الحالة","الإجمالي","التاريخ","المستفيد","رقم المرجع","رقم المرتجع","ID"])
        self.returns_table.setColumnHidden(6,True)
        self._setup_table_props(self.returns_table)
        returns_layout.addWidget(self.returns_table)
        self.tab_widget.addTab(self.all_returns_tab, "جميع مرتجعات المشتريات")
        main_layout.addWidget(self.tab_widget)
        self._update_action_buttons_state()

    def _setup_table_props(self, table:QTableWidget):
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(True)
        table.setAlternatingRowColors(True)
        table.doubleClicked.connect(self.handle_table_double_click_return_tab)

    def _connect_signals(self):
        self.btn_return_from_grn.clicked.connect(self.create_return_from_selected_grn)
        self.btn_return_from_bill.clicked.connect(self.create_return_from_selected_bill)
        self.btn_direct_return.clicked.connect(self.create_direct_return)
        self.btn_view_edit_return.clicked.connect(self.view_edit_selected_return)
        self.btn_approve_return.clicked.connect(self.approve_selected_return)
        self.btn_cancel_return.clicked.connect(self.cancel_selected_return)
        self.btn_print_return.clicked.connect(self._print_selected_return)
        self.tab_widget.currentChanged.connect(self._on_tab_changed)
        for table in [self.grn_table, self.bill_table, self.returns_table]:
            table.selectionModel().selectionChanged.connect(self._update_action_buttons_state)
        self.returns_payee_search_combo.currentTextChanged.connect(self.load_all_purchase_returns)
        self.returns_status_combo.currentIndexChanged.connect(self.load_all_purchase_returns)

    def _load_filter_lookups(self):
        try:
            payee_names = self.purchase_manager.get_all_payee_names_for_filter()
            self.returns_payee_model.setStringList(payee_names)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل بيانات الفلاتر: {e}")
            
    def _apply_permissions(self):
        self.btn_return_from_grn.setEnabled(SessionManager.has_permission(self.PERMISSION_CREATE_RETURN) and SessionManager.has_permission(self.PERMISSION_VIEW_GRN))
        self.btn_return_from_bill.setEnabled(SessionManager.has_permission(self.PERMISSION_CREATE_RETURN) and SessionManager.has_permission(self.PERMISSION_VIEW_BILL))
        self.btn_direct_return.setEnabled(SessionManager.has_permission(self.PERMISSION_CREATE_RETURN))
        can_view_returns = SessionManager.has_permission(self.PERMISSION_VIEW_RETURN)
        self.btn_view_edit_return.setEnabled(can_view_returns)
        self.btn_print_return.setEnabled(can_view_returns) 
        self.btn_approve_return.setEnabled(can_view_returns and SessionManager.has_permission(self.PERMISSION_APPROVE_RETURN))
        self.btn_cancel_return.setEnabled(can_view_returns and SessionManager.has_permission(self.PERMISSION_CANCEL_RETURN))
        self.tab_widget.setTabVisible(0, SessionManager.has_permission(self.PERMISSION_VIEW_GRN))
        self.tab_widget.setTabVisible(1, SessionManager.has_permission(self.PERMISSION_VIEW_BILL))
        self.tab_widget.setTabVisible(2, SessionManager.has_permission(self.PERMISSION_VIEW_RETURN))

    def _on_tab_changed(self, index):
        self.refresh_current_tab()

    def refresh_current_tab(self):
        index = self.tab_widget.currentIndex()
        if index == 0: self.load_grns_for_return()
        elif index == 1: self.load_bills_for_return()
        elif index == 2: self.load_all_purchase_returns()
        self._update_action_buttons_state()

    def _update_action_buttons_state(self):
        idx = self.tab_widget.currentIndex()
        self.current_return_id = None
        is_return_selected = (idx == 2 and self.returns_table.selectionModel().hasSelection())
        current_status = ""
        if is_return_selected:
            row = self.returns_table.currentRow()
            id_item = self.returns_table.item(row, 6)
            status_item = self.returns_table.item(row, 0)
            if id_item and id_item.text().isdigit(): self.current_return_id = int(id_item.text())
            if status_item: current_status = status_item.text().lower()
        can_view_return = SessionManager.has_permission(self.PERMISSION_VIEW_RETURN)
        can_approve_return = SessionManager.has_permission(self.PERMISSION_APPROVE_RETURN)
        can_cancel_return = SessionManager.has_permission(self.PERMISSION_CANCEL_RETURN)
        is_draft = (current_status == 'draft')
        self.btn_view_edit_return.setEnabled(is_return_selected and can_view_return)
        self.btn_approve_return.setEnabled(is_return_selected and is_draft and can_approve_return)
        self.btn_cancel_return.setEnabled(is_return_selected and current_status in ['draft', 'approved'] and can_cancel_return)
        self.btn_print_return.setEnabled(is_return_selected and current_status != 'cancelled' and can_view_return)
        grn_sel = (idx == 0 and self.grn_table.selectionModel().hasSelection())
        bill_sel = (idx == 1 and self.bill_table.selectionModel().hasSelection())
        self.btn_return_from_grn.setEnabled(grn_sel and SessionManager.has_permission(self.PERMISSION_CREATE_RETURN))
        self.btn_return_from_bill.setEnabled(bill_sel and SessionManager.has_permission(self.PERMISSION_CREATE_RETURN))
        
    def load_grns_for_return(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW_GRN): return
        try:
            # ▼▼▼ بداية التعديل: استدعاء الدالة الجديدة ▼▼▼
            grns_data = self.purchase_manager.get_grns_for_return()
            # ▲▲▲ نهاية التعديل ▲▲▲
            self.grn_table.setRowCount(0)
            if grns_data:
                for grn in grns_data:
                    row = self.grn_table.rowCount(); self.grn_table.insertRow(row)
                    self.grn_table.setItem(row, 0, QTableWidgetItem(grn['status']))
                    self.grn_table.setItem(row, 1, QTableWidgetItem(grn['warehouse_name']))
                    self.grn_table.setItem(row, 2, QTableWidgetItem(grn['receipt_date']))
                    self.grn_table.setItem(row, 3, QTableWidgetItem(grn.get('po_number', '')))
                    self.grn_table.setItem(row, 4, QTableWidgetItem(grn.get('payee_name', '')))
                    self.grn_table.setItem(row, 5, QTableWidgetItem(grn['grn_number']))
                    self.grn_table.setItem(row, 6, QTableWidgetItem(str(grn['id'])))
        except Exception as e: QMessageBox.critical(self, "خطأ", f"فشل تحميل مستندات الاستلام: {e}")

    def load_bills_for_return(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW_BILL): return
        try:
            # ▼▼▼ بداية التعديل: استدعاء الدالة الجديدة ▼▼▼
            bills_data = self.purchase_manager.get_bills_for_return()
            # ▲▲▲ نهاية التعديل ▲▲▲
            self.bill_table.setRowCount(0)
            if bills_data:
                for bill in bills_data:
                    row = self.bill_table.rowCount(); self.bill_table.insertRow(row)
                    self.bill_table.setItem(row, 0, QTableWidgetItem(bill['status']))
                    self.bill_table.setItem(row, 1, QTableWidgetItem(f"{float(bill['total_amount']):.2f}"))
                    self.bill_table.setItem(row, 2, QTableWidgetItem(bill['bill_date']))
                    self.bill_table.setItem(row, 3, QTableWidgetItem(bill.get('payee_name', '')))
                    self.bill_table.setItem(row, 4, QTableWidgetItem(bill.get('vendor_bill_number','')))
                    self.bill_table.setItem(row, 5, QTableWidgetItem(bill['bill_number']))
                    self.bill_table.setItem(row, 6, QTableWidgetItem("مباشرة" if bill['bill_type'] == 'DirectPurchase' else "قياسية"))
                    self.bill_table.setItem(row, 7, QTableWidgetItem(str(bill['id'])))
        except Exception as e: QMessageBox.critical(self, "خطأ", f"فشل تحميل فواتير الموردين: {e}")

    def load_all_purchase_returns(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW_RETURN): return
        try:
            filters = {
                'payee_name_like': self.returns_payee_search_combo.currentText(),
                'status': self.returns_status_combo.currentText()
            }
            returns_data = self.purchase_manager.get_purchase_returns_for_report(filters)
            self.returns_table.setRowCount(0)
            if returns_data:
                for ret in returns_data:
                    row = self.returns_table.rowCount(); self.returns_table.insertRow(row)
                    self.returns_table.setItem(row, 0, QTableWidgetItem(ret['status']))
                    self.returns_table.setItem(row, 1, QTableWidgetItem(f"{float(ret['total_amount']):.2f}"))
                    self.returns_table.setItem(row, 2, QTableWidgetItem(ret['return_date']))
                    self.returns_table.setItem(row, 3, QTableWidgetItem(ret.get('payee_name', '')))
                    self.returns_table.setItem(row, 4, QTableWidgetItem(ret.get('vendor_ref_number','')))
                    self.returns_table.setItem(row, 5, QTableWidgetItem(ret['return_number']))
                    self.returns_table.setItem(row, 6, QTableWidgetItem(str(ret['id'])))
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل المرتجعات: {e}")
                
    def handle_table_double_click_return_tab(self, model_index):
        if self.tab_widget.currentIndex() == 2 and model_index.isValid(): self.view_edit_selected_return()

    def _get_selected_id_from_table(self, table: QTableWidget, id_col_index: int) -> int | None:
        selected_rows = table.selectionModel().selectedRows()
        if not selected_rows: return None
        id_item = table.item(selected_rows[0].row(), id_col_index)
        return int(id_item.text()) if id_item else None

    def create_return_from_selected_grn(self):
        grn_id = self._get_selected_id_from_table(self.grn_table, 6)
        if grn_id: 
            dialog = PurchaseReturnEntryDialog(self.purchase_manager, self.user_id, from_grn_id=grn_id, parent=self)
            dialog.return_saved_signal.connect(self._refresh_returns_and_reset_filter)
            dialog.exec()
        else: 
            QMessageBox.warning(self,"تنبيه","اختر مستند استلام أولاً.")

    def create_return_from_selected_bill(self):
        bill_id = self._get_selected_id_from_table(self.bill_table, 7)
        if bill_id: 
            dialog = PurchaseReturnEntryDialog(self.purchase_manager, self.user_id, from_bill_id=bill_id, parent=self)
            dialog.return_saved_signal.connect(self._refresh_returns_and_reset_filter)
            dialog.exec()
        else: 
            QMessageBox.warning(self,"تنبيه","اختر فاتورة مورد أولاً.")

    def create_direct_return(self):
        dialog = PurchaseReturnEntryDialog(self.purchase_manager, self.user_id, parent=self)
        dialog.return_saved_signal.connect(self._refresh_returns_and_reset_filter)
        dialog.exec()

    def view_edit_selected_return(self):
        return_id = self._get_selected_id_from_table(self.returns_table, 6)
        if return_id: 
            dialog = PurchaseReturnEntryDialog(self.purchase_manager, self.user_id, return_id=return_id, parent=self)
            dialog.return_saved_signal.connect(self._refresh_returns_and_reset_filter)
            dialog.exec()
        else: 
            QMessageBox.warning(self,"تنبيه","اختر مرتجعًا للعرض/التعديل.")
        
    def _perform_action_on_selected_return(self, action_func, action_name: str, confirmation_msg: str, allowed_statuses: list):
        selected_rows = self.returns_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self,"تنبيه", f"اختر مرتجعًا لـ{action_name}.")
            return
        row = selected_rows[0].row()
        return_id = int(self.returns_table.item(row, 6).text())
        status = self.returns_table.item(row, 0).text().lower()
        if status not in allowed_statuses:
            QMessageBox.information(self,"معلومة", f"لا يمكن {action_name} لمرتجع بحالة '{status}'.")
            return
        reply = QMessageBox.question(self, f"تأكيد {action_name}", confirmation_msg, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No: return
        try:
            success, message,_ = action_func(return_id, self.user_id)
            if success:
                QMessageBox.information(self, "نجاح", message)
                self._refresh_returns_and_reset_filter(return_id)
            else:
                QMessageBox.critical(self, "فشل", message)
        except (ValidationError, DatabaseError, WorkflowError, PermissionError) as e:
            QMessageBox.critical(self, f"خطأ في {action_name}", str(e))
        except Exception as e:
            QMessageBox.critical(self, "خطأ غير متوقع", f"فشل {action_name} المرتجع: {e}\n{traceback.format_exc()}")
            
    def approve_selected_return(self):
        self._perform_action_on_selected_return(lambda rid, uid: self.purchase_manager.approve_purchase_return(rid, uid), "اعتماد", "هل أنت متأكد من اعتماد هذا المرتجع؟", ["draft"])

    def cancel_selected_return(self):
        self._perform_action_on_selected_return(lambda rid, uid: self.purchase_manager.cancel_purchase_return(rid, uid, "Cancelled by user"), "إلغاء", "هل أنت متأكد من إلغاء هذا المرتجع؟", ["draft", "approved"])

    @pyqtSlot(int)
    def refresh_all_return_lists(self, return_id_to_select=None):
        current_tab_index = self.tab_widget.currentIndex()
        self.load_grns_for_return()
        self.load_bills_for_return()
        self.load_all_purchase_returns()
        if return_id_to_select and current_tab_index == 2:
            for r in range(self.returns_table.rowCount()):
                if self.returns_table.item(r, 6).text() == str(return_id_to_select): 
                    self.returns_table.selectRow(r)
                    break
        self._update_action_buttons_state()

    @pyqtSlot(int)
    def _refresh_returns_and_reset_filter(self, return_id_to_select=None):
        self.returns_status_combo.blockSignals(True)
        self.returns_status_combo.setCurrentIndex(0) 
        self.returns_status_combo.blockSignals(False)
        self.refresh_all_return_lists(return_id_to_select)

    def _print_selected_return(self):
        if self.current_return_id is None:
            QMessageBox.warning(self, "خطأ", "الرجاء تحديد مردود مشتريات للطباعة.")
            return
        if not SessionManager.has_permission(self.PERMISSION_VIEW_RETURN): 
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لطباعة مردودات المشتريات.")
            return
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.purchase_manager.generate_purchase_return_pdf(self.current_return_id)
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if file_path:
                suggested_filename = os.path.basename(file_path)
                save_path, _ = QFileDialog.getSaveFileName(
                    self, "حفظ مردود المشتريات كـ PDF", suggested_filename, "PDF Files (*.pdf)"
                )
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ مردود المشتريات بنجاح في:\n{save_path}")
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
                        
if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    class SessionManager:
        _current_user = {"id": 1, "username": "test_user"}
        _permissions = {p: True for p in [
            "purchases.grn.view", "purchases.bill.view", "purchases.return.view", 
            "purchases.return.create", "purchases.return.edit", 
            "purchases.return.approve", "purchases.return.cancel"
        ]}
        @staticmethod
        def get_current_user_id(): 
            return SessionManager._current_user["id"]
        @staticmethod
        def has_permission(key): 
            return SessionManager._permissions.get(key, False)
    main_window = PurchaseReturnWidget()
    main_window.show()
    sys.exit(app.exec())