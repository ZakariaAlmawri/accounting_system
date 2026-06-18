# accounting_system/ui/sales/pos_receipt_widget.py

import datetime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QComboBox, QGridLayout, QMessageBox,
    QHeaderView, QSizePolicy, QSpacerItem, QFrame, QApplication, QDialog,
    QTabWidget, QDateEdit, QSpinBox, QAbstractItemView, QStyledItemDelegate,QMenu,QFileDialog
)
import traceback
import os

from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QDate
from PyQt6.QtGui import QFont, QDoubleValidator, QIntValidator, QIcon
from PyQt6.QtCore import QDateTime # Keep QDateTime for current time/date

# Import actual managers
from modules.sales.sales_manager import SalesManager
from modules.inventory.item_manager import ItemManager # Assuming ItemManager is needed to lookup items by barcode/code
from modules.customers_suppliers.customers_suppliers_manager import CustomerSupplierManager # Assuming CustomerManager is needed for customer selection

# Import SessionManager for permission checks and user ID
from core.session_manager import SessionManager

class QuantityDelegate(QStyledItemDelegate):
    """Custom delegate for quantity column to use QSpinBox."""
    def createEditor(self, parent, option, index):
        editor = QSpinBox(parent)
        editor.setFrame(False)
        editor.setMinimum(1) # Minimum quantity is 1
        editor.setMaximum(9999) # Set a reasonable maximum
        return editor

    def setEditorData(self, editor, index):
        value = index.model().data(index, Qt.ItemDataRole.EditRole)
        # Ensure the value is an integer before setting
        try:
            editor.setValue(int(value))
        except ValueError:
            editor.setValue(1) # Default to 1 if current value is invalid

    def setModelData(self, editor, model, index):
        editor.interpretText()
        value = editor.value()
        model.setData(index, value, Qt.ItemDataRole.EditRole)

    def updateEditorGeometry(self, editor, option, index):
        editor.setGeometry(option.rect)

