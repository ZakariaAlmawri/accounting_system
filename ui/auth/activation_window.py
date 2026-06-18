# ui/auth/activation_window.py

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox
from PyQt6.QtCore import Qt, pyqtSignal

class ActivationWindow(QWidget):
    activation_attempt = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تفعيل النظام")
        self.setFixedSize(400, 250)
        self.init_ui()
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.code_input.setFocus()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(15)

        title_label = QLabel("تفعيل نظام المحاسبة")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-size: 18px; font-weight: bold;")

        info_label = QLabel("الرجاء إدخال كود التفعيل الذي تم إرساله للمطور.")
        info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info_label.setWordWrap(True)

        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText("أدخل كود التفعيل هنا")
        self.code_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code_input.returnPressed.connect(self.submit_code)

        self.activate_button = QPushButton("تفعيـــل")
        self.activate_button.setFixedHeight(40)
        self.activate_button.clicked.connect(self.submit_code)

        main_layout.addWidget(title_label)
        main_layout.addWidget(info_label)
        main_layout.addWidget(self.code_input)
        main_layout.addWidget(self.activate_button)
        main_layout.addStretch()

    def submit_code(self):
        code = self.code_input.text()
        if not code:
            QMessageBox.warning(self, "خطأ", "حقل كود التفعيل لا يمكن أن يكون فارغاً.")
            return
        self.activation_attempt.emit(code)