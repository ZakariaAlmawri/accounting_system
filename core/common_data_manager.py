# core/common_data_manager.py

from .db_manager import DBManager
import sqlite3 # قد تحتاجها للتعامل مع أنواع أخطاء محددة من DBManager

class CommonDataManager:
    def __init__(self, db_path=None):
        # يستخدم DBManager للوصول إلى قاعدة البيانات
        self.db_manager = DBManager(db_name=db_path) if db_path else DBManager()
        print("CommonDataManager initialized.")

    def get_all_currencies_for_selection(self):
        """
        يجلب جميع العملات النشطة والمتاحة للاختيار في القوائم المنسدلة ونحوها.
        يعيد قائمة من القواميس تحتوي على id والاسم (وربما رموز العملة).
        """
        # افترض وجود جدول Currencies مع حقول id, name, is_active
        query = "SELECT id, name, symbol FROM Currencies WHERE is_active = 1 ORDER BY name"
        try:
            currencies = self.db_manager.execute_query(query, fetch_all=True)
            # تحويل sqlite3.Row إلى dict إذا لزم الأمر، أو استخدمها مباشرة إذا DBManager يعيد dict/Row
            return [dict(c) for c in currencies] if currencies else []
        except Exception as e:
            print(f"Error fetching currencies: {e}")
            return [] # عودة بقائمة فارغة في حالة الخطأ

    # <--- هنا يمكنك إضافة دوال أخرى لجلب البيانات الأساسية ---
    def get_all_units_of_measure_for_selection(self):
         """يجلب جميع وحدات القياس النشطة."""
         query = "SELECT id, name FROM UnitsOfMeasure WHERE is_active = 1 ORDER BY name"
         try:
             uoms = self.db_manager.execute_query(query, fetch_all=True)
             return [dict(u) for u in uoms] if uoms else []
         except Exception as e:
             print(f"Error fetching units of measure: {e}")
             return []

    def get_all_payment_terms_for_selection(self):
         """يجلب جميع شروط الدفع النشطة."""
         query = "SELECT id, name, due_days FROM PaymentTerms WHERE is_active = 1 ORDER BY name"
         try:
             terms = self.db_manager.execute_query(query, fetch_all=True)
             return [dict(t) for t in terms] if terms else []
         except Exception as e:
             print(f"Error fetching payment terms: {e}")
             return []

    def get_all_warehouses_for_selection(self):
         """يجلب جميع المخازن النشطة."""
         query = "SELECT id, name FROM Warehouses WHERE is_active = 1 ORDER BY name"
         try:
             warehouses = self.db_manager.execute_query(query, fetch_all=True)
             return [dict(w) for w in warehouses] if warehouses else []
         except Exception as e:
             print(f"Error fetching warehouses: {e}")
             return []

    def get_all_customer_categories_for_selection(self):
         """يجلب جميع فئات العملاء النشطة."""
         query = "SELECT id, name FROM CustomerCategories WHERE is_active = 1 ORDER BY name"
         try:
             categories = self.db_manager.execute_query(query, fetch_all=True)
             return [dict(c) for c in categories] if categories else []
         except Exception as e:
             print(f"Error fetching customer categories: {e}")
             return []

    def get_all_item_categories_for_selection(self):
         """يجلب جميع فئات الأصناف النشطة."""
         query = "SELECT id, name FROM ItemCategories WHERE is_active = 1 ORDER BY name"
         try:
             categories = self.db_manager.execute_query(query, fetch_all=True)
             return [dict(c) for c in categories] if categories else []
         except Exception as e:
             print(f"Error fetching item categories: {e}")
             return []

    def get_all_customers_suppliers_for_selection(self, customer_type=None, supplier_type=None):
        """يجلب العملاء أو الموردين أو كلاهما للاختيار."""
        query = "SELECT id, name, type FROM CustomersSuppliers WHERE is_active = 1"
        params = []
        conditions = []

        if customer_type and supplier_type:
            conditions.append("(type = ? OR type = ?)")
            params.extend([customer_type, supplier_type])
        elif customer_type:
            conditions.append("type = ?")
            params.append(customer_type)
        elif supplier_type:
            conditions.append("type = ?")
            params.append(supplier_type)

        if conditions:
            query += " AND " + " AND ".join(conditions)

        query += " ORDER BY name"

        try:
            entities = self.db_manager.execute_query(query, params, fetch_all=True)
            return [dict(e) for e in entities] if entities else []
        except Exception as e:
            print(f"Error fetching customers/suppliers: {e}")
            return []

    # <--- نهاية إضافة دوال أخرى لجلب البيانات الأساسية ---

# كود اختبار لـ CommonDataManager (اختياري)
if __name__ == "__main__":
    print("Testing CommonDataManager...")
    # تحتاج إلى قاعدة بيانات مهيأة تحتوي على الجداول المناسبة (العملات، وحدات القياس، إلخ)
    # وتشغيل database_setup_updated.py أولاً

    # إنشاء CommonDataManager (سيستخدم DBManager الذي يتصل بالمسار الافتراضي أو المحدد)
    cdm = CommonDataManager()

    # اختبار جلب العملات
    currencies_list = cdm.get_all_currencies_for_selection()
    print("\nCurrencies:", currencies_list)

    # اختبار جلب وحدات القياس
    uoms_list = cdm.get_all_units_of_measure_for_selection()
    print("\nUnits of Measure:", uoms_list)

    # ... اختبر الدوال الأخرى ...