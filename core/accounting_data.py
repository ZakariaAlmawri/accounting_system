# core/accounting_data.py

import sqlite3
from .db_manager import DBManager
from datetime import datetime
COA_TYPE_NAME_BANK_OPERATIONAL = "Bank Operational Account"
COA_TYPE_NAME_CASH_OPERATIONAL = "Cash Operational Account"
PARENT_COA_BANK_ACCOUNTS_GROUP_CODE = "111000" # الأصول -> نقدية وبنوك -> بنوك
PARENT_COA_CASH_ACCOUNTS_GROUP_CODE = "112000" # الأصول -> نقدية وبنوك -> نقدية (صناديق)

# ثوابت لأنواع الحركات في BankAccountTransactions أو Reconciliation Items
TRANSACTION_TYPE_DEPOSIT = "Deposit"
TRANSACTION_TYPE_WITHDRAWAL = "Withdrawal"
TRANSACTION_TYPE_TRANSFER_IN = "Transfer In"
TRANSACTION_TYPE_TRANSFER_OUT = "Transfer Out"
TRANSACTION_TYPE_BANK_FEE = "Bank Fee"
TRANSACTION_TYPE_INTEREST_EARNED = "Interest Earned"
TRANSACTION_TYPE_ERROR_CORRECTION = "Error Correction"


