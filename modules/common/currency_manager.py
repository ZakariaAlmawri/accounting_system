# accounting_system/modules/common/currency_manager.py
from core.db_manager import DBManager

class CurrencyManager:
    def __init__(self):
        self.db_manager = DBManager()

    def add_currency(self, code, name, symbol, exchange_rate=1.0, is_base=0):
        # تم حذف is_active من الاستعلام والمعلمات
        if is_base:
            base_exists_query = "SELECT 1 FROM Currencies WHERE is_base_currency = 1"
            if self.db_manager.execute_query(base_exists_query, fetch_one=True):
                return None, "لا يمكن إضافة عملة أساسية جديدة، توجد عملة أساسية واحدة بالفعل في النظام."
        # --- نهاية التعديل ---

        query = """
            INSERT INTO Currencies (currency_code, currency_name, symbol, exchange_rate, is_base_currency)
            VALUES (?, ?, ?, ?, ?)
        """
        # تم حذف is_active من tuple المعلمات
        currency_id = self.db_manager.execute_query(query, (code, name, symbol, exchange_rate, is_base))
        return currency_id, "تمت إضافة العملة بنجاح." if currency_id else "فشل في إضافة العملة."

    def update_currency(self, currency_id, code, name, symbol, exchange_rate, is_base):
        # تم حذف is_active من الاستعلام والمعلمات
        query = """
            UPDATE Currencies SET
                currency_code = ?, currency_name = ?, symbol = ?, exchange_rate = ?,
                is_base_currency = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """
        # تم حذف is_active من tuple المعلمات
        success = self.db_manager.execute_query(query, (code, name, symbol, exchange_rate, is_base, currency_id))
        return success, "تم تحديث العملة بنجاح." if success else "فشل في تحديث العملة."

    def delete_currency(self, currency_id):
        query = "DELETE FROM Currencies WHERE id = ?"
        success = self.db_manager.execute_query(query, (currency_id,))
        return success, "تم حذف العملة بنجاح." if success else "فشل في حذف العملة."

    def get_currency_by_id(self, currency_id):
        # SELECT * سيعيد الحقول الموجودة فقط. تأكد أن is_active غير موجود في تعريف الجدول.
        # بناءً على database_setup.py، جدول Currencies لا يحتوي على is_active.
        query = "SELECT id, currency_code, currency_name, symbol, exchange_rate, is_base_currency, created_at, updated_at FROM Currencies WHERE id = ?"
        return self.db_manager.execute_query(query, (currency_id,), fetch_one=True)

    def get_all_currencies(self):
        # تأكد أن is_active غير موجود في تعريف الجدول.
        query = "SELECT id, currency_code, currency_name, symbol, exchange_rate, is_base_currency FROM Currencies ORDER BY currency_code"
        return self.db_manager.execute_query(query, fetch_all=True)