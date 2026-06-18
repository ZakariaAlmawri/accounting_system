# accounting_system/modules/common/unit_of_measure_manager.py
from core.db_manager import DBManager

class UnitOfMeasureManager:
    def __init__(self):
        self.db_manager = DBManager()

    def add_unit(self, name, abbreviation):
        # تم حذف is_active
        query = "INSERT INTO UnitOfMeasures (name, abbreviation) VALUES (?, ?)"
        unit_id = self.db_manager.execute_query(query, (name, abbreviation))
        return unit_id, "تمت إضافة وحدة القياس بنجاح." if unit_id else "فشل في إضافة وحدة القياس."

    def update_unit(self, unit_id, name, abbreviation):
        # تم حذف is_active
        query = """
            UPDATE UnitOfMeasures SET name = ?, abbreviation = ?
            WHERE id = ?
        """
        params = (name, abbreviation, unit_id)
        try:
            self.db_manager.execute_query(query, params)
            # طالما لم يحدث استثناء، نعتبر العملية ناجحة
            return True, "تم تحديث الوحدة بنجاح."
        except Exception as e:
            # في حالة حدوث أي خطأ من قاعدة البيانات، سيتم التقاطه هنا
            print(f"Database error during warehouse update: {e}")
            return False, "فشل تحديث الوحدة بسبب خطأ في قاعدة البيانات."

    def delete_unit(self, unit_id):
        query = "DELETE FROM UnitOfMeasures WHERE id = ?"
        params = (unit_id,)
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
            return False, "فشل حذف الوحدة بسبب خطأ في قاعدة البيانات."
        
    def get_unit_by_id(self, unit_id):
        # تم حذف is_active من SELECT إذا كان موجودًا، بناءً على database_setup.py
        # SELECT * سيعيد الحقول الموجودة فقط
        query = "SELECT id, name, abbreviation, created_at, updated_at FROM UnitOfMeasures WHERE id = ?"
        return self.db_manager.execute_query(query, (unit_id,), fetch_one=True)

    def get_all_units(self):
        # تم حذف is_active من SELECT، و active_only
        query = "SELECT id, name, abbreviation, created_at, updated_at FROM UnitOfMeasures ORDER BY name"
        return self.db_manager.execute_query(query, fetch_all=True)