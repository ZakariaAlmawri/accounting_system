# main.py (الكود المحدث والنهائي)

import sys
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QSurfaceFormat
from PyQt6.QtCore import QTimer # <-- 1. استيراد المؤقت

import os
import shutil # لاستيراد مكتبة النسخ
# تأكد من المسار الصحيح لاستيراد الواجهات ومديري الصلاحيات والجلسة
from ui.auth.login_screen import LoginScreen
from ui.main_window import MainWindow
from ui.auth.activation_window import ActivationWindow # <-- جديد
from core.activation_manager import ActivationManager # <-- جديد

from core.auth_manager import AuthManager
from core.session_manager import SessionManager
from core.database_setup_updated import set_database_path, setup_database
from modules.reporting.export_alert_manager import AlertLogic

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


# --- الكود الجديد الذي يجب إضافته ---

# 1. تحديد اسم قاعدة البيانات ومسارها الدائم
DB_FILENAME = "accounting_system.db" # اسم ملف قاعدة البيانات

# تحديد المسار الذي يعمل فيه الملف التنفيذي
if getattr(sys, 'frozen', False):
    # إذا كان التطبيق مجمداً (ملف exe)
    application_path = os.path.dirname(sys.executable)
else:
    # إذا كان يعمل كسكريبت بايثون عادي
    application_path = os.path.dirname(os.path.abspath(__file__))

# المسار الكامل لقاعدة البيانات الدائمة التي سيتم استخدامها
persistent_db_path = os.path.join(application_path, DB_FILENAME)
# المسار إلى قاعدة البيانات الأصلية المضمنة داخل الـ exe
bundled_db_path = resource_path(os.path.join("database", DB_FILENAME))

# 2. التحقق من وجود قاعدة البيانات ونسخها إذا لم تكن موجودة
# استبدل الجزء الحالي بهذا الكود المصحح في main.py

# 2. التحقق من وجود قاعدة البيانات ونسخها إذا لم تكن موجودة
db_exists = os.path.exists(persistent_db_path)

if not db_exists:
    print(f"قاعدة البيانات غير موجودة. سيتم إنشاؤها وإعدادها لأول مرة...")
    try:
        os.makedirs(os.path.dirname(persistent_db_path), exist_ok=True)
        # في هذه الحالة، لا يوجد شيء لنسخه، سنقوم بإنشاء قاعدة بيانات فارغة ثم إعدادها
        print("Creating an empty database file to be populated.")
    except Exception as e:
        QMessageBox.critical(None, "خطأ حرج", f"حدث خطأ أثناء إنشاء مجلد قاعدة البيانات:\n{e}")
        sys.exit(1)

# تعيين المسار وإعداد الجداول (سيقوم بإنشاء الملف إذا لم يكن موجودًا)
print(f"سيتم استخدام قاعدة البيانات من المسار: {persistent_db_path}")
set_database_path(persistent_db_path)

# إذا كانت قاعدة البيانات لا وجود لها مسبقًا، قم بتشغيل الإعداد الكامل
if not db_exists:
    setup_database()

