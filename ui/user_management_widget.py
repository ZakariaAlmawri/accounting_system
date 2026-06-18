# accounting_system/ui/user_management_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem,
    QDialog, QLineEdit, QLabel, QFormLayout, QMessageBox, QCheckBox, QScrollArea,
    QGroupBox, QListWidget, QAbstractItemView, QDialogButtonBox,QListWidgetItem,
    QSplitter, QHeaderView
)
from PyQt6.QtCore import Qt
from typing import Optional
import sqlite3

# استيراد SessionManager و AuthManager من core
from core.session_manager import SessionManager
from core.auth_manager import AuthManager


# ---------------------------------------------------------------------
# ويدجت مخصص لعرض تفاصيل المستخدم المحدد (تم تحسين التصميم)
# ---------------------------------------------------------------------
class UserDetailsWidget(QWidget):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.main_layout = QVBoxLayout(self) # استخدام QVBoxLayout كتخطيط رئيسي

        self._setup_ui()
        self.clear_details() # ابدأ مع تفاصيل فارغة

    def _setup_ui(self):
        # مجموعة بيانات المستخدم الأساسية
        self.general_info_group = QGroupBox("بيانات المستخدم الأساسية")
        self.general_info_layout = QFormLayout(self.general_info_group)

        self.user_id_label = QLabel("معرف المستخدم:")
        self.user_id_value = QLabel() # QLabel لعرض القيمة (للقراءة فقط)
        self.general_info_layout.addRow(self.user_id_label, self.user_id_value)

        self.username_label = QLabel("اسم المستخدم:")
        self.username_value = QLabel()
        self.general_info_layout.addRow(self.username_label, self.username_value)

        self.full_name_label = QLabel("الاسم الكامل:")
        self.full_name_value = QLabel()
        self.general_info_layout.addRow(self.full_name_label, self.full_name_value)

        self.email_label = QLabel("البريد الإلكتروني:")
        self.email_value = QLabel()
        self.general_info_layout.addRow(self.email_label, self.email_value)

        self.is_active_label = QLabel("الحالة:")
        self.is_active_value = QLabel()
        self.general_info_layout.addRow(self.is_active_label, self.is_active_value)

        self.general_info_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.general_info_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        self.general_info_layout.setVerticalSpacing(10)

        self.main_layout.addWidget(self.general_info_group)

        self.roles_group = QGroupBox("الأدوار الممنوحة")
        self.roles_layout = QVBoxLayout(self.roles_group)

        self.roles_value = QLabel()
        self.roles_value.setWordWrap(True)

        self.roles_layout.addWidget(self.roles_value)
        self.main_layout.addWidget(self.roles_group)
        self.main_layout.addStretch()

        self.setStyleSheet("""
            QLabel {
                font-weight: bold;
                margin-bottom: 5px;
            }
            QGroupBox {
                margin-top: 10px;
                font-weight: bold;
                border: 1px solid #d0d0d0;
                border-radius: 5px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top right;
                padding: 0 3px;
                color: #333;
            }
            UserDetailsWidget {
                 background-color: #ffffff;
                 padding: 10px;
            }
        """)

    def display_user(self, user_data: Optional[dict]):
        if user_data:
            self.user_id_value.setText(str(user_data.get("id", "")))
            self.username_value.setText(user_data.get("username", ""))
            self.full_name_value.setText(user_data.get("full_name", ""))
            email_text = user_data.get("email", "")
            self.email_value.setText(email_text if email_text else "لا يوجد بريد إلكتروني")
            self.is_active_value.setText("نشط" if user_data.get("is_active", False) else "غير نشط")

            roles_data = user_data.get("roles")
            roles_str = "لا يوجد أدوار"
            if isinstance(roles_data, list):
                role_names = []
                for role_item in roles_data:
                    if isinstance(role_item, dict):
                        role_name = role_item.get("name")
                        if role_name:
                            role_names.append(role_name)
                    elif isinstance(role_item, sqlite3.Row) or hasattr(role_item, 'keys'):
                        try:
                            role_name = role_item['name']
                            if role_name:
                                role_names.append(role_name)
                        except (KeyError, IndexError):
                           pass
                if role_names:
                    roles_str = ", ".join(role_names)
            elif isinstance(roles_data, str):
                 roles_str = roles_data
            self.roles_value.setText(roles_str)
        else:
            self.clear_details()

    def clear_details(self):
        self.user_id_value.clear()
        self.username_value.clear()
        self.full_name_value.clear()
        self.email_value.clear()
        self.is_active_value.clear()
        self.roles_value.clear()


