# accounting_system/modules/common/warehouse_manager.py
from core.db_manager import DBManager
from core.accounting_data import AccountingData
from core.session_manager import SessionManager
INVENTORY_PARENT_ACCOUNT_CODE = '113000'

class WarehouseManager:
    def __init__(self):
        self.db_manager = DBManager()
        self.accounting_data = AccountingData(self.db_manager)
        # تأكد من أن SessionManager يعمل بشكل صحيح لجلب هوية المستخدم
        self.user_id = SessionManager.get_current_user_id()


    # تم حذف branch_id من المعلمات والاستعلام
    def add_warehouse(self, name, location, is_active=1):
        """
        يضيف مخزنًا جديدًا وينشئ له حسابًا مرتبطًا في شجرة الحسابات
        داخل عملية واحدة (Transaction).
        """
        self.db_manager.begin_transaction()
        try:
            # 1. جلب بيانات حساب المخزون الأب
            parent_account = self.accounting_data.get_account_by_code(INVENTORY_PARENT_ACCOUNT_CODE)
            if not parent_account:
                raise Exception(f"حساب المخزون الرئيسي بالكود '{INVENTORY_PARENT_ACCOUNT_CODE}' غير موجود في شجرة الحسابات.")
            
            parent_account_id = parent_account['id']

            # 2. إضافة المخزن إلى جدول Warehouses أولاً
            warehouse_query = "INSERT INTO Warehouses (name, location, is_active) VALUES (?, ?, ?)"
            warehouse_params = (name, location, is_active)
            # نستخدم is_transaction_part=True لضمان عدم تنفيذ Commit الآن
            warehouse_id = self.db_manager.execute_query(warehouse_query, warehouse_params, is_transaction_part=True)
            if not warehouse_id:
                raise Exception("فشل في إنشاء سجل المخزن.")

            # 3. إعداد بيانات الحساب الجديد في شجرة الحسابات
            account_code = self.accounting_data.get_next_child_account_code(parent_account_id)
            if not account_code:
                # نحصل على الخطأ من accounting_data إذا فشل توليد الرمز
                error_msg = self.accounting_data.get_last_error()
                raise Exception(f"فشل في توليد رمز حساب جديد. السبب: {error_msg}")

            account_data = {
                'account_name': f"حساب مخزن - {name}",
                'account_code': account_code,
                'parent_account_id': parent_account_id,
                'account_type_id': parent_account['account_type_id'], # يرث نفس نوع الحساب الأب
                'currency_id': None, # حساب المخزون لا يرتبط بعملة محددة
                'description': f"حساب مخزون مرتبط بـ '{name}'، تم إنشاؤه تلقائيًا عند إضافة المخزن.",
                'is_sub_account': 1,
                'allow_manual_entry': 1, # يجب أن يقبل الحركات
                'is_active': 1 if is_active else 0,
                'user_id': self.user_id,
            }

            # 4. إضافة الحساب إلى شجرة الحسابات
            success, new_account_id_or_msg = self.accounting_data.add_account(account_data)
            if not success:
                raise Exception(f"فشل في إنشاء الحساب المحاسبي: {new_account_id_or_msg}")
            
            new_account_id = new_account_id_or_msg

            # 5. تحديث سجل المخزن الذي تم إنشاؤه لربطه بمعرف الحساب الجديد
            link_query = "UPDATE Warehouses SET chart_of_account_id = ? WHERE id = ?"
            self.db_manager.execute_query(link_query, (new_account_id, warehouse_id), is_transaction_part=True)

            # 6. إذا نجحت كل الخطوات، قم بتأكيد العملية
            self.db_manager.commit_transaction()
            return warehouse_id, "تمت إضافة المخزن وربطه بالحسابات بنجاح."

        except Exception as e:
            # في حالة حدوث أي خطأ، تراجع عن كل التغييرات
            self.db_manager.rollback_transaction()
            print(f"WarehouseManager Error in add_warehouse: {e}")
            return None, f"فشل في إضافة المخزن: {e}"


    def update_warehouse(self, warehouse_id, name, location, is_active):
        """
        تحديث بيانات مخزن موجود وتحديث الحساب المرتبط به في شجرة الحسابات.
        """
        self.db_manager.begin_transaction()
        try:
            # 1. جلب بيانات المخزن الحالية، بما في ذلك معرف الحساب المرتبط
            current_warehouse = self.get_warehouse_by_id(warehouse_id)
            if not current_warehouse:
                raise Exception("المخزن المطلوب تحديثه غير موجود.")
            
            coa_id = current_warehouse.get('chart_of_account_id')

            # 2. تحديث الحساب المحاسبي المرتبط (إذا وجد)
            if coa_id:
                original_account = self.accounting_data.get_account_by_id(coa_id)
                if original_account:
                    
                    # =================== بداية التصحيح ===================
                    # تحويل كائن قاعدة البيانات إلى قاموس قبل التعامل معه
                    account_update_data = dict(original_account)
                    # =================== نهاية التصحيح ====================

                    # تحديث البيانات المطلوبة في القاموس الجديد
                    account_update_data['account_name'] = f"حساب مخزن - {name}"
                    account_update_data['is_active'] = 1 if is_active else 0
                    account_update_data['user_id'] = self.user_id
                    
                    success, msg = self.accounting_data.update_account(coa_id, account_update_data)
                    if not success:
                        raise Exception(f"فشل تحديث الحساب المرتبط: {msg}")
                else:
                    # هذا تحذير للمطور في حال وجود رابط لحساب محذوف
                    print(f"Warning: Warehouse {warehouse_id} has a link to a non-existent ChartOfAccounts ID {coa_id}.")

            # 3. تحديث سجل المخزن نفسه
            query = """
                UPDATE Warehouses SET name = ?, location = ?, is_active = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """
            params = (name, location, is_active, warehouse_id)
            self.db_manager.execute_query(query, params, is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            return True, "تم تحديث المخزن بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Database error during warehouse update: {e}")
            # إرجاع الخطأ كما يظهر في الصورة
            return False, f"فشل تحديث المخزن: {e}"
        
    def delete_warehouse(self, warehouse_id):
        """
        حذف مخزن من قاعدة البيانات وحذف الحساب المرتبط به إذا لم يكن عليه حركات.
        """
        self.db_manager.begin_transaction()
        try:
            # 1. جلب معرف الحساب المرتبط بالمخزن
            warehouse_details = self.get_warehouse_by_id(warehouse_id)
            if not warehouse_details:
                raise Exception("المخزن المطلوب حذفه غير موجود.")
            
            coa_id_to_delete = warehouse_details.get('chart_of_account_id')

            # 2. محاولة حذف الحساب المرتبط من شجرة الحسابات (إذا وجد)
            if coa_id_to_delete:
                # دالة الحذف في accounting_data تتحقق من وجود حركات أو أبناء
                result_code = self.accounting_data.delete_account(coa_id_to_delete)
                
                if result_code == "HasChildren":
                    raise Exception("لا يمكن حذف المخزن لأن حسابه المحاسبي يحتوي على حسابات فرعية.")
                elif result_code == "HasEntries":
                    raise Exception("لا يمكن حذف المخزن لأن حسابه المحاسبي يحتوي على حركات مالية مسجلة.")
                elif result_code is not True:
                     # فشل لسبب آخر
                     error_msg = self.accounting_data.get_last_error()
                     raise Exception(f"فشل حذف الحساب المرتبط: {error_msg}")

            # 3. إذا نجح حذف الحساب (أو لم يكن هناك حساب)، قم بحذف المخزن
            query = "DELETE FROM Warehouses WHERE id = ?"
            params = (warehouse_id,)
            self.db_manager.execute_query(query, params, is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            return True, "تم حذف المخزن والحساب المرتبط به بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Database error during warehouse deletion: {e}")
            return False, str(e) # إرجاع نص الخطأ للواجهة
        
    def get_warehouse_by_id(self, warehouse_id):
        # تم تعديل الاستعلام ليشمل chart_of_account_id
        query = "SELECT id, name, location, is_active, chart_of_account_id FROM Warehouses WHERE id = ?"
        result = self.db_manager.execute_query(query, (warehouse_id,), fetch_one=True)
        return dict(result) if result else None

    def get_all_warehouses(self, active_only=False):
        # تم تعديل الاستعلام ليشمل chart_of_account_id
        query = "SELECT id, name, location, is_active, chart_of_account_id FROM Warehouses"
        if active_only:
            query += " WHERE is_active = 1" 
        query += " ORDER BY name"
        results = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in results] if results else []