class AccountingData:
    def __init__(self, db_manager=None):
        self.db_manager = db_manager if db_manager is not None else DBManager()
        self._last_error = None
        self.account_purpose_mapping = {
            'transfer_fees_expense': '519500',
            'opening_balance_equity': '310000',
            'cash_over_short': '590001',
            'bank_charges_expense': '527000',
            'interest_income': '490001',


        }

    def _set_error(self, message):
        self._last_error = message
        print(f"AccountingData Error: {message}")

    def get_last_error(self):
        err = self._last_error
        self._last_error = None # مسح الخطأ بعد قراءته
        return err
    
    def get_next_child_account_code(self, parent_account_id):
        """
        يقترح رمز الحساب التالي المتاح بشكل صحيح.
        """
        self._set_error(None)
        
        if parent_account_id is None:
            query = "SELECT MAX(account_code) FROM ChartOfAccounts WHERE parent_account_id IS NULL"
            try:
                result = self.db_manager.execute_query(query, fetch_one=True)
                if result and result[0]:
                    last_code = int(result[0])
                    next_code = ((last_code // 100000) + 1) * 100000
                    return str(next_code)
                else:
                    return "100000"
            except Exception as e:
                self._set_error(f"Error suggesting next root account code: {e}")
                return ""

        try:
            parent_info_row = self.get_account_by_id(parent_account_id)
            if not parent_info_row:
                self._set_error("Parent account not found.")
                return ""
            
            parent_info = dict(parent_info_row)
            parent_code = parent_info['account_code']
            
            query = "SELECT MAX(account_code) FROM ChartOfAccounts WHERE parent_account_id = ?"
            result = self.db_manager.execute_query(query, (parent_account_id,), fetch_one=True)

            if result and result[0]:
                # الحالة 1: يوجد أبناء بالفعل. قم بزيادة آخر رمز.
                last_child_code = result[0]
                try:
                    next_code_int = int(last_child_code) + 1
                    return str(next_code_int).zfill(len(last_child_code))
                except ValueError:
                    self._set_error(f"لا يمكن زيادة رمز الحساب غير الرقمي '{last_child_code}'.")
                    return ""
            else:
                # الحالة 2: هذا هو أول ابن. قم بإلحاق لاحقة بداية قياسية.
                # هذا يضمن أن '112002' يصبح '112002001'.
                return parent_code + "001"

        except Exception as e:
            self._set_error(f"Error suggesting next child account code: {e}")
            return ""
        
    def get_users(self):
        """
        Retrieves all users from the Users table.
        """
        self._set_error(None)
        query = "SELECT id, username, full_name FROM Users ORDER BY username"
        try:
            return self.db_manager.execute_query(query, fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get users: {str(e)}")
            return []
        
    def get_user_full_name(self, user_id):
        """
        Retrieves the full name of a user by their ID.
        """
        self._set_error(None)
        if not user_id:
            return "N/A"
        query = "SELECT full_name FROM Users WHERE id = ?"
        try:
            result = self.db_manager.execute_query(query, (user_id,), fetch_one=True)
            if result:
                return result['full_name']
            else:
                return "Unknown User"
        except Exception as e:
            self._set_error(f"Failed to get user full name for ID {user_id}: {str(e)}")
            return "Error"

        
    def get_account_name_by_id(self, account_id):
        """
        Retrieves the account name for a given account ID from the BankAccounts table.
        Note: Based on usage in the UI, this function is expected to work with BankAccounts IDs.
        """
        self._set_error(None)
        if not account_id:
            return None
        # This function queries BankAccounts as the UI passes IDs from this table for transfers.
        query = "SELECT account_name FROM BankAccounts WHERE id = ?"
        try:
            result = self.db_manager.execute_query(query, (account_id,), fetch_one=True)
            if result:
                return result['account_name']
            else:
                # Fallback to check ChartOfAccounts just in case
                query_coa = "SELECT account_name FROM ChartOfAccounts WHERE id = ?"
                result_coa = self.db_manager.execute_query(query_coa, (account_id,), fetch_one=True)
                if result_coa:
                    return result_coa['account_name']
                self._set_error(f"Account with ID {account_id} not found in BankAccounts or ChartOfAccounts.")
                return None
        except Exception as e:
            self._set_error(f"Failed to get account name for ID {account_id}: {str(e)}")
            return None
        
    def _find_account_type_id(self, account_type_name, base_type="Assets"):
        """Internal helper to find account type ID by name."""
        self._set_error(None)
        query = "SELECT id FROM AccountTypes WHERE name = ? AND base_type = ?"
        try:
            result = self.db_manager.execute_query(query, (account_type_name, base_type), fetch_one=True)
            if result:
                return result['id']
            self._set_error(f"Account type '{account_type_name}' not found.")
            return None
        except Exception as e:
            self._set_error(f"Error finding account type ID: {str(e)}")
            return None
        
    # داخل كلاس AccountingData في ملف core/accounting_data.py

    def get_account_id_by_purpose(self, purpose_name):
        """
        Retrieves the Chart of Accounts ID for a specific accounting purpose.
        """
        self._set_error(None)
        if not purpose_name:
            self._set_error("Purpose name cannot be empty.")
            return None

        account_code = self.account_purpose_mapping.get(purpose_name)

        if not account_code:
            self._set_error(f"No account code defined for purpose: {purpose_name}")
            return None

        query = "SELECT id FROM ChartOfAccounts WHERE account_code = ? AND is_active = 1"
        try:
            result = self.db_manager.execute_query(query, (account_code,), fetch_one=True)
            if result:
                return result['id']
            else:
                self._set_error(f"Active account with code {account_code} for purpose {purpose_name} not found in Chart of Accounts.")
                return None
        except Exception as e:
            self._set_error(f"Database error finding account for purpose {purpose_name} (code: {account_code}): {str(e)}")
            return None
    # --- نهاية الدالة الجديدة ---


    def get_linkable_operational_accounts(self, account_type_id):
        """
        تجلب الحسابات النشطة والفرعية (أو التي تسمح بالإدخال اليدوي) 
        من نوع محدد لتكون مرشحة للربط.
        """
        self._set_error(None)
        # تأكد من أن جدول ChartOfAccounts يحتوي على عمود يحدد الحسابات الفرعية
        # مثل is_sub_account=1 أو allow_manual_entry=1. استخدم العمود المناسب في استعلامك.
        # هذا المثال يفترض وجود allow_manual_entry=1 للحسابات التي يمكن إجراء قيود عليها.
        query = """
            SELECT 
                id, account_code, account_name 
            FROM ChartOfAccounts 
            WHERE account_type_id = ? 
            AND is_active = 1 
            AND allow_manual_entry = 1 -- أو استخدم is_sub_account = 1 حسب تصميمك
            ORDER BY account_code ASC
        """
        try:
            results = self.db_manager.execute_query(query, (account_type_id,), fetch_all=True)
            return results if results else []
        except Exception as e:
            self._set_error(f"فشل في جلب الحسابات التشغيلية القابلة للربط للنوع {account_type_id}: {str(e)}")
            return []

   

    def get_bank_account_id_by_coa_id(self, coa_id):
        """
        يتحقق مما إذا كان معرّف حساب دليل الحسابات (coa_id) مرتبطًا بأي حساب بنكي.
        يعيد معرّف الحساب البنكي (id من جدول BankAccounts) إذا كان مرتبطًا، وإلا يعيد None.
        """
        self._set_error(None)
        if coa_id is None:
            return None # لا يمكن أن يكون مرتبطًا إذا كان الـ ID هو None
            
        query = "SELECT id FROM BankAccounts WHERE chart_of_account_id = ? LIMIT 1"
        try:
            result = self.db_manager.execute_query(query, (coa_id,), fetch_one=True)
            if result:
                return result['id'] # وجد حساب بنكي مرتبط
            else:
                return None # لم يتم العثور على حساب بنكي مرتبط بهذا الـ COA ID
        except Exception as e:
            self._set_error(f"خطأ أثناء التحقق من ارتباط حساب دليل الحسابات {coa_id} بحساب بنكي: {str(e)}")
            # في حالة الخطأ، من الأسلم افتراض أنه غير مرتبط أو التعامل مع الخطأ بشكل مناسب
            return None 

    # --- الدوال المتعلقة بـ AccountTypes ---
    def get_account_types(self):
        self._set_error(None)
        query = "SELECT id, name, base_type, normal_balance FROM AccountTypes ORDER BY name"
        try:
            return self.db_manager.execute_query(query, fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get account types: {str(e)}")
            return []

    def get_account_type_by_id(self, type_id):
        self._set_error(None)
        query = "SELECT id, name, base_type, normal_balance FROM AccountTypes WHERE id = ?"
        try:
            return self.db_manager.execute_query(query, (type_id,), fetch_one=True)
        except Exception as e:
            self._set_error(f"Failed to get account type by ID {type_id}: {str(e)}")
            return None

    # --- الدوال المتعلقة بـ ChartOfAccounts ---
    def get_all_accounts_for_tree(self): # دالة محسنة للشجرة
        self._set_error(None)
        query = """
            SELECT
                coa.id, coa.account_code, coa.account_name, coa.parent_account_id,
                at.name as account_type_name, coa.is_active, coa.is_sub_account
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
            ORDER BY coa.account_code ASC
        """ # يمكن إضافة ترتيب حسب parent_id ثم account_code لبناء الشجرة بشكل أسهل
        try:
            return self.db_manager.execute_query(query, fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get all accounts for tree: {str(e)}")
            return []
        
    def get_child_accounts(self, parent_id=None):
        self._set_error(None)
        query = """
            SELECT
                coa.id, coa.account_code, coa.account_name, coa.parent_account_id,
                at.name as account_type_name, coa.is_active, coa.is_sub_account, coa.account_type_id
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
        """
        if parent_id is None:
            query += " WHERE coa.parent_account_id IS NULL"
        else:
            query += " WHERE coa.parent_account_id = ?"
        
        query += " ORDER BY coa.account_code ASC"
        params = (parent_id,) if parent_id is not None else ()
        try:
            return self.db_manager.execute_query(query, params, fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get child accounts for parent_id {parent_id}: {str(e)}")
            return []

             

    def account_has_children(self, account_id):
        self._set_error(None)
        query = "SELECT 1 FROM ChartOfAccounts WHERE parent_account_id = ? LIMIT 1"
        try:
            result = self.db_manager.execute_query(query, (account_id,), fetch_one=True)
            return bool(result)
        except Exception as e:
            self._set_error(f"Failed to check if account {account_id} has children: {str(e)}")
            return False
            
    def get_account_by_id(self, account_id):
        self._set_error(None)
        # جلب كل الحقول اللازمة للنموذج
        query = """
            SELECT 
                coa.*, 
                at.name as account_type_name 
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
            WHERE coa.id = ?
        """
        try:
            result = self.db_manager.execute_query(query, (account_id,), fetch_one=True)
            return dict(result) if result else None
        except Exception as e:
            self._set_error(f"Failed to get account by ID {account_id}: {str(e)}")
            return None

    def _get_all_child_account_ids(self, account_id):
        """دالة مساعدة لجلب جميع IDs الحسابات الفرعية بشكل تكراري."""
        child_ids = set()
        direct_children_query = "SELECT id FROM ChartOfAccounts WHERE parent_account_id = ?"
        direct_children = self.db_manager.execute_query(direct_children_query, (account_id,), fetch_all=True)

        if direct_children:
            for child_row in direct_children:
                child_id = child_row['id']
                if child_id not in child_ids:
                    child_ids.add(child_id)
                    child_ids.update(self._get_all_child_account_ids(child_id))

        return child_ids

    def get_possible_parent_accounts(self, account_type_id=None, exclude_account_id=None):
        """
        تجلب الحسابات التي يمكن أن تكون حسابات رئيسية.
        يمكن تصفية النتائج حسب account_type_id أو استبعاد حساب معين وأبنائه.
        """
        self._set_error(None)
        query = """
            SELECT id, account_name, account_code, account_type_id
            FROM ChartOfAccounts
            WHERE is_active = 1
            AND parent_account_id IS NULL -- افتراض أن الحسابات الرئيسية يجب أن تكون من المستوى الأعلى
        """
        params = []

        if account_type_id:
            query += " AND account_type_id = ?"
            params.append(account_type_id)

        # استبعاد الحساب نفسه وجميع حساباته الفرعية من أن تكون حسابًا رئيسيًا لنفسها
        if exclude_account_id is not None:
            # دالة مساعدة لجمع كل الـ IDs للحسابات الفرعية
            child_ids = self._get_all_child_account_ids(exclude_account_id)
            all_excluded_ids = list(child_ids) + [exclude_account_id]

            # استخدام IN clause مع placeholders
            placeholders = ','.join(['?'] * len(all_excluded_ids))
            query += f" AND id NOT IN ({placeholders})"
            params.extend(all_excluded_ids) # إضافة الـ IDs المستبعدة إلى المعاملات

        query += " ORDER BY account_code" # ترتيب النتائج حسب كود الحساب لسهولة القراءة

        try:
            return self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        except Exception as e:
            self._set_error(f"فشل في جلب الحسابات الرئيسية المحتملة: {str(e)}")
            return []


    # --- الدوال المتعلقة بـ ChartOfAccounts ---
    def get_all_accounts(self):
        """يجلب جميع الحسابات من دليل الحسابات مع بيانات الأنواع والآباء."""
        query = """
            SELECT
                coa.id,
                coa.account_code,
                coa.account_name,
                coa.account_type_id,
                at.name as account_type_name, -- اسم نوع الحساب
                coa.parent_account_id,
                (SELECT account_name FROM ChartOfAccounts WHERE id = coa.parent_account_id) as parent_account_name, -- اسم الحساب الأب
                coa.currency_id,
                c.currency_code, -- رمز العملة
                coa.description,
                coa.is_active
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
            LEFT JOIN Currencies c ON coa.currency_id = c.id
            ORDER BY coa.account_code
        """
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_account_by_id(self, account_id):
        """يجلب تفاصيل حساب محدد بواسطة ID."""
        query = """
            SELECT
                coa.id,
                coa.account_code,
                coa.account_name,
                coa.account_type_id,
                at.name as account_type_name,
                coa.parent_account_id,
                (SELECT account_code FROM ChartOfAccounts WHERE id = coa.parent_account_id) as parent_account_code, -- كود الأب
                coa.currency_id,
                c.currency_code,
                coa.description,
                coa.is_active
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
            LEFT JOIN Currencies c ON coa.currency_id = c.id
            WHERE coa.id = ?
        """
        return self.db_manager.execute_query(query, (account_id,), fetch_one=True)

    def get_account_by_code(self, account_code):
        """يجلب تفاصيل حساب محدد بواسطة الكود."""
        query = """
            SELECT
                coa.id,
                coa.account_code,
                coa.account_name,
                coa.account_type_id,
                at.name as account_type_name,
                coa.parent_account_id,
                (SELECT account_code FROM ChartOfAccounts WHERE id = coa.parent_account_id) as parent_account_code,
                coa.currency_id,
                c.currency_code,
                coa.description,
                coa.is_active
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
            LEFT JOIN Currencies c ON coa.currency_id = c.id
            WHERE coa.account_code = ?
        """
        return self.db_manager.execute_query(query, (account_code,), fetch_one=True)


    def add_account(self, data):
        self._set_error(None)
        # ... (نفس كود التحقق من تكرار رمز واسم الحساب)
        if self.db_manager.execute_query("SELECT 1 FROM ChartOfAccounts WHERE account_code = ?", (data['account_code'],), fetch_one=True):
            self._set_error(f"رمز الحساب '{data['account_code']}' موجود بالفعل.")
            return False, self.get_last_error()

        if data.get('parent_account_id'):
            if self.db_manager.execute_query("SELECT 1 FROM ChartOfAccounts WHERE LOWER(account_name) = LOWER(?) AND parent_account_id = ?",
                                             (data['account_name'].lower(), data['parent_account_id']), fetch_one=True):
                self._set_error(f"اسم الحساب '{data['account_name']}' موجود بالفعل تحت نفس الحساب الأب.")
                return False, self.get_last_error()
        else:
             if self.db_manager.execute_query("SELECT 1 FROM ChartOfAccounts WHERE LOWER(account_name) = LOWER(?) AND parent_account_id IS NULL",
                                             (data['account_name'].lower(),), fetch_one=True):
                self._set_error(f"اسم الحساب '{data['account_name']}' موجود بالفعل كحساب رئيسي.")
                return False, self.get_last_error()

        query = """
            INSERT INTO ChartOfAccounts (
                account_code, account_name, account_type_id, parent_account_id,
                currency_id, description, is_sub_account, allow_manual_entry, is_active,
                created_by_user_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = (
            data['account_code'], data['account_name'], data['account_type_id'],
            data['parent_account_id'],
            data['currency_id'],
            data['description'],
            data['is_sub_account'],
            data['allow_manual_entry'],
            data['is_active'],
            data['user_id'],
            datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
        try:
            self.db_manager.execute_query(query, params) # تنفيذ أمر الإضافة

            # استرجاع آخر معرّف تم إدخاله
            id_result = self.db_manager.execute_query("SELECT last_insert_rowid() AS last_id", params=(), fetch_one=True)

            new_id = None
            retrieved_value_debug = None # لطباعة القيمة الفعلية المسترجعة

            if id_result: # id_result هو كائن sqlite3.Row
                try:
                    # كائنات sqlite3.Row تدعم الوصول بالاسم (مثل القاموس) وبالفهرس (مثل الـ tuple)
                    # الاسم المستعار للعمود هو 'last_id'
                    if 'last_id' in id_result.keys(): # التحقق من وجود المفتاح/العمود
                        retrieved_value_debug = id_result['last_id']
                        if retrieved_value_debug is not None:
                            new_id = retrieved_value_debug
                    else:
                        # إذا لم يتم العثور على 'last_id' (غير متوقع)، حاول الوصول بالترتيب
                        if len(id_result) > 0:
                             retrieved_value_debug = id_result[0]
                             if retrieved_value_debug is not None:
                                 new_id = retrieved_value_debug
                except Exception as e_access:
                    print(f"DEBUG: خطأ أثناء محاولة الوصول إلى البيانات من كائن sqlite3.Row: {e_access}")
            
            if new_id is not None:
                return True, new_id
            else:
                # طباعة معلومات تصحيح أكثر تفصيلاً
                debug_row_keys = "N/A"
                debug_row_values_as_tuple = "N/A"
                if id_result and hasattr(id_result, 'keys'):
                    debug_row_keys = list(id_result.keys())
                    debug_row_values_as_tuple = tuple(id_result)

                print(f"DEBUG: فشل استرداد المعرف الجديد (بقي new_id قيمة None).")
                print(f"DEBUG: قيمة id_result الخام كانت: {id_result}")
                print(f"DEBUG: القيمة الفعلية المسترجعة (retrieved_value_debug): {retrieved_value_debug}")
                print(f"DEBUG: مفاتيح كائن الصف (إذا توفرت): {debug_row_keys}")
                print(f"DEBUG: قيم كائن الصف كـ tuple (إذا توفرت): {debug_row_values_as_tuple}")
                
                self._set_error("تمت إضافة الحساب ولكن فشل استرداد المعرف الجديد.")
                return False, self.get_last_error()
        except Exception as e:
            self._set_error(f"فشل في إضافة الحساب إلى شجرة الحسابات: {str(e)}")
            return False, self.get_last_error()
        
    def update_account(self, account_id, data):
        self._set_error(None)
        # التحقق من عدم تكرار رمز الحساب الجديد (إذا تغير)
        original_account = self.get_account_by_id(account_id)
        if not original_account:
             self._set_error(f"الحساب بالمعرف {account_id} غير موجود للتحديث.")
             return False, self.get_last_error()

        if data['account_code'] != original_account['account_code']:
            if self.db_manager.execute_query("SELECT 1 FROM ChartOfAccounts WHERE account_code = ? AND id != ?",
                                             (data['account_code'], account_id), fetch_one=True):
                self._set_error(f"رمز الحساب '{data['account_code']}' موجود بالفعل لحساب آخر.")
                return False, self.get_last_error()

        # التحقق من عدم تكرار اسم الحساب الجديد (إذا تغير) تحت نفس الأب
        parent_id_to_check = data.get('parent_account_id', original_account['parent_account_id'])
        
        if data['account_name'].lower() != original_account['account_name'].lower() or \
           parent_id_to_check != original_account['parent_account_id']:
            
            check_query = "SELECT 1 FROM ChartOfAccounts WHERE LOWER(account_name) = LOWER(?) AND id != ?"
            check_params = [data['account_name'].lower(), account_id]
            if parent_id_to_check:
                check_query += " AND parent_account_id = ?"
                check_params.append(parent_id_to_check)
            else:
                check_query += " AND parent_account_id IS NULL"
            
            if self.db_manager.execute_query(check_query, tuple(check_params), fetch_one=True):
                self._set_error(f"اسم الحساب '{data['account_name']}' موجود بالفعل تحت نفس الأب (أو كحساب رئيسي).")
                return False, self.get_last_error()

        query = """
            UPDATE ChartOfAccounts SET
                account_code = ?, account_name = ?, account_type_id = ?, parent_account_id = ?,
                currency_id = ?, description = ?, is_sub_account = ?, allow_manual_entry = ?, is_active = ?,
                updated_by_user_id = ?, updated_at = ?
            WHERE id = ?
        """
        params = (
            data['account_code'], data['account_name'], data['account_type_id'],
            data.get('parent_account_id'),
            data.get('currency_id'),
            data.get('description', ''),
            data.get('is_sub_account', 1),
            data.get('allow_manual_entry', 1),
            data.get('is_active', 1),
            data.get('user_id'), # تأكد من تمرير user_id
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            account_id
        )
        try:
            # execute_query لا يرجع عدد الصفوف المحدثة عادةً في هذا التنفيذ البسيط
            # يمكن الاعتماد على عدم وجود استثناء كدليل على النجاح
            self.db_manager.execute_query(query, params)
            return True, "تم تحديث الحساب بنجاح."
        except Exception as e:
            self._set_error(f"فشل في تحديث الحساب في شجرة الحسابات: {str(e)}")
            return False, self.get_last_error()
        
    def get_account_type_by_name(self, type_name):
        """
        Retrieves an account type by its name.
        """
        self._set_error(None)
        query = "SELECT id, name, base_type, normal_balance FROM AccountTypes WHERE name = ?"
        try:
            return self.db_manager.execute_query(query, (type_name,), fetch_one=True)
        except Exception as e:
            self._set_error(f"Failed to get account type by name: {str(e)}")
            return None

    def delete_account(self, account_id):
        """
        يحذف حساباً من دليل الحسابات.
        يجب التحقق قبل الحذف ما إذا كان الحساب لديه فروع أو حركات قيود.
        """
        if self.has_child_accounts(account_id):
            print(f"AccountingData: Cannot delete account ID {account_id}: It has child accounts.")
            return "HasChildren"

        if self.has_journal_entries(account_id):
             print(f"AccountingData: Cannot delete account ID {account_id}: It has associated journal entries.")
             return "HasEntries"

        query = "DELETE FROM ChartOfAccounts WHERE id = ?"
        try:
            success = self.db_manager.execute_query(query, (account_id,))
            if success:
                 print(f"AccountingData: Deleted account with ID: {account_id}")
            return success
        except Exception as e:
            print(f"AccountingData Error: Failed to delete account ID {account_id}: {e}")
            raise

    def has_child_accounts(self, account_id):
        """يتحقق مما إذا كان الحساب لديه حسابات فرعية."""
        query = "SELECT COUNT(*) FROM ChartOfAccounts WHERE parent_account_id = ?"
        result = self.db_manager.execute_query(query, (account_id,), fetch_one=True)
        return result is not None and result[0] > 0 # تحسين للتحقق من النتيجة

    def has_journal_entries(self, account_id):
        """يتحقق مما إذا كان الحساب لديه حركات قيود."""
        query = "SELECT COUNT(*) FROM JournalEntryLines WHERE account_id = ?"
        result = self.db_manager.execute_query(query, (account_id,), fetch_one=True)
        return result is not None and result[0] > 0 # تحسين للتحقق من النتيجة

    # --- دالة لجلب الحسابات بشكل هرمي (تتطلب معالجة في Python) ---
    def get_accounts_hierarchical(self):
        """
        يجلب جميع الحسابات ويعيدها في هيكل شجري.
        """
        all_accounts_list = self.get_all_accounts()

        accounts_by_id = {acc['id']: dict(acc) for acc in all_accounts_list}

        root_accounts = []

        for account_id, account_data in accounts_by_id.items():
            parent_id = account_data['parent_account_id']
            if parent_id is None:
                root_accounts.append(account_data)
            elif parent_id in accounts_by_id:
                parent_account = accounts_by_id[parent_id]
                if 'children' not in parent_account:
                    parent_account['children'] = []
                parent_account['children'].append(account_data)
            # else: # لا حاجة للتحذير هنا، فقط لا نضعه كفرع إذا كان الأب غير موجود

        def sort_children(account):
            if 'children' in account:
                account['children'].sort(key=lambda x: x['account_code'])
                for child in account['children']:
                    sort_children(child)

        root_accounts.sort(key=lambda x: x['account_code'])
        for root in root_accounts:
            sort_children(root)

        return root_accounts
    
    

    
    

# مثال بسيط للاختبار المباشر لملف accounting_data.py (سيتم تنفيذه فقط عند تشغيل الملف مباشرة)
if __name__ == "__main__":
    print("Simple test of accounting_data.py (run database_setup_updated.py first)...")
    try:
        acc_data = AccountingData()
        print("\nAccount Types:")
        print(acc_data.get_account_types())
        print("\nAll Accounts:")
        print(acc_data.get_all_accounts())
        print("\nHierarchical Accounts:")
        import json # لطباعة الهيكل بشكل مقروء
        print(json.dumps(acc_data.get_accounts_hierarchical(), indent=2, ensure_ascii=False)) # allow arabic
    except Exception as e:
        print(f"Test failed: {e}")