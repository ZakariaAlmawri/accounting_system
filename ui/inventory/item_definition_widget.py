# accounting_system/ui/inventory/item_definition_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QCheckBox,
    QDoubleSpinBox, QSpinBox, QTextEdit, QScrollArea, QGroupBox,
    QHeaderView, QAbstractItemView, QFrame,
    QDialog, QDialogButtonBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from modules.inventory.item_manager import ItemManager
from core.session_manager import SessionManager

# --- الكلاسات المساعدة (تبقى كما هي) ---
class AccountSelectionDialog(QDialog):
    # ... الكود الخاص بهذا الكلاس يبقى كما هو دون تغيير ...
    def __init__(self, accounts, parent=None):
        super().__init__(parent)
        self.setWindowTitle("اختيار حساب")
        self.setMinimumSize(500, 400)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.accounts = accounts
        self.selected_account_id = None
        self.selected_account_display = None
        layout = QVBoxLayout(self)
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("بحث:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بالرقم أو الاسم...")
        self.search_input.textChanged.connect(self.filter_accounts)
        search_layout.addWidget(self.search_input)
        layout.addLayout(search_layout)
        self.accounts_table = QTableWidget()
        self.accounts_table.setColumnCount(3)
        self.accounts_table.setHorizontalHeaderLabels(["ID", "رقم الحساب", "اسم الحساب"])
        self.accounts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.accounts_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.accounts_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.accounts_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.accounts_table.setColumnHidden(0, True)
        self.accounts_table.doubleClicked.connect(self.accept_selection)
        layout.addWidget(self.accounts_table)
        self.populate_table()
        self.dialog_buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.dialog_buttons.accepted.connect(self.accept_selection)
        self.dialog_buttons.rejected.connect(self.reject)
        self.dialog_buttons.button(QDialogButtonBox.StandardButton.Ok).setText("اختيار")
        self.dialog_buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        layout.addWidget(self.dialog_buttons)

    def populate_table(self):
        self.accounts_table.setRowCount(0)
        for account in self.accounts:
            row_position = self.accounts_table.rowCount()
            self.accounts_table.insertRow(row_position)
            id_item = QTableWidgetItem(str(account['id']))
            id_item.setData(Qt.ItemDataRole.UserRole, account['id'])
            self.accounts_table.setItem(row_position, 0, id_item)
            self.accounts_table.setItem(row_position, 1, QTableWidgetItem(account['account_code']))
            self.accounts_table.setItem(row_position, 2, QTableWidgetItem(account['account_name']))

    def filter_accounts(self):
        search_text = self.search_input.text().strip().lower()
        for row in range(self.accounts_table.rowCount()):
            code_item = self.accounts_table.item(row, 1)
            name_item = self.accounts_table.item(row, 2)
            match = ((code_item and search_text in code_item.text().lower()) or (name_item and search_text in name_item.text().lower()))
            self.accounts_table.setRowHidden(row, not match)

    def accept_selection(self):
        selected_rows = self.accounts_table.selectedItems()
        if not selected_rows:
            QMessageBox.warning(self, "لم يتم الاختيار", "الرجاء تحديد حساب من القائمة.")
            return
        selected_row_index = selected_rows[0].row()
        self.selected_account_id = self.accounts_table.item(selected_row_index, 0).data(Qt.ItemDataRole.UserRole)
        acc_code = self.accounts_table.item(selected_row_index, 1).text()
        acc_name = self.accounts_table.item(selected_row_index, 2).text()
        self.selected_account_display = f"{acc_code} - {acc_name}"
        self.accept()

class CategorySelectionDialog(QDialog):
    # ... الكود الخاص بهذا الكلاس يبقى كما هو دون تغيير ...
    category_selected = pyqtSignal(dict)
    def __init__(self, categories, parent=None):
        super().__init__(parent)
        self.setWindowTitle("اختيار فئة الصنف")
        self.setMinimumSize(600, 450)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.categories_data = categories
        layout = QVBoxLayout(self)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بكود أو اسم الفئة...")
        self.search_input.textChanged.connect(self.filter_table)
        layout.addWidget(self.search_input)
        self.categories_table = QTableWidget()
        self.categories_table.setColumnCount(3)
        self.categories_table.setHorizontalHeaderLabels(["ID", "كود الفئة", "اسم الفئة"])
        self.categories_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.categories_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.categories_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.categories_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.categories_table.setColumnHidden(0, True)
        self.categories_table.doubleClicked.connect(self.accept_selection)
        layout.addWidget(self.categories_table)
        self.populate_table()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept_selection)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def populate_table(self):
        self.categories_table.setRowCount(0)
        for category in self.categories_data:
            row = self.categories_table.rowCount()
            self.categories_table.insertRow(row)
            id_item = QTableWidgetItem(str(category['id']))
            id_item.setData(Qt.ItemDataRole.UserRole, category) 
            self.categories_table.setItem(row, 0, id_item)
            self.categories_table.setItem(row, 1, QTableWidgetItem(category.get('category_code', '')))
            self.categories_table.setItem(row, 2, QTableWidgetItem(category.get('name', '')))

    def filter_table(self):
        search_text = self.search_input.text().strip().lower()
        for row in range(self.categories_table.rowCount()):
            code_item = self.categories_table.item(row, 1)
            name_item = self.categories_table.item(row, 2)
            match = not search_text or (code_item and search_text in code_item.text().lower()) or (name_item and search_text in name_item.text().lower())
            self.categories_table.setRowHidden(row, not match)
    
    def accept_selection(self):
        selected_rows = self.categories_table.selectedItems()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد فئة.")
            return
        selected_row_index = selected_rows[0].row()
        selected_category_data = self.categories_table.item(selected_row_index, 0).data(Qt.ItemDataRole.UserRole)
        self.category_selected.emit(dict(selected_category_data))
        self.accept()

