# إضافة ملف جديد: core/permission_checker.py
from core.session_manager import SessionManager
class PermissionChecker:
    """واجهة موحدة للتحقق من الصلاحيات في جميع وحدات النظام."""
    
    @staticmethod
    def can_view(module_name, entity_name=None, record_id=None):
        """التحقق من صلاحية العرض."""
        permission_key = f"{module_name}.view"
        if entity_name:
            permission_key = f"{module_name}.{entity_name}.view"
        
        has_permission = SessionManager.has_permission(permission_key)
        
        # إذا كان هناك record_id، يمكن إضافة تحقق إضافي على مستوى السجل
        if has_permission and record_id is not None:
            # تنفيذ التحقق على مستوى السجل
            pass
        
        return has_permission
    
    @staticmethod
    def can_create(module_name, entity_name=None):
        """التحقق من صلاحية الإنشاء."""
        permission_key = f"{module_name}.create"
        if entity_name:
            permission_key = f"{module_name}.{entity_name}.create"
        
        return SessionManager.has_permission(permission_key)
    
    @staticmethod
    def can_edit(module_name, entity_name=None, record_id=None):
        """التحقق من صلاحية التعديل."""
        permission_key = f"{module_name}.edit"
        if entity_name:
            permission_key = f"{module_name}.{entity_name}.edit"
        
        has_permission = SessionManager.has_permission(permission_key)
        
        # إذا كان هناك record_id، يمكن إضافة تحقق إضافي على مستوى السجل
        if has_permission and record_id is not None:
            # تنفيذ التحقق على مستوى السجل
            pass
        
        return has_permission
    
    @staticmethod
    def can_delete(module_name, entity_name=None, record_id=None):
        """التحقق من صلاحية الحذف."""
        permission_key = f"{module_name}.delete"
        if entity_name:
            permission_key = f"{module_name}.{entity_name}.delete"
        
        has_permission = SessionManager.has_permission(permission_key)
        
        # إذا كان هناك record_id، يمكن إضافة تحقق إضافي على مستوى السجل
        if has_permission and record_id is not None:
            # تنفيذ التحقق على مستوى السجل
            pass
        
        return has_permission
    
    @staticmethod
    def can_print(module_name, entity_name=None):
        """التحقق من صلاحية الطباعة."""
        permission_key = f"{module_name}.print"
        if entity_name:
            permission_key = f"{module_name}.{entity_name}.print"
        
        return SessionManager.has_permission(permission_key)
    
    @staticmethod
    def can_approve(module_name, entity_name=None, record_id=None):
        """التحقق من صلاحية الاعتماد."""
        permission_key = f"{module_name}.approve"
        if entity_name:
            permission_key = f"{module_name}.{entity_name}.approve"
        
        has_permission = SessionManager.has_permission(permission_key)
        
        # إذا كان هناك record_id، يمكن إضافة تحقق إضافي على مستوى السجل
        if has_permission and record_id is not None:
            # تنفيذ التحقق على مستوى السجل
            pass
        
        return has_permission