class ApplicationController:
    def __init__(self):
        self.login_screen = None
        self.main_window = None
        self.activation_window = None # <-- جديد
        
        self.auth_manager = AuthManager()
        self.activation_manager = ActivationManager() # <-- جديد
        self.alert_timer = None
        
        SessionManager.initialize(self.auth_manager)

    def start(self):
        """
        نقطة البداية الجديدة للتطبيق. تتحقق من التفعيل أولاً.
        """
        if self.activation_manager.is_activated():
            self.show_login()
        else:
            # إرسال البريد تلقائياً عند أول تشغيل
            QMessageBox.information(None, "تنبيه", "هذه هي المرة الأولى التي يتم فيها تشغيل النظام. سيتم الآن إرسال بريد إلكتروني يحتوي على كود التفعيل إلى المطور.")
            self.activation_manager.generate_and_send_code()
            self.show_activation()

    def show_login(self):
        if self.login_screen: self.login_screen.close()
        self.login_screen = LoginScreen()
        self.login_screen.login_attempt.connect(self.handle_authentication_attempt)
        self.login_screen.show()

    def show_activation(self):
        """
        تقوم بإنشاء وإظهار شاشة التفعيل.
        """
        if self.activation_window: self.activation_window.close()
        self.activation_window = ActivationWindow()
        self.activation_window.activation_attempt.connect(self.handle_activation_attempt)
        self.activation_window.show()

    def handle_activation_attempt(self, code):
        """
        تتحقق من كود التفعيل، وفي حال نجاحه، تقوم بتفعيل النظام وإظهار شاشة تسجيل الدخول.
        """
        if self.activation_manager.verify_activation_code(code):
            self.activation_manager.set_system_as_activated()
            QMessageBox.information(self.activation_window, "نجاح", "تم تفعيل النظام بنجاح!")
            if self.activation_window:
                self.activation_window.close()
            # بعد التفعيل الناجح، ننتقل مباشرة إلى تسجيل الدخول
            self.show_login()
        else:
            QMessageBox.warning(self.activation_window, "فشل التفعيل", "كود التفعيل الذي أدخلته غير صحيح. الرجاء المحاولة مرة أخرى.")


    def handle_authentication_attempt(self, username, password):
        authenticated_user_details_full = self.auth_manager.authenticate_user(username, password)
        if authenticated_user_details_full:
            SessionManager.login(
                user_id=authenticated_user_details_full['id'],
                username=authenticated_user_details_full['username'],
                full_name=authenticated_user_details_full['full_name'],
                roles_details=authenticated_user_details_full.get('roles_details', [])
            )
            if self.login_screen: self.login_screen.close()
            self.show_main_window(authenticated_user_details_full, self.auth_manager)
        else:
            QMessageBox.warning(self.login_screen, "فشل تسجيل الدخول", "اسم المستخدم أو كلمة المرور غير صحيحة.")

    def show_main_window(self, user_details, auth_manager_instance):
        self.main_window = MainWindow(user_details=user_details, auth_manager=auth_manager_instance)
        self.main_window.logout_signal.connect(self.logout_user)
        self.main_window.show()
        self.setup_alert_checker(self.main_window)

    def logout_user(self):
        print("Executing logout...")
        SessionManager.logout()
        if self.alert_timer: self.alert_timer.stop()
        if self.main_window:
            self.main_window.hide()
            self.main_window.deleteLater()
            self.main_window = None
        self.show_login()

        
    def setup_alert_checker(self, parent_window):
        """
        إعداد وتشغيل المؤقت الذي يقوم بفحص التنبيهات بشكل دوري.
        """
        alert_logic = AlertLogic()

        def run_check():
            print("Running periodic alert check...")
            try:
                triggered_alerts = alert_logic.check_alerts()
                for alert in triggered_alerts:
                    QMessageBox.warning(parent_window, alert['title'], alert['message'])
            except Exception as e:
                print(f"Error in periodic alert check: {e}")

        # إعداد المؤقت للعمل كل 5 دقائق (300,000 ميلي ثانية)
        self.alert_timer = QTimer(parent_window)
        self.alert_timer.timeout.connect(run_check)
        self.alert_timer.start(300000)
        
        # فحص التنبيهات مرة واحدة فور تسجيل الدخول
        run_check()

def main():
    """
    نقطة انطلاق التطبيق.
    """
    app = QApplication(sys.argv)
    os.environ["QT_OPENGL"] = "software"

    # إعدادات لضمان التوافق مع أنظمة العرض المختلفة
    format = QSurfaceFormat()
    format.setDepthBufferSize(24)
    format.setStencilBufferSize(8)
    format.setVersion(2, 0)
    format.setProfile(QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile)
    QSurfaceFormat.setDefaultFormat(format)
    
    controller = ApplicationController()
    controller.start()

    sys.exit(app.exec())

if __name__ == '__main__':
    # إضافة المسار الحالي إلى مسارات بايثون لضمان العثور على الوحدات
    current_dir = os.path.dirname(os.path.abspath(__file__))
    if current_dir not in sys.path:
        sys.path.insert(0, current_dir)

    main()