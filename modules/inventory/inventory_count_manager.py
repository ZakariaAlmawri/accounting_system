# المسار المقترح: ui/inventory/inventory_count_manager.py

import sys
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QAbstractItemView, QGroupBox, QDialog, QComboBox, QSpinBox, QCheckBox,
    QTabWidget, QRadioButton, QButtonGroup, QScrollArea, QDateEdit, QTextEdit,QDoubleSpinBox,QDialogButtonBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QDate
from PyQt6.QtGui import QIcon, QColor

# --- تعديل: استيراد المدراء الفعليين من المسارات الصحيحة ---
from core.inventory_manager import InventoryManager
from modules.inventory.item_manager import ItemManager as CoreItemManager
from modules.inventory.item_category_manager import ItemCategoryManager
from core.session_manager import SessionManager

# أضف هذا الكلاس الجديد في ملف inventory_count_manager.py

class EditCountQuantitiesDialog(QDialog):
    """نافذة منبثقة مخصصة لإدخال الكميات المجردة مع اختيار الوحدات."""
    save_signal = pyqtSignal(list)

    def __init__(self, items_list, item_manager, parent=None):
        super().__init__(parent)
        self.item_manager = item_manager
        self.items_list = items_list
        self.setWindowTitle("إدخال الكميات الفعلية")
        self.setMinimumSize(800, 500)
        self.setModal(True)

        layout = QVBoxLayout(self)
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["كود الصنف", "اسم الصنف", "كمية النظام (أساسي)", "الوحدة المعدودة", "الكمية الفعلية"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)
        
        self.populate_table()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept_and_save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def populate_table(self):
        for row_data in self.items_list:
            row = self.table.rowCount()
            self.table.insertRow(row)

            # أعمدة معلوماتية (غير قابلة للتعديل)
            self.table.setItem(row, 0, QTableWidgetItem(row_data['item_code']))
            self.table.setItem(row, 1, QTableWidgetItem(row_data['name_ar']))
            self.table.setItem(row, 2, QTableWidgetItem(f"{row_data.get('system_quantity', 0.0):.2f}"))

            # قائمة منسدلة للوحدات
            uom_combo = QComboBox()
            units = self.item_manager.get_units_for_item(row_data['item_id'])
            if units:
                for unit in units:
                    uom_combo.addItem(unit['name'], unit) # نخزن بيانات الوحدة كاملة
            self.table.setCellWidget(row, 3, uom_combo)
            
            # حقل لإدخال الكمية
            quantity_spinbox = QDoubleSpinBox()
            quantity_spinbox.setRange(0.0, 9999999.99)
            quantity_spinbox.setDecimals(2)
            # تعيين القيمة الافتراضية للكمية المجردة
            quantity_spinbox.setValue(row_data.get('counted_quantity_in_selected_unit') or 0.0)
            self.table.setCellWidget(row, 4, quantity_spinbox)


    def accept_and_save(self):
        collected_data = []
        for row in range(self.table.rowCount()):
            uom_combo = self.table.cellWidget(row, 3)
            quantity_spinbox = self.table.cellWidget(row, 4)
            unit_data = uom_combo.currentData()
            
            if not unit_data:
                QMessageBox.warning(self, "خطأ", f"يرجى تحديد وحدة للصنف في السطر {row + 1}")
                return # منع الإرسال إذا كانت البيانات غير صالحة

            collected_data.append({
                'item_id': self.items_list[row]['item_id'],
                'unit_of_measure_id': unit_data['id'],
                'counted_quantity_in_selected_unit': quantity_spinbox.value(),
                'notes': '' # إضافة حقل الملاحظات الفارغ
            })
        
        # إرسال البيانات فقط، بدون إغلاق النافذة
        self.save_signal.emit(collected_data)
        

