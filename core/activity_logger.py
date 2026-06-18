# core/activity_logger.py

import json
from .db_manager import DBManager
from .session_manager import SessionManager

class ActivityLogger:
    """واجهة موحدة لتسجيل الأنشطة في جميع وحدات النظام."""

    def __init__(self):
        # كل استدعاء ينشئ كائن DBManager جديد لضمان أن عملية التسجيل
        # لا تتداخل مع أي معاملات قد تكون مفتوحة في منطق العمل الرئيسي.
        self.db_manager = DBManager()

    def log_activity(self, activity_type, table_name=None, record_id=None, details=None, user_id=None):
        """تسجيل نشاط في سجل الأنشطة مع معالجة للأخطاء."""
        
        # <<< بداية التعديل: إضافة معالجة الأخطاء لضمان عدم توقف البرنامج >>>
        try:
            if user_id is None:
                user_id = SessionManager.get_current_user_id()

            details_json = json.dumps(details, ensure_ascii=False) if details is not None else None

            query = """
                INSERT INTO AuditLog (user_id, activity_type, table_name, record_id, details)
                VALUES (?, ?, ?, ?, ?)
            """
            
            params = (user_id, activity_type, table_name, record_id, details_json)
            
            self.db_manager.execute_query(query, params)
        
        except Exception as e:
            # من المهم ألا يتسبب فشل تسجيل النشاط في إيقاف العملية الرئيسية.
            # نطبع الخطأ في الخلفية للمطورين فقط.
            print(f"CRITICAL LOGGING ERROR: Failed to log activity '{activity_type}'. Error: {e}")
        # <<< نهاية التعديل >>>

    def log_login(self, success, username, user_id=None, details=None):
        """تسجيل محاولة تسجيل الدخول."""
        activity_type = "LOGIN_SUCCESS" if success else "LOGIN_FAILURE"
        log_details = {"username": username}
        
        if details:
            log_details.update(details)
        
        self.log_activity(activity_type, details=log_details, user_id=user_id)

    def log_data_access(self, table_name, record_id, action_type, details=None):
        """تسجيل الوصول إلى البيانات أو تعديلها."""
        self.log_activity(action_type, table_name, record_id, details)

    def log_system_event(self, event_type, details=None):
        """تسجيل حدث نظام."""
        self.log_activity(event_type, details=details)