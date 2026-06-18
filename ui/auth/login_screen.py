# accounting_system/ui/auth/login_screen.py

from PyQt6.QtWidgets import (
    QWidget, QLabel, QLineEdit, QPushButton, QVBoxLayout, QHBoxLayout,
    QApplication, QSpacerItem, QSizePolicy, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal,QSize
from PyQt6.QtGui import QFont, QIcon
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

class LoginScreen(QWidget):
    # Signal to indicate successful login attempt (username, password)
    # We will use this later to pass data to the main window or logic handler
    login_attempt = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تسجيل الدخول - نظام المحاسبة")
        self.setFixedSize(350, 280) # تعيين حجم ثابت ومناسب لشاشة تسجيل الدخول وزيادته قليلاً للعناصر الجديدة
        self.init_ui()
        self._connect_signals()

        # تعيين التركيز على حقل اسم المستخدم عند فتح الشاشة
        self.username_input.setFocus()

        # ضبط اتجاه الواجهة لليمين لليسار
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

    def init_ui(self):
        """
        Initializes the user interface elements for the login screen.
        """
        main_layout = QVBoxLayout(self) # Main vertical layout
        main_layout.setContentsMargins(30, 30, 30, 30) # زيادة الهوامش لإعطاء مساحة
        main_layout.setSpacing(15) # مسافة أكبر بين العناصر

        # Title Label
        title_label = QLabel("نظام المحاسبة المتكامل")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(title_label)

        # Subtitle or Welcome Message
        welcome_label = QLabel("الرجاء إدخال بيانات تسجيل الدخول")
        welcome_font = QFont()
        welcome_font.setPointSize(10)
        welcome_label.setFont(welcome_font)
        welcome_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(welcome_label)

        # Add a small spacer
        main_layout.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding))

        # Username input with icon
        username_layout = QHBoxLayout()
        username_layout.setSpacing(10) # تباعد بين التسمية وحقل الإدخال

        self.username_label = QLabel("اسم المستخدم:")
        self.username_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter) # محاذاة لليمين

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("أدخل اسم المستخدم")
        # TODO: Add Icon - Requires a resource file or an assets folder
        # Assuming an icon file 'user.png' exists in a path accessible to QIcon
        # إضافة الأيقونة على اليسار (LeadingPosition) لسهولة رؤيتها في الاتجاه العربي
        self.username_input.addAction(QIcon(resource_path("assets/icons/user.png")), QLineEdit.ActionPosition.LeadingPosition)
        self.username_input.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter) # محاذاة النص لليمين

        # في التخطيط الأفقي للغة العربية، التسمية تأتي على اليمين والحقل على اليسار
        username_layout.addWidget(self.username_label)
        username_layout.addWidget(self.username_input)
        # لا حاجة لـ addStretch هنا إذا كنا نستخدم التخطيط الكامل في النموذج الرئيسي

        main_layout.addLayout(username_layout)

        # Password input with icon and toggle button
        password_layout = QHBoxLayout()
        password_layout.setSpacing(10) # تباعد بين التسمية ومجموعة حقل المرور والزر

        self.password_label = QLabel("كلمة المرور:")
        self.password_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter) # محاذاة لليمين

        # تخطيط لحقل كلمة المرور والزر
        password_input_with_button_layout = QHBoxLayout()
        password_input_with_button_layout.setContentsMargins(0,0,0,0)
        password_input_with_button_layout.setSpacing(5) # مسافة صغيرة بين حقل كلمة المرور والزر

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("أدخل كلمة المرور")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password) # إخفاء النص بشكل افتراضي
        self.password_input.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter) # محاذاة النص لليمين

        # TODO: Add Icon - Assuming an icon file 'lock.png' exists
        self.password_input.addAction(QIcon(resource_path("assets/icons/pass.png")), QLineEdit.ActionPosition.LeadingPosition) # أيقونة القفل

        # زر إظهار/إخفاء كلمة المرور
        self.toggle_password_button = QPushButton()
        # TODO: Add Icon - Assuming icons 'eye_show.png' and 'eye_hide.png' exist
        # استخدم أيقونة العين المفتوحة مبدئياً لأن وضع الإخفاء هو الافتراضي
        self.toggle_password_button.setIcon(QIcon(resource_path("assets/icons/passeye.png")))
        self.toggle_password_button.setCheckable(True) # لجعله زر تبديل
        self.toggle_password_button.setFixedSize(30, 30) # حجم صغير ومناسب للزر
        self.toggle_password_button.setIconSize(QSize(20, 20)) # ضبط حجم الأيقونة داخل الزر
        self.toggle_password_button.setToolTip("إظهار / إخفاء كلمة المرور") # تلميح للمستخدم

        password_input_with_button_layout.addWidget(self.password_input)
        password_input_with_button_layout.addWidget(self.toggle_password_button) # أضف الزر بجانب حقل المرور

        # في التخطيط الأفقي للغة العربية، التسمية تأتي على اليمين ومجموعة الحقل/الزر على اليسار
        password_layout.addWidget(self.password_label)
        password_layout.addLayout(password_input_with_button_layout) # أضف تخطيط الحقل والزر إلى تخطيط كلمة المرور الرئيسي
        # لا حاجة لـ addStretch هنا

        main_layout.addLayout(password_layout)

        # Add a small spacer
        main_layout.addSpacerItem(QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed))

        # Login Button
        self.login_button = QPushButton("تسجيل الدخول")
        self.login_button.setObjectName("loginButton") # اسم كائن للتنسيق
        # TODO: Add Icon (e.g. "assets/icons/login.png")
        # self.login_button.setIcon(QIcon("assets/icons/login.png"))
        self.login_button.setFixedHeight(40)
        # تنسيقات CSS المذكورة في الكود الأصلي
        self.login_button.setStyleSheet("""
            QPushButton {
                background-color: #007bff;
                color: white;
                border-radius: 5px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #0056b3;
            }
            QPushButton:pressed {
                background-color: #004085;
            }
        """)
        main_layout.addWidget(self.login_button)

        # Status Label (for error messages or success messages)
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: red;") # Default to red for errors
        main_layout.addWidget(self.status_label)

        # Add a spacer at the bottom to push content upwards
        main_layout.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding))

        # تم تعيين اتجاه الواجهة في __init__

    def _connect_signals(self):
        """ربط الإشارات بالدوال."""
        self.login_button.clicked.connect(self.handle_login_click)
        self.toggle_password_button.toggled.connect(self.toggle_password_visibility)

        # ربط إشارة returnPressed في حقل كلمة المرور
        self.password_input.returnPressed.connect(self.handle_login_click)
        # يمكن ربطها أيضاً في حقل اسم المستخدم إذا أردت الانتقال لكلمة المرور ثم تسجيل الدخول بـ Enter
        # self.username_input.returnPressed.connect(self.password_input.setFocus)


    def handle_login_click(self):
        """
        Handles the login button click event or Enter key press in password field.
        Emits the signal with username and password.
        """
        username = self.username_input.text().strip()
        password = self.password_input.text() # لا نقوم بإزالة المسافات من كلمة المرور

        if not username or not password:
            self.status_label.setText("الرجاء إدخال اسم المستخدم وكلمة المرور.")
            # تعيين التركيز على الحقل الناقص
            if not username: self.username_input.setFocus()
            else: self.password_input.setFocus()
            return

        print(f"Login attempt with Username: {username}") # لا تطبع كلمة المرور لأسباب أمنية
        self.status_label.setText("") # Clear previous messages

        # انبعاث الإشارة لـ ApplicationController للتعامل مع منطق المصادقة
        self.login_attempt.emit(username, password)

    def toggle_password_visibility(self, checked):
        """تبديل إظهار/إخفاء كلمة المرور وتغيير أيقونة الزر."""
        if checked:
            self.password_input.setEchoMode(QLineEdit.EchoMode.Normal) # إظهار النص
            self.toggle_password_button.setIcon(QIcon(resource_path("assets/icons/eye_hide.png"))) # أيقونة العين المغلقة
        else:
            self.password_input.setEchoMode(QLineEdit.EchoMode.Password) # إخفاء النص
            self.toggle_password_button.setIcon(QIcon(resource_path("assets/icons/eye_show.png"))) # أيقونة العين المفتوحة


    def set_status_message(self, message: str, is_error: bool = True):
        """Sets a status message with appropriate styling."""
        self.status_label.setStyleSheet("color: red;" if is_error else "color: green;")
        self.status_label.setText(message)


    def clear_fields(self):
        """Clears the input fields and status message."""
        self.username_input.clear()
        self.password_input.clear()
        self.status_label.setText("")
        self.username_input.setFocus() # إعادة التركيز لحقل اسم المستخدم


