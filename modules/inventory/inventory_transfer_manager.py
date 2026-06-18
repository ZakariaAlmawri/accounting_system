# المسار: ui/inventory/inventory_transfer_manager.py

import sys
from functools import partial
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QAbstractItemView, QGroupBox, QDialog, QComboBox, QDoubleSpinBox, QDateEdit, QTextEdit,QTabWidget
)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QIcon

from core.inventory_manager import InventoryManager
from modules.inventory.item_manager import ItemManager as CoreItemManager
from core.session_manager import SessionManager
from modules.inventory.inventory_adjustment_manager import ItemSelectionDialog

class InventoryTransferManagerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.inventory_manager = InventoryManager()
        self.item_manager = CoreItemManager()
        self.current_open_transfer_id = None
        self.all_warehouses_data = []

        self.init_ui()
        self._load_initial_data()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        self.setWindowTitle("إدارة تحويلات المخزون")
        
        self.tabs = QTabWidget()
        
        self.transfers_tab = QWidget()
        self.init_transfers_tab()
        self.tabs.addTab(self.transfers_tab, "قائمة التحويلات")
        
        self.new_transfer_tab = QWidget()
        self.init_new_transfer_tab()
        self.tabs.addTab(self.new_transfer_tab, "إنشاء تحويل جديد")
        
        self.transfer_details_tab = QWidget()
        self.init_transfer_details_tab()
        self.tabs.addTab(self.transfer_details_tab, "تفاصيل التحويل")
        
        main_layout.addWidget(self.tabs)
        self.tabs.setTabEnabled(2, False)
        self.tabs.currentChanged.connect(self._on_tab_changed)

    def init_transfers_tab(self):
        layout = QVBoxLayout(self.transfers_tab)
        
        filter_group = QGroupBox("البحث والتصفية")
        filter_layout = QHBoxLayout(filter_group)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث برقم التحويل أو الوصف...")
        self.search_input.textChanged.connect(self.filter_transfers)
        filter_layout.addWidget(QLabel("بحث:"))
        filter_layout.addWidget(self.search_input)
        self.from_warehouse_filter = QComboBox()
        self.from_warehouse_filter.currentIndexChanged.connect(self.filter_transfers)
        filter_layout.addWidget(QLabel("من مخزن:"))
        filter_layout.addWidget(self.from_warehouse_filter)

        self.to_warehouse_filter = QComboBox()
        self.to_warehouse_filter.currentIndexChanged.connect(self.filter_transfers)
        filter_layout.addWidget(QLabel("إلى مخزن:"))
        filter_layout.addWidget(self.to_warehouse_filter)
        filter_layout.addStretch()
        
        self.status_filter = QComboBox()
        self.status_filter.addItem("جميع الحالات", None)
        self.status_filter.addItem("قيد التنفيذ", "in_transit")
        self.status_filter.addItem("مكتمل", "completed")
        self.status_filter.addItem("ملغي", "cancelled")
        self.status_filter.currentIndexChanged.connect(self.filter_transfers)
        filter_layout.addWidget(QLabel("الحالة:"))
        filter_layout.addWidget(self.status_filter)
        
        layout.addWidget(filter_group)
        
        self.transfers_table = QTableWidget()
        self.transfers_table.setColumnCount(8)
        self.transfers_table.setHorizontalHeaderLabels(["ID", "رقم التحويل", "التاريخ", "من مخزن", "إلى مخزن", "الحالة", "الوصف", "المستخدم"])
        self.transfers_table.setColumnHidden(0, True)
        self.transfers_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.transfers_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.transfers_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.transfers_table.doubleClicked.connect(self.open_transfer_from_doubleclick)
        layout.addWidget(self.transfers_table)
        
        buttons_layout = QHBoxLayout()
        self.new_transfer_button = QPushButton("إنشاء تحويل جديد")
        self.new_transfer_button.clicked.connect(lambda: self.tabs.setCurrentIndex(1))
        self.view_transfer_button = QPushButton("عرض التفاصيل")
        self.view_transfer_button.clicked.connect(self.open_selected_transfer)
        buttons_layout.addWidget(self.new_transfer_button)
        buttons_layout.addWidget(self.view_transfer_button)
        layout.addLayout(buttons_layout)

    def init_new_transfer_tab(self):
        layout = QVBoxLayout(self.new_transfer_tab)
        info_group = QGroupBox("معلومات التحويل")
        info_layout = QFormLayout(info_group)
        
        self.transfer_date = QDateEdit(QDate.currentDate())
        self.transfer_date.setCalendarPopup(True)
        self.transfer_date.setDisplayFormat("yyyy-MM-dd")
        info_layout.addRow("تاريخ التحويل*:", self.transfer_date)
        
        self.from_warehouse_combo = QComboBox()
        self.from_warehouse_combo.currentIndexChanged.connect(self.on_from_warehouse_changed)
        info_layout.addRow("من مخزن*:", self.from_warehouse_combo)
        
        self.to_warehouse_combo = QComboBox()
        info_layout.addRow("إلى مخزن*:", self.to_warehouse_combo)
        
        self.transfer_description = QTextEdit()
        self.transfer_description.setPlaceholderText("وصف عملية التحويل")
        self.transfer_description.setMaximumHeight(80)
        info_layout.addRow("الوصف:", self.transfer_description)
        layout.addWidget(info_group)
        
        items_group = QGroupBox("الأصناف المحولة")
        items_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(6)
        self.items_table.setHorizontalHeaderLabels(["كود الصنف", "اسم الصنف", "الكمية المتاحة", "الوحدة*", "كمية التحويل*", "ملاحظات"])
        self.items_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        items_layout.addWidget(self.items_table)
        
        items_buttons_layout = QHBoxLayout()
        items_buttons_layout.addStretch()
        self.add_item_button = QPushButton("إضافة صنف")
        self.add_item_button.clicked.connect(self.add_item)
        items_buttons_layout.addWidget(self.add_item_button)
        self.remove_item_button = QPushButton("حذف الصنف المحدد")
        self.remove_item_button.clicked.connect(self.remove_item)
        items_buttons_layout.addWidget(self.remove_item_button)
        items_layout.addLayout(items_buttons_layout)
        layout.addWidget(items_group)
        
        action_buttons_layout = QHBoxLayout()
        action_buttons_layout.addStretch()
        self.create_button = QPushButton("إنشاء التحويل")
        self.create_button.clicked.connect(self.create_transfer)
        action_buttons_layout.addWidget(self.create_button)
        layout.addLayout(action_buttons_layout)

    def init_transfer_details_tab(self):
        layout = QVBoxLayout(self.transfer_details_tab)
        info_group = QGroupBox("معلومات التحويل")
        info_layout = QFormLayout(info_group)

        self.detail_transfer_number = QLabel("")
        info_layout.addRow("رقم التحويل:", self.detail_transfer_number)
        self.detail_transfer_date = QLabel("")
        info_layout.addRow("تاريخ التحويل:", self.detail_transfer_date)
        self.detail_from_warehouse = QLabel("")
        info_layout.addRow("من مخزن:", self.detail_from_warehouse)
        self.detail_to_warehouse = QLabel("")
        info_layout.addRow("إلى مخزن:", self.detail_to_warehouse)
        self.detail_status = QLabel("")
        info_layout.addRow("الحالة:", self.detail_status)
        self.detail_description = QLabel(""); self.detail_description.setWordWrap(True)
        info_layout.addRow("الوصف:", self.detail_description)
        self.detail_user = QLabel("")
        info_layout.addRow("المستخدم:", self.detail_user)
        self.detail_receive_date = QLabel("")
        info_layout.addRow("تاريخ الاستلام:", self.detail_receive_date)
        layout.addWidget(info_group)
        
        self.transfer_items_table = QTableWidget()
        self.transfer_items_table.setColumnCount(5)
        self.transfer_items_table.setHorizontalHeaderLabels(["كود الصنف", "اسم الصنف", "الكمية المحولة", "الوحدة", "ملاحظات"])
        self.transfer_items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.transfer_items_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.transfer_items_table)
        
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        self.receive_button = QPushButton("تأكيد استلام التحويل")
        self.receive_button.clicked.connect(self.receive_transfer)
        buttons_layout.addWidget(self.receive_button)
        self.cancel_transfer_button = QPushButton("إلغاء التحويل")
        self.cancel_transfer_button.clicked.connect(self.cancel_transfer)
        buttons_layout.addWidget(self.cancel_transfer_button)
        layout.addLayout(buttons_layout)

    def _load_initial_data(self):
        try:
            self.all_warehouses_data = self.item_manager.get_active_warehouses()
            
            for combo in [self.from_warehouse_filter, self.to_warehouse_filter, self.from_warehouse_combo]:
                combo.clear()
                combo.addItem("الكل", None) if combo in [self.from_warehouse_filter, self.to_warehouse_filter] else combo.addItem("--اختر--", None)
                if self.all_warehouses_data:
                    for wh in self.all_warehouses_data:
                        combo.addItem(wh['name'], wh['id'])
            
            self.on_from_warehouse_changed()
            self.load_transfers()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل البيانات الأولية: {e}")

    def on_from_warehouse_changed(self):
        current_from_id = self.from_warehouse_combo.currentData()
        self.to_warehouse_combo.clear()
        if self.all_warehouses_data:
            for wh in self.all_warehouses_data:
                if wh['id'] != current_from_id:
                    self.to_warehouse_combo.addItem(wh['name'], wh['id'])
        self.items_table.setRowCount(0) # مسح الجدول عند تغيير المخزن المصدر

    def load_transfers(self):
        self.transfers_table.setRowCount(0)
        self.transfers_table.setSortingEnabled(False)
        try:
            transfers = self.inventory_manager.get_all_transfers()
            if transfers:
                for row_idx, tr_row in enumerate(transfers):
                    tr = dict(tr_row)
                    self.transfers_table.insertRow(row_idx)
                    
                    # --- هذا هو التصحيح ---
                    # 1. إنشاء عنصر للعمود المخفي (0) وتخزين الـ ID فيه
                    id_item = QTableWidgetItem() 
                    id_item.setData(Qt.ItemDataRole.UserRole, tr["id"])
                    self.transfers_table.setItem(row_idx, 0, id_item)
                    
                    # 2. وضع البيانات المرئية في الأعمدة الصحيحة بدءًا من العمود 1
                    self.transfers_table.setItem(row_idx, 1, QTableWidgetItem(tr["transfer_number"]))
                    self.transfers_table.setItem(row_idx, 2, QTableWidgetItem(tr["transfer_date"]))
                    self.transfers_table.setItem(row_idx, 3, QTableWidgetItem(tr["from_warehouse"]))
                    self.transfers_table.setItem(row_idx, 4, QTableWidgetItem(tr["to_warehouse"]))
                    self.transfers_table.setItem(row_idx, 5, QTableWidgetItem(tr["status"]))
                    self.transfers_table.setItem(row_idx, 6, QTableWidgetItem(tr["description"]))
                    self.transfers_table.setItem(row_idx, 7, QTableWidgetItem(tr.get("user_name", "N/A")))

        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل التحويلات: {e}")
        finally:
            self.transfers_table.setSortingEnabled(True)
            
    def filter_transfers(self):
        search_text = self.search_input.text().strip().lower()
        status_text = self.status_filter.currentData()
        from_wh_text = self.from_warehouse_filter.currentText()
        to_wh_text = self.to_warehouse_filter.currentText()

        for row in range(self.transfers_table.rowCount()):
            number = self.transfers_table.item(row, 1).text().lower()
            table_from_wh = self.transfers_table.item(row, 3).text()
            table_to_wh = self.transfers_table.item(row, 4).text()
            status = self.transfers_table.item(row, 5).text()
            description = self.transfers_table.item(row, 6).text().lower()

            text_match = search_text == "" or search_text in number or search_text in description
            status_match = status_text is None or status == status_text
            from_wh_match = (from_wh_text == "الكل" or from_wh_text == table_from_wh)
            to_wh_match = (to_wh_text == "الكل" or to_wh_text == table_to_wh)

            self.transfers_table.setRowHidden(row, not (text_match and status_match and from_wh_match and to_wh_match))

    def add_item(self):
        from_wh_id = self.from_warehouse_combo.currentData()
        if from_wh_id is None:
            QMessageBox.warning(self, "تنبيه", "الرجاء اختيار مخزن المصدر أولاً.")
            return

        dialog = ItemSelectionDialog(self.item_manager, self)
        if dialog.exec():
            selected_item = dialog.get_selected_item()
            if selected_item:
                for row in range(self.items_table.rowCount()):
                    if self.items_table.item(row, 0).data(Qt.ItemDataRole.UserRole) == selected_item['id']:
                        QMessageBox.warning(self, "تنبيه", "الصنف موجود بالفعل في التحويل.")
                        return

                row_idx = self.items_table.rowCount()
                self.items_table.insertRow(row_idx)
                
                code_item = QTableWidgetItem(selected_item['item_code'])
                code_item.setData(Qt.ItemDataRole.UserRole, selected_item['id'])
                code_item.setFlags(code_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.items_table.setItem(row_idx, 0, code_item)

                name_item = QTableWidgetItem(selected_item['name_ar'])
                name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.items_table.setItem(row_idx, 1, name_item)
                
                qty_item = QTableWidgetItem("0.00")
                qty_item.setFlags(qty_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.items_table.setItem(row_idx, 2, qty_item)

                uom_combo = QComboBox()
                units = self.item_manager.get_units_for_item(selected_item['id'])
                base_unit_id = self.item_manager.get_item_details(selected_item['id']).get('base_unit_of_measure_id')
                default_index = 0
                if units:
                    for i, unit in enumerate(units):
                        uom_combo.addItem(unit['name'], unit)
                        if unit['id'] == base_unit_id:
                            default_index = i
                uom_combo.setCurrentIndex(default_index)
                uom_combo.currentIndexChanged.connect(partial(self._update_row_available_stock, row_idx))
                self.items_table.setCellWidget(row_idx, 3, uom_combo)
                
                transfer_qty_spinbox = QDoubleSpinBox()
                transfer_qty_spinbox.setRange(0.01, 9999999.99)
                self.items_table.setCellWidget(row_idx, 4, transfer_qty_spinbox)
                
                self.items_table.setItem(row_idx, 5, QTableWidgetItem(""))
                
                self._update_row_available_stock(row_idx)

    def _update_row_available_stock(self, row):
        item_id = self.items_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        warehouse_id = self.from_warehouse_combo.currentData()
        uom_combo = self.items_table.cellWidget(row, 3)
        unit_data = uom_combo.currentData()

        if not (item_id and warehouse_id and unit_data): return

        stock_base = self.inventory_manager.get_item_current_stock(item_id, warehouse_id)
        factor = unit_data.get('conversion_factor', 1.0)
        stock_selected_unit = stock_base / factor if factor != 0 else 0.0
        
        self.items_table.item(row, 2).setText(f"{stock_selected_unit:.2f}")

    def remove_item(self):
        current_row = self.items_table.currentRow()
        if current_row >= 0:
            self.items_table.removeRow(current_row)

    def create_transfer(self):
        from_wh = self.from_warehouse_combo.currentData()
        to_wh = self.to_warehouse_combo.currentData()
        if from_wh is None or to_wh is None:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد مخزن المصدر والوجهة.")
            return

        items_list = []
        for row in range(self.items_table.rowCount()):
            try:
                available_qty = float(self.items_table.item(row, 2).text())
                transfer_qty_spinbox = self.items_table.cellWidget(row, 4)
                transfer_qty = transfer_qty_spinbox.value()
                
                if transfer_qty <= 0: raise ValueError("الكمية يجب أن تكون أكبر من صفر.")
                if transfer_qty > available_qty: raise ValueError("الكمية المحولة أكبر من المتاحة.")
                
                uom_combo = self.items_table.cellWidget(row, 3)
                unit_data = uom_combo.currentData()

                items_list.append({
                    'item_id': self.items_table.item(row, 0).data(Qt.ItemDataRole.UserRole),
                    'quantity_in_selected_unit': transfer_qty,
                    'unit_of_measure_id': unit_data['id'],
                    'notes': self.items_table.item(row, 5).text()
                })
            except (ValueError, AttributeError) as e:
                QMessageBox.warning(self, "خطأ في البيانات", f"خطأ في بيانات الصنف بالصف {row + 1}: {e}")
                return
        
        if not items_list:
            QMessageBox.warning(self, "تنبيه", "يرجى إضافة صنف واحد على الأقل للتحويل.")
            return

        data = { 'date': self.transfer_date.date().toString("yyyy-MM-dd"), 'from_warehouse_id': from_wh, 'to_warehouse_id': to_wh, 'description': self.transfer_description.toPlainText().strip(), 'items': items_list }
        user_id = SessionManager.get_current_user_id()
        try:
            tr_id, message = self.inventory_manager.create_transfer(data, user_id)
            if tr_id:
                QMessageBox.information(self, "نجاح", message)
                self.load_transfers()
                self._clear_new_transfer_tab()
                self.tabs.setCurrentIndex(0)
            else:
                QMessageBox.critical(self, "فشل", f"فشل إنشاء التحويل: {message}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع: {e}")
    
    def _clear_new_transfer_tab(self):
        self.transfer_date.setDate(QDate.currentDate())
        self.from_warehouse_combo.setCurrentIndex(0)
        self.transfer_description.clear()
        self.items_table.setRowCount(0)

    def _on_tab_changed(self, index):
        if index == 0:
            self.load_transfers()
        if index != 2: 
            self.tabs.setTabEnabled(2, False)

    def open_selected_transfer(self):
        selected_rows = self.transfers_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار تحويل لعرضه.")
            return
        transfer_id = self.transfers_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        self.open_transfer(transfer_id)

    def open_transfer_from_doubleclick(self, model_index):
        if model_index.isValid():
            transfer_id = self.transfers_table.item(model_index.row(), 0).data(Qt.ItemDataRole.UserRole)
            self.open_transfer(transfer_id)

    def open_transfer(self, transfer_id):
        self.current_open_transfer_id = transfer_id
        try:
            header, items = self.inventory_manager.get_transfer_details(transfer_id)
            if header:
                self.detail_transfer_number.setText(header["transfer_number"])
                self.detail_transfer_date.setText(header["transfer_date"])
                self.detail_from_warehouse.setText(header["from_warehouse_name"])
                self.detail_to_warehouse.setText(header["to_warehouse_name"])
                self.detail_status.setText(header["status"])
                self.detail_description.setText(header["description"])
                self.detail_user.setText(header.get("user_name", "N/A"))
                self.detail_receive_date.setText(header.get("received_at") or "-")
                
                self.transfer_items_table.setRowCount(0)
                for row_idx, item in enumerate(items):
                    self.transfer_items_table.insertRow(row_idx)
                    self.transfer_items_table.setItem(row_idx, 0, QTableWidgetItem(item['item_code']))
                    self.transfer_items_table.setItem(row_idx, 1, QTableWidgetItem(item['name_ar']))
                    self.transfer_items_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['quantity_in_selected_unit']:.2f}"))
                    self.transfer_items_table.setItem(row_idx, 3, QTableWidgetItem(item.get('unit_name', '')))
                    self.transfer_items_table.setItem(row_idx, 4, QTableWidgetItem(item.get('notes', '')))
                
                self.receive_button.setEnabled(header["status"] == 'in_transit')
                self.cancel_transfer_button.setEnabled(header["status"] == 'in_transit')

                self.tabs.setTabEnabled(2, True)
                self.tabs.setCurrentIndex(2)
            else:
                QMessageBox.warning(self, "خطأ", f"لم يتم العثور على التحويل بالمعرف: {transfer_id}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في جلب تفاصيل التحويل: {e}")

    def receive_transfer(self):
        if self.current_open_transfer_id is None: return
        reply = QMessageBox.question(self, "تأكيد الاستلام", "هل أنت متأكد من استلام هذا التحويل؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            user_id = SessionManager.get_current_user_id()
            success, message = self.inventory_manager.update_transfer_status(self.current_open_transfer_id, 'completed', user_id)
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.load_transfers()
                self.open_transfer(self.current_open_transfer_id)
            else:
                QMessageBox.critical(self, "فشل", message)

    def cancel_transfer(self):
        if self.current_open_transfer_id is None: return
        reply = QMessageBox.question(self, "تأكيد الإلغاء", "هل أنت متأكد من إلغاء هذا التحويل؟\n(سيتم عكس كل الحركات المخزنية)", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            user_id = SessionManager.get_current_user_id()
            success, message = self.inventory_manager.update_transfer_status(self.current_open_transfer_id, 'cancelled', user_id)
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.load_transfers()
                self.open_transfer(self.current_open_transfer_id)
            else:
                QMessageBox.critical(self, "فشل", message)