class POSReceiptWidget(QWidget):
    receipt_saved_signal = pyqtSignal(int) # Signal to emit when a receipt is saved, carrying receipt ID

    # Suggested Permissions for POS
    PERMISSION_USE = "sales.pos.use" # General view permission for the POS screen

    def __init__(self, auth_manager=None, parent=None): # auth_manager is not used directly by SessionManager, can be removed
        super().__init__(parent)
        # self.auth_manager = auth_manager # Can be removed

        # Initialize managers
        self.sales_manager = SalesManager()
        self.item_manager = ItemManager() # Assuming ItemManager is needed
        self.customer_manager = CustomerSupplierManager() # Assuming CustomerManager is needed

        self.user_id = SessionManager.get_current_user_id() # Get user ID from session manager

        self.current_receipt_items = [] # List of dictionaries for items in the current sale
        self.current_customer_id = None # ID of the selected customer, None for cash customer
        self.total_amount = 0.0
        self.paid_amount = 0.0
        self.change_amount = 0.0

        self._init_ui()
        self._connect_signals()
        self.reset_pos_screen()
        self._apply_permissions_to_ui() # Apply permissions after UI is initialized

    def _init_ui(self):
        """Initializes the user interface for the POS widget."""
        main_layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # --- New Sale Tab ---
        self.new_sale_widget = QWidget()
        new_sale_main_layout = QHBoxLayout(self.new_sale_widget)

        # Left Panel: Item Input and Table
        left_panel_layout = QVBoxLayout()
        item_input_layout = QHBoxLayout()
        self.barcode_label = QLabel("مسح الباركود أو البحث عن صنف:")
        self.barcode_input = QLineEdit()
        self.barcode_input.setPlaceholderText("أدخل كود الصنف أو الباركود...")
        # self.add_item_button = QPushButton("إضافة صنف") # Manual add if needed
        item_input_layout.addWidget(self.barcode_label)
        item_input_layout.addWidget(self.barcode_input)
        # item_input_layout.addWidget(self.add_item_button)
        left_panel_layout.addLayout(item_input_layout)

        self.items_table = QTableWidget()
        self.items_table.setColumnCount(6) # Added Item ID column (hidden)
        self.items_table.setHorizontalHeaderLabels(["م.الصنف", "الصنف", "الكمية", "السعر", "الخصم", "الإجمالي"]) # Added header for hidden ID
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.items_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive) # Quantity column
        self.items_table.setColumnWidth(2, 80) # Set initial width for quantity
        self.items_table.setItemDelegateForColumn(2, QuantityDelegate(self)) # Delegate for quantity column
        self.items_table.setColumnHidden(0, True) # Hide Item ID column
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows) # Allow row selection for deletion
        self.items_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.items_table.customContextMenuRequested.connect(self._show_items_table_context_menu)

        left_panel_layout.addWidget(self.items_table)

        # Totals Section
        totals_layout = QGridLayout()
        self.subtotal_label = QLabel("المجموع الفرعي:")
        self.subtotal_value_label = QLabel("0.00")
        self.discount_label = QLabel("إجمالي الخصم:")
        self.discount_value_label = QLabel("0.00")
        self.tax_label = QLabel("الضريبة:")
        self.tax_value_label = QLabel("0.00")
        self.grand_total_label = QLabel("الإجمالي الكلي:")
        self.grand_total_label.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        self.grand_total_value_label = QLabel("0.00")
        self.grand_total_value_label.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        self.grand_total_value_label.setStyleSheet("color: blue;") # Style using CSS

        totals_layout.addWidget(self.subtotal_label, 0, 0)
        totals_layout.addWidget(self.subtotal_value_label, 0, 1, Qt.AlignmentFlag.AlignRight)
        totals_layout.addWidget(self.discount_label, 1, 0)
        totals_layout.addWidget(self.discount_value_label, 1, 1, Qt.AlignmentFlag.AlignRight)
        totals_layout.addWidget(self.tax_label, 2, 0)
        totals_layout.addWidget(self.tax_value_label, 2, 1, Qt.AlignmentFlag.AlignRight)
        totals_layout.addWidget(self.grand_total_label, 3, 0)
        totals_layout.addWidget(self.grand_total_value_label, 3, 1, Qt.AlignmentFlag.AlignRight)
        left_panel_layout.addLayout(totals_layout)

        left_panel_widget = QWidget()
        left_panel_widget.setLayout(left_panel_layout)
        new_sale_main_layout.addWidget(left_panel_widget, 2) # Left panel takes 2/3 space

        # Right Panel: Customer, Payment, and Actions
        right_panel_layout = QVBoxLayout()
        customer_section_layout = QGridLayout()
        self.customer_label = QLabel("العميل:")
        self.customer_search_input = QLineEdit()
        self.customer_search_input.setPlaceholderText("بحث عن عميل (اختياري)...")
        self.customer_name_label = QLabel("عميل نقدي") # Default text
        self.select_customer_button = QPushButton("اختيار عميل")
        self.clear_customer_button = QPushButton("مسح العميل")
        customer_section_layout.addWidget(self.customer_label, 0, 0)
        customer_section_layout.addWidget(self.customer_search_input, 0, 1)
        customer_section_layout.addWidget(self.select_customer_button, 0, 2)
        customer_section_layout.addWidget(self.customer_name_label, 1, 1, 1, 2) # Span across 2 columns
        customer_section_layout.addWidget(self.clear_customer_button, 1, 0)
        right_panel_layout.addLayout(customer_section_layout)
        right_panel_layout.addWidget(QFrame(frameShape=QFrame.Shape.HLine)) # Separator line

        # Payment Section
        payment_layout = QGridLayout()
        self.payment_method_label = QLabel("طريقة الدفع:")
        self.payment_method_combo = QComboBox()
        # Fetch payment methods from DB if available, otherwise use static list
        # For now, using static list as per original code
        self.payment_method_combo.addItems(["نقداً", "بطاقة ائتمان/خصم", "مختلط"])
        self.amount_paid_label = QLabel("المبلغ المدفوع:")
        self.amount_paid_input = QLineEdit()
        self.amount_paid_input.setValidator(QDoubleValidator(0.0, 999999.99, 2)) # Allow 2 decimal places
        self.amount_paid_input.setText("0.00")
        self.change_due_label = QLabel("الباقي المستحق:")
        self.change_due_value_label = QLabel("0.00")
        self.change_due_value_label.setStyleSheet("color: red; font-weight: bold;") # Style using CSS

        payment_layout.addWidget(self.payment_method_label, 0, 0)
        payment_layout.addWidget(self.payment_method_combo, 0, 1)
        payment_layout.addWidget(self.amount_paid_label, 1, 0)
        payment_layout.addWidget(self.amount_paid_input, 1, 1)
        payment_layout.addWidget(self.change_due_label, 2, 0)
        payment_layout.addWidget(self.change_due_value_label, 2, 1, Qt.AlignmentFlag.AlignRight)
        right_panel_layout.addLayout(payment_layout)
        right_panel_layout.addWidget(QFrame(frameShape=QFrame.Shape.HLine)) # Separator line

        # Action Buttons
        actions_layout = QGridLayout()
        self.pay_button = QPushButton("إتمام الدفع والطباعة")
        self.pay_button.setStyleSheet("background-color: green; color: white; padding: 10px; font-size: 16px;") # Style using CSS
        self.new_sale_button = QPushButton("عملية بيع جديدة")
        # self.hold_sale_button = QPushButton("تعليق العملية") # Future feature
        # self.recall_sale_button = QPushButton("استدعاء عملية معلقة") # Future feature
        actions_layout.addWidget(self.pay_button, 0, 0, 1, 2) # Span across 2 columns
        actions_layout.addWidget(self.new_sale_button, 1, 0, 1, 2) # Span across 2 columns
        # actions_layout.addWidget(self.hold_sale_button, 1, 1)
        right_panel_layout.addLayout(actions_layout)
        right_panel_layout.addStretch(1) # Add stretchable space at the bottom

        right_panel_widget = QWidget()
        right_panel_widget.setLayout(right_panel_layout)
        right_panel_widget.setMaximumWidth(400) # Limit the width of the right panel
        new_sale_main_layout.addWidget(right_panel_widget, 1) # Right panel takes 1/3 space

        self.tabs.addTab(self.new_sale_widget, "إيصال جديد")

        # --- Past Receipts Tab ---
        self.past_receipts_widget = QWidget()
        past_receipts_layout = QVBoxLayout(self.past_receipts_widget)

        # Filter Section
        filter_layout = QHBoxLayout()
        self.date_from_label = QLabel("من تاريخ:")
        self.date_from_edit = QDateEdit(calendarPopup=True)
        self.date_from_edit.setDate(QDate.currentDate().addMonths(-1)) # Default to last month
        self.date_to_label = QLabel("إلى تاريخ:")
        self.date_to_edit = QDateEdit(calendarPopup=True)
        self.date_to_edit.setDate(QDate.currentDate()) # Default to today
        self.customer_filter_label = QLabel("العميل:")
        self.customer_filter_input = QLineEdit()
        self.status_filter_label = QLabel("الحالة:") # Placeholder for status filter
        self.status_filter_combo = QComboBox()
        # Fetch statuses from DB or use defined list
        self.status_filter_combo.addItems(["الكل", "مدفوع", "مرتجع جزئي", "مرتجع كلي"]) # Example statuses
        self.search_receipts_button = QPushButton("بحث")
        filter_layout.addWidget(self.date_from_label)
        filter_layout.addWidget(self.date_from_edit)
        filter_layout.addWidget(self.date_to_label)
        filter_layout.addWidget(self.date_to_edit)
        filter_layout.addWidget(self.customer_filter_label)
        filter_layout.addWidget(self.customer_filter_input)
        filter_layout.addWidget(self.status_filter_label)
        filter_layout.addWidget(self.status_filter_combo)
        filter_layout.addWidget(self.search_receipts_button)
        filter_layout.addStretch()
        past_receipts_layout.addLayout(filter_layout)

        # Past Receipts Table
        self.past_receipts_table = QTableWidget()
        self.past_receipts_table.setColumnCount(6) # ID, Date, Customer, Total, Status, User
        self.past_receipts_table.setHorizontalHeaderLabels(["رقم الإيصال", "التاريخ", "العميل", "الإجمالي", "الحالة", "المستخدم"])
        self.past_receipts_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.past_receipts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.past_receipts_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers) # Make table read-only
        past_receipts_layout.addWidget(self.past_receipts_table)

        # Past Receipts Actions
        past_actions_layout = QHBoxLayout()
        self.view_receipt_details_button = QPushButton("عرض التفاصيل")
        self.reprint_receipt_button = QPushButton("إعادة طباعة الإيصال")
        past_actions_layout.addStretch()
        past_actions_layout.addWidget(self.view_receipt_details_button)
        past_actions_layout.addWidget(self.reprint_receipt_button)
        past_receipts_layout.addLayout(past_actions_layout)
        self.tabs.addTab(self.past_receipts_widget, "الإيصالات السابقة")

    def _connect_signals(self):
        """Connects signals to slots."""
        self.barcode_input.returnPressed.connect(self._on_barcode_entered)
        # self.add_item_button.clicked.connect(self._show_item_search_dialog)
        self.items_table.itemChanged.connect(self._on_item_data_changed) # Use itemChanged for quantity or other data changes
        self.pay_button.clicked.connect(self._process_payment)
        self.new_sale_button.clicked.connect(self.reset_pos_screen)
        self.amount_paid_input.textChanged.connect(self._update_change_due)
        self.payment_method_combo.currentIndexChanged.connect(self._handle_payment_method_change)

        # Past Receipts Tab Signals
        self.search_receipts_button.clicked.connect(self._load_past_receipts)
        self.view_receipt_details_button.clicked.connect(self._view_selected_receipt_details)
        self.reprint_receipt_button.clicked.connect(self._reprint_selected_receipt)
        self.past_receipts_table.doubleClicked.connect(self._view_selected_receipt_details) # Double click to view details

        # Customer selection signals (assuming a customer search/select dialog would be used)
        # self.select_customer_button.clicked.connect(self._show_customer_select_dialog)
        # self.clear_customer_button.clicked.connect(self._clear_customer)

    def _apply_permissions_to_ui(self):
        """تطبيق الصلاحيات على عناصر واجهة نقاط البيع."""
        can_use_pos = SessionManager.has_permission("sales.pos.use")
        
        # تطبيق الصلاحيات على الواجهة الرئيسية
        self.setEnabled(can_use_pos)
        
        # إذا لم يكن لدى المستخدم صلاحية العرض، عرض رسالة
        if not can_use_pos:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لاستخدام نقاط البيع.")

        def _update_past_receipt_action_buttons(self):
            """Enables/disables past receipt action buttons based on selection and permissions."""
            has_selection = len(self.past_receipts_table.selectionModel().selectedRows()) > 0
            can_view_details = SessionManager.has_permission(self.PERMISSION_USE)
            can_reprint = SessionManager.has_permission(self.PERMISSION_USE)

            self.view_receipt_details_button.setEnabled(has_selection and can_view_details)
            self.reprint_receipt_button.setEnabled(has_selection and can_reprint)


    def _show_items_table_context_menu(self, position):
        """Shows a context menu for the items table (e.g., to remove item)."""
        if not self.items_table.isEnabled(): # Don't show menu if table is not editable (no add item perm)
             return

        # Check if there's a selected row
        selected_rows = self.items_table.selectionModel().selectedRows()
        if not selected_rows:
            return

        context_menu = QMenu(self)
        remove_action = context_menu.addAction("حذف الصنف")
        # You might add other actions like "Edit Discount", "Edit Price" (with permissions)

        action = context_menu.exec(self.items_table.mapToGlobal(position))

        if action == remove_action:
            self._remove_selected_item()

    def _remove_selected_item(self):
        """Removes the selected item from the receipt."""
        selected_rows = self.items_table.selectionModel().selectedRows()
        if not selected_rows:
            return

        # Assuming single row selection for simplicity
        row_index = selected_rows[0].row()

        # Remove from internal list and table
        del self.current_receipt_items[row_index]
        self.items_table.removeRow(row_index)

        self._update_totals() # Recalculate totals


    def _on_barcode_entered(self):
        """Handles the barcode input and attempts to add the item."""
        if not SessionManager.has_permission(self.PERMISSION_USE):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإضافة أصناف إلى الإيصال.")
             self.barcode_input.clear()
             return

        barcode = self.barcode_input.text().strip()
        if not barcode:
            return

        try:
            # Use ItemManager to get item details by barcode or code
            # Assuming ItemManager has a method like get_item_by_barcode_or_code
            item_data = self.sales_manager.get_item_details_for_so(barcode)
            if item_data:
                # Assuming item_data is a dict with keys like 'id', 'name_ar', 'default_sale_price', 'qty_on_hand', 'tax_rate'
                # Map item_data keys to receipt_item keys
                receipt_item_data = {
                    "id": item_data.get("id"),
                    "name": item_data.get("name_ar"), # Use Arabic name for display
                    "quantity": 1, # Default quantity is 1 when adding by barcode
                    "price": float(item_data.get("default_sale_price", 0.0)),
                    "discount_value": 0.0, # Default discount is 0 for a new item line
                    "tax_rate": float(item_data.get("tax_rate", 0.0)), # Assuming tax_rate is available
                    "qty_on_hand": int(item_data.get("qty_on_hand", 0)), # For stock checks
                    "item_code": item_data.get("item_code") # Store item code if needed
                }
                self._add_item_to_receipt(receipt_item_data, 1) # Add with default quantity 1
            else:
                QMessageBox.warning(self, "لم يتم العثور على الصنف", f"لم يتم العثور على صنف بالباركود أو الكود: {barcode}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ في البحث عن الصنف", f"حدث خطأ أثناء البحث عن الصنف: {e}")

        self.barcode_input.clear()
        self.barcode_input.setFocus()

    def _on_item_data_changed(self, item: QTableWidgetItem):
        """Handles changes in the items table, specifically quantity."""
        # Disconnect signal temporarily to prevent recursion
        self.items_table.itemChanged.disconnect(self._on_item_data_changed)

        row = item.row()
        col = item.column()

        try:
            if col == 2: # Quantity column (index 2 after adding ID)
                 new_quantity_text = item.text().strip()
                 if not new_quantity_text:
                     # Revert to previous quantity if input is empty
                     item.setText(str(self.current_receipt_items[row]['quantity']))
                     QMessageBox.warning(self, "كمية فارغة", "الكمية لا يمكن أن تكون فارغة.")
                 else:
                     try:
                         new_quantity = int(new_quantity_text)
                         if new_quantity <= 0:
                             QMessageBox.warning(self, "كمية غير صالحة", "الكمية يجب أن تكون أكبر من صفر.")
                             # Revert to previous quantity
                             item.setText(str(self.current_receipt_items[row]['quantity']))
                         else:
                             # Optional: Check against stock if needed (can be done in manager before saving)
                             # if new_quantity > self.current_receipt_items[row]['qty_on_hand']:
                             #      QMessageBox.warning(self, "كمية غير كافية", "الكمية المطلوبة أكبر من المتوفر في المخزون.")
                             #      item.setText(str(self.current_receipt_items[row]['quantity'])) # Revert
                             # else:
                             self.current_receipt_items[row]['quantity'] = new_quantity
                             self._update_table_row(row, self.current_receipt_items[row]) # Update row total
                             self._update_totals() # Recalculate overall totals

                     except ValueError:
                         QMessageBox.warning(self, "كمية غير صالحة", "الرجاء إدخال عدد صحيح للكمية.")
                         # Revert to previous quantity
                         item.setText(str(self.current_receipt_items[row]['quantity']))

            # You can add checks for other columns like Discount if they become editable

        except IndexError:
             print(f"Error: Row {row} out of bounds for current_receipt_items")
        finally:
             # Reconnect signal
             self.items_table.itemChanged.connect(self._on_item_data_changed)


    def _add_item_to_receipt(self, item_data: dict, quantity: int = 1):
        """Adds or updates an item in the current receipt list and table."""
        # Check if item already exists in the list
        for row_idx, existing_item in enumerate(self.current_receipt_items):
            if existing_item["id"] == item_data["id"]:
                # Update quantity of existing item
                existing_item["quantity"] += quantity
                # Update table cell (this will trigger _on_item_data_changed)
                self.items_table.blockSignals(True) # Block signals to prevent recursion
                self.items_table.item(row_idx, 2).setText(str(existing_item["quantity"])) # Update quantity column
                self.items_table.blockSignals(False)
                self._update_table_row(row_idx, existing_item) # Recalculate row total
                self._update_totals() # Recalculate overall totals
                return # Item updated, exit function

        # If item does not exist, add it as a new row
        receipt_item = {
            "id": item_data.get("id"), # Store original item ID
            "item_code": item_data.get("item_code", ""), # Store item code
            "name": item_data.get("name", "صنف غير معروف"),
            "quantity": quantity,
            "price": float(item_data.get("price", 0.0)),
            "discount_value": float(item_data.get("discount_value", 0.0)),
            "tax_rate": float(item_data.get("tax_rate", 0.0)),
            "qty_on_hand": int(item_data.get("qty_on_hand", 0)),
            "total": 0.0 # Will be calculated in _update_table_row
        }
        self.current_receipt_items.append(receipt_item)

        # Add row to the table
        row_position = self.items_table.rowCount()
        self.items_table.insertRow(row_position)

        # Populate table row
        self._update_table_row(row_position, receipt_item)
        self._update_totals()

    def _update_table_row(self, row_idx: int, item_data: dict):
        """Updates a specific row in the items table with current item data."""
        self.items_table.blockSignals(True) # Block signals during programmatic update

        self.items_table.setItem(row_idx, 0, QTableWidgetItem(str(item_data.get("id", "")))) # Hidden ID
        self.items_table.setItem(row_idx, 1, QTableWidgetItem(str(item_data.get("name", ""))))
        self.items_table.setItem(row_idx, 2, QTableWidgetItem(str(item_data.get("quantity", 0)))) # Quantity

        # Make Price, Discount, Total columns read-only as they are calculated or default
        price_item = QTableWidgetItem(f"{item_data.get('price', 0.0):.2f}")
        price_item.setFlags(price_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.items_table.setItem(row_idx, 3, price_item) # Price

        discount_item = QTableWidgetItem(f"{item_data.get('discount_value', 0.0):.2f}")
        discount_item.setFlags(discount_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.items_table.setItem(row_idx, 4, discount_item) # Discount

        item_total = (item_data.get("price", 0.0) * item_data.get("quantity", 0)) - item_data.get("discount_value", 0.0)
        # Add tax per item if needed for display, or just sum up for grand total tax
        total_item = QTableWidgetItem(f"{item_total:.2f}")
        total_item.setFlags(total_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.items_table.setItem(row_idx, 5, total_item) # Total for the row

        self.items_table.blockSignals(False)
        item_data["total"] = item_total # Update total in the internal list


    def _update_totals(self):
        """Calculates and updates the receipt totals (subtotal, discount, tax, grand total)."""
        subtotal = 0.0
        total_discount = 0.0
        total_tax = 0.0
        for item in self.current_receipt_items:
            item_price_before_discount = item.get("price", 0.0) * item.get("quantity", 0)
            subtotal += item_price_before_discount
            total_discount += item.get("discount_value", 0.0)
            # Calculate tax on the amount AFTER discount
            taxable_amount_for_item = item_price_before_discount - item.get("discount_value", 0.0)
            total_tax += taxable_amount_for_item * item.get("tax_rate", 0.0)

        self.total_amount = subtotal - total_discount + total_tax

        self.subtotal_value_label.setText(f"{subtotal:.2f}")
        self.discount_value_label.setText(f"{total_discount:.2f}")
        self.tax_value_label.setText(f"{total_tax:.2f}")
        self.grand_total_value_label.setText(f"{self.total_amount:.2f}")
        self._update_change_due() # Update change whenever total changes

    def _update_change_due(self):
        """Calculates and updates the change due amount."""
        try:
            self.paid_amount = float(self.amount_paid_input.text())
        except ValueError:
            self.paid_amount = 0.0
            self.amount_paid_input.setText("0.00") # Reset invalid input

        self.change_amount = self.paid_amount - self.total_amount

        if self.change_amount < 0:
            self.change_due_value_label.setText(f"متبقي: {abs(self.change_amount):.2f}")
            self.change_due_value_label.setStyleSheet("color: red; font-weight: bold;")
        else:
            self.change_due_value_label.setText(f"{self.change_amount:.2f}")
            self.change_due_value_label.setStyleSheet("color: green; font-weight: bold;")

    def _handle_payment_method_change(self):
        """Handles logic based on selected payment method (e.g., enable/disable card fields)."""
        # Implement logic here if needed. For now, no special handling based on payment method.
        pass

    # def _show_customer_select_dialog(self):
    #     """Opens a dialog to select a customer."""
    #     if not SessionManager.has_permission(self.PERMISSION_SELECT_CUSTOMER):
    #          QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لاختيار عميل.")
    #          return
    #     # Implement a dialog to search and select customers
    #     # dialog = CustomerSelectDialog(self.customer_manager, self)
    #     # if dialog.exec() == QDialog.Accepted:
    #     #      selected_customer = dialog.get_selected_customer() # Assuming this returns a dict like {'id': id, 'name': name}
    #     #      if selected_customer:
    #     #           self._set_customer(selected_customer.get('id'), selected_customer.get('full_name_company')) # Use full_name_company or relevant name field

    # def _clear_customer(self):
    #      """Clears the selected customer."""
    #      if not SessionManager.has_permission(self.PERMISSION_SELECT_CUSTOMER):
    #          QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لمسح العميل.")
    #          return
    #      self._set_customer(None, "عميل نقدي")

    # def _set_customer(self, customer_id: int | None, customer_name: str):
    #      """Sets the current customer for the receipt."""
    #      self.current_customer_id = customer_id
    #      self.customer_name_label.setText(customer_name)


    def _process_payment(self):
        """Processes the payment and saves the POS receipt."""
        if not SessionManager.has_permission(self.PERMISSION_USE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء إيصال نقطة بيع.")
            return

        if not self.current_receipt_items:
            QMessageBox.warning(self, "لا توجد أصناف", "الرجاء إضافة أصناف إلى الفاتورة أولاً.")
            return
        if self.total_amount <= 0:
             QMessageBox.warning(self, "مبلغ غير صحيح", "إجمالي الفاتورة يجب أن يكون أكبر من صفر.")
             return
        try:
            paid = float(self.amount_paid_input.text())
        except ValueError:
            QMessageBox.warning(self, "مبلغ مدفوع غير صحيح", "الرجاء إدخال مبلغ مدفوع صحيح.")
            self.amount_paid_input.setFocus() # Focus on the input for correction
            return

        # Check if paid amount is less than total for non-cash payments (optional, system policy)
        # if paid < self.total_amount and self.payment_method_combo.currentText() != "مختلط": # Assuming mixed payment is allowed
        #     QMessageBox.warning(self, "المبلغ المدفوع غير كافٍ", "المبلغ المدفوع أقل من الإجمالي المطلوب لطريقة الدفع المحددة.")
        #     return

        # Check if paid amount is less than total for CASH payments only
        if paid < self.total_amount and self.payment_method_combo.currentText() == "نقداً":
             QMessageBox.warning(self, "المبلغ المدفوع غير كافٍ", "المبلغ المدفوع نقداً أقل من الإجمالي المطلوب.")
             self.amount_paid_input.setFocus()
             return


        receipt_header_data = {
            "customer_id": self.current_customer_id, # Will be None for cash customer
            "total_amount": self.total_amount,
            "paid_amount": paid,
            "change_amount": self.change_amount if self.change_amount > 0 else 0.0, # Only record positive change
            "payment_method": self.payment_method_combo.currentText(),
            "user_id": self.user_id, # User ID from SessionManager
            # Add other relevant header data like timestamp, branch_id (if applicable)
        }

        # Prepare items data for the manager
        receipt_items_data_for_manager = []
        for item in self.current_receipt_items:
             receipt_items_data_for_manager.append({
                 "item_id": item.get("id"),
                 "quantity": item.get("quantity"),
                 "unit_price": item.get("price"),
                 "discount_value": item.get("discount_value"),
                 "tax_rate": item.get("tax_rate"),
                 # Add other relevant item data like warehouse_id (determined by system policy/user input)
             })


        try:
            # Call SalesManager to create the POS receipt
            # Assuming create_pos_receipt returns success boolean and either new_receipt_id or error message
            success, result = self.sales_manager.create_pos_receipt(
                receipt_header_data,
                receipt_items_data_for_manager,
                self.user_id # Pass user_id to Manager for logging/tracking
            )

            if success:
                # Assuming result is the new receipt ID
                new_receipt_id = result # Or result.get('receipt_id') if it returns a dict
                QMessageBox.information(self, "تم الحفظ", f"تم حفظ الإيصال بنجاح. رقم الإيصال: {new_receipt_id}\nالباقي: {self.change_amount:.2f}")
                self.receipt_saved_signal.emit(new_receipt_id) # Emit signal with the new receipt ID
                self._print_receipt(new_receipt_id) # Print the saved receipt
                self.reset_pos_screen() # Reset the POS screen for a new sale
            else:
                 # Assuming result is the error message string
                 QMessageBox.critical(self, "خطأ في الحفظ", f"حدث خطأ أثناء حفظ الإيصال: {result}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء معالجة الدفع: {e}")


    # في ملف: ui/sales/pos_receipt_widget.py
# داخل كلاس: POSReceiptWidget

    def _print_receipt(self, receipt_id: int):
        """(النسخة المعدلة) تطبع الإيصال المحدد عن طريق إنشاء PDF وحفظه."""
        if not SessionManager.has_permission(self.PERMISSION_USE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لطباعة الإيصالات.")
            return

        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            # استدعاء دالة المدير التي أصبحت الآن تنشئ PDF
            file_path, message = self.sales_manager.print_pos_receipt(receipt_id, self.user_id)
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path:
                # هنا يمكنك إرسال الملف مباشرة إلى طابعة الإيصالات أو سؤال المستخدم
                # للحفاظ على البساطة، سنسأل المستخدم عن مكان الحفظ
                suggested_filename = os.path.basename(file_path)
                save_path, _ = QFileDialog.getSaveFileName(
                    self, "حفظ الإيصال كـ PDF", suggested_filename, "PDF Files (*.pdf)"
                )
                
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    
                    # يمكنك فتح الملف تلقائيًا بعد الحفظ
                    from PyQt6.QtGui import QDesktopServices
                    from PyQt6.QtCore import QUrl
                    QDesktopServices.openUrl(QUrl.fromLocalFile(save_path))
            else:
                QMessageBox.critical(self, "فشل الطباعة", message)
        except Exception as e:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ أثناء طباعة الإيصال: {e}\n{traceback.format_exc()}")
            

    def reset_pos_screen(self):
        """Resets the new sale tab for a fresh transaction."""
        self.current_receipt_items.clear()
        self.items_table.setRowCount(0)
        self.current_customer_id = None
        self.customer_name_label.setText("عميل نقدي")
        self.customer_search_input.clear()
        self.barcode_input.clear()
        self.amount_paid_input.setText("0.00")
        self.payment_method_combo.setCurrentIndex(0) # Reset to first payment method
        self._update_totals() # Recalculate totals (will set all to 0)
        self.barcode_input.setFocus() # Set focus to the barcode input for the next item
        self.tabs.setCurrentWidget(self.new_sale_widget) # Switch to the new sale tab


    # --- Past Receipts Tab Methods ---
    def _load_past_receipts(self):
        """Loads a summary of past POS receipts based on filters."""
        if not SessionManager.has_permission(self.PERMISSION_USE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض الإيصالات السابقة.")
            self.past_receipts_table.setRowCount(0)
            return

        date_from = self.date_from_edit.date().toString("yyyy-MM-dd")
        date_to = self.date_to_edit.date().toString("yyyy-MM-dd")
        customer_query = self.customer_filter_input.text().strip()
        status_query = self.status_filter_combo.currentText()
        if status_query == "الكل": status_query = None # Pass None if 'All' is selected

        filters = {
            "date_from": date_from,
            "date_to": date_to,
            "customer_query": customer_query, # Assuming the manager can filter by customer name/code
            "status": status_query
        }

        try:
            # Call SalesManager to get past receipts summary
            # Assuming get_past_pos_receipts_summary returns a list of dicts
            receipts_summary = self.sales_manager.get_past_pos_receipts_summary(filters)

            self.past_receipts_table.setRowCount(0)
            if not receipts_summary:
                QMessageBox.information(self, "لا توجد نتائج", "لم يتم العثور على إيصالات تطابق معايير البحث.")
                return

            # Populate the past receipts table
            for row, receipt_data in enumerate(receipts_summary):
                self.past_receipts_table.insertRow(row)
                self.past_receipts_table.setItem(row, 0, QTableWidgetItem(str(receipt_data.get("id", "")))) # Receipt ID
                self.past_receipts_table.setItem(row, 1, QTableWidgetItem(receipt_data.get("date", ""))) # Receipt Date
                self.past_receipts_table.setItem(row, 2, QTableWidgetItem(receipt_data.get("customer_name", ""))) # Customer Name
                self.past_receipts_table.setItem(row, 3, QTableWidgetItem(f"{receipt_data.get('total_amount', 0.0):.2f}")) # Total Amount
                self.past_receipts_table.setItem(row, 4, QTableWidgetItem(receipt_data.get("status", ""))) # Status
                self.past_receipts_table.setItem(row, 5, QTableWidgetItem(receipt_data.get("user_name", ""))) # User who created it (if available)

        except Exception as e:
            QMessageBox.critical(self, "خطأ في البحث", f"حدث خطأ أثناء البحث عن الإيصالات السابقة: {e}")


    def _view_selected_receipt_details(self):
        """Views the details of the selected past receipt."""
        if not SessionManager.has_permission(self.PERMISSION_USE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض تفاصيل الإيصال.")
            return

        selected_rows = self.past_receipts_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "لم يتم تحديد إيصال", "الرجاء تحديد إيصال من القائمة أولاً.")
            return

        selected_row_index = selected_rows[0].row()
        # Assuming Receipt ID is in the first column (index 0)
        receipt_id_item = self.past_receipts_table.item(selected_row_index, 0)
        if not receipt_id_item:
             QMessageBox.warning(self, "خطأ", "لا يمكن قراءة معرف الإيصال.")
             return

        receipt_id = int(receipt_id_item.text())

        try:
            # Call SalesManager to get full receipt details (header and items)
            # Assuming get_pos_receipt_details returns header dict and items list
            receipt_details = self.sales_manager.get_pos_receipt_details(receipt_id)

            if not receipt_details or not receipt_details.get('header'):
                 QMessageBox.warning(self, "خطأ", "لم يتم العثور على تفاصيل الإيصال المحدد.")
                 return

            header = receipt_details['header']
            items = receipt_details.get('items', []) # Use .get for safety


            # --- Display Details in a Message Box or a new Dialog ---
            # For simplicity, display in a message box. A dedicated dialog might be better for complex details.
            details_text = f"تفاصيل الإيصال رقم: {header.get('receipt_number', receipt_id)}\n"
            details_text += f"التاريخ: {header.get('receipt_date', 'N/A')}\n"
            details_text += f"العميل: {header.get('customer_name', 'عميل نقدي')}\n" # Assuming customer_name is in header
            details_text += f"المستخدم: {header.get('user_name', 'N/A')}\n" # Assuming user_name is in header
            details_text += "-" * 20 + "\n"
            details_text += "الأصناف:\n"
            if items:
                for item in items:
                    details_text += f"- {item.get('item_name', 'صنف غير معروف')} (كمية: {item.get('quantity', 0)}, سعر: {item.get('unit_price', 0.0):.2f}, إجمالي: {item.get('line_total', 0.0):.2f})\n" # Assuming keys in item dict
            else:
                details_text += "لا توجد أصناف.\n"
            details_text += "-" * 20 + "\n"
            details_text += f"الإجمالي الكلي: {header.get('total_amount', 0.0):.2f}\n"
            details_text += f"المدفوع: {header.get('paid_amount', 0.0):.2f}\n"
            details_text += f"الباقي: {header.get('change_amount', 0.0):.2f}\n" # Assuming change_amount is in header
            details_text += f"طريقة الدفع: {header.get('payment_method', 'N/A')}\n"

            QMessageBox.information(self, f"تفاصيل الإيصال رقم {receipt_id}", details_text)

        except Exception as e:
             QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء عرض تفاصيل الإيصال: {e}")


    def _reprint_selected_receipt(self):
        """Reprints the selected past receipt."""
        if not SessionManager.has_permission(self.PERMISSION_USE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإعادة طباعة الإيصالات.")
            return

        selected_rows = self.past_receipts_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "لم يتم تحديد إيصال", "الرجاء تحديد إيصال من القائمة أولاً.")
            return
        selected_row_index = selected_rows[0].row()
        # Assuming Receipt ID is in the first column (index 0)
        receipt_id_item = self.past_receipts_table.item(selected_row_index, 0)
        if not receipt_id_item:
             QMessageBox.warning(self, "خطأ", "لا يمكن قراءة معرف الإيصال.")
             return
        receipt_id = int(receipt_id_item.text())

        self._print_receipt(receipt_id) # Call the existing print method


# --- For Standalone Testing ---
if __name__ == "__main__":
    import sys
    # from PyQt6.QtCore import QDateTime # Already imported

    # Dummy SessionManager for testing
    class SessionManager:
        _current_user = {"id": 1, "username": "test_pos_user", "full_name": "موظف نقطة بيع"}
        _permissions = {
            "sales.pos.use": True,
  # Set to False to test disabling customer selection
        }

        @staticmethod
        def get_current_user_id(): return SessionManager._current_user["id"] if SessionManager._current_user else None
        @staticmethod
        def get_current_user_details(): return SessionManager._current_user
        @staticmethod
        def has_permission(permission_key):
            print(f"Checking permission: {permission_key}")
            return SessionManager._permissions.get(permission_key, False)
        @staticmethod
        def logout(): SessionManager._current_user = None
        @staticmethod
        def login(user_id, username, full_name, roles_details=None):
             SessionManager._current_user = {"id": user_id, "username": username, "full_name": full_name}
             # In a real scenario, roles_details would populate _permissions dynamically

    # Dummy Managers for testing
    class ItemManager:
        def get_item_by_barcode_or_code(self, barcode_or_code):
            print(f"[Mock ItemManager] Searching for item: {barcode_or_code}")
            # Simulate finding an item
            if barcode_or_code == "123":
                 return {"id": 101, "item_code": "ITM123", "name_ar": "كتاب محاسبة", "default_sale_price": 50.0, "qty_on_hand": 10, "tax_rate": 0.15}
            elif barcode_or_code == "456":
                 return {"id": 102, "item_code": "ITM456", "name_ar": "قلم", "default_sale_price": 2.5, "qty_on_hand": 200, "tax_rate": 0.15}
            return None

    class SalesManager:
        def create_pos_receipt(self, header_data, items_data, user_id):
            print(f"[Mock SalesManager] Creating POS Receipt: {header_data}")
            print(f"[Mock SalesManager] Items: {items_data}")
            print(f"[Mock SalesManager] User ID: {user_id}")
            # Simulate success and return a dummy ID
            simulated_id = QDateTime.currentDateTime().toSecsSinceEpoch() % 100000
            return True, simulated_id

        def get_past_pos_receipts_summary(self, filters):
            print(f"[Mock SalesManager] Getting past receipts summary with filters: {filters}")
            # Simulate fetching summary data
            return [
                {"id": 1001, "date": "2024-05-10", "customer_name": "أحمد علي", "total_amount": 150.75, "status": "مدفوع", "user_name": "موظف1"},
                {"id": 1002, "date": "2024-05-11", "customer_name": "عميل نقدي", "total_amount": 75.00, "status": "مدفوع", "user_name": "موظف2"},
                {"id": 1003, "date": "2024-05-12", "customer_name": "سارة محمود", "total_amount": 220.00, "status": "مرتجع جزئي", "user_name": "موظف1"}
            ]

        def get_pos_receipt_details(self, receipt_id):
            print(f"[Mock SalesManager] Getting details for receipt ID: {receipt_id}")
            # Simulate fetching details
            if receipt_id == 1001:
                 header = {"receipt_number": "POS-1001", "receipt_date": "2024-05-10", "customer_name": "أحمد علي", "user_name": "موظف1", "total_amount": 150.75, "paid_amount": 160.00, "change_amount": 9.25, "payment_method": "نقداً"}
                 items = [{"item_name": "كتاب محاسبة", "quantity": 3, "unit_price": 50.0, "line_total": 150.0, "discount_value": 0.0, "tax_rate": 0.15}] # Simplified item data
                 return {"header": header, "items": items}
            return None

        def print_pos_receipt(self, receipt_id, user_id):
             print(f"[Mock SalesManager] Printing receipt ID {receipt_id} by user {user_id}")
             # Simulate printing
             return True, f"تم إرسال الإيصال رقم {receipt_id} إلى الطابعة (محاكاة)."

    class CustomerSupplierManager:
         def get_customer_by_id(self, customer_id):
             print(f"[Mock CustomerManager] Getting customer by ID: {customer_id}")
             # Simulate getting customer details
             return {"id": customer_id, "full_name_company": f"العميل رقم {customer_id}"}

    # --- End Dummy Managers ---


    app = QApplication(sys.argv)

    # Simulate login for testing
    SessionManager.login(1, "test_pos_user", "موظف نقطة بيع", roles_details=[{"role_name": "POS Operator", "permissions": ["sales.pos.use", "sales.pos.create_receipt", "sales.pos.add_item", "sales.pos.process_payment", "sales.pos.reprint", "sales.pos.past_receipts.view", "sales.pos.past_receipts.view_details"]}]) # Assign some permissions

    pos_widget = POSReceiptWidget() # No need to pass managers or user_id if using SessionManager
    pos_widget.setWindowTitle("نقطة بيع (تجريبي)")
    pos_widget.setGeometry(100, 100, 1000, 700)
    pos_widget.show()
    sys.exit(app.exec())