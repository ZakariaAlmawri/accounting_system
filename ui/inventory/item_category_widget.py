# المسار الصحيح: ui/inventory/item_category_widget.py

import sys
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QGroupBox,
    QAbstractItemView, QTextEdit, QComboBox, QHeaderView, QApplication,
    QDialog, QDialogButtonBox, QToolBar
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QIcon, QAction

from modules.inventory.item_category_manager import ItemCategoryManager
from core.session_manager import SessionManager

class CategoryDialog(QDialog):
    """
    [مُعدَّل] نافذة منبثقة لإضافة أو تعديل فئة صنف مع تحديد الحسابات الافتراضية.
    """
    def __init__(self, manager, category_id=None, parent_categories=None, parent_widget=None):
        super().__init__(parent_widget)
        self.manager = manager
        self.category_id = category_id
        self.parent_categories_data = parent_categories if parent_categories else []
        self.user_id = SessionManager.get_current_user_id()
        self.is_new = (self.category_id is None)
        self.accounts_list = []
        
        self.setWindowTitle("إضافة فئة صنف جديدة" if self.is_new else "تعديل فئة الصنف")
        self.setMinimumWidth(500)
        
        self._load_accounts_for_combos()
        self.init_ui()
        
        if not self.is_new:
            self._load_category_data()
            
    def _load_accounts_for_combos(self):
        try:
            self.accounts_list = self.manager.get_chart_of_accounts_for_linking()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل قائمة الحسابات: {e}")
            self.accounts_list = []

    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # --- بيانات الفئة الأساسية ---
        form_group = QGroupBox("بيانات فئة الصنف")
        form_layout = QFormLayout(form_group)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.name_input = QLineEdit()
        form_layout.addRow("اسم الفئة*:", self.name_input)

        self.parent_category_combo = QComboBox()
        self.populate_parent_categories()
        form_layout.addRow("الفئة الأب:", self.parent_category_combo)

        self.description_input = QTextEdit()
        self.description_input.setFixedHeight(80)
        form_layout.addRow("الوصف:", self.description_input)
        layout.addWidget(form_group)
        
     
        # --- أزرار الحفظ والإلغاء ---
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ")
        self.button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        self.button_box.accepted.connect(self.accept_data)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

    
    def populate_parent_categories(self):
        self.parent_category_combo.clear()
        self.parent_category_combo.addItem("اختر فئة أب (اختياري)...", None)
        for cat_row in self.parent_categories_data:
            cat = dict(cat_row)
            cat_id = cat['id']
            cat_name = cat['name']
            if self.category_id is not None and cat_id == self.category_id:
                continue
            self.parent_category_combo.addItem(cat_name, cat_id)

    def _load_category_data(self):
        if not self.category_id: return
        try:
            category_details = self.manager.get_item_category_details(self.category_id)
            if category_details:
                self.name_input.setText(category_details.get('name', ''))
                self.description_input.setPlainText(category_details.get('description', ''))
                
                # تحميل الفئة الأب
                parent_id = category_details.get('parent_category_id')
                parent_idx = self.parent_category_combo.findData(parent_id) if parent_id is not None else 0
                self.parent_category_combo.setCurrentIndex(parent_idx if parent_idx != -1 else 0)
                
                # [جديد] تحميل الحسابات الافتراضية
              
            else:
                QMessageBox.warning(self, "خطأ", f"لم يتم العثور على تفاصيل الفئة بالمعرّف {self.category_id}.")
                self.reject()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل بيانات الفئة للتعديل: {e}")
            self.reject()

    def accept_data(self):
        name = self.name_input.text().strip()
        parent_category_id = self.parent_category_combo.currentData()
        description = self.description_input.toPlainText().strip()
        
        
        if not name:
            QMessageBox.warning(self, "بيانات ناقصة", "اسم فئة الصنف مطلوب.")
            return

        try:
            if self.is_new:
                category_id, message = self.manager.add_item_category(
                    name, description, parent_category_id
                   
                )
                if category_id:
                    QMessageBox.information(self, "نجاح", message)
                    self.accept()
                else:
                    QMessageBox.critical(self, "فشل الحفظ", message)
            else:
                success, message = self.manager.update_item_category(
                    self.category_id, name, description, parent_category_id
                    
                )
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.accept()
                else:
                    QMessageBox.critical(self, "فشل التحديث", message)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حفظ فئة الصنف: {e}")


