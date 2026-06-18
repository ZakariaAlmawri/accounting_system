# core/activation_manager.py

import smtplib
import ssl
from email.message import EmailMessage
import uuid
from core.db_manager import DBManager

class ActivationManager:
    def __init__(self):
        self.db_manager = DBManager()

    def get_machine_id(self):
        """الحصول على رمز فريد للجهاز."""
        return ':'.join(['{:02x}'.format((uuid.getnode() >> i) & 0xff) for i in range(0,8*6,8)][::-1])

    def send_activation_code_email(self, activation_code):
        """إرسال كود التفعيل إلى بريد المطور."""
        try:
            dev_email_row = self.db_manager.execute_query("SELECT value FROM Settings WHERE key = 'developer_email'", fetch_one=True)
            if not dev_email_row:
                print("Developer email not found in settings.")
                return False
            developer_email = dev_email_row['value']

            # --- إعدادات البريد الإلكتروني ---
            # !! هام: يجب عليك تعديل هذه الإعدادات
            SENDER_EMAIL = "almawryzkrya6@gmail.com"  # ايميلك الذي سترسل منه
            SENDER_PASSWORD = "oaso jkwn dfky yzgv"        # كلمة سر التطبيقات من جوجل
            RECEIVER_EMAIL = developer_email

            subject = "New Accounting System Activation Request"
            body = f"""
            A new user has installed the accounting system.

            Machine ID: {self.get_machine_id()}
            Activation Code: {activation_code}

            Please send the activation code to the customer.
            """

            msg = EmailMessage()
            msg.set_content(body)
            msg['Subject'] = subject
            msg['From'] = SENDER_EMAIL
            msg['To'] = RECEIVER_EMAIL

            context = ssl.create_default_context()
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
                server.login(SENDER_EMAIL, SENDER_PASSWORD)
                server.send_message(msg)
                print("Activation email sent successfully.")
                return True
        except Exception as e:
            print(f"Failed to send activation email: {e}")
            return False

    def generate_and_send_code(self):
        """إنشاء كود التفعيل وإرساله."""
        machine_id = self.get_machine_id()
        activation_code = machine_id[::-1]

        if self.send_activation_code_email(activation_code):
            return activation_code
        return None

    def verify_activation_code(self, entered_code):
        """التحقق من تطابق كود التفعيل."""
        machine_id = self.get_machine_id()
        correct_code = machine_id[::-1]
        return entered_code.strip() == correct_code

    def set_system_as_activated(self):
        """تحديث حالة النظام إلى 'مفعل' في قاعدة البيانات."""
        try:
            self.db_manager.execute_query("UPDATE Settings SET value = 'True' WHERE key = 'is_activated'")
            return True
        except Exception as e:
            print(f"Failed to set system as activated: {e}")
            return False

    def is_activated(self):
        """التحقق مما إذا كان النظام مفعلاً."""
        try:
            row = self.db_manager.execute_query("SELECT value FROM Settings WHERE key = 'is_activated'", fetch_one=True)
            return row and row['value'] == 'True'
        except Exception as e:
            print(f"Error checking activation status: {e}")
            return False