class UnitConversionsDialog(QDialog):
    # ... الكود الخاص بهذا الكلاس يبقى كما هو دون تغيير ...
    def __init__(self, all_units, base_unit_id, current_conversions, parent=None):
        super().__init__(parent)
        self.all_units = all_units
        self.base_unit_id = base_unit_id
        self.conversions_data = current_conversions
        self.setWindowTitle("إدارة وحدات التحويل والأسعار")
        self.setMinimumSize(700, 400)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.init_ui()
        self._populate_table()

    def init_ui(self):
        layout = QVBoxLayout(self)
        self.conversions_table = QTableWidget()
        self.conversions_table.setColumnCount(6)
        self.conversions_table.setHorizontalHeaderLabels(["ID الوحدة", "الوحدة", "معامل التحويل", "سعر الشراء", "سعر البيع", "إجراء"])
        self.conversions_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.conversions_table.setColumnHidden(0, True)
        layout.addWidget(self.conversions_table)
        add_conversion_button = QPushButton("إضافة وحدة جديدة")
        add_conversion_button.clicked.connect(lambda: self._add_conversion_row())
        button_layout = QHBoxLayout()
        button_layout.addWidget(add_conversion_button)
        button_layout.addStretch()
        layout.addLayout(button_layout)
        dialog_buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        dialog_buttons.button(QDialogButtonBox.StandardButton.Ok).setText("موافق")
        dialog_buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        dialog_buttons.accepted.connect(self.accept)
        dialog_buttons.rejected.connect(self.reject)
        layout.addWidget(dialog_buttons)

    def _populate_table(self):
        for conv in self.conversions_data:
            self._add_conversion_row(conv)

    def _add_conversion_row(self, conversion_data=None):
        row_position = self.conversions_table.rowCount()
        self.conversions_table.insertRow(row_position)
        
        unit_combo = QComboBox()
        self.populate_units_combo(unit_combo)
        self.conversions_table.setCellWidget(row_position, 1, unit_combo)
        if conversion_data:
            unit_combo.setCurrentIndex(unit_combo.findData(conversion_data.get('from_uom_id')))

        factor_spinbox = QDoubleSpinBox()
        factor_spinbox.setRange(0.0001, 999999999)
        factor_spinbox.setValue(conversion_data.get('conversion_factor', 1.0) if conversion_data else 1.0)
        self.conversions_table.setCellWidget(row_position, 2, factor_spinbox)
        
        # --- [بداية التعديل] إلغاء الأرقام العشرية ---
        purchase_price_spinbox = QDoubleSpinBox()
        purchase_price_spinbox.setRange(0, 999999999)
        purchase_price_spinbox.setDecimals(0)
        purchase_price_spinbox.setGroupSeparatorShown(True)
        purchase_price = conversion_data.get('purchase_price') if conversion_data else None
        purchase_price_spinbox.setValue(float(purchase_price) if purchase_price is not None else 0.0)
        self.conversions_table.setCellWidget(row_position, 3, purchase_price_spinbox)
        
        sale_price_spinbox = QDoubleSpinBox()
        sale_price_spinbox.setRange(0, 999999999)
        sale_price_spinbox.setDecimals(0)
        sale_price_spinbox.setGroupSeparatorShown(True)
        sale_price = conversion_data.get('sale_price') if conversion_data else None
        sale_price_spinbox.setValue(float(sale_price) if sale_price is not None else 0.0)
        self.conversions_table.setCellWidget(row_position, 4, sale_price_spinbox)
        # --- [نهاية التعديل] ---

        delete_button = QPushButton()
        delete_button.setIcon(QIcon.fromTheme("edit-delete"))
        delete_button.setToolTip("حذف هذا الصف")
        delete_button.clicked.connect(self._remove_conversion_row)
        self.conversions_table.setCellWidget(row_position, 5, delete_button)

    def _remove_conversion_row(self):
        sender_button = self.sender()
        if sender_button:
            for row in range(self.conversions_table.rowCount()):
                if self.conversions_table.cellWidget(row, 5) == sender_button:
                    self.conversions_table.removeRow(row)
                    break

    def populate_units_combo(self, combo: QComboBox):
        combo.clear()
        combo.addItem("اختر وحدة...", None)
        for unit in self.all_units:
            if unit['id'] != self.base_unit_id:
                combo.addItem(unit['name'], unit['id'])

    def get_conversions_data(self):
        conversions_list = []
        for row in range(self.conversions_table.rowCount()):
            unit_combo = self.conversions_table.cellWidget(row, 1)
            factor_spin = self.conversions_table.cellWidget(row, 2)
            purchase_spin = self.conversions_table.cellWidget(row, 3)
            sale_spin = self.conversions_table.cellWidget(row, 4)
            unit_id = unit_combo.currentData()
            if unit_id is not None and factor_spin.value() > 0:
                conv_data = {
                    "from_uom_id": unit_id,
                    "conversion_factor": factor_spin.value(),
                    "purchase_price": purchase_spin.value(),
                    "sale_price": sale_spin.value(),
                }
                conversions_list.append(conv_data)
        return conversions_list

