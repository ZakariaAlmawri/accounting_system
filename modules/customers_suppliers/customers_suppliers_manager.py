# accounting_system/modules/customers_suppliers/customers_suppliers_manager.py
from core.db_manager import DBManager
from datetime import datetime
from core.activity_logger import ActivityLogger
from core.accounting_data import AccountingData

class CustomerSupplierManager:
    """
    إدارة جميع عمليات العملاء والموردين، بما في ذلك الإضافة والتحديث والحذف،
    مع ضمان سلامة البيانات والربط المحاسبي.
    """
    def __init__(self):
        self.db_manager = DBManager()
        self.accounting_data = AccountingData(self.db_manager)
        self.activity_logger = ActivityLogger()
        self._last_error = None

    def _set_error(self, message):
        self._last_error = message
        print(f"CustomerSupplierManager Error: {message}")

    def get_last_error(self):
        err = self._last_error
        self._last_error = None
        return err

    def get_active_customers_count(self) -> int:
        query = "SELECT COUNT(id) FROM Customers WHERE is_active = 1;"
        result = self.db_manager.execute_query(query, fetch_one=True)
        return int(result[0]) if result and result[0] is not None else 0

        # --- الكود النهائي والصحيح ---
    def get_ar_ap_accounts(self, parent_account_code):
        """
        [مُعدَّل ونهائي] يجلب الحسابات التجميعية (الأبناء المباشرين) فقط تحت حساب الذمم الرئيسي.
        """
        self._last_error = None
        try:
            # 1. الحصول على ID الحساب الرئيسي (مثل '211000' للموردين)
            parent_query = "SELECT id FROM ChartOfAccounts WHERE account_code = ?"
            parent_result = self.db_manager.execute_query(parent_query, (parent_account_code,), fetch_one=True)
            if not parent_result:
                self._set_error(f"الحساب الأب بالكود {parent_account_code} غير موجود.")
                return []
            parent_id = parent_result['id']

            # 2. اختيار الأبناء المباشرين لهذا الحساب الرئيسي فقط
            query = """
                SELECT id, account_code AS code, account_name AS name
                FROM ChartOfAccounts
                WHERE parent_account_id = ? 
                AND is_active = 1
                ORDER BY account_code;
            """
            accounts = self.db_manager.execute_query(query, (parent_id,), fetch_all=True)
            return [dict(acc) for acc in accounts] if accounts else []
        except Exception as e:
            self._set_error(f"فشل في جلب الحسابات الفرعية للكود '{parent_account_code}': {e}")
            return []

    def add_customer(self, customer_data):
        self._last_error = None
        if not customer_data.get('full_name_company'): return None, "اسم العميل حقل إلزامي."
        if not customer_data.get('ar_account_id'): return None, "يجب تحديد حساب الذمم المدينة الأب."
        if not customer_data.get('associated_currencies'): return None, "يجب تحديد عملة واحدة على الأقل."
        if sum(1 for c in customer_data['associated_currencies'] if c.get('is_primary')) != 1: return None, "يجب تحديد عملة رئيسية واحدة فقط."

        parent_ar_account_id = customer_data.get('ar_account_id')
        try:
            self.db_manager.begin_transaction()
            parent_account_row = self.accounting_data.get_account_by_id(parent_ar_account_id)
            if not parent_account_row: raise Exception("حساب الذمم المدينة الأب المحدد غير موجود.")
            parent_account = dict(parent_account_row)
            new_account_code = self.accounting_data.get_next_child_account_code(parent_ar_account_id)
            if not new_account_code: raise Exception(f"فشل في توليد رمز حساب جديد للعميل: {self.accounting_data.get_last_error()}")
            new_coa_data = {'account_name': customer_data['full_name_company'], 'account_code': new_account_code, 'parent_account_id': parent_ar_account_id, 'account_type_id': parent_account['account_type_id'], 'currency_id': parent_account.get('currency_id'), 'description': f"حساب ذمم للعميل: {customer_data['full_name_company']}", 'is_sub_account': 1, 'allow_manual_entry': 1, 'is_active': 1, 'user_id': customer_data.get('user_id')}
            success, new_account_id_or_msg = self.accounting_data.add_account(new_coa_data)
            if not success: raise Exception(f"فشل في إنشاء حساب للعميل في شجرة الحسابات: {new_account_id_or_msg}")
            customer_ar_account_id = new_account_id_or_msg
            customer_data.setdefault('customer_code', self.generate_customer_code())
            customer_query = "INSERT INTO Customers (customer_code, full_name_company, primary_phone, email, address_street, address_city, address_country, address_postal_code, credit_limit, default_payment_term_id, customer_category_id, ar_account_id, contact_person_name, notes, is_active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            
            # --- CORRECTION: Convert empty strings to None ---
            params = (
                customer_data['customer_code'], customer_data['full_name_company'],
                customer_data.get('phone') or None, customer_data.get('email') or None,
                customer_data.get('address_street') or None, customer_data.get('address_city') or None,
                customer_data.get('address_country') or None, customer_data.get('address_postal_code') or None,
                customer_data.get('credit_limit', 0.0), customer_data.get('default_payment_term_id'),
                customer_data.get('customer_category_id'), customer_ar_account_id,
                customer_data.get('contact_person_name') or None, customer_data.get('notes') or None,
                1 if customer_data.get('is_active', True) else 0
            )
            
            customer_id = self.db_manager.execute_query(customer_query, params, is_transaction_part=True)
            if not customer_id: raise Exception("فشل في إضافة سجل العميل الأساسي.")
            currency_query = "INSERT INTO CustomerCurrencies (customer_id, currency_id, is_primary) VALUES (?, ?, ?)"
            for curr in customer_data.get('associated_currencies', []):
                self.db_manager.execute_query(currency_query, (customer_id, curr['currency_id'], 1 if curr['is_primary'] else 0), is_transaction_part=True)
            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("CUSTOMER_CREATED", customer_id, "Customers", {'name': customer_data['full_name_company']})
            return customer_id, "تمت إضافة العميل وإنشاء حسابه بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(str(e)); return None, f"فشل في إضافة العميل: {e}"

    def update_customer(self, customer_id, customer_data):
        self._last_error = None
        if not customer_data.get('full_name_company'): return False, "اسم العميل حقل إلزامي."
        if not customer_data.get('ar_account_id'): return False, "حساب الذمم المدينة حقل إلزامي."
        try:
            self.db_manager.begin_transaction()
            customer_ar_id = customer_data.get('ar_account_id')
            if customer_ar_id:
                self.db_manager.execute_query("UPDATE ChartOfAccounts SET account_name = ? WHERE id = ?", (customer_data['full_name_company'], customer_ar_id), is_transaction_part=True)
            customer_query = "UPDATE Customers SET full_name_company = ?, primary_phone = ?, email = ?, address_street = ?, address_city = ?, address_country = ?, address_postal_code = ?, credit_limit = ?, default_payment_term_id = ?, customer_category_id = ?, ar_account_id = ?, contact_person_name = ?, notes = ?, is_active = ? WHERE id = ?"
            
            # --- CORRECTION: Convert empty strings to None ---
            params = (
                customer_data['full_name_company'], customer_data.get('phone') or None, customer_data.get('email') or None,
                customer_data.get('address_street') or None, customer_data.get('address_city') or None,
                customer_data.get('address_country') or None, customer_data.get('address_postal_code') or None,
                customer_data.get('credit_limit', 0.0), customer_data.get('default_payment_term_id'),
                customer_data.get('customer_category_id'), customer_ar_id,
                customer_data.get('contact_person_name') or None, customer_data.get('notes') or None,
                1 if customer_data.get('is_active', True) else 0, customer_id
            )

            self.db_manager.execute_query(customer_query, params, is_transaction_part=True)
            self.db_manager.execute_query("DELETE FROM CustomerCurrencies WHERE customer_id = ?", (customer_id,), is_transaction_part=True)
            currency_query = "INSERT INTO CustomerCurrencies (customer_id, currency_id, is_primary) VALUES (?, ?, ?)"
            for curr in customer_data.get('associated_currencies', []):
                self.db_manager.execute_query(currency_query, (customer_id, curr['currency_id'], 1 if curr['is_primary'] else 0), is_transaction_part=True)
            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("CUSTOMER_UPDATED", customer_id, "Customers", {'name': customer_data['full_name_company']})
            return True, "تم تحديث العميل بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(str(e)); return False, f"فشل في تحديث العميل: {e}"


    def delete_customer(self, customer_id):
        self._last_error = None
        try:
            self.db_manager.begin_transaction()
            customer_info = self.db_manager.execute_query("SELECT full_name_company, customer_code, ar_account_id FROM Customers WHERE id=?", (customer_id,), fetch_one=True, is_transaction_part=True)
            if not customer_info: raise Exception("العميل غير موجود.")
            
            ar_account_id_to_delete = customer_info['ar_account_id']
            has_entries = self.db_manager.execute_query("SELECT 1 FROM JournalEntryLines WHERE account_id = ? LIMIT 1", (ar_account_id_to_delete,), fetch_one=True, is_transaction_part=True)
            if has_entries: raise Exception("لا يمكن حذف العميل لوجود حركات محاسبية مرتبطة بحسابه.")

            self.db_manager.execute_query("DELETE FROM Customers WHERE id = ?", (customer_id,), is_transaction_part=True)
            self.db_manager.execute_query("DELETE FROM ChartOfAccounts WHERE id = ?", (ar_account_id_to_delete,), is_transaction_part=True)
            self.db_manager.commit_transaction()

            details = {'deleted_name': customer_info['full_name_company'], 'code': customer_info['customer_code']}
            self.activity_logger.log_activity("CUSTOMER_DELETED", customer_id, "Customers", details)
            return True, "تم حذف العميل وحسابه المرتبط بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"فشل حذف العميل: {e}")
            return False, self.get_last_error()
            
    def get_customer_by_id(self, customer_id):
        self._last_error = None
        try:
            customer_info = self.db_manager.execute_query("SELECT * FROM Customers WHERE id = ?", (customer_id,), fetch_one=True)
            if not customer_info: return None
            customer_info = dict(customer_info)
            currencies_query = "SELECT cc.id, cc.currency_id, c.currency_name as name, cc.is_primary FROM CustomerCurrencies cc JOIN Currencies c ON cc.currency_id = c.id WHERE cc.customer_id = ?"
            currencies_raw = self.db_manager.execute_query(currencies_query, (customer_id,), fetch_all=True)
            customer_info["currencies"] = [dict(row) for row in currencies_raw] if currencies_raw else []
            return customer_info
        except Exception as e:
            self._set_error(f"Error fetching customer by id: {e}")
            return None


    # =================================================================
    # Vendor Methods (Unchanged, provided for context)
    # =================================================================
    def add_vendor(self, vendor_data):
        self._last_error = None
        if not vendor_data.get('full_name_company'): return None, "اسم المورد حقل إلزامي."
        if not vendor_data.get('ap_account_id'): return None, "حساب الذمم الدائنة الأب حقل إلزامي."
        if not vendor_data.get('associated_currencies'): return None, "يجب تحديد عملة واحدة على الأقل."
        if sum(1 for c in vendor_data['associated_currencies'] if c.get('is_primary')) != 1: return None, "يجب تحديد عملة رئيسية واحدة فقط."

        parent_ap_account_id = vendor_data.get('ap_account_id')
        try:
            self.db_manager.begin_transaction()
            parent_account_row = self.accounting_data.get_account_by_id(parent_ap_account_id)
            if not parent_account_row: raise Exception("حساب الذمم الدائنة الأب المحدد غير موجود.")
            parent_account = dict(parent_account_row)
            new_account_code = self.accounting_data.get_next_child_account_code(parent_ap_account_id)
            if not new_account_code: raise Exception(f"فشل في توليد رمز حساب جديد للمورد: {self.accounting_data.get_last_error()}")
            new_coa_data = {'account_name': vendor_data['full_name_company'], 'account_code': new_account_code, 'parent_account_id': parent_ap_account_id, 'account_type_id': parent_account['account_type_id'], 'currency_id': parent_account.get('currency_id'), 'description': f"حساب ذمم للمورد: {vendor_data['full_name_company']}", 'is_sub_account': 1, 'allow_manual_entry': 1, 'is_active': 1, 'user_id': vendor_data.get('user_id')}
            success, new_account_id_or_msg = self.accounting_data.add_account(new_coa_data)
            if not success: raise Exception(f"فشل في إنشاء حساب للمورد في شجرة الحسابات: {new_account_id_or_msg}")
            vendor_ap_account_id = new_account_id_or_msg
            vendor_data.setdefault('vendor_code', self.generate_vendor_code())
            vendor_query = "INSERT INTO Vendors (vendor_code, full_name_company, primary_phone, email, address_street, address_city, address_country, address_postal_code, default_payment_term_id, vendor_category_id, ap_account_id, contact_person_name, notes, is_active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            
            # --- CORRECTION: Convert empty strings to None ---
            params = (
                vendor_data['vendor_code'], vendor_data['full_name_company'],
                vendor_data.get('phone') or None, vendor_data.get('email') or None,
                vendor_data.get('address_street') or None, vendor_data.get('address_city') or None,
                vendor_data.get('address_country') or None, vendor_data.get('address_postal_code') or None,
                vendor_data.get('default_payment_term_id'), vendor_data.get('vendor_category_id'),
                vendor_ap_account_id, vendor_data.get('contact_person_name') or None,
                vendor_data.get('notes') or None, 1 if vendor_data.get('is_active', True) else 0
            )

            vendor_id = self.db_manager.execute_query(vendor_query, params, is_transaction_part=True)
            if not vendor_id: raise Exception("فشل في إضافة سجل المورد الأساسي.")
            currency_query = "INSERT INTO VendorCurrencies (vendor_id, currency_id, is_primary) VALUES (?, ?, ?)"
            for curr in vendor_data.get('associated_currencies', []):
                self.db_manager.execute_query(currency_query, (vendor_id, curr['currency_id'], 1 if curr['is_primary'] else 0), is_transaction_part=True)
            bank_query = "INSERT INTO VendorBankAccounts (vendor_id, bank_name, account_number, iban, swift_code, currency_id) VALUES (?, ?, ?, ?, ?, ?)"
            for bank in vendor_data.get('bank_accounts', []):
                self.db_manager.execute_query(bank_query, (vendor_id, bank['bank_name'], bank['account_number'], bank.get('iban'), bank.get('swift_code'), bank['currency_id']), is_transaction_part=True)
            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("VENDOR_CREATED", vendor_id, "Vendors", {'name': vendor_data['full_name_company']})
            return vendor_id, "تمت إضافة المورد وإنشاء حسابه بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(str(e)); return None, f"فشل في إضافة المورد: {e}"

    def update_vendor(self, vendor_id, vendor_data):
        self._last_error = None
        if not vendor_data.get('full_name_company'): return False, "اسم المورد حقل إلزامي."
        if not vendor_data.get('ap_account_id'): return False, "حساب الذمم الدائنة حقل إلزامي."
        try:
            self.db_manager.begin_transaction()
            vendor_ap_id = vendor_data.get('ap_account_id')
            if vendor_ap_id:
                self.db_manager.execute_query("UPDATE ChartOfAccounts SET account_name = ? WHERE id = ?", (vendor_data['full_name_company'], vendor_ap_id), is_transaction_part=True)
            vendor_query = "UPDATE Vendors SET full_name_company = ?, primary_phone = ?, email = ?, address_street = ?, address_city = ?, address_country = ?, address_postal_code = ?, default_payment_term_id = ?, vendor_category_id = ?, ap_account_id = ?, contact_person_name = ?, notes = ?, is_active = ? WHERE id = ?"
            
            # --- CORRECTION: Convert empty strings to None ---
            params = (
                vendor_data['full_name_company'], vendor_data.get('phone') or None, vendor_data.get('email') or None,
                vendor_data.get('address_street') or None, vendor_data.get('address_city') or None,
                vendor_data.get('address_country') or None, vendor_data.get('address_postal_code') or None,
                vendor_data.get('default_payment_term_id'), vendor_data.get('vendor_category_id'),
                vendor_ap_id, vendor_data.get('contact_person_name') or None,
                vendor_data.get('notes') or None, 1 if vendor_data.get('is_active', True) else 0, vendor_id
            )

            self.db_manager.execute_query(vendor_query, params, is_transaction_part=True)
            self.db_manager.execute_query("DELETE FROM VendorCurrencies WHERE vendor_id = ?", (vendor_id,), is_transaction_part=True)
            currency_query = "INSERT INTO VendorCurrencies (vendor_id, currency_id, is_primary) VALUES (?, ?, ?)"
            for curr in vendor_data.get('associated_currencies', []):
                self.db_manager.execute_query(currency_query, (vendor_id, curr['currency_id'], 1 if curr['is_primary'] else 0), is_transaction_part=True)
            self.db_manager.execute_query("DELETE FROM VendorBankAccounts WHERE vendor_id = ?", (vendor_id,), is_transaction_part=True)
            bank_query = "INSERT INTO VendorBankAccounts (vendor_id, bank_name, account_number, iban, swift_code, currency_id) VALUES (?, ?, ?, ?, ?, ?)"
            for bank in vendor_data.get('bank_accounts', []):
                self.db_manager.execute_query(bank_query, (vendor_id, bank['bank_name'], bank['account_number'], bank.get('iban'), bank.get('swift_code'), bank['currency_id']), is_transaction_part=True)
            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("VENDOR_UPDATED", vendor_id, "Vendors", {'name': vendor_data['full_name_company']})
            return True, "تم تحديث المورد بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(str(e)); return False, f"فشل تحديث المورد: {e}"

    def delete_vendor(self, vendor_id):
        self._last_error = None
        
        # قائمة التحقق المسبق تبقى كما هي لأنها مفيدة
        tables_to_check = [
            ('VendorBills', 'vendor_id', 'فاتورة مورد'),
            ('PurchaseOrders', 'vendor_id', 'أمر شراء'),
            ('PurchaseReturns', 'vendor_id', 'مرتجع مشتريات'),
            ('Items', 'preferred_vendor_id', 'صنف (كمورد مفضل)'),
            ('PaymentVoucherTemplates', 'vendor_id', 'قالب سند صرف')
        ]
        
        try:
            # التحقق المسبق من الارتباطات
            for table, column, name in tables_to_check:
                query = f"SELECT COUNT(id) FROM {table} WHERE {column} = ?"
                count_result = self.db_manager.execute_query(query, (vendor_id,), fetch_one=True)
                if count_result and count_result[0] > 0:
                    message = f"لا يمكن حذف المورد لوجود {count_result[0]} {name} مرتبط به."
                    self._set_error(message)
                    return False, message

            # بدء عملية الحذف بالترتيب الصحيح
            self.db_manager.begin_transaction()
            vendor_info = self.db_manager.execute_query("SELECT full_name_company, vendor_code, ap_account_id FROM Vendors WHERE id=?", (vendor_id,), fetch_one=True, is_transaction_part=True)
            if not vendor_info:
                raise Exception("المورد غير موجود.")
            
            ap_account_id_to_delete = vendor_info['ap_account_id']
            
            if ap_account_id_to_delete:
                has_entries = self.db_manager.execute_query("SELECT 1 FROM JournalEntryLines WHERE account_id = ? LIMIT 1", (ap_account_id_to_delete,), fetch_one=True, is_transaction_part=True)
                if has_entries:
                    raise Exception("لا يمكن حذف المورد لوجود حركات محاسبية مرتبطة بحسابه.")

            # === بداية التعديل الجوهري ===
            # الخطوة 1: حذف المورد "الابن" أولاً لقطع العلاقة
            self.db_manager.execute_query("DELETE FROM Vendors WHERE id = ?", (vendor_id,), is_transaction_part=True)
            
            # الخطوة 2: حذف الحساب "الأب" بعد أن أصبح غير مرتبط
            if ap_account_id_to_delete:
                self.db_manager.execute_query("DELETE FROM ChartOfAccounts WHERE id = ?", (ap_account_id_to_delete,), is_transaction_part=True)
            # === نهاية التعديل الجوهري ===
            
            self.db_manager.commit_transaction()

            self.activity_logger.log_activity("VENDOR_DELETED", vendor_id, "Vendors", {'name': vendor_info['full_name_company']})
            return True, "تم حذف المورد وحسابه المرتبط بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"فشل حذف المورد: {e}")
            return False, self.get_last_error()
        
    def get_vendor_details(self, vendor_id):
        self._last_error = None
        try:
            vendor_info = self.db_manager.execute_query("SELECT * FROM Vendors WHERE id = ?", (vendor_id,), fetch_one=True)
            if not vendor_info: return None, [], []
            vendor_info = dict(vendor_info)
            currencies = self.db_manager.execute_query("SELECT vc.id, vc.currency_id, c.currency_name as name, vc.is_primary FROM VendorCurrencies vc JOIN Currencies c ON vc.currency_id = c.id WHERE vc.vendor_id = ?", (vendor_id,), fetch_all=True)
            bank_accounts = self.db_manager.execute_query("SELECT * FROM VendorBankAccounts WHERE vendor_id = ?", (vendor_id,), fetch_all=True)
            return (vendor_info, [dict(row) for row in currencies] if currencies else [], [dict(row) for row in bank_accounts] if bank_accounts else [])
        except Exception as e:
            self._set_error(f"Error fetching vendor details: {e}"); return None, [], []
    
    # --- Other helper and summary methods (from original file) ---
    def get_all_customers_summary(self):
        query = "SELECT c.id, c.customer_code, c.full_name_company, c.primary_phone, c.email, c.is_active, cat.name as category_name FROM Customers c LEFT JOIN CustomerCategories cat ON c.customer_category_id = cat.id ORDER BY c.full_name_company"
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_all_vendors_summary(self):
        query = "SELECT v.id, v.vendor_code, v.full_name_company, v.primary_phone, v.email, v.is_active, cat.name as category_name FROM Vendors v LEFT JOIN VendorCategories cat ON v.vendor_category_id = cat.id ORDER BY v.full_name_company"
        return self.db_manager.execute_query(query, fetch_all=True)
    
    # --- [دالة مساعدة جديدة] ---
    def _generate_next_code(self, table_name, column_name, prefix):
        """
        تولد الكود التالي بناءً على أعلى رقم موجود في قاعدة البيانات.
        مثال: إذا كان آخر كود هو CUST-10، ستعيد CUST-11.
        """
        self._last_error = None
        try:
            # هذا الاستعلام يستخرج الجزء الرقمي فقط من الكود ويحوله إلى عدد صحيح لإيجاد القيمة القصوى
            query = f"""
                SELECT MAX(CAST(SUBSTR({column_name}, {len(prefix) + 2}) AS INTEGER))
                FROM {table_name}
                WHERE {column_name} LIKE ?
            """
            like_pattern = f"{prefix}-%"
            result = self.db_manager.execute_query(query, (like_pattern,), fetch_one=True)
            
            last_number = 0
            if result and result[0] is not None:
                last_number = result[0]
            
            next_number = last_number + 1
            return f"{prefix}-{next_number}"
        except Exception as e:
            self._set_error(f"Failed to generate code for {prefix}: {e}")
            # في حال حدوث خطأ، نعود إلى الطريقة القديمة لضمان عدم توقف النظام
            return f"{prefix}-{int(datetime.now().timestamp())}"
        
    def generate_customer_code(self):
        return self._generate_next_code("Customers", "customer_code", "CUST")

    def generate_vendor_code(self):
        return self._generate_next_code("Vendors", "vendor_code", "VEND")


    def get_active_customer_categories_for_selection(self):
        query = "SELECT id, name FROM CustomerCategories ORDER BY name"
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_active_vendor_categories_for_selection(self):
        query = "SELECT id, name FROM VendorCategories ORDER BY name"
        return self.db_manager.execute_query(query, fetch_all=True)
    
    def get_vendor_details(self, vendor_id):
        vendor_query = "SELECT * FROM Vendors WHERE id = ?"
        vendor_info = self.db_manager.execute_query(vendor_query, (vendor_id,), fetch_one=True)
        if not vendor_info: return None, [], []
        vendor_info = dict(vendor_info)
        currencies_query = "SELECT * FROM VendorCurrencies WHERE vendor_id = ?"
        currencies = self.db_manager.execute_query(currencies_query, (vendor_id,), fetch_all=True)
        bank_accounts_query = "SELECT * FROM VendorBankAccounts WHERE vendor_id = ?"
        bank_accounts = self.db_manager.execute_query(bank_accounts_query, (vendor_id,), fetch_all=True)
        return (vendor_info, [dict(row) for row in currencies] if currencies else [], [dict(row) for row in bank_accounts] if bank_accounts else [])