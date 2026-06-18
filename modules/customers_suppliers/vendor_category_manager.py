# accounting_system/modules/customers_suppliers/vendor_category_manager.py

from core.db_manager import DBManager

class VendorCategoryManager:
    def __init__(self):
        self.db_manager = DBManager()

    def add_vendor_category(self, name, description=None):
        """
        إضافة فئة مورد جديدة إلى قاعدة البيانات.
        """
        if not name:
            return None, "اسم فئة المورد مطلوب."
        query = "INSERT INTO VendorCategories (name, description) VALUES (?, ?)"
        try:
            # افترض أن execute_query تُرجع الـ ID مباشرة أو None/False عند الفشل
            # أو تُرجع عدد الصفوف المتأثرة إذا تم استخدام lastrowid بشكل صحيح في db_manager
            category_id = self.db_manager.execute_query(query, (name, description)) 
            
            if category_id:
                return category_id, f"تمت إضافة فئة المورد '{name}' بنجاح."
            else:
                # هذا الجزء قد يعتمد على كيفية إرجاع db_manager.execute_query للـ ID
                # إذا كان يُرجع None عند الفشل في الحصول على ID أو إذا كان الـ INSERT لم يتم
                return None, "فشل في إضافة فئة المورد (لم يتم إرجاع ID أو حدث خطأ غير معروف)."
        except Exception as e:
            print(f"Error adding vendor category: {e}")
            if "UNIQUE constraint failed" in str(e).lower(): # للتعامل مع الأسماء المكررة
                return None, f"فئة المورد '{name}' موجودة بالفعل."
            return None, f"حدث خطأ أثناء إضافة فئة المورد: {e}"

    def update_vendor_category(self, category_id, name, description=None):
        """
        تحديث بيانات فئة مورد موجودة.
        """
        if not name:
            return False, "اسم فئة المورد مطلوب."
        query = "UPDATE VendorCategories SET name = ?, description = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
        try:
            # execute_query يجب أن يُرجع عدد الصفوف المتأثرة أو مؤشر نجاح/فشل
            rows_affected = self.db_manager.execute_query(query, (name, description, category_id))
            if rows_affected is not None and rows_affected > 0:
                 return True, f"تم تحديث فئة المورد '{name}' بنجاح."
            elif rows_affected == 0:
                 return False, "لم يتم العثور على فئة المورد للتحديث أو لم تتغير البيانات."
            else: # rows_affected is None (يعني خطأ في التنفيذ)
                 return False, "فشل تحديث فئة المورد (خطأ في تنفيذ الاستعلام)."

        except Exception as e:
            print(f"Error updating vendor category: {e}")
            if "UNIQUE constraint failed" in str(e).lower():
                return False, f"اسم فئة المورد '{name}' مستخدم بالفعل من قبل فئة أخرى."
            return False, f"حدث خطأ أثناء تحديث فئة المورد: {e}"

    def get_vendor_category_details(self, category_id):
        """
        جلب تفاصيل فئة مورد محددة.
        """
        query = "SELECT id, name, description FROM VendorCategories WHERE id = ?"
        return self.db_manager.execute_query(query, (category_id,), fetch_one=True)

    def get_all_vendor_categories(self):
        """
        جلب جميع فئات الموردين.
        """
        query = "SELECT id, name, description FROM VendorCategories ORDER BY name"
        return self.db_manager.execute_query(query, fetch_all=True)

    def delete_vendor_category(self, category_id):
        """
        حذف فئة مورد.
        يتحقق أولاً إذا كانت الفئة مستخدمة في جدول الموردين (Vendors).
        """
        # افتراض: يوجد جدول 'Vendors' ويحتوي على عمود 'vendor_category_id'
        # لربط الموردين بفئاتهم.
        check_usage_query = "SELECT COUNT(*) FROM Vendors WHERE vendor_category_id = ?"
        try:
            usage_count_row = self.db_manager.execute_query(check_usage_query, (category_id,), fetch_one=True)
            
            if usage_count_row and usage_count_row[0] > 0:
                return False, f"لا يمكن حذف الفئة لأنها مستخدمة من قبل {usage_count_row[0]} مورد/موردين."

            # إذا لم تكن مستخدمة، قم بالحذف
            query = "DELETE FROM VendorCategories WHERE id = ?"
            rows_affected = self.db_manager.execute_query(query, (category_id,)) # أو ما يعادلها
            
            if rows_affected is not None and rows_affected > 0:
                return True, "تم حذف فئة المورد بنجاح."
            elif rows_affected == 0:
                return False, "فشل حذف فئة المورد (لم يتم العثور على الفئة)."
            else: # rows_affected is None
                return False, "فشل حذف فئة المورد (خطأ في تنفيذ الاستعلام)."

        except Exception as e: 
            # قد تحتاج إلى معالجة استثناءات محددة لقاعدة البيانات هنا
            # مثل sqlite3.OperationalError إذا كان جدول Vendors غير موجود
            print(f"Error deleting vendor category: {e}")
            if "no such table: Vendors" in str(e).lower(): # مثال على معالجة خطأ محدد
                 return False, "حدث خطأ أثناء التحقق من استخدام الفئة: جدول الموردين (Vendors) غير موجود."
            return False, f"حدث خطأ أثناء حذف فئة المورد: {e}"