class ItemDialog(QDialog):
    # ... الكود الخاص بهذا الكلاس يبقى كما هو مع تعديل الأسعار ...
    def __init__(self, parent=None, item_data=None, categories=None, units=None, accounts=None, vendors=None):
        super().__init__(parent)
        self.item_manager = ItemManager()
        self.item_data_original = item_data or {}
        self.categories = categories or []
        self.units = units or []
        self.accounts = accounts or []
        self.vendors = vendors or []
        self.conversions_list = self.item_data_original.get('conversions', [])
        self.selected_category_id = None
        self.selected_revenue_account_id = None
        self.selected_cogs_account_id = None
        self.selected_inventory_account_id = None
        self.is_new_item = not bool(self.item_data_original)
        self.setWindowTitle("إضافة صنف جديد" if self.is_new_item else "تعديل بيانات الصنف")
        self.setMinimumSize(800, 600)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.init_ui()
        if not self.is_new_item:
            self.load_item_data_into_dialog()
        else:
            self.is_active_checkbox.setChecked(True)
            self._toggle_advanced_settings_visibility()
            self._update_ui_for_item_type()

    def init_ui(self):
        dialog_layout = QVBoxLayout(self)
        scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True)
        dialog_layout.addWidget(scroll_area)
        container_widget = QWidget(); scroll_area.setWidget(container_widget)
        main_layout = QVBoxLayout(container_widget)

        basic_info_group = QGroupBox("البيانات الأساسية")
        main_layout.addWidget(basic_info_group)
        basic_layout = QFormLayout(basic_info_group)
        self.category_display = QLineEdit(); self.category_display.setReadOnly(True)
        category_button = QPushButton("اختيار فئة*"); category_button.clicked.connect(self.open_category_selection_dialog)
        category_layout = QHBoxLayout(); category_layout.addWidget(self.category_display); category_layout.addWidget(category_button)
        basic_layout.addRow(category_layout)
        self.item_code_input = QLineEdit(); self.item_code_input.setReadOnly(True); self.item_code_input.setPlaceholderText("يتم توليده تلقائياً")
        basic_layout.addRow("كود الصنف*:", self.item_code_input)
        self.barcode_input = QLineEdit(); self.barcode_input.setMaxLength(100)
        basic_layout.addRow("الباركود:", self.barcode_input)
        self.name_ar_input = QLineEdit(); self.name_ar_input.setMaxLength(100)
        basic_layout.addRow("الاسم (عربي)*:", self.name_ar_input)
        self.name_en_input = QLineEdit(); self.name_en_input.setMaxLength(100)
        basic_layout.addRow("الاسم (إنجليزي):", self.name_en_input)
        self.description_input = QTextEdit(); self.description_input.setFixedHeight(60)
        basic_layout.addRow("الوصف:", self.description_input)
        self.base_unit_combo = QComboBox(); self.base_unit_combo.setPlaceholderText("اختر وحدة قياس...")
        for unit in self.units: self.base_unit_combo.addItem(unit['name'], unit['id'])
        basic_layout.addRow("وحدة القياس الأساسية*:", self.base_unit_combo)
        self.item_type_combo = QComboBox(); self.item_type_combo.addItems(["Stockable", "Non-Stockable", "Service"])
        self.item_type_combo.currentTextChanged.connect(self._update_ui_for_item_type)
        basic_layout.addRow("نوع الصنف*:", self.item_type_combo)
        pricing_layout = QHBoxLayout()
        # --- [بداية التعديل] إلغاء الأرقام العشرية ---
        self.default_sale_price_input = QDoubleSpinBox()
        self.default_sale_price_input.setRange(0, 999999999)
        self.default_sale_price_input.setDecimals(0)
        self.default_sale_price_input.setGroupSeparatorShown(True)
        self.default_purchase_price_input = QDoubleSpinBox()
        self.default_purchase_price_input.setRange(0, 999999999)
        self.default_purchase_price_input.setDecimals(0)
        self.default_purchase_price_input.setGroupSeparatorShown(True)
        # --- [نهاية التعديل] ---
        pricing_layout.addWidget(QLabel("سعر البيع الافتراضي*:")); pricing_layout.addWidget(self.default_sale_price_input)
        pricing_layout.addSpacing(20)
        pricing_layout.addWidget(QLabel("سعر الشراء الافتراضي:")); pricing_layout.addWidget(self.default_purchase_price_input)
        basic_layout.addRow(pricing_layout)
        self.is_active_checkbox = QCheckBox("نشط")
        basic_layout.addRow(self.is_active_checkbox)

        self.conversions_button = QPushButton("وحدات التحويل والأسعار...")
        self.conversions_button.clicked.connect(self.open_conversions_dialog)
        main_layout.addWidget(self.conversions_button)
        
        self.advanced_settings_button = QPushButton("إعدادات متقدمة...")
        self.advanced_settings_button.setCheckable(True)
        self.advanced_settings_button.toggled.connect(self._toggle_advanced_settings_visibility)
        main_layout.addWidget(self.advanced_settings_button)
        
        self.advanced_settings_group = QGroupBox("الإعدادات المتقدمة")
        self.advanced_settings_group.setVisible(False)
        main_layout.addWidget(self.advanced_settings_group)
        advanced_layout = QFormLayout(self.advanced_settings_group)
        self.valuation_method_combo = QComboBox(); self.valuation_method_combo.addItems(["Average Cost", "FIFO", "LIFO"])
        advanced_layout.addRow("طريقة التقييم:", self.valuation_method_combo)
        self.revenue_account_display = QLineEdit(); self.revenue_account_display.setReadOnly(True)
        revenue_button = QPushButton("اختيار"); revenue_button.clicked.connect(lambda: self.open_account_selection_dialog('revenue'))
        revenue_layout = QHBoxLayout(); revenue_layout.addWidget(self.revenue_account_display); revenue_layout.addWidget(revenue_button)
        advanced_layout.addRow("حساب الإيرادات*:", revenue_layout)
        self.cogs_account_widget = QWidget()
        self.cogs_account_display = QLineEdit(); self.cogs_account_display.setReadOnly(True)
        cogs_button = QPushButton("اختيار"); cogs_button.clicked.connect(lambda: self.open_account_selection_dialog('cogs'))
        cogs_layout = QHBoxLayout(self.cogs_account_widget); cogs_layout.setContentsMargins(0,0,0,0); cogs_layout.addWidget(self.cogs_account_display); cogs_layout.addWidget(cogs_button)
        advanced_layout.addRow("حساب تكلفة المبيعات (COGS)*:", self.cogs_account_widget)
        self.inventory_account_widget = QWidget()
        self.inventory_account_display = QLineEdit(); self.inventory_account_display.setReadOnly(True)
        inventory_button = QPushButton("اختيار"); inventory_button.clicked.connect(lambda: self.open_account_selection_dialog('inventory'))
        inventory_layout = QHBoxLayout(self.inventory_account_widget); inventory_layout.setContentsMargins(0,0,0,0); inventory_layout.addWidget(self.inventory_account_display); inventory_layout.addWidget(inventory_button)
        advanced_layout.addRow("حساب المخزون (أصل):", self.inventory_account_widget)
        self.reorder_level_input = QSpinBox(); self.reorder_level_input.setRange(0, 999999)
        advanced_layout.addRow("حد إعادة الطلب:", self.reorder_level_input)
        self.maximum_stock_input = QSpinBox(); self.maximum_stock_input.setRange(0, 999999)
        advanced_layout.addRow("الحد الأقصى للمخزون:", self.maximum_stock_input)
        self.preferred_vendor_combo = QComboBox(); self.preferred_vendor_combo.setPlaceholderText("اختر المورد...")
        self.preferred_vendor_combo.addItem("لا يوجد", None)
        for vendor in self.vendors: self.preferred_vendor_combo.addItem(vendor['full_name_company'], vendor['id'])
        advanced_layout.addRow("المورد المفضل:", self.preferred_vendor_combo)
        
        self.dialog_buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.dialog_buttons.accepted.connect(self.accept)
        self.dialog_buttons.rejected.connect(self.reject)
        self.dialog_buttons.button(QDialogButtonBox.StandardButton.Save).setText("حفظ")
        self.dialog_buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        dialog_layout.addWidget(self.dialog_buttons)

    def open_conversions_dialog(self):
        base_unit_id = self.base_unit_combo.currentData()
        if not base_unit_id:
            QMessageBox.warning(self, "تنبيه", "الرجاء اختيار وحدة قياس أساسية أولاً.")
            return
        dialog = UnitConversionsDialog(all_units=self.units, base_unit_id=base_unit_id, current_conversions=self.conversions_list, parent=self)
        if dialog.exec():
            self.conversions_list = dialog.get_conversions_data()
            # لا داعي لعرض رسالة هنا، الحفظ يتم عند ضغط "حفظ" الرئيسي
    # ... باقي دوال ItemDialog تبقى كما هي ...
    def _toggle_advanced_settings_visibility(self):
        is_checked = self.advanced_settings_button.isChecked()
        self.advanced_settings_group.setVisible(is_checked)
        self.advanced_settings_button.setText("إخفاء الإعدادات المتقدمة" if is_checked else "إظهار الإعدادات المتقدمة")
    def open_category_selection_dialog(self):
        dialog = CategorySelectionDialog(self.categories, self)
        dialog.category_selected.connect(self._handle_category_selection)
        dialog.exec()
    def _handle_category_selection(self, category_data):
        self.selected_category_id = category_data['id']
        self.category_display.setText(f"{category_data.get('category_code', '')} - {category_data.get('name', '')}")
        self.selected_revenue_account_id = category_data.get('default_revenue_account_id')
        self.revenue_account_display.setText(self.find_account_display_text(self.selected_revenue_account_id))
        self.selected_cogs_account_id = category_data.get('default_cogs_account_id')
        self.cogs_account_display.setText(self.find_account_display_text(self.selected_cogs_account_id))
        self.selected_inventory_account_id = category_data.get('default_inventory_account_id')
        self.inventory_account_display.setText(self.find_account_display_text(self.selected_inventory_account_id))
        if self.is_new_item:
            try:
                next_code = self.item_manager.generate_next_item_code(self.selected_category_id)
                self.item_code_input.setText(next_code)
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"فشل في توليد كود الصنف: {e}")
                self.item_code_input.clear()
    def open_account_selection_dialog(self, account_type):
        dialog = AccountSelectionDialog(self.accounts, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            if account_type == 'revenue':
                self.selected_revenue_account_id = dialog.selected_account_id
                self.revenue_account_display.setText(dialog.selected_account_display)
            elif account_type == 'cogs':
                self.selected_cogs_account_id = dialog.selected_account_id
                self.cogs_account_display.setText(dialog.selected_account_display)
            elif account_type == 'inventory':
                self.selected_inventory_account_id = dialog.selected_account_id
                self.inventory_account_display.setText(dialog.selected_account_display)
    def _update_ui_for_item_type(self):
        item_type = self.item_type_combo.currentText()
        is_stockable = (item_type == "Stockable")
        self.valuation_method_combo.setEnabled(is_stockable)
        self.cogs_account_widget.setEnabled(is_stockable)
        self.inventory_account_widget.setEnabled(is_stockable)
        self.reorder_level_input.setEnabled(is_stockable)
        self.maximum_stock_input.setEnabled(is_stockable)
        self.conversions_button.setEnabled(is_stockable)
        if not is_stockable:
            self.valuation_method_combo.setCurrentIndex(-1)
            self.cogs_account_display.clear(); self.selected_cogs_account_id = None
            self.inventory_account_display.clear(); self.selected_inventory_account_id = None
            self.reorder_level_input.setValue(0); self.maximum_stock_input.setValue(0)
            self.conversions_list = []
        else:
            self.valuation_method_combo.setCurrentText("Average Cost")
    def find_account_display_text(self, account_id):
        if account_id is None: return ""
        for acc in self.accounts:
            if acc['id'] == account_id: return f"{acc['account_code']} - {acc['account_name']}"
        return f"حساب غير معروف (ID: {account_id})"
    def load_item_data_into_dialog(self):
        cat_id = self.item_data_original.get('item_category_id'); self.selected_category_id = cat_id
        for cat in self.categories:
            if cat['id'] == cat_id: self.category_display.setText(f"{cat.get('category_code', '')} - {cat.get('name', '')}"); break
        self.item_code_input.setText(self.item_data_original.get('item_code', ''))
        self.barcode_input.setText(self.item_data_original.get('barcode', ''))
        self.name_ar_input.setText(self.item_data_original.get('name_ar', ''))
        self.name_en_input.setText(self.item_data_original.get('name_en', ''))
        self.description_input.setPlainText(self.item_data_original.get('description', ''))
        unit_id = self.item_data_original.get('base_unit_of_measure_id')
        if unit_id is not None: self.base_unit_combo.setCurrentIndex(self.base_unit_combo.findData(unit_id))
        item_type = self.item_data_original.get('item_type', 'Stockable'); self.item_type_combo.setCurrentText(item_type)
        self.default_sale_price_input.setValue(self.item_data_original.get('default_sale_price', 0.0))
        self.default_purchase_price_input.setValue(self.item_data_original.get('default_purchase_price', 0.0))
        self.is_active_checkbox.setChecked(bool(self.item_data_original.get('is_active', True)))
        self._update_ui_for_item_type()
        val_method = self.item_data_original.get('valuation_method')
        if val_method and self.valuation_method_combo.isEnabled(): self.valuation_method_combo.setCurrentText(val_method)
        self.selected_revenue_account_id = self.item_data_original.get('revenue_account_id')
        self.revenue_account_display.setText(self.find_account_display_text(self.selected_revenue_account_id))
        if self.cogs_account_widget.isEnabled():
            self.selected_cogs_account_id = self.item_data_original.get('cogs_account_id')
            self.cogs_account_display.setText(self.find_account_display_text(self.selected_cogs_account_id))
        if self.inventory_account_widget.isEnabled():
            self.selected_inventory_account_id = self.item_data_original.get('inventory_account_id')
            self.inventory_account_display.setText(self.find_account_display_text(self.selected_inventory_account_id))
        if self.reorder_level_input.isEnabled():
            self.reorder_level_input.setValue(self.item_data_original.get('reorder_level', 0) or 0)
            self.maximum_stock_input.setValue(self.item_data_original.get('maximum_stock_level', 0) or 0)
        pref_vend_id = self.item_data_original.get('preferred_vendor_id')
        if pref_vend_id is not None: self.preferred_vendor_combo.setCurrentIndex(self.preferred_vendor_combo.findData(pref_vend_id))
        else: self.preferred_vendor_combo.setCurrentIndex(0)
    def get_item_data(self):
        item_type = self.item_type_combo.currentText(); is_stockable = (item_type == "Stockable")
        valuation_method = self.valuation_method_combo.currentText() if is_stockable and self.valuation_method_combo.currentIndex() >= 0 else None
        data = {
            'item_code': self.item_code_input.text().strip(),'name_ar': self.name_ar_input.text().strip(),
            'name_en': self.name_en_input.text().strip(),'description': self.description_input.toPlainText().strip(),
            'item_category_id': self.selected_category_id,'base_unit_of_measure_id': self.base_unit_combo.currentData(),
            'item_type': item_type,'valuation_method': valuation_method,'barcode': self.barcode_input.text().strip(),
            'default_sale_price': self.default_sale_price_input.value(),'default_purchase_price': self.default_purchase_price_input.value(),
            'revenue_account_id': self.selected_revenue_account_id,
            'cogs_account_id': self.selected_cogs_account_id if is_stockable else None,
            'inventory_account_id': self.selected_inventory_account_id if is_stockable else None,
            'reorder_level': self.reorder_level_input.value() if is_stockable else None,
            'maximum_stock_level': self.maximum_stock_input.value() if is_stockable else None,
            'preferred_vendor_id': self.preferred_vendor_combo.currentData(),
            'is_active': 1 if self.is_active_checkbox.isChecked() else 0,
            'created_by_user_id': SessionManager.get_current_user_id(),
            'conversions': self.conversions_list if is_stockable else []
        }
        if not self.is_new_item:
            data['id'] = self.item_data_original['id']
            data['updated_by_user_id'] = SessionManager.get_current_user_id()
            data.pop('created_by_user_id', None)
        return data

class ItemDetailsDialog(QDialog):
    def __init__(self, item_details, parent=None):
        super().__init__(parent)
        self.item_details = item_details; self.setWindowTitle("تفاصيل الصنف"); self.setMinimumSize(450, 550)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        main_layout = QVBoxLayout(self)
        scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True); main_layout.addWidget(scroll_area)
        content_widget = QWidget(); scroll_area.setWidget(content_widget)
        details_layout = QFormLayout(content_widget)
        details_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        details_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        display_order = [
            ("كود الصنف", "item_code"), ("الاسم (عربي)", "name_ar"), ("الاسم (إنجليزي)", "name_en"),
            ("الوصف", "description"), ("الفئة", "category_name"), ("وحدة القياس", "unit_name"),
            ("نوع الصنف", "item_type"), ("الحالة", "is_active"), ("سعر البيع", "default_sale_price"),
            ("سعر الشراء", "default_purchase_price"), ("طريقة التقييم", "valuation_method"),
            ("حد إعادة الطلب", "reorder_level"), ("أقصى مخزون", "maximum_stock_level"),
            ("المورد المفضل", "preferred_vendor_name"), ("حساب الإيرادات", "revenue_account_display"),
            ("حساب تكلفة المبيعات", "cogs_account_display"), ("حساب المخزون", "inventory_account_display")
        ]
        for label, key in display_order:
            value = self.item_details.get(key)
            if value is None or str(value).strip() == "": continue
            if key == 'is_active': value_text = "نشط" if bool(value) else "غير نشط"
            elif key in ['default_sale_price', 'default_purchase_price']: value_text = f"{float(value):.0f}"
            else: value_text = str(value)
            value_label = QLabel(value_text); value_label.setWordWrap(True)
            value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            details_layout.addRow(QLabel(f"<b>{label}:</b>"), value_label)
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        button_box.button(QDialogButtonBox.StandardButton.Ok).setText("موافق")
        button_box.accepted.connect(self.accept); main_layout.addWidget(button_box)