# ---------------------------------------------------------------------
# ويدجت إدارة المستخدمين الرئيسي
# ---------------------------------------------------------------------
class UserManagementWidget(QWidget):
    # --- تعريف مفاتيح الصلاحيات ---
    PERMISSION_VIEW_USERS = "users.view"
    PERMISSION_MANAGE_USERS = "users.manage"  # يشمل الإنشاء والتعديل والحذف والتفعيل
    PERMISSION_ASSIGN_ROLES = "roles.assign"  # صلاحية إدارة الأدوار للمستخدمين
    PERMISSION_CREATE_USERS = "users.create"
    PERMISSION_EDIT_USERS = "users.edit"
    PERMISSION_DELETE_USERS = "users.delete"


    def __init__(self, auth_manager=None, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.current_user_id = SessionManager.get_current_user_id()

        self.setWindowTitle("إدارة المستخدمين")
        self.layout = QVBoxLayout(self)

        self._setup_ui()
        # يتم تطبيق الصلاحيات قبل تحميل البيانات
        self._apply_permissions_to_ui()
        self._apply_permissions_to_main_widget() # <-- تطبيق الصلاحيات مبكراً
        if SessionManager.has_permission(self.PERMISSION_VIEW_USERS):
            self.load_users_data()
        # الحالة الأولية للأزرار تعتمد على الصلاحيات وعدم وجود تحديد
        self._update_action_buttons_state()


    def _setup_ui(self):
        self.buttons_layout = QHBoxLayout()
        self.add_user_button = QPushButton("إضافة مستخدم جديد")
        self.add_user_button.clicked.connect(self.open_add_user_dialog)

        self.edit_user_button = QPushButton("تعديل المستخدم المحدد")
        self.edit_user_button.clicked.connect(self.open_edit_user_dialog)

        self.delete_user_button = QPushButton("حذف المستخدم المحدد")
        self.delete_user_button.clicked.connect(self.delete_selected_user)

        self.toggle_active_button = QPushButton("تفعيل/إلغاء تفعيل")
        self.toggle_active_button.clicked.connect(self.toggle_selected_user_activation)

        self.buttons_layout.addWidget(self.add_user_button)
        self.buttons_layout.addWidget(self.edit_user_button)
        self.buttons_layout.addWidget(self.delete_user_button)
        self.buttons_layout.addWidget(self.toggle_active_button)
        self.layout.addLayout(self.buttons_layout)

        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.layout.addWidget(self.main_splitter)

        self.users_table_widget = QWidget()
        self.users_table_layout = QVBoxLayout(self.users_table_widget)
        self.users_table_layout.setContentsMargins(0, 0, 0, 0)

        self.users_table = QTableWidget()
        self.users_table.setColumnCount(6)
        self.users_table.setHorizontalHeaderLabels(["المعرف", "اسم المستخدم", "الاسم الكامل", "البريد الإلكتروني", "الأدوار", "نشط؟"])
        self.users_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.users_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.users_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.users_table.itemSelectionChanged.connect(self._update_action_buttons_state) # ربط بتحديث الأزرار
        self.users_table.itemSelectionChanged.connect(self.display_selected_user_details)

        header = self.users_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)

        self.users_table_layout.addWidget(self.users_table)
        self.main_splitter.addWidget(self.users_table_widget)

        self.user_details_widget = UserDetailsWidget(parent=self)
        self.main_splitter.addWidget(self.user_details_widget)

        self.main_splitter.setSizes([700, 300])
        self.main_splitter.setStretchFactor(0, 2)
        self.main_splitter.setStretchFactor(1, 1)
        self.user_details_widget.hide()

        # self.enable_buttons_on_selection() # تم استبدالها بـ _update_action_buttons_state

    def _apply_permissions_to_main_widget(self):
        """تطبيق صلاحيات المستخدم الحالي على عناصر واجهة إدارة المستخدمين الرئيسية."""
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW_USERS)
        # صلاحية الإدارة العامة `PERMISSION_MANAGE_USERS` ستتحكم في الأزرار لاحقاً

        self.setEnabled(can_view)
        if not can_view:
            self.main_splitter.setVisible(False) # إخفاء الـ splitter بالكامل
            # الأزرار سيتم تعطيلها في _update_action_buttons_state
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض إدارة المستخدمين.")
            return
        else:
            self.main_splitter.setVisible(True)
            self.users_table.setEnabled(True) # الجدول يكون مفعلاً إذا كان يمكن العرض
            self.user_details_widget.setEnabled(True) # التفاصيل تكون مفعلة إذا كان يمكن العرض
   


    def _apply_permissions_to_ui(self):
        """تطبيق صلاحيات المستخدم الحالي على عناصر واجهة إدارة المستخدمين."""
        can_view = SessionManager.has_permission("users.view")
        can_manage = SessionManager.has_permission("users.manage")
        can_create = SessionManager.has_permission("users.create")
        can_edit = SessionManager.has_permission("users.edit")
        can_delete = SessionManager.has_permission("users.delete")
        
        # تطبيق الصلاحيات على الواجهة الرئيسية
        self.setEnabled(can_view)
        
        # تطبيق الصلاحيات على الأزرار
        if hasattr(self, 'add_user_button'):
            self.add_user_button.setEnabled(can_create or can_manage)
        if hasattr(self, 'edit_user_button'):
            self.edit_user_button.setEnabled(can_edit or can_manage)
        if hasattr(self, 'delete_user_button'):
            self.delete_user_button.setEnabled(can_delete or can_manage)
        
        # إذا لم يكن لدى المستخدم صلاحية العرض، عرض رسالة
        if not can_view:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض إدارة المستخدمين.")


    def _update_action_buttons_state(self):
        """تفعيل/تعطيل الأزرار بناءً على الصلاحيات وتحديد صف في الجدول."""
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW_USERS)
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE_USERS)
        can_create = SessionManager.has_permission(self.PERMISSION_CREATE_USERS)
        can_edit = SessionManager.has_permission(self.PERMISSION_EDIT_USERS)
        can_delete = SessionManager.has_permission(self.PERMISSION_DELETE_USERS) 
        is_item_selected = bool(self.users_table.selectedItems())

        if not can_view:
            self.add_user_button.setEnabled(False)
            self.edit_user_button.setEnabled(False)
            self.delete_user_button.setEnabled(False)
            self.toggle_active_button.setEnabled(False)
            return

        # زر الإضافة يعتمد فقط على صلاحية الإدارة العامة
        self.add_user_button.setEnabled(can_manage)
        self.edit_user_button.setEnabled(is_item_selected and can_edit)
        self.delete_user_button.setEnabled(is_item_selected and can_delete)
    # بالنسبة لـ toggle_active_button، يمكنك ربطها بـ can_edit أو إنشاء صلاحية خاصة بها
        self.toggle_active_button.setEnabled(is_item_selected and can_edit) 

        # الأزرار الأخرى تعتمد على وجود تحديد وصلاحية الإدارة
        self.edit_user_button.setEnabled(is_item_selected and can_manage)
        self.delete_user_button.setEnabled(is_item_selected and can_manage)
        self.toggle_active_button.setEnabled(is_item_selected and can_manage)


    def display_selected_user_details(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW_USERS):
            self.user_details_widget.clear_details()
            self.user_details_widget.hide()
            return

        user_id = self.get_selected_user_id()
        if user_id is not None:
            try:
                user_details_row = self.auth_manager.get_user_details(user_id)
                if user_details_row:
                    user_details = dict(user_details_row)
                    self.user_details_widget.display_user(user_details)
                    if self.user_details_widget.isHidden():
                        self.user_details_widget.show()
                else:
                    self.user_details_widget.clear_details()
                    self.user_details_widget.hide()
            except Exception as e:
                print(f"Error fetching user details for ID {user_id}: {e}")
                self.user_details_widget.clear_details()
                self.user_details_widget.hide()
                QMessageBox.critical(self, "خطأ", f"فشل تحميل تفاصيل المستخدم: {e}")
                self.users_table.clearSelection()
        else:
            self.user_details_widget.clear_details()
            self.user_details_widget.hide()


    def load_users_data(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW_USERS):
            self.users_table.setRowCount(0)
            self.user_details_widget.clear_details()
            self.user_details_widget.hide()
            return

        self.users_table.setRowCount(0)
        try:
            users_rows = self.auth_manager.get_all_users_summary()
            users = [dict(row) if isinstance(row, sqlite3.Row) or hasattr(row, 'keys') else row for row in users_rows] if users_rows else []

            if users:
                for row_idx, user_data in enumerate(users):
                    self.users_table.insertRow(row_idx)
                    self.users_table.setItem(row_idx, 0, QTableWidgetItem(str(user_data.get("id", ""))))
                    self.users_table.setItem(row_idx, 1, QTableWidgetItem(user_data.get("username", "")))
                    self.users_table.setItem(row_idx, 2, QTableWidgetItem(user_data.get("full_name", "")))
                    self.users_table.setItem(row_idx, 3, QTableWidgetItem(user_data.get("email", "") or ""))
                    roles_list = user_data.get("roles", [])
                    if isinstance(roles_list, str):
                        roles_str_for_table = roles_list
                    else:
                        roles_str_for_table = ", ".join([role.get("name", "") for role in roles_list if isinstance(role, dict)]) if isinstance(roles_list, list) and roles_list else "لا يوجد"
                    self.users_table.setItem(row_idx, 4, QTableWidgetItem(roles_str_for_table))
                    self.users_table.setItem(row_idx, 5, QTableWidgetItem("نعم" if user_data.get("is_active", False) else "لا"))
            self.users_table.resizeColumnsToContents()
        except Exception as e:
            QMessageBox.critical(self, "خطأ في تحميل البيانات", f"فشل في تحميل بيانات المستخدمين: {e}")
            print(f"Error loading users data: {e}")
            self.users_table.setRowCount(0)
            self.user_details_widget.clear_details()
            self.user_details_widget.hide()


    def get_selected_user_id(self):
        selected_rows = self.users_table.selectionModel().selectedRows()
        if selected_rows:
            item = self.users_table.item(selected_rows[0].row(), 0)
            if item and item.text().isdigit():
                return int(item.text())
        return None

    def select_row_by_user_id(self, user_id_to_select):
        if user_id_to_select is None:
            self.users_table.clearSelection()
            return
        for row_idx in range(self.users_table.rowCount()):
            item = self.users_table.item(row_idx, 0)
            if item and item.text().isdigit() and int(item.text()) == user_id_to_select:
                self.users_table.selectRow(row_idx)
                self.users_table.scrollToItem(item)
                break


    def open_add_user_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE_USERS):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإضافة مستخدمين جدد.")
             return
        dialog = UserDialog(self.auth_manager, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_users_data()


    def open_edit_user_dialog(self):
        user_id = self.get_selected_user_id()
        if user_id is None:
            QMessageBox.warning(self, "خطأ", "يرجى تحديد مستخدم لتعديله.")
            return
        if not SessionManager.has_permission(self.PERMISSION_MANAGE_USERS):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل المستخدمين.")
             return
        try:
            user_details_row = self.auth_manager.get_user_details(user_id)
            user_details = dict(user_details_row) if user_details_row else None
            if not user_details:
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على تفاصيل المستخدم.")
                return
            dialog = UserDialog(self.auth_manager, user_id=user_id, user_data=user_details, parent=self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.load_users_data()
                self.select_row_by_user_id(user_id)
        except Exception as e:
             QMessageBox.critical(self, "خطأ في تحميل البيانات", f"فشل في تحميل تفاصيل المستخدم: {e}")
             print(f"Error loading user details for edit: {e}")


    def delete_selected_user(self):
        user_id = self.get_selected_user_id()
        if user_id is None:
            QMessageBox.warning(self, "خطأ", "يرجى تحديد مستخدم لحذفه.")
            return
        if not SessionManager.has_permission(self.PERMISSION_MANAGE_USERS):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحذف المستخدمين.")
             return
        if self.current_user_id is not None and self.current_user_id == user_id:
             QMessageBox.warning(self, "خطأ", "لا يمكنك حذف حسابك الخاص.")
             return
        reply = QMessageBox.question(self, "تأكيد الحذف", "هل أنت متأكد أنك تريد حذف هذا المستخدم؟ لا يمكن التراجع عن هذه العملية.",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                if self.auth_manager.delete_user(user_id, deleted_by_user_id=self.current_user_id):
                    QMessageBox.information(self, "نجاح", "تم حذف المستخدم بنجاح.")
                    self.load_users_data()
                    self.user_details_widget.clear_details()
                    self.user_details_widget.hide()
                else:
                    QMessageBox.critical(self, "فشل", "فشل حذف المستخدم. قد يكون المستخدم مرتبطاً ببيانات أخرى أو هناك خطأ ما.")
            except Exception as e:
                 QMessageBox.critical(self, "خطأ في قاعدة البيانات", f"حدث خطأ أثناء حذف المستخدم: {e}")
                 print(f"Error deleting user: {e}")


    def toggle_selected_user_activation(self):
        user_id = self.get_selected_user_id()
        if user_id is None:
            QMessageBox.warning(self, "خطأ", "يرجى تحديد مستخدم لتغيير حالته.")
            return
        if not SessionManager.has_permission(self.PERMISSION_MANAGE_USERS):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتغيير حالة المستخدمين.")
             return
        if self.current_user_id is not None and self.current_user_id == user_id:
             QMessageBox.warning(self, "خطأ", "لا يمكنك إلغاء تفعيل حسابك الخاص.")
             return
        try:
            user_details_row = self.auth_manager.get_user_details(user_id)
            user_details = dict(user_details_row) if user_details_row else None
            if not user_details:
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على تفاصيل المستخدم.")
                return
            new_status = not user_details.get("is_active", False)
            action_text = "تفعيل" if new_status else "إلغاء تفعيل"
            reply = QMessageBox.question(self, f"تأكيد {action_text}", f"هل أنت متأكد أنك تريد {action_text} المستخدم '{user_details.get('username', '')}'؟",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                if self.auth_manager.activate_deactivate_user(user_id, new_status, updated_by_user_id=self.current_user_id):
                    QMessageBox.information(self, "نجاح", f"تم {action_text} المستخدم بنجاح.")
                    self.load_users_data()
                    self.select_row_by_user_id(user_id)
                else:
                     QMessageBox.critical(self, "فشل", f"فشل {action_text} المستخدم.")
        except Exception as e:
             QMessageBox.critical(self, "خطأ في قاعدة البيانات", f"حدث خطأ أثناء تغيير حالة المستخدم: {e}")
             print(f"Error toggling user activation: {e}")


# ---------------------------------------------------------------------
# واجهة حوار إضافة/تعديل مستخدم (UserDialog)
# ---------------------------------------------------------------------
class UserDialog(QDialog):
    def __init__(self, auth_manager=None, user_id=None, user_data=None, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.user_id = user_id
        self.user_data = user_data if user_data else {}
        self.current_user_id = SessionManager.get_current_user_id()

        self.setWindowTitle("إضافة مستخدم جديد" if not self.user_id else "تعديل مستخدم")
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)

        form_group = QGroupBox("بيانات المستخدم")
        form_layout = QFormLayout(form_group)

        self.username_edit = QLineEdit(self.user_data.get("username", ""))
        if self.user_id:
             self.username_edit.setReadOnly(True)

        self.full_name_edit = QLineEdit(self.user_data.get("full_name", ""))
        self.email_edit = QLineEdit(self.user_data.get("email", "") or "")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_password_edit = QLineEdit()
        self.confirm_password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.is_active_checkbox = QCheckBox("نشط")
        self.is_active_checkbox.setChecked(self.user_data.get("is_active", True) if self.user_id else True)

        form_layout.addRow(QLabel("اسم المستخدم:*"), self.username_edit)
        form_layout.addRow(QLabel("الاسم الكامل:*"), self.full_name_edit)
        form_layout.addRow(QLabel("البريد الإلكتروني:"), self.email_edit)
        if not self.user_id:
            form_layout.addRow(QLabel("كلمة المرور:*"), self.password_edit)
            form_layout.addRow(QLabel("تأكيد كلمة المرور:*"), self.confirm_password_edit)
        else:
            form_layout.addRow(QLabel("كلمة مرور جديدة (اتركها فارغة لعدم التغيير):"), self.password_edit)
            form_layout.addRow(QLabel("تأكيد كلمة المرور الجديدة:"), self.confirm_password_edit)
        form_layout.addRow(self.is_active_checkbox)
        layout.addWidget(form_group)

        roles_group = QGroupBox("الأدوار الممنوحة")
        roles_layout = QVBoxLayout(roles_group)
        self.roles_list_widget = QListWidget()
        self.roles_list_widget.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        all_roles = self.auth_manager.get_all_roles()
        self.role_map = {}
        if all_roles:
             all_roles_dicts = [dict(row) if isinstance(row, sqlite3.Row) or hasattr(row, 'keys') else row for row in all_roles]
             for role in all_roles_dicts:
                role_id = role.get("id")
                role_name = role.get("name")
                if role_id is not None:
                    item = QListWidgetItem(role_name)
                    item.setData(Qt.ItemDataRole.UserRole, role_id)
                    self.roles_list_widget.addItem(item)
                    self.role_map[role_id] = item

        if self.user_id and self.user_data.get("roles"):
            user_role_ids = []
            user_roles_from_details = self.user_data.get("roles", [])
            if isinstance(user_roles_from_details, list):
                for role_item in user_roles_from_details:
                    if isinstance(role_item, dict):
                        role_id = role_item.get("id")
                        if role_id is not None: user_role_ids.append(role_id)
                    elif isinstance(role_item, sqlite3.Row) or hasattr(role_item, 'keys'):
                        try:
                            role_id = role_item['id']
                            if role_id is not None: user_role_ids.append(role_id)
                        except (KeyError, IndexError): pass
            for role_id in user_role_ids:
                if role_id in self.role_map:
                    self.role_map[role_id].setSelected(True)
        roles_layout.addWidget(self.roles_list_widget)
        layout.addWidget(roles_group)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.accepted.connect(self.accept_dialog)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

        self._apply_permissions_to_dialog_ui() # تطبيق الصلاحيات على الحوار

    def _apply_permissions_to_dialog_ui(self):
         """تطبيق صلاحيات المستخدم الحالي على عناصر واجهة حوار المستخدم."""
         can_manage_user_data = SessionManager.has_permission(UserManagementWidget.PERMISSION_MANAGE_USERS)
         can_assign_roles = SessionManager.has_permission(UserManagementWidget.PERMISSION_ASSIGN_ROLES)

         # username_edit لا يتأثر هنا لأنه للقراءة فقط في وضع التعديل أو يعتمد على صلاحية الإنشاء
         self.full_name_edit.setEnabled(can_manage_user_data)
         self.email_edit.setEnabled(can_manage_user_data)
         self.password_edit.setEnabled(can_manage_user_data)
         self.confirm_password_edit.setEnabled(can_manage_user_data)
         self.is_active_checkbox.setEnabled(can_manage_user_data)

         self.roles_list_widget.setEnabled(can_assign_roles)

         # زر الحفظ يعتمد على ما إذا كان المستخدم لديه صلاحية إدارة بيانات المستخدم
         # أو صلاحية تعيين الأدوار (إذا كان هناك تغيير في الأدوار)
         self.button_box.button(QDialogButtonBox.StandardButton.Save).setEnabled(can_manage_user_data or can_assign_roles)

    def accept_dialog(self):
        username = self.username_edit.text().strip()
        full_name = self.full_name_edit.text().strip()
        email = self.email_edit.text().strip() or None
        password = self.password_edit.text()
        confirm_password = self.confirm_password_edit.text()
        is_active = self.is_active_checkbox.isChecked()

        # التحقق من الصلاحيات قبل أي شيء آخر
        can_manage_user_data = SessionManager.has_permission(UserManagementWidget.PERMISSION_MANAGE_USERS)
        can_assign_roles_now = SessionManager.has_permission(UserManagementWidget.PERMISSION_ASSIGN_ROLES)

        # إذا لم يكن لديه أي من الصلاحيتين، لا يمكنه حفظ أي شيء
        if not can_manage_user_data and not can_assign_roles_now:
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحفظ التغييرات.")
            return

        if not username or not full_name:
            if can_manage_user_data: # فقط إذا كان يحاول تعديل بيانات المستخدم
                QMessageBox.warning(self, "بيانات ناقصة", "اسم المستخدم والاسم الكامل مطلوبان.")
                self.username_edit.setFocus()
                return
            # إذا لم يكن لديه صلاحية تعديل البيانات ولكن لديه صلاحية تعديل الأدوار، تجاهل هذا الخطأ

        if password != confirm_password:
            if can_manage_user_data:
                QMessageBox.warning(self, "خطأ في كلمة المرور", "كلمتا المرور غير متطابقتين.")
                self.password_edit.setFocus()
                return

        if not self.user_id and not password:
            if can_manage_user_data:
                QMessageBox.warning(self, "بيانات ناقصة", "كلمة المرور مطلوبة للمستخدم الجديد.")
                self.password_edit.setFocus()
                return

        selected_role_ids = []
        if can_assign_roles_now:
             for i in range(self.roles_list_widget.count()):
                 item = self.roles_list_widget.item(i)
                 if item.flags() & Qt.ItemFlag.ItemIsSelectable and item.isSelected():
                     role_id = item.data(Qt.ItemDataRole.UserRole)
                     if role_id is not None:
                         selected_role_ids.append(role_id)
        elif self.user_id: # إذا كان تعديل مستخدم موجود وليس لديه صلاحية تغيير الأدوار
             # يجب الاحتفاظ بالأدوار الحالية للمستخدم
            user_roles_from_details = self.user_data.get("roles", [])
            if isinstance(user_roles_from_details, list):
                 for role_item in user_roles_from_details:
                      if isinstance(role_item, dict):
                           role_id = role_item.get("id")
                           if role_id is not None: selected_role_ids.append(role_id)
                      elif isinstance(role_item, sqlite3.Row) or hasattr(role_item, 'keys'):
                           try:
                                role_id = role_item['id']
                                if role_id is not None: selected_role_ids.append(role_id)
                           except (KeyError, IndexError): pass
        try:
            if self.user_id: # تعديل مستخدم حالي
                user_payload = {}
                made_changes_to_user_data = False
                if can_manage_user_data:
                    user_payload = {
                        "full_name": full_name,
                        "email": email,
                        "is_active": 1 if is_active else 0
                    }
                    if password:
                        user_payload["password"] = password
                    # تحقق إذا كانت البيانات قد تغيرت بالفعل لتجنب تحديث غير ضروري
                    if (full_name != self.user_data.get("full_name") or
                        (email or "") != (self.user_data.get("email") or "") or # تعامل مع None كـ ""
                        is_active != self.user_data.get("is_active") or
                        bool(password)): # إذا تم إدخال كلمة مرور جديدة
                        made_changes_to_user_data = True

                success_user_update = True # افتراض النجاح إذا لم يكن هناك تغيير أو صلاحية
                if made_changes_to_user_data: # فقط إذا كان لديه صلاحية وهناك تغييرات
                    success_user_update = self.auth_manager.update_user(self.user_id, user_payload, updated_by_user_id=self.current_user_id)

                if success_user_update:
                    if can_assign_roles_now:
                        existing_role_ids = []
                        user_roles_from_db = self.user_data.get("roles", [])
                        if isinstance(user_roles_from_db, list):
                            for role_item in user_roles_from_db:
                                role_id_val = None
                                if isinstance(role_item, dict): role_id_val = role_item.get("id")
                                elif isinstance(role_item, sqlite3.Row) or hasattr(role_item, 'keys'): role_id_val = role_item['id'] if 'id' in role_item.keys() else None
                                if role_id_val is not None: existing_role_ids.append(role_id_val)

                        roles_to_remove = set(existing_role_ids) - set(selected_role_ids)
                        roles_to_add = set(selected_role_ids) - set(existing_role_ids)

                        for role_id_to_remove in roles_to_remove:
                            self.auth_manager.remove_user_role(self.user_id, role_id_to_remove, remover_user_id=self.current_user_id)
                        for role_id_to_add in roles_to_add:
                            self.auth_manager.assign_user_role(self.user_id, role_id_to_add, assigner_user_id=self.current_user_id)

                    if made_changes_to_user_data or (can_assign_roles_now and (roles_to_remove or roles_to_add)):
                         QMessageBox.information(self, "نجاح", "تم تحديث المستخدم بنجاح.")
                    self.accept() # أغلق الحوار حتى لو لم يتم إجراء تغييرات فعلية (طالما لم يحدث خطأ)
                else: # success_user_update is False
                    QMessageBox.critical(self, "فشل", "فشل تحديث بيانات المستخدم.")
            else: # إنشاء مستخدم جديد
                if not can_manage_user_data: # لا يمكن إنشاء مستخدم بدون صلاحية إدارة المستخدمين
                    QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء مستخدمين جدد.")
                    return

                new_user_id = self.auth_manager.create_user(
                    username, password, full_name, email,
                    default_role_id=None,
                    created_by_user_id=self.current_user_id
                )
                if new_user_id:
                    if can_assign_roles_now:
                        for role_id in selected_role_ids:
                            self.auth_manager.assign_user_role(new_user_id, role_id, assigner_user_id=self.current_user_id)
                    if not is_active: # إذا تم إنشاء المستخدم كغير نشط
                        self.auth_manager.activate_deactivate_user(new_user_id, False, updated_by_user_id=self.current_user_id)
                    QMessageBox.information(self, "نجاح", "تم إنشاء المستخدم بنجاح.")
                    self.accept()
                else:
                    QMessageBox.critical(self, "فشل", "فشل إنشاء المستخدم. قد يكون اسم المستخدم أو البريد الإلكتروني موجوداً بالفعل أو هناك خطأ ما.")
        except Exception as e:
             QMessageBox.critical(self, "خطأ في قاعدة البيانات", f"حدث خطأ أثناء حفظ المستخدم: {e}")
             print(f"Error saving user: {e}")


# ---------------------------------------------------------------------
# قسم التشغيل التجريبي المباشر
# ---------------------------------------------------------------------
if __name__ == '__main__':
    import sys
    from PyQt6.QtWidgets import QApplication
    from core.db_manager import DBManager
    from core.auth_manager import AuthManager
    from core.session_manager import SessionManager

    app = QApplication(sys.argv)

    db_manager_instance = DBManager()
    auth_manager_instance = AuthManager()

    # --- محاكاة تسجيل دخول مستخدم لديه صلاحيات مختلفة للاختبار ---
    # مثال: مستخدم لديه كل الصلاحيات
    SessionManager.initialize(auth_manager_instance)
    # افتراض أن لديك طريقة لإضافة مستخدم وأدوار وصلاحيات في قاعدة بياناتك
    # وأن auth_manager.get_user_details(user_id) يمكنها جلب هذه التفاصيل
    # للتجربة، يمكنك محاكاة تسجيل الدخول مباشرة ببيانات اختبار:
    
    # سيناريو 1: مسؤول كامل الصلاحيات
    SessionManager.login(
        user_id=1,  # افترض أن المستخدم 1 هو المسؤول
        username="admin_user_test",
        full_name="المسؤول التجريبي",
        roles_details=[
            {"role_id": 1, "name": "مسؤول النظام", "permissions": [
                {"permission_key": UserManagementWidget.PERMISSION_VIEW_USERS},
                {"permission_key": UserManagementWidget.PERMISSION_MANAGE_USERS},
                {"permission_key": UserManagementWidget.PERMISSION_ASSIGN_ROLES},
                # أضف أي صلاحيات أخرى يحتاجها المسؤول هنا
            ]}
        ]
    )
    
    # # سيناريو 2: مستخدم لديه صلاحية العرض فقط
    # SessionManager.login(
    #     user_id=2,
    #     username="viewer_user_test",
    #     full_name="المشاهد التجريبي",
    #     roles_details=[
    #         {"role_id": 2, "name": "مشاهد المستخدمين", "permissions": [
    #             {"permission_key": UserManagementWidget.PERMISSION_VIEW_USERS},
    #         ]}
    #     ]
    # )

    # # سيناريو 3: مستخدم لديه صلاحية الإدارة ولكن ليس تعيين الأدوار
    # SessionManager.login(
    # user_id=3,
    # username="manager_no_roles_assign_test",
    # full_name="مدير مستخدمين (بدون تعيين أدوار)",
    # roles_details=[
    # {"role_id": 3, "name": "مدير بيانات المستخدمين", "permissions": [
    # {"permission_key": UserManagementWidget.PERMISSION_VIEW_USERS},
    # {"permission_key": UserManagementWidget.PERMISSION_MANAGE_USERS},
    # ]}
    # ]
    # )

    print(f"Test Mode: Logged in user ID: {SessionManager.get_current_user_id()}")
    print(f"Test Mode: User has '{UserManagementWidget.PERMISSION_VIEW_USERS}'? {SessionManager.has_permission(UserManagementWidget.PERMISSION_VIEW_USERS)}")
    print(f"Test Mode: User has '{UserManagementWidget.PERMISSION_MANAGE_USERS}'? {SessionManager.has_permission(UserManagementWidget.PERMISSION_MANAGE_USERS)}")
    print(f"Test Mode: User has '{UserManagementWidget.PERMISSION_ASSIGN_ROLES}'? {SessionManager.has_permission(UserManagementWidget.PERMISSION_ASSIGN_ROLES)}")


    user_widget = UserManagementWidget(auth_manager=auth_manager_instance)
    user_widget.setWindowTitle("إدارة المستخدمين (تجريبي مباشر مع صلاحيات)")
    user_widget.resize(700, 650)
    user_widget.show()

    sys.exit(app.exec())