from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QTableWidget,
    QTableWidgetItem, QPushButton, QDialogButtonBox, QHeaderView,
    QAbstractItemView
)
from PyQt6.QtCore import Qt
from modules.purchases.purchase_manager import PurchaseManager # Unified PurchaseManager

class ItemSelectionDialog(QDialog):
    def __init__(self, purchase_manager: PurchaseManager, parent=None, multi_select=False):
        super().__init__(parent)
        self.purchase_manager = purchase_manager
        self.selected_items_data = [] # Store full data of selected items
        self.multi_select = multi_select

        self.setWindowTitle("اختيار الأصناف")
        self.setMinimumSize(700, 500)
        self.setModal(True)

        self._init_ui()
        self._load_items()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)

        # Search bar
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بالكود أو اسم الصنف...")
        self.search_input.textChanged.connect(self._filter_items)
        search_layout.addWidget(self.search_input)
        main_layout.addLayout(search_layout)

        # Items table
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(5) # Code, Name, UoM, Purchase Price, Type
        self.items_table.setHorizontalHeaderLabels(["كود الصنف", "اسم الصنف", "الوحدة", "سعر الشراء الافتراضي", "نوع الصنف"])
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        if self.multi_select:
            self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        else:
            self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.items_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive) # Code
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents) # UoM
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # Price
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # Type
        self.items_table.doubleClicked.connect(self.accept_selection) # Accept on double click for single selection
        main_layout.addWidget(self.items_table)

        # Dialog buttons
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("اختيار")
        self.button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        self.button_box.accepted.connect(self.accept_selection)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)

    def _load_items(self):
        self.items_table.setRowCount(0)
        try:
            # Using get_active_items_for_po as it fetches comprehensive details
            items_data = self.purchase_manager.get_active_items_for_po()
            if items_data:
                for item in items_data:
                    row = self.items_table.rowCount()
                    self.items_table.insertRow(row)
                    
                    # Store full item data in the first item for retrieval
                    id_item = QTableWidgetItem(item['item_code'])
                    id_item.setData(Qt.ItemDataRole.UserRole, dict(item)) # Store full dict
                    
                    self.items_table.setItem(row, 0, id_item)
                    self.items_table.setItem(row, 1, QTableWidgetItem(item['name_ar']))
                    self.items_table.setItem(row, 2, QTableWidgetItem(item['unit_name']))
                    self.items_table.setItem(row, 3, QTableWidgetItem(f"{item.get('default_purchase_price', 0.0):.2f}"))
                    self.items_table.setItem(row, 4, QTableWidgetItem(item.get('item_type', '')))
        except Exception as e:
            print(f"Error loading items for selection: {e}")
            # Optionally show a message to the user

    def _filter_items(self):
        search_text = self.search_input.text().strip().lower()
        for row in range(self.items_table.rowCount()):
            item_code = self.items_table.item(row, 0).text().lower()
            item_name = self.items_table.item(row, 1).text().lower()
            if search_text in item_code or search_text in item_name:
                self.items_table.setRowHidden(row, False)
            else:
                self.items_table.setRowHidden(row, True)

    def accept_selection(self):
        selected_rows = self.items_table.selectionModel().selectedRows()
        if not selected_rows:
            # QMessageBox.warning(self, "لم يتم الاختيار", "الرجاء اختيار صنف واحد على الأقل.")
            # Allow accepting with no selection if a double click initiated it on a valid row.
            # If button click, and no rows, then show warning.
            # For simplicity, if double clicked it means a row was selected.
            current_row = self.items_table.currentRow()
            if current_row >=0 and not self.multi_select: # Handle single item selection via double click
                 item_widget = self.items_table.item(current_row, 0)
                 if item_widget:
                    self.selected_items_data = [item_widget.data(Qt.ItemDataRole.UserRole)]
                    self.accept()
                    return
            # QMessageBox.warning(self, "لم يتم الاختيار", "الرجاء اختيار صنف واحد على الأقل.")
            # return # Do not accept if no selection and OK button was pressed explicitly

        for index in selected_rows:
            item_widget = self.items_table.item(index.row(), 0)
            if item_widget:
                full_item_data = item_widget.data(Qt.ItemDataRole.UserRole)
                if full_item_data:
                    self.selected_items_data.append(full_item_data)
        
        if self.selected_items_data:
            self.accept()
        # else: if button was clicked, show warning above.

    def get_selected_items(self):
        return self.selected_items_data

if __name__ == '__main__': # For testing the dialog
    from PyQt6.QtWidgets import QApplication
    import sys
    # Create a mock PurchaseManager for testing
    class MockPurchaseManager:
        def get_active_items_for_po(self):
            return [
                {'id': 1, 'item_code': 'ITM001', 'name_ar': 'صنف تجريبي 1', 'unit_name': 'حبة', 'default_purchase_price': 10.0, 'item_type': 'Stockable', 'base_unit_of_measure_id': 1, 'inventory_account_id': 100, 'expense_account_id': 200},
                {'id': 2, 'item_code': 'ITM002', 'name_ar': 'صنف تجريبي 2', 'unit_name': 'علبة', 'default_purchase_price': 50.0, 'item_type': 'Stockable', 'base_unit_of_measure_id': 2, 'inventory_account_id': 101, 'expense_account_id': 201},
                {'id': 3, 'item_code': 'SRV001', 'name_ar': 'خدمة استشارية', 'unit_name': 'ساعة', 'default_purchase_price': 150.0, 'item_type': 'Service', 'base_unit_of_measure_id': 3, 'inventory_account_id': None, 'expense_account_id': 202},
            ]
    
    app = QApplication(sys.argv)
    manager = MockPurchaseManager()
    dialog = ItemSelectionDialog(manager, multi_select=True)
    if dialog.exec():
        selected = dialog.get_selected_items()
        print("Selected Items:", selected)
    sys.exit(app.exec())