# إضافة ملف جديد purchase_exceptions.py

class PurchaseError(Exception):
    """فئة أساسية لأخطاء وحدة المشتريات"""
    def __init__(self, message, code=None, details=None):
        self.message = message
        self.code = code
        self.details = details
        super().__init__(self.message)

class ValidationError(PurchaseError):
    """خطأ في التحقق من صحة البيانات"""
    pass

class DatabaseError(PurchaseError):
    """خطأ في قاعدة البيانات"""
    pass

class WorkflowError(PurchaseError):
    """خطأ في تدفق العمل"""
    pass

class PermissionError(PurchaseError):
    """خطأ في الصلاحيات"""
    pass