class ItemDefinitionWidget(QWidget):
    item_saved_or_updated = pyqtSignal()
    PERMISSION_VIEW = "items.view"
    PERMISSION_MANAGE = "items.manage"
    PERMISSION_CREATE = "items.create"
    PERMISSION_EDIT = "items.edit"
    PERMISSION_DELETE = "items.delete"
    PERMISSION_TOGGLE = "items.toggle_active"

    def __init__(self, auth_manager=None, parent=None):
        super().__init__(parent)
        self.item_manager = ItemManager()
        self.user_id = SessionManager.get_current_user_id()
        self.item_categories_list, self.units_of_measure_list, self.accounts_for_linking_list, self.vendors_list = [], [], [], []
        self.init_ui()
        self._load_lookup_data_for_dialogs()
        self._apply_permissions_to_ui()
        if SessionManager.has_permission(self.PERMISSION_VIEW):
            self.load_items_table()

    def init_ui(self):
        top_level_layout = QVBoxLayout(self); top_level_layout.setContentsMargins(0, 0, 0, 0)
        scroll_area = QScrollArea(); scroll_area.setWidgetResizable(True); scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        top_level_layout.addWidget(scroll_area)
        main_container_widget = QWidget(); scroll_area.setWidget(main_container_widget)
        main_layout = QVBoxLayout(main_container_widget); main_layout.setContentsMargins(10, 10, 10, 10)
        main_groupbox = QGroupBox("وحدة تعريف الأصناف"); main_layout.addWidget(main_groupbox)
        main_groupbox_layout = QVBoxLayout(main_groupbox)
        top_actions_layout = QHBoxLayout()
        self.add_item_button = QPushButton("إضافة"); self.add_item_button.setIcon(QIcon.fromTheme("list-add")); self.add_item_button.clicked.connect(self.open_add_item_dialog)
        top_actions_layout.addWidget(self.add_item_button)
        self.edit_item_button = QPushButton("تعديل"); self.edit_item_button.setIcon(QIcon.fromTheme("document-edit")); self.edit_item_button.clicked.connect(self.open_edit_item_dialog); self.edit_item_button.setEnabled(False)
        top_actions_layout.addWidget(self.edit_item_button)
        self.activate_deactivate_button = QPushButton("تعطيل/تفعيل"); self.activate_deactivate_button.clicked.connect(self.activate_deactivate_selected_item); self.activate_deactivate_button.setEnabled(False)
        top_actions_layout.addWidget(self.activate_deactivate_button)
        self.delete_button = QPushButton("حذف"); self.delete_button.setIcon(QIcon.fromTheme("edit-delete")); self.delete_button.clicked.connect(self.delete_selected_item); self.delete_button.setEnabled(False)
        top_actions_layout.addWidget(self.delete_button)
        top_actions_layout.addStretch(1)
        top_actions_layout.addWidget(QLabel("بحث:"))
        self.search_input = QLineEdit(); self.search_input.setPlaceholderText("بحث بكود/اسم الصنف..."); self.search_input.textChanged.connect(self.filter_items_table)
        top_actions_layout.addWidget(self.search_input, 1)
        main_groupbox_layout.addLayout(top_actions_layout)
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(10)
        self.items_table.setHorizontalHeaderLabels(["ID", "كود الصنف", "الاسم (عربي)", "الاسم (إنجليزي)", "الفئة", "الوحدة", "النوع", "سعر البيع", "سعر الشراء", "نشط؟"])
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.items_table.setColumnHidden(0, True)
        self.items_table.setAlternatingRowColors(True)
        self.items_table.doubleClicked.connect(self.handle_table_double_click)
        self.items_table.itemSelectionChanged.connect(self._update_action_buttons_state)
        main_groupbox_layout.addWidget(self.items_table)
        
    def handle_table_double_click(self):
        """عند الضغط المزدوج، افتح للتعديل إذا كان مسموحاً، وإلا افتح للعرض."""
        if SessionManager.has_permission(self.PERMISSION_EDIT) or SessionManager.has_permission(self.PERMISSION_MANAGE):
            self.open_edit_item_dialog()
        elif SessionManager.has_permission(self.PERMISSION_VIEW):
            self.open_item_details_dialog()

    def _load_lookup_data_for_dialogs(self):
        try:
            self.item_categories_list = [dict(row) for row in (self.item_manager.get_item_categories() or [])]
            self.units_of_measure_list = [dict(row) for row in (self.item_manager.get_units_of_measure() or [])]
            self.accounts_for_linking_list = [dict(row) for row in (self.item_manager.get_chart_of_accounts_for_linking() or [])]
            self.vendors_list = [dict(row) for row in (self.item_manager.get_active_vendors_for_selection() or [])]
        except Exception as e:
            QMessageBox.critical(self, "خطأ تحميل البيانات", f"فشل تحميل البيانات المساعدة: {e}")

    def open_add_item_dialog(self):
        if not (SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء أصناف جديدة."); return
        dialog = ItemDialog(self, categories=self.item_categories_list, units=self.units_of_measure_list, accounts=self.accounts_for_linking_list, vendors=self.vendors_list)
        if dialog.exec(): self._save_item(dialog.get_item_data())

    def open_edit_item_dialog(self):
        if not (SessionManager.has_permission(self.PERMISSION_EDIT) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل الأصناف."); return
        selected_rows = self.items_table.selectedItems();
        if not selected_rows: return
        item_id = self.items_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        try:
            item_details = self.item_manager.get_item_details(item_id)
            if not item_details:
                 QMessageBox.critical(self, "خطأ", "لم يتم العثور على تفاصيل الصنف."); return
            dialog = ItemDialog(self, item_data=item_details, categories=self.item_categories_list, units=self.units_of_measure_list, accounts=self.accounts_for_linking_list, vendors=self.vendors_list)
            if dialog.exec(): self._save_item(dialog.get_item_data(), is_update=True)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء تحضير التعديل: {e}")
            
    def open_item_details_dialog(self):
        selected_rows = self.items_table.selectedItems();
        if not selected_rows: return
        item_id = self.items_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        try:
            item_details_row = self.item_manager.get_item_details(item_id)
            if not item_details_row:
                QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل الصنف بالمعرّف {item_id}.")
                return
            item_details = dict(item_details_row)
            def find_display_text(items_list, lookup_id, id_key='id', name_key='name'):
                if lookup_id is None: return "غير محدد"
                for item in items_list:
                    if item.get(id_key) == lookup_id:
                        if name_key == 'full_name_company': return item.get(name_key, f"ID: {lookup_id}")
                        if name_key == 'account_name': return f"{item.get('account_code', '')} - {item.get(name_key, '')}"
                        return item.get(name_key, f"ID: {lookup_id}")
                return f"غير معروف (ID: {lookup_id})"
            item_details['category_name'] = find_display_text(self.item_categories_list, item_details.get('item_category_id'))
            item_details['unit_name'] = find_display_text(self.units_of_measure_list, item_details.get('base_unit_of_measure_id'))
            item_details['preferred_vendor_name'] = find_display_text(self.vendors_list, item_details.get('preferred_vendor_id'), name_key='full_name_company')
            item_details['revenue_account_display'] = find_display_text(self.accounts_for_linking_list, item_details.get('revenue_account_id'), name_key='account_name')
            item_details['cogs_account_display'] = find_display_text(self.accounts_for_linking_list, item_details.get('cogs_account_id'), name_key='account_name')
            item_details['inventory_account_display'] = find_display_text(self.accounts_for_linking_list, item_details.get('inventory_account_id'), name_key='account_name')
            dialog = ItemDetailsDialog(item_details=item_details, parent=self)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء عرض تفاصيل الصنف: {e}")

    def _save_item(self, item_data, is_update=False):
        required_fields = ['item_code', 'name_ar', 'item_category_id', 'base_unit_of_measure_id', 'revenue_account_id']
        if any(not item_data.get(f) for f in required_fields):
            QMessageBox.warning(self, "بيانات ناقصة", f"الحقول الأساسية (*) إلزامية: {', '.join(required_fields)}")
            return
        if item_data.get('item_type') == "Stockable" and not all([item_data.get('cogs_account_id'), item_data.get('valuation_method')]):
            QMessageBox.warning(self, "بيانات ناقصة", "للأصناف المخزنية، يجب تحديد طريقة التقييم وحساب تكلفة المبيعات.")
            return
        try:
            if is_update:
                success, message = self.item_manager.update_item(item_data['id'], item_data)
            else:
                success, item_id = self.item_manager.add_item(item_data)
                message = f"تمت إضافة الصنف برقم {item_id} بنجاح." if success else item_id
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.load_items_table()
                self.item_saved_or_updated.emit()
            else:
                QMessageBox.critical(self, "فشل", message)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء الحفظ: {e}")

    def _apply_permissions_to_ui(self):
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)
        self.setEnabled(can_view)
        if not can_view:
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض هذه الواجهة.")
        
        # التحكم بزر الإضافة بناءً على الصلاحيات الجديدة
        can_create = SessionManager.has_permission(self.PERMISSION_CREATE) or SessionManager.has_permission(self.PERMISSION_MANAGE)
        self.add_item_button.setEnabled(can_create)

    def _update_action_buttons_state(self):
        is_item_selected = bool(self.items_table.selectedItems())
        
        # التحقق من الصلاحيات
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_edit = SessionManager.has_permission(self.PERMISSION_EDIT)
        can_delete = SessionManager.has_permission(self.PERMISSION_DELETE)
        can_toggle = SessionManager.has_permission(self.PERMISSION_TOGGLE)

        # تفعيل الأزرار بناءً على الصلاحيات ووجود تحديد
        self.edit_item_button.setEnabled((can_edit or can_manage) and is_item_selected)
        self.activate_deactivate_button.setEnabled((can_toggle or can_manage) and is_item_selected)
        
        is_selected_item_active = False
        if is_item_selected:
            active_text = self.items_table.item(self.items_table.currentRow(), 9).text()
            is_selected_item_active = (active_text == 'نعم')
            self.activate_deactivate_button.setText("تعطيل" if is_selected_item_active else "تفعيل")
        
        # لا يمكن الحذف إلا إذا كان الصنف غير نشط
        self.delete_button.setEnabled((can_delete or can_manage) and is_item_selected and not is_selected_item_active)

    def load_items_table(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW): self.items_table.setRowCount(0); return
        self.items_table.setSortingEnabled(False)
        self.items_table.setRowCount(0)
        try:
            items_summary_rows = self.item_manager.get_all_items_summary() or []
            items_summary = [dict(row) for row in items_summary_rows]
            for item in items_summary:
                row_idx = self.items_table.rowCount()
                self.items_table.insertRow(row_idx)
                id_item = QTableWidgetItem(str(item.get('id'))); id_item.setData(Qt.ItemDataRole.UserRole, item.get('id'))
                self.items_table.setItem(row_idx, 0, id_item)
                self.items_table.setItem(row_idx, 1, QTableWidgetItem(item.get('item_code', "")))
                self.items_table.setItem(row_idx, 2, QTableWidgetItem(item.get('name_ar', "")))
                self.items_table.setItem(row_idx, 3, QTableWidgetItem(item.get('name_en', "")))
                self.items_table.setItem(row_idx, 4, QTableWidgetItem(item.get('category_name', "")))
                self.items_table.setItem(row_idx, 5, QTableWidgetItem(item.get('unit_name', "")))
                self.items_table.setItem(row_idx, 6, QTableWidgetItem(item.get('item_type', "")))
                sale_price_item = QTableWidgetItem(f"{item.get('default_sale_price', 0.0):.0f}"); sale_price_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.items_table.setItem(row_idx, 7, sale_price_item)
                purchase_price_item = QTableWidgetItem(f"{item.get('default_purchase_price', 0.0):.0f}"); purchase_price_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.items_table.setItem(row_idx, 8, purchase_price_item)
                is_active_item = QTableWidgetItem("نعم" if item.get('is_active') else "لا"); is_active_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.items_table.setItem(row_idx, 9, is_active_item)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة الأصناف: {e}")
        finally:
            self.items_table.setSortingEnabled(True)

    def filter_items_table(self, text):
        # ... الكود الخاص بهذا التابع يبقى كما هو ...
        search_text = text.strip().lower()
        for row in range(self.items_table.rowCount()):
            match = not search_text or any(item and search_text in item.text().lower() for col_idx in [1, 2, 3, 4, 6] if (item := self.items_table.item(row, col_idx)))
            self.items_table.setRowHidden(row, not match)

    def activate_deactivate_selected_item(self):
        if not (SessionManager.has_permission(self.PERMISSION_TOGGLE) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتغيير حالة الأصناف."); return
        if not self.items_table.selectedItems(): return
        row = self.items_table.currentRow()
        item_id = self.items_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        item_name = self.items_table.item(row, 2).text()
        new_status = not (self.items_table.item(row, 9).text() == 'نعم')
        action_text = "تفعيل" if new_status else "تعطيل"
        if QMessageBox.question(self, f"تأكيد {action_text}", f"هل تريد {action_text} الصنف '{item_name}'؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            try:
                success, message = self.item_manager.activate_deactivate_item(item_id, new_status, self.user_id)
                QMessageBox.information(self, "نجاح", message) if success else QMessageBox.critical(self, "فشل", message)
                if success: self.load_items_table()
            except Exception as e: QMessageBox.critical(self, "خطأ", f"حدث خطأ: {e}")

    def delete_selected_item(self):
        if not (SessionManager.has_permission(self.PERMISSION_DELETE) or SessionManager.has_permission(self.PERMISSION_MANAGE)):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحذف الأصناف."); return
        if not self.items_table.selectedItems(): return
        row = self.items_table.currentRow()
        item_id = self.items_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        item_name = self.items_table.item(row, 2).text()
        if self.items_table.item(row, 9).text() == 'نعم':
            QMessageBox.warning(self, "لا يمكن الحذف", f"الصنف '{item_name}' نشط. يرجى تعطيله أولاً."); return
        if QMessageBox.question(self, "تأكيد الحذف", f"هل أنت متأكد من حذف الصنف '{item_name}'؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            try:
                success, message = self.item_manager.delete_item(item_id, self.user_id)
                QMessageBox.information(self, "نجاح", message) if success else QMessageBox.critical(self, "فشل الحذف", message)
                if success: self.load_items_table()
            except Exception as e: QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء الحذف: {e}")
