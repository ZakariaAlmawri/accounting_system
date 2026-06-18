# ui/security/password_policy_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLabel, QLineEdit, QCheckBox,
    QPushButton, QGroupBox, QMessageBox, QSpinBox
)
from PyQt6.QtCore import Qt
# افترض وجود AuthManager لإدارة المصادقة والصلاحيات
from core.auth_manager import AuthManager 
from core.session_manager import SessionManager

class PasswordPolicyWidget(QWidget):
    """واجهة لإدارة سياسات كلمات المرور."""
    PERMISSION_MANAGE = "security.passwordpolicy.manage"

    def __init__(self, auth_manager, parent=None): # << تعديل: اجعل auth_manager مطلوبًا
        super().__init__(parent)
        if not auth_manager:
            raise ValueError("AuthManager instance is required.")
        self.auth_manager = auth_manager

        self.setWindowTitle("سياسات كلمات المرور")
        self.layout = QVBoxLayout(self)
        
        self._setup_ui()
        self._check_permissions()
        self._load_policy_settings()
        

    
    def _setup_ui(self):
        policy_group = QGroupBox("إعدادات سياسة كلمة المرور")
        form_layout = QFormLayout()

        self.min_length_spinbox = QSpinBox()
        self.min_length_spinbox.setMinimum(6)
        self.min_length_spinbox.setMaximum(128)
        self.min_length_spinbox.setValue(8) # قيمة افتراضية
        form_layout.addRow("الحد الأدنى لطول كلمة المرور:", self.min_length_spinbox)

        self.require_uppercase_checkbox = QCheckBox("طلب حروف كبيرة (A-Z)")
        form_layout.addRow(self.require_uppercase_checkbox)

        self.require_lowercase_checkbox = QCheckBox("طلب حروف صغيرة (a-z)")
        form_layout.addRow(self.require_lowercase_checkbox)

        self.require_digit_checkbox = QCheckBox("طلب أرقام (0-9)")
        form_layout.addRow(self.require_digit_checkbox)

        self.require_special_char_checkbox = QCheckBox("طلب رموز خاصة (!@#$%)")
        form_layout.addRow(self.require_special_char_checkbox)

        self.password_expiry_days_spinbox = QSpinBox()
        self.password_expiry_days_spinbox.setMinimum(0) # 0 يعني لا تنتهي الصلاحية
        self.password_expiry_days_spinbox.setMaximum(365)
        self.password_expiry_days_spinbox.setValue(90) # قيمة افتراضية (90 يومًا)
        form_layout.addRow("أيام صلاحية كلمة المرور (0 لعدم انتهاء الصلاحية):", self.password_expiry_days_spinbox)
        
        policy_group.setLayout(form_layout)
        self.layout.addWidget(policy_group)

        self.save_button = QPushButton("حفظ التغييرات")
        self.save_button.clicked.connect(self._save_policy_settings)
        self.layout.addWidget(self.save_button, alignment=Qt.AlignmentFlag.AlignRight)

        self.setLayout(self.layout)

    def _check_permissions(self):
        # افترض أن 'security' هو اسم الوحدة
       #can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)

        can_manage_policy = SessionManager.has_permission('security.passwordpolicy.manage')

        # تعطيل كل عناصر التحكم إذا لم تكن هناك صلاحية
        self.save_button.setEnabled(can_manage_policy)
        self.min_length_spinbox.setEnabled(can_manage_policy)
        self.require_uppercase_checkbox.setEnabled(can_manage_policy)
        self.require_lowercase_checkbox.setEnabled(can_manage_policy)
        self.require_digit_checkbox.setEnabled(can_manage_policy)
        self.require_special_char_checkbox.setEnabled(can_manage_policy)
        self.password_expiry_days_spinbox.setEnabled(can_manage_policy)

        if not can_manage_policy:
            # يمكنك إضافة رسالة للمستخدم
            print("User does not have permission to manage password policies.")



    def _load_policy_settings(self):
        """(النسخة المحدثة) تحميل إعدادات سياسة كلمة المرور الحالية من AuthManager."""
        try:
            # استدعاء الدالة الحقيقية من auth_manager
            settings = self.auth_manager.get_password_policy()

            self.min_length_spinbox.setValue(settings.get("min_length", 8))
            self.require_uppercase_checkbox.setChecked(settings.get("require_uppercase", True))
            self.require_lowercase_checkbox.setChecked(settings.get("require_lowercase", True))
            self.require_digit_checkbox.setChecked(settings.get("require_digit", True))
            self.require_special_char_checkbox.setChecked(settings.get("require_special_char", False))
            self.password_expiry_days_spinbox.setValue(settings.get("password_expiry_days", 90))
            
            print("تم تحميل إعدادات سياسة كلمة المرور من قاعدة البيانات.")
        except Exception as e:
            QMessageBox.warning(self, "خطأ", f"فشل في تحميل إعدادات سياسة كلمة المرور: {e}")
            print(f"Error loading password policy settings: {e}")

    def _save_policy_settings(self):
        """(النسخة المحدثة) حفظ إعدادات سياسة كلمة المرور الجديدة عبر AuthManager."""
        settings = {
            "min_length": self.min_length_spinbox.value(),
            "require_uppercase": self.require_uppercase_checkbox.isChecked(),
            "require_lowercase": self.require_lowercase_checkbox.isChecked(),
            "require_digit": self.require_digit_checkbox.isChecked(),
            "require_special_char": self.require_special_char_checkbox.isChecked(),
            "password_expiry_days": self.password_expiry_days_spinbox.value()
        }
        
        try:
            # استدعاء الدالة الحقيقية من auth_manager
            self.auth_manager.set_password_policy(settings)

            QMessageBox.information(self, "نجاح", "تم حفظ إعدادات سياسة كلمة المرور بنجاح.")
            print(f"Password policy settings saved: {settings}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في حفظ إعدادات سياسة كلمة المرور: {e}")
            print(f"Error saving password policy settings: {e}")

if __name__ == '__main__':
    from PyQt6.QtWidgets import QApplication
    import sys
    app = QApplication(sys.argv)
    # يمكنك تمرير نسخة وهمية من AuthManager للاختبار إذا لزم الأمر
    # class MockAuthManager:
    #     def get_password_policy(self): return {}
    #     def set_password_policy(self, settings): print("Policy set:", settings)
    # widget = PasswordPolicyWidget(auth_manager=MockAuthManager())
    widget = PasswordPolicyWidget()
    widget.show()
    sys.exit(app.exec())