import datetime
import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QDateEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QTabWidget, QTextEdit, QSpinBox, QDoubleSpinBox,
    QCheckBox, QDialog, QDialogButtonBox, QGroupBox, QSplitter, QFrame,
    QCompleter,QApplication,QScrollArea,QAbstractItemView,QFileDialog,QStackedWidget
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal, pyqtSlot, QStringListModel,QUrl
from PyQt6.QtGui import QFont, QIcon,QDesktopServices
import sys
from functools import partial # <-- استيراد ضروري للتحديث الديناميكي
from modules.purchases.purchase_manager import PurchaseManager
from modules.inventory.item_manager import ItemManager # <-- استيراد ضروري لجلب الوحدات
from core.session_manager import SessionManager
from modules.purchases.item_selection_dialog import ItemSelectionDialog 
import traceback

class CustomDoubleSpinBox(QDoubleSpinBox):
    """
    فئة مخصصة من QDoubleSpinBox تقوم بإزالة الأصفار العشرية
    الزائدة عند عرض القيمة.
    """
    def textFromValue(self, value: float) -> str:
        # استخدام التنسيق 'g' لإزالة الأصفار غير الهامة تلقائيًا
        return f"{value:g}"
# --- نهاية الإضافة ---

class WarehouseSelectionDialog(QDialog):
    def __init__(self, warehouses, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تحديد المخزن المستلم")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.selected_warehouse_id = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("أمر الشراء يحتوي على بنود لعدة مخازن.\nالرجاء تحديد المخزن الذي تريد إنشاء مستند استلام له:"))

        self.warehouse_combo = QComboBox()
        for wh in warehouses:
            self.warehouse_combo.addItem(wh['name'], wh['id'])
        layout.addWidget(self.warehouse_combo)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def accept(self):
        self.selected_warehouse_id = self.warehouse_combo.currentData()
        super().accept()

    def get_selected_warehouse_id(self):
        return self.selected_warehouse_id

class PurchaseUIStyles:
    HEADER_FONT = QFont("Arial", 12, QFont.Weight.Bold)
    @staticmethod
    def get_status_style_sheet(status_text):
        if status_text is None: status_text = ''
        status_lower = status_text.lower()
        if status_lower in ["draft", "مسودة"]: return "color: #E67E22; font-weight: bold;"
        elif status_lower in ["completed", "معتمد", "billed", "partially returned"]: return "color: #2ECC71; font-weight: bold;"
        elif status_lower in ["cancelled", "ملغى"]: return "color: #E74C3C; font-weight: bold;"
        return "font-weight: bold;"

# In file: goods_receipt_widget.py

class GoodsReceiptEntryDialog(QDialog):
    grn_saved_signal = pyqtSignal(int)

    PERMISSION_CREATE = "purchases.grn.create"
    PERMISSION_EDIT = "purchases.grn.edit"

    def __init__(self, purchase_manager: PurchaseManager, user_id: int, po_id: int = None, grn_id: int = None, warehouse_id_from_po: int = None,is_post_edit=False, parent=None):
        super().__init__(parent)
        self.purchase_manager = purchase_manager
        self.item_manager = ItemManager()
        self.user_id = user_id
        self.linked_po_id = po_id
        self.current_grn_id = grn_id
        self.selected_warehouse_id = warehouse_id_from_po
        self.is_post_edit = is_post_edit
        self.current_grn_status = "Draft"

        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumSize(950, 700)

        self._init_ui()
        self._connect_signals()
        self.load_initial_lookups()

        if self.current_grn_id:
            self.setWindowTitle("تعديل مستند استلام بضاعة")
            self._load_grn_data()
        elif self.linked_po_id:
            self.setWindowTitle("إنشاء استلام من أمر شراء")
            self._load_from_po()
        else:
            self.setWindowTitle("إنشاء مستند استلام يدوي")
            self._prepare_new_manual_grn()
        
        self._apply_dialog_permissions_and_state()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        form_container_widget = QWidget()
        form_container_widget.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        form_layout_main = QVBoxLayout(form_container_widget)
        form_layout_main.setSpacing(15)

        # Top bar
        top_bar_layout = QHBoxLayout()
        self.grn_number_label = QLabel("...")
        self.grn_number_label.setFont(PurchaseUIStyles.HEADER_FONT)
        self.grn_status_label = QLabel("مسودة")
        self.grn_status_label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        top_bar_layout.addWidget(QLabel("<b>رقم المستند:</b>"))
        top_bar_layout.addWidget(self.grn_number_label)
        top_bar_layout.addSpacing(40)
        top_bar_layout.addWidget(QLabel("<b>الحالة:</b>"))
        top_bar_layout.addWidget(self.grn_status_label)
        top_bar_layout.addStretch()
        form_layout_main.addLayout(top_bar_layout)

        # Header Details
        header_group = QGroupBox("البيانات الأساسية")
        header_group.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        details_layout = QHBoxLayout(header_group)
        right_form = QFormLayout()
        self.po_display_label = QLabel("غير مرتبط")
        self.po_display_label.setStyleSheet("font-weight: bold;")
        self.payee_type_combo = QComboBox()
        self.payee_type_combo.addItems(["اختر النوع...", "مورد", "عميل", "حساب آخر", "مستفيد خارجي"])
        self.payee_input_stack = QStackedWidget()
        self.payee_input_stack.addWidget(QWidget())
        self.vendor_combo = QComboBox(); self.vendor_combo.setPlaceholderText("اختر موردًا...")
        self.payee_input_stack.addWidget(self.vendor_combo)
        self.customer_combo = QComboBox(); self.customer_combo.setPlaceholderText("اختر عميلاً...")
        self.payee_input_stack.addWidget(self.customer_combo)
        self.account_combo = QComboBox(); self.account_combo.setPlaceholderText("اختر حسابًا...")
        self.payee_input_stack.addWidget(self.account_combo)
        self.external_payee_input = QLineEdit(); self.external_payee_input.setPlaceholderText("ادخل اسم المستفيد الخارجي...")
        self.payee_input_stack.addWidget(self.external_payee_input)
        self.receipt_date_edit = QDateEdit(QDate.currentDate())
        self.receipt_date_edit.setCalendarPopup(True)
        self.receipt_date_edit.setDisplayFormat("yyyy-MM-dd")
        right_form.addRow("أمر الشراء المرتبط:", self.po_display_label)
        right_form.addRow("نوع المستفيد*:", self.payee_type_combo)
        right_form.addRow("المستفيد*:", self.payee_input_stack)
        right_form.addRow("تاريخ الاستلام*:", self.receipt_date_edit)
        left_form = QFormLayout()
        self.warehouse_combo = QComboBox()
        self.warehouse_combo.setPlaceholderText("اختر مخزن الاستلام...")
        self.vendor_doc_number_edit = QLineEdit()
        self.vendor_doc_number_edit.setPlaceholderText("رقم فاتورة المورد أو إشعار التسليم")
        left_form.addRow("المخزن المستلم*:", self.warehouse_combo)
        left_form.addRow("رقم مستند المصدر:", self.vendor_doc_number_edit)
        details_layout.addLayout(right_form)
        details_layout.addLayout(left_form)
        form_layout_main.addWidget(header_group)

        # Items Section
        items_group = QGroupBox("بنود الاستلام")
        items_group.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        items_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        
        # --- هذا هو التعريف الصحيح والموحد لأسماء الأعمدة ---
        self.col_notes = 0
        self.col_unit_cost = 1
        self.col_qty_received = 2
        self.col_uom = 3
        self.col_qty_prev_received = 4
        self.col_qty_ordered = 5
        self.col_item_name = 6
        self.col_item_code = 7
        self.col_po_item_id_hidden = 8
        self.col_item_id_hidden = 9
        self.col_base_uom_data_hidden = 10

        self.items_table.setColumnCount(11)
        self.items_table.setHorizontalHeaderLabels([
            "ملاحظات", "تكلفة الوحدة*", "الكمية المستلمة*", "الوحدة*", 
            "المستلم سابقاً", "الكمية المطلوبة", "اسم الصنف", "كود الصنف", 
            "POItemID", "ItemID", "BaseUOMData"
        ])

        self.items_table.setColumnHidden(self.col_po_item_id_hidden, True)
        self.items_table.setColumnHidden(self.col_item_id_hidden, True)
        self.items_table.setColumnHidden(self.col_base_uom_data_hidden, True)

        header = self.items_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(self.col_item_name, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.col_notes, QHeaderView.ResizeMode.Stretch)
        items_layout.addWidget(self.items_table)
        
        item_actions_layout = QHBoxLayout()
        self.add_manual_item_button = QPushButton("إضافة صنف")
        self.add_manual_item_button.setIcon(QIcon.fromTheme("list-add"))
        self.remove_item_button = QPushButton("حذف الصنف")
        self.remove_item_button.setIcon(QIcon.fromTheme("list-remove"))
        item_actions_layout.addWidget(self.add_manual_item_button)
        item_actions_layout.addWidget(self.remove_item_button)
        item_actions_layout.addStretch()
        items_layout.addLayout(item_actions_layout)
        form_layout_main.addWidget(items_group)

        # Notes Section
        notes_group = QGroupBox("ملاحظات")
        notes_layout = QVBoxLayout(notes_group)
        self.notes_edit = QTextEdit()
        self.notes_edit.setFixedHeight(60)
        notes_layout.addWidget(self.notes_edit)
        form_layout_main.addWidget(notes_group)
        
        scroll_area.setWidget(form_container_widget)
        main_layout.addWidget(scroll_area)

        # Buttons
        self.button_box = QDialogButtonBox()
        self.button_box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.save_button = self.button_box.addButton("حفظ", QDialogButtonBox.ButtonRole.AcceptRole)
        self.close_button = self.button_box.addButton("إغلاق", QDialogButtonBox.ButtonRole.RejectRole)
        main_layout.addWidget(self.button_box)

    def _connect_signals(self):
        self.save_button.clicked.connect(self.save_grn)
        self.close_button.clicked.connect(self.reject)
        self.add_manual_item_button.clicked.connect(self.open_manual_item_selection)
        self.remove_item_button.clicked.connect(self.remove_selected_item_row)
        self.payee_type_combo.currentIndexChanged.connect(self.payee_input_stack.setCurrentIndex)

    def load_initial_lookups(self):
        try:
            warehouses = self.purchase_manager.get_active_warehouses_for_selection()
            self.warehouse_combo.clear()
            self.warehouse_combo.addItem("اختر مخزنًا...", None)
            if warehouses:
                for w in warehouses: self.warehouse_combo.addItem(w['name'], w['id'])
            
            self.vendor_combo.clear(); self.vendor_combo.addItem("اختر موردًا...", None)
            vendors = self.purchase_manager.get_active_vendors_for_selection()
            if vendors:
                for v in vendors: self.vendor_combo.addItem(v['full_name_company'], v)
            
            self.customer_combo.clear(); self.customer_combo.addItem("اختر عميلاً...", None)
            customers = self.purchase_manager.get_customers_for_selection()
            if customers:
                for c in customers: self.customer_combo.addItem(c['full_name_company'], c['id'])

            self.account_combo.clear(); self.account_combo.addItem("اختر حسابًا...", None)
            accounts = self.purchase_manager.get_sub_accounts_for_po()
            if accounts:
                for acc in accounts: self.account_combo.addItem(f"{acc['account_code']} - {acc['account_name']}", acc['id'])
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل", f"فشل في تحميل البيانات الأولية: {e}")

    def _load_grn_data(self):
        if not self.current_grn_id: return
        try:
            grn_data = self.purchase_manager.get_goods_receipt_details(self.current_grn_id)
            if not grn_data or not grn_data.get('header'):
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على مستند الاستلام."); self.reject(); return
            
            header = grn_data['header']
            items = grn_data['items']

            self.grn_number_label.setText(header.get('grn_number', ''))
            self.current_grn_status = header.get('status', 'Draft')
            self.grn_status_label.setText(self.current_grn_status)
            self.receipt_date_edit.setDate(QDate.fromString(header.get('receipt_date', QDate.currentDate().toString("yyyy-MM-dd")), "yyyy-MM-dd"))
            
            if header.get('purchase_order_id'):
                self.linked_po_id = header['purchase_order_id']
                self.po_display_label.setText(header.get('po_number', 'غير معروف'))
            else:
                self.po_display_label.setText("لا يوجد (يدوي)")
            
            payee_type = header.get('payee_type')
            payee_id = header.get('payee_id')
            
            # --- بداية التعديل: إكمال منطق اختيار جميع أنواع المستفيدين ---
            if payee_type == 'vendor':
                self.payee_type_combo.setCurrentIndex(1)
                for i in range(self.vendor_combo.count()):
                    vendor_data = self.vendor_combo.itemData(i)
                    if isinstance(vendor_data, dict) and vendor_data.get('id') == payee_id:
                        self.vendor_combo.setCurrentIndex(i)
                        break
            elif payee_type == 'customer':
                self.payee_type_combo.setCurrentIndex(2)
                # إضافة: معالجة العميل
                customer_idx = self.customer_combo.findData(payee_id)
                if customer_idx != -1: self.customer_combo.setCurrentIndex(customer_idx)
            elif payee_type == 'account':
                self.payee_type_combo.setCurrentIndex(3)
                # إضافة: معالجة الحساب
                account_idx = self.account_combo.findData(payee_id)
                if account_idx != -1: self.account_combo.setCurrentIndex(account_idx)
            elif payee_type == 'external':
                self.payee_type_combo.setCurrentIndex(4)
                self.external_payee_input.setText(header.get('external_payee_name', ''))
            else:
                self.payee_type_combo.setCurrentIndex(0)
            # --- نهاية التعديل ---

            is_linked_to_po = bool(self.linked_po_id)
            self.payee_type_combo.setEnabled(not is_linked_to_po)
            self.payee_input_stack.setEnabled(not is_linked_to_po)
            
            wh_idx = self.warehouse_combo.findData(header.get('warehouse_id'))
            if wh_idx != -1: self.warehouse_combo.setCurrentIndex(wh_idx)

            self.notes_edit.setPlainText(header.get('notes', ''))
            self._populate_items_table(items, from_po=is_linked_to_po)

        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل بيانات مستند الاستلام: {e}"); self.reject()
            
    def _load_from_po(self):
        if not self.linked_po_id or not self.selected_warehouse_id:
            QMessageBox.warning(self, "خطأ", "لم يتم تحديد أمر شراء أو مخزن."); self.reject(); return

        try:
            self.grn_number_label.setText(self.purchase_manager.generate_grn_number())
            self.grn_status_label.setText("مسودة")
            po_details = self.purchase_manager.get_purchase_order_details(self.linked_po_id)
            if not po_details:
                QMessageBox.critical(self, "خطأ", "فشل في تحميل تفاصيل أمر الشراء."); self.reject(); return

            po_header = po_details['header']
            po_items_full_data = po_details['items']
            self.po_display_label.setText(po_header.get('po_number', 'غير معروف'))

            # --- بداية التعديل: إكمال منطق اختيار جميع أنواع المستفيدين ---
            payee_type = po_header.get('payee_type')
            payee_id = po_header.get('payee_id')
            
            if payee_type == 'vendor':
                self.payee_type_combo.setCurrentIndex(1)
                for i in range(self.vendor_combo.count()):
                    vendor_data = self.vendor_combo.itemData(i)
                    if isinstance(vendor_data, dict) and vendor_data.get('id') == payee_id:
                        self.vendor_combo.setCurrentIndex(i)
                        break
            elif payee_type == 'customer':
                self.payee_type_combo.setCurrentIndex(2)
                # إضافة: معالجة العميل
                customer_idx = self.customer_combo.findData(payee_id)
                if customer_idx != -1: self.customer_combo.setCurrentIndex(customer_idx)
            elif payee_type == 'account':
                self.payee_type_combo.setCurrentIndex(3)
                # إضافة: معالجة الحساب
                account_idx = self.account_combo.findData(payee_id)
                if account_idx != -1: self.account_combo.setCurrentIndex(account_idx)
            elif payee_type == 'external':
                self.payee_type_combo.setCurrentIndex(4)
                self.external_payee_input.setText(po_header.get('external_payee_name', ''))
            
            # تعطيل الحقول لمنع التغيير اليدوي
            self.payee_type_combo.setEnabled(False)
            self.payee_input_stack.setEnabled(False)
            # --- نهاية التعديل ---
            
            wh_idx = self.warehouse_combo.findData(self.selected_warehouse_id)
            if wh_idx != -1: self.warehouse_combo.setCurrentIndex(wh_idx)
            self.warehouse_combo.setEnabled(False)

            items_for_selected_warehouse = [item for item in po_items_full_data if item['warehouse_id'] == self.selected_warehouse_id]
            
            grn_items_to_load = []
            for po_item in items_for_selected_warehouse:
                qty_ordered_base = float(po_item.get('quantity_in_base_unit', 0))
                qty_prev_received_base = float(po_item.get('received_quantity', 0))
                remaining_to_receive_base = qty_ordered_base - qty_prev_received_base

                if remaining_to_receive_base > 0.001:
                    item_data_for_table = dict(po_item)
                    item_data_for_table['item_name'] = po_item.get('item_name', po_item.get('description',''))
                    item_data_for_table['unit_cost'] = float(po_item.get('landed_unit_cost', po_item.get('price_in_selected_unit', 0.0)))
                    item_data_for_table['purchase_order_item_id'] = po_item.get('id')
                    item_data_for_table['notes'] = ''
                    grn_items_to_load.append(item_data_for_table)

            if not grn_items_to_load:
                QMessageBox.information(self, "معلومة", "تم استلام جميع البنود المخصصة لهذا المخزن بالكامل.")
            
            self._populate_items_table(grn_items_to_load, from_po=True)

        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ", f"فشل تحميل البيانات من أمر الشراء: {e}"); self.reject()
            
    def _prepare_new_manual_grn(self):
        try:
            self.grn_number_label.setText(self.purchase_manager.generate_grn_number())
        except Exception as e:
            self.grn_number_label.setText("خطأ!")
        self.grn_status_label.setText("مسودة")
        self.po_display_label.setText("لا يوجد (يدوي)")
        self.payee_type_combo.setEnabled(True)
        self.payee_input_stack.setEnabled(True)
        self.payee_type_combo.setCurrentIndex(0)
        self.warehouse_combo.setCurrentIndex(0)
        self.items_table.setRowCount(0)
        self.add_manual_item_button.setEnabled(True)





    def _populate_items_table(self, items_data, from_po=False):
        """
        (النسخة النهائية المصححة 100%)
        تقوم بتعبئة جدول البنود بالبيانات، معالجة جميع الحالات.
        """
        self.items_table.setRowCount(0)
        self.items_table.blockSignals(True) # منع الإشارات لتسريع التعبئة

        for item in items_data:
            row_pos = self.items_table.rowCount()
            self.items_table.insertRow(row_pos)

            item_id = int(item.get('item_id', 0))
            po_item_id = item.get('purchase_order_item_id') or item.get('id')

            # 1. جلب وتخزين الكميات بالوحدة الأساسية للمقارنة
            qty_ordered_base = 0.0
            qty_prev_received_base = 0.0

            if from_po:
                qty_ordered_base = float(item.get('quantity_in_base_unit') or 0.0)
                qty_prev_received_base = float(item.get('received_quantity') or 0.0)
            else:
                qty_ordered_base = float(item.get('quantity_ordered_base') or 0.0)
                total_received_on_po_line = float(item.get('quantity_received_previously_base') or 0.0)
                qty_on_this_grn_line_base = float(item.get('quantity_received_in_base_unit') or 0.0)
                qty_prev_received_base = total_received_on_po_line - qty_on_this_grn_line_base
            
            base_data = {'ordered': qty_ordered_base, 'prev_received': qty_prev_received_base}
            self.items_table.setItem(row_pos, self.col_base_uom_data_hidden, QTableWidgetItem(str(base_data)))

            # 2. تعبئة البيانات الأساسية
            self.items_table.setItem(row_pos, self.col_item_id_hidden, QTableWidgetItem(str(item_id)))
            self.items_table.setItem(row_pos, self.col_po_item_id_hidden, QTableWidgetItem(str(po_item_id or '')))
            
            item_code_cell = QTableWidgetItem(item.get('item_code', ''))
            item_name_cell = QTableWidgetItem(item.get('item_name', ''))
            item_code_cell.setFlags(item_code_cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            item_name_cell.setFlags(item_name_cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.items_table.setItem(row_pos, self.col_item_code, item_code_cell)
            self.items_table.setItem(row_pos, self.col_item_name, item_name_cell)

            # 3. إعداد واختيار الوحدة الصحيحة
            uom_combo = QComboBox()
            available_units = self.item_manager.get_units_for_item(item_id)
            if available_units:
                for unit in available_units:
                    uom_combo.addItem(unit['name'], unit) # تخزين القاموس الكامل للوحدة
            
            # --- بداية التصحيح: منطق جديد ودقيق للبحث عن الوحدة ---
            target_uom_id = item.get('unit_of_measure_id')
            if target_uom_id:
                # المرور على كل عنصر في القائمة المنسدلة
                for i in range(uom_combo.count()):
                    # جلب بيانات الوحدة (القاموس) المخزنة في العنصر
                    item_data = uom_combo.itemData(i)
                    # التحقق مما إذا كان المعرّف في القاموس يطابق المعرّف المطلوب
                    if isinstance(item_data, dict) and item_data.get('id') == target_uom_id:
                        uom_combo.setCurrentIndex(i) # تحديد هذا العنصر كخيار حالي
                        break # الخروج من الحلقة بعد العثور على الوحدة
            # --- نهاية التصحيح ---
            
            self.items_table.setCellWidget(row_pos, self.col_uom, uom_combo)
            uom_combo.currentIndexChanged.connect(partial(self._on_uom_changed, row_pos))

            # 4. إعداد أعمدة الكميات وعرضها بالتنسيق الصحيح
            qty_ordered_cell = QTableWidgetItem("0")
            qty_prev_rec_cell = QTableWidgetItem("0")
            qty_ordered_cell.setFlags(qty_ordered_cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            qty_prev_rec_cell.setFlags(qty_prev_rec_cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.items_table.setItem(row_pos, self.col_qty_ordered, qty_ordered_cell)
            self.items_table.setItem(row_pos, self.col_qty_prev_received, qty_prev_rec_cell)

            self._update_display_quantities(row_pos)

            # 5. تعبئة حقل "الكمية المستلمة"
            qty_received_spin = CustomDoubleSpinBox()
            qty_received_spin.setRange(0, 9999999)
            qty_received_spin.setValue(float(item.get('quantity_received_in_selected_unit', 0.0)))
            self.items_table.setCellWidget(row_pos, self.col_qty_received, qty_received_spin)

            # 6. تعبئة حقل "تكلفة الوحدة"
            unit_cost_spin = CustomDoubleSpinBox()
            unit_cost_spin.setRange(0, 99999999.99)
            unit_cost_spin.setDecimals(4)
            cost_value = item.get('unit_cost', item.get('landed_unit_cost', item.get('price_in_selected_unit', 0.0)))
            unit_cost_spin.setValue(float(cost_value or 0.0))
            self.items_table.setCellWidget(row_pos, self.col_unit_cost, unit_cost_spin)
            
            # 7. تعبئة الملاحظات
            notes_cell_edit = QLineEdit(item.get('notes',''))
            self.items_table.setCellWidget(row_pos, self.col_notes, notes_cell_edit)

        self.items_table.blockSignals(False)
        
    def _on_uom_changed(self, row, index):
        """
        (دالة جديدة)
        تُستدعى عند تغيير الوحدة في القائمة المنسدلة لصف معين.
        """
        self._update_display_quantities(row)
            

    def _update_display_quantities(self, row):
        uom_combo = self.items_table.cellWidget(row, self.col_uom)
        if not uom_combo: return
        
        current_uom_data = uom_combo.currentData()
        factor = float(current_uom_data.get('conversion_factor', 1))
        
        base_data_item = self.items_table.item(row, self.col_base_uom_data_hidden)
        if not base_data_item: return
        
        try:
            base_data = eval(base_data_item.text())
            qty_ordered_base = float(base_data.get('ordered', 0.0))
            qty_prev_received_base = float(base_data.get('prev_received', 0.0))
        except: return

        if factor > 0:
            display_ordered = qty_ordered_base / factor
            display_prev_received = qty_prev_received_base / factor
            self.items_table.item(row, self.col_qty_ordered).setText(f"{display_ordered:g}")
            self.items_table.item(row, self.col_qty_prev_received).setText(f"{display_prev_received:g}")

    def open_manual_item_selection(self):
        if not (self.current_grn_status == 'Draft' or self.current_grn_id is None):
            QMessageBox.warning(self, "غير مسموح", "لا يمكن إضافة بنود إلا إذا كان المستند في حالة 'مسودة' أو جديدًا.")
            return

        dialog = ItemSelectionDialog(self.purchase_manager, self, multi_select=True)
        if dialog.exec():
            selected_items = dialog.get_selected_items()
            for item_data_dialog in selected_items:
                self.add_item_to_table_manually(item_data_dialog)

    def add_item_to_table_manually(self, item_data):
        # This function should add a new row to the items_data list and then call _populate_items_table
        # For now, let's just create the row data and append
        current_items = self._collect_grn_data()['items'] if self.items_table.rowCount() > 0 else []
        new_item_data = {
            'item_id': item_data.get('id'),
            'item_code': item_data.get('item_code'),
            'item_name': item_data.get('name_ar'),
            'unit_of_measure_id': item_data.get('base_unit_of_measure_id'),
            'quantity_received_in_selected_unit': 1.0,
            'unit_cost': item_data.get('default_purchase_price', 0.0),
            'notes': ''
        }
        
        # Combine existing and new items, then repopulate
        all_items_data = current_items + [new_item_data]
        self._populate_items_table(all_items_data, from_po=False)

    def remove_selected_item_row(self):
        current_row = self.items_table.currentRow()
        if current_row >= 0:
            self.items_table.removeRow(current_row)
        else:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد صف لحذفه.")

    def _apply_dialog_permissions_and_state(self):
        can_create = SessionManager.has_permission(self.PERMISSION_CREATE)
        is_draft = self.current_grn_status.lower() in ['draft', 'مسودة']
        is_new = self.current_grn_id is None

        can_save = (is_new and can_create) or (is_draft and can_create) or self.is_post_edit
        self.save_button.setEnabled(can_save)

        is_header_editable = is_new or is_draft
        self.receipt_date_edit.setEnabled(is_header_editable)
        self.vendor_doc_number_edit.setEnabled(is_header_editable)
        self.payee_type_combo.setEnabled(is_header_editable and not self.linked_po_id)
        self.payee_input_stack.setEnabled(is_header_editable and not self.linked_po_id)
        self.warehouse_combo.setEnabled(is_header_editable and not self.linked_po_id)
        self.notes_edit.setReadOnly(not (is_header_editable or self.is_post_edit))

        self.add_manual_item_button.setEnabled(is_header_editable)
        self.remove_item_button.setEnabled(is_header_editable)
        self.items_table.setEnabled(True)

        for row in range(self.items_table.rowCount()):
            qty_widget = self.items_table.cellWidget(row, self.col_qty_received)
            cost_widget = self.items_table.cellWidget(row, self.col_unit_cost)
            # --- التصحيح هنا: استخدام الاسم الموحد ---
            notes_widget = self.items_table.cellWidget(row, self.col_notes)
            uom_widget = self.items_table.cellWidget(row, self.col_uom)

            is_row_editable = is_new or is_draft

            if self.is_post_edit:
                if cost_widget: cost_widget.setEnabled(False)
                if notes_widget: notes_widget.setEnabled(True)
                if qty_widget: qty_widget.setEnabled(True)
                if uom_widget: uom_widget.setEnabled(False) # لا يمكن تغيير الوحدة بعد الاعتماد
            else:
                if cost_widget: cost_widget.setEnabled(is_row_editable)
                if notes_widget: notes_widget.setEnabled(is_row_editable)
                if qty_widget: qty_widget.setEnabled(is_row_editable)
                if uom_widget: uom_widget.setEnabled(is_row_editable)



    def _collect_grn_data(self):
        header = {
            'grn_number': self.grn_number_label.text(),
            'receipt_date': self.receipt_date_edit.date().toString("yyyy-MM-dd"),
            'purchase_order_id': self.linked_po_id,
            'warehouse_id': self.warehouse_combo.currentData(),
            'notes': self.notes_edit.toPlainText().strip()
        }

        payee_type_index = self.payee_type_combo.currentIndex()
        if payee_type_index == 1:
            header['payee_type'] = 'vendor'
            # --- بداية التعديل: إضافة تحقق للأمان ---
            payee_data = self.vendor_combo.currentData()
            header['payee_id'] = payee_data['id'] if isinstance(payee_data, dict) else None
            # --- نهاية التعديل ---
        elif payee_type_index == 2:
            header['payee_type'] = 'customer'
            header['payee_id'] = self.customer_combo.currentData()
        elif payee_type_index == 3:
            header['payee_type'] = 'account'
            header['payee_id'] = self.account_combo.currentData()
        elif payee_type_index == 4:
            header['payee_type'] = 'external'
            header['external_payee_name'] = self.external_payee_input.text().strip()
        else:
            header['payee_type'] = None
            header['payee_id'] = None
        
        items = []
        for row in range(self.items_table.rowCount()):
            qty_received_widget = self.items_table.cellWidget(row, self.col_qty_received)
            uom_widget = self.items_table.cellWidget(row, self.col_uom)
            
            if not all([qty_received_widget, uom_widget]): continue
            qty_received = qty_received_widget.value()
            if qty_received <= 0: continue

            selected_uom_data = uom_widget.currentData()
            
            items.append({
                'item_id': int(self.items_table.item(row, self.col_item_id_hidden).text()),
                'description': self.items_table.item(row, self.col_item_name).text(),
                'quantity_received': qty_received,
                'unit_of_measure_id': selected_uom_data['id'],
                'unit_cost': self.items_table.cellWidget(row, self.col_unit_cost).value(),
                'notes': self.items_table.cellWidget(row, self.col_notes).text().strip(),
                'purchase_order_item_id': self.items_table.item(row, self.col_po_item_id_hidden).text() or None
            })
        
        if not header.get('payee_type'):
             QMessageBox.warning(self, "خطأ", "يجب تحديد نوع المستفيد."); return None
        if header['payee_type'] in ['vendor', 'customer', 'account'] and not header.get('payee_id'):
            QMessageBox.warning(self, "خطأ", "يجب اختيار المستفيد من القائمة."); return None
        if not header.get('warehouse_id'):
            QMessageBox.warning(self, "خطأ", "يجب تحديد المخزن المستلم."); return None
        if not items:
            QMessageBox.warning(self, "خطأ", "يجب إضافة بند واحد على الأقل بكمية مستلمة صالحة."); return None
            
        return {'header': header, 'items': items}
    

    @pyqtSlot()
    def save_grn(self):
        grn_payload = self._collect_grn_data()
        if not grn_payload:
            return

        try:
            if self.current_grn_id:
                if self.is_post_edit:
                    success, message = self.purchase_manager.update_approved_goods_receipt(self.current_grn_id, grn_payload['header'], grn_payload['items'], self.user_id)
                else:
                    success, message = self.purchase_manager.update_goods_receipt(self.current_grn_id, grn_payload['header'], grn_payload['items'], self.user_id)
                
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.grn_saved_signal.emit(self.current_grn_id); self.accept()
                else:
                    QMessageBox.critical(self, "فشل", f"فشل تحديث مستند الاستلام: {message}")
            else:
                grn_id, message = self.purchase_manager.add_goods_receipt(grn_payload['header'], grn_payload['items'], self.user_id)
                if grn_id:
                    QMessageBox.information(self, "نجاح", message)
                    self.grn_saved_signal.emit(grn_id); self.accept()
                else:
                    QMessageBox.critical(self, "فشل", f"فشل إنشاء مستند الاستلام: {message}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع: {e}\n{traceback.format_exc()}")
            
class GoodsReceiptViewDialog(QDialog):
    def __init__(self, grn_id, purchase_manager, parent=None):
        super().__init__(parent)
        self.grn_id = grn_id
        self.purchase_manager = purchase_manager
        self.setWindowTitle(f"عرض تفاصيل مستند الاستلام")
        self.setMinimumSize(900, 600)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._init_ui()
        self._load_and_display_data()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame)
        content_widget = QWidget(); scroll.setWidget(content_widget)
        layout = QVBoxLayout(content_widget)
        
        header_group = QGroupBox("البيانات الأساسية للمستند")
        header_form = QFormLayout(header_group)
        self.labels = {}
        fields = ["رقم المستند", "الحالة", "تاريخ الاستلام", "المستفيد", "أمر الشراء", "المخزن المستلم", "ملاحظات"]
        for field in fields:
            self.labels[field] = QLabel("...")
            if field == "ملاحظات": self.labels[field].setWordWrap(True)
            header_form.addRow(f"<b>{field}:</b>", self.labels[field])
        layout.addWidget(header_group)

        items_group = QGroupBox("البنود المستلمة")
        items_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.setColumnCount(6)
        self.items_table.setHorizontalHeaderLabels([
            "ملاحظات", "تكلفة الوحدة", "الكمية (بالوحدة الأساسية)", "الكمية المستلمة", "الوحدة", "الصنف"
        ])
        header = self.items_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        items_layout.addWidget(self.items_table)
        layout.addWidget(items_group)

        main_layout.addWidget(scroll)
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("موافق")
        self.button_box.accepted.connect(self.accept)
        main_layout.addWidget(self.button_box)

    def _load_and_display_data(self):
        try:
            details = self.purchase_manager.get_goods_receipt_details(self.grn_id)
            if not details or not details['header']:
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على بيانات المستند."); self.reject(); return

            header = details['header']
            items = details.get('items', [])
            
            self.setWindowTitle(f"عرض المستند - {header.get('grn_number', '')}")
            self.labels["رقم المستند"].setText(header.get('grn_number', 'N/A'))
            self.labels["الحالة"].setText(header.get('status', 'N/A'))
            self.labels["الحالة"].setStyleSheet(PurchaseUIStyles.get_status_style_sheet(header.get('status')))
            self.labels["تاريخ الاستلام"].setText(header.get('receipt_date', 'N/A'))
            self.labels["المستفيد"].setText(header.get('payee_name', 'N/A'))
            self.labels["أمر الشراء"].setText(header.get('po_number') or "لا يوجد")
            self.labels["المخزن المستلم"].setText(header.get('warehouse_name', 'N/A'))
            self.labels["ملاحظات"].setText(header.get('notes') or "لا يوجد")

            self.items_table.setRowCount(0)
            for row, item in enumerate(items):
                self.items_table.insertRow(row)
                
                qty_selected = float(item.get('quantity_received_in_selected_unit', 0))
                qty_base = float(item.get('quantity_received_in_base_unit', 0))
                unit_cost = float(item.get('unit_cost', 0))
                
                self.items_table.setItem(row, 5, QTableWidgetItem(f"{item.get('item_code', '')} - {item.get('item_name', '')}"))
                self.items_table.setItem(row, 4, QTableWidgetItem(item.get('unit_name', '')))
                self.items_table.setItem(row, 3, QTableWidgetItem(f"{qty_selected:g}"))
                self.items_table.setItem(row, 2, QTableWidgetItem(f"{qty_base:g}"))
                self.items_table.setItem(row, 1, QTableWidgetItem(f"{unit_cost:g}"))
                self.items_table.setItem(row, 0, QTableWidgetItem(item.get('notes', '')))
            
            self.items_table.resizeColumnsToContents()
            
        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ تحميل", f"فشل في تحميل البيانات: {e}"); self.reject()

class GoodsReceiptWidget(QWidget):
    PERMISSION_VIEW_PO = "purchases.po.view"
    PERMISSION_VIEW_GRN = "purchases.grn.view"
    PERMISSION_CREATE_GRN = "purchases.grn.create"
    PERMISSION_APPROVE_GRN = "purchases.grn.approve"
    PERMISSION_CANCEL_GRN = "purchases.grn.cancel"
    PERMISSION_EDIT_GRN = "purchases.grn.edit"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.purchase_manager = PurchaseManager()
        self.user_id = SessionManager.get_current_user_id()
        self.current_grn_id = None
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle("إدارة استلام البضاعة")
        self._init_ui()
        self._connect_signals()
        self._load_payee_filter()
        self._apply_permissions()
        self._on_tab_changed(self.tab_widget.currentIndex())

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        actions_layout = QHBoxLayout()
        self.create_grn_from_po_button = QPushButton("استلام من أمر شراء"); self.create_grn_from_po_button.setIcon(QIcon.fromTheme("document-new"))
        self.create_manual_grn_button = QPushButton("استلام يدوي"); self.create_manual_grn_button.setIcon(QIcon.fromTheme("document-new"))
        self.edit_grn_button = QPushButton("تعديل المستند"); self.edit_grn_button.setIcon(QIcon.fromTheme("document-edit"))
        self.approve_grn_button = QPushButton("اعتماد المستند"); self.approve_grn_button.setIcon(QIcon.fromTheme("dialog-ok-apply"))
        self.cancel_grn_button = QPushButton("إلغاء المستند"); self.cancel_grn_button.setIcon(QIcon.fromTheme("dialog-cancel"))
        self.print_grn_button = QPushButton("طباعة المستند"); self.print_grn_button.setIcon(QIcon.fromTheme("document-print"))
        actions_layout.addWidget(self.create_grn_from_po_button)
        actions_layout.addWidget(self.create_manual_grn_button)
        actions_layout.addStretch()
        actions_layout.addWidget(self.edit_grn_button)
        actions_layout.addWidget(self.approve_grn_button)
        actions_layout.addWidget(self.cancel_grn_button)
        actions_layout.addWidget(self.print_grn_button)
        main_layout.addLayout(actions_layout)
        
        self.tab_widget = QTabWidget()
        self.tab_widget.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.po_for_receipt_tab = QWidget()
        po_tab_layout = QVBoxLayout(self.po_for_receipt_tab)
        po_search_layout = QHBoxLayout()
        po_search_layout.addWidget(QLabel("بحث أمر شراء:"))
        self.po_search_input = QLineEdit(); self.po_search_input.setPlaceholderText("ابحث بالرقم، المستفيد...")
        po_search_layout.addWidget(self.po_search_input)
        po_tab_layout.addLayout(po_search_layout)
        self.purchase_orders_table = QTableWidget()
        self.purchase_orders_table.setColumnCount(5)
        self.purchase_orders_table.setHorizontalHeaderLabels(["الحالة", "التاريخ", "المستفيد", "رقم أمر الشراء", "ID"])
        self.purchase_orders_table.setColumnHidden(4, True)
        self.purchase_orders_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.purchase_orders_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.purchase_orders_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        po_tab_layout.addWidget(self.purchase_orders_table)
        self.tab_widget.addTab(self.po_for_receipt_tab, "أوامر شراء للاستلام")

        self.grn_list_tab = QWidget()
        grn_tab_layout = QVBoxLayout(self.grn_list_tab)
        grn_filter_group = QGroupBox("البحث والفلترة")
        grn_filter_layout = QHBoxLayout(grn_filter_group)
        grn_filter_layout.addWidget(QLabel("المستفيد:"))
        self.grn_payee_filter_combo = QComboBox()
        self.grn_payee_filter_combo.setEditable(True)
        self.grn_payee_filter_combo.setPlaceholderText("اكتب للبحث عن مستفيد...")
        self.grn_payee_completer = QCompleter(self)
        self.grn_payee_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.grn_payee_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.grn_payee_filter_combo.setCompleter(self.grn_payee_completer)
        self.grn_payee_model = QStringListModel(self)
        self.grn_payee_completer.setModel(self.grn_payee_model)
        grn_filter_layout.addWidget(self.grn_payee_filter_combo, 1)
        grn_filter_layout.addWidget(QLabel("الحالة:"))
        self.grn_status_filter_combo = QComboBox()
        self.grn_status_filter_combo.addItems(["الكل", "Draft", "Completed", "Billed", "Partially Returned", "Cancelled"])
        grn_filter_layout.addWidget(self.grn_status_filter_combo)
        grn_tab_layout.addWidget(grn_filter_group)
        self.grn_table = QTableWidget()
        self.grn_table.setColumnCount(7)
        self.grn_table.setHorizontalHeaderLabels(["الحالة", "المخزن", "تاريخ الاستلام", "أمر الشراء", "المستفيد", "رقم الاستلام", "ID"])
        self.grn_table.setColumnHidden(6, True)
        self.grn_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.grn_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.grn_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        grn_tab_layout.addWidget(self.grn_table)
        self.tab_widget.addTab(self.grn_list_tab, "مستندات الاستلام المسجلة")
        main_layout.addWidget(self.tab_widget)
        self._update_action_buttons_state()

    def _connect_signals(self):
        self.create_grn_from_po_button.clicked.connect(self.open_grn_dialog_from_po)
        self.create_manual_grn_button.clicked.connect(self.open_grn_dialog_manual)
        self.edit_grn_button.clicked.connect(self.edit_selected_grn)
        self.approve_grn_button.clicked.connect(self.approve_selected_grn)
        self.cancel_grn_button.clicked.connect(self.cancel_selected_grn)
        self.print_grn_button.clicked.connect(self._print_selected_grn)
        self.purchase_orders_table.selectionModel().selectionChanged.connect(self._update_action_buttons_state)
        self.grn_table.selectionModel().selectionChanged.connect(self._update_action_buttons_state)
        self.grn_table.doubleClicked.connect(self.view_selected_grn_details)
        self.tab_widget.currentChanged.connect(self._on_tab_changed)
        self.po_search_input.textChanged.connect(self.filter_po_table)
        self.grn_payee_filter_combo.currentTextChanged.connect(self.load_goods_receipt_notes)
        self.grn_status_filter_combo.currentIndexChanged.connect(self.load_goods_receipt_notes)

    def _apply_permissions(self):
        self.create_grn_from_po_button.setEnabled(SessionManager.has_permission(self.PERMISSION_CREATE_GRN) and SessionManager.has_permission(self.PERMISSION_VIEW_PO))
        self.create_manual_grn_button.setEnabled(SessionManager.has_permission(self.PERMISSION_CREATE_GRN))
        self.approve_grn_button.setEnabled(SessionManager.has_permission(self.PERMISSION_APPROVE_GRN))
        self.cancel_grn_button.setEnabled(SessionManager.has_permission(self.PERMISSION_CANCEL_GRN))
        self.edit_grn_button.setEnabled(SessionManager.has_permission(self.PERMISSION_EDIT_GRN))
        self.print_grn_button.setEnabled(SessionManager.has_permission(self.PERMISSION_VIEW_GRN))
        self.po_for_receipt_tab.setVisible(SessionManager.has_permission(self.PERMISSION_VIEW_PO))
        self.grn_list_tab.setVisible(SessionManager.has_permission(self.PERMISSION_VIEW_GRN))

    def _load_payee_filter(self):
        try:
            payees = self.purchase_manager.get_all_payee_names_for_filter()
            self.grn_payee_model.setStringList(["", *payees])
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة المستفيدين للفلترة: {e}")

    def _on_tab_changed(self, index):
        if index == 0: self.load_purchase_orders_for_receipt()
        elif index == 1: self.load_goods_receipt_notes()
        self._update_action_buttons_state()

    def _update_action_buttons_state(self):
        is_po_tab = self.tab_widget.currentIndex() == 0
        is_grn_tab = self.tab_widget.currentIndex() == 1
        is_po_selected = self.purchase_orders_table.selectionModel().hasSelection()
        is_grn_selected = self.grn_table.selectionModel().hasSelection()
        
        self.create_grn_from_po_button.setEnabled(is_po_tab and is_po_selected and SessionManager.has_permission(self.PERMISSION_CREATE_GRN))
        
        grn_status = ""
        if is_grn_selected:
            row = self.grn_table.currentRow()
            id_item = self.grn_table.item(row, 6)
            if id_item: self.current_grn_id = int(id_item.text())
            status_item = self.grn_table.item(row, 0)
            if status_item: grn_status = status_item.text()
        else:
            self.current_grn_id = None
        
        can_edit = is_grn_selected and grn_status in ["Draft", "Completed"] and SessionManager.has_permission(self.PERMISSION_EDIT_GRN)
        can_approve = is_grn_selected and grn_status == "Draft" and SessionManager.has_permission(self.PERMISSION_APPROVE_GRN)
        can_cancel = is_grn_selected and grn_status in ["Draft", "Completed"] and SessionManager.has_permission(self.PERMISSION_CANCEL_GRN)
        
        self.edit_grn_button.setEnabled(can_edit)
        self.approve_grn_button.setEnabled(can_approve)
        self.cancel_grn_button.setEnabled(can_cancel)
        self.print_grn_button.setEnabled(is_grn_selected and SessionManager.has_permission(self.PERMISSION_VIEW_GRN))

    def load_purchase_orders_for_receipt(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW_PO): return
        try:
            filters = {'status_for_receipt': True}
            pos_data = self.purchase_manager.get_all_purchase_orders_summary(filters=filters)
            self.purchase_orders_table.setRowCount(0)
            if pos_data:
                for po in pos_data:
                    if po['status'] in ['Approved', 'Partially Received', 'Fully Received']:
                        row = self.purchase_orders_table.rowCount()
                        self.purchase_orders_table.insertRow(row)
                        self.purchase_orders_table.setItem(row, 4, QTableWidgetItem(str(po['id'])))
                        self.purchase_orders_table.setItem(row, 3, QTableWidgetItem(po['po_number']))
                        self.purchase_orders_table.setItem(row, 2, QTableWidgetItem(po['payee_name']))
                        self.purchase_orders_table.setItem(row, 1, QTableWidgetItem(po['order_date']))
                        self.purchase_orders_table.setItem(row, 0, QTableWidgetItem(po['status']))
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل", f"فشل في تحميل أوامر الشراء: {e}")
        self._update_action_buttons_state()

    def load_goods_receipt_notes(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW_GRN): return
        try:
            filters = {
                'payee_name_like': self.grn_payee_filter_combo.currentText(),
                'status': self.grn_status_filter_combo.currentText()
            }
            grns_data = self.purchase_manager.get_goods_receipts_for_report(filters)
            self.grn_table.setRowCount(0)
            if grns_data:
                for grn in grns_data:
                    row = self.grn_table.rowCount()
                    self.grn_table.insertRow(row)
                    self.grn_table.setItem(row, 6, QTableWidgetItem(str(grn['id'])))
                    self.grn_table.setItem(row, 5, QTableWidgetItem(grn['grn_number']))
                    self.grn_table.setItem(row, 4, QTableWidgetItem(grn['payee_name']))
                    self.grn_table.setItem(row, 3, QTableWidgetItem(grn['po_number']))
                    self.grn_table.setItem(row, 2, QTableWidgetItem(grn['receipt_date']))
                    self.grn_table.setItem(row, 1, QTableWidgetItem(grn['warehouse_name']))
                    self.grn_table.setItem(row, 0, QTableWidgetItem(grn['status']))
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل", f"فشل في تحميل مستندات الاستلام: {e}")
        self._update_action_buttons_state()

    def filter_po_table(self):
        search_text = self.po_search_input.text().strip().lower()
        for row in range(self.purchase_orders_table.rowCount()):
            po_num_item = self.purchase_orders_table.item(row, 3)
            payee_item = self.purchase_orders_table.item(row, 2)
            match = (search_text in po_num_item.text().lower() if po_num_item else False) or \
                    (search_text in payee_item.text().lower() if payee_item else False)
            self.purchase_orders_table.setRowHidden(row, not (match or not search_text))
        
    @pyqtSlot()
    def open_grn_dialog_from_po(self):
        selected = self.purchase_orders_table.selectedItems()
        if not selected:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد أمر شراء أولاً.")
            return

        po_id = int(self.purchase_orders_table.item(selected[0].row(), 4).text())
        try:
            available_warehouses = self.purchase_manager.get_warehouses_for_po_receipt(po_id)
            if not available_warehouses:
                QMessageBox.information(self, "معلومة", "تم استلام جميع البنود في أمر الشراء هذا بالكامل.")
                return

            selected_warehouse_id = None
            if len(available_warehouses) == 1:
                selected_warehouse_id = available_warehouses[0]['id']
            else:
                dialog = WarehouseSelectionDialog(available_warehouses, self)
                if dialog.exec():
                    selected_warehouse_id = dialog.get_selected_warehouse_id()
                else:
                    return

            if selected_warehouse_id:
                entry_dialog = GoodsReceiptEntryDialog(self.purchase_manager, self.user_id, po_id=po_id, warehouse_id_from_po=selected_warehouse_id, parent=self)
                entry_dialog.grn_saved_signal.connect(self._handle_grn_saved)
                entry_dialog.exec()
        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ", f"فشل فتح نافذة الاستلام: {e}")
            
    @pyqtSlot()
    def open_grn_dialog_manual(self):
        try:
            dialog = GoodsReceiptEntryDialog(self.purchase_manager, self.user_id, parent=self)
            dialog.grn_saved_signal.connect(self._handle_grn_saved)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل فتح نافذة الاستلام اليدوي: {e}")

    def _handle_grn_saved(self, grn_id):
        self.load_goods_receipt_notes()
        self.load_purchase_orders_for_receipt()
        self.tab_widget.setCurrentIndex(1)

    def approve_selected_grn(self):
        if not self.current_grn_id: return
        grn_number = self.grn_table.item(self.grn_table.currentRow(), 5).text()
        reply = QMessageBox.question(self, "تأكيد الاعتماد", f"هل أنت متأكد من اعتماد المستند رقم {grn_number}؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                success, message = self.purchase_manager.approve_goods_receipt(self.current_grn_id, self.user_id)
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self._handle_grn_saved(self.current_grn_id)
                else:
                    QMessageBox.critical(self, "فشل الاعتماد", message)
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"فشل اعتماد المستند: {e}")

    def cancel_selected_grn(self):
        if not self.current_grn_id: return
        grn_number = self.grn_table.item(self.grn_table.currentRow(), 5).text()
        reply = QMessageBox.question(self, "تأكيد الإلغاء", f"هل أنت متأكد من إلغاء المستند رقم {grn_number}؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                success, message = self.purchase_manager.cancel_goods_receipt(self.current_grn_id, self.user_id)
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self._handle_grn_saved(self.current_grn_id)
                else:
                    QMessageBox.critical(self, "فشل الإلغاء", message)
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"فشل إلغاء المستند: {e}")
                
    def view_selected_grn_details(self, model_index):
        if not model_index.isValid(): return
        grn_id = int(self.grn_table.item(model_index.row(), 6).text())
        try:
            dialog = GoodsReceiptViewDialog(grn_id, self.purchase_manager, self)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل فتح تفاصيل المستند: {e}")

    def edit_selected_grn(self):
        if not self.current_grn_id: return
        details = self.purchase_manager.get_goods_receipt_details(self.current_grn_id)
        if not details: return
        
        status = details['header']['status']
        is_post_edit = False

        if status == 'Completed':
            reply = QMessageBox.question(self, "تحذير", "هذا المستند معتمد. أي تعديل سيؤدي إلى عكس القيود القديمة وإنشاء جديدة.\nهل تريد المتابعة؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.No: return
            is_post_edit = True
        elif status != 'Draft':
            QMessageBox.warning(self, "غير مسموح", f"لا يمكن تعديل مستند في حالة '{status}'.")
            return
            
        dialog = GoodsReceiptEntryDialog(self.purchase_manager, self.user_id, grn_id=self.current_grn_id, is_post_edit=is_post_edit, parent=self)
        dialog.grn_saved_signal.connect(self._handle_grn_saved)
        dialog.exec()

    def _print_selected_grn(self):
        if self.current_grn_id is None:
            QMessageBox.warning(self, "خطأ", "الرجاء تحديد إذن استلام للطباعة.")
            return
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.purchase_manager.generate_goods_receipt_pdf(self.current_grn_id)
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path:
                suggested_filename = os.path.basename(file_path)
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ إذن الاستلام كـ PDF", suggested_filename, "PDF Files (*.pdf)")
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ إذن الاستلام بنجاح في:\n{save_path}")
                    msg_box.setWindowTitle("نجاح الطباعة")
                    open_button = msg_box.addButton("فتح الملف", QMessageBox.ButtonRole.ActionRole)
                    msg_box.addButton("موافق", QMessageBox.ButtonRole.AcceptRole)
                    msg_box.exec()
                    if msg_box.clickedButton() == open_button:
                        QDesktopServices.openUrl(QUrl.fromLocalFile(save_path))
            else:
                QMessageBox.critical(self, "فشل الطباعة", message)
        except Exception as e:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع أثناء الطباعة: {e}\n{traceback.format_exc()}")

if __name__ == '__main__':
    import sys
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    
    # Dummy SessionManager for testing
    class DummySession:
        @staticmethod
        def get_current_user_id(): return 1
        @staticmethod
        def has_permission(key): return True
    
    SessionManager = DummySession
    
    try:
        main_window = GoodsReceiptWidget()
        main_window.showMaximized()
        sys.exit(app.exec())
    except Exception as e:
        print(f"Failed to start application: {e}")
        msg_box = QMessageBox(); msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setText("فشل في تشغيل التطبيق"); msg_box.setInformativeText(f"حدث خطأ: {e}\n\nتأكد من أن قاعدة البيانات والإعدادات صحيحة.")
        msg_box.setWindowTitle("خطأ في التشغيل"); msg_box.exec()