class InventoryCountManagerWidget(QWidget):
    """
    واجهة إدارة عمليات الجرد
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        # --- تعديل: استخدام المدراء الفعليين ---
        self.inventory_manager = InventoryManager()
        self.item_manager = CoreItemManager()
        self.category_manager = ItemCategoryManager()
        self.current_open_count_id = None
        self.all_warehouses_data = []
        self.all_categories_data = []
        
        self.init_ui()
        self._load_initial_data()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        self.setWindowTitle("إدارة عمليات الجرد")
        
        self.tabs = QTabWidget()
        
        self.inventory_count_tab = QWidget()
        self.init_inventory_count_tab()
        self.tabs.addTab(self.inventory_count_tab, "عمليات الجرد")
        
        self.new_count_tab = QWidget()
        self.init_new_count_tab()
        self.tabs.addTab(self.new_count_tab, "إنشاء عملية جرد جديدة")
        
        self.count_details_tab = QWidget()
        self.init_count_details_tab()
        self.tabs.addTab(self.count_details_tab, "تفاصيل عملية الجرد")
        
        main_layout.addWidget(self.tabs)
        self.tabs.setTabEnabled(2, False) # تعطيل تبويب التفاصيل مبدئياً
        self.tabs.currentChanged.connect(self._on_tab_changed)

    def init_inventory_count_tab(self):
        layout = QVBoxLayout(self.inventory_count_tab)
        
        filter_group = QGroupBox("البحث والتصفية")
        filter_layout = QHBoxLayout(filter_group)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث برقم العملية أو الوصف")
        self.search_input.textChanged.connect(self.filter_inventory_counts)
        filter_layout.addWidget(QLabel("بحث:"))
        filter_layout.addWidget(self.search_input)
        filter_layout.addStretch()
        
        self.status_filter = QComboBox()
        self.status_filter.addItem("جميع الحالات", None)
        self.status_filter.addItem("قيد التنفيذ", "in_progress")
        self.status_filter.addItem("مكتملة", "completed")
        self.status_filter.addItem("تمت التسوية", "adjusted")
        self.status_filter.currentIndexChanged.connect(self.filter_inventory_counts)
        filter_layout.addWidget(QLabel("الحالة:"))
        filter_layout.addWidget(self.status_filter)
        layout.addWidget(filter_group)
        
        self.inventory_counts_table = QTableWidget()
        self.inventory_counts_table.setColumnCount(6)
        self.inventory_counts_table.setHorizontalHeaderLabels(["رقم العملية", "التاريخ", "المخزن", "الحالة", "الوصف", "المستخدم"])
        self.inventory_counts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.inventory_counts_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.inventory_counts_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.inventory_counts_table.doubleClicked.connect(self.open_count_from_doubleclick)
        layout.addWidget(self.inventory_counts_table)
        
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        self.new_count_button = QPushButton("إنشاء جرد جديد")
        self.new_count_button.clicked.connect(self.switch_to_new_count_tab)
        self.view_count_button = QPushButton("عرض التفاصيل")
        self.view_count_button.clicked.connect(self.open_selected_count)
        self.delete_count_button = QPushButton("حذف الجرد")
        self.delete_count_button.clicked.connect(self.delete_inventory_count)
        buttons_layout.addWidget(self.new_count_button)
        buttons_layout.addWidget(self.view_count_button)
        buttons_layout.addWidget(self.delete_count_button)
        layout.addLayout(buttons_layout)

    def _on_tab_changed(self, index):
        """
        يتم استدعاؤها عند تغيير التبويب النشط.
        تقوم بإعادة تحميل البيانات في التبويب الأول عند العودة إليه.
        """
        if index == 0:  # التبويب الأول هو "عمليات الجرد"
            self.load_inventory_counts()

    def switch_to_new_count_tab(self):
        """
        ينتقل إلى تبويب "إنشاء عملية جرد جديدة".
        """
        # تبويب إنشاء الجرد الجديد هو الثاني، أي في الفهرس 1
        self.tabs.setCurrentIndex(1)

    def init_new_count_tab(self):
        layout = QVBoxLayout(self.new_count_tab)
        info_group = QGroupBox("معلومات عملية الجرد")
        info_layout = QFormLayout(info_group)
        
        self.count_date = QDateEdit(QDate.currentDate())
        self.count_date.setCalendarPopup(True)
        self.count_date.setDisplayFormat("yyyy-MM-dd")
        info_layout.addRow("تاريخ العملية:", self.count_date)
        
        self.warehouse_combo = QComboBox()
        info_layout.addRow("المخزن*:", self.warehouse_combo)
        
        self.count_description = QTextEdit()
        self.count_description.setPlaceholderText("وصف عملية الجرد (مثال: جرد شهري، جرد مواد غذائية)")
        self.count_description.setMaximumHeight(80)
        info_layout.addRow("الوصف:", self.count_description)
        layout.addWidget(info_group)
        
        options_group = QGroupBox("خيارات الجرد")
        options_layout = QVBoxLayout(options_group)
        self.count_type_group = QButtonGroup(self)
        self.full_count_radio = QRadioButton("جرد كامل للمخزن")
        self.full_count_radio.setChecked(True)
        self.category_count_radio = QRadioButton("جرد حسب الفئة")
        self.count_type_group.addButton(self.full_count_radio)
        self.count_type_group.addButton(self.category_count_radio)
        options_layout.addWidget(self.full_count_radio)
        options_layout.addWidget(self.category_count_radio)
        self.category_group = QGroupBox("اختيار الفئة")
        category_layout = QFormLayout(self.category_group)
        self.category_combo = QComboBox()
        category_layout.addRow("الفئة:", self.category_combo)
        self.category_group.setEnabled(False)
        options_layout.addWidget(self.category_group)
        self.category_count_radio.toggled.connect(self.category_group.setEnabled)
        self.zero_quantity_checkbox = QCheckBox("تضمين الأصناف ذات الرصيد الصفري")
        options_layout.addWidget(self.zero_quantity_checkbox)
        layout.addWidget(options_group)

        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        self.create_button = QPushButton("إنشاء وبدء عملية الجرد")
        self.create_button.clicked.connect(self.create_inventory_count)
        buttons_layout.addWidget(self.create_button)
        layout.addLayout(buttons_layout)
        layout.addStretch()

    def init_count_details_tab(self):
        layout = QVBoxLayout(self.count_details_tab)
        info_group = QGroupBox("معلومات عملية الجرد")
        info_layout = QFormLayout(info_group)
        
        self.detail_count_number = QLabel("-")
        info_layout.addRow("رقم العملية:", self.detail_count_number)
        self.detail_count_date = QLabel("-")
        info_layout.addRow("تاريخ العملية:", self.detail_count_date)
        self.detail_warehouse = QLabel("-")
        info_layout.addRow("المخزن:", self.detail_warehouse)
        self.detail_status = QLabel("-")
        info_layout.addRow("الحالة:", self.detail_status)
        self.detail_description = QLabel("-")
        self.detail_description.setWordWrap(True)
        info_layout.addRow("الوصف:", self.detail_description)
        self.detail_user = QLabel("-")
        info_layout.addRow("المستخدم:", self.detail_user)
        layout.addWidget(info_group)
        
        self.count_items_table = QTableWidget()
        self.count_items_table.setColumnCount(6)
        self.count_items_table.setHorizontalHeaderLabels(["ID", "كود الصنف", "اسم الصنف", "كمية النظام", "الكمية الفعلية", "الفرق"])
        self.count_items_table.setColumnHidden(0, True)
        self.count_items_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.count_items_table)
        
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        self.edit_count_button = QPushButton("إدخال/تعديل الكميات")
        self.edit_count_button.clicked.connect(self.edit_inventory_count)
       # self.complete_count_button = QPushButton("إكمال وحفظ الجرد")
       # self.complete_count_button.clicked.connect(self.complete_inventory_count)
        self.adjust_count_button = QPushButton("تسوية الفروقات")
        self.adjust_count_button.clicked.connect(self.adjust_inventory_count)
        buttons_layout.addWidget(self.edit_count_button)
       # buttons_layout.addWidget(self.complete_count_button)
        buttons_layout.addWidget(self.adjust_count_button)
        layout.addLayout(buttons_layout)

    def _load_initial_data(self):
        try:
            self.all_warehouses_data = self.item_manager.get_active_warehouses()
            self.all_categories_data = self.category_manager.get_all_item_categories_for_selection()
            self.warehouse_combo.clear()
            self.warehouse_combo.addItem("-- اختر المخزن --", None)
            for wh in self.all_warehouses_data:
                self.warehouse_combo.addItem(wh['name'], wh['id'])
            
            self.category_combo.clear()
            self.category_combo.addItem("-- اختر الفئة --", None)
            for cat in self.all_categories_data:
                self.category_combo.addItem(cat['name'], cat['id'])

            self.load_inventory_counts()

        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل البيانات الأولية: {e}")

    def load_inventory_counts(self):
        self.inventory_counts_table.setRowCount(0)
        self.inventory_counts_table.setSortingEnabled(False)
        try:
            counts = self.inventory_manager.get_all_stock_counts()
            if counts:
                for row_idx, count_row in enumerate(counts):
                    count = dict(count_row)
                    self.inventory_counts_table.insertRow(row_idx)
                    id_item = QTableWidgetItem(str(count["id"]))
                    id_item.setData(Qt.ItemDataRole.UserRole, count["id"])
                    self.inventory_counts_table.setItem(row_idx, 0, id_item)
                    self.inventory_counts_table.setItem(row_idx, 1, QTableWidgetItem(count["count_date"]))
                    self.inventory_counts_table.setItem(row_idx, 2, QTableWidgetItem(count["warehouse_name"]))
                    self.inventory_counts_table.setItem(row_idx, 3, QTableWidgetItem(count["status"]))
                    self.inventory_counts_table.setItem(row_idx, 4, QTableWidgetItem(count["notes"]))
                    self.inventory_counts_table.setItem(row_idx, 5, QTableWidgetItem(count.get("user_name", "N/A")))
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل عمليات الجرد: {e}")
        finally:
            self.inventory_counts_table.setSortingEnabled(True)

    def filter_inventory_counts(self):
        search_text = self.search_input.text().strip().lower()
        status_text = self.status_filter.currentData()
        for row in range(self.inventory_counts_table.rowCount()):
            number = self.inventory_counts_table.item(row, 0).text().lower()
            description = self.inventory_counts_table.item(row, 4).text().lower()
            status = self.inventory_counts_table.item(row, 3).text()
            text_match = search_text == "" or search_text in number or search_text in description
            status_match = status_text is None or status == status_text
            self.inventory_counts_table.setRowHidden(row, not (text_match and status_match))

    def create_inventory_count(self):
        warehouse_id = self.warehouse_combo.currentData()
        if not warehouse_id:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار مخزن لإجراء الجرد عليه.")
            return

        data = {
            'date': self.count_date.date().toString("yyyy-MM-dd"),
            'warehouse_id': warehouse_id,
            'description': self.count_description.toPlainText().strip(),
            'zero_quantity': self.zero_quantity_checkbox.isChecked(),
            'count_type': 'full',
            'category_id': None,
            'item_ids': None
        }

        if self.category_count_radio.isChecked():
            category_id = self.category_combo.currentData()
            if not category_id:
                QMessageBox.warning(self, "تنبيه", "يرجى اختيار فئة للجرد.")
                return
            data['count_type'] = 'category'
            data['category_id'] = category_id
        
        user_id = SessionManager.get_current_user_id()
        try:
            count_id, message = self.inventory_manager.create_stock_count(data, user_id)
            if count_id:
                QMessageBox.information(self, "نجاح", message)
                self.load_inventory_counts()
                self.open_inventory_count(count_id)
            else:
                QMessageBox.critical(self, "فشل", f"فشل إنشاء الجرد: {message}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع: {e}")

    def open_inventory_count(self, count_id):
        self.current_open_count_id = count_id
        try:
            header, items = self.inventory_manager.get_stock_count_details(count_id)
            if header:
                self.detail_count_number.setText(str(header["id"]))
                self.detail_count_date.setText(header["count_date"])
                self.detail_warehouse.setText(header["warehouse_name"])
                self.detail_status.setText(header["status"])
                self.detail_description.setText(header["notes"])
                self.detail_user.setText(header.get("user_name", "N/A"))
                
                self.count_items_table.setRowCount(0)
                if items:
                       if items:
                        for row_idx, item in enumerate(items):
                            self.count_items_table.insertRow(row_idx)

                            # --- بداية التعديل ---
                            # جلب القيم مع التأكد من أنها ليست None، واستخدام 0.0 كقيمة افتراضية
                            system_qty = item.get('system_quantity') if item.get('system_quantity') is not None else 0.0
                            counted_qty = item.get('counted_quantity') if item.get('counted_quantity') is not None else 0.0
                            
                            # إذا كانت قيمة الفرق غير موجودة، قم بحسابها
                            diff_from_db = item.get('difference_quantity')
                            diff = diff_from_db if diff_from_db is not None else (counted_qty - system_qty)

                            item_id_cell = QTableWidgetItem(str(item['item_id']))
                            item_id_cell.setData(Qt.ItemDataRole.UserRole, item['item_id'])
                            self.count_items_table.setItem(row_idx, 0, item_id_cell)
                            self.count_items_table.setItem(row_idx, 1, QTableWidgetItem(item['item_code']))
                            self.count_items_table.setItem(row_idx, 2, QTableWidgetItem(item['name_ar']))
                            
                            # استخدام المتغيرات الآمنة الجديدة للتنسيق
                            self.count_items_table.setItem(row_idx, 3, QTableWidgetItem(f"{system_qty:.2f}"))
                            self.count_items_table.setItem(row_idx, 4, QTableWidgetItem(f"{counted_qty:.2f}"))
                            
                            diff_item = QTableWidgetItem(f"{diff:.2f}")
                            if diff > 0: diff_item.setForeground(QColor("green"))
                            elif diff < 0: diff_item.setForeground(QColor("red"))
                            self.count_items_table.setItem(row_idx, 5, diff_item)

                is_in_progress = header['status'] == 'in_progress'
                is_completed = header['status'] == 'completed'
                # self.edit_inventory_count(False) # تعطيل التحرير مبدئياً
                self.edit_count_button.setEnabled(is_in_progress)
               # self.complete_count_button.setEnabled(is_in_progress)
                self.adjust_count_button.setEnabled(is_completed)
                
                self.tabs.setTabEnabled(2, True)
                self.tabs.setCurrentIndex(2)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في جلب تفاصيل الجرد: {e}")

    def open_selected_count(self):
        selected_rows = self.inventory_counts_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار عملية جرد لعرضها.")
            return
        count_id = self.inventory_counts_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        self.open_inventory_count(count_id)

    def open_count_from_doubleclick(self, model_index):
        if model_index.isValid():
            count_id = self.inventory_counts_table.item(model_index.row(), 0).data(Qt.ItemDataRole.UserRole)
            self.open_inventory_count(count_id)
            



    def edit_inventory_count(self, checked=False):
        """
        [مُصحح] يفتح نافذة إدخال الكميات ويربطها بشكل صحيح للتحكم في إغلاقها.
        """
        if self.current_open_count_id is None: 
            return

        _, items = self.inventory_manager.get_stock_count_details(self.current_open_count_id)
        if not items:
            QMessageBox.information(self, "معلومة", "لا توجد أصناف في عملية الجرد هذه.")
            return

        dialog = EditCountQuantitiesDialog(items, self.item_manager, self)
        
        # تعديل طريقة الربط لتمرير النافذة نفسها إلى دالة الحفظ
        dialog.save_signal.connect(lambda data: self.save_counted_quantities_from_dialog(data, dialog))
        
        dialog.exec()
        

    def save_counted_quantities_from_dialog(self, items_data, dialog):
        """
        [مُصحح] تستقبل البيانات والنافذة، وتقوم بإغلاق النافذة عند النجاح.
        """
        reply = QMessageBox.question(self, "تأكيد الإكمال", "هل أنت متأكد من حفظ وإكمال الجرد؟ لن تتمكن من تعديل الكميات بعد ذلك.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            user_id = SessionManager.get_current_user_id()
            success, message = self.inventory_manager.update_counted_quantities(self.current_open_count_id, items_data, user_id)
            if success:
                QMessageBox.information(self, "نجاح", message)
                dialog.accept() # <<< هذا هو السطر الذي يغلق النافذة بنجاح
                self.load_inventory_counts()
                self.open_inventory_count(self.current_open_count_id)
            else:
                QMessageBox.critical(self, "فشل", message)
                

    def complete_inventory_count(self):
        if self.current_open_count_id is None: return
        items_data = []
        for row in range(self.count_items_table.rowCount()):
            try:
                item_id = self.count_items_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
                counted_qty_text = self.count_items_table.item(row, 4).text()
                counted_qty = float(counted_qty_text)
                if counted_qty < 0: raise ValueError("لا يمكن أن تكون الكمية سالبة.")
                items_data.append({'item_id': item_id, 'counted_quantity': counted_qty, 'notes': ''})
            except (ValueError, AttributeError):
                QMessageBox.warning(self, "خطأ إدخال", f"قيمة غير صالحة في الكمية الفعلية بالصف {row + 1}. يرجى إدخال أرقام فقط.")
                return

        reply = QMessageBox.question(self, "تأكيد الإكمال", "هل أنت متأكد من حفظ وإكمال الجرد؟ لن تتمكن من تعديل الكميات بعد ذلك.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            user_id = SessionManager.get_current_user_id()
            success, message = self.inventory_manager.update_counted_quantities(self.current_open_count_id, items_data, user_id)
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.load_inventory_counts()
                self.open_inventory_count(self.current_open_count_id)
            else:
                QMessageBox.critical(self, "فشل", message)
            
    def adjust_inventory_count(self):
        if self.current_open_count_id is None: return
        reply = QMessageBox.question(self, "تأكيد التسوية", "هل أنت متأكد من رغبتك في تسوية الفروقات؟ سيتم إنشاء مستند تسوية تلقائي بهذه الفروقات.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            user_id = SessionManager.get_current_user_id()
            success, message = self.inventory_manager.process_stock_count_variances(self.current_open_count_id, user_id)
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.load_inventory_counts()
                self.open_inventory_count(self.current_open_count_id)
            else:
                QMessageBox.critical(self, "فشل التسوية", message)


    def delete_inventory_count(self):
        selected_rows = self.inventory_counts_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار عملية جرد لحذفها.")
            return
        
        count_id = self.inventory_counts_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        
        reply = QMessageBox.question(self, "تأكيد الحذف", f"هل أنت متأكد من حذف عملية الجرد رقم {count_id}؟\nلا يمكن التراجع عن هذا الإجراء.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            user_id = SessionManager.get_current_user_id()
            success, message = self.inventory_manager.delete_stock_count(count_id, user_id)
            
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.load_inventory_counts()
            else:
                QMessageBox.critical(self, "فشل", message)
    # (بقية الدوال مثل الطباعة تبقى للتوضيح)
    def print_inventory_count_detail(self):
        """
        طباعة تفاصيل عملية الجرد
        """
        # في تطبيق حقيقي، يمكن طباعة تفاصيل عملية الجرد
        # هنا نعرض رسالة فقط للتوضيح
        QMessageBox.information(self, "طباعة تفاصيل عملية الجرد", f"جاري طباعة تفاصيل عملية الجرد رقم {self.detail_count_number.text()}")


