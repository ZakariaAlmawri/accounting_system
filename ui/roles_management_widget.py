# accounting_system/ui/roles_management_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem,
    QDialog, QLineEdit, QLabel, QFormLayout, QMessageBox, QListWidget, QListWidgetItem,
    QAbstractItemView, QDialogButtonBox, QGroupBox, QListWidgetItem, QAbstractItemView, QTableWidget,
    QSplitter, QHeaderView, QCheckBox, QScrollArea, QTreeWidget, QTreeWidgetItem,QTreeWidgetItemIterator
)
from PyQt6.QtCore import Qt, QVariant
from typing import Optional
import sqlite3


# استيراد SessionManager و AuthManager من core
from core.session_manager import SessionManager
from core.auth_manager import AuthManager

# ---------------------------------------------------------------------
# ويدجت مخصص لعرض تفاصيل الدور وصلاحياته (بدون تغيير)
# ---------------------------------------------------------------------
class RoleDetailsPermissionsWidget(QWidget):
    def __init__(self, auth_manager=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.main_layout = QVBoxLayout(self)

        self._setup_ui()
        self.clear_details()
        self.all_permissions = []

    def _setup_ui(self):
        self.role_info_group = QGroupBox("بيانات الدور الأساسية")
        self.role_info_layout = QFormLayout(self.role_info_group)

        self.role_id_label = QLabel("معرف الدور:")
        self.role_id_value = QLabel()
        self.role_info_layout.addRow(self.role_id_label, self.role_id_value)

        self.role_name_label = QLabel("اسم الدور:")
        self.role_name_value = QLabel()
        self.role_info_layout.addRow(self.role_name_label, self.role_name_value)

        self.role_description_label = QLabel("الوصف:")
        self.role_description_value = QLabel()
        self.role_description_value.setWordWrap(True)
        self.role_info_layout.addRow(self.role_description_label, self.role_description_value)

        self.role_info_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.role_info_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        self.role_info_layout.setVerticalSpacing(10)

        self.main_layout.addWidget(self.role_info_group)

        self.permissions_group = QGroupBox("الصلاحيات الممنوحة")
        self.permissions_layout = QVBoxLayout(self.permissions_group)

        self.permissions_scroll_area = QScrollArea(self)
        self.permissions_scroll_area.setWidgetResizable(True)
        self.permissions_scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)

        self.permissions_content_widget = QWidget()
        self.permissions_content_layout = QVBoxLayout(self.permissions_content_widget)
        self.permissions_content_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)

        self.permissions_scroll_area.setWidget(self.permissions_content_widget)
        self.permissions_layout.addWidget(self.permissions_scroll_area)

        self.main_layout.addWidget(self.permissions_group)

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
            RoleDetailsPermissionsWidget {
                 background-color: #ffffff;
                 padding: 10px;
            }
            QCheckBox {
                margin-bottom: 2px;
            }
        """)

    def display_role(self, role_data: Optional[dict], all_permissions: list):
        """يعرض تفاصيل الدور وصلاحياته أو يمسحها."""
        self.all_permissions = all_permissions

        if role_data:
            self.role_id_value.setText(str(role_data.get("id", "")))
            self.role_name_value.setText(role_data.get("name", ""))
            self.role_description_value.setText(role_data.get("description", "") or "لا يوجد وصف")

            self._populate_permissions_list(role_data.get("permissions", []))
        else:
            self.clear_details()

    def clear_details(self):
        """يمسح جميع حقول عرض التفاصيل."""
        self.role_id_value.clear()
        self.role_name_value.clear()
        self.role_description_value.clear()
        self._clear_permissions_list()

    def _clear_permissions_list(self):
        """يمسح جميع عناصر مربعات الاختيار من قائمة الصلاحيات."""
        while self.permissions_content_layout.count():
            item = self.permissions_content_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def _populate_permissions_list(self, granted_permissions: list):
        """يعبئ قائمة الصلاحيات مع تحديد الصلاحيات الممنوحة للدور."""
        self._clear_permissions_list()

        granted_perm_ids = set()
        if isinstance(granted_permissions, list):
             for perm_item in granted_permissions:
                  if isinstance(perm_item, dict):
                       perm_id = perm_item.get("id")
                       if perm_id is not None:
                            granted_perm_ids.add(perm_id)
                  elif isinstance(perm_item, sqlite3.Row) or hasattr(perm_item, 'keys'):
                       try:
                            perm_id = perm_item['id']
                            if perm_id is not None:
                                granted_perm_ids.add(perm_id)
                       except (KeyError, IndexError):
                           pass


        module_permissions = {}
        if self.all_permissions:
             all_perms_dicts = [dict(p) if isinstance(p, sqlite3.Row) or hasattr(p, 'keys') else p for p in self.all_permissions]

             for perm in all_perms_dicts:
                 module_name = perm.get("module_name", "عام")
                 if module_name not in module_permissions:
                     module_permissions[module_name] = []
                 module_permissions[module_name].append(perm)

        for perm_group_name in sorted(module_permissions.keys()):
            group_label = QLabel(f"--- {perm_group_name} ---")
            font = group_label.font()
            font.setBold(True)
            group_label.setFont(font)
            group_label.setAlignment(Qt.AlignmentFlag.AlignRight)
            self.permissions_content_layout.addWidget(group_label)

            sorted_perms_in_group = sorted(
                module_permissions[perm_group_name],
                key=lambda x: x.get('description') if x.get('description') else x.get('permission_key', '')
            )

            for perm in sorted_perms_in_group:
                perm_id = perm.get('id')
                permission_key = perm.get('permission_key', '')
                description = perm.get('description', '')

                checkbox_text = description if description and description != permission_key else permission_key

                checkbox = QCheckBox(checkbox_text)
                if perm_id is not None:
                    checkbox.setProperty("permission_id", perm_id)
                    if perm_id in granted_perm_ids:
                        checkbox.setChecked(True)

                    checkbox.setEnabled(False) # جعل مربعات الاختيار للقراءة فقط
                    self.permissions_content_layout.addWidget(checkbox)
                else:
                    print(f"Warning: Permission with key '{permission_key}' has no ID. Skipping in details view.")

        self.permissions_content_layout.addStretch()


# ---------------------------------------------------------------------
# ويدجت إدارة الأدوار والصلاحيات الرئيسي (بدون تغيير)
# ---------------------------------------------------------------------
class RolesManagementWidget(QWidget):
    def __init__(self, auth_manager=None, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.current_user_id = SessionManager.get_current_user_id()

        self.setWindowTitle("إدارة الأدوار والصلاحيات")
        self.layout = QVBoxLayout(self)
        self.all_permissions_list = []

        self._setup_ui()
        self.load_roles_data()
        self._apply_permissions_to_ui()
        # تحميل الأدوار إذا كان لدى المستخدم صلاحية العرض
        if SessionManager.has_permission("roles.view"):
            self.load_roles_data()

    def _setup_ui(self):
        self.buttons_layout = QHBoxLayout()
        self.add_role_button = QPushButton("إضافة دور جديد")
        self.add_role_button.clicked.connect(self.open_add_role_dialog)
        self.edit_role_button = QPushButton("تعديل الدور المحدد")
        self.edit_role_button.clicked.connect(self.open_edit_role_dialog)
        self.delete_role_button = QPushButton("حذف الدور المحدد")
        self.delete_role_button.clicked.connect(self.delete_selected_role)

        self.buttons_layout.addWidget(self.add_role_button)
        self.buttons_layout.addWidget(self.edit_role_button)
        self.buttons_layout.addWidget(self.delete_role_button)
        self.layout.addLayout(self.buttons_layout)

        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.layout.addWidget(self.main_splitter)

        self.roles_table_widget = QWidget()
        self.roles_table_layout = QVBoxLayout(self.roles_table_widget)
        self.roles_table_layout.setContentsMargins(0, 0, 0, 0)

        self.roles_table = QTableWidget()
        self.roles_table.setColumnCount(3)
        self.roles_table.setHorizontalHeaderLabels(["المعرف", "اسم الدور", "الوصف"])
        self.roles_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.roles_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.roles_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.roles_table.itemSelectionChanged.connect(self.enable_buttons_on_selection)
        self.roles_table.itemSelectionChanged.connect(self.display_selected_role_details)

        header = self.roles_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)


        self.roles_table_layout.addWidget(self.roles_table)
        self.main_splitter.addWidget(self.roles_table_widget)

        self.role_details_permissions_widget = RoleDetailsPermissionsWidget(auth_manager=self.auth_manager, parent=self)
        self.main_splitter.addWidget(self.role_details_permissions_widget)

        self.main_splitter.setSizes([500, 400])
        self.main_splitter.setStretchFactor(0, 1)
        self.main_splitter.setStretchFactor(1, 1)


        self.role_details_permissions_widget.hide()

        self.enable_buttons_on_selection()
        self._load_all_permissions()

    def _load_all_permissions(self):
        """يجلب جميع الصلاحيات المتاحة من AuthManager."""
        try:
            permissions = self.auth_manager.get_all_permissions()
            if permissions:
                self.all_permissions_list = [dict(p) if isinstance(p, sqlite3.Row) or hasattr(p, 'keys') else p for p in permissions]
            else:
                self.all_permissions_list = []
                print("Warning: No permissions found in the system.")
        except Exception as e:
            print(f"Error loading all permissions: {e}")
            self.all_permissions_list = []
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة الصلاحيات المتاحة: {e}")


    def _apply_permissions_to_ui(self):
        """تطبيق صلاحيات المستخدم الحالي على عناصر واجهة إدارة الأدوار."""
        can_view = SessionManager.has_permission("roles.view")
        can_manage = SessionManager.has_permission("roles.manage")
        can_create = SessionManager.has_permission("roles.create")
        can_edit = SessionManager.has_permission("roles.edit")
        can_delete = SessionManager.has_permission("roles.delete")
        
        self.setEnabled(can_view)
        
        if hasattr(self, 'add_role_button'):
            self.add_role_button.setEnabled(can_create or can_manage)
        if hasattr(self, 'edit_role_button'):
            # التعديل والحذف يعتمدان على التحديد أيضاً
            is_item_selected = bool(self.roles_table.selectedItems())
            self.edit_role_button.setEnabled(is_item_selected and (can_edit or can_manage))
            self.delete_role_button.setEnabled(is_item_selected and (can_delete or can_manage))
        
        if not can_view:
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض إدارة الأدوار.")


    def enable_buttons_on_selection(self):
        """تفعيل/تعطيل أزرار التعديل والحذف بناءً على تحديد صف في الجدول."""
        is_item_selected = bool(self.roles_table.selectedItems())
        can_edit = SessionManager.has_permission("roles.edit") or SessionManager.has_permission("roles.manage")
        can_delete = SessionManager.has_permission("roles.delete") or SessionManager.has_permission("roles.manage")
        
        self.edit_role_button.setEnabled(is_item_selected and can_edit)
        self.delete_role_button.setEnabled(is_item_selected and can_delete)


    def display_selected_role_details(self):
        """جلب وعرض تفاصيل الدور المحدد وصلاحياته في ويدجت التفاصيل وإظهارها."""
        role_id = self.get_selected_role_id()

        if role_id is not None:
            try:
                role_details_row = self.auth_manager.get_role_details(role_id)

                if role_details_row:
                    role_details = dict(role_details_row)

                    self.role_details_permissions_widget.display_role(role_details, self.all_permissions_list)

                    if self.role_details_permissions_widget.isHidden():
                         self.role_details_permissions_widget.show()

                    self.role_details_permissions_widget.setEnabled(SessionManager.has_permission("roles.view"))

                else:
                    self.role_details_permissions_widget.clear_details()
                    self.role_details_permissions_widget.hide()

            except Exception as e:
                 print(f"Error fetching role details for ID {role_id}: {e}")
                 self.role_details_permissions_widget.clear_details()
                 self.role_details_permissions_widget.hide()
                 QMessageBox.critical(self, "خطأ", f"فشل تحميل تفاصيل الدور: {e}")
                 self.roles_table.clearSelection()

        else:
            self.role_details_permissions_widget.clear_details()
            self.role_details_permissions_widget.hide()


    def load_roles_data(self):
        """تحميل بيانات الأدوار من AuthManager وعرضها في الجدول."""
        if not SessionManager.has_permission("roles.view"):
             self.roles_table.setRowCount(0)
             self.role_details_permissions_widget.clear_details()
             self.role_details_permissions_widget.hide()
             return

        self.roles_table.setRowCount(0)

        try:
            roles_rows = self.auth_manager.get_all_roles()
            if roles_rows:
                 roles = [dict(row) if isinstance(row, sqlite3.Row) or hasattr(row, 'keys') else row for row in roles_rows]
            else:
                 roles = []

            if roles:
                for row_idx, role_data in enumerate(roles):
                    self.roles_table.insertRow(row_idx)
                    self.roles_table.setItem(row_idx, 0, QTableWidgetItem(str(role_data.get("id", ""))))
                    self.roles_table.setItem(row_idx, 1, QTableWidgetItem(role_data.get("name", "")))
                    self.roles_table.setItem(row_idx, 2, QTableWidgetItem(role_data.get("description", "") or ""))

            self.roles_table.resizeColumnsToContents()
        except Exception as e:
             QMessageBox.critical(self, "خطأ في تحميل البيانات", f"فشل في تحميل بيانات الأدوار: {e}")
             print(f"Error loading roles data: {e}")
             self.roles_table.setRowCount(0)
             self.role_details_permissions_widget.clear_details()
             self.role_details_permissions_widget.hide()


    def get_selected_role_id(self):
        """الحصول على ID الدور المحدد في الجدول."""
        selected_rows = self.roles_table.selectionModel().selectedRows()
        if selected_rows:
            item = self.roles_table.item(selected_rows[0].row(), 0)
            if item and item.text().isdigit():
                 return int(item.text())
        return None

    def select_row_by_role_id(self, role_id_to_select):
        """تحديد الصف الذي يحتوي على role_id المحدد في الجدول."""
        if role_id_to_select is None:
            self.roles_table.clearSelection()
            return

        for row_idx in range(self.roles_table.rowCount()):
            item = self.roles_table.item(row_idx, 0)
            if item and item.text().isdigit() and int(item.text()) == role_id_to_select:
                self.roles_table.selectRow(row_idx)
                self.roles_table.scrollToItem(item)
                break


    def open_add_role_dialog(self):
        """فتح نافذة حوار لإضافة دور جديد."""
        if not (SessionManager.has_permission('roles.create') or SessionManager.has_permission('roles.manage')):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإضافة أدوار جديدة.")
             return

        dialog = RoleDialog(self.auth_manager, all_permissions=self.all_permissions_list, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_roles_data()


    def open_edit_role_dialog(self):
        """فتح نافذة حوار لتعديل الدور المحدد."""
        role_id = self.get_selected_role_id()
        if role_id is None:
            QMessageBox.warning(self, "خطأ", "يرجى تحديد دور لتعديله.")
            return

        if not (SessionManager.has_permission('roles.edit') or SessionManager.has_permission('roles.manage')):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل الأدوار.")
             return

        try:
            role_details_row = self.auth_manager.get_role_details(role_id)
            if role_details_row:
                role_details = dict(role_details_row)
            else:
                role_details = None

            if not role_details:
                QMessageBox.critical(self, "خطأ", "لم يتم العثور على تفاصيل الدور المحدد.")
                return

            dialog = RoleDialog(self.auth_manager, role_id=role_id, role_data=role_details, all_permissions=self.all_permissions_list, parent=self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.load_roles_data()
                self.select_row_by_role_id(role_id)


        except Exception as e:
             QMessageBox.critical(self, "خطأ في تحميل البيانات", f"فشل في تحميل تفاصيل الدور: {e}")
             print(f"Error loading role details: {e}")


    def delete_selected_role(self):
        """حذف الدور المحدد في الجدول."""
        role_id = self.get_selected_role_id()
        if role_id is None:
            QMessageBox.warning(self, "خطأ", "يرجى تحديد دور لحذفه.")
            return

        if not (SessionManager.has_permission('roles.delete') or SessionManager.has_permission('roles.manage')):
             QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحذف الأدوار.")
             return

        current_user_roles = SessionManager.get_current_user_details().get("roles_details", [])
        current_user_role_ids = [
             role.get("id") for role in current_user_roles
             if isinstance(role, dict) and role.get("id") is not None
             or (isinstance(role, sqlite3.Row) and role['id'] is not None)
        ]
        current_user_role_ids = [id for id in current_user_role_ids if id is not None]

        if role_id in current_user_role_ids:
             QMessageBox.warning(self, "خطأ", "لا يمكنك حذف دور تنتمي إليه حالياً.")
             return

        reply = QMessageBox.question(self, "تأكيد الحذف", "هل أنت متأكد أنك تريد حذف هذا الدور؟ سيؤدي هذا إلى إزالة الدور من جميع المستخدمين وإلغاء صلاحياته.",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                if self.auth_manager.delete_role(role_id, deleted_by_user_id=SessionManager.get_current_user_id()):
                    QMessageBox.information(self, "نجاح", "تم حذف الدور بنجاح.")
                    self.load_roles_data()
                    self.role_details_permissions_widget.clear_details()
                    self.role_details_permissions_widget.hide()
                else:
                    QMessageBox.critical(self, "فشل", "فشل حذف الدور. قد يكون الدور مستخدماً أو هناك خطأ ما.")
            except Exception as e:
                 QMessageBox.critical(self, "خطأ في قاعدة البيانات", f"حدث خطأ أثناء حذف الدور: {e}")
                 print(f"Error deleting role: {e}")


# ---------------------------------------------------------------------
# واجهة حوار إضافة/تعديل دور (مع مربعات تحديد مستقلة تماماً)
# ---------------------------------------------------------------------
class RoleDialog(QDialog):
    def __init__(self, auth_manager=None, role_id=None, role_data=None, all_permissions=None, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.role_id = role_id
        self.role_data = dict(role_data) if isinstance(role_data, sqlite3.Row) or hasattr(role_data, 'keys') else (role_data if role_data else {})
        self.current_user_id = SessionManager.get_current_user_id()
        self.all_permissions = all_permissions if all_permissions is not None else []

        self.setWindowTitle("إضافة دور جديد" if not self.role_id else "تعديل دور")
        self.setMinimumWidth(500)
        self.setMinimumHeight(600)

        layout = QVBoxLayout(self)

        form_group = QGroupBox("بيانات الدور")
        form_layout = QFormLayout(form_group)

        self.role_name_edit = QLineEdit(self.role_data.get("name", ""))
        self.description_edit = QLineEdit(self.role_data.get("description", "") or "")

        form_layout.addRow(QLabel("اسم الدور:*"), self.role_name_edit)
        form_layout.addRow(QLabel("الوصف:"), self.description_edit)

        layout.addWidget(form_group)

        permissions_group = QGroupBox("الصلاحيات الممنوحة لهذا الدور")
        permissions_layout = QVBoxLayout(permissions_group)

        self.permissions_tree = QTreeWidget(self)
        self.permissions_tree.setHeaderLabel("الوحدات والصلاحيات")
        self.permissions_tree.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.permissions_tree.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.permissions_tree.setStyleSheet("""
            QTreeView::item:selected {
                background-color: transparent;
                color: inherit;
            }
        """)
        
        permissions_layout.addWidget(self.permissions_tree)
        layout.addWidget(permissions_group)

        self._populate_permissions_tree()

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.accepted.connect(self.accept_dialog)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

        self.apply_permissions_to_ui()


    def _populate_permissions_tree(self):
        """يعبئ أداة الشجرة بالصلاحيات المتاحة مجمعة حسب الوحدة."""
        self.permissions_tree.clear()
        
        granted_perm_ids = set()
        if self.role_id and self.role_data.get("permissions"):
            granted_permissions = self.role_data.get("permissions", [])
            if isinstance(granted_permissions, list):
                 for perm_item in granted_permissions:
                      if isinstance(perm_item, dict):
                           perm_id = perm_item.get("id")
                           if perm_id is not None:
                                granted_perm_ids.add(perm_id)
                      elif isinstance(perm_item, sqlite3.Row) or hasattr(perm_item, 'keys'):
                           try:
                                perm_id = perm_item['id']
                                if perm_id is not None:
                                    granted_perm_ids.add(perm_id)
                           except (KeyError, IndexError):
                               pass

        module_permissions = {}
        if self.all_permissions:
            all_perms_dicts = [dict(p) if isinstance(p, sqlite3.Row) or hasattr(p, 'keys') else p for p in self.all_permissions]

            for perm in all_perms_dicts:
                module_name = perm.get("module_name", "عام")
                if module_name not in module_permissions:
                    module_permissions[module_name] = []
                module_permissions[module_name].append(perm)
        
        # --- بداية التعديل: حذف الربط التلقائي ---
        # لم نعد بحاجة لربط إشارة itemChanged
        # self.permissions_tree.itemChanged.connect(self.handle_item_changed)
        # --- نهاية التعديل ---
        
        for module_name in sorted(module_permissions.keys()):
            parent_item = QTreeWidgetItem(self.permissions_tree, [module_name])
            # --- بداية التعديل: جعل مربع الأب مستقلاً ---
            # تم حذف ItemIsAutoTristate
            parent_item.setFlags(parent_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            # --- نهاية التعديل ---
            
            # ملاحظة: يمكنك تحديد حالة الأب بناءً على الأبناء إذا أردت، لكن لن يتم ربطه تلقائياً
            # parent_item.setCheckState(0, Qt.CheckState.Unchecked)

            sorted_perms_in_group = sorted(
                module_permissions[module_name],
                key=lambda x: x.get('description') if x.get('description') else x.get('permission_key', '')
            )
            
            all_children_checked = True
            for perm in sorted_perms_in_group:
                perm_id = perm.get('id')
                permission_key = perm.get('permission_key', '')
                description = perm.get('description', '')

                child_text = description if description and description != permission_key else permission_key
                
                child_item = QTreeWidgetItem(parent_item, [child_text])
                child_item.setFlags(child_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                child_item.setData(0, Qt.ItemDataRole.UserRole, perm_id)

                if perm_id in granted_perm_ids:
                    child_item.setCheckState(0, Qt.CheckState.Checked)
                else:
                    # إذا كان هناك ابن واحد غير محدد، فالأب ليس محدداً بالكامل
                    all_children_checked = False
                    child_item.setCheckState(0, Qt.CheckState.Unchecked)

            # تحديد حالة مربع الأب بناء على حالة الأبناء عند التحميل فقط
            if all_children_checked and sorted_perms_in_group:
                 parent_item.setCheckState(0, Qt.CheckState.Checked)
            else:
                 parent_item.setCheckState(0, Qt.CheckState.Unchecked)

    # --- بداية التعديل: حذف الدالة المسؤولة عن الربط التلقائي ---
    # def handle_item_changed(self, item, column):
    #     ...
    # --- نهاية التعديل ---


    def apply_permissions_to_ui(self):
        """تطبيق صلاحيات المستخدم الحالي على عناصر واجهة حوار الدور."""
        can_manage_roles = SessionManager.has_permission("roles.manage")

        self.role_name_edit.setEnabled(can_manage_roles)
        self.description_edit.setEnabled(can_manage_roles)
        self.permissions_tree.setEnabled(can_manage_roles)
        self.button_box.button(QDialogButtonBox.StandardButton.Save).setEnabled(can_manage_roles)


    def accept_dialog(self):
        """يتم استدعاؤها عند النقر على زر الحفظ في الحوار."""
        role_name = self.role_name_edit.text().strip()
        description = self.description_edit.text().strip() or None

        if not role_name:
            QMessageBox.warning(self, "بيانات ناقصة", "اسم الدور مطلوب.")
            self.role_name_edit.setFocus()
            return

        if not SessionManager.has_permission("roles.manage"):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحفظ التغييرات على الأدوار."); return

        selected_permission_ids = []
        if SessionManager.has_permission("roles.manage"):
            iterator = QTreeWidgetItemIterator(self.permissions_tree)
            while iterator.value():
                item = iterator.value()
                # الآن نجمع كل الصلاحيات المحددة، سواء كانت أب أم ابن
                # طالما أنها تحتوي على ID صلاحية
                if item.checkState(0) == Qt.CheckState.Checked:
                    perm_id = item.data(0, Qt.ItemDataRole.UserRole)
                    if perm_id is not None:
                        selected_permission_ids.append(perm_id)
                iterator += 1
        
        # إضافة منطق للتعامل مع تحديد الأب
        # إذا تم تحديد الأب، يجب إضافة كل صلاحيات الأبناء
        final_selected_ids = set(selected_permission_ids)
        iterator = QTreeWidgetItemIterator(self.permissions_tree)
        while iterator.value():
            item = iterator.value()
            # إذا كان العنصر أباً وتم تحديده
            if item.parent() is None and item.checkState(0) == Qt.CheckState.Checked:
                for i in range(item.childCount()):
                    child = item.child(i)
                    perm_id = child.data(0, Qt.ItemDataRole.UserRole)
                    if perm_id is not None:
                        final_selected_ids.add(perm_id)
            iterator += 1

        try:
            if self.role_id:
                success = self.auth_manager.update_role(self.role_id, role_name, description, updated_by_user_id=self.current_user_id)

                if success:
                    if SessionManager.has_permission("roles.manage"):
                        existing_perm_ids = []
                        original_granted_permissions = self.role_data.get("permissions", [])
                        if isinstance(original_granted_permissions, list):
                             for perm_item in original_granted_permissions:
                                  if isinstance(perm_item, dict):
                                       perm_id = perm_item.get("id")
                                       if perm_id is not None:
                                            existing_perm_ids.append(perm_id)
                                  elif isinstance(perm_item, sqlite3.Row) or hasattr(perm_item, 'keys'):
                                       try:
                                            perm_id = perm_item['id']
                                            if perm_id is not None:
                                                 existing_perm_ids.append(perm_id)
                                       except (KeyError, IndexError):
                                            pass
                        existing_perm_ids = [id for id in existing_perm_ids if id is not None]


                        for perm_id_to_revoke in set(existing_perm_ids) - final_selected_ids:
                            self.auth_manager.revoke_permission_from_role(self.role_id, perm_id_to_revoke, revoker_user_id=self.current_user_id)

                        for perm_id_to_assign in final_selected_ids - set(existing_perm_ids):
                            self.auth_manager.assign_permission_to_role(self.role_id, perm_id_to_assign, assigner_user_id=self.current_user_id)

                    QMessageBox.information(self, "نجاح", "تم تحديث الدور وصلاحياته بنجاح.")
                    self.accept()
                else:
                    QMessageBox.critical(self, "فشل", "فشل تحديث الدور.")

            else: # حالة إضافة دور جديد
                new_role_id = self.auth_manager.create_role(role_name, description, created_by_user_id=self.current_user_id)

                if new_role_id:
                    if SessionManager.has_permission("roles.manage"):
                        for perm_id in final_selected_ids:
                            self.auth_manager.assign_permission_to_role(new_role_id, perm_id, assigner_user_id=self.current_user_id)

                    QMessageBox.information(self, "نجاح", "تم إنشاء الدور وتعيين صلاحياته بنجاح.")
                    self.accept()
                else:
                    QMessageBox.critical(self, "فشل", "فشل إنشاء الدور. قد يكون اسم الدور موجوداً بالفعل أو هناك خطأ ما.")

        except Exception as e:
             QMessageBox.critical(self, "خطأ في قاعدة البيانات", f"حدث خطأ أثناء حفظ الدور: {e}")
             print(f"Error saving role: {e}")


# ---------------------------------------------------------------------
# قسم التشغيل التجريبي المباشر (بدون تغيير)
# ---------------------------------------------------------------------

if __name__ == '__main__':
    import sys
    from PyQt6.QtWidgets import QApplication, QTreeWidgetItemIterator
    from core.db_manager import DBManager
    from core.auth_manager import AuthManager
    from core.session_manager import SessionManager

    app = QApplication(sys.argv)

    db_manager_instance = DBManager()
    auth_manager_instance = AuthManager()

    test_user_id = 1
    test_user_details_row = auth_manager_instance.get_user_details(test_user_id)
    test_user_details = {}
    if test_user_details_row:
         test_user_details = dict(test_user_details_row)
         roles_from_details = test_user_details.get('roles', [])
         if isinstance(roles_from_details, list):
              test_user_details['roles_details'] = [dict(r) if isinstance(r, sqlite3.Row) or hasattr(r, 'keys') else r for r in roles_from_details]
         else:
              test_user_details['roles_details'] = []


    if test_user_details:
        SessionManager.initialize(auth_manager_instance)
        SessionManager.login(
            user_id=test_user_details.get('id'),
            username=test_user_details.get('username'),
            full_name=test_user_details.get('full_name'),
            roles_details=test_user_details.get('roles_details', [])
        )
        print(f"Test Mode: Logged in user ID: {SessionManager.get_current_user_id()}")
        print(f"Test Mode: User has 'roles.manage' permission? {SessionManager.has_permission('roles.manage')}")
        print(f"Test Mode: User has 'roles.view' permission? {SessionManager.has_permission('roles.view')}")
    else:
        print(f"Test Mode: Could not find test user with ID {test_user_id}. Cannot test permissions.")

    roles_widget = RolesManagementWidget(auth_manager=auth_manager_instance)
    roles_widget.setWindowTitle("إدارة الأدوار والصلاحيات (عرض شجري بصلاحيات مستقلة)")
    roles_widget.resize(700, 650)
    roles_widget.show()

    sys.exit(app.exec())