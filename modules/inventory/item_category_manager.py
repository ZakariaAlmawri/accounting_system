# accounting_system/modules/inventory/item_category_manager.py

from core.db_manager import DBManager
import sqlite3
from typing import Tuple

class ItemCategoryManager:
    def __init__(self):
        self.db_manager = DBManager()

    def _get_next_root_category_code(self) -> str:
        """
        [مُعدَّل] يولد الكود التالي للفئة الرئيسية بترقيم تسلسلي (1, 2, 3, ...).
        """
        query = "SELECT MAX(CAST(category_code AS INTEGER)) FROM ItemCategories WHERE parent_category_id IS NULL"
        try:
            result = self.db_manager.execute_query(query, fetch_one=True)
            last_code = 0
            if result and result[0] is not None:
                # نتأكد من أن الكود لا يحتوي على '-' لضمان أنه جذر
                if '-' not in str(result[0]):
                    last_code = int(result[0])
            return str(last_code + 1)
        except (sqlite3.Error, ValueError) as e:
            print(f"Error getting next root category code: {e}. Defaulting to 1.")
            return "1"

    def _get_next_child_category_code(self, parent_category_id: int) -> str:
        """
        [مُعدَّل] يولد الكود التالي للفئة الفرعية بالشكل (ParentCode-1, ParentCode-2, ...).
        """
        parent_query = "SELECT category_code FROM ItemCategories WHERE id = ?"
        parent_result = self.db_manager.execute_query(parent_query, (parent_category_id,), fetch_one=True)
        if not parent_result or not parent_result['category_code']:
            raise ValueError(f"Parent category with ID {parent_category_id} not found or has no code.")
        parent_code = parent_result['category_code']

        # استعلام للعثور على أعلى رقم تسلسلي فرعي
        child_query = """
            SELECT MAX(CAST(SUBSTR(category_code, LENGTH(?) + 2) AS INTEGER))
            FROM ItemCategories
            WHERE parent_category_id = ? AND category_code LIKE ?
        """
        like_pattern = f"{parent_code}-%"
        last_child_seq = self.db_manager.execute_query(child_query, (parent_code, parent_category_id, like_pattern), fetch_one=True)
        
        next_seq = 1
        if last_child_seq and last_child_seq[0] is not None:
            next_seq = int(last_child_seq[0]) + 1
            
        return f"{parent_code}-{next_seq}"

    def add_item_category(
        self, name: str, description: str = None, parent_category_id: int = None,
        default_revenue_account_id: int = None,
        default_cogs_account_id: int = None,
        default_inventory_account_id: int = None
    ) -> Tuple[int, str]:
        """
        [مُعدَّل] إضافة فئة صنف جديدة مع الحسابات الافتراضية.
        """
        if not name:
            return None, "اسم فئة الصنف مطلوب."
        
        self.db_manager.begin_transaction()
        try:
            if parent_category_id:
                category_code = self._get_next_child_category_code(parent_category_id)
            else:
                category_code = self._get_next_root_category_code()
            
            query = """
                INSERT INTO ItemCategories (
                    name, description, parent_category_id, category_code,
                    default_revenue_account_id, default_cogs_account_id, default_inventory_account_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            params = (
                name, description, parent_category_id, category_code,
                default_revenue_account_id, default_cogs_account_id, default_inventory_account_id
            )
            category_id = self.db_manager.execute_query(query, params, is_transaction_part=True)

            if category_id:
                self.db_manager.commit_transaction()
                return category_id, f"تمت إضافة فئة الصنف '{name}' بنجاح."
            else:
                self.db_manager.rollback_transaction()
                return None, "فشل في إضافة فئة الصنف."
        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error adding item category: {e}")
            if "UNIQUE constraint failed" in str(e):
                return None, f"فئة الصنف بالاسم '{name}' أو الكود المولد موجودة بالفعل."
            return None, f"حدث خطأ أثناء إضافة فئة الصنف: {e}"

    def update_item_category(
        self, category_id, name, description=None, parent_category_id=None,
        default_revenue_account_id=None,
        default_cogs_account_id=None,
        default_inventory_account_id=None
    ):
        """
        [مُعدَّل] تحديث فئة صنف مع تحديث حساباتها الافتراضية.
        """
        if not name:
            return False, "اسم فئة الصنف مطلوب."
        if parent_category_id is not None and int(parent_category_id) == int(category_id):
            return False, "لا يمكن تعيين الفئة كأب لنفسها."

        self.db_manager.begin_transaction()
        try:
            # التحقق من عدم تغيير الأب إذا كان للفئة أبناء (يبقى كما هو)
            original_cat = self.get_item_category_details(category_id)
            original_parent_id = original_cat['parent_category_id'] if original_cat else None
            new_parent_id = int(parent_category_id) if parent_category_id is not None else None
            if original_parent_id != new_parent_id:
                children_count_row = self.db_manager.execute_query("SELECT COUNT(*) FROM ItemCategories WHERE parent_category_id = ?", (category_id,), fetch_one=True, is_transaction_part=True)
                if children_count_row and children_count_row[0] > 0:
                    self.db_manager.rollback_transaction()
                    return False, "لا يمكن تغيير الفئة الأب لهذه الفئة لأنها تحتوي على فئات فرعية."

            query = """
                UPDATE ItemCategories 
                SET name = ?, description = ?, parent_category_id = ?,
                    default_revenue_account_id = ?,
                    default_cogs_account_id = ?,
                    default_inventory_account_id = ?,
                    updated_at = CURRENT_TIMESTAMP 
                WHERE id = ?
            """
            params = (
                name, description, parent_category_id,
                default_revenue_account_id, default_cogs_account_id, default_inventory_account_id,
                category_id
            )
            self.db_manager.execute_query(query, params, is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            return True, f"تم تحديث فئة الصنف '{name}' بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error updating item category: {e}")
            if "UNIQUE constraint failed" in str(e):
                return False, f"اسم فئة الصنف '{name}' مستخدم بالفعل."
            return False, f"حدث خطأ أثناء تحديث فئة الصنف: {e}"

    def get_item_category_details(self, category_id):
        """
        [مُعدَّل] جلب تفاصيل الفئة بما في ذلك الحسابات الافتراضية.
        """
        query = """
            SELECT 
                ic.id, ic.name, ic.description, ic.parent_category_id, ic.category_code,
                ic.default_revenue_account_id, ic.default_cogs_account_id, ic.default_inventory_account_id,
                pic.name as parent_category_name
            FROM ItemCategories ic
            LEFT JOIN ItemCategories pic ON ic.parent_category_id = pic.id
            WHERE ic.id = ?
        """
        result = self.db_manager.execute_query(query, (category_id,), fetch_one=True)
        return dict(result) if result else None
    
    # --- دوال أخرى مساعدة ---
    def delete_item_category(self, category_id):
        # ... (هذه الدالة تبقى كما هي بدون تغيير) ...
        check_usage_query = "SELECT COUNT(*) FROM Items WHERE item_category_id = ?"
        usage_count_row = self.db_manager.execute_query(check_usage_query, (category_id,), fetch_one=True)
        if usage_count_row and usage_count_row[0] > 0:
            return False, f"لا يمكن حذف الفئة لأنها مستخدمة من قبل {usage_count_row[0]} صنف/أصناف."
        check_children_query = "SELECT COUNT(*) FROM ItemCategories WHERE parent_category_id = ?"
        children_count_row = self.db_manager.execute_query(check_children_query, (category_id,), fetch_one=True)
        if children_count_row and children_count_row[0] > 0:
            return False, f"لا يمكن حذف الفئة لأنها فئة رئيسية لـ {children_count_row[0]} فئة/فئات أخرى."
        query = "DELETE FROM ItemCategories WHERE id = ?"
        try:
            self.db_manager.execute_query(query, (category_id,))
            return True, "تم حذف فئة الصنف بنجاح."
        except Exception as e:
            return False, f"حدث خطأ أثناء حذف فئة الصنف: {e}"
            
    def get_all_item_categories_for_selection(self):
        query = "SELECT id, name, category_code FROM ItemCategories ORDER BY category_code"
        return self.db_manager.execute_query(query, fetch_all=True)
        
    def get_all_item_categories_with_parent_name(self):
        query = """
            SELECT ic.id, ic.name, ic.description, ic.category_code, 
                   pic.name as parent_name
            FROM ItemCategories ic
            LEFT JOIN ItemCategories pic ON ic.parent_category_id = pic.id
            ORDER BY ic.category_code
        """
        return self.db_manager.execute_query(query, fetch_all=True)
        
    # في ملف: item_category_manager.py

    def get_chart_of_accounts_for_linking(self):
        """
        [مُعدَّل] جلب الحسابات التي يمكن ربطها كحسابات افتراضية.
        تم إزالة شرط allow_manual_entry للسماح بالربط مع الحسابات الرقابية.
        """
        query = """
            SELECT id, account_code, account_name 
            FROM ChartOfAccounts 
            WHERE is_active = 1
            ORDER BY account_code
        """
        rows = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in rows] if rows else []