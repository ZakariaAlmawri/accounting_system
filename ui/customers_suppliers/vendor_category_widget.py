# accounting_system/ui/vendors_suppliers/vendor_category_widget.py

import sys
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QGroupBox,
    QAbstractItemView, QTextEdit, QHeaderView, QApplication,
    QDialog, QDialogButtonBox, QToolBar
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QIcon, QAction

# افترض أن VendorCategoryManager موجود في هذا المسار
from modules.customers_suppliers.vendor_category_manager import VendorCategoryManager
from core.session_manager import SessionManager # افترض وجوده لإدارة الجلسات والصلاحيات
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

class VendorCategoryDialog(QDialog):
    """
    نافذة منبثقة لإضافة أو تعديل فئة مورد.
    """
    def __init__(self, manager, category_id=None, parent_widget=None):
        super().__init__(parent_widget)
        self.manager = manager
        self.category_id = category_id
        self.user_id = SessionManager.get_current_user_id() # للحفظ المستقبلي لمن قام بالعملية

        self.is_new = (self.category_id is None)
        self.setWindowTitle("إضافة فئة مورد جديدة" if self.is_new else "تعديل فئة المورد")
        self.setMinimumWidth(350)

        self.init_ui()
        if not self.is_new:
            self._load_category_data()

    def init_ui(self):
        layout = QVBoxLayout(self)

        form_group = QGroupBox("بيانات فئة المورد")
        form_layout = QFormLayout(form_group)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form_layout.setHorizontalSpacing(15)
        form_layout.setVerticalSpacing(10)

        self.name_input = QLineEdit()
        self.name_input.setMaxLength(100)
        form_layout.addRow("اسم فئة المورد*:", self.name_input)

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
                category_details = self.manager.get_vendor_category_details(self.category_id)
                if category_details:
                    self.name_input.setText(category_details['name'])
                    self.description_input.setPlainText(category_details['description']) # استخدام .get للأمان
                else:
                    QMessageBox.warning(self, "خطأ", f"لم يتم العثور على تفاصيل فئة المورد بالمعرّف {self.category_id}.")
                    self.reject() # أغلق النافذة إذا لم يتم العثور على البيانات
            except Exception as e:
                print(f"Error loading vendor category details for dialog: {e}")
                QMessageBox.critical(self, "خطأ", f"فشل في تحميل بيانات فئة المورد للتعديل: {e}")
                self.reject()

    def accept_data(self):
        name = self.name_input.text().strip()
        description = self.description_input.toPlainText().strip()

        if not name:
            QMessageBox.warning(self, "بيانات ناقصة", "اسم فئة المورد مطلوب.")
            self.name_input.setFocus()
            return

        if self.user_id is None:
             QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
             return

        try:
            if self.is_new:
                # user_id يمكن تمريره إلى الدالة إذا كانت تتطلبه في VendorCategoryManager
                category_id, message = self.manager.add_vendor_category(name, description if description else None)
                if category_id:
                    QMessageBox.information(self, "نجاح", message)
                    self.accept()
                else:
                    QMessageBox.critical(self, "فشل الحفظ", message)
            else:
                # user_id يمكن تمريره إلى الدالة إذا كانت تتطلبه في VendorCategoryManager
                success, message = self.manager.update_vendor_category(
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
            print(f"Error saving vendor category from dialog: {e}")
            QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حفظ فئة المورد: {e}")


class VendorCategoryWidget(QWidget):
    category_changed = pyqtSignal() # إشارة لإعلام التغييرات

    # تحديد صلاحيات خاصة بفئات الموردين
    PERMISSION_VIEW = "settings.vendorcategories.view"
    PERMISSION_MANAGE = "settings.vendorcategories.manage"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = SessionManager.get_current_user_id()
        if self.user_id is None:
             # يمكن إظهار رسالة أو تعطيل الويدجت إذا لم يكن هناك مستخدم مسجل
             QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
             # قد ترغب في تعطيل الويدجت هنا
             # self.setEnabled(False)

        self.manager = VendorCategoryManager() # استخدام مدير فئات الموردين
        self.init_ui()
        self._apply_permissions()
        self.load_categories_data()
        self.setMinimumSize(800, 500)

    def init_ui(self):
        self.setWindowTitle("إدارة فئات الموردين")
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)

        # --- شريط الأدوات ---
        self.toolbar = QToolBar("إجراءات فئات الموردين")
        self.toolbar.setIconSize(QSize(24, 24))
        main_layout.addWidget(self.toolbar)

        # أيقونات افتراضية إذا لم تكن assets/icons متوفرة أو قم بتحديد مسارها الصحيح
        self.add_action = QAction(QIcon.fromTheme("list-add", QIcon(resource_path("assets/icons/add.png"))), "إضافة فئة جديدة", self)
        self.add_action.triggered.connect(self._open_add_category_dialog)
        self.toolbar.addAction(self.add_action)

        self.edit_action = QAction(QIcon.fromTheme("document-edit", QIcon(resource_path("assets/icons/edit.png"))), "تعديل الفئة المحددة", self)
        self.edit_action.triggered.connect(self._open_edit_category_dialog)
        self.edit_action.setEnabled(False) # يتم تفعيله عند اختيار صف
        self.toolbar.addAction(self.edit_action)

        self.delete_action = QAction(QIcon.fromTheme("edit-delete", QIcon(resource_path("assets/icons/delete.png"))), "حذف الفئة المحددة", self)
        self.delete_action.triggered.connect(self._delete_selected_category)
        self.delete_action.setEnabled(False) # يتم تفعيله عند اختيار صف
        self.toolbar.addAction(self.delete_action)

        self.toolbar.addSeparator()

        self.refresh_action = QAction(QIcon.fromTheme("view-refresh", QIcon(resource_path("assets/icons/refresh.png"))), "تحديث القائمة", self)
        self.refresh_action.triggered.connect(self.load_categories_data)
        self.toolbar.addAction(self.refresh_action)

        # --- جدول الفئات ---
        self.categories_table = QTableWidget()
        self.categories_table.setObjectName("vendorCategoriesTable") # اسم كائن مميز
        self.categories_table.setColumnCount(3) # ID, Name, Description
        self.categories_table.setHorizontalHeaderLabels(["ID", "اسم فئة المورد", "الوصف"])
        self.categories_table.setColumnHidden(0, True) # إخفاء عمود الـ ID
        self.categories_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.categories_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.categories_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers) # منع التعديل المباشر
        self.categories_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch) # توزيع الأعمدة
        self.categories_table.setAlternatingRowColors(True) # ألوان متبادلة للصفوف

        # ربط تغيير تحديد الصف بتحديث حالة أزرار شريط الأدوات
        self.categories_table.itemSelectionChanged.connect(self._update_toolbar_buttons_state)
        # ربط النقر المزدوج بفتح نافذة التعديل
        self.categories_table.doubleClicked.connect(self._handle_table_double_click)

        main_layout.addWidget(self.categories_table, 1) # الرقم 1 يعطي الجدول مساحة أكبر للتمدد


    def _apply_permissions(self):
        """
        يطبق الصلاحيات على عناصر الواجهة بناءً على صلاحيات المستخدم الحالي.
        """
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)

        self.add_action.setEnabled(can_manage)
        # نجعل أزرار التعديل والحذف مرئية فقط إذا كان لدى المستخدم صلاحية الإدارة
        self.edit_action.setVisible(can_manage)
        self.delete_action.setVisible(can_manage)
        
        self.categories_table.setEnabled(can_view) # الجدول يمكن عرضه إذا كان هناك صلاحية عرض
        self.refresh_action.setEnabled(can_view)

        if not can_view:
            self.categories_table.setRowCount(0) # مسح الجدول إذا لم يكن هناك صلاحية للعرض
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض فئات الموردين.")
        
        self._update_toolbar_buttons_state() # تحديث أولي لحالة الأزرار

    def _update_toolbar_buttons_state(self):
        """
        يُحدّث حالة تفعيل/تعطيل أزرار التعديل والحذف بناءً على تحديد صف في الجدول وصلاحيات الإدارة.
        """
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        has_selection = len(self.categories_table.selectedItems()) > 0

        # يتم تفعيل أزرار التعديل والحذف فقط إذا كان هناك صلاحية إدارة وكان هناك صف محدد
        self.edit_action.setEnabled(can_manage and has_selection)
        self.delete_action.setEnabled(can_manage and has_selection)


    def load_categories_data(self):
        """
        تحميل بيانات فئات الموردين من المدير وعرضها في الجدول.
        """
        if not SessionManager.has_permission(self.PERMISSION_VIEW):
            self.categories_table.setRowCount(0) # مسح الجدول إذا لم يكن هناك صلاحية للعرض
            # لا تعرض رسالة هنا لأنها قد تكون مزعجة مع كل تحديث إذا لم تكن هناك صلاحية
            return

        self.categories_table.setRowCount(0) # مسح الصفوف القديمة قبل التحميل
        self.categories_table.setSortingEnabled(False) # تعطيل الفرز أثناء التحميل لتجنب مشاكل
        try:
            categories_data = self.manager.get_all_vendor_categories()
            if not categories_data: # إذا لم تكن هناك بيانات
                return

            for row_idx, category in enumerate(categories_data):
                self.categories_table.insertRow(row_idx)
                self.categories_table.setItem(row_idx, 0, QTableWidgetItem(str(category['id'])))
                self.categories_table.setItem(row_idx, 1, QTableWidgetItem(category['name']))
                self.categories_table.setItem(row_idx, 2, QTableWidgetItem(category['description'])) # استخدام .get للأمان
        except Exception as e:
            print(f"Error loading vendor categories table: {e}")
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة فئات الموردين: {e}")
        finally:
            self.categories_table.setSortingEnabled(True) # إعادة تفعيل الفرز
            self._update_toolbar_buttons_state() # تحديث حالة الأزرار بعد التحميل


    def _open_add_category_dialog(self):
        """
        يفتح نافذة إضافة فئة مورد جديدة.
        """
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإنشاء فئة مورد جديدة.")
            return

        dialog = VendorCategoryDialog(manager=self.manager, parent_widget=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_categories_data() # إعادة تحميل البيانات بعد الإضافة
            self.category_changed.emit() # إرسال إشارة بالتغيير


    def _handle_table_double_click(self, model_index):
        """
        يتعامل مع النقر المزدوج على صف في الجدول لفتح نافذة التعديل.
        """
        if model_index.isValid(): # التأكد من أن النقر على صف صالح
            if SessionManager.has_permission(self.PERMISSION_MANAGE):
                self._open_edit_category_dialog()
            elif SessionManager.has_permission(self.PERMISSION_VIEW):
                 # إذا كان لديه صلاحية عرض فقط، يمكن عرض تفاصيل (اختياري) أو رسالة
                 QMessageBox.information(self, "معلومات", "ليس لديك صلاحية لتعديل هذه الفئة. يمكنك فقط عرضها.")
            # إذا لم يكن لديه أي صلاحية، لن يتمكن من رؤية البيانات أصلاً


    def _open_edit_category_dialog(self):
        """
        يفتح نافذة تعديل فئة المورد المحددة.
        """
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل فئات الموردين.")
            return

        selected_rows = self.categories_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.information(self, "تنبيه", "الرجاء تحديد فئة لتعديلها.")
            return

        selected_row_index = selected_rows[0].row()
        category_id_item = self.categories_table.item(selected_row_index, 0) # العمود الأول (ID)

        if not category_id_item or not category_id_item.text():
            QMessageBox.warning(self, "خطأ", "لا يمكن قراءة معرّف الفئة المحدد.")
            return

        try:
            category_id = int(category_id_item.text())
        except ValueError:
            QMessageBox.critical(self, "خطأ", "معرّف الفئة المحدد غير صالح.")
            return

        dialog = VendorCategoryDialog(manager=self.manager, category_id=category_id, parent_widget=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_categories_data() # إعادة تحميل البيانات بعد التعديل
            self.category_changed.emit() # إرسال إشارة بالتغيير


    def _delete_selected_category(self):
        """
        يحذف فئة المورد المحددة بعد التأكيد.
        """
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحذف فئات الموردين.")
            return

        selected_rows = self.categories_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "لم يتم اختيار فئة", "الرجاء اختيار فئة من القائمة لحذفها.")
            return

        selected_row_index = selected_rows[0].row()
        category_id_item = self.categories_table.item(selected_row_index, 0)
        category_name_item = self.categories_table.item(selected_row_index, 1) # اسم الفئة للتأكيد

        if not category_id_item or not category_id_item.text():
             QMessageBox.warning(self, "خطأ", "لا يمكن قراءة معرّف الفئة المحددة.")
             return

        try:
            category_id = int(category_id_item.text())
            category_name = category_name_item.text() if category_name_item else "غير متوفر"
        except ValueError:
             QMessageBox.critical(self, "خطأ", "معرّف الفئة المحدد غير صالح.")
             return

        # رسالة تأكيد مع التنويه بعدم إمكانية الحذف إذا كانت مستخدمة
        confirm_message = (f"هل أنت متأكد من رغبتك في حذف فئة المورد '{category_name}' (ID: {category_id})؟\n"
                           "ملاحظة: لا يمكن حذف الفئة إذا كانت مستخدمة من قبل مورد واحد على الأقل.")
        
        reply = QMessageBox.question(self, "تأكيد حذف فئة المورد",
                                     confirm_message,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No) # الزر الافتراضي هو "لا"

        if reply == QMessageBox.StandardButton.Yes:
            try:
                 # user_id يمكن تمريره إذا كانت الدالة تتطلبه
                 success, message = self.manager.delete_vendor_category(category_id)
                 if success:
                     QMessageBox.information(self, "نجاح", message)
                     self.load_categories_data() # إعادة تحميل البيانات بعد الحذف
                     self.category_changed.emit() # إرسال إشارة بالتغيير
                 else:
                     QMessageBox.critical(self, "فشل في الحذف", message)
            except Exception as e:
                 print(f"Error deleting vendor category from widget: {e}")
                 QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حذف فئة المورد: {e}")
        
        self._update_toolbar_buttons_state() # تحديث حالة الأزرار في كل الأحوال


# --- قسم الاختبار (Dummy Managers and Main execution) ---
if __name__ == '__main__':
    app = QApplication(sys.argv)

    # --- Dummy SessionManager for testing (منسوخ ومعدل قليلاً من الملف الأصلي) ---
    class SessionManager: # تعريف الفئة هنا إذا لم تكن مستوردة بشكل كامل
        _current_user = None
        _permissions = {} # قاموس لتخزين الصلاحيات

        @staticmethod
        def login(user_id, username, full_name, roles_details=None):
            SessionManager._current_user = {"id": user_id, "username": username, "full_name": full_name}
            SessionManager._permissions.clear() # مسح الصلاحيات القديمة عند تسجيل دخول جديد
            if roles_details:
                 for role in roles_details:
                     for perm_detail in role.get('permissions', []):
                        if isinstance(perm_detail, dict) and 'permission_key' in perm_detail:
                            perm_key = perm_detail['permission_key']
                            SessionManager._permissions[perm_key] = True
                        elif isinstance(perm_detail, str):
                            SessionManager._permissions[perm_detail] = True
            # print(f"User {username} logged in. Permissions: {SessionManager._permissions}")


        @staticmethod
        def get_current_user_id():
            return SessionManager._current_user["id"] if SessionManager._current_user else None
        
        @staticmethod
        def get_current_user_details(): # دالة إضافية قد تكون مفيدة
            return SessionManager._current_user
        
        @staticmethod
        def has_permission(permission_key):
            # لتسهيل الاختبار، يمكن جعلها تُرجع True دائمًا أو التحكم بها كما في المثال الأصلي
            # result = SessionManager._permissions.get(permission_key, False) # الوضع الطبيعي
            result = SessionManager._permissions.get(permission_key, True) # لتسهيل اختبار الواجهة بدون قيود صلاحيات صارمة مبدئياً
            # print(f"[Mock SessionManager] Checking permission: {permission_key} -> {result}")
            return result
        
        @staticmethod
        def logout():
            SessionManager._current_user = None
            SessionManager._permissions.clear()

    # --- Dummy VendorCategoryManager for testing (مماثل للمدير الأصلي مع تعديلات طفيفة) ---
    class VendorCategoryManager: # تعريف الفئة هنا إذا لم تكن مستوردة بشكل كامل
        def __init__(self):
            self._categories_data = [
                {'id': 1, 'name': 'موردين محليين', 'description': 'فئة الموردين داخل الدولة'},
                {'id': 2, 'name': 'موردين دوليين', 'description': 'فئة الموردين من خارج الدولة'},
                {'id': 3, 'name': 'خدمات', 'description': 'مقدمو الخدمات'},
            ]
            self._next_id = 4
            # محاكاة استخدام الفئات من قبل الموردين (لأغراض اختبار الحذف)
            # افترض أن الفئة 1 (محليين) و 3 (خدمات) مستخدمة
            self._category_usage = {1: True, 2: False, 3: True} 

        def get_all_vendor_categories(self):
             # print("[Mock VendorCategoryManager] Fetching all vendor categories...")
             return [c.copy() for c in self._categories_data]

        def get_vendor_category_details(self, category_id):
             # print(f"[Mock VendorCategoryManager] Getting details for Category ID: {category_id}")
             return next((c.copy() for c in self._categories_data if c['id'] == category_id), None)

        def add_vendor_category(self, name, description=None): # user_id غير مستخدم حاليًا في المحاكاة
            # print(f"[Mock VendorCategoryManager] Adding category: {name}, Desc: {description}")
            if not name: return None, "اسم فئة المورد مطلوب (محاكاة)."
            if any(c['name'].lower() == name.lower() for c in self._categories_data):
                 return None, f"فئة المورد '{name}' موجودة بالفعل (محاكاة)."

            new_id = self._next_id
            self._next_id += 1
            new_category = {'id': new_id, 'name': name, 'description': description if description else ''}
            self._categories_data.append(new_category)
            self._category_usage[new_id] = False # الفئة الجديدة غير مستخدمة مبدئيًا
            return new_id, f"تمت إضافة فئة المورد '{name}' بنجاح (محاكاة)."

        def update_vendor_category(self, category_id, name, description=None): # user_id غير مستخدم
             # print(f"[Mock VendorCategoryManager] Updating category {category_id}: {name}, Desc: {description}")
             category_to_update = next((c for c in self._categories_data if c['id'] == category_id), None)
             if not category_to_update: return False, f"فئة المورد برقم {category_id} غير موجودة (محاكاة)."
             if not name: return False, "اسم فئة المورد مطلوب للتحديث (محاكاة)."
             # تحقق من الاسم الفريد باستثناء الفئة الحالية
             if any(c['name'].lower() == name.lower() for c in self._categories_data if c['id'] != category_id):
                 return False, f"فئة المورد '{name}' موجودة بالفعل (محاكاة)."

             category_to_update.update({'name': name, 'description': description if description else ''})
             return True, f"تم تحديث فئة المورد برقم {category_id} بنجاح (محاكاة)."

        def delete_vendor_category(self, category_id): # user_id غير مستخدم
            # print(f"[Mock VendorCategoryManager] Deleting category {category_id}")
            if self._category_usage.get(category_id, False): # التحقق من الاستخدام
                 return False, "لا يمكن حذف الفئة لأنها مستخدمة من قبل مورد واحد على الأقل (محاكاة)."

            initial_count = len(self._categories_data)
            self._categories_data = [c for c in self._categories_data if c['id'] != category_id]
            if len(self._categories_data) < initial_count:
                 if category_id in self._category_usage: # إزالة من تتبع الاستخدام
                     del self._category_usage[category_id]
                 return True, f"تم حذف فئة المورد برقم {category_id} بنجاح (محاكاة)."
            return False, f"فشل حذف فئة المورد برقم {category_id} (غير موجود في المحاكاة)."
    # --- End Dummy Managers ---

    # محاكاة تسجيل الدخول مع صلاحيات معينة لإدارة فئات الموردين
    SessionManager.login(1, "test_vendor_cat_user", "مدير فئات الموردين", roles_details=[
        {"role_name": "Vendor Category Manager", "permissions": [
            VendorCategoryWidget.PERMISSION_VIEW,   # استخدام الثوابت المحدثة
            VendorCategoryWidget.PERMISSION_MANAGE,
        ]}
    ])

    # # لتجربة صلاحية العرض فقط:
    # SessionManager.login(2, "view_only_vendor_user", "عارض فئات الموردين", roles_details=[
    #     {"role_name": "Vendor Category Viewer", "permissions": [
    #         VendorCategoryWidget.PERMISSION_VIEW,
    #     ]}
    # ])

    # # لتجربة عدم وجود صلاحيات:
    # SessionManager.login(3, "no_access_vendor_user", "مستخدم بلا صلاحيات للموردين", roles_details=[
    #     {"role_name": "GuestVendors", "permissions": []}
    # ])

    vendor_category_widget_instance = VendorCategoryWidget()
    vendor_category_widget_instance.show()
    sys.exit(app.exec())