# --- الواجهة الرئيسية (تبقى كما هي في الغالب) ---
class ItemCategoryWidget(QWidget):
    # ... (كل الكود في هذا الكلاس يبقى كما هو) ...
    category_changed = pyqtSignal()

    PERMISSION_VIEW = "settings.itemcategories.view"
    PERMISSION_MANAGE = "settings.itemcategories.manage"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.manager = ItemCategoryManager()
        self.user_id = SessionManager.get_current_user_id()
        self.init_ui()
        self._apply_permissions()
        if SessionManager.has_permission(self.PERMISSION_VIEW):
            self.load_categories_data()

    def init_ui(self):
        self.setWindowTitle("إدارة فئات الأصناف")
        self.setMinimumSize(800, 600)
        main_layout = QVBoxLayout(self)
        self.toolbar = QToolBar("إجراءات الفئات")
        main_layout.addWidget(self.toolbar)

        self.add_action = QAction(QIcon.fromTheme("list-add"), "إضافة فئة جديدة", self)
        self.add_action.triggered.connect(self._open_add_category_dialog)
        self.toolbar.addAction(self.add_action)

        self.edit_action = QAction(QIcon.fromTheme("document-edit"), "تعديل الفئة المحددة", self)
        self.edit_action.triggered.connect(self._open_edit_category_dialog)
        self.toolbar.addAction(self.edit_action)

        self.delete_action = QAction(QIcon.fromTheme("edit-delete"), "حذف الفئة المحددة", self)
        self.delete_action.triggered.connect(self.delete_selected_category)
        self.toolbar.addAction(self.delete_action)
        
        self.toolbar.addSeparator()

        self.refresh_action = QAction(QIcon.fromTheme("view-refresh"), "تحديث القائمة", self)
        self.refresh_action.triggered.connect(self.load_categories_data)
        self.toolbar.addAction(self.refresh_action)

        self.categories_table = QTableWidget()
        self.categories_table.setColumnCount(4)
        self.categories_table.setHorizontalHeaderLabels(["ID", "اسم الفئة", "الفئة الأب", "الوصف"])
        self.categories_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.categories_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.categories_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.categories_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.categories_table.setColumnHidden(0, True)
        self.categories_table.itemSelectionChanged.connect(self._update_action_buttons_state)
        self.categories_table.doubleClicked.connect(self._handle_table_double_click)
        main_layout.addWidget(self.categories_table, 1)
        self._update_action_buttons_state()

    def _apply_permissions(self):
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        self.add_action.setEnabled(can_manage)
        self.edit_action.setVisible(can_manage)
        self.delete_action.setVisible(can_manage)
        if not SessionManager.has_permission(self.PERMISSION_VIEW):
            self.categories_table.setEnabled(False)
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض فئات الأصناف.")

    def _update_action_buttons_state(self):
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        has_selection = bool(self.categories_table.selectedItems())
        self.edit_action.setEnabled(can_manage and has_selection)
        self.delete_action.setEnabled(can_manage and has_selection)

    def load_categories_data(self):
        self.categories_table.setSortingEnabled(False)
        self.categories_table.setRowCount(0)
        try:
            categories_rows = self.manager.get_all_item_categories_with_parent_name()
            if categories_rows:
                for row_idx, cat_row in enumerate(categories_rows):
                    category = dict(cat_row)
                    self.categories_table.insertRow(row_idx)
                    id_item = QTableWidgetItem(str(category["id"]))
                    id_item.setData(Qt.ItemDataRole.UserRole, category["id"])
                    self.categories_table.setItem(row_idx, 0, id_item)
                    self.categories_table.setItem(row_idx, 1, QTableWidgetItem(category["name"]))
                    self.categories_table.setItem(row_idx, 2, QTableWidgetItem(category.get("parent_name") or "لا يوجد"))
                    self.categories_table.setItem(row_idx, 3, QTableWidgetItem(category.get("description", "")))
        except Exception as e:
            QMessageBox.critical(self, "خطأ في التحميل", f"فشل تحميل بيانات الفئات: {e}")
        finally:
            self.categories_table.setSortingEnabled(True)
            self._update_action_buttons_state()

    def _get_parent_categories_for_dialog(self):
        try:
            return self.manager.get_all_item_categories_for_selection()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في جلب قائمة الفئات: {e}")
            return []

    def _open_add_category_dialog(self):
        parent_cats = self._get_parent_categories_for_dialog()
        dialog = CategoryDialog(manager=self.manager, parent_categories=parent_cats, parent_widget=self)
        if dialog.exec():
            self.load_categories_data()
            self.category_changed.emit()

    def _handle_table_double_click(self, model_index):
        if model_index.isValid():
            self._open_edit_category_dialog()

    def _open_edit_category_dialog(self):
        selected_rows = self.categories_table.selectedItems()
        if not selected_rows: return
        category_id = self.categories_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        parent_cats = self._get_parent_categories_for_dialog()
        dialog = CategoryDialog(manager=self.manager, category_id=category_id, parent_categories=parent_cats, parent_widget=self)
        if dialog.exec():
            self.load_categories_data()
            self.category_changed.emit()

    def delete_selected_category(self):
        selected_rows = self.categories_table.selectedItems()
        if not selected_rows:
            QMessageBox.warning(self, "لم يتم اختيار فئة", "الرجاء اختيار فئة من القائمة لحذفها.")
            return
        category_id = self.categories_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        category_name = self.categories_table.item(selected_rows[0].row(), 1).text()
        reply = QMessageBox.question(self, "تأكيد الحذف", f"هل أنت متأكد من حذف الفئة '{category_name}'؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                success, message = self.manager.delete_item_category(category_id)
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_categories_data()
                    self.category_changed.emit()
                else:
                    QMessageBox.critical(self, "فشل في الحذف", message)
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء حذف فئة الصنف: {e}")


                


