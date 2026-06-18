# ui/accounting/chart_of_accounts_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTreeWidget, QTreeWidgetItem, QMessageBox, QCheckBox,
    QHeaderView, QTextEdit, QDialog, QDialogButtonBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QColor, QFont

# استيراد الكلاسات اللازمة
from core.accounting_data import AccountingData
from modules.cash_bank.cash_bank_manager import CashBankManager
from core.session_manager import SessionManager
from core.auth_manager import AuthManager


class ChartOfAccountsWidget(QWidget):
    account_saved_signal = pyqtSignal()
    # صلاحيات
    PERMISSION_VIEW = "accounting.coa.view"
    PERMISSION_MANAGE = "accounting.coa.manage"
    PERMISSION_DELETE = "accounting.coa.delete"

    def __init__(self, auth_manager: AuthManager = None, parent=None): # جعل auth_manager اختيارياً
        super().__init__(parent)

        # FIX: التعامل مع AuthManager إذا لم يتم تمريره
        if auth_manager is None:
            self.auth_manager = AuthManager()
            print("تحذير: تم إنشاء AuthManager داخلياً في ChartOfAccountsWidget. يفضل تمريره من الواجهة الرئيسية.")
        else:
            self.auth_manager = auth_manager
        
        self.accounting_data = AccountingData()
        self.user_id = SessionManager.get_current_user_id()
        if self.user_id is None:
            QMessageBox.critical(self, "خطأ في المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
            # يمكنك اختيار تعطيل الواجهة أو إغلاقها هنا
            self.setEnabled(False)
            return

        self.coa_data = [] # بيانات دليل الحسابات
        self.selected_account_id = None # لتتبع الحساب المحدد في الشجرة
        self.setup_ui()
        self.load_accounts()
        self._apply_permissions()


    def setup_ui(self):
        main_layout = QVBoxLayout(self)

        # شريط الأدوات
        toolbar_layout = QHBoxLayout()
        self.add_account_button = QPushButton("إضافة حساب")
        self.add_account_button.setIcon(QIcon(":/icons/add_icon.png"))
        self.add_account_button.clicked.connect(self.add_account)
        toolbar_layout.addWidget(self.add_account_button)

        self.edit_account_button = QPushButton("تعديل حساب")
        self.edit_account_button.setIcon(QIcon(":/icons/edit_icon.png"))
        self.edit_account_button.clicked.connect(self.edit_selected_account)
        self.edit_account_button.setEnabled(False)
        toolbar_layout.addWidget(self.edit_account_button)
        
        self.delete_account_button = QPushButton("حذف حساب")
        self.delete_account_button.setIcon(QIcon(":/icons/delete_icon.png"))
        self.delete_account_button.clicked.connect(self.delete_selected_account)
        self.delete_account_button.setEnabled(False)
        toolbar_layout.addWidget(self.delete_account_button)

        toolbar_layout.addStretch()
        main_layout.addLayout(toolbar_layout)

        # شجرة الحسابات
        self.accounts_tree = QTreeWidget()
        self.accounts_tree.setHeaderLabels(["رمز الحساب", "اسم الحساب", "النوع", "نشط"])
        self.accounts_tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.accounts_tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.accounts_tree.itemClicked.connect(self.on_account_selected)
        self.accounts_tree.itemDoubleClicked.connect(self.edit_selected_account)
        main_layout.addWidget(self.accounts_tree)

        self.refresh_button = QPushButton("تحديث")
        self.refresh_button.setIcon(QIcon(":/icons/refresh_icon.png"))
        self.refresh_button.clicked.connect(self.load_accounts)
        toolbar_layout.addWidget(self.refresh_button)

    def load_accounts(self):
        self.accounts_tree.clear()
        all_accounts = self.accounting_data.get_accounts_hierarchical()
        if not all_accounts:
            return

        for account in all_accounts:
            self._add_account_to_tree(self.accounts_tree, account)
        
        self.accounts_tree.expandAll()

    def _add_account_to_tree(self, parent_item, account):
        item = QTreeWidgetItem(parent_item)
        item.setText(0, account.get('account_code', ''))
        item.setText(1, account.get('account_name', ''))
        item.setText(2, account.get('account_type_name', ''))
        item.setText(3, "نعم" if account.get('is_active') else "لا")
        
        item.setData(0, Qt.ItemDataRole.UserRole, account['id'])
        item.setData(0, Qt.ItemDataRole.UserRole + 1, account)

        # تنسيق لتمييز الحسابات الرئيسية (المجموعات)
        if not account.get('is_sub_account', 0):
            font = QFont()
            font.setBold(True)
            for i in range(self.accounts_tree.columnCount()):
                item.setFont(i, font)
                item.setBackground(i, QColor("#EFEFEF"))

        if 'children' in account and account['children']:
            for child in account['children']:
                self._add_account_to_tree(item, child)

    def on_account_selected(self, item, column):
        self.selected_account_id = item.data(0, Qt.ItemDataRole.UserRole)
        self.edit_account_button.setEnabled(self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE))
        self.delete_account_button.setEnabled(self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_DELETE))

    def add_account(self):
        if not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "الصلاحيات", "ليس لديك صلاحية لإضافة حسابات.")
            return

        dialog = ChartOfAccountsDialog(self.auth_manager, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_accounts()

    def edit_selected_account(self):
        if not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "الصلاحيات", "ليس لديك صلاحية لتعديل الحسابات.")
            return
        
        selected_item = self.accounts_tree.currentItem()
        if selected_item:
            account_data = selected_item.data(0, Qt.ItemDataRole.UserRole + 1)
            dialog = ChartOfAccountsDialog(self.auth_manager, account_data=account_data, parent=self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.load_accounts()

    def delete_selected_account(self):
        if not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_DELETE):
            QMessageBox.warning(self, "الصلاحيات", "ليس لديك صلاحية لحذف الحسابات.")
            return
        
        if self.selected_account_id is None:
            QMessageBox.warning(self, "حذف حساب", "الرجاء تحديد حساب لحذفه أولاً.")
            return
            
        reply = QMessageBox.question(self, "تأكيد الحذف", 
                                     "هل أنت متأكد أنك تريد حذف هذا الحساب؟\nلا يمكن حذف حساب لديه حسابات فرعية أو حركات.",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            # دالة الحذف في الخلفية يجب أن تتحقق من الشروط
            result_code = self.accounting_data.delete_account(self.selected_account_id)
            if result_code == "HasChildren":
                QMessageBox.critical(self, "خطأ", "لا يمكن حذف الحساب لأنه يحتوي على حسابات فرعية.")
            elif result_code == "HasEntries":
                QMessageBox.critical(self, "خطأ", "لا يمكن حذف الحساب لوجود قيود محاسبية مرتبطة به.")
            elif result_code: # True
                QMessageBox.information(self, "نجاح", "تم حذف الحساب بنجاح.")
                self.load_accounts()
            else:
                QMessageBox.critical(self, "خطأ", "فشل حذف الحساب لسبب غير معروف.")
    
    def _apply_permissions(self):
        can_manage = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_MANAGE)
        self.add_account_button.setEnabled(can_manage)


