# accounting_system/ui/common/warehouse_widget.py
import sys
import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox, QGroupBox, QFormLayout,
    QHeaderView, QAbstractItemView, QCheckBox, QTextEdit, QApplication,
    QDialog, QDialogButtonBox, QToolBar
)
from PyQt6.QtCore import Qt, QModelIndex, QSize
from PyQt6.QtGui import QIcon, QAction

from modules.common.warehouse_manager import WarehouseManager
from core.session_manager import SessionManager

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller. """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class WarehouseDialog(QDialog):
    # ... (كود النافذة المنبثقة كما هو دون تغيير)
    def __init__(self, parent=None, warehouse_data=None, view_only=False):
        super().__init__(parent)

        self.setWindowTitle("تفاصيل المخزن" if view_only else ("تعديل مخزن" if warehouse_data else "إضافة مخزن جديد"))
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)

        self.form_layout = QFormLayout()
        self.form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.form_layout.setFormAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        self.form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.form_layout.setHorizontalSpacing(15)
        self.form_layout.setVerticalSpacing(10)

        self.name_input = QLineEdit()
        self.name_input.setMaxLength(100)
        self.name_input.setObjectName("dialogWarehouseNameInput")

        self.location_input = QTextEdit()
        self.location_input.setFixedHeight(60)
        self.location_input.setObjectName("dialogWarehouseLocationInput")

        self.is_active_checkbox = QCheckBox("نشط؟")
        self.is_active_checkbox.setObjectName("dialogWarehouseIsActiveCheckbox")
        self.is_active_checkbox.setChecked(True)

        self.form_layout.addRow("اسم المخزن*:", self.name_input)
        self.form_layout.addRow("الموقع:", self.location_input)
        self.form_layout.addRow("", self.is_active_checkbox)

        layout.addLayout(self.form_layout)

        button_box_flags = QDialogButtonBox.StandardButton.Cancel
        if not view_only:
            button_box_flags |= QDialogButtonBox.StandardButton.Save
        else:
            button_box_flags = QDialogButtonBox.StandardButton.Close

        self.button_box = QDialogButtonBox(button_box_flags)
        if not view_only:
            self.button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ")
        self.button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        if view_only:
            self.button_box.button(QDialogButtonBox.StandardButton.Close).setText("إغلاق")

        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

        layout.addWidget(self.button_box)

        if warehouse_data:
            self.name_input.setText(warehouse_data['name'])
            self.location_input.setPlainText(warehouse_data['location'])
            self.is_active_checkbox.setChecked(bool(warehouse_data['is_active']))

        if view_only:
            self.name_input.setReadOnly(True)
            self.location_input.setReadOnly(True)
            self.is_active_checkbox.setEnabled(False)
            if self.button_box.button(QDialogButtonBox.StandardButton.Save):
                self.button_box.button(QDialogButtonBox.StandardButton.Save).setVisible(False)

    def get_data(self):
        if self.name_input.isReadOnly():
            return None
        return {
            "name": self.name_input.text().strip(),
            "location": self.location_input.toPlainText().strip(),
            "is_active": self.is_active_checkbox.isChecked()
        }

class WarehouseWidget(QWidget):
    PERMISSION_VIEW = "settings.warehouses.view"
    PERMISSION_MANAGE = "settings.warehouses.manage"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("إدارة المخازن")
        self.user_id = SessionManager.get_current_user_id()
        self.warehouse_manager = WarehouseManager()

        if self.user_id is None and not QApplication.instance().property("testing", False):
             QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
             self.setEnabled(False)

        self.current_warehouse_id = None
        self.init_ui()
        if self.isEnabled():
            self._apply_permissions()
            self.load_warehouses_data()
        
        self.setMinimumSize(800, 600)

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)

        # --- شريط الأدوات ---
        self.toolbar = QToolBar("إجراءات المخازن")
        self.toolbar.setIconSize(QSize(24, 24))
        main_layout.addWidget(self.toolbar)

        self.add_action = QAction(QIcon.fromTheme("list-add", QIcon(resource_path("assets/icons/add.png"))), "إضافة مخزن جديد", self)
        self.add_action.triggered.connect(self.open_add_warehouse_dialog)
        self.toolbar.addAction(self.add_action)

        self.edit_action = QAction(QIcon.fromTheme("document-edit", QIcon(resource_path("assets/icons/edit.png"))), "تعديل المخزن المحدد", self)
        self.edit_action.triggered.connect(self.open_edit_warehouse_dialog)
        self.edit_action.setEnabled(False)
        self.toolbar.addAction(self.edit_action)

        self.delete_action = QAction(QIcon.fromTheme("edit-delete", QIcon(resource_path("assets/icons/delete.png"))), "حذف المخزن المحدد", self)
        self.delete_action.triggered.connect(self.delete_warehouse)
        self.delete_action.setEnabled(False)
        self.toolbar.addAction(self.delete_action)

        self.toolbar.addSeparator()

        self.refresh_action = QAction(QIcon.fromTheme("view-refresh", QIcon(resource_path("assets/icons/refresh.png"))), "تحديث القائمة", self)
        self.refresh_action.triggered.connect(self.load_warehouses_data)
        self.toolbar.addAction(self.refresh_action)

        # --- Table View ---
        self.warehouses_table = QTableWidget()
        self.warehouses_table.setObjectName("warehousesTable")
        self.warehouses_table.setColumnCount(4)
        self.warehouses_table.setHorizontalHeaderLabels(["المعرف", "اسم المخزن", "الموقع", "نشط؟"])
        self.warehouses_table.setColumnHidden(0, True)
        self.warehouses_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.warehouses_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.warehouses_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.warehouses_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.warehouses_table.setAlternatingRowColors(True)

        self.warehouses_table.doubleClicked.connect(self.handle_table_double_click)
        self.warehouses_table.itemSelectionChanged.connect(self._update_toolbar_buttons_state)

        main_layout.addWidget(self.warehouses_table, 1)

    def _apply_permissions(self):
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)

        self.add_action.setEnabled(can_manage)
        self.edit_action.setVisible(can_manage)
        self.delete_action.setVisible(can_manage)

        self.warehouses_table.setEnabled(can_view)
        self.refresh_action.setEnabled(can_view)

        if not can_view:
            self.warehouses_table.setRowCount(0)
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض المخازن.")
        
        self._update_toolbar_buttons_state()

    def _update_toolbar_buttons_state(self):
        has_selection = bool(self.warehouses_table.selectedItems())
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)

        self.edit_action.setEnabled(has_selection and can_manage)
        self.delete_action.setEnabled(has_selection and can_manage)

        if has_selection:
            try:
                self.current_warehouse_id = int(self.warehouses_table.item(self.warehouses_table.currentRow(), 0).text())
            except (ValueError, TypeError, AttributeError, IndexError):
                self.current_warehouse_id = None
                self.edit_action.setEnabled(False)
                self.delete_action.setEnabled(False)
        else:
            self.current_warehouse_id = None

    def load_warehouses_data(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW):
             self.warehouses_table.setRowCount(0)
             return

        self.warehouses_table.setRowCount(0)
        self.warehouses_table.setSortingEnabled(False)
        try:
            warehouses_data = self.warehouse_manager.get_all_warehouses()
            if warehouses_data is None:
                QMessageBox.critical(self, "خطأ في البيانات", "فشل في استرجاع قائمة المخازن.")
                return

            for row_idx, warehouse in enumerate(warehouses_data):
                self.warehouses_table.insertRow(row_idx)
                self.warehouses_table.setItem(row_idx, 0, QTableWidgetItem(str(warehouse['id'])))
                self.warehouses_table.setItem(row_idx, 1, QTableWidgetItem(warehouse['name']))
                self.warehouses_table.setItem(row_idx, 2, QTableWidgetItem(warehouse['location']))
                is_active_item = QTableWidgetItem("نعم" if warehouse['is_active'] else "لا")
                is_active_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.warehouses_table.setItem(row_idx, 3, is_active_item)
        except Exception as e:
            print(f"Error loading warehouses table: {e}")
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة المخازن: {e}")

        self.warehouses_table.setSortingEnabled(True)
        self._update_toolbar_buttons_state()

    # ... (بقية دوال المنطق كما هي دون تغيير)
    def clear_selection_and_reset_id(self):
        self.warehouses_table.clearSelection()
        self.current_warehouse_id = None
        self._update_toolbar_buttons_state()

    def open_add_warehouse_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإضافة مخازن.")
            return

        dialog = WarehouseDialog(self)
        if dialog.exec():
            data = dialog.get_data()
            if data:
                if not data["name"]:
                    QMessageBox.warning(self, "بيانات ناقصة", "اسم المخزن مطلوب.")
                    return

                warehouse_id, message = self.warehouse_manager.add_warehouse(
                    data["name"],
                    data["location"] if data["location"] else None,
                    data["is_active"]
                )
                if warehouse_id:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_warehouses_data()
                else:
                    QMessageBox.critical(self, "فشل الحفظ", message)

    def open_edit_warehouse_dialog(self):
        if not self.current_warehouse_id:
            QMessageBox.warning(self, "لم يتم التحديد", "الرجاء تحديد مخزن لتعديله.")
            return
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل المخازن.")
            return

        warehouse_details = self.warehouse_manager.get_warehouse_by_id(self.current_warehouse_id)
        if not warehouse_details:
            QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل المخزن بالمعرّف {self.current_warehouse_id}.")
            self.clear_selection_and_reset_id()
            return

        dialog = WarehouseDialog(self, warehouse_data=warehouse_details)
        if dialog.exec():
            data = dialog.get_data()
            if data:
                if not data["name"]:
                    QMessageBox.warning(self, "بيانات ناقصة", "اسم المخزن مطلوب.")
                    return

                success, message = self.warehouse_manager.update_warehouse(
                    self.current_warehouse_id,
                    data["name"],
                    data["location"] if data["location"] else None,
                    data["is_active"]
                )
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_warehouses_data()
                else:
                    QMessageBox.critical(self, "فشل التحديث", message)

    def handle_table_double_click(self, model_index: QModelIndex):
        if not model_index.isValid(): return

        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)

        if can_manage:
            self.open_edit_warehouse_dialog()
            return
        
        if can_view:
            row = model_index.row()
            try:
                warehouse_id = int(self.warehouses_table.item(row, 0).text())
                warehouse_details = self.warehouse_manager.get_warehouse_by_id(warehouse_id)
                if warehouse_details:
                    dialog = WarehouseDialog(self, warehouse_data=warehouse_details, view_only=True)
                    dialog.exec()
                else:
                    QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل المخزن بالمعرّف {warehouse_id}.")
            except Exception as e:
                QMessageBox.warning(self, "خطأ", f"لا يمكن الوصول لبيانات المخزن: {e}")

    def delete_warehouse(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحذف المخازن.")
            return

        if not self.current_warehouse_id:
            QMessageBox.warning(self, "لم يتم اختيار مخزن", "الرجاء اختيار مخزن من القائمة لحذفه.")
            return

        warehouse_id = self.current_warehouse_id
        warehouse_name = self.warehouses_table.item(self.warehouses_table.currentRow(), 1).text()

        confirm_message = f"هل أنت متأكد من رغبتك في حذف المخزن '{warehouse_name}'؟\n" \
                          "ملاحظة: لا يمكن حذف المخزن إذا كان مرتبطاً بسجلات أخرى."

        reply = QMessageBox.question(self, "تأكيد حذف المخزن", confirm_message,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)

        if reply == QMessageBox.StandardButton.Yes:
            try:
                 success, message = self.warehouse_manager.delete_warehouse(warehouse_id)
                 if success:
                     QMessageBox.information(self, "نجاح", message)
                     self.load_warehouses_data()
                 else:
                     QMessageBox.critical(self, "فشل في الحذف", message)
            except Exception as e:
                 QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حذف المخزن: {e}")
        
        self._update_toolbar_buttons_state()