# To test this screen independently (optional)
if __name__ == '__main__':
    import sys
    from PyQt6.QtWidgets import QApplication, QMessageBox # إضافة QMessageBox للاختبار

    app = QApplication(sys.argv)

    # --- محاكاة AuthManager لاستخدامه في الاختبار إذا لزم الأمر ---
    # (هذا فقط إذا أردت اختبار الاستجابة الوهمية لتسجيل الدخول داخل هذا الملف)
    class DummyAuthManagerForLogin:
         def authenticate_user(self, username, password):
             print(f"[Test Mode] Dummy authenticate_user called for {username}")
             # محاكاة نجاح تسجيل الدخول لمستخدم وهمي يملك بيانات أساسية
             if username == "test" and password == "pass":
                 # أرجع قاموس يشبه ما يرجعه AuthManager الحقيقي عند النجاح
                 return {
                     "id": 1,
                     "username": "test",
                     "full_name": "مستخدم الاختبار",
                     "roles_details": [{"role_name": "Admin", "permissions": ["users.view", "items.view"]}] # مثال على تفاصيل الأدوار والصلاحيات
                 }
             else:
                 return None # فشل تسجيل الدخول

    # --- محاكاة SessionManager للاختبار (اختياري هنا، الأهم في Controller) ---
    # (هذا فقط إذا أردت محاكاة ما يحدث *بعد* نجاح تسجيل الدخول ضمن الاختبار المستقل لهذه الواجهة)
    class DummySessionManagerForLogin:
        @staticmethod
        def initialize(auth_manager_instance): print("[Test Mode] SessionManager.initialize called.")
        @staticmethod
        def login(user_id, username, full_name, roles_details):
             print(f"[Test Mode] Dummy SessionManager.login called for user_id={user_id}, username={username}")
             print(f"  Roles Details: {roles_details}")
        @staticmethod
        def get_current_user_id(): return 1 # مثال
        @staticmethod
        def get_current_user_details(): return {"id": 1, "username": "test", "full_name": "مستخدم الاختبار"}
        @staticmethod
        def has_permission(permission_key):
             print(f"[Test Mode] SessionManager.has_permission called for {permission_key}")
             return True # امنح كل الصلاحيات في وضع الاختبار الوهمي هذا

    # --- إنشاء النافذة وتوصيل الإشارة ---
    login_widget = LoginScreen()

    # ربط إشارة login_attempt بدالة معالجة وهمية للاختبار
    def handle_dummy_login_attempt(username, password):
        print(f"Test Login Attempt Signal Emitted: Username={username}, Password={password}")

        # هنا يمكنك استدعاء AuthManager الوهمي
        # dummy_auth = DummyAuthManagerForLogin()
        # user_details = dummy_auth.authenticate_user(username, password)
        # if user_details:
        #     print("Dummy Authentication Successful")
        #     # هنا يمكنك محاكاة تهيئة SessionManager والانتقال للنافذة الرئيسية
        #     # DummySessionManagerForLogin.initialize(dummy_auth)
        #     # DummySessionManagerForLogin.login(user_details['id'], user_details['username'], user_details['full_name'], user_details.get('roles_details', []))
        #     # QMessageBox.information(login_widget, "نجاح وهمي", "تم تسجيل الدخول بنجاح (محاكاة الكونترولر).")
        # else:
        #     QMessageBox.warning(login_widget, "فشل وهمي", "بيانات الدخول غير صحيحة (محاكاة الكونترولر).")


    # login_widget.login_attempt.connect(handle_dummy_login_attempt) # يمكنك تفعيل هذا السطر للاختبار المستقل

    login_widget.show()
    sys.exit(app.exec())