#####################################################################
#      نافذة اختيار الحساب الأب المنبثقة
#####################################################################
class SelectParentAccountDialog(QDialog):
    def __init__(self, accounting_data, parent=None):
        super().__init__(parent)
        self.accounting_data = accounting_data
        self.selected_account_data = None
        
        self.setWindowTitle("اختيار الحساب الأب")
        self.setMinimumSize(500, 600)
        
        layout = QVBoxLayout(self)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث عن رمز أو اسم الحساب...")
        self.search_input.textChanged.connect(self.filter_tree)
        layout.addWidget(self.search_input)
        
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["رمز الحساب", "اسم الحساب"])
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.itemDoubleClicked.connect(self.accept_selection)
        layout.addWidget(self.tree)
        
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.accept_selection)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
        self.load_tree()

    def load_tree(self):
        self.tree.clear()
        all_accounts = self.accounting_data.get_accounts_hierarchical()
        self._populate_tree(None, all_accounts)
        self.tree.expandAll()

    def _populate_tree(self, parent_item, accounts):
        for acc in accounts:
            # فقط الحسابات التي ليست فرعية (أي المجموعات) يمكن أن تكون آباء
            if not acc.get('is_sub_account', 0):
                item = QTreeWidgetItem(parent_item or self.tree)
                item.setText(0, acc.get('account_code'))
                item.setText(1, acc.get('account_name'))
                item.setData(0, Qt.ItemDataRole.UserRole, acc)

                if 'children' in acc:
                    self._populate_tree(item, acc['children'])

    def filter_tree(self):
        search_text = self.search_input.text().strip().lower()
        root = self.tree.invisibleRootItem()
        for i in range(root.childCount()):
            self._filter_recursive(root.child(i), search_text)

    def _filter_recursive(self, item, search_text):
        # تحقق إذا كان العنصر الحالي أو أي من أبنائه يطابق البحث
        child_match = False
        for i in range(item.childCount()):
            if self._filter_recursive(item.child(i), search_text):
                child_match = True

        self_match = search_text in item.text(0).lower() or search_text in item.text(1).lower()
        
        if self_match or child_match:
            item.setHidden(False)
            return True
        else:
            item.setHidden(True)
            return False

    def accept_selection(self):
        selected_item = self.tree.currentItem()
        if selected_item:
            self.selected_account_data = selected_item.data(0, Qt.ItemDataRole.UserRole)
            self.accept()
        else:
            QMessageBox.warning(self, "لم يتم التحديد", "الرجاء اختيار حساب أب أو إلغاء العملية.")

    def get_selected_account(self):
        return self.selected_account_data

