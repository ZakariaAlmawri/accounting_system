from core.db_manager import DBManager # افتراض أن db_manager.py في مجلد core
from PyQt6.QtCore import QDate
import sqlite3
from typing import Tuple, List, Dict, Union, Optional
from core.activity_logger import ActivityLogger # <<< إضافة جديدة
from core.accounting_manager import AccountingManager # <<< تعديل 1: إضافة استيراد
import traceback


class ItemManager:
    def __init__(self):
        self.db_manager = DBManager()
        self.activity_logger = ActivityLogger()
      #  self.accounting_manager = AccountingManager()

    def get_stockable_items_for_bulk_ob(self, category_id: int = None) -> List[Dict]:
        """
        [مُصحح] يجلب الأصناف القابلة للتخزين مع اسم وحدتها الأساسية، مع إمكانية الفلترة حسب الفئة.
        """
        query = """
            SELECT 
                i.id, 
                i.item_code, 
                i.name_ar, 
                i.inventory_account_id,
                i.default_purchase_price,
                uom.name as base_unit_name  -- <<< تم إضافة هذا الحقل
            FROM Items i
            LEFT JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id -- <<< تم إضافة هذا الربط
            WHERE i.is_active = 1 AND i.item_type = 'Stockable' 
        """
        params = []
        
        if category_id:
            query += " AND i.item_category_id = ?"
            params.append(category_id)
            
        query += " ORDER BY i.item_code"
        
        items = self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        return [dict(row) for row in items] if items else []
    
    def get_item_units(self, item_id: int) -> list:
        """
        تجلب قائمة بجميع الوحدات المتاحة لصنف معين، بما في ذلك الوحدة الأساسية ووحدات التحويل.
        
        Args:
            item_id (int): معرّف الصنف.

        Returns:
            list: قائمة من القواميس، كل قاموس يحتوي على 'id' و 'name' للوحدة.
        """
        if not item_id:
            return []

        # الاستعلام الأول: جلب الوحدة الأساسية للصنف
        base_unit_query = """
            SELECT uom.id, uom.name
            FROM Items i
            JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.id = ?
        """
        
        # الاستعلام الثاني: جلب جميع وحدات التحويل المعرفة لهذا الصنف
        conversion_units_query = """
            SELECT uom.id, uom.name
            FROM UnitOfMeasureConversions conv
            JOIN UnitOfMeasures uom ON conv.from_uom_id = uom.id
            WHERE conv.item_id = ?
        """
        
        try:
            # استخدام set لتجنب تكرار الوحدات إذا تم تعريف الوحدة الأساسية في التحويلات بالخطأ
            available_units = {}

            # تنفيذ الاستعلام الأول
            base_unit_row = self.db_manager.execute_query(base_unit_query, (item_id,), fetch_one=True)
            if base_unit_row:
                available_units[base_unit_row['id']] = {'id': base_unit_row['id'], 'name': base_unit_row['name']}

            # تنفيذ الاستعلام الثاني
            conversion_units_rows = self.db_manager.execute_query(conversion_units_query, (item_id,), fetch_all=True)
            if conversion_units_rows:
                for row in conversion_units_rows:
                    available_units[row['id']] = {'id': row['id'], 'name': row['name']}
            
            # تحويل القاموس إلى قائمة وإرجاعها
            return list(available_units.values())

        except Exception as e:
            print(f"Error fetching item units for item_id {item_id}: {e}")
            return []
        

    def get_conversion_factor_between_units(self, item_id: int, from_uom_id: int, to_uom_id: int) -> float:
        """
        [جديد] يحسب معامل التحويل بين أي وحدتين مرتبطتين بنفس الصنف.
        المنطق: (A -> Base) / (B -> Base) = (A -> B)
        """
        if from_uom_id == to_uom_id:
            return 1.0

        try:
            # الحصول على معامل التحويل من الوحدة المصدر إلى الوحدة الأساسية
            from_factor_to_base = self.get_conversion_factor(item_id, from_uom_id)
            
            # الحصول على معامل التحويل من الوحدة الهدف إلى الوحدة الأساسية
            to_factor_to_base = self.get_conversion_factor(item_id, to_uom_id)

            if to_factor_to_base == 0:
                # هذا لا يجب أن يحدث في الحالة الطبيعية ولكن كإجراء وقائي
                raise ValueError("معامل تحويل الوحدة الهدف لا يمكن أن يكون صفرًا.")

            # معامل التحويل من المصدر إلى الهدف هو حاصل قسمة المعاملين
            return from_factor_to_base / to_factor_to_base

        except ValueError as e:
            # إذا فشلت أي من دوال get_conversion_factor
            print(f"Error calculating conversion factor between units for item {item_id}: {e}")
            return 1.0 # إرجاع 1.0 كقيمة آمنة لمنع توقف البرنامج


    def add_bulk_opening_balances(self, items_data: list, common_data: dict) -> Tuple[bool, str]:
        """
        [النسخة النهائية] إضافة أرصدة افتتاحية باستخدام حساب المخزون العام.
        """
        required_keys = ['warehouse_id', 'warehouse_account_id', 'opening_date', 'equity_account_id', 'user_id']
        if not all(key in common_data for key in required_keys):
            return False, "بيانات أساسية ناقصة (المخزن، حساب المخزن، التاريخ، الحساب المقابل، المستخدم)."

        # <<< تم جلب حساب المخزن من البيانات المشتركة >>>
        inventory_account_id = common_data['warehouse_account_id']

        self.db_manager.begin_transaction()
        try:
            grand_total_value = 0
            
            # المرور على الأصناف لحساب القيم
            for item in items_data:
                factor = self.get_conversion_factor(item['item_id'], item['unit_of_measure_id'], is_transaction_part=True)
                quantity_base = item['quantity'] * factor
                cost_base = item['unit_cost'] / factor if factor != 0 else 0
                total_value = quantity_base * cost_base
                
                grand_total_value += total_value
                item['quantity_base'] = quantity_base
                item['cost_base'] = cost_base
                item['total_value'] = total_value

            if grand_total_value <= 0:
                self.db_manager.rollback_transaction()
                return False, "القيمة الإجمالية للأرصدة يجب أن تكون أكبر من صفر."

            # إنشاء رأس القيد
            am = AccountingManager(self.db_manager)
            journal_number = am._get_next_voucher_number("JV") 
            journal_description = f"إثبات الأرصدة الافتتاحية للمخزون بتاريخ {common_data['opening_date']}"
            journal_id = self.db_manager.execute_query(
                "INSERT INTO Journals (journal_number, journal_date, description, source_document_type, created_by_user_id, is_posted, posted_by_user_id, posted_at) VALUES (?, ?, ?, 'InventoryOpeningBalance', ?, 1, ?, CURRENT_TIMESTAMP)",
                (journal_number, common_data['opening_date'], journal_description, common_data['user_id'], common_data['user_id']),
                is_transaction_part=True
            )
            if not journal_id:
                raise Exception("فشل في إنشاء رأس القيد المحاسبي.")

            # حفظ التفاصيل
            for item in items_data:
                # <<< استخدام حساب المخزن العام بدلًا من حساب الصنف >>>
                line_desc_debit = f"رصيد افتتاحي للصنف: {item['name_ar']}"
                self.db_manager.execute_query(
                    "INSERT INTO JournalEntryLines (journal_id, account_id, debit_amount, description) VALUES (?, ?, ?, ?)",
                    (journal_id, inventory_account_id, item['total_value'], line_desc_debit),
                    is_transaction_part=True
                )

                # ... (باقي كود حفظ السجلات وحركات المخزون كما هو)
                ob_id = self.db_manager.execute_query(
                    "INSERT INTO InventoryOpeningBalances (item_id, warehouse_id, opening_date, unit_of_measure_id, quantity_in_selected_unit, price_in_selected_unit, quantity_in_base_unit, unit_cost, total_value, journal_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (item['item_id'], common_data['warehouse_id'], common_data['opening_date'], item['unit_of_measure_id'], item['quantity'], item['unit_cost'], item['quantity_base'], item['cost_base'], item['total_value'], journal_id),
                    is_transaction_part=True
                )
                self.db_manager.execute_query(
                    "INSERT INTO InventoryTransactions (item_id, warehouse_id, transaction_type, transaction_date, quantity_in, unit_cost, total_value, reference_document_type, reference_document_id, journal_id) VALUES (?, ?, 'InventoryOpeningBalance', ?, ?, ?, ?, 'InventoryOpeningBalance', ?, ?)",
                    (item['item_id'], common_data['warehouse_id'], common_data['opening_date'], item['quantity_base'], item['cost_base'], item['total_value'], ob_id, journal_id),
                    is_transaction_part=True
                )
                self._update_item_warehouse_stock_on_add(
                    item['item_id'], common_data['warehouse_id'], item['quantity_base'], item['total_value'], is_transaction_part=True
                )

            # إضافة الطرف الدائن
            self.db_manager.execute_query(
                "INSERT INTO JournalEntryLines (journal_id, account_id, credit_amount, description) VALUES (?, ?, ?, ?)",
                (journal_id, common_data['equity_account_id'], grand_total_value, "مقابل إجمالي الأرصدة الافتتاحية للمخزون"),
                is_transaction_part=True
            )

            self.db_manager.commit_transaction()
            # ... (باقي كود تسجيل النشاط والرسالة النهائية)
            details = {'items_count': len(items_data), 'warehouse_id': common_data['warehouse_id'], 'total_value': grand_total_value}
            self.activity_logger.log_activity("INVENTORY_OPENING_BALANCE_ADDED", journal_id, "InventoryOpeningBalances", details, user_id=common_data['user_id'])
            return True, f"تم حفظ عدد {len(items_data)} من الأرصدة بنجاح تحت القيد رقم {journal_number}."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"ERROR in add_bulk_opening_balances: {e}")
            return False, f"فشلت العملية. خطأ: {e}"
        
    # --- [جديد] دالة مساعدة لتحديث رصيد المخزن عند الإضافة الأولية ---
    def _update_item_warehouse_stock_on_add(self, item_id, warehouse_id, quantity, total_value, is_transaction_part=False):
        """
        تحديث رصيد المخزن عند إضافة كمية جديدة (مثل الأرصدة الافتتاحية أو المشتريات).
        """
        stock_check = self.db_manager.execute_query(
            "SELECT id, current_quantity, average_cost FROM ItemWarehouseStock WHERE item_id = ? AND warehouse_id = ?",
            (item_id, warehouse_id),
            fetch_one=True,
            is_transaction_part=is_transaction_part
        )
        
        unit_cost = total_value / quantity if quantity > 0 else 0

        if stock_check:
            # تحديث السجل الموجود
            old_qty = stock_check['current_quantity']
            old_avg_cost = stock_check['average_cost'] or 0
            old_total_value = old_qty * old_avg_cost
            
            new_qty = old_qty + quantity
            new_total_value = old_total_value + total_value
            new_avg_cost = new_total_value / new_qty if new_qty > 0 else 0
            
            self.db_manager.execute_query(
                "UPDATE ItemWarehouseStock SET current_quantity = ?, average_cost = ? WHERE id = ?",
                (new_qty, new_avg_cost, stock_check['id']),
                is_transaction_part=is_transaction_part
            )
        else:
            # إضافة سجل جديد
            self.db_manager.execute_query(
                "INSERT INTO ItemWarehouseStock (item_id, warehouse_id, current_quantity, average_cost) VALUES (?, ?, ?, ?)",
                (item_id, warehouse_id, quantity, unit_cost),
                is_transaction_part=is_transaction_part
            )

    def generate_next_item_code(self, category_id: int) -> str:
        """
        [مُعدَّل] يولد كود الصنف التالي بالشكل (CategoryCode-1, CategoryCode-2, ...).
        """
        if not category_id:
            raise ValueError("Category ID is required to generate an item code.")
        
        cat_query = "SELECT category_code FROM ItemCategories WHERE id = ?"
        cat_result = self.db_manager.execute_query(cat_query, (category_id,), fetch_one=True)
        if not cat_result or not cat_result['category_code']:
            raise ValueError(f"Category with ID {category_id} not found or has no category_code.")
        
        category_code = cat_result['category_code']
        
        # استعلام للعثور على أعلى رقم تسلسلي للصنف داخل الفئة
        item_query = """
            SELECT MAX(CAST(SUBSTR(item_code, LENGTH(?) + 2) AS INTEGER))
            FROM Items
            WHERE item_code LIKE ?
        """
        search_pattern = f"{category_code}-%"
        last_item_seq = self.db_manager.execute_query(item_query, (category_code, search_pattern), fetch_one=True)
        
        next_seq = 1
        if last_item_seq and last_item_seq[0] is not None:
            next_seq = int(last_item_seq[0]) + 1
        
        return f"{category_code}-{next_seq}"


    def get_low_stock_items_count(self, default_reorder_level_if_null: int = 5) -> int:
        """
        جلب عدد الأصناف النشطة القابلة للتخزين والتي وصل مخزونها الحالي
        إلى حد إعادة الطلب أو أقل منه.
        يفترض وجود جدول ItemWarehouseStock لتتبع الكميات الفعلية في المخازن.
        """
        # هذا الاستعلام يفترض أن لديك جدول ItemWarehouseStock يحتوي على item_id و quantity.
        # ويقوم بتجميع الكميات لكل صنف من هذا الجدول.
        # ثم يقارن الكمية الإجمالية بـ reorder_level من جدول Items.
        # يتم تجاهل الأصناف التي ليس لها reorder_level محدد (أو reorder_level = 0).
        query = """
            SELECT COUNT(DISTINCT I.id)
            FROM Items I
            LEFT JOIN (
                SELECT item_id, SUM(current_quantity) as current_stock
                FROM ItemWarehouseStock
                GROUP BY item_id
            ) AS S ON I.id = S.item_id
            WHERE I.is_active = 1
            AND I.item_type = 'Stockable'
            AND COALESCE(S.current_stock, 0) <= I.reorder_level
            AND I.reorder_level > 0; 
        """
        # COALESCE(S.current_stock, 0) لمعالجة الأصناف التي قد لا تكون لها أي سجلات في ItemWarehouseStock (مخزونها صفر).
        # I.reorder_level > 0 للتأكد من أننا ننظر فقط إلى الأصناف التي لها حد إعادة طلب موجب معرف.
        
        result = self.db_manager.execute_query(query, fetch_one=True)
        return int(result[0]) if result and result[0] is not None else 0

    # ... (داخل كلاس ItemManager)

    def get_all_active_items_for_selection(self):
        """Fetches active items (id, code, name_ar) for ComboBox selection."""
        query = "SELECT id, item_code, name_ar FROM Items WHERE is_active = 1 ORDER BY item_code"
        items = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in items] if items else []

    def get_active_warehouses(self):
        """[مُصحح] يجلب كل المخازن النشطة مع معرّف الحساب المرتبط بها."""
        query = "SELECT id, name, chart_of_account_id FROM Warehouses WHERE is_active = 1 ORDER BY name"
        warehouses = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in warehouses] if warehouses else []
        
    def get_next_journal_number(self, journal_date_str): # مثال لدالة توليد رقم قيد
        """
        Generates the next journal number.
        Example logic: Based on year and a sequence.
        YYYY-XXXX (e.g., 2025-0001)
        This is a simplified example. Production systems often use database sequences.
        """
        try:
            year = journal_date_str.split('-')[0]
            # الحصول على آخر رقم تسلسلي لهذا العام
            query = """
                SELECT MAX(SUBSTR(journal_number, 6)) 
                FROM Journals 
                WHERE SUBSTR(journal_number, 1, 4) = ?
            """
            last_sequence_row = self.db_manager.execute_query(query, (year,), fetch_one=True)
            
            last_sequence = 0
            if last_sequence_row and last_sequence_row[0] is not None:
                try:
                    last_sequence = int(last_sequence_row[0])
                except ValueError:
                    last_sequence = 0 # في حالة وجود قيمة غير رقمية بشكل غير متوقع

            new_sequence = last_sequence + 1
            return f"{year}-{new_sequence:04d}" # تنسيق الرقم بأربعة أرقام مع أصفار بادئة
        except Exception as e:
            print(f"Error generating next journal number: {e}")
            # في حالة الفشل، يمكن إرجاع قيمة افتراضية أو رفع الخطأ
            # لضمان عدم تكرار الأرقام، هذا الجزء يحتاج إلى دراسة متأنية وربما استخدام lock أو تسلسل قاعدة بيانات
            # كرقم احتياطي بسيط جداً (غير موصى به للإنتاج بدون تحسين)
            import time
            return f"ERR-{int(time.time())}"


    
    
    def get_active_vendors_for_selection(self):
        query = "SELECT id, full_name_company FROM Vendors WHERE is_active = 1 ORDER BY full_name_company"
        return self.db_manager.execute_query(query, fetch_all=True)


    def get_all_opening_balances_summary(self):
        """[مُصحح] يجلب ملخص الأرصدة الافتتاحية مع اسم الوحدة والكمية والسعر المدخلين."""
        query = """
            SELECT 
                iob.id, 
                iob.opening_date, 
                i.item_code, 
                i.name_ar, 
                w.name as warehouse_name,
                iob.quantity_in_selected_unit as quantity, -- <<< تم التعديل هنا
                uom.name as unit_name,                      -- <<< تم إضافة هذا الحقل
                iob.price_in_selected_unit as unit_cost,    -- <<< تم التعديل هنا
                iob.total_value, 
                j.journal_number
            FROM InventoryOpeningBalances iob
            JOIN Items i ON iob.item_id = i.id
            JOIN Warehouses w ON iob.warehouse_id = w.id
            LEFT JOIN UnitOfMeasures uom ON iob.unit_of_measure_id = uom.id -- <<< تم إضافة هذا الربط
            LEFT JOIN Journals j ON iob.journal_id = j.id
            ORDER BY iob.opening_date DESC, i.item_code
        """
        rows = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in rows] if rows else []

    def get_item_inventory_account_id(self, item_id):
        """Fetches the inventory_account_id for a given item."""
        query = "SELECT inventory_account_id FROM Items WHERE id = ?"
        result = self.db_manager.execute_query(query, (item_id,), fetch_one=True)
        return result['inventory_account_id'] if result and result['inventory_account_id'] is not None else None
    

    def get_all_stockable_items_for_selection(self):
        """
        Fetches active stockable items (id, code, name_ar, item_type, inventory_account_id) 
        for selection in Opening Balance.
        """
        query = """
            SELECT id, item_code, name_ar, item_type, inventory_account_id 
            FROM Items 
            WHERE is_active = 1 AND item_type = 'Stockable' 
            ORDER BY item_code
        """
        items = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in items] if items else []

    # --- دالة جديدة لجلب تفاصيل صنف محدد عند التعديل (تستخدمها OpeningBalanceDialog) ---
    def get_item_details_for_ob_editing(self, item_id):
        """
        Fetches specific details of a stockable item for editing an opening balance.
        """
        query = """
            SELECT id, item_code, name_ar, item_type, inventory_account_id
            FROM Items
            WHERE id = ? AND item_type = 'Stockable' AND is_active = 1
        """
        item = self.db_manager.execute_query(query, (item_id,), fetch_one=True)
        return dict(item) if item else None



    def get_vendors_for_linking(self):
        """Fetches all active vendors for linking."""
        query = "SELECT id, full_name_company FROM Vendors WHERE is_active = 1 ORDER BY full_name_company"
        return self.db_manager.execute_query(query, fetch_all=True)


    def get_item_categories(self):
        """
        [مُصحح ونهائي] جلب بيانات الفئة كاملة لدعم الواجهة الجديدة.
        هذا هو التصحيح الأساسي للمشكلة.
        """
        query = """
            SELECT 
                id, name, category_code, 
                default_revenue_account_id, 
                default_cogs_account_id, 
                default_inventory_account_id 
            FROM ItemCategories 
            ORDER BY category_code
        """
        rows = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in rows] if rows else []

    def get_units_of_measure(self):
        """Fetches all units of measure."""
        query = "SELECT id, name, abbreviation FROM UnitOfMeasures ORDER BY name"
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_valuation_methods(self):
        """Fetches all inventory valuation methods."""
        query = "SELECT id, method_name FROM InventoryValuationMethods ORDER BY method_name"
        return self.db_manager.execute_query(query, fetch_all=True)

    # في ملف: item_manager.py

    def get_chart_of_accounts_for_linking(self):
        """
        [مُعدَّل] جلب الحسابات النشطة للربط.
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
    
    def get_valuation_method_id_by_name(self, method_name: str) -> int:
        """
        [جديد] دالة مساعدة لجلب ID طريقة التقييم من اسمها.
        """
        if not method_name:
            return None
        query = "SELECT id FROM InventoryValuationMethods WHERE method_name = ?"
        result = self.db_manager.execute_query(query, (method_name,), fetch_one=True)
        return result['id'] if result else None
    



    def add_item(self, item_data: dict) -> tuple[bool, int | str]:
        """
        [مُعدَّل ونهائي] إضافة صنف جديد مع معالجة طريقة التقييم، الباركود، وتحويلات الوحدات.
        """
        required_fields = ['item_code', 'name_ar', 'item_category_id', 'base_unit_of_measure_id', 'item_type']
        if not all(item_data.get(f) for f in required_fields):
            return False, f"بيانات ناقصة. الحقول المطلوبة هي: {', '.join(required_fields)}"

        self.db_manager.begin_transaction()
        try:
            # --- [بداية الإضافة المصححة] ---
            # 1. ترجمة اسم طريقة التقييم إلى ID قبل أي عملية أخرى
            valuation_method_name = item_data.pop('valuation_method', None)
            if valuation_method_name:
                # هنا نفترض وجود دالة get_valuation_method_id_by_name
                # تأكد من وجودها في الكلاس
                item_data['valuation_method_id'] = self.get_valuation_method_id_by_name(valuation_method_name)
            else:
                item_data['valuation_method_id'] = None
            # --- [نهاية الإضافة المصححة] ---

            conversions_list = item_data.pop('conversions', [])
            barcode_value = item_data.pop('barcode', None)
            
            for key in ['preferred_vendor_id', 'revenue_account_id', 'cogs_account_id', 'inventory_account_id', 'reorder_level', 'maximum_stock_level']:
                if key in item_data and (item_data[key] == '' or str(item_data[key]).lower() == 'none'):
                    item_data[key] = None

            columns = ', '.join(item_data.keys())
            placeholders = ', '.join(['?'] * len(item_data))
            values = list(item_data.values())
            
            query = f"INSERT INTO Items ({columns}) VALUES ({placeholders})"
            item_id = self.db_manager.execute_query(query, values, is_transaction_part=True)

            if not item_id:
                raise Exception("فشل في الحصول على ID صالح بعد إضافة الصنف.")

            if barcode_value:
                self.assign_barcode_to_item(item_id, barcode_value, is_transaction_part=True)
            
            if conversions_list:
                self._save_item_conversions(item_id, conversions_list, is_transaction_part=True)

            self.db_manager.commit_transaction()
            details = {'name': item_data['name_ar'], 'code': item_data['item_code']}
            self.activity_logger.log_activity("ITEM_CREATED", item_id, "Items", details)

            return True, item_id

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error in ItemManager add_item: {e}")
            return False, f"فشل في إضافة الصنف: {e}"
    # الاستعلام الصحيح والمعدل
    def get_all_items_summary(self):
        """ # تعديل: جلب ملخص الأصناف مع حال وجود باركود أو صورة. """
        query = """
            SELECT 
                i.id, i.item_code, i.name_ar, i.name_en, i.item_type, 
                i.default_sale_price, i.default_purchase_price, i.is_active,
                ic.name as category_name, 
                uom.name as unit_name
                -- تم إزالة الاستعلامات الفرعية للصور والباركود من هنا للتبسيط وتحسين الأداء
                -- يمكن إضافتها لاحقًا إذا كانت مطلوبة بشكل أساسي في العرض الأولي
            FROM Items i
            LEFT JOIN ItemCategories ic ON i.item_category_id = ic.id
            LEFT JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            ORDER BY i.item_code
        """
        items = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in items] if items else []
    
    # هذا الكود يجب إضافته داخل الكلاس ItemManager في ملف item_manager.py

    # هذا الكود يجب أن يحل محل الدالة القديمة في الكلاس ItemManager بملف item_manager.py

    def get_item_by_id(self, item_id):
        """
        جلب تفاصيل صنف معين باستخدام الـ ID الخاص به، عبر DBManager.
        
        المعلمات:
            item_id (int): المعرف الرقمي للصنف.
            
        الناتج:
            dict: قاموس يحتوي على تفاصيل الصنف إذا تم العثور عليه، وإلا None.
        """
        try:
            # 1. تعريف الاستعلام والمعاملات
            query = "SELECT * FROM items WHERE id = ?"
            params = (item_id,)
            
            # 2. استدعاء دالة execute_query من DBManager مع تحديد fetch_one=True
            item_row = self.db.execute_query(query, params, fetch_one=True)
            
            # 3. معالجة النتيجة
            if item_row:
                # DBManager يعيد النتائج ككائنات sqlite3.Row، نقوم بتحويلها إلى قاموس
                return dict(item_row)
            else:
                # إرجاع None إذا لم يتم العثور على الصنف
                return None
                
        except Exception as e:
            # في حالة حدوث أي خطأ أثناء الاتصال أو الاستعلام
            print(f"ItemManager Error: Failed to fetch item by ID {item_id} using DBManager. Error: {e}")
            return None
        
    def get_item_details(self, item_id: int) -> dict:
        """
        [مُصحح ونهائي] جلب تفاصيل الصنف الكاملة شاملة الحسابات الافتراضية، الباركود، وتحويلات الوحدات.
        """
        # 1. الاستعلام المُصحح الذي يربط مع جدول الفئات لجلب الحسابات الافتراضية
        query = """
            SELECT
                i.*,
                ic.default_revenue_account_id,
                ic.default_cogs_account_id,
                ic.default_inventory_account_id
            FROM Items i
            LEFT JOIN ItemCategories ic ON i.item_category_id = ic.id
            WHERE i.id = ?
        """
        item_row = self.db_manager.execute_query(query, (item_id,), fetch_one=True)
        if not item_row:
            return None

        item_dict = dict(item_row)

        # 2. إعادة الكود الخاص بالحسابات الافتراضية الذي أشرت إليه
        # هذا يضمن أنه إذا كان حساب الصنف فارغاً، يتم استخدام الحساب الافتراضي من الفئة
        if item_dict.get('revenue_account_id') is None:
            item_dict['revenue_account_id'] = item_dict.get('default_revenue_account_id')
        if item_dict.get('cogs_account_id') is None:
            item_dict['cogs_account_id'] = item_dict.get('default_cogs_account_id')
        if item_dict.get('inventory_account_id') is None:
            item_dict['inventory_account_id'] = item_dict.get('default_inventory_account_id')

        # 3. إضافة منطق جلب الباركود
        barcode_row = self.db_manager.execute_query(
            "SELECT barcode FROM ItemBarcodes WHERE item_id = ? LIMIT 1", (item_id,), fetch_one=True
        )
        item_dict['barcode'] = barcode_row['barcode'] if barcode_row else ''

        # 4. إضافة منطق جلب تحويلات الوحدات
        item_dict['conversions'] = self.get_conversions_for_item(item_id)

        return item_dict
    
    
    def update_item(self, item_id: int, item_data: dict) -> tuple[bool, str]:
        """
        [مُعدَّل ونهائي] تحديث صنف مع معالجة طريقة التقييم، الباركود، وتحويلات الوحدات.
        """
        self.db_manager.begin_transaction()
        try:
            item_data.pop('id', None)
            item_data.pop('item_code', None)
            
            # --- [بداية الإضافة المصححة] ---
            # 1. ترجمة اسم طريقة التقييم إلى ID
            valuation_method_name = item_data.pop('valuation_method', None)
            if valuation_method_name:
                item_data['valuation_method_id'] = self.get_valuation_method_id_by_name(valuation_method_name)
            else:
                item_data['valuation_method_id'] = None
            # --- [نهاية الإضافة المصححة] ---

            conversions_list = item_data.pop('conversions', [])
            barcode_value = item_data.pop('barcode', None)

            set_clauses = []
            params = []
            for key, value in item_data.items():
                actual_value = value if str(value).strip() != '' else None
                set_clauses.append(f"{key} = ?")
                params.append(actual_value)
            
            if set_clauses:
                params.append(item_id)
                query = f"UPDATE Items SET {', '.join(set_clauses)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
                self.db_manager.execute_query(query, tuple(params), is_transaction_part=True)
            
            self.db_manager.execute_query("DELETE FROM ItemBarcodes WHERE item_id = ?", (item_id,), is_transaction_part=True)
            if barcode_value and barcode_value.strip():
                self.assign_barcode_to_item(item_id, barcode_value.strip(), is_transaction_part=True)

            self._save_item_conversions(item_id, conversions_list, is_transaction_part=True)

            self.db_manager.commit_transaction()
            details = {'changed_fields': list(item_data.keys())}
            self.activity_logger.log_activity("ITEM_UPDATED", item_id, "Items", details)

            return True, "تم تحديث بيانات الصنف بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error in ItemManager update_item: {e}")
            return False, f"فشل تحديث الصنف: {e}"


    def activate_deactivate_item(self, item_id, status_bool, user_id):
        """
        Activates or deactivates an item.
        status_bool: True to activate, False to deactivate.
        """
        query = "UPDATE Items SET is_active = ?, updated_by_user_id = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
        status_int = 1 if status_bool else 0
        try:
            self.db_manager.execute_query(query, (status_int, user_id, item_id))
            action_text = "تفعيل" if status_bool else "تعطيل"
            return True, f"تم {action_text} الصنف بنجاح."
        except Exception as e:
            return False, f"فشل في تغيير حالة الصنف: {e}"
            
    def delete_item(self, item_id, user_id):
        """
        Deletes an item if it's inactive and not linked to transactions.
        For simplicity, this example just checks for inactivity.
        A real-world app should check for related records in transactions tables.
        """
        # First, check if the item is active
        item_details = self.get_item_details(item_id)
        if not item_details:
            return False, "لم يتم العثور على الصنف."
        if item_details.get('is_active'):
            return False, "لا يمكن حذف صنف نشط. يجب تعطيله أولاً."
        
        # Add checks for transactions here if needed
        # e.g., check_transactions_query = "SELECT id FROM SalesInvoiceLines WHERE item_id = ? LIMIT 1"
        
        query = "DELETE FROM Items WHERE id = ?"
        try:
            item_info = self.get_item_details(item_id)
            self.db_manager.execute_query(query, (item_id,))
            if item_info:
                details = {'deleted_name': item_info.get('name_ar'), 'code': item_info.get('item_code')}
                self.activity_logger.log_activity("ITEM_DELETED", item_id, "Items", details, user_id=user_id)


            return True, "تم حذف الصنف بنجاح."
        except Exception as e:
            # Check for foreign key constraint error
            if "FOREIGN KEY constraint failed" in str(e):
                return False, "لا يمكن حذف الصنف لأنه مرتبط بمعاملات سابقة."
            return False, f"فشل حذف الصنف: {e}"

    
    

    def get_opening_balance_details(self, ob_id):
        """
        [مُعدَّل] لجلب تفاصيل الرصيد الافتتاحي شاملة بيانات الوحدة الجديدة.
        """
        query = """
            SELECT
                iob.id, iob.item_id, iob.warehouse_id, iob.opening_date,
                iob.unit_of_measure_id, iob.quantity_in_selected_unit, iob.price_in_selected_unit,
                iob.quantity_in_base_unit, iob.unit_cost, iob.total_value,
                i.item_code, i.name_ar, w.name as warehouse_name, j.journal_number,
                (SELECT jl.account_id FROM JournalEntryLines jl WHERE jl.journal_id = iob.journal_id AND jl.credit_amount > 0 LIMIT 1) as opening_balance_equity_account_id
            FROM InventoryOpeningBalances iob
            JOIN Items i ON iob.item_id = i.id
            JOIN Warehouses w ON iob.warehouse_id = w.id
            LEFT JOIN Journals j ON iob.journal_id = j.id
            WHERE iob.id = ?
        """
        result = self.db_manager.execute_query(query, (ob_id,), fetch_one=True)
        return dict(result) if result else None

    def update_opening_balance(self, ob_id: int, data: dict, user_id: int) -> Tuple[Optional[int], str]:
        """
        [مُصحح ونهائي] تحديث رصيد افتتاحي بالطريقة المحاسبية الصحيحة:
        1. عكس (حذف) الرصيد القديم بكل آثاره المحاسبية والمخزنية.
        2. إنشاء رصيد جديد بالبيانات المحدثة.
        """
        self.db_manager.begin_transaction()
        try:
            # الخطوة 1: حذف وعكس الرصيد القديم
            # (نفترض أن دالة الحذف تقوم بكل عمليات العكس اللازمة)
            deleted_ok, delete_message = self.delete_opening_balance(ob_id, user_id, is_part_of_update=True)
            if not deleted_ok:
                # إذا فشل الحذف، لا يمكن المتابعة
                raise Exception(f"فشل في عكس السجل القديم أثناء التحديث: {delete_message}")

            # الخطوة 2: إضافة الرصيد الجديد بالبيانات المحدثة
            # دالة الإضافة تعالج كل شيء (قيد، حركة مخزون، رصيد)
            new_ob_id, add_message = self.add_opening_balance(data)
            if not new_ob_id:
                # إذا فشلت الإضافة، يجب التراجع عن كل شيء
                raise Exception(f"فشل في إنشاء السجل الجديد أثناء التحديث: {add_message}")

            # إذا نجحت العمليتان، يتم تثبيت التغييرات
            self.db_manager.commit_transaction()
            return new_ob_id, "تم تحديث الرصيد الافتتاحي بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"ERROR in update_opening_balance: {e}")
            return None, f"فشل تحديث الرصيد: {e}"


    def _reverse_inventory_transaction_for_ob(self, ob_id, original_ob_data, user_id):
        # دالة مساعدة لإنشاء حركة مخزون عكسية
        rev_inv_trans_query = """
            INSERT INTO InventoryTransactions
                (item_id, warehouse_id, transaction_type, transaction_date, quantity_out, unit_cost, total_value, reference_document_type, reference_document_id, notes, journal_id)
            VALUES (?, ?, 'Opening Balance Reversal', ?, ?, ?, ?, 'InventoryOpeningBalance', ?, ?, ?)
        """
        # افترض أن القيد العكسي له journal_id جديد أو لا يرتبط بقيد
        # إذا كان هناك قيد عكسي تم إنشاؤه، يمكن ربطه هنا
        rev_journal_id = None # أو احصل عليه إذا تم إنشاؤه
        rev_inv_trans_params = (
            original_ob_data['item_id'], original_ob_data['warehouse_id'], original_ob_data['opening_date'],
            original_ob_data['quantity'], original_ob_data['unit_cost'], original_ob_data['total_value'],
            ob_id, f"عكس رصيد افتتاحي ID: {ob_id}", rev_journal_id
        )
        if not self.db_manager.execute_query(rev_inv_trans_query, rev_inv_trans_params, is_transaction_part=True):
            raise Exception("Failed to create reversing inventory transaction for OB.")
        

    def _create_reversing_journal(self, date_str, description, debit_account_id, credit_account_id, amount, user_id, original_journal_id):
        # دالة مساعدة لإنشاء قيد عكسي
        next_journal_num = self.get_next_journal_number(date_str)
        if not next_journal_num: return None
        journal_query = "INSERT INTO Journals (journal_number, journal_date, description, source_document_type, created_by_user_id, is_posted, posted_by_user_id, posted_at, reversed_by_journal_id) VALUES (?, ?, ?, ?, ?, 1, ?, CURRENT_TIMESTAMP, ?)"
        source_doc_type = 'JournalReversal'
        journal_id = self.db_manager.execute_query(journal_query, (next_journal_num, date_str, description, source_doc_type, user_id, user_id, original_journal_id), is_transaction_part=True)
        if not journal_id: return None
        lines_query = "INSERT INTO JournalEntryLines (journal_id, account_id, debit_amount, credit_amount, description) VALUES (?, ?, ?, ?, ?)"
        lines_data = [
            (journal_id, debit_account_id, amount, 0, f"قيد عكسي - مدين: {description}"),
            (journal_id, credit_account_id, 0, amount, f"قيد عكسي - دائن: {description}")
        ]
        for line_params in lines_data:
            if not self.db_manager.execute_query(lines_query, line_params, is_transaction_part=True): return None
        return journal_id

        


    def _reverse_journal_entry(self, original_journal_id, user_id, reverse_description_prefix):
        """Creates a reversing journal entry for a given original journal ID."""
        original_lines = self.db_manager.execute_query(
            "SELECT account_id, debit_amount, credit_amount, description, currency_id, exchange_rate FROM JournalEntryLines WHERE journal_id = ?",
            (original_journal_id,), fetch_all=True, is_transaction_part=True # Part of larger transaction
        )
        original_journal_header = self.db_manager.execute_query(
            "SELECT journal_date, description FROM Journals WHERE id = ?",
            (original_journal_id,), fetch_one=True, is_transaction_part=True
        )

        if not original_lines or not original_journal_header:
            print(f"Could not find original journal (ID: {original_journal_id}) or its lines for reversal.")
            return False

        reverse_date = QDate.currentDate().toString("yyyy-MM-dd") # أو تاريخ اليوم أو تاريخ العملية
        reverse_description = f"{reverse_description_prefix} - عكس قيد رقم: {original_journal_id} ({original_journal_header['description']})"

        # 1. Create Reversing Journal Header
        rev_journal_query = """
            INSERT INTO Journals (journal_date, description, source_document_type, created_by_user_id, is_posted, reversed_by_journal_id)
            VALUES (?, ?, 'JournalReversal', ?, 1, ?)
        """
        rev_journal_id = self.db_manager.execute_query(rev_journal_query, (reverse_date, reverse_description, user_id, original_journal_id), is_transaction_part=True)
        if not rev_journal_id: return False

        # 2. Create Reversing Journal Lines
        rev_lines_query = """
            INSERT INTO JournalEntryLines 
                (journal_id, account_id, debit_amount, credit_amount, description, currency_id, exchange_rate, debit_base_currency, credit_base_currency)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        for line in original_lines:
            # Reverse debit and credit amounts
            rev_line_params = (
                rev_journal_id, line['account_id'], 
                line['credit_amount'], line['debit_amount'], # Swapped
                f"عكس: {line['description']}",
                line['currency_id'], line['exchange_rate'],
                line['credit_amount'], line['debit_amount'] # Swapped base currency amounts too
            )
            if not self.db_manager.execute_query(rev_lines_query, rev_line_params, is_transaction_part=True):
                return False # Rollback will be handled by caller
        
        # Mark original journal as reversed or linked to reversal (optional, good practice)
        self.db_manager.execute_query("UPDATE Journals SET status = 'Reversed', reversed_by_journal_id = ? WHERE id = ?", (rev_journal_id, original_journal_id), is_transaction_part=True)
        
        print(f"Journal ID {original_journal_id} reversed by Journal ID {rev_journal_id}.")
        return True
    



    def get_units_for_item(self, item_id: int) -> List[Dict]:
        """
        [مُصحح ونهائي] تجلب قائمة بالوحدات المتاحة للاستخدام لصنف معين،
        شاملة الوحدة الأساسية (مع سعر شرائها) وكل وحدات التحويل (مع أسعارها الخاصة).
        """
        if not item_id:
            return []

        # 1. جلب الوحدة الأساسية وسعر الشراء الافتراضي للصنف
        base_unit_query = """
            SELECT 
                uom.id, 
                uom.name, 
                i.default_purchase_price AS purchase_price, -- <<< تم التعديل هنا
                1.0 AS conversion_factor
            FROM Items i
            JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.id = ?
        """
        base_unit = self.db_manager.execute_query(base_unit_query, (item_id,), fetch_one=True)
        
        # 2. جلب وحدات التحويل وأسعار الشراء الخاصة بها
        conversions_query = """
            SELECT 
                uom.id, 
                uom.name, 
                conv.purchase_price, -- <<< تم التعديل هنا
                conv.conversion_factor
            FROM UnitOfMeasureConversions conv
            JOIN UnitOfMeasures uom ON conv.from_uom_id = uom.id
            WHERE conv.item_id = ?
        """
        conversions = self.db_manager.execute_query(conversions_query, (item_id,), fetch_all=True)
        
        available_units = []
        if base_unit:
            available_units.append(dict(base_unit))
        if conversions:
            available_units.extend([dict(conv) for conv in conversions])
            
        return available_units

    # --- [دالة جديدة] لحساب معامل التحويل لوحدة معينة ---
    def get_conversion_factor(self, item_id: int, uom_id: int, is_transaction_part: bool = False) -> float:
        """
        يحسب معامل التحويل للوحدة المحددة إلى الوحدة الأساسية.
        """
        item_details = self.db_manager.execute_query("SELECT base_unit_of_measure_id FROM Items WHERE id=?", (item_id,), fetch_one=True, is_transaction_part=is_transaction_part)
        if not item_details:
            raise ValueError(f"لم يتم العثور على الصنف {item_id}")

        if item_details['base_unit_of_measure_id'] == uom_id:
            return 1.0

        conv_details = self.db_manager.execute_query(
            "SELECT conversion_factor FROM UnitOfMeasureConversions WHERE item_id = ? AND from_uom_id = ?",
            (item_id, uom_id), fetch_one=True, is_transaction_part=is_transaction_part
        )
        if not conv_details:
            raise ValueError(f"لم يتم العثور على معامل تحويل للوحدة {uom_id} والصنف {item_id}")
            
        return float(conv_details['conversion_factor'])


    def add_opening_balance(self, data: dict) -> Tuple[Optional[int], str]:
        """
        [مُصحح] إضافة رصيد افتتاحي لصنف واحد مع معالجة الوحدات المتعددة،
        واستخدام الدالة العامة لإنشاء القيود.
        """
        required = [
            'item_id', 'warehouse_id', 'opening_date', 'quantity_in_selected_unit', 
            'price_in_selected_unit', 'unit_of_measure_id', 'inventory_account_id', 
            'opening_balance_equity_account_id', 'created_by_user_id'
        ]
        if not all(k in data for k in required):
            return None, "بيانات ناقصة لإضافة الرصيد الافتتاحي."

        self.db_manager.begin_transaction()
        try:
            # 1. حساب القيم الأساسية بناءً على معامل التحويل
            factor = self.get_conversion_factor(data['item_id'], data['unit_of_measure_id'], is_transaction_part=True)

            quantity_base = data['quantity_in_selected_unit'] * factor
            cost_base = data['price_in_selected_unit'] / factor if factor != 0 else 0
            total_value = quantity_base * cost_base

            if total_value <= 0:
                raise ValueError("القيمة الإجمالية يجب أن تكون أكبر من صفر.")

            # 2. إنشاء سجل الرصيد الافتتاحي أولاً للحصول على ID لاستخدامه كـ source_doc_id
            ob_query = """
                INSERT INTO InventoryOpeningBalances (
                    item_id, warehouse_id, opening_date, unit_of_measure_id, quantity_in_selected_unit, 
                    price_in_selected_unit, quantity_in_base_unit, unit_cost, total_value, journal_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
            """
            ob_params = (
                data['item_id'], data['warehouse_id'], data['opening_date'], data['unit_of_measure_id'],
                data['quantity_in_selected_unit'], data['price_in_selected_unit'], quantity_base, cost_base, total_value
            )
            ob_id = self.db_manager.execute_query(ob_query, ob_params, is_transaction_part=True)
            if not ob_id:
                raise Exception("فشل في إنشاء سجل الرصيد الافتتاحي المبدئي.")

            # 3. الآن، إنشاء القيد المحاسبي باستخدام الدالة العامة وربطه بالـ ob_id
            am = AccountingManager(self.db_manager) # تمرير المدير لضمان المشاركة في نفس المعاملة
            journal_description = f"رصيد افتتاحي للصنف {data['item_id']} في مخزن {data['warehouse_id']}"

            lines_data = [
                {
                    'account_id': data['inventory_account_id'],
                    'debit_amount': total_value, 
                    'credit_amount': 0,
                    'description': journal_description
                },
                {
                    'account_id': data['opening_balance_equity_account_id'],
                    'debit_amount': 0,
                    'credit_amount': total_value,
                    'description': f"مقابل رصيد افتتاحي للمخزون"
                }
            ]

            journal_id = am.create_journal_entry(
                journal_date=data['opening_date'],
                description=journal_description,
                lines_data=lines_data,
                user_id=data['created_by_user_id'],
                source_doc_type='InventoryOpeningBalance',
                source_doc_id=ob_id,
                is_transaction_part=True
            )
            if not journal_id:
                raise Exception("فشل في إنشاء القيد المحاسبي.")

            # 4. تحديث سجل الرصيد الافتتاحي بمعرف القيد الذي تم إنشاؤه
            self.db_manager.execute_query(
                "UPDATE InventoryOpeningBalances SET journal_id = ? WHERE id = ?",
                (journal_id, ob_id),
                is_transaction_part=True
            )

            # 5. إنشاء حركة المخزون (بالقيم الأساسية)
            inv_trans_query = """
                INSERT INTO InventoryTransactions (
                    item_id, warehouse_id, transaction_type, transaction_date, quantity_in, unit_cost, total_value, 
                    reference_document_type, reference_document_id, journal_id
                ) VALUES (?, ?, 'InventoryOpeningBalance', ?, ?, ?, ?, 'InventoryOpeningBalance', ?, ?)
            """
            self.db_manager.execute_query(inv_trans_query, (
                data['item_id'], data['warehouse_id'], data['opening_date'], quantity_base, cost_base, total_value, ob_id, journal_id
            ), is_transaction_part=True)

            # 6. تحديث رصيد المخزن
            self._update_item_warehouse_stock_on_add(data['item_id'], data['warehouse_id'], quantity_base, total_value, is_transaction_part=True)

            self.db_manager.commit_transaction()

            journal_number = self.db_manager.execute_query("SELECT journal_number FROM Journals WHERE id = ?", (journal_id,), fetch_one=True)['journal_number']
            return ob_id, f"تم حفظ الرصيد الافتتاحي بنجاح تحت القيد رقم {journal_number}."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"ERROR in add_opening_balance: {e}") # لغايات التصحيح
            return None, f"فشل حفظ الرصيد: {e}"
        

    def _update_item_warehouse_stock(self, item_id, warehouse_id, quantity_change, total_value_change, is_opening_balance_reversal=False):
        """
        Updates ItemWarehouseStock.
        quantity_change can be positive (for increase) or negative (for decrease).
        total_value_change corresponds to the value of the quantity_change.
        If is_opening_balance_reversal, it implies a direct subtraction of cost.
        """
        stock_check_query = "SELECT current_quantity, average_cost FROM ItemWarehouseStock WHERE item_id = ? AND warehouse_id = ?"
        current_stock_row = self.db_manager.execute_query(stock_check_query, (item_id, warehouse_id), fetch_one=True, is_transaction_part=True)

        if current_stock_row:
            old_quantity = current_stock_row['current_quantity']
            old_avg_cost = current_stock_row['average_cost'] if current_stock_row['average_cost'] is not None else 0
            old_total_value_in_stock = old_quantity * old_avg_cost

            new_quantity = old_quantity + quantity_change
            
            if new_quantity < 0:
                # This shouldn't happen with proper checks but good to log
                print(f"Warning: Stock for item {item_id} in warehouse {warehouse_id} would go negative.")
                # Potentially raise an error or clamp to zero depending on business rules

            new_avg_cost = old_avg_cost # Default
            if new_quantity > 0:
                if quantity_change > 0: # Stock increased
                    new_total_value_in_stock = old_total_value_in_stock + total_value_change
                    new_avg_cost = new_total_value_in_stock / new_quantity
                else: # Stock decreased (quantity_change is negative)
                    # Cost of goods sold/removed is typically based on current avg_cost or FIFO/LIFO.
                    # For an opening balance reversal, total_value_change is the cost to remove.
                    if is_opening_balance_reversal:
                         new_total_value_in_stock = old_total_value_in_stock + total_value_change # total_value_change is negative
                    else: # Regular issue
                         new_total_value_in_stock = old_total_value_in_stock + (quantity_change * old_avg_cost) # quantity_change is negative
                    
                    if new_quantity > 0: # Recalculate avg_cost only if stock remains
                        new_avg_cost = new_total_value_in_stock / new_quantity
                    else: # Stock is zero
                        new_avg_cost = 0 # Or keep the last known cost
            else: # new_quantity is 0 or less
                new_avg_cost = 0 # Or keep the last known cost if appropriate
            
            update_stock_query = """
                UPDATE ItemWarehouseStock 
                SET current_quantity = ?, average_cost = ?, last_updated = CURRENT_TIMESTAMP
                WHERE item_id = ? AND warehouse_id = ?
            """
            self.db_manager.execute_query(update_stock_query, (new_quantity, new_avg_cost, item_id, warehouse_id), is_transaction_part=True)
        elif quantity_change > 0 : # No existing record, and we are adding stock (e.g. first opening balance)
            # This case should be handled by the initial add_opening_balance if stock record doesn't exist.
            # If called for a decrease and no record, it's an error.
            insert_stock_query = """
                INSERT INTO ItemWarehouseStock (item_id, warehouse_id, current_quantity, average_cost, last_updated)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            """
            # average_cost for initial entry is unit_cost
            initial_avg_cost = total_value_change / quantity_change if quantity_change > 0 else 0
            self.db_manager.execute_query(insert_stock_query, (item_id, warehouse_id, quantity_change, initial_avg_cost), is_transaction_part=True)
        else:
            # Trying to decrease stock for an item not in warehouse, or other edge case
            print(f"Warning/Error: Cannot update stock for non-existent item {item_id} in warehouse {warehouse_id} with negative quantity change.")
            # Potentially raise an error

    def get_purchase_price_for_uom(self, item_id: int, uom_id: int):
        """
        تجلب سعر الشراء المحدد لوحدة قياس معينة.
        - إذا كانت الوحدة هي الأساسية، تجلب السعر الافتراضي من الصنف.
        - إذا كانت وحدة بديلة، تجلب السعر المخصص لها من جدول التحويلات.
        - إذا لم يوجد سعر مخصص للوحدة البديلة، تعيد السعر الافتراضي كقيمة احتياطية.
        """
        if not item_id or not uom_id:
            return {'purchase_price': 0.0}

        try:
            # 1. التحقق أولاً مما إذا كانت الوحدة المطلوبة هي الوحدة الأساسية
            item_details_query = "SELECT base_unit_of_measure_id, default_purchase_price FROM Items WHERE id = ?"
            item_details = self.db_manager.execute_query(item_details_query, (item_id,), fetch_one=True)

            if not item_details:
                return {'purchase_price': 0.0}

            base_uom_id = item_details['base_unit_of_measure_id']
            default_price = item_details['default_purchase_price'] or 0.0

            if base_uom_id == uom_id:
                return {'purchase_price': default_price}

            # 2. إذا لم تكن الأساسية، ابحث عن السعر المخصص في جدول التحويلات
            conversion_query = "SELECT purchase_price FROM UnitOfMeasureConversions WHERE item_id = ? AND from_uom_id = ?"
            price_row = self.db_manager.execute_query(conversion_query, (item_id, uom_id), fetch_one=True)

            # إذا وُجد سعر مخصص، قم بإرجاعه
            if price_row and price_row['purchase_price'] is not None:
                return {'purchase_price': float(price_row['purchase_price'])}
            
            # 3. كحل أخير، إذا لم يوجد سعر مخصص للوحدة البديلة، أرجع السعر الافتراضي
            return {'purchase_price': default_price}
            
        except Exception as e:
            print(f"Error in get_purchase_price_for_uom: {e}")
            traceback.print_exc()
            return {'purchase_price': 0.0}


    def delete_opening_balance(self, ob_id: int, user_id: int, is_part_of_update: bool = False) -> Tuple[bool, str]:
        """
        [مُصحح ونهائي] حذف رصيد افتتاحي وعكس آثاره، مع التعامل مع المعاملات المتداخلة.
        """
        # ابدأ معاملة جديدة فقط إذا لم تكن هذه العملية جزءًا من عملية تحديث أكبر
        if not is_part_of_update:
            self.db_manager.begin_transaction()

        try:
            original_ob = self.db_manager.execute_query(
                "SELECT * FROM InventoryOpeningBalances WHERE id = ?", 
                (ob_id,), 
                fetch_one=True, 
                is_transaction_part=True
            )
            if not original_ob:
                raise Exception("الرصيد الافتتاحي المراد حذفه غير موجود.")

            original_journal_id = original_ob['journal_id']
            if not original_journal_id:
                raise Exception("الرصيد الافتتاحي غير مرتبط بأي قيد محاسبي.")

            # --- عكس القيد المحاسبي ---
            am = AccountingManager(self.db_manager)
            reversing_journal_id = am.reverse_journal_entry(
                original_journal_id,
                user_id,
                f"عكس قيد رصيد افتتاحي ID: {ob_id}",
                is_transaction_part=True
            )
            if not reversing_journal_id:
                raise Exception("فشل في إنشاء القيد المحاسبي العكسي.")

            # --- إنشاء حركة مخزون عكسية ---
            self.db_manager.execute_query(
                """
                INSERT INTO InventoryTransactions (
                    item_id, warehouse_id, transaction_type, transaction_date, quantity_out, 
                    unit_cost, total_value, reference_document_type, reference_document_id, journal_id, notes
                ) VALUES (?, ?, 'Opening Balance Reversal', ?, ?, ?, ?, 'InventoryOpeningBalance', ?, ?, ?)
                """,
                (
                    original_ob['item_id'], original_ob['warehouse_id'], original_ob['opening_date'],
                    original_ob['quantity_in_base_unit'], original_ob['unit_cost'], original_ob['total_value'],
                    ob_id, reversing_journal_id, f"عكس رصيد افتتاحي ID: {ob_id}"
                ),
                is_transaction_part=True
            )

            # --- تحديث رصيد المخزن ---
            # الطرح يتم بقيم الوحدة الأساسية
            self._update_item_warehouse_stock_on_add(
                original_ob['item_id'],
                original_ob['warehouse_id'],
                -original_ob['quantity_in_base_unit'], # طرح الكمية
                -original_ob['total_value'],           # طرح القيمة
                is_transaction_part=True
            )

            # --- حذف سجل الرصيد الافتتاحي نفسه ---
            self.db_manager.execute_query(
                "DELETE FROM InventoryOpeningBalances WHERE id = ?", (ob_id,), is_transaction_part=True
            )

            # --- إنهاء المعاملة ---
            if not is_part_of_update:
                self.db_manager.commit_transaction()

            self.activity_logger.log_activity("INVENTORY_OPENING_BALANCE_DELETED", ob_id, "InventoryOpeningBalances", {'original_journal_id': original_journal_id}, user_id)
            return True, "تم حذف الرصيد الافتتاحي وعكس آثاره بنجاح."

        except Exception as e:
            if not is_part_of_update:
                self.db_manager.rollback_transaction()
            print(f"ERROR in delete_opening_balance: {e}")
            return False, f"فشل حذف الرصيد الافتتاحي: {e}"
        
    def get_item_barcodes(self, item_id):
        """ جلب كل الباركودات المسجلة لصنف معين. """
        query = "SELECT id, barcode FROM ItemBarcodes WHERE item_id = ?"
        barcodes = self.db_manager.execute_query(query, (item_id,), fetch_all=True)
        return [dict(row) for row in barcodes] if barcodes else []
    
    def assign_barcode_to_item(self, item_id: int, barcode: str, is_transaction_part: bool = False) -> tuple[bool, str]:
        """
        [مُصحح] تعيين باركود لصنف مع إعادة tuple (success, message).
        """
        if not item_id or not barcode:
            return False, "بيانات الصنف أو الباركود ناقصة."

        try:
            # 1. التحقق من أن الباركود غير مستخدم من قبل صنف آخر
            check_query = "SELECT item_id FROM ItemBarcodes WHERE barcode = ? AND item_id != ?"
            existing = self.db_manager.execute_query(
                check_query, (barcode, item_id), 
                fetch_one=True, 
                is_transaction_part=is_transaction_part
            )
            if existing:
                # إرجاع رسالة خطأ واضحة بدلاً من إطلاق استثناء
                return False, f"هذا الباركود ({barcode}) مُسجَّل مسبقاً لصنف آخر."

            # 2. إضافة أو استبدال الباركود
            query = "INSERT OR REPLACE INTO ItemBarcodes (item_id, barcode) VALUES (?, ?)"
            barcode_id = self.db_manager.execute_query(
                query, (item_id, barcode), 
                is_transaction_part=is_transaction_part
            )

            if barcode_id:
                return True, "تم تعيين الباركود للصنف بنجاح."
            else:
                # حالة احتياطية في حال فشل الاستعلام دون إطلاق خطأ
                return False, "فشل في حفظ الباركود في قاعدة البيانات."

        except sqlite3.IntegrityError: # التعامل مع أخطاء قيد التفرد بشكل مباشر
            return False, f"هذا الباركود ({barcode}) مُسجَّل مسبقاً لصنف آخر."
        except Exception as e:
            # التقاط أي أخطاء أخرى غير متوقعة لضمان عدم توقف البرنامج
            print(f"Error in assign_barcode_to_item: {e}")
            return False, f"حدث خطأ غير متوقع أثناء حفظ الباركود: {e}"
        
    def save_item_image(self, item_id, image_data_base64, is_primary=True):
        """ حفظ صورة جديدة لصنف، مع إمكانية تحديدها كصورة رئيسية. """
        self.db_manager.begin_transaction()
        try:
            if is_primary:
                self.db_manager.execute_query("UPDATE ItemImages SET is_primary = 0 WHERE item_id = ?", (item_id,), is_transaction_part=True)
            
            query = "INSERT INTO ItemImages (item_id, image_data_base64, is_primary) VALUES (?, ?, ?)"
            image_id = self.db_manager.execute_query(query, (item_id, image_data_base64, 1 if is_primary else 0), is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            return image_id, "تم حفظ الصورة بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            return None, f"فشل حفظ الصورة: {e}"

    def get_item_images(self, item_id):
        """ جلب كل صور الصنف، مع ترتيب الصورة الرئيسية أولاً. """
        query = "SELECT id, image_data_base64, is_primary FROM ItemImages WHERE item_id = ? ORDER BY is_primary DESC, id"
        images = self.db_manager.execute_query(query, (item_id,), fetch_all=True)
        return [dict(row) for row in images] if images else []

    def delete_item_image(self, image_id):
        """ حذف صورة معينة بمعرفها. """
        query = "DELETE FROM ItemImages WHERE id = ?"
        rows_affected = self.db_manager.execute_query(query, (image_id,))
        if rows_affected:
            return True, "تم حذف الصورة بنجاح."
        else:
            return False, "فشل حذف الصورة أو لم يتم العثور عليها."

    def set_primary_image(self, item_id, image_id):
        """ تعيين صورة معينة كصورة رئيسية للصنف. """
        self.db_manager.begin_transaction()
        try:
            self.db_manager.execute_query("UPDATE ItemImages SET is_primary = 0 WHERE item_id = ?", (item_id,), is_transaction_part=True)
            self.db_manager.execute_query("UPDATE ItemImages SET is_primary = 1 WHERE id = ?", (image_id,), is_transaction_part=True)
            self.db_manager.commit_transaction()
            return True, "تم تعيين الصورة الرئيسية بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            return False, f"فشل تعيين الصورة الرئيسية: {e}"
        
    def get_conversions_for_item(self, item_id: int) -> List[Dict]:
        """
        [جديد] جلب قائمة بتحويلات الوحدات المسجلة لصنف معين.
        """
        query = """
            SELECT
                uc.id,
                uc.from_uom_id,
                uom.name AS unit_name,
                uom.abbreviation AS unit_abbreviation,
                uc.conversion_factor,
                uc.purchase_price,
                uc.sale_price,
                uc.description
            FROM UnitOfMeasureConversions uc
            JOIN UnitOfMeasures uom ON uc.from_uom_id = uom.id
            WHERE uc.item_id = ?
            ORDER BY uom.name
        """
        rows = self.db_manager.execute_query(query, (item_id,), fetch_all=True)
        return [dict(row) for row in rows] if rows else []

    def _save_item_conversions(self, item_id: int, conversions_data: List[Dict], is_transaction_part: bool = False):
        """
        [جديد] دالة داخلية لحفظ (إضافة/تحديث) تحويلات الوحدات.
        يجب أن تُستدعى ضمن معاملة (transaction).
        """
        # 1. حذف كل التحويلات القديمة لهذا الصنف لضمان عدم التكرار
        delete_query = "DELETE FROM UnitOfMeasureConversions WHERE item_id = ?"
        self.db_manager.execute_query(delete_query, (item_id,), is_transaction_part=is_transaction_part)

        if not conversions_data:
            return # لا يوجد تحويلات جديدة للحفظ

        # 2. إضافة التحويلات الجديدة
        insert_query = """
            INSERT INTO UnitOfMeasureConversions 
            (item_id, from_uom_id, to_uom_id, conversion_factor, purchase_price, sale_price, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        item_details = self.get_item_details(item_id)
        if not item_details:
             raise ValueError(f"لا يمكن حفظ التحويلات، الصنف ID {item_id} غير موجود.")
        
        base_unit_id = item_details.get('base_unit_of_measure_id')
        if not base_unit_id:
             raise ValueError(f"الصنف ID {item_id} ليس له وحدة أساسية محددة.")

        for conv in conversions_data:
            params = (
                item_id,
                conv.get('from_uom_id'),
                base_unit_id,  # to_uom_id هي دائمًا الوحدة الأساسية للصنف
                conv.get('conversion_factor'),
                conv.get('purchase_price') or None,
                conv.get('sale_price') or None,
                conv.get('description')
            )
            self.db_manager.execute_query(insert_query, params, is_transaction_part=is_transaction_part)


        


    # لاحقًا يمكن إضافة المزيد من الدوال مثل البحث، الحذف (مع مراعاة العلاقات)

if __name__ == '__main__':
    # Test ItemManager (optional)
    manager = ItemManager()
    # print("Item Categories:", manager.get_item_categories())
    # print("Units of Measure:", manager.get_units_of_measure())
    # print("Valuation Methods:", manager.get_valuation_methods())
    # print("Accounts:", manager.get_chart_of_accounts_for_linking())
    # print("All Items Summary:", manager.get_all_items_summary())
    
    # Test adding an item (ensure dependent data like categories, UoM, accounts exist)
    # Example: You'll need to ensure category with ID 1, UoM ID 1 etc. exist.
    # Or fetch them first.
    # categories = manager.get_item_categories()
    # units = manager.get_units_of_measure()
    # accounts = manager.get_chart_of_accounts_for_linking()
    # if categories and units and accounts:
    #     sample_item_data = {
    #         'item_code': 'TEST001', 'name_ar': 'صنف تجريبي', 'name_en': 'Test Item',
    #         'description': 'This is a test item.', 'item_category_id': categories[0]['id'],
    #         'base_unit_of_measure_id': units[0]['id'], 'item_type': 'Stockable',
    #         'valuation_method_id': None, 'default_sale_price': 100.0,
    #         'default_purchase_price': 70.0, 'image_path': None,
    #         'preferred_vendor_id': None, 'reorder_level': 10, 'maximum_stock_level': 100,
    #         'revenue_account_id': accounts[0]['id'], 'cogs_account_id': accounts[1]['id'] if len(accounts) > 1 else None,
    #         'inventory_account_id': accounts[2]['id'] if len(accounts) > 2 else None,
    #         'sales_return_account_id': None, 'purchase_return_account_id': None,
    #         'is_active': 1
    #     }
    #     manager.add_item(sample_item_data)
    # else:
    #     print("Cannot add sample item: Missing categories, units, or accounts.")

    pass # Add more tests if needed




