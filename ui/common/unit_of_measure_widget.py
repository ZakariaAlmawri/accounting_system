# accounting_system/ui/common/unit_of_measure_widget.py
import sys
import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox, QGroupBox, QFormLayout,
    QHeaderView, QAbstractItemView, QApplication,
    QDialog, QDialogButtonBox, QToolBar
)
from PyQt6.QtCore import Qt, QModelIndex, QSize
from PyQt6.QtGui import QIcon, QAction

from modules.common.unit_of_measure_manager import UnitOfMeasureManager
from core.session_manager import SessionManager

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller. """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class UnitOfMeasureDialog(QDialog):
    # ... (كود النافذة المنبثقة كما هو دون تغيير)
    def __init__(self, parent=None, unit_data=None, view_only=False):
        super().__init__(parent)

        self.setWindowTitle("تفاصيل وحدة القياس" if view_only else ("تعديل وحدة قياس" if unit_data else "إضافة وحدة قياس جديدة"))
        self.setMinimumWidth(350)

        layout = QVBoxLayout(self)

        self.form_layout = QFormLayout()
        self.form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.form_layout.setFormAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        self.form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.form_layout.setHorizontalSpacing(15)
        self.form_layout.setVerticalSpacing(10)

        self.name_input = QLineEdit()
        self.name_input.setMaxLength(100)
        self.name_input.setObjectName("dialogUnitNameInput")

        self.abbreviation_input = QLineEdit()
        self.abbreviation_input.setMaxLength(20)
        self.abbreviation_input.setObjectName("dialogUnitAbbreviationInput")

        self.form_layout.addRow("اسم الوحدة*:", self.name_input)
        self.form_layout.addRow("الاختصار*:", self.abbreviation_input)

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

        if unit_data:
            self.name_input.setText(unit_data['name'])
            self.abbreviation_input.setText(unit_data['abbreviation'])

        if view_only:
            self.name_input.setReadOnly(True)
            self.abbreviation_input.setReadOnly(True)
            if self.button_box.button(QDialogButtonBox.StandardButton.Save):
                self.button_box.button(QDialogButtonBox.StandardButton.Save).setVisible(False)

    def get_data(self):
        if self.name_input.isReadOnly():
            return None
        return {
            "name": self.name_input.text().strip(),
            "abbreviation": self.abbreviation_input.text().strip()
        }

class UnitOfMeasureWidget(QWidget):
    PERMISSION_VIEW = "settings.uom.view"
    PERMISSION_MANAGE = "settings.uom.manage"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("إدارة وحدات القياس")
        self.user_id = SessionManager.get_current_user_id()
        self.unit_manager = UnitOfMeasureManager()

        if self.user_id is None and not QApplication.instance().property("testing", False):
             QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
             self.setEnabled(False)

        self.current_unit_id = None
        self.init_ui()
        if self.isEnabled():
            self._apply_permissions()
            self.load_units_data()
        
        self.setMinimumSize(700, 500)

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)

        # --- شريط الأدوات ---
        self.toolbar = QToolBar("إجراءات وحدات القياس")
        self.toolbar.setIconSize(QSize(24, 24))
        main_layout.addWidget(self.toolbar)

        self.add_action = QAction(QIcon.fromTheme("list-add", QIcon(resource_path("assets/icons/add.png"))), "إضافة وحدة قياس جديدة", self)
        self.add_action.triggered.connect(self.open_add_unit_dialog)
        self.toolbar.addAction(self.add_action)

        self.edit_action = QAction(QIcon.fromTheme("document-edit", QIcon(resource_path("assets/icons/edit.png"))), "تعديل الوحدة المحددة", self)
        self.edit_action.triggered.connect(self.open_edit_unit_dialog)
        self.edit_action.setEnabled(False)
        self.toolbar.addAction(self.edit_action)

        self.delete_action = QAction(QIcon.fromTheme("edit-delete", QIcon(resource_path("assets/icons/delete.png"))), "حذف الوحدة المحددة", self)
        self.delete_action.triggered.connect(self.delete_unit)
        self.delete_action.setEnabled(False)
        self.toolbar.addAction(self.delete_action)

        self.toolbar.addSeparator()

        self.refresh_action = QAction(QIcon.fromTheme("view-refresh", QIcon(resource_path("assets/icons/refresh.png"))), "تحديث القائمة", self)
        self.refresh_action.triggered.connect(self.load_units_data)
        self.toolbar.addAction(self.refresh_action)

        # --- Table View ---
        self.units_table = QTableWidget()
        self.units_table.setObjectName("unitsTable")
        self.units_table.setColumnCount(3)
        self.units_table.setHorizontalHeaderLabels(["المعرف", "اسم الوحدة", "الاختصار"])
        self.units_table.setColumnHidden(0, True)
        self.units_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.units_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.units_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.units_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.units_table.setAlternatingRowColors(True)

        self.units_table.doubleClicked.connect(self.handle_table_double_click)
        self.units_table.itemSelectionChanged.connect(self._update_toolbar_buttons_state)

        main_layout.addWidget(self.units_table, 1)

    def _apply_permissions(self):
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)

        self.add_action.setEnabled(can_manage)
        self.edit_action.setVisible(can_manage)
        self.delete_action.setVisible(can_manage)
        
        self.units_table.setEnabled(can_view)
        self.refresh_action.setEnabled(can_view)

        if not can_view:
            self.units_table.setRowCount(0)
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض وحدات القياس.")
        
        self._update_toolbar_buttons_state()

    def _update_toolbar_buttons_state(self):
        has_selection = bool(self.units_table.selectedItems())
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)

        self.edit_action.setEnabled(has_selection and can_manage)
        self.delete_action.setEnabled(has_selection and can_manage)

        if has_selection:
            try:
                self.current_unit_id = int(self.units_table.item(self.units_table.currentRow(), 0).text())
            except (ValueError, TypeError, AttributeError, IndexError):
                self.current_unit_id = None
                self.edit_action.setEnabled(False)
                self.delete_action.setEnabled(False)
        else:
            self.current_unit_id = None

    def load_units_data(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW):
             self.units_table.setRowCount(0)
             return

        self.units_table.setRowCount(0)
        self.units_table.setSortingEnabled(False)
        try:
            units_data = self.unit_manager.get_all_units()
            if units_data is None:
                QMessageBox.critical(self, "خطأ في البيانات", "فشل في استرجاع قائمة وحدات القياس.")
                return

            for row_idx, unit in enumerate(units_data):
                self.units_table.insertRow(row_idx)
                self.units_table.setItem(row_idx, 0, QTableWidgetItem(str(unit['id'])))
                self.units_table.setItem(row_idx, 1, QTableWidgetItem(unit['name']))
                self.units_table.setItem(row_idx, 2, QTableWidgetItem(unit['abbreviation']))
        except Exception as e:
            print(f"Error loading units table: {e}")
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة وحدات القياس: {e}")

        self.units_table.setSortingEnabled(True)
        self._update_toolbar_buttons_state()

    # ... (بقية دوال المنطق كما هي دون تغيير)
    def clear_selection_and_reset_id(self):
        self.units_table.clearSelection()
        self.current_unit_id = None
        self._update_toolbar_buttons_state()

    def open_add_unit_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإضافة وحدات قياس.")
            return

        dialog = UnitOfMeasureDialog(self)
        if dialog.exec():
            data = dialog.get_data()
            if data:
                if not data["name"] or not data["abbreviation"]:
                    QMessageBox.warning(self, "بيانات ناقصة", "اسم الوحدة والاختصار مطلوبان.")
                    return

                unit_id, message = self.unit_manager.add_unit(data["name"], data["abbreviation"])
                if unit_id:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_units_data()
                else:
                    QMessageBox.critical(self, "فشل الحفظ", message)

    def open_edit_unit_dialog(self):
        if not self.current_unit_id:
            QMessageBox.warning(self, "لم يتم التحديد", "الرجاء تحديد وحدة قياس لتعديلها.")
            return
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل وحدات القياس.")
            return

        unit_details = self.unit_manager.get_unit_by_id(self.current_unit_id)
        if not unit_details:
            QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل الوحدة بالمعرّف {self.current_unit_id}.")
            self.clear_selection_and_reset_id()
            return

        dialog = UnitOfMeasureDialog(self, unit_data=unit_details)
        if dialog.exec():
            data = dialog.get_data()
            if data:
                if not data["name"] or not data["abbreviation"]:
                    QMessageBox.warning(self, "بيانات ناقصة", "اسم الوحدة والاختصار مطلوبان.")
                    return

                success, message = self.unit_manager.update_unit(
                    self.current_unit_id, data["name"], data["abbreviation"]
                )
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_units_data()
                else:
                    QMessageBox.critical(self, "فشل التحديث", message)

    def handle_table_double_click(self, model_index: QModelIndex):
        if not model_index.isValid(): return

        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)

        if can_manage:
            self.open_edit_unit_dialog()
            return
        
        if can_view:
            row = model_index.row()
            try:
                unit_id = int(self.units_table.item(row, 0).text())
                unit_details = self.unit_manager.get_unit_by_id(unit_id)
                if unit_details:
                    dialog = UnitOfMeasureDialog(self, unit_data=unit_details, view_only=True)
                    dialog.exec()
                else:
                    QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل الوحدة بالمعرّف {unit_id}.")
            except Exception as e:
                QMessageBox.warning(self, "خطأ", f"لا يمكن الوصول لبيانات الوحدة: {e}")

    def delete_unit(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحذف وحدات القياس.")
            return

        if not self.current_unit_id:
            QMessageBox.warning(self, "لم يتم اختيار وحدة", "الرجاء اختيار وحدة قياس من القائمة لحذفها.")
            return

        unit_id = self.current_unit_id
        unit_name = self.units_table.item(self.units_table.currentRow(), 1).text()

        confirm_message = f"هل أنت متأكد من رغبتك في حذف وحدة القياس '{unit_name}'؟\n" \
                          "ملاحظة: لا يمكن حذف الوحدة إذا كانت مستخدمة في سجلات أخرى."

        reply = QMessageBox.question(self, "تأكيد حذف الوحدة", confirm_message,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)

        if reply == QMessageBox.StandardButton.Yes:
            try:
                 success, message = self.unit_manager.delete_unit(unit_id)
                 if success:
                     QMessageBox.information(self, "نجاح", message)
                     self.load_units_data()
                 else:
                     QMessageBox.critical(self, "فشل في الحذف", message)
            except Exception as e:
                 QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حذف الوحدة: {e}")
        
        self._update_toolbar_buttons_state()

