import sqlite3
from datetime import datetime, date # إضافة date لاستخدامها في بعض الفحوصات
import json # قد نحتاجها لتخزين تفاصيل إضافية في الجرنال إنترز
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from core.session_manager import SessionManager
from core.db_manager import DBManager
from modules.general_ledger.gl_manager import GeneralLedgerManager # NEW: لاستخدام وظائف الأستاذ العام
#from modules.general_ledger.journal_entry_model import JournalEntryModel # إذا كان لديك هذا الكلاس
# إذا لم يكن لديك JournalEntryModel، سنقوم بتعريف هيكل بسيط له هنا أو نمرره كقاموس.
from core.accounting_data import AccountingData
from modules.general_ledger.journal_manager import JournalManager
# ثوابت لأسماء أنواع الحسابات ومجموعات دليل الحسابات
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


class CashBankManager:
    def __init__(self, db_path=None):
        # 1. يتم إنشاء كائن اتصال واحد فقط هنا
        self.db_manager = DBManager(db_name=db_path) if db_path else DBManager()
        
        # 2. يتم تمرير نفس الاتصال إلى كل المدراء الآخرين
        self.gl_manager = GeneralLedgerManager(db_manager=self.db_manager)
        self.journal_manager = JournalManager(db_manager=self.db_manager, gl_manager=self.gl_manager)
        self.accounting_data = AccountingData(db_manager=self.db_manager) # <<< تأكد من تمريره هنا أيضًا
        
        self._last_error_message = None

    def _set_error(self, message):
        self._last_error_message = message
        if message:
            print(f"CashBankManager Error: {message}")

    def get_last_error(self):
        error = self._last_error_message
        self._last_error_message = None
        return error

    # ... (الدوال الموجودة مسبقًا: _find_account_type_id, _find_chart_of_accounts_id, _create_operational_account_if_not_exists) ...
    # ... (دوال Bank Accounts الموجودة مسبقًا: add_bank_account, update_bank_account, delete_bank_account, get_bank_account, get_all_cash_bank_accounts, get_bank_accounts, get_cash_accounts, get_bank_and_cash_accounts) ...
    # ... (دالة get_currencies الموجودة مسبقًا - سنتركها هنا مؤقتاً لكن من الأفضل أن تكون في AccountingData) ...
    # ... (دوال Transfers الموجودة مسبقًا: add_transfer, update_transfer, delete_transfer, get_transfer, get_transfers, get_transfers_summary) ...

    # ملاحظة: دالة get_currencies يجب أن تكون في accounting_data.py أو في مكان أعم،
    # ولكن للحفاظ على تشغيل الواجهات حالياً، سنتركها هنا.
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

    def get_currencies(self):
        """
        Retrieves all active currencies from the database.
        """
        self._set_error(None)
        query = "SELECT id, currency_name, currency_code, symbol, is_active FROM Currencies WHERE is_active = 1 ORDER BY currency_name"
        try:
            return self.db_manager.execute_query(query, fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get currencies: {str(e)}")
            return []
        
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

    def get_cash_bank_account(self, account_id):
        self._set_error(None)
        query = """
            SELECT
                ba.id,
                ba.account_name,
                ba.account_number,
                ba.bank_name,
                ba.branch_name,
                ba.swift_code,
                ba.iban,
                ba.is_active,
                -- ba.is_bank_account, -- هذا العمود ليس في مخطط الجدول الذي قدمته
                ba.chart_of_account_id, -- تم التعديل من coa_account_id
                ba.currency_id,
                ba.opening_balance, 
                ba.opening_balance_date,
                ba.notes,
                c.currency_code,         -- افترضت أن اسم العمود code في جدول Currencies
                c.currency_name,         -- افترضت أن اسم العمود name في جدول Currencies
                c.symbol AS currency_symbol,
                coa.account_code,
                coa.description AS coa_description,
                at.name AS account_type_name
                -- at.base_type AS account_base_type,       -- هذه الأعمدة ليست ضرورية هنا بالضرورة
                -- at.normal_balance AS account_normal_balance -- ويمكن جلبها إذا احتجت إليها
            FROM BankAccounts ba
            JOIN Currencies c ON ba.currency_id = c.id
            JOIN ChartOfAccounts coa ON ba.chart_of_account_id = coa.id -- تم التعديل
            JOIN AccountTypes at ON coa.account_type_id = at.id
            WHERE ba.id = ?
        """
        try:
            # ملاحظة: في bank_account_widget.py، يتم استخدام account_data.get('initial_balance')
            # تأكد من أن هذا الحقل 'initial_balance' موجود في BankAccounts أو يُحسب بشكل صحيح
            # مخططك لـ BankAccounts يحتوي على opening_balance و current_balance.
            # سأفترض أنك تحتاج إلى جلب opening_balance أيضًا إذا كان مهمًا للعرض/التعديل.
            # وأيضاً is_bank_account غير موجود في مخططك، ولكنه مستخدم في الواجهة.
            # يجب التأكد من تطابق الأعمدة بين الكود ومخطط قاعدة البيانات.
            return self.db_manager.execute_query(query, (account_id,), fetch_one=True)
        except Exception as e:
            self._set_error(f"Failed to get bank account with ID {account_id}: {str(e)}")
            return None



    # في ملف: modules/cash_bank/cash_bank_manager.py
# داخل الكلاس CashBankManager

    def add_bank_account(self, account_name, bank_name, account_number, iban, currency_id,
                        opening_balance, opening_balance_date,
                        chart_of_account_id,
                        notes=None, is_active=True, user_id=None):
        """
        Creates a new bank/cash account.
        CORRECTED: Now creates AND IMMEDIATELY POSTS the opening balance journal entry.
        """
        self._set_error(None)
        current_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if not all([account_name, currency_id, chart_of_account_id]):
            self._set_error("اسم الحساب، العملة، وحساب الربط بدليل الحسابات مطلوبة.")
            return None
        
        try:
            opening_balance = float(opening_balance)
        except (ValueError, TypeError):
            opening_balance = 0.0

        if opening_balance != 0 and not opening_balance_date:
            self._set_error("تاريخ الرصيد الافتتاحي مطلوب إذا كان هناك رصيد افتتاحي.")
            return None

        try:
            self.db_manager.begin_transaction()

            query = """
                INSERT INTO BankAccounts (account_name, bank_name, account_number, iban, currency_id,
                                        opening_balance, opening_balance_date, chart_of_account_id,
                                        notes, is_active,  created_at, updated_at, created_by_user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            params = (account_name, bank_name, account_number, iban, currency_id,
                    opening_balance, opening_balance_date, chart_of_account_id,
                    notes, is_active, current_time_str, current_time_str, user_id)
            
            new_id = self.db_manager.execute_query(query, params, is_transaction_part=True)
            if not new_id:
                raise Exception("فشل في إضافة سجل الحساب البنكي.")

            # --- بداية التعديل الجوهري ---
            if opening_balance != 0:
                equity_account_id = self.accounting_data.get_account_id_by_purpose('opening_balance_equity')
                if not equity_account_id:
                    raise Exception("لم يتم العثور على حساب حقوق الملكية للأرصدة الافتتاحية.")

                journal_description = f"تسجيل الرصيد الافتتاحي للحساب: {account_name}"
                
                journal_lines = [
                    {'account_id': chart_of_account_id, 'debit': opening_balance, 'credit': 0.0, 'line_description': 'رصيد افتتاحي'},
                    {'account_id': equity_account_id, 'debit': 0.0, 'credit': opening_balance, 'line_description': 'رصيد افتتاحي مقابل'}
                ]

                # الخطوة 1: إنشاء القيد (سيكون في حالة مسودة)
                success_je, journal_id = self.journal_manager.add_journal_entry(
                    journal_date=opening_balance_date,
                    description=journal_description,
                    journal_items=journal_lines,
                    created_by_user_id=user_id,
                    source_document_type='BankAccountOpening',
                    source_document_id=new_id
                )
                if not success_je:
                    error_msg = self.journal_manager.get_last_error() or str(journal_id)
                    raise Exception(f"فشل في إنشاء قيد الرصيد الافتتاحي: {error_msg}")

                # الخطوة 2 (الجديدة والمهمة): ترحيل القيد فوراً
                post_success, post_message = self.journal_manager.post_journal_entry(journal_id, user_id)
                if not post_success:
                    # هذا خطأ حرج، يجب التراجع عن كل شيء إذا فشل الترحيل
                    raise Exception(f"تم إنشاء القيد ولكن فشل ترحيله: {post_message}")

            # --- نهاية التعديل الجوهري ---

            self.db_manager.commit_transaction()
            return new_id

        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"حدث خطأ أثناء إضافة الحساب البنكي: {e}")
            import traceback
            traceback.print_exc()
            return None
        
    # استبدل هذه الدالة بالكامل في cash_bank_manager.py

    def update_bank_account(self, account_id, account_name, bank_name, account_number, iban,
                            currency_id, chart_of_account_id, notes=None, is_active=True):
        """
        يقوم بتحديث حساب بنكي أو نقدي موجود.
        CORRECTED: The function now consistently returns a tuple (success, message).
        """
        self._set_error(None)
        current_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # --- بداية التصحيح: تعديل قيم الإرجاع ---
        if not all([account_id, account_name, currency_id, chart_of_account_id]):
            self._set_error("المعرف، اسم الحساب، العملة، وحساب الربط مطلوبة للتحديث.")
            return False, self.get_last_error()

        try:
            # التحقق من عدم تكرار اسم الحساب
            existing_check = self.db_manager.execute_query(
                "SELECT id FROM BankAccounts WHERE account_name = ? AND id != ?",
                (account_name, account_id), fetch_one=True
            )
            if existing_check:
                self._set_error(f"الاسم '{account_name}' مستخدم بالفعل لحساب آخر.")
                return False, self.get_last_error()

            query = """
                UPDATE BankAccounts SET
                    account_name = ?, bank_name = ?, account_number = ?, iban = ?, currency_id = ?,
                    chart_of_account_id = ?, notes = ?, is_active = ?, updated_at = ?
                WHERE id = ?
            """
            params = (account_name, bank_name, account_number, iban, currency_id,
                        chart_of_account_id, notes, is_active, current_time_str, account_id)
            
            # دالة execute_query لـ UPDATE يجب أن تعيد عدد الصفوف المتأثرة أو True
            result = self.db_manager.execute_query(query, params) 
            
            if result:
                return True, "تم تحديث الحساب بنجاح."
            else:
                # قد يكون السبب أن الـ ID غير موجود
                self._set_error("لم يتم العثور على الحساب لتحديثه أو لم تحدث تغييرات.")
                return False, self.get_last_error()

        except sqlite3.IntegrityError as e:
            self._set_error(f"خطأ في تكامل البيانات عند التحديث: {e}.")
            return False, self.get_last_error()
        except Exception as e:
            self._set_error(f"حدث خطأ غير متوقع أثناء تحديث الحساب البنكي: {e}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()
        # --- نهاية التصحيح ---
        
    def get_bank_account_id_by_coa_id(self, coa_id):
        """
        يتحقق مما إذا كان معرّف حساب دليل الحسابات (coa_id) مرتبطًا بأي حساب بنكي.
        يعيد معرّف الحساب البنكي (id من جدول BankAccounts) إذا كان مرتبطًا، وإلا يعيد None.
        """
        self._set_error(None)
        if coa_id is None:
            return None # لا يمكن أن يكون مرتبطًا إذا كان الـ ID هو None
            
        # تأكد من أن اسم العمود في جدول BankAccounts هو chart_of_account_id
        query = "SELECT id FROM BankAccounts WHERE chart_of_account_id = ? LIMIT 1"
        try:
            # افترض أن self.db_manager هو كائن DBManager مهيأ بشكل صحيح
            result = self.db_manager.execute_query(query, (coa_id,), fetch_one=True)
            if result:
                return result['id'] # وجد حساب بنكي مرتبط
            else:
                return None # لم يتم العثور على حساب بنكي مرتبط بهذا الـ COA ID
        except Exception as e:
            self._set_error(f"خطأ أثناء التحقق من ارتباط حساب دليل الحسابات {coa_id} بحساب بنكي: {str(e)}")
            print(f"Error checking COA ID link in BankAccounts: {e}") # طباعة الخطأ للتتبع
            # في حالة الخطأ، من الأسلم افتراض أنه غير مرتبط أو التعامل مع الخطأ بشكل مناسب
            return None 
        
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


    def delete_bank_account(self, account_id, ):
        """
        Deletes a bank or cash account and its corresponding COA entry.
        Only allowed if there are no related transactions.
        """
        self._set_error(None)
        if not account_id:
            self._set_error("Account ID is required for deletion.")
            return False, self.get_last_error()

        try:
            self.db_manager.begin_transaction() # *** تعديل ***

            # 1. Check for related transactions in BankAccountTransactions (هذه النقطة تحتاج لمراجعة)
            # BankAccountTransactions قد تربط بـ ChartOfAccounts.id وليس BankAccounts.id
            # لذا، يجب الحصول على chart_of_account_id أولاً
            existing_account_details = self.get_cash_bank_account(account_id)
            if not existing_account_details:
                # قد يكون قد تم حذفه بالفعل، أو خطأ في ID
                # إذا كان الحذف جزءًا من عملية أكبر، قد لا نعتبر هذا خطأ فادحًا إذا لم يوجد
                print(f"Warning: Bank account with ID {account_id} not found for deletion check, might be already deleted.")
                chart_of_account_id_to_check = None # لن نستطيع التحقق من الحركات
            else:
                chart_of_account_id_to_check = existing_account_details['chart_of_account_id']

            if chart_of_account_id_to_check:
                # هذا يفترض أن BankAccountTransactions.account_id هو chart_of_account_id
                transactions_count = self.db_manager.execute_query(
                    "SELECT COUNT(*) FROM BankAccountTransactions WHERE account_id = ?",
                    (chart_of_account_id_to_check,), fetch_one=True, is_transaction_part=True
                )['COUNT(*)']
                if transactions_count > 0:
                    raise Exception("Cannot delete account: It has associated transactions in BankAccountTransactions.")

            # 2. Delete from BankAccounts table
            delete_bank_query = "DELETE FROM BankAccounts WHERE id = ?"
            rows_affected_bank = self.db_manager.execute_query(delete_bank_query, (account_id,), is_transaction_part=True)
            # if rows_affected_bank == 0 and existing_account_details: # إذا كان موجودًا ولم يتأثر الحذف
            #     raise Exception("No rows affected when deleting bank account. Account might not exist or an issue occurred.")

            # 3. Delete from ChartOfAccounts
            # gl_manager.delete_account يتوقع أن يرجع (True, message) أو (False, error_message)
            if chart_of_account_id_to_check: # فقط إذا كان لدينا COA ID
                gl_success, gl_msg = self.gl_manager.delete_account(chart_of_account_id_to_check) # user_id ليس وسيطًا حاليًا
                if not gl_success:
                    # إذا فشل حذف COA، ولكن تم حذف BankAccount، قد يكون هذا وضعًا غير متناسق
                    # لذا، قد يكون من الأفضل وضع حذف COA أولاً والتحقق من نجاحه
                    raise Exception(f"Failed to delete COA account: {gl_msg}")
            elif existing_account_details: # إذا كان الحساب البنكي موجودًا ولكن لا يوجد له COA مرتبط (حالة غير متوقعة)
                print(f"Warning: COA ID for bank account {account_id} was not found, so COA entry was not deleted.")


            self.db_manager.commit_transaction() # *** تعديل ***
            self._set_error(None) 
            return True, "Account deleted successfully."

        except Exception as e:
            self.db_manager.rollback_transaction() # *** تعديل ***
            self._set_error(f"Error deleting bank account: {str(e)}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()
        finally:
            if hasattr(self.db_manager, 'end_transaction'): # *** إضافة للاتساق ***
                self.db_manager.end_transaction()


    

    

    def get_currency_id_by_code(self, currency_code):
        """
        Retrieves the ID of a currency by its code.
        Returns None if not found.
        """
        self._set_error(None)
        query = "SELECT id FROM Currencies WHERE code = ?"
        try:
            result = self.db_manager.execute_query(query, (currency_code,), fetch_one=True)
            if result:
                return result['id']
            self._set_error(f"Currency with code '{currency_code}' not found.")
            return None
        except Exception as e:
            self._set_error(f"Failed to get currency ID by code: {str(e)}")
            return None

    # الدوال الموجودة مسبقًا هنا... (get_all_cash_bank_accounts, get_bank_accounts, get_cash_accounts, get_bank_and_cash_accounts)
    def get_all_cash_bank_accounts(self):
        self._set_error(None)
        query = """
            SELECT
                ba.id,
                coa.account_code,          
                ba.account_name,           
                at.name AS account_type_name, 
                cur.currency_name,         
                ba.opening_balance AS initial_balance, -- تم تغيير الاسم ليتوافق مع الواجهة
                ba.bank_name,              
                ba.account_number AS bank_account_number, -- تم تغيير الاسم ليتوافق مع الواجهة     
                ba.is_active,              
                ba.chart_of_account_id,    
                coa.account_type_id,       
                ba.currency_id,            
                coa.parent_account_id,     
                ba.swift_code,
                ba.iban,
                ba.notes AS description    
            FROM BankAccounts ba
            JOIN ChartOfAccounts coa ON ba.chart_of_account_id = coa.id
            JOIN AccountTypes at ON coa.account_type_id = at.id
            JOIN Currencies cur ON ba.currency_id = cur.id
            ORDER BY ba.account_name
        """
        try:
            accounts = self.db_manager.execute_query(query, fetch_all=True)
            return accounts
        except Exception as e:
            self._set_error(f"Failed to get all cash/bank accounts: {str(e)}")
            return []
    def get_bank_accounts(self):
        """
        Retrieves only bank accounts.
        """
        self._set_error(None)
        query = """
            SELECT
                ba.id,
                ba.account_name,
                ba.account_number,
                ba.bank_name,
                ba.branch_name,
                ba.current_balance,
                ba.currency_id,
                c.currency_code,
                ba.is_active,
                ba.chart_of_account_id,
                coa.account_code
            FROM BankAccounts ba
            JOIN Currencies c ON ba.currency_id = c.id
            JOIN ChartOfAccounts coa ON ba.chart_of_account_id = coa.id
            JOIN AccountTypes at ON coa.account_type_id = at.id
            WHERE at.name = ?
            ORDER BY ba.account_name
        """
        try:
            return self.db_manager.execute_query(query, (COA_TYPE_NAME_BANK_OPERATIONAL,), fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get bank accounts: {str(e)}")
            return []

    def get_cash_accounts(self):
        """
        Retrieves only cash accounts (e.g., petty cash, main cash).
        """
        self._set_error(None)
        query = """
            SELECT
                ba.id,
                ba.account_name,
                ba.account_number, -- May be null for cash accounts
                ba.bank_name,      -- May be null for cash accounts
                ba.branch_name,    -- May be null for cash accounts
                ba.current_balance,
                ba.currency_id,
                c.currency_code,
                ba.is_active,
                ba.chart_of_account_id,
                coa.account_code
            FROM BankAccounts ba
            JOIN Currencies c ON ba.currency_id = c.id
            JOIN ChartOfAccounts coa ON ba.chart_of_account_id = coa.id
            JOIN AccountTypes at ON coa.account_type_id = at.id
            WHERE at.name = ?
            ORDER BY ba.account_name
        """
        try:
            return self.db_manager.execute_query(query, (COA_TYPE_NAME_CASH_OPERATIONAL,), fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get cash accounts: {str(e)}")
            return []
        
    # --- Transfers Management ---

    # في ملف: modules/cash_bank/cash_bank_manager.py

# ... (الكود السابق)
    def add_transfer(self, transfer_number, from_account_id, to_account_id,
                     transfer_date, amount, currency_id,
                     status="Pending", transfer_fee=0.0, notes=None,
                     user_id=None, exchange_rate=1.0, transfer_method='Manual'):
        """
        [مُعدَّل] ينشئ حوالة جديدة بحالة "معلقة" في جدول Transfers فقط، بدون إنشاء أي قيد محاسبي.
        """
        self._set_error(None)

        if not all([transfer_number, from_account_id, to_account_id, transfer_date, amount, currency_id]):
            self._set_error("الحقول الأساسية للتحويل مطلوبة.")
            return False, self.get_last_error()

        if from_account_id == to_account_id:
            self._set_error("لا يمكن التحويل من وإلى نفس الحساب.")
            return False, self.get_last_error()
        
        try:
            # --- تحديد transfer_type ---
            from_account_info = self.get_cash_bank_account(from_account_id)
            to_account_info = self.get_cash_bank_account(to_account_id)
            if not from_account_info or not to_account_info:
                raise Exception("لم يتم العثور على حساب المصدر أو الوجهة.")

            transfer_type = "Internal"
            if from_account_info['currency_id'] != to_account_info['currency_id']:
                transfer_type = "External"

            # --- إضافة سجل التحويل فقط ---
            insert_transfer_query = """
                INSERT INTO Transfers (
                    transfer_number, from_account_id, to_account_id, transfer_date,
                    amount, currency_id, transfer_type, status, transfer_fee, description, 
                    created_by_user_id, exchange_rate, transfer_method
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            transfer_params = (
                transfer_number, from_account_id, to_account_id, transfer_date,
                amount, currency_id, transfer_type, status, transfer_fee, notes,
                user_id, exchange_rate, transfer_method
            )
            transfer_id = self.db_manager.execute_query(insert_transfer_query, transfer_params)
            
            if not transfer_id:
                raise Exception("فشل في إضافة سجل الحوالة.")

            return True, f"تم حفظ الحوالة بنجاح بالمعرف: {transfer_id}"

        except Exception as e:
            self._set_error(f"حدث خطأ أثناء إضافة الحوالة: {e}")
            return False, self.get_last_error()


    # Place this new method inside the CashBankManager class in cash_bank_manager.py

    # في ملف: modules/cash_bank/cash_bank_manager.py

# ... (الكود السابق)

    def approve_transfer(self, transfer_id, user_id):
        """
        [مُصحح بالكامل] يعتمد الحوالة، مع التحقق من أنها ليست ملغاة، وينشئ قيد يومية واحد متوازن، ثم يرحله فوراً.
        """
        self._set_error(None)
        
        try:
            self.db_manager.begin_transaction()

            # الخطوة 1: جلب تفاصيل الحوالة والتأكد من حالتها
            transfer = self.get_transfer(transfer_id)
            if not transfer:
                raise Exception(f"الحوالة بالمعرف {transfer_id} غير موجودة.")

            if transfer['status'] == 'Approved':
                raise Exception("هذه الحوالة معتمدة بالفعل.")
            
            # --- بداية الإضافة: التحقق من الحوالة الملغاة ---
            if transfer['status'] == 'Canceled':
                raise Exception("لا يمكن اعتماد حوالة ملغاة.")
            # --- نهاية الإضافة ---

            # الخطوة 2: تحضير بيانات القيد المحاسبي
            from_account_info = self.get_cash_bank_account(transfer['from_account_id'])
            to_account_info = self.get_cash_bank_account(transfer['to_account_id'])
            if not from_account_info or not to_account_info:
                raise Exception("لا يمكن استرجاع تفاصيل حسابات الحوالة.")

            from_coa_id = from_account_info['chart_of_account_id']
            to_coa_id = to_account_info['chart_of_account_id']
            amount = transfer['amount']
            transfer_fee = transfer['transfer_fee']
            
            journal_description = f"اعتماد حوالة رقم {transfer['transfer_number']} من {from_account_info['account_name']} إلى {to_account_info['account_name']}"
            
            total_credit_amount = Decimal(str(amount)) + Decimal(str(transfer_fee))

            journal_items = [
                # الطرف المدين: الحساب المستلم للمبلغ
                {'account_id': to_coa_id, 'debit': float(amount), 'credit': 0.0, 'line_description': f"إيداع مبلغ الحوالة"},
                # الطرف الدائن: الحساب المرسل للمبلغ الإجمالي
                {'account_id': from_coa_id, 'debit': 0.0, 'credit': float(total_credit_amount), 'line_description': f"سحب مبلغ الحوالة والرسوم"}
            ]

            # إضافة بند لمصروف الرسوم إذا كانت موجودة
            if transfer_fee > 0:
                fee_expense_account_id = self.accounting_data.get_account_id_by_purpose('transfer_fees_expense')
                if not fee_expense_account_id:
                     raise Exception("حساب مصروفات رسوم التحويل غير مهيأ.")
                
                journal_items.append(
                    {'account_id': fee_expense_account_id, 'debit': float(transfer_fee), 'credit': 0.0, 'line_description': f"رسوم حوالة رقم {transfer['transfer_number']}"}
                )

            # الخطوة 3: إنشاء القيد المحاسبي
            success_je, journal_id = self.journal_manager.add_journal_entry(
                journal_date=transfer['transfer_date'],
                description=journal_description,
                journal_items=journal_items,
                created_by_user_id=user_id,
                source_document_type='Transfer',
                source_document_id=transfer_id
            )

            if not success_je:
                raise Exception(f"فشل في إنشاء قيد اليومية: {journal_id}")

            # الخطوة 4: ترحيل القيد الذي تم إنشاؤه مباشرة
            post_success, post_message = self.journal_manager.post_journal_entry(journal_id, user_id)
            if not post_success:
                raise Exception(f"تم إنشاء القيد ولكن فشل ترحيله: {post_message}")

            # الخطوة 5: تحديث حالة الحوالة وربطها بالقيد المرحّل
            update_transfer_query = """
                UPDATE Transfers 
                SET status = 'Approved', voucher_id = ?, voucher_type = 'Journals', updated_at = ?, updated_by_user_id = ?
                WHERE id = ?
            """
            update_params = (journal_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user_id, transfer_id)
            self.db_manager.execute_query(update_transfer_query, update_params, is_transaction_part=True)

                    # --- بداية الإضافة الجديدة: تسجيل الحركات بعد نجاح كل شيء ---
            total_withdrawn_amount = float(transfer['amount']) + float(transfer['transfer_fee'])
            
            # تسجيل حركة السحب من الحساب المصدر
            self.log_bank_account_transaction(
                cash_bank_account_id=transfer['from_account_id'],
                transaction_date=transfer['transfer_date'],
                transaction_type='Transfer Out',
                amount=total_withdrawn_amount,
                description=f"تحويل إلى حساب: {to_account_info['account_name']}",
                reference_type='Transfer',
                reference_id=transfer_id,
                user_id=user_id
            )

            # تسجيل حركة الإيداع في الحساب الهدف
            self.log_bank_account_transaction(
                cash_bank_account_id=transfer['to_account_id'],
                transaction_date=transfer['transfer_date'],
                transaction_type='Transfer In',
                amount=float(transfer['amount']),
                description=f"تحويل من حساب: {from_account_info['account_name']}",
                reference_type='Transfer',
                reference_id=transfer_id,
                user_id=user_id
            )
            # --- نهاية الإضافة الجديدة ---

            
            self.db_manager.commit_transaction()
            return True, f"تم اعتماد الحوالة رقم {transfer['transfer_number']} وترحيل القيد المحاسبي بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"حدث خطأ أثناء اعتماد الحوالة: {e}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()

# ... (بقية الكود)

    def update_transfer(self, transfer_id, transfer_number, from_account_id, to_account_id,
                        transfer_date, amount, currency_id, status,
                        transfer_fee=0.0, notes=None, user_id=None, exchange_rate=1.0,
                        transfer_method='Manual'):
        self._set_error(None)

        # --- التحقق المبدئي المعدل ---
        if not all([transfer_id, transfer_number, from_account_id, to_account_id, transfer_date, amount, currency_id, status]):
            self._set_error("الحقول الأساسية لتحديث التحويل مطلوبة (المعرف، الرقم، من/إلى حساب، التاريخ، المبلغ، العملة، الحالة).")
            return False, self.get_last_error()
        # --- نهاية التحقق المعدل ---

        if amount <= 0:
            self._set_error("Transfer amount must be positive.")
            return False, self.get_last_error()

        if isinstance(transfer_date, date):
            transfer_date_str = transfer_date.strftime("%Y-%m-%d")
        elif isinstance(transfer_date, str):
            try:
                datetime.strptime(transfer_date, "%Y-%m-%d")
                transfer_date_str = transfer_date
            except ValueError:
                 self._set_error("Invalid date format for transfer_date. Use \'YYYY-MM-DD\' string.")
                 return False, self.get_last_error()
        else:
            self._set_error("Invalid date type for transfer_date. Use datetime.date or \'YYYY-MM-DD\' string.")
            return False, self.get_last_error()

        try:
            self.db_manager.begin_transaction()

            # --- جلب معلومات التحويل الحالي والقيد المرتبط ---
            current_transfer = self.get_transfer(transfer_id)
            if not current_transfer:
                self.db_manager.rollback_transaction()
                self._set_error(f"Transfer with ID {transfer_id} not found.")
                return False, self.get_last_error()
            
            # تأكد من أسماء الأعمدة الفعلية في جدول Transfers
            current_journal_id = current_transfer['voucher_id'] 
            current_journal_type = current_transfer['voucher_type']
            # تأكد من أن voucher_type يخزن اسم جدول القيد الفعلي (Journals)
            is_journal_linked = current_journal_id and current_journal_type == 'Journals'

            # --- تحديد transfer_type وجلب معلومات الحسابات ---
            from_account_info = self.get_cash_bank_account(from_account_id)
            if not from_account_info:
                self.db_manager.rollback_transaction()
                self._set_error(f"خطأ: لم يتم العثور على حساب المصدر (من) بالمعرف: {from_account_id}.")
                return False, self.get_last_error()

            to_account_info = self.get_cash_bank_account(to_account_id)
            if not to_account_info:
                self.db_manager.rollback_transaction()
                self._set_error(f"خطأ: لم يتم العثور على حساب الوجهة (إلى) بالمعرف: {to_account_id}.")
                return False, self.get_last_error()

            if from_account_info['currency_id'] != to_account_info['currency_id']:
                transfer_type = "External"
                if exchange_rate <= 0:
                    self.db_manager.rollback_transaction()
                    self._set_error("يجب توفير سعر صرف موجب للتحويلات بين عملات مختلفة.")
                    return False, self.get_last_error()
            else:
                transfer_type = "Internal"
                exchange_rate = 1.0
            # --- نهاية تحديد transfer_type ---

            from_coa_id = from_account_info['chart_of_account_id']
            to_coa_id = to_account_info['chart_of_account_id']
            if not from_coa_id or not to_coa_id:
                 self.db_manager.rollback_transaction()
                 self._set_error("خطأ: حساب المصدر أو الوجهة غير مرتبط بحساب في دليل الحسابات.")
                 return False, self.get_last_error()

            # --- تحديث سجل التحويل --- 
            update_transfer_query = """
                UPDATE Transfers SET
                    transfer_number = ?, from_account_id = ?, to_account_id = ?, transfer_date = ?,
                    amount = ?, currency_id = ?, transfer_type = ?, status = ?, transfer_fee = ?,
                    description = ?, updated_by_user_id = ?, updated_at = ?, exchange_rate = ?,
                    transfer_method = ? 
                WHERE id = ?
            """
            current_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            transfer_params = (
                transfer_number, from_account_id, to_account_id, transfer_date_str,
                amount, currency_id, transfer_type, status, transfer_fee, notes,
                user_id, current_time_str, exchange_rate, transfer_method,
                transfer_id
            )
            
            rows_affected = self.db_manager.execute_query(update_transfer_query, transfer_params, is_transaction_part=True)
            
            if rows_affected is None:
                 raise Exception("Failed to update transfer record.")

            # --- تحديث قيد اليومية المرتبط (إذا وجد) --- 
            # **تحذير:** هذا يحدّث البيانات الوصفية فقط. التغيير في المبالغ/الحسابات يتطلب عكس القيد القديم وإنشاء جديد.
            if is_journal_linked:
                journal_description = f"Updated Transfer {transfer_number} from {from_account_info['account_name']} to {to_account_info['account_name']}"
                
                # استدعاء دالة تحديث بيانات القيد الوصفية في gl_manager
                success_je_update, msg_je_update = self.gl_manager.update_journal_entry_metadata(
                    journal_id=current_journal_id,
                    journal_date=transfer_date_str, 
                    description=journal_description,
                    updated_by_user_id=user_id,
                    # التأكد من أن الأعمدة source_document_id/type موجودة في Journals
                    source_document_id=transfer_id, 
                    source_document_type='Transfer'
                )
                if not success_je_update:
                    # اعتباره خطأ حرج يتطلب rollback
                    raise Exception(f"Failed to update journal metadata for transfer: {msg_je_update}")
            # --- نهاية تحديث قيد اليومية ---

            self.db_manager.commit_transaction()
            return True, "Transfer updated successfully."

        except Exception as e:
            self.db_manager.rollback_transaction()
            import traceback
            traceback.print_exc()
            self._set_error(f"Error updating transfer: {str(e)}")
            return False, self.get_last_error()
        finally:
            if hasattr(self.db_manager, 'end_transaction'):
                self.db_manager.end_transaction()


    def delete_transfer(self, transfer_id, user_id=None):
        self._set_error(None)
        if not transfer_id:
            self._set_error("Transfer ID is required for deletion.")
            return False, self.get_last_error()

        try:
            self.db_manager.begin_transaction() # *** تعديل ***

            related_journal_entry_info = self.db_manager.execute_query(
                "SELECT related_journal_entry_id FROM BankAccountTransactions WHERE reference_type = 'Transfer' AND reference_id = ? LIMIT 1",
                (transfer_id,), fetch_one=True, is_transaction_part=True
            )
            journal_entry_id_to_delete = None
            if related_journal_entry_info:
                journal_entry_id_to_delete = related_journal_entry_info['related_journal_entry_id']

            delete_transfer_query = "DELETE FROM Transfers WHERE id = ?"
            rows_affected_transfer = self.db_manager.execute_query(delete_transfer_query, (transfer_id,), is_transaction_part=True)
            # if rows_affected_transfer == 0:
            #     raise Exception("No rows affected when deleting transfer. Transfer might not exist.")

            self.db_manager.execute_query(
                "DELETE FROM BankAccountTransactions WHERE reference_type = 'Transfer' AND reference_id = ?",
                (transfer_id,), is_transaction_part=True
            )
            
            if journal_entry_id_to_delete:
                # gl_manager.delete_journal_entry أو delete_journal_voucher
                success_delete_je, gl_msg = self.gl_manager.delete_journal_voucher(journal_entry_id_to_delete) # user_id ليس وسيطًا حاليًا
                if not success_delete_je:
                    print(f"Warning: Failed to delete associated journal entry {journal_entry_id_to_delete}: {gl_msg}")

            self.db_manager.commit_transaction() # *** تعديل ***
            self._set_error(None)
            return True, "Transfer deleted successfully."

        except Exception as e:
            self.db_manager.rollback_transaction() # *** تعديل ***
            self._set_error(f"Error deleting transfer: {str(e)}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()
        finally:
            if hasattr(self.db_manager, 'end_transaction'): # *** إضافة للاتساق ***
                self.db_manager.end_transaction()


    def get_transfer(self, transfer_id):
        """
        Retrieves a single transfer by its ID, including related account and currency details.
        """
        self._set_error(None)
        # --- CORRECTED: Selected t.description instead of t.notes for consistency ---
        query = """
            SELECT
                t.id,
                t.transfer_number,
                t.from_account_id,
                t.to_account_id,
                t.transfer_date,
                t.amount,
                t.currency_id,
                t.transfer_type,
                t.status,
                t.transfer_fee,
                t.description,
                t.created_at,
                t.created_by_user_id,
                t.updated_at AS last_modified_at,
                t.updated_by_user_id AS last_modified_by,
                fa.account_name AS from_account_name,
                fa.account_number AS from_account_number,
                ta.account_name AS to_account_name,
                ta.account_number AS to_account_number,
                c.currency_code,
                c.currency_name,
                t.exchange_rate,
                t.voucher_id,
                t.voucher_type
            FROM Transfers t
            JOIN BankAccounts fa ON t.from_account_id = fa.id
            JOIN BankAccounts ta ON t.to_account_id = ta.id
            JOIN Currencies c ON t.currency_id = c.id
            WHERE t.id = ?
        """
        try:
            return self.db_manager.execute_query(query, (transfer_id,), fetch_one=True)
        except Exception as e:
            self._set_error(f"Failed to get transfer with ID {transfer_id}: {str(e)}")
            return None

    def get_transfers(self, filters=None):
        """
        Retrieves a list of transfers based on filters.
        Filters can include: from_account_id, to_account_id, transfer_type, status, start_date, end_date.
        """
        self._set_error(None)
        # --- CORRECTED: Selected t.description instead of t.notes for consistency ---
        query = """
            SELECT
                t.id,
                t.transfer_number,
                t.from_account_id,
                t.to_account_id,
                t.transfer_date,
                t.amount,
                t.currency_id,
                t.transfer_type,
                t.status,
                t.transfer_fee,
                t.description,
                t.created_at,
                t.created_by_user_id,
                t.updated_at AS last_modified_at,
                t.updated_by_user_id AS last_modified_by,
                fa.account_name AS from_account_name,
                fa.account_number AS from_account_number,
                ta.account_name AS to_account_name,
                ta.account_number AS to_account_number,
                c.currency_code,
                c.currency_name
            FROM Transfers t
            JOIN BankAccounts fa ON t.from_account_id = fa.id
            JOIN BankAccounts ta ON t.to_account_id = ta.id
            JOIN Currencies c ON t.currency_id = c.id
            WHERE 1=1
        """
        params = []

        if filters:
            if 'from_account_id' in filters and filters['from_account_id'] != -1:
                query += " AND t.from_account_id = ?"
                params.append(filters['from_account_id'])
            if 'to_account_id' in filters and filters['to_account_id'] != -1:
                query += " AND t.to_account_id = ?"
                params.append(filters['to_account_id'])
            if 'transfer_type' in filters and filters['transfer_type'] and filters['transfer_type'] != 'الكل':
                transfer_type_map = {'داخلي': 'Internal', 'خارجي': 'External'}
                db_transfer_type = transfer_type_map.get(filters['transfer_type'])
                if db_transfer_type:
                    query += " AND t.transfer_type = ?"
                    params.append(db_transfer_type)
            if 'status' in filters and filters['status'] and filters['status'] != 'الكل':
                status_map = {'معلق': 'Pending', 'معتمد': 'Approved', 'ملغي': 'Cancelled'}
                db_status = status_map.get(filters['status'])
                if db_status:
                    query += " AND t.status = ?"
                    params.append(db_status)
            if 'start_date' in filters and filters['start_date']:
                query += " AND t.transfer_date >= ?"
                params.append(filters['start_date'])
            if 'end_date' in filters and filters['end_date']:
                query += " AND t.transfer_date <= ?"
                params.append(filters['end_date'])

        query += " ORDER BY t.transfer_date DESC, t.id DESC"

        try:
            return self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get transfers: {str(e)}")
            return []


    def get_transfers_summary(self, filters=None):
        """
        Calculates a summary of transfers (total amounts, fees) based on filters.
        (This function was already partially present in your provided file, ensuring it's complete)
        """
        self._set_error(None)
        query = """
            SELECT
                SUM(CASE WHEN transfer_type = 'Internal' THEN amount ELSE 0 END) AS internal_transfers_total,
                SUM(CASE WHEN transfer_type = 'External' THEN amount ELSE 0 END) AS external_transfers_total,
                SUM(amount) AS total_transfers,
                SUM(transfer_fee) AS total_fees
            FROM Transfers
            WHERE 1=1
        """
        params = []

        if filters:
            if 'from_account_id' in filters and filters['from_account_id']:
                query += " AND from_account_id = ?"
                params.append(filters['from_account_id'])
            if 'to_account_id' in filters and filters['to_account_id']:
                query += " AND to_account_id = ?"
                params.append(filters['to_account_id'])
            if 'transfer_type' in filters and filters['transfer_type']:
                query += " AND transfer_type = ?"
                params.append(filters['transfer_type'])
            if 'status' in filters and filters['status']:
                query += " AND status = ?"
                params.append(filters['status'])
            if 'start_date' in filters and filters['start_date']:
                query += " AND transfer_date >= ?"
                params.append(filters['start_date'])
            if 'end_date' in filters and filters['end_date']:
                query += " AND transfer_date <= ?"
                params.append(filters['end_date'])
        
        result = self.db_manager.execute_query(query, tuple(params), fetch_one=True)
        
        if result:
            return {
                'internal_transfers_total': result['internal_transfers_total'] or 0,
                'external_transfers_total': result['external_transfers_total'] or 0,
                'total_transfers': result['total_transfers'] or 0,
                'total_fees': result['total_fees'] or 0
            }
        
        return {
            'internal_transfers_total': 0,
            'external_transfers_total': 0,
            'total_transfers': 0,
            'total_fees': 0
        }


    def get_bank_and_cash_accounts(self):
        """
        Retrieves all bank and cash accounts as a combined list, suitable for combo boxes.
        """
        self._set_error(None)
        query = """
            SELECT
                ba.id,
                ba.account_name,
                ba.current_balance,
                c.currency_code,
                at.name AS account_type_name,
                coa.account_code,
                ba.chart_of_account_id
            FROM BankAccounts ba
            JOIN Currencies c ON ba.currency_id = c.id
            JOIN ChartOfAccounts coa ON ba.chart_of_account_id = coa.id
            JOIN AccountTypes at ON coa.account_type_id = at.id
            WHERE at.name IN (?, ?)
            ORDER BY at.name, ba.account_name
        """
        try:
            return self.db_manager.execute_query(query, (COA_TYPE_NAME_BANK_OPERATIONAL, COA_TYPE_NAME_CASH_OPERATIONAL), fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get bank and cash accounts: {str(e)}")
            return []

    # ... (الدوال الموجودة مسبقًا: add_transfer, update_transfer, delete_transfer, get_transfer, get_transfers, get_transfers_summary) ...
    # --- Bank Account Transactions Methods ---
    # في ملف: modules/cash_bank/cash_bank_manager.py

    # استبدل هذه الدالة بالكامل في الكلاس CashBankManager

    def get_account_transactions(self, account_id, filters=None):
        """
        Retrieves detailed transactions for a specific bank/cash account.
        CORRECTED: Removed the 'is_posted = 1' filter to show all entries for this ledger view.
        """
        self._set_error(None)
        
        account_info = self.get_cash_bank_account(account_id)
        if not account_info:
            self._set_error(f"Account with ID {account_id} not found.")
            return []
        
        coa_id = account_info['chart_of_account_id']
        if not coa_id:
            self._set_error(f"The selected bank account {account_id} is not linked to the Chart of Accounts.")
            return []

        # --- <<< بداية التصحيح >>> ---
        # تم حذف شرط AND j.is_posted = 1 من الاستعلام لعرض كل الحركات
        query = """
            SELECT
                j.journal_date AS transaction_date,
                jel.description,
                j.description AS transaction_type_name,
                jel.debit_amount AS debit,
                jel.credit_amount AS credit,
                j.source_document_type AS reference_type,
                j.source_document_id AS reference_id,
                u.full_name AS user_full_name
            FROM JournalEntryLines jel
            JOIN Journals j ON jel.journal_id = j.id
            LEFT JOIN Users u ON j.created_by_user_id = u.id
            WHERE jel.account_id = ?
        """
        # --- <<< نهاية التصحيح >>> ---
        params = [coa_id]

        if filters:
            if filters.get('from_date'):
                query += " AND j.journal_date >= ?"
                params.append(filters['from_date'])
            if filters.get('to_date'):
                query += " AND j.journal_date <= ?"
                params.append(filters['to_date'])
            if filters.get('transaction_type'):
                query += " AND j.description LIKE ?"
                params.append(f"%{filters['transaction_type']}%")
            if filters.get('min_amount', 0) > 0:
                query += " AND (jel.debit_amount >= ? OR jel.credit_amount >= ?)"
                params.extend([filters['min_amount'], filters['min_amount']])
            if filters.get('max_amount', 999999999.99) < 999999999.99:
                query += " AND (jel.debit_amount <= ? OR jel.credit_amount <= ?)"
                params.extend([filters['max_amount'], filters['max_amount']])

        query += " ORDER BY j.journal_date ASC, j.id ASC"

        try:
            raw_transactions = self.db_manager.execute_query(query, tuple(params), fetch_all=True)
            
            start_date_for_balance = filters.get('from_date') if filters else None
            initial_balance = self.get_account_balance(account_id, as_of_date=start_date_for_balance, exclude_date=True)

            transactions_with_balance = []
            current_balance = initial_balance

            for row in raw_transactions:
                debit = row['debit'] or 0.0
                credit = row['credit'] or 0.0
                current_balance += (debit - credit)
                transaction = dict(row)
                transaction['balance'] = current_balance
                transactions_with_balance.append(transaction)
            
            return transactions_with_balance

        except Exception as e:
            self._set_error(f"Failed to get account transactions: {str(e)}")
            import traceback
            traceback.print_exc()
            return []
                
    def add_reconciliation(self, account_id, statement_date, statement_balance, user_id):
        self._set_error(None)
        try:
            # التحقق مما إذا كانت هناك تسوية مفتوحة بالفعل لهذا الحساب
            existing_reconciliation = self.db_manager.execute_query(
                "SELECT id FROM BankReconciliations WHERE account_id = ? AND status = 'Pending'",
                (account_id,), fetch_one=True
            )
            if existing_reconciliation:
                self._set_error("يوجد بالفعل تسوية بنكية معلقة لهذا الحساب.")
                return False, self.get_last_error()

            query = """
                INSERT INTO BankReconciliations (account_id, statement_date, statement_balance, created_by_user_id, status)
                VALUES (?, ?, ?, ?, 'Pending')
            """
            reconciliation_id = self.db_manager.execute_query(
                query, (account_id, statement_date, statement_balance, user_id), get_last_rowid=True
            )
            if reconciliation_id:
                return reconciliation_id, "تم إنشاء تسوية بنكية جديدة بنجاح."
            else:
                self._set_error("فشل في إنشاء تسوية بنكية جديدة.")
                return False, self.get_last_error()
        except sqlite3.Error as e:
            self._set_error(f"خطأ في قاعدة البيانات عند إضافة تسوية بنكية: {e}")
            return False, self.get_last_error()
        except Exception as e:
            self._set_error(f"خطأ غير متوقع عند إضافة تسوية بنكية: {e}")
            return False, self.get_last_error()

    def update_reconciliation(self, reconciliation_id, account_id, statement_date, statement_balance, user_id):
        self._set_error(None)
        try:
            # لا تسمح بالتعديل إذا كانت التسوية معتمدة
            status_check = self.db_manager.execute_query(
                "SELECT status FROM BankReconciliations WHERE id = ?",
                (reconciliation_id,), fetch_one=True
            )
            if status_check and status_check['status'] == 'Approved':
                self._set_error("لا يمكن تعديل تسوية بنكية معتمدة.")
                return False, self.get_last_error()

            query = """
                UPDATE BankReconciliations
                SET account_id = ?, statement_date = ?, statement_balance = ?, created_by_user_id = ?
                WHERE id = ? AND status = 'Pending'
            """
            rows_affected = self.db_manager.execute_query(
                query, (account_id, statement_date, statement_balance, user_id, reconciliation_id)
            )
            if rows_affected > 0:
                return True, "تم تحديث التسوية البنكية بنجاح."
            else:
                self._set_error("لم يتم العثور على التسوية البنكية أو أنها ليست في حالة 'Pending'.")
                return False, self.get_last_error()
        except sqlite3.Error as e:
            self._set_error(f"خطأ في قاعدة البيانات عند تحديث تسوية بنكية: {e}")
            return False, self.get_last_error()
        except Exception as e:
            self._set_error(f"خطأ غير متوقع عند تحديث تسوية بنكية: {e}")
            return False, self.get_last_error()
            
    def delete_reconciliation(self, reconciliation_id):
        self._set_error(None)
        try:
            # لا تسمح بالحذف إذا كانت التسوية معتمدة
            status_check = self.db_manager.execute_query(
                "SELECT status FROM BankReconciliations WHERE id = ?",
                (reconciliation_id,), fetch_one=True
            )
            if status_check and status_check['status'] == 'Approved':
                self._set_error("لا يمكن حذف تسوية بنكية معتمدة.")
                return False, self.get_last_error()

            # حذف بنود التسوية أولاً
            self.db_manager.execute_query("DELETE FROM BankReconciliationItems WHERE reconciliation_id = ?", (reconciliation_id,))
            
            query = "DELETE FROM BankReconciliations WHERE id = ? AND status = 'Pending'"
            rows_affected = self.db_manager.execute_query(query, (reconciliation_id,))
            if rows_affected > 0:
                return True, "تم حذف التسوية البنكية بنجاح."
            else:
                self._set_error("لم يتم العثور على التسوية البنكية أو أنها ليست في حالة 'Pending'.")
                return False, self.get_last_error()
        except sqlite3.Error as e:
            self._set_error(f"خطأ في قاعدة البيانات عند حذف تسوية بنكية: {e}")
            return False, self.get_last_error()
        except Exception as e:
            self._set_error(f"خطأ غير متوقع عند حذف تسوية بنكية: {e}")
            return False, self.get_last_error()
        

    def get_bank_reconciliation(self, reconciliation_id):
        self._set_error(None)
        query = """
            SELECT
                br.id, br.account_id, ba.account_name AS bank_account_name,
                br.statement_date, br.statement_ending_balance, br.created_at, br.created_by_user_id,
                u.full_name AS created_by_user_name, br.status, br.approved_by_user_id,
                ua.full_name AS approved_by_user_name, br.approved_at
            FROM BankReconciliations br
            JOIN BankAccounts ba ON br.account_id = ba.id
            JOIN Users u ON br.created_by_user_id = u.id
            LEFT JOIN Users ua ON br.approved_by_user_id = ua.id
            WHERE br.id = ?
        """
        try:
            return self.db_manager.execute_query(query, (reconciliation_id,), fetch_one=True)
        except Exception as e:
            self._set_error(f"فشل في جلب تفاصيل التسوية: {e}")
            return None

    def get_bank_reconciliations(self, filters=None):
        self._set_error(None)
        query = """
            SELECT
                br.id, br.account_id, ba.account_name AS bank_account_name,
                br.statement_date, br.statement_ending_balance, br.created_at, br.created_by_user_id,
                u.full_name AS created_by_user_name, br.status, br.approved_by_user_id,
                ua.full_name AS approved_by_user_name, br.approved_at
            FROM BankReconciliations br
            JOIN BankAccounts ba ON br.account_id = ba.id
            JOIN Users u ON br.created_by_user_id = u.id
            LEFT JOIN Users ua ON br.approved_by_user_id = ua.id
            WHERE 1=1
        """
        params = []

        if filters:
            if 'account_id' in filters and filters['account_id']:
                query += " AND br.account_id = ?"
                params.append(filters['account_id'])
            if 'status' in filters and filters['status']:
                query += " AND br.status = ?"
                params.append(filters['status'])
            if 'start_date' in filters and filters['start_date']:
                query += " AND br.statement_date >= ?"
                params.append(filters['start_date'])
            if 'end_date' in filters and filters['end_date']:
                query += " AND br.statement_date <= ?"
                params.append(filters['end_date'])

        query += " ORDER BY br.statement_date DESC, br.id DESC"
        try:
            return self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        except Exception as e:
            self._set_error(f"فشل في جلب التسويات البنكية: {e}")
            return []

    def get_reconciliation_details(self, reconciliation_id):
        """
        Retrieves complete details for a specific reconciliation, including its header and all its detail items.
        CORRECTED: Changed 'reconciliation_id' to 'bank_reconciliation_id' in the items query.
        """
        self._set_error(None)
        if not reconciliation_id:
            self._set_error("Reconciliation ID is required.")
            return None

        try:
            # Get the reconciliation header (This query was correct)
            header_query = """
                SELECT
                    br.id, br.bank_account_id, ba.account_name, coa.id as coa_id, br.statement_date,
                    br.statement_ending_balance, br.book_balance_as_of_statement_date,
                    br.adjusted_book_balance, br.reconciliation_date, br.status,
                    u.full_name AS reconciled_by_user_name, br.approval_date,
                    ua.full_name AS approved_by_user_name
                FROM BankReconciliations br
                JOIN BankAccounts ba ON br.bank_account_id = ba.id
                JOIN ChartOfAccounts coa ON ba.chart_of_account_id = coa.id
                JOIN Users u ON br.reconciled_by_user_id = u.id
                LEFT JOIN Users ua ON br.approved_by_user_id = ua.id
                WHERE br.id = ?
            """
            reconciliation_header = self.db_manager.execute_query(header_query, (reconciliation_id,), fetch_one=True)

            if not reconciliation_header:
                self._set_error(f"Reconciliation with ID {reconciliation_id} not found.")
                return None

            # Get the reconciliation detail items (This query is now corrected)
            items_query = """
                SELECT
                    id, transaction_type, transaction_date, description, amount, is_cleared,
                    journal_entry_line_id
                FROM BankReconciliationDetails
                WHERE bank_reconciliation_id = ?
                ORDER BY transaction_date
            """
            reconciliation_items = self.db_manager.execute_query(items_query, (reconciliation_id,), fetch_all=True)

            result = dict(reconciliation_header)
            result['items'] = [dict(item) for item in reconciliation_items] if reconciliation_items else []
            
            return result

        except Exception as e:
            self._set_error(f"Error retrieving reconciliation details: {e}")
            import traceback
            traceback.print_exc()
            return None
        
    def add_reconciliation_item(self, reconciliation_id, item_data):
        """
        Adds a new detail item to a pending reconciliation and updates the adjusted balance.
        CORRECTED: Changed 'reconciliation_id' to 'bank_reconciliation_id' in the INSERT statement.
        """
        self._set_error(None)
        
        try:
            self.db_manager.begin_transaction()

            rec_status = self.db_manager.execute_query("SELECT status FROM BankReconciliations WHERE id = ?", (reconciliation_id,), fetch_one=True, is_transaction_part=True)
            if not rec_status or rec_status['status'] != 'Pending':
                raise Exception("Items can only be added to a 'Pending' reconciliation.")

            query = """
                INSERT INTO BankReconciliationDetails (bank_reconciliation_id, transaction_type, transaction_date, description, amount, is_cleared)
                VALUES (?, ?, ?, ?, ?, 0)
            """
            params = (
                reconciliation_id,
                item_data['type'],
                item_data['date'],
                item_data['desc'],
                item_data['amount']
            )
            item_id = self.db_manager.execute_query(query, params,  is_transaction_part=True)

            self._update_reconciliation_adjusted_balance(reconciliation_id)
            
            self.db_manager.commit_transaction()
            return item_id, "Reconciliation item added successfully."

        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"Failed to add reconciliation item: {e}")
            return None, self.get_last_error()
    def remove_reconciliation_item(self, item_id):
        self._set_error(None)
        try:
            # التحقق من حالة التسوية عبر item_id
            reconciliation_status = self.db_manager.execute_query(
                """SELECT br.status FROM BankReconciliationItems bri
                   JOIN BankReconciliations br ON bri.reconciliation_id = br.id
                   WHERE bri.id = ?""",
                (item_id,), fetch_one=True
            )
            if reconciliation_status and reconciliation_status['status'] == 'Approved':
                self._set_error("لا يمكن حذف بنود من تسوية معتمدة.")
                return False, self.get_last_error()

            query = "DELETE FROM BankReconciliationItems WHERE id = ?"
            rows_affected = self.db_manager.execute_query(query, (item_id,))
            if rows_affected > 0:
                return True, "تم حذف بند التسوية بنجاح."
            else:
                self._set_error("لم يتم العثور على بند التسوية للحذف.")
                return False, self.get_last_error()
        except sqlite3.Error as e:
            self._set_error(f"خطأ في قاعدة البيانات عند حذف بند تسوية: {e}")
            return False, self.get_last_error()
        except Exception as e:
            self._set_error(f"خطأ غير متوقع عند حذف بند تسوية: {e}")
            return False, self.get_last_error()

    
    def get_current_open_cashier_shift(self, user_id):
        """
        يجلب الوردية المفتوحة حالياً للمستخدم المحدد.
        تم تحديث الاستعلام ليتوافق مع المخطط الصحيح.
        """
        self._set_error(None)
        query = """
            SELECT
                cs.id,
                cs.shift_date,
                cs.start_time,
                cs.cashier_id,
                cs.cash_account_id,
                cs.starting_amount,
                u.full_name as cashier_full_name,
                ca.account_name as cash_account_name
            FROM CashierShifts cs
            JOIN Users u ON cs.cashier_id = u.id
            JOIN ChartOfAccounts ca ON cs.cash_account_id = ca.id
            WHERE cs.status = 'Open' AND cs.cashier_id = ?
        """
        try:
            return self.db_manager.execute_query(query, (user_id,), fetch_one=True)
        except Exception as e:
            self._set_error(f"Failed to get current open shift: {str(e)}")
            return None
    def get_cashier_shift_balance(self, shift_id):
        """
        يحسب الرصيد المتوقع للوردية بناءً على المبلغ الافتتاحي وجميع الحركات المسجلة خلالها.
        يعتمد هذا على ربط الحركات في BankAccountTransactions بالوردية عبر shift_id.
        """
        self._set_error(None)
        try:
            shift_data = self.db_manager.execute_query("SELECT starting_amount FROM CashierShifts WHERE id = ?", (shift_id,), fetch_one=True)
            if not shift_data:
                self._set_error(f"Shift with ID {shift_id} not found.")
                return 0.0

            starting_amount = shift_data['starting_amount']
            
            # جمع كل الحركات المالية المرتبطة بالوردية.
            # هذا الاستعلام يفترض أن `BankAccountTransactions` يسجل كل الحركات بشكل صحيح.
            # transaction_type مثل 'Receipt', 'Payment', 'POS Sale'
            movements = self.db_manager.execute_query(
                "SELECT amount, transaction_type FROM BankAccountTransactions WHERE shift_id = ?",
                (shift_id,),
                fetch_all=True
            )
            
            total_movement = 0.0
            for move in movements:
                # نفترض أن أي شيء ليس "صرف" هو "قبض"
                if 'Payment' in move['transaction_type'] or 'Withdrawal' in move['transaction_type']:
                    total_movement -= move['amount'] # المبلغ يخرج من الصندوق
                else:
                    total_movement += move['amount'] # المبلغ يدخل إلى الصندوق
            
            expected_balance = starting_amount + total_movement
            return expected_balance

        except Exception as e:
            self._set_error(f"Error calculating shift balance: {e}")
            return 0.0

    def get_cashier_shift_transactions(self, shift_id):
        """
        يجلب قائمة بجميع الحركات المالية المرتبطة بوردية محددة.
        """
        self._set_error(None)
        # هذا الاستعلام يجلب الحركات من جدول حركات البنك/الصندوق المرتبطة بالوردية
        query = """
            SELECT 
                transaction_date,
                description,
                transaction_type as transaction_type_name,
                CASE WHEN transaction_type NOT LIKE '%Payment%' THEN amount ELSE 0 END as debit,
                CASE WHEN transaction_type LIKE '%Payment%' THEN amount ELSE 0 END as credit
            FROM BankAccountTransactions
            WHERE shift_id = ?
            ORDER BY created_at ASC
        """
        # ملاحظة: هذا الاستعلام مبسط. في نظام حقيقي، قد يكون لديك حقل 'is_credit'
        # أو حقول debit/credit منفصلة في BankAccountTransactions.
        try:
            return self.db_manager.execute_query(query, (shift_id,), fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get shift transactions: {str(e)}")
            return []
    

    
    def get_cashier_shift(self, shift_id):
        self._set_error(None)
        query = """
            SELECT
                cs.id, cs.cashier_user_id, u.full_name AS cashier_name,
                cs.cash_account_id, ba.account_name AS cash_account_name,
                cs.expected_amount, cs.actual_amount, cs.shift_date, cs.status,
                cs.notes, cs.closing_notes, cs.opened_at, cs.closed_at,
                cs.approved_by_user_id, ua.full_name AS approved_by_user_name, cs.approved_at
            FROM CashierShifts cs
            JOIN Users u ON cs.cashier_user_id = u.id
            JOIN BankAccounts ba ON cs.cash_account_id = ba.id -- assuming cash accounts are also in BankAccounts table
            LEFT JOIN Users ua ON cs.approved_by_user_id = ua.id
            WHERE cs.id = ?
        """
        try:
            return self.db_manager.execute_query(query, (shift_id,), fetch_one=True)
        except Exception as e:
            self._set_error(f"فشل في جلب تفاصيل الوردية: {e}")
            return None

    
    # في ملف: modules/cash_bank/cash_bank_manager.py
# داخل الكلاس CashBankManager

    def get_account_balance(self, account_id, as_of_date=None, exclude_date=False):
        """
        Calculates the current balance of a specific bank/cash account as of a given date.
        CORRECTED: This version calculates the balance *solely* from journal entries,
        which is the correct accounting practice and avoids double-counting the opening balance.
        """
        self._set_error(None)
        
        account_info = self.get_cash_bank_account(account_id)
        if not account_info:
            self._set_error(f"Account with ID {account_id} not found for balance calculation.")
            return 0.0
        
        coa_id = account_info['chart_of_account_id']
        
        # --- بداية التصحيح: تم حذف الاعتماد على الرصيد الافتتاحي من هنا ---
        # سيتم حساب الرصيد من الصفر بناءً على قيود اليومية فقط.
        
        query = """
            SELECT SUM(jel.debit_amount) AS total_debit, SUM(jel.credit_amount) AS total_credit 
            FROM JournalEntryLines jel 
            JOIN Journals j ON jel.journal_id = j.id 
            WHERE jel.account_id = ? AND j.is_posted = 1
        """
        params = [coa_id]

        if as_of_date:
            date_operator = "<" if exclude_date else "<="
            query += f" AND j.journal_date {date_operator} ?"
            params.append(as_of_date)

        try:
            result = self.db_manager.execute_query(query, tuple(params), fetch_one=True)
            
            total_debit = result['total_debit'] if result and result['total_debit'] is not None else 0.0
            total_credit = result['total_credit'] if result and result['total_credit'] is not None else 0.0

            # الحسابات النقدية والبنكية هي أصول، طبيعتها مدينة
            # الرصيد = إجمالي المدين - إجمالي الدائن
            current_balance = total_debit - total_credit
            return current_balance

        except Exception as e:
            self._set_error(f"Failed to calculate account balance for COA ID {coa_id}: {str(e)}")
            return 0.0
            
    # Helper to get the most recent balance from BankAccounts table (its 'current_balance' field)
    # This might be used for quick display but get_account_balance above is more accurate
    # as it recalculates from Journal Entries.
    def get_bank_account_current_db_balance(self, account_id):
        """
        Retrieves the 'current_balance' field directly from the BankAccounts table for a given account.
        This field should ideally be updated via financial transactions.
        """
        self._set_error(None)
        query = "SELECT current_balance FROM BankAccounts WHERE id = ?"
        try:
            result = self.db_manager.execute_query(query, (account_id,), fetch_one=True)
            if result:
                return result['current_balance'] if result['current_balance'] is not None else 0.0
            self._set_error(f"Account with ID {account_id} not found.")
            return 0.0
        except Exception as e:
            self._set_error(f"Failed to get current DB balance for account {account_id}: {str(e)}")
            return 0.0
        

    # --- Bank Reconciliation Methods ---
    def create_bank_reconciliation(self, account_id, statement_date, statement_balance, reconciliation_date, notes, user_id):
        """
        Creates a new bank reconciliation record.
        It now calculates and stores the book balance at the time of creation.
        """
        self._set_error(None)
        
        if not all([account_id, statement_date, reconciliation_date]) or statement_balance is None:
            self._set_error("Account, statement date, reconciliation date, and statement balance are required.")
            return None, self.get_last_error()

        # Check for existing open reconciliation for this account
        existing_open = self.db_manager.execute_query(
            "SELECT id FROM BankReconciliations WHERE bank_account_id = ? AND status = 'Pending'",
            (account_id,), fetch_one=True
        )
        if existing_open:
            self._set_error("There is already a pending reconciliation for this account. Please complete or delete it first.")
            return None, self.get_last_error()
        
        try:
            # Calculate the book balance as of the statement date
            book_balance = self.get_account_balance(account_id, as_of_date=statement_date)

            query = """
                INSERT INTO BankReconciliations (
                    bank_account_id, statement_date, statement_ending_balance, 
                    book_balance_as_of_statement_date, adjusted_book_balance,
                    reconciliation_date, notes, status, reconciled_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
            """
            params = (
                account_id, statement_date, statement_balance,
                book_balance, book_balance, # Initially, adjusted balance is the same as book balance
                reconciliation_date, notes, user_id
            )
            
            reconciliation_id = self.db_manager.execute_query(query, params)
            if reconciliation_id:
                return reconciliation_id, "Bank reconciliation created successfully."
            else:
                self._set_error("Failed to create new bank reconciliation.")
                return None, self.get_last_error()

        except Exception as e:
            self._set_error(f"An unexpected error occurred during reconciliation creation: {e}")
            import traceback
            traceback.print_exc()
            return None, self.get_last_error()
    
    def get_bank_reconciliations(self, filters=None):
        """
        Retrieves a list of bank reconciliations, now including balance details.
        """
        self._set_error(None)
        query = """
            SELECT
                br.id,
                br.bank_account_id,
                ba.account_name,
                br.statement_date,
                br.statement_ending_balance,
                br.book_balance_as_of_statement_date,
                br.adjusted_book_balance,
                br.status,
                br.reconciliation_date,
                u.full_name AS reconciled_by_user_name,
                br.approval_date,
                ua.full_name AS approved_by_user_name
            FROM BankReconciliations br
            JOIN BankAccounts ba ON br.bank_account_id = ba.id
            JOIN Users u ON br.reconciled_by_user_id = u.id
            LEFT JOIN Users ua ON br.approved_by_user_id = ua.id
            WHERE 1=1
        """
        params = []
        if filters:
            if 'account_id' in filters and filters['account_id']:
                query += " AND br.bank_account_id = ?"
                params.append(filters['account_id'])
            if 'status' in filters and filters['status']:
                query += " AND br.status = ?"
                params.append(filters['status'])
        
        query += " ORDER BY br.statement_date DESC, br.id DESC"
        
        try:
            return self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to retrieve bank reconciliations: {str(e)}")
            return []

   

    
    def update_reconciliation_item(self, item_id, item_data):
        """
        Updates an existing detail item in a pending reconciliation and updates the adjusted balance.
        CORRECTED: Changed 'reconciliation_id' to 'bank_reconciliation_id' in the SELECT statement.
        """
        self._set_error(None)
        
        try:
            self.db_manager.begin_transaction()

            reconciliation_id = self.db_manager.execute_query("SELECT bank_reconciliation_id FROM BankReconciliationDetails WHERE id = ?", (item_id,), fetch_one=True, is_transaction_part=True)['bank_reconciliation_id']
            rec_status = self.db_manager.execute_query("SELECT status FROM BankReconciliations WHERE id = ?", (reconciliation_id,), fetch_one=True, is_transaction_part=True)
            if not rec_status or rec_status['status'] != 'Pending':
                raise Exception("Items can only be updated in a 'Pending' reconciliation.")

            query = """
                UPDATE BankReconciliationDetails 
                SET transaction_type = ?, transaction_date = ?, description = ?, amount = ?
                WHERE id = ?
            """
            params = (item_data['type'], item_data['date'], item_data['desc'], item_data['amount'], item_id)
            self.db_manager.execute_query(query, params, is_transaction_part=True)

            self._update_reconciliation_adjusted_balance(reconciliation_id)

            self.db_manager.commit_transaction()
            return True, "Reconciliation item updated successfully."

        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"Failed to update reconciliation item: {e}")
            return False, self.get_last_error()

    def delete_reconciliation_item(self, item_id):
        """
        Deletes a detail item from a pending reconciliation and updates the adjusted balance.
        CORRECTED: Changed 'reconciliation_id' to 'bank_reconciliation_id' in the SELECT statement.
        """
        self._set_error(None)
        
        try:
            self.db_manager.begin_transaction()
            
            item = self.db_manager.execute_query("SELECT bank_reconciliation_id FROM BankReconciliationDetails WHERE id = ?", (item_id,), fetch_one=True, is_transaction_part=True)
            if not item:
                raise Exception(f"Item with ID {item_id} not found.")
            reconciliation_id = item['bank_reconciliation_id']
            
            rec_status = self.db_manager.execute_query("SELECT status FROM BankReconciliations WHERE id = ?", (reconciliation_id,), fetch_one=True, is_transaction_part=True)
            if not rec_status or rec_status['status'] != 'Pending':
                raise Exception("Items can only be deleted from a 'Pending' reconciliation.")

            self.db_manager.execute_query("DELETE FROM BankReconciliationDetails WHERE id = ?", (item_id,), is_transaction_part=True)
            
            self._update_reconciliation_adjusted_balance(reconciliation_id)
            
            self.db_manager.commit_transaction()
            return True, "Reconciliation item deleted successfully."

        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"Failed to delete reconciliation item: {e}")
            return False, self.get_last_error()
    
    def _update_reconciliation_adjusted_balance(self, reconciliation_id):
        """
        Internal helper to recalculate and update the adjusted book balance.
        CORRECTED: Changed 'reconciliation_id' to 'bank_reconciliation_id' in the items query.
        """
        item_impact = {
            'Deposit in Transit': 1,
            'Interest Earned': 1,
            'Bank Credit Memo': 1,
            'Outstanding Check': -1,
            'Bank Fee': -1,
            'Bank Debit Memo': -1,
            'Error Correction': 0
        }

        rec = self.db_manager.execute_query("SELECT book_balance_as_of_statement_date FROM BankReconciliations WHERE id = ?", (reconciliation_id,), fetch_one=True, is_transaction_part=True)
        if not rec: return

        items = self.db_manager.execute_query("SELECT transaction_type, amount FROM BankReconciliationDetails WHERE bank_reconciliation_id = ?", (reconciliation_id,), fetch_all=True, is_transaction_part=True)
        
        current_adjusted_balance = rec['book_balance_as_of_statement_date'] or 0.0
        for item in items:
            multiplier = item_impact.get(item['transaction_type'], 0)
            current_adjusted_balance += (item['amount'] * multiplier)
        
        self.db_manager.execute_query(
            "UPDATE BankReconciliations SET adjusted_book_balance = ? WHERE id = ?",
            (current_adjusted_balance, reconciliation_id),
            is_transaction_part=True
        )

    
    def approve_bank_reconciliation(self, reconciliation_id, user_id):
        """
        Approves a bank reconciliation, validates it's balanced, and creates
        journal entries for adjusting items (like fees and interest).
        CORRECTED: Handles potential None values for balances to prevent TypeError.
        """
        self._set_error(None)
        
        try:
            self.db_manager.begin_transaction()
            
            # 1. Get all reconciliation data
            details = self.get_reconciliation_details(reconciliation_id)
            if not details:
                raise Exception(f"Reconciliation with ID {reconciliation_id} not found.")
            if details['status'] == 'Approved':
                raise Exception("This reconciliation is already approved.")

            # --- <<< بداية التصحيح >>> ---
            # 2. Validate that the reconciliation is balanced (Safely)
            # تحويل القيم إلى 0.0 إذا كانت None قبل إجراء العملية الحسابية
            statement_balance = details['statement_ending_balance'] or 0.0
            adjusted_balance = details['adjusted_book_balance'] or 0.0
            difference = statement_balance - adjusted_balance
            # --- <<< نهاية التصحيح >>> ---

            if abs(difference) > 0.01: # Allow for small float inaccuracies
               raise Exception(f"Reconciliation is not balanced. Difference is {difference:.2f}. Cannot approve.")

            # 3. Prepare to create a single Journal Entry for all adjustments
            journal_lines = []
            bank_coa_id = details['coa_id']
            statement_date = details['statement_date']
            
            items_to_journalize = {
                'Bank Fee': 'bank_charges_expense',
                'Interest Earned': 'interest_income',
            }

            for item in details.get('items', []):
                item_type = item['transaction_type']
                if item_type in items_to_journalize:
                    purpose = items_to_journalize[item_type]
                    offset_account_id = self.accounting_data.get_account_id_by_purpose(purpose)
                    if not offset_account_id:
                        raise Exception(f"'{purpose}' account is not configured in the system.")
                    
                    amount = item['amount']
                    desc = item['description']
                    
                    if item_type == 'Bank Fee':
                        journal_lines.append({'account_id': offset_account_id, 'debit': amount, 'credit': 0, 'line_description': desc})
                        journal_lines.append({'account_id': bank_coa_id, 'debit': 0, 'credit': amount, 'line_description': desc})
                    elif item_type == 'Interest Earned':
                        journal_lines.append({'account_id': bank_coa_id, 'debit': amount, 'credit': 0, 'line_description': desc})
                        journal_lines.append({'account_id': offset_account_id, 'debit': 0, 'credit': amount, 'line_description': desc})

            # 4. Create the Journal Entry if there are lines to add
            journal_id_for_link = None
            if journal_lines:
                success_je, result_je = self.journal_manager.add_journal_entry(
                    journal_date=statement_date,
                    description=f"Bank Reconciliation Adjustments for {details['account_name']} on {statement_date}",
                    journal_items=journal_lines,
                    created_by_user_id=user_id,
                    source_document_type='BankReconciliation',
                    source_document_id=reconciliation_id
                )
                if not success_je:
                    raise Exception(f"Failed to create adjustment journal entry: {result_je}")
                journal_id_for_link = result_je

            # 5. Update the reconciliation status to 'Approved'
            update_query = """
                UPDATE BankReconciliations
                SET status = 'Approved', 
                    approval_date = ?, 
                    approved_by_user_id = ?,
                    journal_entry_id = ?
                WHERE id = ?
            """
            approval_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.db_manager.execute_query(
                update_query,
                (approval_timestamp, user_id, journal_id_for_link, reconciliation_id),
                is_transaction_part=True
            )
            
            self.db_manager.commit_transaction()
            return True, "Reconciliation approved successfully and adjustments journalized."

        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"Failed to approve reconciliation: {e}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()
        


    def sync_cleared_items(self, reconciliation_id, cleared_journal_line_ids: list, user_id):
        """
        يقوم بمزامنة الحركات التي تم تحديدها كـ "مسواة" في الواجهة.
        CORRECTED: Used 'bank_reconciliation_id' in all queries.
        """
        self._set_error(None)
        try:
            self.db_manager.begin_transaction()

            rec = self.db_manager.execute_query(
                "SELECT ba.chart_of_account_id as coa_id, br.statement_date FROM BankReconciliations br JOIN BankAccounts ba ON br.bank_account_id = ba.id WHERE br.id = ?",
                (reconciliation_id,), fetch_one=True, is_transaction_part=True
            )
            if not rec:
                raise Exception("Reconciliation not found.")

            # --- <<< بداية التصحيح الأول: تعديل استعلام الحذف >>> ---
            # 1. احذف جميع بنود التسوية الحالية التي هي من نوع "حركة دفتر أستاذ"
            self.db_manager.execute_query(
                "DELETE FROM BankReconciliationDetails WHERE bank_reconciliation_id = ? AND journal_entry_line_id IS NOT NULL",
                (reconciliation_id,), is_transaction_part=True
            )
            # --- <<< نهاية التصحيح الأول >>> ---

            # 2. أضف البنود الجديدة التي تم تحديدها في الواجهة
            if cleared_journal_line_ids:
                placeholders = ','.join('?' for _ in cleared_journal_line_ids)
                lines_to_add = self.db_manager.execute_query(
                    f"SELECT id, description, debit_amount, credit_amount, journal_id FROM JournalEntryLines WHERE id IN ({placeholders})",
                    cleared_journal_line_ids, fetch_all=True, is_transaction_part=True
                )
                
                # --- <<< بداية التصحيح الثاني: تعديل استعلام الإضافة >>> ---
                insert_query = """
                    INSERT INTO BankReconciliationDetails 
                    (bank_reconciliation_id, transaction_type, transaction_date, description, amount, is_cleared, journal_entry_line_id)
                    VALUES (?, ?, ?, ?, ?, 1, ?)
                """
                # --- <<< نهاية التصحيح الثاني >>> ---
                
                for line in lines_to_add:
                    journal_date = self.db_manager.execute_query("SELECT journal_date FROM Journals WHERE id = ?", (line['journal_id'],), fetch_one=True, is_transaction_part=True)['journal_date']
                    
                    amount = line['debit_amount'] if line['debit_amount'] > 0 else line['credit_amount']
                    item_type = 'Outstanding Check' if line['credit_amount'] > 0 else 'Deposit in Transit'

                    params = (reconciliation_id, item_type, journal_date, line['description'], amount, line['id'])
                    self.db_manager.execute_query(insert_query, params, is_transaction_part=True)

            # 3. أعد حساب الرصيد الدفتري المعدل
            self._update_reconciliation_adjusted_balance(reconciliation_id)
            
            self.db_manager.commit_transaction()
            return True, "Cleared items synchronized successfully."
        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"Failed to sync cleared items: {e}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()
        
    
    # استبدل هذه الدالة بالكامل في cash_bank_manager.py

    def get_unreconciled_transactions(self, bank_account_id, statement_date):
        """
        Retrieves transactions from JournalEntryLines for the given bank account's COA
        that are on or before the statement_date and have not been cleared in any
        previous *approved* reconciliation.
        CORRECTED: Replaced .get() with bracket notation to fix AttributeError.
        """
        self._set_error(None)
        account_info = self.get_cash_bank_account(bank_account_id)
        
        # --- <<< بداية التصحيح >>> ---
        # التحقق من وجود العنصر والوصول للبيانات باستخدام الأقواس المربعة
        if not account_info or not account_info['chart_of_account_id']:
            self._set_error("Bank account is not linked to a Chart of Accounts account.")
            return []
        
        coa_id = account_info['chart_of_account_id']
        # --- <<< نهاية التصحيح >>> ---
        
        query = """
            SELECT
                jel.id as journal_entry_line_id,
                j.journal_date,
                jel.description,
                jel.debit_amount,
                jel.credit_amount
            FROM JournalEntryLines jel
            JOIN Journals j ON jel.journal_id = j.id
            WHERE
                jel.account_id = ?
                AND j.is_posted = 1
                AND j.journal_date <= ?
                AND NOT EXISTS (
                    SELECT 1
                    FROM BankReconciliationDetails brd
                    JOIN BankReconciliations br ON brd.reconciliation_id = br.id
                    WHERE brd.journal_entry_line_id = jel.id
                    AND br.status = 'Approved'
                )
            ORDER BY j.journal_date ASC;
        """
        try:
            # ملاحظة: الاستعلام أعلاه في NOT EXISTS به خطأ اسم عمود أيضاً
            # سيتم تصحيحه في النسخة النهائية الكاملة من الدالة
            # الإصلاح الصحيح هو تغيير brd.reconciliation_id إلى brd.bank_reconciliation_id
            
            # الاستعلام النهائي الصحيح:
            query_fixed = """
                SELECT
                    jel.id as journal_entry_line_id,
                    j.journal_date,
                    jel.description,
                    jel.debit_amount,
                    jel.credit_amount
                FROM JournalEntryLines jel
                JOIN Journals j ON jel.journal_id = j.id
                WHERE
                    jel.account_id = ?
                    AND j.is_posted = 1
                    AND j.journal_date <= ?
                    AND NOT EXISTS (
                        SELECT 1
                        FROM BankReconciliationDetails brd
                        JOIN BankReconciliations br ON brd.reconciliation_id = br.id
                        WHERE brd.journal_entry_line_id = jel.id
                        AND br.status = 'Approved'
                    )
                ORDER BY j.journal_date ASC;
            """
            # لقد وجدت خطأ آخر في الاستعلام الداخلي في هذه الدالة، سأقوم بتصحيحه أيضاً
            final_query = """
                SELECT
                    jel.id as journal_entry_line_id,
                    j.journal_date,
                    jel.description,
                    jel.debit_amount,
                    jel.credit_amount
                FROM JournalEntryLines jel
                JOIN Journals j ON jel.journal_id = j.id
                WHERE
                    jel.account_id = ?
                    AND j.is_posted = 1
                    AND j.journal_date <= ?
                    AND jel.id NOT IN (
                        SELECT brd.journal_entry_line_id
                        FROM BankReconciliationDetails brd
                        JOIN BankReconciliations br ON brd.bank_reconciliation_id = br.id
                        WHERE br.status = 'Approved' AND brd.journal_entry_line_id IS NOT NULL
                    )
                ORDER BY j.journal_date ASC;
            """

            return self.db_manager.execute_query(final_query, (coa_id, statement_date), fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get unreconciled transactions: {e}")
            return []


    # --- Cashier Shift Management Methods ---
    def create_cashier_shift(self, cashier_id, cash_account_id, initial_cash, start_datetime):
        """
        ينشئ وردية كاشير جديدة.
        تم تحديث الاستعلام ليتوافق مع المخطط الصحيح.
        """
        self._set_error(None)
        if not all([cashier_id, cash_account_id, start_datetime]) or initial_cash is None:
            self._set_error("Cashier, cash account, start datetime, and initial cash are required.")
            return False, self.get_last_error()

        # التحقق من وجود وردية مفتوحة بالفعل لهذا الكاشير
        if self.get_current_open_cashier_shift(cashier_id):
            self._set_error("This user already has an open shift.")
            return False, self.get_last_error()
        
        # فصل التاريخ والوقت من الكائن المرسل
        shift_date = start_datetime.strftime("%Y-%m-%d")
        start_time = start_datetime.strftime("%H:%M:%S")

        try:
            query = """
                INSERT INTO CashierShifts (cashier_id, cash_account_id, shift_date, start_time, starting_amount, status)
                VALUES (?, ?, ?, ?, ?, 'Open')
            """
            params = (cashier_id, cash_account_id, shift_date, start_time, initial_cash)
            shift_id = self.db_manager.execute_query(query, params)
            if shift_id:
                return True, "Cashier shift opened successfully."
            else:
                self._set_error("Failed to open cashier shift.")
                return False, self.get_last_error()
        except Exception as e:
            self._set_error(f"An unexpected error occurred while opening shift: {e}")
            return False, self.get_last_error()



    def close_cashier_shift(self, shift_id, actual_cash, difference, closing_notes, end_datetime):
        """
        يغلق وردية كاشير، ويقوم بحساب وتخزين الرصيد المتوقع والفرق.
        """
        self._set_error(None)
        try:
            self.db_manager.begin_transaction()

            shift = self.db_manager.execute_query("SELECT * FROM CashierShifts WHERE id = ? AND status = 'Open'", (shift_id,), fetch_one=True, is_transaction_part=True)
            if not shift:
                raise Exception("Shift not found or is not open.")

            expected_balance = self.get_cashier_shift_balance(shift_id)
            calculated_difference = actual_cash - expected_balance
            
            end_time = end_datetime.strftime("%H:%M:%S")
            closing_timestamp = end_datetime.strftime("%Y-%m-%d %H:%M:%S")
            closing_user_id = SessionManager.get_current_user_id()

            update_query = """
                UPDATE CashierShifts SET
                    end_time = ?,
                    expected_ending_amount = ?,
                    actual_ending_amount = ?,
                    discrepancy = ?,
                    notes = ?,
                    status = 'Closed',
                    closing_user_id = ?,
                    closing_timestamp = ?
                WHERE id = ?
            """
            params = (
                end_time, expected_balance, actual_cash, calculated_difference,
                closing_notes, closing_user_id, closing_timestamp, shift_id
            )
            self.db_manager.execute_query(update_query, params, is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            return True, "Shift closed successfully."

        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"Failed to close shift: {e}")
            return False, self.get_last_error()


    # استبدل هذه الدالة بالكامل في cash_bank_manager.py

    def get_cashier_shifts(self, filters=None):
        """
        يجلب قائمة بورديات الكاشير بناء على الفلاتر.
        CORRECTED: Added the 'discrepancy' column to the SELECT statement.
        """
        self._set_error(None)
        query = """
            SELECT
                cs.id,
                u.full_name as cashier_full_name,
                ca.account_name as cash_account_name,
                cs.shift_date || ' ' || cs.start_time as start_datetime,
                CASE WHEN cs.end_time IS NOT NULL THEN cs.shift_date || ' ' || cs.end_time ELSE '' END as end_datetime,
                cs.expected_ending_amount as expected_cash,
                cs.actual_ending_amount as actual_cash,
                cs.status,
                cs.discrepancy, -- <<< بداية التصحيح: تمت إضافة هذا السطر
                CASE WHEN cs.status = 'Approved' THEN 1 ELSE 0 END as is_approved,
                CASE WHEN cs.status IN ('Closed', 'Approved') THEN 1 ELSE 0 END as is_closed
            FROM CashierShifts cs
            JOIN Users u ON cs.cashier_id = u.id
            JOIN ChartOfAccounts ca ON cs.cash_account_id = ca.id
            WHERE 1=1
        """
        params = []
        # Add filters if needed
        # if filters: ...

        query += " ORDER BY cs.shift_date DESC, cs.start_time DESC"
        try:
            return self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to retrieve cashier shifts: {str(e)}")
            return []


    def get_shift_details(self, shift_id):
        """
        Retrieves details of a specific cashier shift.
        Args:
            shift_id (int): The ID of the shift.
        Returns:
            dict: Shift details, or None if not found.
        """
        self._set_error(None)
        query = """
            SELECT
                cs.id,
                cs.cash_account_id,
                ba.account_name AS cash_account_name,
                cs.started_by_user_id,
                u_started.username AS started_by_username,
                cs.start_date_time,
                cs.initial_cash_amount,
                cs.closed_by_user_id,
                u_closed.username AS closed_by_username,
                cs.end_date_time,
                cs.actual_amount,
                cs.book_amount,
                cs.discrepancy_amount,
                cs.discrepancy_reason,
                cs.status,
                cs.approved_at,
                u_approved.username AS approved_by_username,
                cs.journal_entry_id -- Added to link to JE if created
            FROM CashierShifts cs
            JOIN BankAccounts ba ON cs.cash_account_id = ba.id
            LEFT JOIN Users u_started ON cs.started_by_user_id = u_started.id
            LEFT JOIN Users u_closed ON cs.closed_by_user_id = u_closed.id
            LEFT JOIN Users u_approved ON cs.approved_by_user_id = u_approved.id
            WHERE cs.id = ?
        """
        try:
            result = self.db_manager.execute_query(query, (shift_id,), fetch_one=True)
            return dict(result) if result else None
        except Exception as e:
            self._set_error(f"فشل في جلب تفاصيل الوردية: {str(e)}")
            return None

    def approve_cashier_shift(self, shift_id, approved_by_user_id):
        """
        يعتمد وردية مغلقة، وينشئ قيد يومية تلقائي لتسوية أي عجز أو زيادة.
        هذه هي النسخة الكاملة التي تنشئ القيود المحاسبية.
        """
        self._set_error(None)
        
        try:
            self.db_manager.begin_transaction()

            # الخطوة 1: جلب بيانات الوردية والتأكد من أنها مغلقة
            shift = self.db_manager.execute_query(
                "SELECT * FROM CashierShifts WHERE id = ? AND status = 'Closed'",
                (shift_id,),
                fetch_one=True,
                is_transaction_part=True
            )
            if not shift:
                raise Exception("لم يتم العثور على الوردية أو أنها ليست في حالة 'مغلقة'.")

            discrepancy = shift['discrepancy']
            journal_id_for_link = shift['journal_entry_id'] # قد يكون هناك قيد سابق

            # الخطوة 2: إنشاء قيد يومية فقط إذا كان هناك فرق حقيقي
            if abs(discrepancy) > 0.01 and not journal_id_for_link:
                # الخطوة 2أ: جلب معرفات الحسابات اللازمة
                cash_account_coa_id = shift['cash_account_id']
                over_short_coa_id = self.accounting_data.get_account_id_by_purpose('cash_over_short')
                if not over_short_coa_id:
                    raise Exception("حساب تسوية العجز والزيادة غير مهيأ في النظام.")
                
                # الخطوة 2ب: تجهيز أسطر القيد
                journal_lines = []
                if discrepancy > 0: # زيادة في الصندوق (إيراد)
                    desc = f"تسوية زيادة نقدية للوردية رقم {shift_id}"
                    # مدين: حساب الصندوق، دائن: حساب الزيادة
                    journal_lines.append({'account_id': cash_account_coa_id, 'debit': discrepancy, 'credit': 0, 'line_description': desc})
                    journal_lines.append({'account_id': over_short_coa_id, 'debit': 0, 'credit': discrepancy, 'line_description': desc})
                else: # عجز في الصندوق (مصروف)
                    desc = f"تسوية عجز نقدي للوردية رقم {shift_id}"
                    shortage_amount = abs(discrepancy)
                    # مدين: حساب العجز، دائن: حساب الصندوق
                    journal_lines.append({'account_id': over_short_coa_id, 'debit': shortage_amount, 'credit': 0, 'line_description': desc})
                    journal_lines.append({'account_id': cash_account_coa_id, 'debit': 0, 'credit': shortage_amount, 'line_description': desc})

                # الخطوة 2ج: إنشاء القيد
                success_je, result_je = self.journal_manager.add_journal_entry(
                    journal_date=shift['shift_date'],
                    description=f"تسوية فروقات الوردية رقم {shift_id}",
                    journal_items=journal_lines,
                    created_by_user_id=approved_by_user_id,
                    source_document_type='CashierShift',
                    source_document_id=shift_id
                )
                if not success_je:
                    raise Exception(f"فشل في إنشاء قيد تسوية الفروقات: {result_je}")
                
                journal_id_for_link = result_je # حفظ معرف القيد الجديد لربطه بالوردية

                post_success, post_message = self.journal_manager.post_journal_entry(journal_id_for_link, approved_by_user_id)
                if not post_success:
                    raise Exception(f"تم إنشاء القيد ولكن فشل ترحيله: {post_message}")
                # --- نهاية الإضافة ---

            # الخطوة 3: تحديث حالة الوردية إلى "معتمدة"
            approval_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            update_query = """
                UPDATE CashierShifts SET
                    status = 'Approved',
                    approved_by_user_id = ?,
                    approval_timestamp = ?,
                    journal_entry_id = ?
                WHERE id = ?
            """
            self.db_manager.execute_query(
                update_query,
                (approved_by_user_id, approval_timestamp, journal_id_for_link, shift_id),
                is_transaction_part=True
            )
            
            self.db_manager.commit_transaction()
            return True, "تم اعتماد الوردية بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"فشل في اعتماد الوردية: {e}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()
            
    def get_user_cashier_shifts(self, user_id, status='Open'):
        """
        Retrieves cashier shifts for a specific user and status.
        Mainly used to check for open shifts.
        """
        self._set_error(None)
        query = """
            SELECT id, cash_account_id, start_date_time, initial_cash_amount
            FROM CashierShifts
            WHERE started_by_user_id = ? AND status = ?
            ORDER BY start_date_time DESC
        """
        try:
            return self.db_manager.execute_query(query, (user_id, status), fetch_all=True)
        except Exception as e:
            self._set_error(f"فشل في جلب ورديات المستخدم: {str(e)}")
            return []
        
    # --- Account Balances Methods ---
    def get_total_cash_balance(self, as_of_date=None):
        """
        Calculates the total balance of all cash accounts.
        """
        self._set_error(None)
        cash_accounts = self.get_cash_accounts()
        total_balance = 0.0
        for account in cash_accounts:
            total_balance += self.get_account_balance(account['id'], as_of_date)
        return total_balance
    
   
    def get_total_bank_balance(self, as_of_date=None):
        """
        Calculates the total balance of all bank accounts.
        """
        self._set_error(None)
        bank_accounts = self.get_bank_accounts()
        total_balance = 0.0
        for account in bank_accounts:
            total_balance += self.get_account_balance(account['id'], as_of_date)
        return total_balance

    def get_cash_account_balances(self, as_of_date=None):
        """
        Retrieves current balances for each individual cash account.
        """
        self._set_error(None)
        cash_accounts = self.get_cash_accounts()
        balances = []
        for account in cash_accounts:
            balance = self.get_account_balance(account['id'], as_of_date)
            balances.append({
                'account_id': account['id'],
                'account_name': account['account_name'],
                'balance': balance,
                'currency_code': account['currency_code']
            })
        return balances

    def get_bank_account_balances(self, as_of_date=None):
        """
        Retrieves current balances for each individual bank account.
        """
        self._set_error(None)
        bank_accounts = self.get_bank_accounts()
        balances = []
        for account in bank_accounts:
            balance = self.get_account_balance(account['id'], as_of_date)
            balances.append({
                'account_id': account['id'],
                'account_name': account['account_name'],
                'balance': balance,
                'currency_code': account['currency_code']
            })
        return balances
    


    def get_default_currency_symbol(self):
        """
        Retrieves the symbol of the default currency.
        Returns a default symbol '$' if no default currency is found.
        """
        self._set_error(None)
        query = "SELECT symbol FROM Currencies WHERE is_base_currency = 1 LIMIT 1"
        try:
            result = self.db_manager.execute_query(query, fetch_one=True)
            if result and result['symbol']:
                return result['symbol']
            self._set_error("No default currency found. Returning '$'.")
            return "$" # Default fallback symbol
        except Exception as e:
            self._set_error(f"Failed to get default currency symbol: {str(e)}")
            return "$" # Default fallback symbol on error

    def get_currency_symbol_by_id(self, currency_id):
        """
        Retrieves the symbol of a currency by its ID.
        Returns None if not found.
        """
        self._set_error(None)
        query = "SELECT symbol FROM Currencies WHERE id = ?"
        try:
            result = self.db_manager.execute_query(query, (currency_id,), fetch_one=True)
            if result and result['symbol']:
                return result['symbol']
            self._set_error(f"Currency with ID '{currency_id}' not found.")
            return None
        except Exception as e:
            self._set_error(f"Failed to get currency symbol by ID: {str(e)}")
            return None
        
    def get_currency_name_by_id(self, currency_id):
        """
        Retrieves the name of a currency by its ID.
        Returns None if not found.
        """
        self._set_error(None)
        query = "SELECT name FROM Currencies WHERE id = ?"
        try:
            result = self.db_manager.execute_query(query, (currency_id,), fetch_one=True)
            if result and result['name']:
                return result['name']
            self._set_error(f"Currency with ID '{currency_id}' not found.")
            return None
        except Exception as e:
            self._set_error(f"Failed to get currency name by ID: {str(e)}")
            return None
        
    

    def add_cash_bank_account(self, account_data, user_id=None): # مستخدمة من BankAccountDialog
        self._set_error(None)
        account_name = account_data.get('account_name')
        currency_id = account_data.get('currency_id')
        account_type_id = account_data.get('account_type_id') # هذا ID من AccountTypes
        account_code_from_input = account_data.get('account_code') # هذا هو رمز حساب COA
        parent_account_id_from_input = account_data.get('parent_account_id')
        initial_balance = account_data.get('initial_balance', 0.0)
        is_bank_account_flag = account_data.get('is_bank_account_flag', False)


        if not account_name or not currency_id or not account_type_id or not account_code_from_input :
            self._set_error("Account name, currency, account type, and account code are required.")
            return False, self.get_last_error()

        try:
            self.db_manager.begin_transaction() # *** تعديل ***

            success_coa, result_coa = self.gl_manager.add_account(
                account_code=account_code_from_input,
                account_name=account_name,
                account_type_id=account_type_id,
                parent_account_id=parent_account_id_from_input,
                currency_id=currency_id,
                description=account_data.get('description', f"Operational account for {account_name}"),
                is_active=account_data.get('is_active', 1)
            )
            if not success_coa:
                raise Exception(f"Failed to add COA account: {result_coa}")
            chart_of_account_id_created = result_coa

            opening_balance_date_str = datetime.now().strftime('%Y-%m-%d')

            insert_bank_query = """
                INSERT INTO BankAccounts (
                    account_name, bank_name, account_number, branch_name, swift_code, iban,
                    currency_id, opening_balance, opening_balance_date, current_balance,
                    chart_of_account_id, is_active, notes, created_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            bank_params = (
                account_name,
                account_data.get('bank_name') if is_bank_account_flag else None,
                account_data.get('bank_account_number') if is_bank_account_flag else None, # يجب أن يكون الاسم في account_data bank_account_number
                account_data.get('branch_name'), 
                account_data.get('swift_code') if is_bank_account_flag else None,
                account_data.get('iban') if is_bank_account_flag else None,
                currency_id,
                initial_balance,
                opening_balance_date_str, 
                initial_balance, 
                chart_of_account_id_created, 
                account_data.get('is_active', 1),
                account_data.get('description'), 
                user_id
            )
            
            bank_account_id = self.db_manager.execute_query(
                insert_bank_query, bank_params, 
                fetch_last_row_id=True, is_transaction_part=True # تم تغيير get_last_rowid إلى fetch_last_row_id
            )
            if not bank_account_id:
                raise Exception("Failed to add bank account details.")

            self.db_manager.commit_transaction() # *** تعديل ***
            self._set_error(None)
            return True, f"Account '{account_name}' added successfully with ID {bank_account_id}."

        except Exception as e:
            self.db_manager.rollback_transaction() # *** تعديل ***
            self._set_error(f"Error adding bank/cash account (from dialog): {str(e)}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()
        finally:
             if hasattr(self.db_manager, 'end_transaction'): # *** إضافة للاتساق ***
                self.db_manager.end_transaction()

    def update_cash_bank_account(self, account_id, account_data, user_id=None): # مستخدمة من BankAccountDialog
        self._set_error(None)
        account_name = account_data.get('account_name')
        currency_id = account_data.get('currency_id')
        account_type_id = account_data.get('account_type_id')
        account_code_from_input = account_data.get('account_code')
        parent_account_id_from_input = account_data.get('parent_account_id')
        initial_balance = account_data.get('initial_balance', 0.0) 
        is_bank_account_flag = account_data.get('is_bank_account_flag', False)

        if not account_id or not account_name or not currency_id or not account_type_id or not account_code_from_input:
            self._set_error("Account ID, name, currency, account type, and account code are required for update.")
            return False, self.get_last_error()
        
        try:
            self.db_manager.begin_transaction() # *** تعديل ***

            existing_bank_account_details = self.get_cash_bank_account(account_id)
            if not existing_bank_account_details:
                raise Exception(f"Bank/Cash account with ID {account_id} not found for update.")
            
            current_chart_of_account_id = existing_bank_account_details.get('chart_of_account_id')
            if not current_chart_of_account_id:
                 raise Exception(f"Chart of account ID not found for Bank/Cash account ID {account_id}.")

            gl_success, gl_msg = self.gl_manager.update_account(
                account_id=current_chart_of_account_id, 
                account_code=account_code_from_input, # السماح بتحديث رمز COA إذا تم تمريره
                account_name=account_name,
                account_type_id=account_type_id,
                parent_account_id=parent_account_id_from_input,
                currency_id=currency_id,
                description=account_data.get('description', f"Operational account for {account_name}"),
                is_active=account_data.get('is_active', 1)
            )
            if not gl_success:
                raise Exception(f"Failed to update COA account: {gl_msg}")

            update_bank_query = """
                UPDATE BankAccounts
                SET account_name = ?, bank_name = ?, account_number = ?, branch_name = ?, swift_code = ?, iban = ?,
                    currency_id = ?, opening_balance = ?, 
                    is_active = ?, notes = ?, updated_by_user_id = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """
            bank_params = (
                account_name,
                account_data.get('bank_name') if is_bank_account_flag else None,
                account_data.get('bank_account_number') if is_bank_account_flag else None,
                account_data.get('branch_name'),
                account_data.get('swift_code') if is_bank_account_flag else None,
                account_data.get('iban') if is_bank_account_flag else None,
                currency_id,
                initial_balance, 
                account_data.get('is_active', 1),
                account_data.get('description'),
                user_id,
                account_id
            )
            self.db_manager.execute_query(update_bank_query, bank_params, is_transaction_part=True)

            self.db_manager.commit_transaction() # *** تعديل ***
            self._set_error(None)
            return True, f"Account '{account_name}' updated successfully."

        except Exception as e:
            self.db_manager.rollback_transaction() # *** تعديل ***
            self._set_error(f"Error updating bank/cash account (from dialog): {str(e)}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()
        finally:
            if hasattr(self.db_manager, 'end_transaction'): # *** إضافة للاتساق ***
                self.db_manager.end_transaction()


    def delete_cash_bank_account(self, account_id, user_id=None):
        self._set_error(None)
        if not account_id:
            self._set_error("Account ID is required for deletion.")
            return False, self.get_last_error()

        # --- بداية التعديل: مرحلة القراءة والتحقق (خارج المعاملة) ---
        try:
            # الخطوة 1: جلب كل البيانات المطلوبة في البداية
            existing_bank_account = self.get_cash_bank_account(account_id)
            if not existing_bank_account:
                print(f"Info: Bank/Cash account with ID {account_id} not found. Assuming already deleted.")
                return True, "Account not found, assumed already deleted."

            chart_of_account_id_to_delete = existing_bank_account['chart_of_account_id']

            if chart_of_account_id_to_delete:
                # الخطوة 2: التحقق من وجود حركات مرتبطة قبل بدء أي معاملة
                journal_lines_count_query = "SELECT COUNT(*) FROM JournalEntryLines WHERE account_id = ?"
                journal_count_result = self.db_manager.execute_query(
                    journal_lines_count_query,
                    (chart_of_account_id_to_delete,),
                    fetch_one=True
                )
                if journal_count_result and journal_count_result['COUNT(*)'] > 0:
                    self._set_error("Cannot delete account: It has associated journal entries.")
                    return False, "لا يمكن حذف الحساب لوجود قيود محاسبية مرتبطة به."

                # يمكنك إضافة أي تحققات قراءة أخرى هنا بنفس الطريقة

        except Exception as e:
            # أي خطأ في مرحلة جمع البيانات يوقف العملية بأكملها
            self._set_error(f"Error during pre-deletion checks: {str(e)}")
            return False, self.get_last_error()
        # --- نهاية مرحلة القراءة والتحقق ---

        # --- بدء مرحلة الحذف (داخل معاملة نظيفة) ---
        try:
            self.db_manager.begin_transaction()
            
            # الخطوة 3: حذف من BankAccounts
            delete_bank_query = "DELETE FROM BankAccounts WHERE id = ?"
            self.db_manager.execute_query(delete_bank_query, (account_id,), is_transaction_part=True)

            # الخطوة 4: حذف من ChartOfAccounts (إذا كان مرتبطاً)
            if chart_of_account_id_to_delete:
                # نستدعي دالة الحذف في gl_manager التي ستقوم بالحذف الفعلي
                # تأكد من أن هذه الدالة لا تقوم بإعادة التحقق من القيود مرة أخرى
                gl_success, gl_msg = self.gl_manager.delete_account(chart_of_account_id_to_delete)
                if not gl_success:
                    raise Exception(f"Failed to delete COA account: {gl_msg}")
            
            self.db_manager.commit_transaction()
            self._set_error(None)
            return True, "Account deleted successfully."

        except Exception as e:
            self.db_manager.rollback_transaction()
            self._set_error(f"Error during deletion transaction: {str(e)}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()

        
    def get_cash_and_bank_balances(self, as_of_date=None):
        """
        Retrieves the TOTAL current balances for all cash and bank accounts,
        aggregated across all currencies. Returns a single dictionary with total balances.
        """
        self._set_error(None)
        
        # تهيئة الإجماليات النهائية
        total_cash_balance_all_currencies = 0.0
        total_bank_balance_all_currencies = 0.0

        try:
            # أولاً، قم بحساب الأرصدة مجمعة حسب العملة كما في السابق
            balances_by_currency = {}

            cash_accounts = self.get_cash_accounts()
            for account in cash_accounts:
                balance = self.get_account_balance(account['id'], as_of_date)
                currency_code = account['currency_code']
                if currency_code not in balances_by_currency:
                    balances_by_currency[currency_code] = {'cash': 0.0, 'bank': 0.0}
                balances_by_currency[currency_code]['cash'] += balance

            bank_accounts = self.get_bank_accounts()
            for account in bank_accounts:
                balance = self.get_account_balance(account['id'], as_of_date)
                currency_code = account['currency_code']
                if currency_code not in balances_by_currency:
                    balances_by_currency[currency_code] = {'cash': 0.0, 'bank': 0.0}
                balances_by_currency[currency_code]['bank'] += balance

            # ثانياً، قم بتجميع الأرصدة من كل العملات في متغير واحد
            # ملاحظة: هذا التجميع يفترض أنك تريد عرض الإجمالي بغض النظر عن اختلاف العملات.
            # إذا كنت تحتاج إلى تحويل العملات إلى عملة افتراضية، فستحتاج إلى منطق إضافي هنا.
            # للتبسيط الآن، سنقوم بجمع القيم مباشرة.
            for currency in balances_by_currency:
                total_cash_balance_all_currencies += balances_by_currency[currency]['cash']
                total_bank_balance_all_currencies += balances_by_currency[currency]['bank']
            
            # ثالثاً، قم بإرجاع القاموس بالهيكل الذي تتوقعه الواجهة
            return {
                'total_cash_balance': total_cash_balance_all_currencies,
                'total_bank_balance': total_bank_balance_all_currencies
            }

        except Exception as e:
            self._set_error(f"Failed to get aggregated cash and bank balances: {str(e)}")
            return {
                'total_cash_balance': 0.0,
                'total_bank_balance': 0.0
            }
        


    def get_balances_summary_by_currency(self, as_of_date=None):
        """
        Retrieves total cash and bank balances, aggregated by currency.
        Returns a list of dictionaries, where each dictionary represents a currency.
        """
        self._set_error(None)
        balances_by_currency = {}

        try:
            # Get individual cash account balances
            cash_accounts = self.get_cash_account_balances(as_of_date)
            # Propagate error if one occurred
            error = self.get_last_error()
            if error:
                raise Exception(error)
                
            for account in cash_accounts:
                currency = account['currency_code']
                if currency not in balances_by_currency:
                    balances_by_currency[currency] = {'cash': 0.0, 'bank': 0.0}
                balances_by_currency[currency]['cash'] += account.get('balance', 0.0)

            # Get individual bank account balances
            bank_accounts = self.get_bank_account_balances(as_of_date)
            # Propagate error if one occurred
            error = self.get_last_error()
            if error:
                raise Exception(error)

            for account in bank_accounts:
                currency = account['currency_code']
                if currency not in balances_by_currency:
                    balances_by_currency[currency] = {'cash': 0.0, 'bank': 0.0}
                balances_by_currency[currency]['bank'] += account.get('balance', 0.0)
            
            # Convert the dictionary to a list of dictionaries for easier use in UI
            summary_list = []
            for currency, balances in balances_by_currency.items():
                summary_list.append({
                    'currency_code': currency,
                    'total_cash': balances['cash'],
                    'total_bank': balances['bank'],
                    'total': balances['cash'] + balances['bank']
                })
                
            return summary_list

        except Exception as e:
            self._set_error(f"Failed to get balances summary by currency: {str(e)}")
            return []

    def log_bank_account_transaction(self, cash_bank_account_id: int, transaction_date: str, transaction_type: str, amount: float, description: str, reference_type: str, reference_id: int, user_id: int):
        """
        [النسخة النهائية والموثوقة] تسجل حركة في سجل BankAccountTransactions.
        قادرة على التعامل مع نوعين من المعرفات (أساسي أو محاسبي).
        """
        self._set_error(None)
        try:
            # الخطوة 1: البحث عن الحساب. نبدأ بالبحث عنه كـ ID أساسي (الأكثر شيوعاً)
            account_details = self.db_manager.execute_query("SELECT * FROM BankAccounts WHERE id = ?", (cash_bank_account_id,), fetch_one=True)
            
            # الخطوة 2: إذا فشلت المحاولة الأولى، نجرب البحث عنه كـ ID محاسبي
            if not account_details:
                account_details = self.db_manager.execute_query("SELECT * FROM BankAccounts WHERE chart_of_account_id = ?", (cash_bank_account_id,), fetch_one=True)

            # الخطوة 3: إذا فشلت كلتا المحاولتين، نبلغ عن خطأ
            if not account_details:
                raise Exception(f"لم يتم العثور على تفاصيل حساب النقدية/البنك باستخدام المعرف {cash_bank_account_id} (سواء كان أساسياً أو محاسبياً).")

            # الآن لدينا بيانات الحساب الصحيحة
            chart_of_account_id = account_details['chart_of_account_id']
            bank_account_primary_id = account_details['id']
            currency_id = account_details['currency_id']

            # الخطوة 4: التحقق من الوردية المفتوحة وربطها
            shift_id_to_log = None
            open_shift = self.get_current_open_cashier_shift(user_id)
            # نقارن باستخدام المعرّف الأساسي لحساب البنك لضمان الدقة
            if open_shift and int(open_shift['cash_account_id']) == int(bank_account_primary_id):
                shift_id_to_log = open_shift['id']

            # الخطوة 5: بناء أمر الإضافة الصحيح
            query = """
                INSERT INTO BankAccountTransactions 
                (account_id, transaction_date, transaction_type, amount, currency_id, description, shift_id, reference_type, reference_id, user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            params = (
                chart_of_account_id, 
                transaction_date, 
                transaction_type, 
                amount, 
                currency_id, 
                description, 
                shift_id_to_log, 
                reference_type, 
                reference_id, 
                user_id
            )
            
            self.db_manager.execute_query(query, params)
            return True

        except Exception as e:
            error_msg = f"FATAL ERROR in log_bank_account_transaction: {e}"
            self._set_error(error_msg)
            # في بيئة الإنتاج، قد ترغب في إزالة طباعة التتبع الكامل
            import traceback
            traceback.print_exc()
            return False