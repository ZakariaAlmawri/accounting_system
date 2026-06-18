# accounting_system/ui/customers_suppliers/customer_category_widget.py

import sys
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QGroupBox,
    QAbstractItemView, QTextEdit, QHeaderView, QApplication,
    QDialog, QDialogButtonBox, QToolBar # الإضافات الجديدة
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize # إضافة QSize
from PyQt6.QtGui import QIcon, QAction # إضافة QAction

# افترض أن CustomerCategoryManager موجود في هذا المسار
from modules.customers_suppliers.customer_category_manager import CustomerCategoryManager
from core.session_manager import SessionManager
import sys
import os

def resource_path(relative_path):
    """
    Get absolute path to resource, works for dev and for PyInstaller.
    """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        # Not running in a bundle, so the path is relative to the script
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

class CustomerCategoryDialog(QDialog):
    """
    نافذة منبثقة لإضافة أو تعديل فئة عميل.
    """
    def __init__(self, manager, category_id=None, parent_widget=None):
        super().__init__(parent_widget)
        self.manager = manager
        self.category_id = category_id
        self.user_id = SessionManager.get_current_user_id()

        self.is_new = (self.category_id is None)
        self.setWindowTitle("إضافة فئة عميل جديدة" if self.is_new else "تعديل فئة العميل")
        self.setMinimumWidth(350)

        self.init_ui()
        if not self.is_new:
            self._load_category_data()

    def init_ui(self):
        layout = QVBoxLayout(self)

        form_group = QGroupBox("بيانات فئة العميل")
        form_layout = QFormLayout(form_group)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form_layout.setHorizontalSpacing(15)
        form_layout.setVerticalSpacing(10)

        self.name_input = QLineEdit()
        self.name_input.setMaxLength(100)
        form_layout.addRow("اسم الفئة*:", self.name_input)

        self.description_input = QTextEdit()
        self.description_input.setFixedHeight(80)
        form_layout.addRow("الوصف:", self.description_input)

        layout.addWidget(form_group)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ")
        self.button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        self.button_box.accepted.connect(self.accept_data)
        self.button_box.rejected.connect(self.reject)

        layout.addWidget(self.button_box)

    def _load_category_data(self):
        if self.category_id:
            try:
                # 1. استلام البيانات من قاعدة البيانات كـ sqlite3.Row
                category_details_row = self.manager.get_customer_category_details(self.category_id)
                
                if category_details_row:
                    # 2. [الحل] تحويل الكائن إلى قاموس (dict) قبل استخدامه
                    category_details = dict(category_details_row)
                    
                    # 3. الآن يمكن الوصول إلى الحقول بأمان
                    self.name_input.setText(category_details.get('name', '')) # استخدام .get لمزيد من الأمان
                    self.description_input.setPlainText(category_details.get('description', ''))
                else:
                    QMessageBox.warning(self, "خطأ", f"لم يتم العثور على تفاصيل الفئة بالمعرّف {self.category_id}.")
                    self.reject()
            except Exception as e:
                print(f"Error loading customer category details for dialog: {e}")
                # رسالة الخطأ هذه هي التي ظهرت في الصورة التي أرسلتها
                QMessageBox.critical(self, "خطأ", f"فشل في تحميل بيانات الفئة للتعديل: {e}")
                self.reject()


    def accept_data(self):
        name = self.name_input.text().strip()
        description = self.description_input.toPlainText().strip()

        if not name:
            QMessageBox.warning(self, "بيانات ناقصة", "اسم فئة العميل مطلوب.")
            self.name_input.setFocus()
            return

        if self.user_id is None:
             QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
             return

        try:
            if self.is_new:
                # created_by_user_id غير مستخدم في الدالة الوهمية للمدير
                category_id, message = self.manager.add_customer_category(name, description if description else None)
                if category_id:
                    QMessageBox.information(self, "نجاح", message)
                    self.accept()
                else:
                    QMessageBox.critical(self, "فشل الحفظ", message)
            else:
                # updated_by_user_id غير مستخدم في الدالة الوهمية للمدير
                success, message = self.manager.update_customer_category(
                    self.category_id,
                    name,
                    description if description else None
                )
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.accept()
                else:
                    QMessageBox.critical(self, "فشل التحديث", message)
        except Exception as e:
            print(f"Error saving customer category from dialog: {e}")
            QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حفظ فئة العميل: {e}")


