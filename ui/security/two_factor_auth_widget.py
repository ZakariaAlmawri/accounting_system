# ui/security/two_factor_auth_widget.py (النسخة المحدثة)

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLabel, QCheckBox,
    QPushButton, QGroupBox, QMessageBox
)
from PyQt6.QtCore import Qt
from core.auth_manager import AuthManager
from core.permission_checker import PermissionChecker # <<< أضف هذا الاستيراد
from core.session_manager import SessionManager

class TwoFactorAuthWidget(QWidget):
    """واجهة لإدارة إعدادات المصادقة الثنائية."""
    PERMISSION_MANAGE = "security.2fa.manage" # <<< تعريف الصلاحية

    def __init__(self, auth_manager, parent=None): # <<< اجعل auth_manager مطلوبًا
        super().__init__(parent)
        if not auth_manager:
            raise ValueError("AuthManager instance is required for TwoFactorAuthWidget.")
        self.auth_manager = auth_manager

        self.setWindowTitle("إعدادات المصادقة الثنائية")
        self.layout = QVBoxLayout(self)
        
        self._setup_ui()
        self._check_permissions() # <<< استدعِ دالة التحقق من الصلاحيات
        self._load_2fa_settings()

    def _setup_ui(self):
        tfa_group = QGroupBox("تكوين المصادقة الثنائية (2FA)")
        form_layout = QFormLayout()

        self.enable_2fa_checkbox = QCheckBox("تمكين المصادقة الثنائية على مستوى النظام")
        form_layout.addRow(self.enable_2fa_checkbox)
        
        self.force_2fa_for_admins_checkbox = QCheckBox("فرض المصادقة الثنائية للمسؤولين")
        form_layout.addRow(self.force_2fa_for_admins_checkbox)

        self.available_methods_label = QLabel("الطرق المتاحة للمصادقة الثنائية:")
        self.email_method_checkbox = QCheckBox("البريد الإلكتروني")
        self.sms_method_checkbox = QCheckBox("رسائل SMS (تتطلب تكوين بوابة SMS)")
        self.app_method_checkbox = QCheckBox("تطبيق المصادقة (مثل Google Authenticator)")
        
        methods_layout = QVBoxLayout()
        methods_layout.addWidget(self.email_method_checkbox)
        methods_layout.addWidget(self.sms_method_checkbox)
        methods_layout.addWidget(self.app_method_checkbox)
        form_layout.addRow(self.available_methods_label, methods_layout)

        tfa_group.setLayout(form_layout)
        self.layout.addWidget(tfa_group)

        self.save_button = QPushButton("حفظ الإعدادات")
        self.save_button.clicked.connect(self._save_2fa_settings)
        self.layout.addWidget(self.save_button, alignment=Qt.AlignmentFlag.AlignRight)

        self.setLayout(self.layout)

    def _check_permissions(self):
        """التحقق من صلاحية المستخدم وتفعيل/تعطيل الواجهة."""
        can_manage = SessionManager.has_permission('security.2fa.manage') # أو استخدم can_edit أو can_create

        # تعطيل كل عناصر التحكم إذا لم تكن هناك صلاحية
        self.enable_2fa_checkbox.setEnabled(can_manage)
        self.force_2fa_for_admins_checkbox.setEnabled(can_manage)
        self.email_method_checkbox.setEnabled(can_manage)
        self.sms_method_checkbox.setEnabled(can_manage)
        self.app_method_checkbox.setEnabled(can_manage)
        self.save_button.setEnabled(can_manage)

        if not can_manage:
            print("User does not have permission to manage 2FA settings.")

    def _load_2fa_settings(self):
        """(النسخة المحدثة) تحميل إعدادات المصادقة الثنائية الحالية."""
        try:
            # استدعاء الدالة الحقيقية من auth_manager
            settings = self.auth_manager.get_2fa_settings()

            self.enable_2fa_checkbox.setChecked(settings.get("enabled", False))
            self.force_2fa_for_admins_checkbox.setChecked(settings.get("force_for_admins", False))
            
            available_methods = settings.get("available_methods", {})
            self.email_method_checkbox.setChecked(available_methods.get("email", True))
            self.sms_method_checkbox.setChecked(available_methods.get("sms", False))
            self.app_method_checkbox.setChecked(available_methods.get("app", True))
            
            print("تم تحميل إعدادات المصادقة الثنائية من قاعدة البيانات.")
        except Exception as e:
            QMessageBox.warning(self, "خطأ", f"فشل في تحميل إعدادات المصادقة الثنائية: {e}")
            print(f"Error loading 2FA settings: {e}")

    def _save_2fa_settings(self):
        """(النسخة المحدثة) حفظ إعدادات المصادقة الثنائية الجديدة."""
        settings = {
            "enabled": self.enable_2fa_checkbox.isChecked(),
            "force_for_admins": self.force_2fa_for_admins_checkbox.isChecked(),
            "available_methods": {
                "email": self.email_method_checkbox.isChecked(),
                "sms": self.sms_method_checkbox.isChecked(),
                "app": self.app_method_checkbox.isChecked(),
            }
        }
        
        try:
            # استدعاء الدالة الحقيقية من auth_manager
            self.auth_manager.set_2fa_settings(settings)

            QMessageBox.information(self, "نجاح", "تم حفظ إعدادات المصادقة الثنائية بنجاح.")
            print(f"2FA settings saved: {settings}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في حفظ إعدادات المصادقة الثنائية: {e}")
            print(f"Error saving 2FA settings: {e}")

# ... (الكود الخاص بالاختبار المباشر إذا كنت تستخدمه)
if __name__ == '__main__':
    from PyQt6.QtWidgets import QApplication
    import sys
    app = QApplication(sys.argv)
    widget = TwoFactorAuthWidget()
    widget.show()
    sys.exit(app.exec())