#####################################################################
#      نافذة إضافة وتعديل الحسابات (الرئيسية)
#####################################################################
class ChartOfAccountsDialog(QDialog):
    def __init__(self, auth_manager: AuthManager, account_data=None, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.user_id = SessionManager.get_current_user_id()
        self.accounting_data = AccountingData()
        self.cash_bank_manager = CashBankManager()
        self.account_data = account_data
        self.selected_parent_data = None

        self.setWindowTitle("إضافة حساب جديد" if not account_data else "تعديل حساب")
        self.setMinimumSize(450, 400)
        
        self._init_ui()
        self._populate_account_types_combo()
        self._populate_currencies_combo()
        
        if self.account_data:
            self.load_account_data()
        else:
            # عند الإضافة، قم بتوليد رمز حساب رئيسي افتراضيًا
            self._update_fields_from_parent()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        # الحساب الأب
        self.parent_account_display = QLineEdit()
        self.parent_account_display.setReadOnly(True)
        self.parent_account_display.setPlaceholderText("اختر حسابًا (لإنشاء حساب فرعي)")
        
        self.select_parent_button = QPushButton("اختيار...")
        self.select_parent_button.clicked.connect(self._open_parent_selection_dialog)
        
        self.clear_parent_button = QPushButton("مسح")
        self.clear_parent_button.clicked.connect(self._clear_parent_selection)

        parent_layout = QHBoxLayout()
        parent_layout.addWidget(self.parent_account_display)
        parent_layout.addWidget(self.select_parent_button)
        parent_layout.addWidget(self.clear_parent_button)
        form_layout.addRow(QLabel("الحساب الأب:"), parent_layout)
        
        # رمز الحساب (يتم توليده تلقائيًا)
        self.account_code_input = QLineEdit()
        self.account_code_input.setPlaceholderText("يتم توليده تلقائيًا...")
        form_layout.addRow(QLabel("رمز الحساب:"), self.account_code_input)

        # اسم الحساب
        self.account_name_input = QLineEdit()
        form_layout.addRow(QLabel("اسم الحساب:"), self.account_name_input)

        # نوع الحساب
        self.account_type_combo = QComboBox()
        form_layout.addRow(QLabel("نوع الحساب:"), self.account_type_combo)
        
        # العملة
        self.currency_combo = QComboBox()
        form_layout.addRow(QLabel("العملة:"), self.currency_combo)

        # خيارات
        options_layout = QHBoxLayout()
        self.is_sub_account_checkbox = QCheckBox("حساب فرعي")
        self.is_sub_account_checkbox.setChecked(True) # الافتراضي هو حساب فرعي
        self.is_sub_account_checkbox.toggled.connect(lambda checked: self.allow_manual_entry_checkbox.setEnabled(checked))
        
        self.allow_manual_entry_checkbox = QCheckBox("يقبل الحركات")
        self.allow_manual_entry_checkbox.setChecked(True)

        self.is_active_checkbox = QCheckBox("نشط")
        self.is_active_checkbox.setChecked(True)
        
        options_layout.addWidget(self.is_sub_account_checkbox)
        options_layout.addWidget(self.allow_manual_entry_checkbox)
        options_layout.addWidget(self.is_active_checkbox)
        form_layout.addRow(QLabel("خيارات:"), options_layout)

        # الوصف
        self.description_input = QTextEdit()
        form_layout.addRow(QLabel("الوصف:"), self.description_input)

        main_layout.addLayout(form_layout)

        # أزرار الحفظ والإلغاء
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ")
        button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
        button_box.accepted.connect(self.save_account)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def _open_parent_selection_dialog(self):
        dialog = SelectParentAccountDialog(self.accounting_data, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.selected_parent_data = dialog.get_selected_account()
            if self.selected_parent_data:
                display_text = f"{self.selected_parent_data['account_code']} - {self.selected_parent_data['account_name']}"
                self.parent_account_display.setText(display_text)
                self._update_fields_from_parent()

    def _clear_parent_selection(self):
        self.selected_parent_data = None
        self.parent_account_display.clear()
        self._update_fields_from_parent()

    def _update_fields_from_parent(self):
        if self.account_data: # لا تقم بالتحديث التلقائي في وضع التعديل
            return
            
        parent_id = self.selected_parent_data['id'] if self.selected_parent_data else None
        
        # 1. تحديث رمز الحساب
        suggested_code = self.accounting_data.get_next_child_account_code(parent_id)
        self.account_code_input.setText(suggested_code)
        
        # 2. تحديث نوع الحساب والخيارات
        if self.selected_parent_data:
            parent_type_id = self.selected_parent_data.get('account_type_id')
            index = self.account_type_combo.findData(parent_type_id)
            if index != -1:
                self.account_type_combo.setCurrentIndex(index)
            # الحساب الجديد سيكون فرعيًا بشكل افتراضي
            self.is_sub_account_checkbox.setChecked(True)
        else:
            self.account_type_combo.setCurrentIndex(-1)
            # الحساب الجديد بدون أب هو حساب مجموعة (غير فرعي)
            self.is_sub_account_checkbox.setChecked(False)

    def _populate_account_types_combo(self):
        account_types = self.accounting_data.get_account_types()
        for acc_type in account_types:
            self.account_type_combo.addItem(acc_type['name'], acc_type['id'])

    def _populate_currencies_combo(self):
        self.currency_combo.addItem("---", None)
        currencies = self.cash_bank_manager.get_currencies()
        for currency in currencies:
            self.currency_combo.addItem(f"{currency['currency_name']} ({currency['currency_code']})", currency['id'])

    def load_account_data(self):
        self.account_name_input.setText(self.account_data.get('account_name', ''))
        self.account_code_input.setText(self.account_data.get('account_code', ''))
        
        parent_id = self.account_data.get('parent_account_id')
        if parent_id:
            parent_info = self.accounting_data.get_account_by_id(parent_id)
            if parent_info:
                self.selected_parent_data = parent_info
                self.parent_account_display.setText(f"{parent_info['account_code']} - {parent_info['account_name']}")

        index = self.account_type_combo.findData(self.account_data.get('account_type_id'))
        if index != -1: self.account_type_combo.setCurrentIndex(index)
        
        index = self.currency_combo.findData(self.account_data.get('currency_id'))
        if index != -1: self.currency_combo.setCurrentIndex(index)

        self.is_sub_account_checkbox.setChecked(bool(self.account_data.get('is_sub_account', 0)))
        self.allow_manual_entry_checkbox.setChecked(bool(self.account_data.get('allow_manual_entry', 0)))
        self.is_active_checkbox.setChecked(bool(self.account_data.get('is_active', 1)))
        self.description_input.setText(self.account_data.get('description', ''))

    def save_account(self):
        account_name = self.account_name_input.text().strip()
        account_code = self.account_code_input.text().strip()
        parent_id = self.selected_parent_data['id'] if self.selected_parent_data else None
        
        if self.account_data and parent_id is None: # للتعديل، تأكد من أخذ الأب الأصلي إذا لم يتم تغييره
             parent_id = self.account_data.get('parent_account_id')

        if not account_name or not account_code:
            QMessageBox.warning(self, "بيانات ناقصة", "اسم ورمز الحساب مطلوبان.")
            return

        data = {
            'account_name': account_name,
            'account_code': account_code,
            'parent_account_id': parent_id,
            'account_type_id': self.account_type_combo.currentData(),
            'currency_id': self.currency_combo.currentData(),
            'description': self.description_input.toPlainText().strip(),
            'is_sub_account': 1 if self.is_sub_account_checkbox.isChecked() else 0,
            'allow_manual_entry': 1 if self.allow_manual_entry_checkbox.isChecked() else 0,
            'is_active': 1 if self.is_active_checkbox.isChecked() else 0,
            'user_id': self.user_id,
        }

        if self.account_data: # تعديل
            success, message = self.accounting_data.update_account(self.account_data['id'], data)
        else: # إضافة
            success, new_id_or_message = self.accounting_data.add_account(data)
            message = new_id_or_message if isinstance(new_id_or_message, str) else "تمت الإضافة بنجاح."

        if success:
            QMessageBox.information(self, "نجاح", message)
            self.accept()
        else:
            QMessageBox.critical(self, "خطأ", message)