class CustomerCategoryWidget(QWidget):
    category_changed = pyqtSignal()

    # تحديث الصلاحيات لتكون خاصة بفئات العملاء
    PERMISSION_VIEW = "settings.customercategories.view"
    PERMISSION_MANAGE = "settings.customercategories.manage"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = SessionManager.get_current_user_id()
        if self.user_id is None:
             QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
             # يمكن تعطيل الويدجت هنا إذا كان user_id ضروريًا للتهيئة

        self.manager = CustomerCategoryManager()
        self.init_ui()
        self._apply_permissions() # تطبيق الصلاحيات بعد تهيئة الواجهة
        self.load_categories_data()
        self.setMinimumSize(800, 500) # تعديل الحجم الأدنى

    def init_ui(self):
        self.setWindowTitle("إدارة فئات العملاء")
        main_layout = QVBoxLayout(self) # تغيير إلى QVBoxLayout
        main_layout.setContentsMargins(5, 5, 5, 5)

        # --- شريط الأدوات ---
        self.toolbar = QToolBar("إجراءات فئات العملاء")
        self.toolbar.setIconSize(QSize(24, 24))
        main_layout.addWidget(self.toolbar)

        self.add_action = QAction(QIcon.fromTheme("list-add", QIcon(resource_path("assets/icons/add.png"))), "إضافة فئة جديدة", self)
        self.add_action.triggered.connect(self._open_add_category_dialog)
        self.toolbar.addAction(self.add_action)

        self.edit_action = QAction(QIcon.fromTheme("document-edit", QIcon(resource_path("assets/icons/edit.png"))), "تعديل الفئة المحددة", self)
        self.edit_action.triggered.connect(self._open_edit_category_dialog)
        self.edit_action.setEnabled(False)
        self.toolbar.addAction(self.edit_action)

        self.delete_action = QAction(QIcon.fromTheme("edit-delete", QIcon(resource_path("assets/icons/delete.png"))), "حذف الفئة المحددة", self)
        self.delete_action.triggered.connect(self._delete_selected_category_from_toolbar) # اسم دالة جديد
        self.delete_action.setEnabled(False)
        self.toolbar.addAction(self.delete_action)

        self.toolbar.addSeparator()

        self.refresh_action = QAction(QIcon.fromTheme("view-refresh", QIcon(resource_path("assets/icons/refresh.png"))), "تحديث القائمة", self)
        self.refresh_action.triggered.connect(self.load_categories_data)
        self.toolbar.addAction(self.refresh_action)

        # --- جدول الفئات ---
        self.categories_table = QTableWidget()
        self.categories_table.setObjectName("categoriesTable")
        self.categories_table.setColumnCount(3) # ID, Name, Description
        self.categories_table.setHorizontalHeaderLabels(["ID", "اسم الفئة", "الوصف"])
        self.categories_table.setColumnHidden(0, True)
        self.categories_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.categories_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.categories_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.categories_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.categories_table.setAlternatingRowColors(True)

        self.categories_table.itemSelectionChanged.connect(self._update_toolbar_buttons_state)
        self.categories_table.doubleClicked.connect(self._handle_table_double_click)

        main_layout.addWidget(self.categories_table, 1)


    def _apply_permissions(self):
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)

        self.add_action.setEnabled(can_manage)
        self.edit_action.setVisible(can_manage) # إخفاء إذا لم يكن هناك صلاحية
        self.delete_action.setVisible(can_manage) # إخفاء إذا لم يكن هناك صلاحية
        
        self.categories_table.setEnabled(can_view)
        self.refresh_action.setEnabled(can_view)

        if not can_view:
            self.categories_table.setRowCount(0)
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض فئات العملاء.")
        
        self._update_toolbar_buttons_state() # تحديث أولي للأزرار

    def _update_toolbar_buttons_state(self):
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        has_selection = len(self.categories_table.selectedItems()) > 0

        self.edit_action.setEnabled(can_manage and has_selection)
        self.delete_action.setEnabled(can_manage and has_selection)

    def load_categories_data(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW):
            self.categories_table.setRowCount(0)
            return

        self.categories_table.setRowCount(0)
        self.categories_table.setSortingEnabled(False)
        try:
            categories_data = self.manager.get_all_customer_categories()
            if not categories_data:
                return

            for row_idx, category in enumerate(categories_data):
                self.categories_table.insertRow(row_idx)
                self.categories_table.setItem(row_idx, 0, QTableWidgetItem(str(category['id'])))
                self.categories_table.setItem(row_idx, 1, QTableWidgetItem(category['name']))
                self.categories_table.setItem(row_idx, 2, QTableWidgetItem(category['description']))
        except Exception as e:
            print(f"Error loading categories table: {e}")
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة فئات العملاء: {e}")

        self.categories_table.setSortingEnabled(True)
        self._update_toolbar_buttons_state()

    def _open_add_category_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء فئة عميل جديدة.")
            return

        dialog = CustomerCategoryDialog(manager=self.manager, parent_widget=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_categories_data()
            self.category_changed.emit()

    def _handle_table_double_click(self, model_index):
        if model_index.isValid() and SessionManager.has_permission(self.PERMISSION_MANAGE):
            self._open_edit_category_dialog()
        elif not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.information(self, "معلومات الفئة", "ليس لديك صلاحية لتعديل هذه الفئة.")


    def _open_edit_category_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل فئات العملاء.")
            return

        selected_rows = self.categories_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.information(self, "تنبيه", "الرجاء تحديد فئة لتعديلها.")
            return

        selected_row_index = selected_rows[0].row()
        category_id_item = self.categories_table.item(selected_row_index, 0)

        if not category_id_item or not category_id_item.text():
            QMessageBox.warning(self, "خطأ", "لا يمكن قراءة معرّف الفئة المحدد.")
            return

        try:
            category_id = int(category_id_item.text())
        except ValueError:
            QMessageBox.critical(self, "خطأ", "معرّف الفئة غير صالح.")
            return

        dialog = CustomerCategoryDialog(manager=self.manager, category_id=category_id, parent_widget=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_categories_data()
            self.category_changed.emit()

    def _delete_selected_category_from_toolbar(self): # اسم جديد للدالة لتجنب التعارض
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحذف فئات العملاء.")
            return

        selected_rows = self.categories_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "لم يتم اختيار فئة", "الرجاء اختيار فئة من القائمة لحذفها.")
            return

        selected_row_index = selected_rows[0].row()
        category_id_item = self.categories_table.item(selected_row_index, 0)
        category_name_item = self.categories_table.item(selected_row_index, 1)

        if not category_id_item or not category_id_item.text():
             QMessageBox.warning(self, "خطأ", "لا يمكن قراءة معرّف الفئة المحددة.")
             return

        try:
            category_id = int(category_id_item.text())
            category_name = category_name_item.text() if category_name_item else "غير متوفر"
        except ValueError:
             QMessageBox.critical(self, "خطأ", "معرّف الفئة المحدد غير صالح.")
             return


        confirm_message = f"هل أنت متأكد من رغبتك في حذف فئة العميل '{category_name}' (ID: {category_id})؟\n" \
                          "ملاحظة: لا يمكن حذف الفئة إذا كانت مستخدمة من قبل عميل واحد على الأقل."

        reply = QMessageBox.question(self, "تأكيد حذف فئة العميل",
                                     confirm_message,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)

        if reply == QMessageBox.StandardButton.Yes:
            try:
                 success, message = self.manager.delete_customer_category(category_id)
                 if success:
                     QMessageBox.information(self, "نجاح", message)
                     self.load_categories_data()
                     self.category_changed.emit()
                 else:
                     QMessageBox.critical(self, "فشل في الحذف", message)
            except Exception as e:
                 print(f"Error deleting customer category: {e}")
                 QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حذف فئة العميل: {e}")
        
        self._update_toolbar_buttons_state()


# --- Dummy Managers for testing (similar to original but ensure method names match widget calls) ---
if __name__ == '__main__':
    app = QApplication(sys.argv)

    # Dummy SessionManager for testing
    class SessionManager:
        _current_user = None
        _permissions = {}

        @staticmethod
        def login(user_id, username, full_name, roles_details=None):
            SessionManager._current_user = {"id": user_id, "username": username, "full_name": full_name}
            SessionManager._permissions.clear()
            if roles_details:
                 for role in roles_details:
                     for perm_detail in role.get('permissions', []):
                        # التعامل مع كل من السلاسل والقواميس لتحديد الصلاحيات
                        if isinstance(perm_detail, dict) and 'permission_key' in perm_detail:
                            perm_key = perm_detail['permission_key']
                            SessionManager._permissions[perm_key] = True
                        elif isinstance(perm_detail, str): # إذا كانت الصلاحية مجرد سلسلة نصية
                            SessionManager._permissions[perm_detail] = True


        @staticmethod
        def get_current_user_id(): return SessionManager._current_user["id"] if SessionManager._current_user else None
        
        @staticmethod
        def get_current_user_details(): return SessionManager._current_user
        
        @staticmethod
        def has_permission(permission_key):
            # print(f"[Mock SessionManager] Checking permission: {permission_key} -> {SessionManager._permissions.get(permission_key, False)}")
            # تغيير القيمة الافتراضية إلى True لتسهيل اختبار الواجهة
            return SessionManager._permissions.get(permission_key, True) 
        
        @staticmethod
        def logout(): SessionManager._current_user = None; SessionManager._permissions.clear()

    # Dummy CustomerCategoryManager for testing
    class CustomerCategoryManager:
        def __init__(self):
            self._categories_data = [
                {'id': 1, 'name': 'عام', 'description': 'فئة العملاء العامة'},
                {'id': 2, 'name': 'تجزئة', 'description': 'عملاء البيع بالتجزئة'},
                {'id': 3, 'name': 'جملة', 'description': 'عملاء البيع بالجملة'},
            ]
            self._next_id = 4
            # محاكاة استخدام الفئات من قبل العملاء (لأغراض اختبار الحذف)
            self._category_usage = {1: True, 2: False, 3: True} # الفئة 1 و 3 مستخدمة

        def get_all_customer_categories(self):
             # print("[Mock CustomerCategoryManager] Fetching all customer categories...")
             return [c.copy() for c in self._categories_data]

        def get_customer_category_details(self, category_id):
             # print(f"[Mock CustomerCategoryManager] Getting details for Category ID: {category_id}")
             return next((c.copy() for c in self._categories_data if c['id'] == category_id), None)

        def add_customer_category(self, name, description=None): # user_id غير مستخدم في المحاكاة
            # print(f"[Mock CustomerCategoryManager] Adding category: {name}, Desc: {description}")
            if not name: return None, "اسم الفئة مطلوب (محاكاة)."
            if any(c['name'].lower() == name.lower() for c in self._categories_data):
                 return None, f"فئة العميل '{name}' موجودة بالفعل (محاكاة)."

            new_id = self._next_id
            self._next_id += 1
            new_category = {'id': new_id, 'name': name, 'description': description if description else ''}
            self._categories_data.append(new_category)
            self._category_usage[new_id] = False # الفئة الجديدة غير مستخدمة مبدئيًا
            return new_id, f"تمت إضافة فئة العميل '{name}' بنجاح (محاكاة)."

        def update_customer_category(self, category_id, name, description=None): # user_id غير مستخدم
             # print(f"[Mock CustomerCategoryManager] Updating category {category_id}: {name}, Desc: {description}")
             category_to_update = next((c for c in self._categories_data if c['id'] == category_id), None)
             if not category_to_update: return False, f"فئة العميل برقم {category_id} غير موجودة (محاكاة)."
             if not name: return False, "اسم الفئة مطلوب للتحديث (محاكاة)."
             # تحقق من الاسم الفريد باستثناء الفئة الحالية
             if any(c['name'].lower() == name.lower() for c in self._categories_data if c['id'] != category_id):
                 return False, f"فئة العميل '{name}' موجودة بالفعل (محاكاة)."

             category_to_update.update({'name': name, 'description': description if description else ''})
             return True, f"تم تحديث فئة العميل برقم {category_id} بنجاح (محاكاة)."

        def delete_customer_category(self, category_id): # user_id غير مستخدم
            # print(f"[Mock CustomerCategoryManager] Deleting category {category_id}")
            if self._category_usage.get(category_id, False): # التحقق من الاستخدام
                 return False, "لا يمكن حذف الفئة لأنها مستخدمة من قبل عميل واحد على الأقل (محاكاة)."

            initial_count = len(self._categories_data)
            self._categories_data = [c for c in self._categories_data if c['id'] != category_id]
            if len(self._categories_data) < initial_count:
                 if category_id in self._category_usage: # إزالة من تتبع الاستخدام
                     del self._category_usage[category_id]
                 return True, f"تم حذف فئة العميل برقم {category_id} بنجاح (محاكاة)."
            return False, f"فشل حذف فئة العميل برقم {category_id} (غير موجود في المحاكاة)."
    # --- End Dummy Managers ---

    # محاكاة تسجيل الدخول مع صلاحيات معينة
    SessionManager.login(1, "test_cust_cat_user", "مدير فئات العملاء", roles_details=[
        {"role_name": "Customer Category Manager", "permissions": [
            CustomerCategoryWidget.PERMISSION_VIEW, # استخدام الثوابت المحدثة
            CustomerCategoryWidget.PERMISSION_MANAGE,
        ]}
    ])

    # لتجربة صلاحية العرض فقط:
    # SessionManager.login(2, "view_only_user", "عارض فئات العملاء", roles_details=[
    #     {"role_name": "Customer Category Viewer", "permissions": [
    #         CustomerCategoryWidget.PERMISSION_VIEW,
    #     ]}
    # ])

    # لتجربة عدم وجود صلاحيات:
    # SessionManager.login(3, "no_access_user", "مستخدم بلا صلاحيات", roles_details=[
    #     {"role_name": "Guest", "permissions": []}
    # ])

    category_widget_instance = CustomerCategoryWidget()
    category_widget_instance.show()
    sys.exit(app.exec())