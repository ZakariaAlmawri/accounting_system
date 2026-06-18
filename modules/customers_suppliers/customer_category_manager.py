# accounting_system/modules/customers_suppliers/customer_category_manager.py
# أو يمكنك إضافة هذه الدوال إلى CustomerSupplierManager إذا كان ذلك أنسب

from core.db_manager import DBManager

class CustomerCategoryManager:
    def __init__(self):
        self.db_manager = DBManager()

    def add_customer_category(self, name, description=None):
        if not name:
            return None, "اسم فئة العميل مطلوب."
        query = "INSERT INTO CustomerCategories (name, description) VALUES (?, ?)"
        try:
            # قم بإزالة return_last_row_id=True
            category_id = self.db_manager.execute_query(query, (name, description)) 
            
            if category_id: # افترض أن execute_query تُرجع الـ ID مباشرة أو None/False عند الفشل
                return category_id, f"تمت إضافة فئة العميل '{name}' بنجاح."
            else:
                # إذا كانت execute_query لا تُرجع ID ولكن لا تثير استثناءً عند الفشل هنا
                # قد تحتاج إلى التحقق من cursor.lastrowid إذا كان db_manager يسمح بذلك
                # أو التأكد من أن db_manager يثير استثناءً واضحًا عند فشل الـ INSERT
                return None, "فشل في إضافة فئة العميل (لم يتم إرجاع ID أو حدث خطأ غير معروف)."
        except Exception as e:
            print(f"Error adding customer category: {e}")
            if "UNIQUE constraint failed" in str(e): # للتعامل مع الأسماء المكررة
                return None, f"فئة العميل '{name}' موجودة بالفعل."
            return None, f"حدث خطأ أثناء إضافة فئة العميل: {e}"

    def update_customer_category(self, category_id, name, description=None):
        if not name:
            return False, "اسم فئة العميل مطلوب."
        query = "UPDATE CustomerCategories SET name = ?, description = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
        try:
            # execute_query يجب أن يُرجع عدد الصفوف المتأثرة أو مؤشر نجاح/فشل
            # افترض أنه يُرجع True عند النجاح إذا لم يُرجع عدد الصفوف
            success = self.db_manager.execute_query(query, (name, description, category_id)) # أو ما يعادلها
            if success is not None: # أو if success > 0 إذا كان يُرجع عدد الصفوف
                 return True, f"تم تحديث فئة العميل '{name}' بنجاح."
            else:
                 return False, "لم يتم العثور على فئة العميل للتحديث أو لم تتغير البيانات."
        except Exception as e:
            print(f"Error updating customer category: {e}")
            if "UNIQUE constraint failed" in str(e):
                return False, f"اسم فئة العميل '{name}' مستخدم بالفعل من قبل فئة أخرى."
            return False, f"حدث خطأ أثناء تحديث فئة العميل: {e}"

    def get_customer_category_details(self, category_id):
        query = "SELECT id, name, description FROM CustomerCategories WHERE id = ?"
        return self.db_manager.execute_query(query, (category_id,), fetch_one=True)

    def get_all_customer_categories(self):
        query = "SELECT id, name, description FROM CustomerCategories ORDER BY name"
        return self.db_manager.execute_query(query, fetch_all=True)

    def delete_customer_category(self, category_id):
        # قبل الحذف، تحقق مما إذا كانت الفئة مستخدمة في جدول Customers
        check_usage_query = "SELECT COUNT(*) FROM Customers WHERE customer_category_id = ?"
        usage_count_row = self.db_manager.execute_query(check_usage_query, (category_id,), fetch_one=True)
        
        if usage_count_row and usage_count_row[0] > 0:
            return False, f"لا يمكن حذف الفئة لأنها مستخدمة من قبل {usage_count_row[0]} عميل/عملاء."

        query = "DELETE FROM CustomerCategories WHERE id = ?"
        try:
            # افترض أن execute_query يُرجع True عند النجاح
            success = self.db_manager.execute_query(query, (category_id,))
            if success:
                return True, "تم حذف فئة العميل بنجاح."
            else:
                return False, "فشل حذف فئة العميل أو لم يتم العثور عليها."
        except Exception as e: # خصوصًا sqlite3.IntegrityError إذا كانت هناك قيود تمنع الحذف
            print(f"Error deleting customer category: {e}")
            return False, f"حدث خطأ أثناء حذف فئة العميل: {e}"