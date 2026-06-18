# accounting_system/ui/common/payment_term_widget.py
import sys
import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox, QGroupBox, QFormLayout,
    QHeaderView, QAbstractItemView, QSpinBox, QTextEdit, QApplication,
    QDialog, QDialogButtonBox, QToolBar
)
from PyQt6.QtCore import Qt, QModelIndex, QSize
from PyQt6.QtGui import QIcon, QAction

from modules.common.payment_term_manager import PaymentTermManager
from core.session_manager import SessionManager

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller. """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class PaymentTermDialog(QDialog):
    # ... (كود النافذة المنبثقة كما هو دون تغيير)
    def __init__(self, parent=None, term_data=None, view_only=False):
        super().__init__(parent)

        self.setWindowTitle("تفاصيل شرط الدفع" if view_only else ("تعديل شرط الدفع" if term_data else "إضافة شرط دفع جديد"))
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)

        self.form_layout = QFormLayout()
        self.form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.form_layout.setFormAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        self.form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.form_layout.setHorizontalSpacing(15)
        self.form_layout.setVerticalSpacing(10)

        self.name_input = QLineEdit(); self.name_input.setMaxLength(100)
        self.name_input.setObjectName("dialogTermNameInput")

        self.days_due_input = QSpinBox(); self.days_due_input.setRange(0, 3650) # 0 to 10 years
        self.days_due_input.setObjectName("dialogTermDaysDueInput")

        self.description_input = QTextEdit(); self.description_input.setFixedHeight(60)
        self.description_input.setObjectName("dialogTermDescriptionInput")

        self.form_layout.addRow("اسم شرط الدفع*:", self.name_input)
        self.form_layout.addRow("عدد أيام الاستحقاق:", self.days_due_input)
        self.form_layout.addRow("الوصف:", self.description_input)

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

        if term_data:
            self.name_input.setText(term_data['name'])
            self.days_due_input.setValue(term_data['days_due'])
            self.description_input.setPlainText(term_data['description'])

        if view_only:
            self.name_input.setReadOnly(True)
            self.days_due_input.setReadOnly(True) # QSpinBox uses setReadOnly
            self.description_input.setReadOnly(True)
            if self.button_box.button(QDialogButtonBox.StandardButton.Save):
                self.button_box.button(QDialogButtonBox.StandardButton.Save).setVisible(False)

    def get_data(self):
        if self.name_input.isReadOnly(): # Don't return data if in view_only mode
            return None
        return {
            "name": self.name_input.text().strip(),
            "days_due": self.days_due_input.value(),
            "description": self.description_input.toPlainText().strip()
        }

class PaymentTermWidget(QWidget):
    PERMISSION_VIEW = "settings.paymentterms.view"
    PERMISSION_MANAGE = "settings.paymentterms.manage"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("إدارة شروط الدفع")
        self.user_id = SessionManager.get_current_user_id()
        self.term_manager = PaymentTermManager()

        if self.user_id is None and not QApplication.instance().property("testing", False):
             QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
             self.setEnabled(False)

        self.current_term_id = None
        self.init_ui()
        if self.isEnabled():
            self._apply_permissions()
            self.load_terms_data()

        self.setMinimumSize(800, 500)

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)

        # --- شريط الأدوات ---
        self.toolbar = QToolBar("إجراءات شروط الدفع")
        self.toolbar.setIconSize(QSize(24, 24))
        main_layout.addWidget(self.toolbar)

        self.add_action = QAction(QIcon.fromTheme("list-add", QIcon(resource_path("assets/icons/add.png"))), "إضافة شرط دفع جديد", self)
        self.add_action.triggered.connect(self.open_add_term_dialog)
        self.toolbar.addAction(self.add_action)

        self.edit_action = QAction(QIcon.fromTheme("document-edit", QIcon(resource_path("assets/icons/edit.png"))), "تعديل شرط الدفع المحدد", self)
        self.edit_action.triggered.connect(self.open_edit_term_dialog)
        self.edit_action.setEnabled(False)
        self.toolbar.addAction(self.edit_action)

        self.delete_action = QAction(QIcon.fromTheme("edit-delete", QIcon(resource_path("assets/icons/delete.png"))), "حذف شرط الدفع المحدد", self)
        self.delete_action.triggered.connect(self.delete_term)
        self.delete_action.setEnabled(False)
        self.toolbar.addAction(self.delete_action)

        self.toolbar.addSeparator()

        self.refresh_action = QAction(QIcon.fromTheme("view-refresh", QIcon(resource_path("assets/icons/refresh.png"))), "تحديث القائمة", self)
        self.refresh_action.triggered.connect(self.load_terms_data)
        self.toolbar.addAction(self.refresh_action)

        # --- Table View ---
        self.terms_table = QTableWidget()
        self.terms_table.setObjectName("termsTable")
        self.terms_table.setColumnCount(4) # ID, Name, Days Due, Description
        self.terms_table.setHorizontalHeaderLabels(["ID", "اسم شرط الدفع", "أيام الاستحقاق", "الوصف"])
        self.terms_table.setColumnHidden(0, True)
        self.terms_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.terms_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.terms_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.terms_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.terms_table.setAlternatingRowColors(True)

        self.terms_table.doubleClicked.connect(self.handle_table_double_click)
        self.terms_table.itemSelectionChanged.connect(self._update_toolbar_buttons_state)

        main_layout.addWidget(self.terms_table, 1)

    def _apply_permissions(self):
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)

        self.add_action.setEnabled(can_manage)
        self.edit_action.setVisible(can_manage)
        self.delete_action.setVisible(can_manage)
        
        self.terms_table.setEnabled(can_view)
        self.refresh_action.setEnabled(can_view)

        if not can_view:
            self.terms_table.setRowCount(0)
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض شروط الدفع.")
        
        self._update_toolbar_buttons_state()

    def _update_toolbar_buttons_state(self):
        has_selection = bool(self.terms_table.selectedItems())
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)

        self.edit_action.setEnabled(has_selection and can_manage)
        self.delete_action.setEnabled(has_selection and can_manage)

        if has_selection:
            try:
                self.current_term_id = int(self.terms_table.item(self.terms_table.currentRow(), 0).text())
            except (ValueError, TypeError, AttributeError, IndexError):
                self.current_term_id = None
                self.edit_action.setEnabled(False)
                self.delete_action.setEnabled(False)
        else:
            self.current_term_id = None

    def load_terms_data(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW):
             self.terms_table.setRowCount(0)
             return

        self.terms_table.setRowCount(0)
        self.terms_table.setSortingEnabled(False)
        try:
            terms_data = self.term_manager.get_all_payment_terms()
            if terms_data is None:
                QMessageBox.critical(self, "خطأ في البيانات", "فشل في استرجاع قائمة شروط الدفع.")
                return

            for row_idx, term in enumerate(terms_data):
                self.terms_table.insertRow(row_idx)
                self.terms_table.setItem(row_idx, 0, QTableWidgetItem(str(term['id'])))
                self.terms_table.setItem(row_idx, 1, QTableWidgetItem(term['name']))
                days_due_item = QTableWidgetItem(str(term['days_due']))
                days_due_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.terms_table.setItem(row_idx, 2, days_due_item)
                self.terms_table.setItem(row_idx, 3, QTableWidgetItem(term['description']))
        except Exception as e:
            print(f"Error loading payment terms table: {e}")
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة شروط الدفع: {e}")

        self.terms_table.setSortingEnabled(True)
        self._update_toolbar_buttons_state()

    # ... (بقية دوال المنطق كما هي دون تغيير)
    def clear_selection_and_reset_id(self):
        self.terms_table.clearSelection()
        self.current_term_id = None
        self._update_toolbar_buttons_state()

    def open_add_term_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإضافة شروط دفع.")
            return

        dialog = PaymentTermDialog(self)
        if dialog.exec():
            data = dialog.get_data()
            if data:
                if not data["name"]:
                    QMessageBox.warning(self, "بيانات ناقصة", "اسم شرط الدفع مطلوب.")
                    return
                
                term_id, message = self.term_manager.add_payment_term(
                    data["name"],
                    data["description"] if data["description"] else None,
                    data["days_due"]
                )
                if term_id:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_terms_data()
                else:
                    QMessageBox.critical(self, "فشل الحفظ", message)

    def open_edit_term_dialog(self):
        if not self.current_term_id:
            QMessageBox.warning(self, "لم يتم التحديد", "الرجاء تحديد شرط دفع لتعديله.")
            return
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل شروط الدفع.")
            return

        term_details = self.term_manager.get_payment_term_by_id(self.current_term_id)
        if not term_details:
            QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل شرط الدفع بالمعرّف {self.current_term_id}.")
            self.clear_selection_and_reset_id()
            return

        dialog = PaymentTermDialog(self, term_data=term_details)
        if dialog.exec():
            data = dialog.get_data()
            if data:
                if not data["name"]:
                    QMessageBox.warning(self, "بيانات ناقصة", "اسم شرط الدفع مطلوب.")
                    return

                success, message = self.term_manager.update_payment_term(
                    self.current_term_id,
                    data["name"],
                    data["description"] if data["description"] else None,
                    data["days_due"]
                )
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_terms_data()
                else:
                    QMessageBox.critical(self, "فشل التحديث", message)

    def handle_table_double_click(self, model_index: QModelIndex):
        if not model_index.isValid(): return
        
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)

        if can_manage:
            self.open_edit_term_dialog()
            return

        if can_view:
            row = model_index.row()
            try:
                term_id = int(self.terms_table.item(row, 0).text())
                term_details = self.term_manager.get_payment_term_by_id(term_id)
                if term_details:
                    dialog = PaymentTermDialog(self, term_data=term_details, view_only=True)
                    dialog.exec()
                else:
                    QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل شرط الدفع بالمعرّف {term_id}.")
            except Exception as e:
                QMessageBox.warning(self, "خطأ", f"لا يمكن الوصول لبيانات شرط الدفع: {e}")

    def delete_term(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحذف شروط الدفع.")
            return

        if not self.current_term_id:
            QMessageBox.warning(self, "لم يتم اختيار شرط دفع", "الرجاء اختيار شرط دفع من القائمة لحذفه.")
            return

        term_id_to_delete = self.current_term_id
        term_name_to_confirm = self.terms_table.item(self.terms_table.currentRow(), 1).text()

        confirm_message = f"هل أنت متأكد من رغبتك في حذف شرط الدفع '{term_name_to_confirm}'؟\n" \
                          "ملاحظة: لا يمكن حذف الشرط إذا كان مستخدماً في سجلات أخرى."

        reply = QMessageBox.question(self, "تأكيد حذف شرط الدفع", confirm_message,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)

        if reply == QMessageBox.StandardButton.Yes:
            try:
                 success, message = self.term_manager.delete_payment_term(term_id_to_delete)
                 if success:
                     QMessageBox.information(self, "نجاح", message)
                     self.load_terms_data()
                 else:
                     QMessageBox.critical(self, "فشل في الحذف", message)
            except Exception as e:
                 QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حذف شرط الدفع: {e}")
        
        self._update_toolbar_buttons_state()

