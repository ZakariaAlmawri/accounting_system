# accounting_system/modules/common/payment_term_manager.py
from core.db_manager import DBManager

class PaymentTermManager:
    def __init__(self):
        self.db_manager = DBManager()

    def add_payment_term(self, name, description, days_due=0):
        # تم حذف is_active
        query = "INSERT INTO PaymentTerms (name, description, days_due) VALUES (?, ?, ?)"
        term_id = self.db_manager.execute_query(query, (name, description, days_due))
        return term_id, "تمت إضافة شرط الدفع بنجاح." if term_id else "فشل في إضافة شرط الدفع."

    def update_payment_term(self, term_id, name, description, days_due):
        # تم حذف is_active
        query = """
            UPDATE PaymentTerms SET name = ?, description = ?, days_due = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """
        params = ( term_id, name, description,days_due)
        try:
            self.db_manager.execute_query(query, params)
            # طالما لم يحدث استثناء، نعتبر العملية ناجحة
            return True, "تم تحديث شرط الدفع بنجاح."
        except Exception as e:
            # في حالة حدوث أي خطأ من قاعدة البيانات، سيتم التقاطه هنا
            print(f"Database error during warehouse update: {e}")
            return False, "فشل تحديث شرط الدفع بسبب خطأ في قاعدة البيانات."

    def delete_payment_term(self, term_id):
        query = "DELETE FROM PaymentTerms WHERE id = ?"
        params = (term_id,)
        try:
            self.db_manager.execute_query(query, params)

            # بما أن الوحدة تُحذف فعلياً كما ذكرت، والخطأ كان يظهر بسبب أن rows_affected قد تكون 0
            # حتى عند الحذف الناجح، فإننا سنعتبر أن العملية ناجحة طالما لم يحدث استثناء.
            # إذا كنت بحاجة للتحقق مما إذا كان العنصر موجودًا قبل الحذف بشكل مؤكد،
            # ستحتاج إلى تنفيذ استعلام SELECT أولاً للتحقق من وجوده.
            # ولكن لتبسيط الأمر بناءً على وصفك، سنعتبر عدم وجود استثناء كافيًا.
            return True, "تمت عملية الحذف بنجاح." # يمكنك استخدام رسالة نجاح عامة
        except Exception as e:
            # تصحيح الرسائل في حال حدوث خطأ فعلي في قاعدة البيانات
            print(f"Database error during unit deletion: {e}") 
            return False, "فشل حذف شرط الدفع بسبب خطأ في قاعدة البيانات."
        
    def get_payment_term_by_id(self, term_id):
        # SELECT * سيعيد الحقول الموجودة فقط
        query = "SELECT id, name, days_due, description, created_at, updated_at FROM PaymentTerms WHERE id = ?"
        return self.db_manager.execute_query(query, (term_id,), fetch_one=True)

    def get_all_payment_terms(self):
        # تم حذف is_active من SELECT، و active_only
        query = "SELECT id, name, days_due, description, created_at, updated_at FROM PaymentTerms ORDER BY name"
        return self.db_manager.execute_query(query, fetch_all=True)