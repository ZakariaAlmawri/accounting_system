# modules/general_ledger/gl_manager.py

import os
import sys
from datetime import datetime, date
import sqlite3
import traceback
import jinja2
from weasyprint import HTML, CSS

# -- Adjust sys.path to allow imports from the project root --
CURRENT_FILE_PATH = os.path.abspath(__file__)
GL_MANAGER_MODULE_DIR = os.path.dirname(CURRENT_FILE_PATH)  # .../Accounting_system/modules/general_ledger
MODULES_DIR = os.path.dirname(GL_MANAGER_MODULE_DIR)    # .../Accounting_system/modules
PROJECT_ROOT_DIR = os.path.dirname(MODULES_DIR)         # .../Accounting_system

if PROJECT_ROOT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_ROOT_DIR)
    print(f"GL_MANAGER (modules/general_ledger/gl_manager.py): Added to sys.path: {PROJECT_ROOT_DIR}")
# --- End of sys.path adjustment ---

from core.db_manager import DBManager
from core.accounting_data import AccountingData # لاستخدام وظائف مثل get_account_normal_balance
from core.activity_logger import ActivityLogger


class GeneralLedgerManager:
    def __init__(self, db_manager=None):
        self.db_manager = db_manager if db_manager is not None else DBManager()
        
        # <<< تعديل مهم هنا: مرر نفس الاتصال إلى كائن البيانات >>>
        self.accounting_data = AccountingData(db_manager=self.db_manager)
        self.activity_logger = ActivityLogger()
        self._last_error = None
        

    def _clear_error(self):
        """Clears the last error message."""
        self._last_error = None

    def _set_error(self, message):
        """Sets the last error message."""
        self._last_error = message
        print(f"GeneralLedgerManager Error: {message}")

    def get_last_error(self):
        """Retrieves and clears the last error message."""
        err = self._last_error
        self._last_error = None
        return err

    # --- Chart of Accounts (COA) Methods --- (Keeping existing methods, ensure they use _set_error)
    def add_account(self, account_code, account_name, account_type_id, parent_account_id=None, currency_id=None, description="", is_active=1):
        try:
            self._clear_error()
            # Basic validation
            if not account_code or not account_name or not account_type_id:
                self._set_error("Account code, name, and type are required.")
                return False, "بيانات غير مكتملة"

            # Check for duplicate account code
            existing_account = self.db_manager.execute_query("SELECT id FROM ChartOfAccounts WHERE account_code = ?", (account_code,), fetch_one=True)
            if existing_account:
                self._set_error(f"Account code {account_code} already exists.")
                return False, "كود الحساب موجود بالفعل"

            query = """
                INSERT INTO ChartOfAccounts (account_code, account_name, account_type_id, parent_account_id, currency_id, description, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            params = (account_code, account_name, account_type_id, parent_account_id, currency_id, description, is_active)
            account_id = self.db_manager.execute_query(query, params, fetch_all=True)
            if account_id:
                return True, account_id
            else:
                self._set_error("Failed to add account to database.")
                return False, "فشل إضافة الحساب"
        except Exception as e:
            self._set_error(f"Error adding account: {e}")
            return False, str(e)
        
    # أضف هذه الدالة الجديدة بالكامل إلى كلاس GeneralLedgerManager
    def get_detailed_trial_balance(self, start_date, end_date):
        """
        (النسخة المعدّلة والنهائية)
        توليد ميزان مراجعة تفصيلي مع تجميع أرصدة الحسابات الفرعية في حساباتها الرئيسية.
        """
        self._clear_error()
        try:
            # هذا الاستعلام المعقد يستخدم Recursive CTE لفهم شجرة الحسابات وتجميع الأرصدة
            query = """
                WITH DirectBalances AS (
                    -- الخطوة 1: حساب الأرصدة المباشرة لكل حساب له حركة
                    SELECT
                        jel.account_id,
                        -- الرصيد الافتتاحي (الحركات قبل تاريخ البدء)
                        SUM(CASE WHEN j.journal_date < :start_date THEN jel.debit_amount - jel.credit_amount ELSE 0 END) as opening_balance,
                        -- الحركة خلال الفترة
                        SUM(CASE WHEN j.journal_date BETWEEN :start_date AND :end_date THEN jel.debit_amount ELSE 0 END) as movement_debit,
                        SUM(CASE WHEN j.journal_date BETWEEN :start_date AND :end_date THEN jel.credit_amount ELSE 0 END) as movement_credit
                    FROM JournalEntryLines jel
                    JOIN Journals j ON jel.journal_id = j.id
                    WHERE j.is_posted = 1 AND j.journal_date <= :end_date
                    GROUP BY jel.account_id
                ),
                AccountHierarchy AS (
                    -- الخطوة 2: بناء شجرة الحسابات لتحديد علاقة الأب بالابن
                    SELECT 
                        id as anchor_id, 
                        id as account_id
                    FROM ChartOfAccounts
                    UNION ALL
                    SELECT 
                        h.anchor_id, 
                        c.id as account_id
                    FROM ChartOfAccounts c
                    JOIN AccountHierarchy h ON c.parent_account_id = h.account_id
                )
                -- الخطوة 3: تجميع أرصدة الأبناء وضمها إلى الآباء
                SELECT
                    coa.account_code,
                    coa.account_name,
                    SUM(COALESCE(b.opening_balance, 0)) as opening_balance,
                    SUM(COALESCE(b.movement_debit, 0)) as movement_debit,
                    SUM(COALESCE(b.movement_credit, 0)) as movement_credit,
                    (SUM(COALESCE(b.opening_balance, 0)) + SUM(COALESCE(b.movement_debit, 0)) - SUM(COALESCE(b.movement_credit, 0))) as closing_balance
                FROM ChartOfAccounts coa
                JOIN AccountHierarchy h ON coa.id = h.anchor_id
                LEFT JOIN DirectBalances b ON h.account_id = b.account_id
                GROUP BY coa.id, coa.account_code, coa.account_name
                -- الشرط التالي يعرض فقط الحسابات التي لها رصيد أو حركة
                HAVING ABS(opening_balance) > 0.001 
                    OR ABS(movement_debit) > 0.001 
                    OR ABS(movement_credit) > 0.001
                ORDER BY coa.account_code;
            """
            
            params = {'start_date': start_date, 'end_date': end_date}
            
            report_data_raw = self.db_manager.execute_query(query, params, fetch_all=True)
            
            return [dict(row) for row in report_data_raw] if report_data_raw else []

        except Exception as e:
            self._set_error(f"Failed to generate detailed trial balance: {e}\n{traceback.format_exc()}")
            return None
    def update_account(self, account_id, account_code, account_name, account_type_id, parent_account_id=None, currency_id=None, description="", is_active=1):
        try:
            self._clear_error()
            if not account_id or not account_code or not account_name or not account_type_id:
                self._set_error("Account ID, code, name, and type are required for update.")
                return False, "بيانات غير مكتملة"

            # Check for duplicate account code (excluding current account)
            existing_account = self.db_manager.execute_query("SELECT id FROM ChartOfAccounts WHERE account_code = ? AND id != ?", (account_code, account_id), fetch_one=True)
            if existing_account:
                self._set_error(f"Account code {account_code} already exists for another account.")
                return False, "كود الحساب موجود بالفعل لحساب آخر"
            
            # Prevent circular parentage (simplified check - can be more robust)
            if parent_account_id == account_id:
                self._set_error("Account cannot be its own parent.")
                return False, "لا يمكن أن يكون الحساب أباً لنفسه"

            query = """
                UPDATE ChartOfAccounts
                SET account_code = ?, account_name = ?, account_type_id = ?, parent_account_id = ?, currency_id = ?, description = ?, is_active = ?
                WHERE id = ?
            """
            params = (account_code, account_name, account_type_id, parent_account_id, currency_id, description, is_active, account_id)
            self.db_manager.execute_query(query, params)
            return True, "تم تحديث الحساب بنجاح"
        except Exception as e:
            self._set_error(f"Error updating account: {e}")
            return False, str(e)
        
        # --- إضافة جديدة: دالة لتحديث بيانات القيد الوصفية ---
    def update_journal_entry_metadata(self, journal_id, journal_date, description,
                                      updated_by_user_id=None,
                                      source_document_id=None, source_document_type=None):
        self._clear_error()

        if not journal_id:
            self._set_error("Journal ID is required to update metadata.")
            return False, self.get_last_error()

        if isinstance(journal_date, date):
            journal_date_str = journal_date.strftime("%Y-%m-%d")
        elif isinstance(journal_date, str):
            try:
                datetime.strptime(journal_date, "%Y-%m-%d")
                journal_date_str = journal_date
            except ValueError:
                 self._set_error("Invalid date format for journal_date. Use 'YYYY-MM-DD'.")
                 return False, self.get_last_error()
        else:
            self._set_error("Invalid date type for journal_date. Use datetime.date or 'YYYY-MM-DD' string.")
            return False, self.get_last_error()

        query = """
            UPDATE Journals 
            SET
                journal_date = ?,
                description = ?,
                source_document_id = ?,
                source_document_type = ?,
                updated_at = ?,
                updated_by_user_id = ? 
            WHERE id = ?
        """
        current_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        params = (
            journal_date_str,
            description,
            source_document_id,
            source_document_type,
            current_time_str,
            updated_by_user_id,
            journal_id
        )

        try:
            # CORRECTED: Removed the 'is_update' argument.
            # Assuming execute_query for UPDATE does not need extra flags and will raise an exception on error.
            self.db_manager.execute_query(query, params)
            return True, "Journal metadata updated successfully."
        except Exception as e:
            self._set_error(f"Error updating journal metadata for ID {journal_id}: {str(e)}")
            import traceback
            traceback.print_exc()
            return False, self.get_last_error()
    # --- END OF CORRECTION ---


    # في ملف modules/general_ledger/gl_manager.py

    def delete_account(self, account_id):
        self._clear_error()
        try:
            # التحقق من وجود حسابات فرعية لا يزال مهماً
            child_count_res = self.db_manager.execute_query("SELECT COUNT(*) FROM ChartOfAccounts WHERE parent_account_id = ?", (account_id,), fetch_one=True)
            if child_count_res and child_count_res['COUNT(*)'] > 0:
                self._set_error("Cannot delete account: it has child accounts.")
                return False, "لا يمكن حذف الحساب لوجود حسابات فرعية."

            # قم بإزالة أي تحقق من بنود القيود من هنا
            
            query = "DELETE FROM ChartOfAccounts WHERE id = ?"
            self.db_manager.execute_query(query, (account_id,), is_transaction_part=True)
            return True, "تم حذف حساب دليل الحسابات بنجاح."
        except Exception as e:
            self._set_error(f"Error deleting COA account: {e}")
            return False, str(e)

    def get_account(self, account_id):
        self._clear_error()
        query = "SELECT * FROM ChartOfAccounts WHERE id = ?"
        try:
            return self.db_manager.execute_query(query, (account_id,), fetch_one=True)
        except Exception as e:
            self._set_error(f"Failed to get account by ID: {e}")
            return None

    def get_all_accounts(self, is_control_account=None):
        """
        جلب جميع الحسابات من قاعدة البيانات.
        
        Args:
            is_control_account (bool, optional): إذا كان محدداً، يتم فلترة الحسابات حسب كونها حسابات تحكم أم لا.
        
        Returns:
            list: قائمة بجميع الحسابات المطابقة للفلتر.
        """
        self._clear_error()
        query = "SELECT * FROM ChartOfAccounts"
        params = []
        
        if is_control_account is not None:
            query += " WHERE is_control_account = ?"
            params.append(1 if is_control_account else 0)
        
        query += " ORDER BY account_code"
            
        try:
            return self.db_manager.execute_query(query, params, fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get all accounts: {e}")
            return []

    def _execute_db_query(self, query, params=(), fetch_one=False, fetch_all=False, conn=None):
        try:
            return self.db_manager.execute_query(query, params, fetch_one, fetch_all, conn=conn)
        except Exception as e:
            self._set_error(f"Database operation failed: {e}")
            raise # Re-raise the exception to be caught by the calling public method


    # --- Accounting Periods Methods ---
    
    def add_accounting_period(self, period_name, start_date, end_date, status, description):
        self._clear_error()
        
        try:
            if not all([period_name, start_date, end_date, status]):
                self._set_error("Period name, start date, end date, and status are required.")
                return False, self.get_last_error()

            self.db_manager.begin_transaction()

            overlapping_periods = self.get_overlapping_accounting_periods(
                start_date, end_date, exclude_period_id=None, is_transaction_part=True
            )

            if overlapping_periods:
                period_names = ", ".join([p['period_name'] for p in overlapping_periods])
                self._set_error(f"الفترة المحاسبية تتداخل مع الفترات التالية: {period_names}.")
                self.db_manager.rollback_transaction() # التراجع عن المعاملة هنا
                return False, self.get_last_error()

            query = """
            INSERT INTO AccountingPeriods (period_name, start_date, end_date, status, description)
            VALUES (?, ?, ?, ?, ?)
            """
            params = (period_name, start_date, end_date, status, description)
            
            new_period_id = self.db_manager.execute_query(query, params, is_transaction_part=True)
            
            if not new_period_id:
                self._set_error("فشل في إضافة الفترة المحاسبية إلى قاعدة البيانات.")
                self.db_manager.rollback_transaction()
                return False, self.get_last_error()

            self.db_manager.commit_transaction()
            return True, new_period_id

        except Exception as e:
            self._set_error(f"حدث خطأ عام أثناء إضافة الفترة: {e}")
            # التأكد من أن هناك اتصال نشط قبل محاولة التراجع
            if self.db_manager.transaction_conn:
                self.db_manager.rollback_transaction()
            return False, self.get_last_error()

    def update_accounting_period(self, period_id, period_name, start_date, end_date, status, description=None): # إضافة description هنا
        self._clear_error()
        try:
            if not all([period_id, period_name, start_date, end_date, status]):
                self._set_error("Period ID, name, start date, end date, and status are required for update.")
                return False, "بيانات غير مكتملة لتحديث الفترة."

            self.db_manager.begin_transaction()

            overlapping_periods = self.get_overlapping_accounting_periods(
                start_date, end_date, exclude_period_id=period_id, is_transaction_part=True
            )
            if overlapping_periods:
                period_names = ", ".join([p['period_name'] for p in overlapping_periods])
                self._set_error(f"الفترة المحاسبية المحدثة تتداخل مع: {period_names}.")
                self.db_manager.rollback_transaction()
                return False, self.get_last_error()

            query = """
            UPDATE AccountingPeriods
            SET period_name = ?, start_date = ?, end_date = ?, status = ?, description = ?, updated_at = datetime('now')
            WHERE id = ?
            """
            params = (period_name, start_date, end_date, status, description, period_id)
            
            self.db_manager.execute_query(query, params=params, is_transaction_part=True)

            self.db_manager.commit_transaction()
            return True, "تم تحديث الفترة المحاسبية بنجاح." # تغيير الرسالة لتكون أكثر وضوحًا
        except Exception as e:
            self._set_error(f"Error updating period: {e}")
            if self.db_manager.conn: self.db_manager.rollback_transaction()
            return False, self.get_last_error()
        finally:
            if self.db_manager.conn: self.db_manager.end_transaction()

    # دالة open_accounting_period
        # استبدل هذه الدالة بالكامل
    def open_accounting_period(self, period_id, user_id):
        self._clear_error()
        try:
            self.db_manager.begin_transaction()
            query = "UPDATE AccountingPeriods SET status = 'Open', updated_at = ? WHERE id = ?"
            current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.db_manager.execute_query(query, params=(current_timestamp, period_id), is_transaction_part=True)
            self.db_manager.commit_transaction()

            # تسجيل النشاط بعد إتمام المعاملة بنجاح
            self.activity_logger.log_activity(
                user_id=user_id,
                activity_type="PERIOD_OPENED",
                record_id=period_id,
                table_name="AccountingPeriods"
            )
            return True, "تم فتح الفترة بنجاح."

        except Exception as e:
            self._set_error(f"Error opening accounting period {period_id}: {e}")
            if self.db_manager.transaction_conn:
                self.db_manager.rollback_transaction()
            return False, self.get_last_error()

    # استبدل هذه الدالة بالكامل أيضًا
    def close_accounting_period(self, period_id, user_id):
        self._clear_error()
        try:
            self.db_manager.begin_transaction()
            query = "UPDATE AccountingPeriods SET status = 'Closed', closed_by_user_id = ?, closed_at = ? WHERE id = ? AND status = 'Open'"
            current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            params = (user_id, current_timestamp, period_id)
            self.db_manager.execute_query(query, params, is_transaction_part=True)
            self.db_manager.commit_transaction()
            
            self.activity_logger.log_activity(user_id=user_id, activity_type="PERIOD_CLOSED", record_id=period_id, table_name="AccountingPeriods")
            return True, "تم إغلاق الفترة بنجاح."
        except Exception as e:
            self._set_error(f"Error closing accounting period {period_id}: {e}")
            if self.db_manager.transaction_conn: self.db_manager.rollback_transaction()
            return False, self.get_last_error()
    # --- نهاية التصحيح ---


    # دالة close_accounting_period
    
    def archive_accounting_period(self, period_id, user_id):
        self._clear_error()
        try:
            # لا نحتاج لبدء معاملة هنا لأننا سنقرأ البيانات فقط في البداية
            current_period = self.get_accounting_period(period_id)
            if not current_period:
                self._set_error(f"Period with ID {period_id} not found for archiving.")
                return False, "الفترة غير موجودة."

            if current_period['status'] == 'Archived':
                return False, "الفترة مؤرشفة بالفعل."
            
            # يجب أن تكون الفترة مغلقة قبل أرشفتها
            if current_period['status'] != 'Closed':
                self._set_error(f"Cannot archive period {period_id}. Only 'Closed' periods can be archived.")
                return False, "لا يمكن أرشفة الفترة إلا إذا كانت مغلقة."

            # --- الآن نبدأ المعاملة لتحديث البيانات ---
            self.db_manager.begin_transaction()

            query = "UPDATE AccountingPeriods SET status = 'Archived', updated_at = ? WHERE id = ?"
            current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.db_manager.execute_query(query, (current_timestamp, period_id), is_transaction_part=True)

            self.db_manager.commit_transaction()

            # تسجيل النشاط بعد إتمام المعاملة بنجاح
            self.activity_logger.log_activity(
                user_id=user_id,
                activity_type="PERIOD_ARCHIVED",
                record_id=period_id,
                table_name="AccountingPeriods"
            )
            
            return True, "تم أرشفة الفترة بنجاح."

        except Exception as e:
            self._set_error(f"Error archiving accounting period {period_id}: {e}")
            if self.db_manager.transaction_conn:
                self.db_manager.rollback_transaction()
            return False, self.get_last_error()

    def get_accounting_period(self, period_id):
        self._clear_error()
        query = "SELECT * FROM AccountingPeriods WHERE id = ?"
        try:
            return self.db_manager.execute_query(query, (period_id,), fetch_one=True)
        except Exception as e:
            self._set_error(f"Failed to get accounting period: {e}")
            return None

    def get_all_accounting_periods(self, status_filter=None): # تغيير اسم المعامل ليعكس وظيفته
        self._clear_error()
        query = "SELECT id, period_name, start_date, end_date, status, description FROM AccountingPeriods"
        params = []
        if status_filter:
            query += " WHERE status = ?"
            params.append(status_filter)
        query += " ORDER BY start_date DESC"
        try:
            return self.db_manager.execute_query(query, params, fetch_all=True)
        except Exception as e:
            self._set_error(f"Failed to get accounting periods: {e}")
            return []

    
    def get_accounting_period_by_id(self, period_id, conn=None):
        self._clear_error()
        query = "SELECT * FROM AccountingPeriods WHERE id = ?"
        try:
            return self.db_manager.execute_query(query, (period_id,), fetch_one=True, conn=conn)
        except Exception as e:
            self._set_error(f"Failed to get accounting period by ID: {e}")
            return None

    def get_accounting_period_by_date(self, date_str):
        self._clear_error()
        query = "SELECT * FROM AccountingPeriods WHERE start_date <= ? AND end_date >= ?"
        try:
            return self.db_manager.execute_query(query, (date_str, date_str), fetch_one=True)
        except Exception as e:
            self._set_error(f"Failed to get accounting period by date: {e}")
            return None

    def delete_accounting_period(self, period_id):
        self._clear_error()
        try:
            # التحقق من وجود حركات مرتبطة بالفترة
            journal_count_query = "SELECT COUNT(*) FROM Journals WHERE accounting_period_id = ?"
            journal_count = self.db_manager.execute_query(journal_count_query, (period_id,), fetch_one=True)[0]
            
            if journal_count > 0:
                self._set_error(f"Cannot delete period {period_id} because it has {journal_count} associated journal entries.")
                return False, f"لا يمكن حذف الفترة لوجود {journal_count} قيود مرتبطة بها."
            
            # حذف الفترة إذا لم تكن هناك حركات مرتبطة
            delete_query = "DELETE FROM AccountingPeriods WHERE id = ?"
            self.db_manager.execute_query(delete_query, (period_id,))
            return True, "تم حذف الفترة المحاسبية بنجاح."
        except Exception as e:
            self._set_error(f"Error deleting accounting period: {e}")
            return False, f"فشل حذف الفترة المحاسبية: {e}"

    # --- Trial Balance Methods ---
    def get_trial_balance(self, as_of_date=None):
        """
        استخراج ميزان المراجعة حتى تاريخ معين.
        
        Args:
            as_of_date (str, optional): التاريخ المطلوب استخراج الميزان حتى نهايته (بتنسيق YYYY-MM-DD).
                                         إذا لم يتم تحديده، يتم استخدام التاريخ الحالي.
            
        Returns:
            list: قائمة بقواميس، كل قاموس يمثل حسابًا مع أرصدته المدينة والدائنة.
                  مثال: [{'id': 1, 'account_code': '101', 'account_name': 'Cash', 'total_debit': 1500.0, 'total_credit': 500.0}]
                  أو قائمة فارغة في حال حدوث خطأ.
        """
        self._clear_error() # افترض أن هذه الدالة موجودة لمسح أي أخطاء سابقة
        
        if not as_of_date:
            as_of_date = datetime.now().strftime("%Y-%m-%d")
            
        # الاستعلام المُصحح ليستخدم جدول JournalEntryLines وحقوله
        query = """
        SELECT 
            coa.id,
            coa.account_code,
            coa.account_name,
            SUM(jel.debit_amount) as total_debit,  -- استخدام حقل debit_amount من JournalEntryLines
            SUM(jel.credit_amount) as total_credit -- استخدام حقل credit_amount من JournalEntryLines
        FROM ChartOfAccounts coa
        LEFT JOIN JournalEntryLines jel ON coa.id = jel.account_id -- الربط مع JournalEntryLines
        LEFT JOIN Journals j ON jel.journal_id = j.id            -- الربط بين JournalEntryLines و Journals
        WHERE j.journal_date <= ? 
          AND j.is_posted = 1           --  نفترض أن القيود المرحلة فقط هي التي تدخل في ميزان المراجعة
          -- AND j.is_reversed = 0    -- يمكنك إضافة هذا الشرط إذا كان لديك حقل للقيود المعكوسة وتريد استبعادها
        GROUP BY coa.id, coa.account_code, coa.account_name
        -- يمكنك إضافة شرط HAVING إذا كنت تريد فقط الحسابات التي لها حركة
        -- HAVING SUM(jel.debit_amount) > 0 OR SUM(jel.credit_amount) > 0 
        ORDER BY coa.account_code;
        """
        
        try:
            results = self.db_manager.execute_query(query, (as_of_date,), fetch_all=True)
            return [dict(row) for row in results] if results else []
            
        except Exception as e:
            self._set_error(f"Failed to generate trial balance: {e}")
            print(f"Error in get_trial_balance: {e}") 
            return []

    # --- Journal Vouchers Methods ---
    def get_journal_vouchers(self, start_date=None, end_date=None):
        """
        جلب ملخص قيود اليومية (Vouchers) من قاعدة البيانات خلال فترة محددة.
        """
        self._clear_error()
        query = """
            SELECT
                j.id,
                j.journal_number, -- إضافة رقم القيد قد يكون مفيدًا
                j.journal_date,
                j.description,
                u.username AS created_by,
                j.is_posted,
                SUM(jel.debit_amount) AS total_debit,
                SUM(jel.credit_amount) AS total_credit -- إضافة إجمالي الدائن أيضًا
            FROM Journals j
            LEFT JOIN JournalEntryLines jel ON j.id = jel.journal_id
            LEFT JOIN Users u ON j.created_by_user_id = u.id -- تعديل الحقل إلى created_by_user_id
            WHERE (?1 IS NULL OR j.journal_date >= ?1)  -- استخدام معلمات مرقمة أو مسماة أفضل للوضوح
            AND (?2 IS NULL OR j.journal_date <= ?2)
            GROUP BY j.id, j.journal_number, j.journal_date, j.description, u.username, j.is_posted
            ORDER BY j.journal_date DESC, j.id DESC;
        """
        try:
            # تمرير المعلمات بالترتيب الصحيح للاستعلام
            params = (start_date, end_date)
            vouchers = self.db_manager.execute_query(query, params, fetch_all=True)
            return [dict(row) for row in vouchers] if vouchers else []
        except Exception as e:
            self._set_error(f"Failed to fetch journal vouchers: {e}")
            print(f"Error in get_journal_vouchers: {e}")
            return []
    def delete_journal_voucher(self, journal_id):
        """
        حذف قيد يومية بالكامل مع جميع بنوده.
        لا يمكن حذف قيد مرحل.
        """
        self._clear_error()
        
        try:
            # التحقق من وجود القيد وحالته (مرحل أم لا)
            # من الأفضل جلب is_posted في نفس استعلام التحقق من الوجود
            journal_check_query = "SELECT id, is_posted FROM Journals WHERE id = ?"
            journal = self.db_manager.execute_query(journal_check_query, (journal_id,), fetch_one=True)
            
            if not journal:
                self._set_error(f"Journal voucher with ID {journal_id} not found.")
                return False
                
            if journal['is_posted'] == 1: # التأكد من أن القيمة هي 1 للترحيل
                self._set_error(f"Cannot delete posted journal voucher (ID: {journal_id}). Please unpost it first.")
                return False
                
            self.db_manager.begin_transaction()
            
            # حذف بنود القيد أولاً من JournalEntryLines
            delete_lines_query = "DELETE FROM JournalEntryLines WHERE journal_id = ?"
            self.db_manager.execute_query(delete_lines_query, (journal_id,), is_transaction_part=True)
            
            # ثم حذف القيد نفسه من Journals
            delete_journal_query = "DELETE FROM Journals WHERE id = ?"
            self.db_manager.execute_query(delete_journal_query, (journal_id,), is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            return True
                
        except Exception as e:
            self._set_error(f"Error deleting journal voucher (ID: {journal_id}): {e}")
            print(f"Error in delete_journal_voucher: {e}")
            # التأكد من أن هناك اتصال نشط قبل محاولة التراجع
            # db_manager.rollback_transaction() يجب أن يتعامل مع هذا داخليًا
            self.db_manager.rollback_transaction() # استدعاء التراجع من DBManager
            return False
        # finally:
            # لا حاجة لـ end_transaction() أو _close_connection() هنا
            # لأن commit_transaction و rollback_transaction في DBManager
            # يجب أن يقوما بإغلاق الاتصال (force_close=True).
    def get_account_ledger(self, account_id, start_date=None, end_date=None):
        """
        جلب كشف حساب (الأستاذ العام) لحساب معين خلال فترة محددة.
        يتضمن فقط القيود المرحلة.
        """
        self._clear_error()
        if not account_id:
            self._set_error("Account ID must be provided.")
            return None, []

        opening_balance = 0
        transactions_list = []

        try:
            # أولاً، الحصول على الرصيد الافتتاحي (مجموع الحركات المرحلة قبل تاريخ البدء)
            opening_balance_query = """
                SELECT
                    (SUM(jel.debit_amount) - SUM(jel.credit_amount)) AS balance
                FROM JournalEntryLines jel
                JOIN Journals j ON jel.journal_id = j.id
                WHERE jel.account_id = ?1
                AND j.is_posted = 1
                AND (?2 IS NULL OR j.journal_date < ?2); -- الحركات قبل تاريخ البدء المحدد
            """
            # إذا كان start_date هو None، فإن ?2 IS NULL ستكون صحيحة، وبالتالي j.journal_date < ?2 لن يتم تقييمها بشكل مؤثر.
            # هذا يعني أنه سيحسب الرصيد من بداية السجلات.
            ob_params = (account_id, start_date)
            result = self.db_manager.execute_query(opening_balance_query, ob_params, fetch_one=True)
            if result and result['balance'] is not None:
                opening_balance = result['balance']

            # ثانياً، جلب الحركات المرحلة خلال الفترة المحددة
            ledger_query = """
                SELECT
                    j.journal_date,
                    j.journal_number, -- إضافة رقم القيد
                    j.description AS journal_description,
                    jel.description AS entry_line_description, -- استخدام الوصف من بند القيد
                    jel.debit_amount AS debit,
                    jel.credit_amount AS credit
                FROM JournalEntryLines jel
                JOIN Journals j ON jel.journal_id = j.id
                WHERE jel.account_id = ?1
                AND j.is_posted = 1
                AND (?2 IS NULL OR j.journal_date >= ?2)
                AND (?3 IS NULL OR j.journal_date <= ?3)
                ORDER BY j.journal_date, j.id;
            """
            ledger_params = (account_id, start_date, end_date)
            transactions_raw = self.db_manager.execute_query(ledger_query, ledger_params, fetch_all=True)
            if transactions_raw:
                transactions_list = [dict(row) for row in transactions_raw]

            return opening_balance, transactions_list

        except Exception as e:
            self._set_error(f"Failed to fetch account ledger for account ID {account_id}: {e}")
            print(f"Error in get_account_ledger: {e}")
            return None, [] # إرجاع قيم تتناسب مع التوقعات عند الفشل

    def get_overlapping_accounting_periods(self, start_date, end_date, exclude_period_id=None, is_transaction_part=False):
        self._clear_error()
        query = """
        SELECT id, period_name, start_date, end_date, status
        FROM AccountingPeriods
        WHERE (
            (start_date <= ? AND end_date >= ?) OR
            (start_date <= ? AND end_date >= ?) OR
            (start_date >= ? AND end_date <= ?)
        )
        """
        params = [end_date, start_date, start_date, start_date, start_date, end_date]
        
        if exclude_period_id:
            query += " AND id != ?"
            params.append(exclude_period_id)
        
        try:
            return self.db_manager.execute_query(query, tuple(params), fetch_all=True, is_transaction_part=is_transaction_part)
        except Exception as e:
            self._set_error(f"Failed to check for overlapping periods: {e}")
            # In a transaction, it's better to re-raise to let the caller handle rollback
            if is_transaction_part:
                raise
            return []

    # =============================================================================
    # PDF REPORTING FUNCTIONS
    # =============================================================================
    def _generate_document_pdf(self, template_name: str, context: dict, output_filename: str):
        """
        Generates a PDF from an HTML template.
        """
        try:
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
            templates_path = os.path.join(project_root, 'templates')
            template_loader = jinja2.FileSystemLoader(searchpath=templates_path)
            template_env = jinja2.Environment(loader=template_loader)
            context['base_path'] = f"file:///{project_root.replace('\\', '/')}"
            
            template = template_env.get_template(template_name)
            rendered_html = template.render(context)
            
            static_css_path = os.path.join(project_root, 'static', 'css', 'style.css')
            html = HTML(string=rendered_html, base_url=project_root)
            
            output_dir = os.path.join(project_root, "Printed_Documents")
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(output_dir, output_filename)
            
            html.write_pdf(output_path, stylesheets=[CSS(static_css_path)])
            
            return output_path, f"تم إنشاء ملف PDF بنجاح في: {os.path.abspath(output_path)}"
        
        except jinja2.TemplateNotFound:
            error_msg = f"خطأ فادح: لم يتم العثور على القالب '{template_name}' في المسار '{templates_path}'."
            traceback.print_exc()
            return None, error_msg
        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في إنشاء ملف الـ PDF: {e}"

    def generate_report_pdf_base(self, report_title, table_headers, report_data_rows, filters, summary_data):
        """Generic helper function to create any PDF report."""
        try:
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}
            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في جلب إعدادات الطباعة: {e}"

        context = {
            "report_title": report_title,
            "table_headers": table_headers,
            "data_rows": report_data_rows,
            "filters": {k: v for k, v in filters.items() if v},
            "print_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "print_settings": print_settings,
            "summary_data": summary_data
        }
        
        # --- بداية الكود المعدل ---
        # تنقية عنوان التقرير لإنشاء اسم ملف صالح
        # إزالة الأحرف غير المسموح بها في أسماء الملفات
        invalid_chars = r'<>:"/\|?*'
        sanitized_title = report_title
        for char in invalid_chars:
            sanitized_title = sanitized_title.replace(char, '') # استبدال الحرف الممنوع بفراغ

        # استبدال المسافات بشرطة سفلية
        sanitized_title = sanitized_title.replace(' ', '_')

        safe_filename = f"{sanitized_title}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        # --- نهاية الكود المعدل ---

        return self._generate_document_pdf("report_template.html", context, safe_filename)
    def generate_trial_balance_report_pdf(self, filters: dict):
        """Creates a PDF report for the Trial Balance."""
        start_date = filters.get("start_date")
        end_date = filters.get("end_date")
        report_data = self.get_detailed_trial_balance(start_date, end_date)
        
        if report_data is None:
            return None, f"فشل في جلب بيانات ميزان المراجعة: {self.get_last_error()}"
        if not report_data: 
            return None, "لا توجد بيانات تطابق الفلاتر المحددة."

        table_headers = ["كود الحساب", "اسم الحساب", "رصيد افتتاحي", "حركة مدين", "حركة دائن", "رصيد نهائي"]
        data_rows = []
        
        total_ob = 0.0
        total_mov_debit = 0.0
        total_mov_credit = 0.0
        total_cb = 0.0

        for r in report_data:
            data_rows.append([
                r['account_code'], r['account_name'], f"{r['opening_balance']:,.2f}",
                f"{r['movement_debit']:,.2f}", f"{r['movement_credit']:,.2f}", f"{r['closing_balance']:,.2f}"
            ])
            total_ob += r['opening_balance']
            total_mov_debit += r['movement_debit']
            total_mov_credit += r['movement_credit']
            total_cb += r['closing_balance']

        balance_status = "متزن" if abs(total_mov_debit - total_mov_credit) < 0.01 else "غير متزن"
        summary_data = {
            "إجمالي الحركة المدينة": f"{total_mov_debit:,.2f}",
            "إجمالي الحركة الدائنة": f"{total_mov_credit:,.2f}",
            "الإجمالي الختامي": f"{total_cb:,.2f}",
            "حالة التوازن": balance_status
        }
        
        return self.generate_report_pdf_base("تقرير ميزان المراجعة", table_headers, data_rows, filters, summary_data)

    def generate_gl_report_pdf(self, filters: dict):
        """Creates a PDF report for the General Ledger (Account Ledger)."""
        account_id = filters.get("account_id")
        start_date = filters.get("start_date")
        end_date = filters.get("end_date")

        if not account_id:
            return None, "يجب تحديد حساب لعرض كشف الحساب."

        account_info = self.get_account(account_id)
        if not account_info:
            return None, f"لم يتم العثور على الحساب بالمعرف {account_id}."
            
        opening_balance, transactions = self.get_account_ledger(account_id, start_date, end_date)
        
        if opening_balance is None:
            return None, f"فشل في جلب بيانات كشف الحساب: {self.get_last_error()}"

        table_headers = ["التاريخ", "رقم القيد", "الوصف", "مدين", "دائن", "الرصيد"]
        data_rows = []
        running_balance = opening_balance
        total_debit = 0.0
        total_credit = 0.0

        for t in transactions:
            running_balance += t['debit'] - t['credit']
            total_debit += t['debit']
            total_credit += t['credit']
            description = t.get('entry_line_description') or t.get('journal_description', '')
            data_rows.append([
                t['journal_date'], t['journal_number'], description,
                f"{t['debit']:,.2f}", f"{t['credit']:,.2f}", f"{running_balance:,.2f}"
            ])

        summary_data = {
            "الحساب": f"{account_info['account_code']} - {account_info['account_name']}",
            "الرصيد الافتتاحي": f"{opening_balance:,.2f}",
            "إجمالي المدين": f"{total_debit:,.2f}",
            "إجمالي الدائن": f"{total_credit:,.2f}",
            "الرصيد الختامي": f"{running_balance:,.2f}"
        }
        
        report_title = f"كشف حساب: {account_info['account_name']}"
        return self.generate_report_pdf_base(report_title, table_headers, data_rows, filters, summary_data)

# ... (rest of the file remains the same)
# مثال بسيط للاختبار المباشر لملف gl_manager.py (سيتم تنفيذه فقط عند تشغيل الملف مباشرة)
if __name__ == "__main__":
    print("Simple test of gl_manager.py (run database_setup_updated.py first)...\n")
    
    # تأكد من إعداد قاعدة البيانات والبيانات الأولية
    from core.database_setup_updated import DATABASE_NAME, setup_database
    if not os.path.exists(DATABASE_NAME):
        print(f"Database not found at {DATABASE_NAME}. Running setup...")
        setup_database()
    else:
        print(f"Database found at {DATABASE_NAME}.")
        
    gl_manager = GeneralLedgerManager()
    
    print("\n--- Test Account Management ---")
    # Add a new account for testing
    # Assuming account type with ID 1 exists (e.g., Assets)
    # Get an existing account type ID
    acc_types = gl_manager.accounting_data.get_account_types()
    asset_type_id = None
    if acc_types:
        for at in acc_types:
            if at['name'] == 'Assets': # Or choose another type you know exists
                asset_type_id = at['id']
                break
    
    if asset_type_id:
        print(f"Using Asset Account Type ID: {asset_type_id}")
        success, result = gl_manager.add_account("9000", "Test Expense Account", asset_type_id, description="A test account for expenses")
        if success:
            print(f"Added Test Expense Account with ID: {result}")
            test_account_id = result
        else:
            print(f"Failed to add account: {result}. Error: {gl_manager.get_last_error()}")
            test_account_id = None
            # Try to get existing test account if creation failed (e.g., if already exists from previous run)
            existing = gl_manager.db_manager.execute_query("SELECT id FROM ChartOfAccounts WHERE account_code = '9000'", fetch_one=True)
            if existing:
                test_account_id = existing['id']
                print(f"Found existing Test Expense Account with ID: {test_account_id}")

        if test_account_id:
            # Update the account
            success, message = gl_manager.update_account(test_account_id, "9000", "Updated Test Expense Account", asset_type_id, description="Updated description")
            if success:
                print(f"Updated account: {message}")
            else:
                print(f"Failed to update account: {message}. Error: {gl_manager.get_last_error()}")
            
            # Delete the account (should fail if it has transactions)
            success, message = gl_manager.delete_account(test_account_id)
            if success:
                print(f"Deleted account: {message}")
            else:
                print(f"Failed to delete account: {message}. Error: {gl_manager.get_last_error()}")
        else:
            print("Skipping account update/delete tests as test account was not created/found.")
    else:
        print("Asset account type not found, skipping account management tests.")

    print("\n--- Test Accounting Periods ---")
    today = datetime.now().strftime("%Y-%m-%d")
    next_month_start = (datetime.now().replace(day=1) + datetime.timedelta(days=32)).strftime("%Y-%m-%d") # Start of next month
    next_month_end = (datetime.strptime(next_month_start, "%Y-%m-%d").replace(day=28) + datetime.timedelta(days=4)).strftime("%Y-%m-%d") # End of next month

    # Try to add a new period
    period_name = f"Period Test {datetime.now().year}-{datetime.now().month}"
    success, period_id_or_msg = gl_manager.add_accounting_period(today, next_month_end, period_name, "Open", "Test period")
    if success:
        print(f"Added accounting period '{period_name}' with ID: {period_id_or_msg}")
        test_period_id = period_id_or_msg
    else:
        print(f"Failed to add accounting period: {period_id_or_msg}. Error: {gl_manager.get_last_error()}")
        # Attempt to find an existing open period if creation failed
        open_periods = gl_manager.get_open_accounting_periods()
        if open_periods:
            test_period_id = open_periods[0]['id']
            print(f"Using existing open period ID: {test_period_id}")
        else:
            test_period_id = None
            print("No open period available for testing.")

    if test_period_id:
        # Get period by ID
        period = gl_manager.get_accounting_period(test_period_id)
        if period:
            print(f"Fetched period: {period['name']} ({period['status']})")

        # Update period status to Closed
        success, msg = gl_manager.update_accounting_period_status(test_period_id, "Closed", updated_by_user_id=1) # Assume user_id 1
        if success:
            print(f"Updated period status: {msg}")
        else:
            print(f"Failed to update period status: {msg}. Error: {gl_manager.get_last_error()}")

        # Try to reopen (should fail if there are journal entries after end date)
        # For a full test, you'd need to add a journal entry after period_end_date.
        success, msg = gl_manager.update_accounting_period_status(test_period_id, "Open", updated_by_user_id=1)
        if success:
            print(f"Reopened period status: {msg}")
        else:
            print(f"Failed to reopen period status: {msg}. Error: {gl_manager.get_last_error()}")
    
    print("\n--- Test General Ledger Report ---")
    # Assuming there's a Cash account (account_code '11201' from database_setup_updated.py)
    cash_account = gl_manager.accounting_data.get_account_by_code('11201') 
    if cash_account:
        print(f"Fetching GL for account: {cash_account['account_name']} ({cash_account['id']})")
        # Ensure there are some journal entries for this account
        # You might need to manually add some entries or use JournalManager to add test data
        
        # Adding a dummy journal entry for testing GL report
        from modules.general_ledger.journal_manager import JournalManager
        jm = JournalManager()
        print("Adding a dummy journal entry for GL test...")
        dummy_journal_success, dummy_journal_result = jm.add_journal_entry(
            journal_date=today,
            description="Dummy entry for GL test",
            journal_items=[
                {'account_id': cash_account['id'], 'debit': 100.00, 'credit': 0.00, 'line_description': 'Cash debit'},
                {'account_id': gl_manager.accounting_data.get_account_by_code('41101')['id'], 'debit': 0.00, 'credit': 100.00, 'line_description': 'Sales credit'} # Assuming a Sales account
            ],
            created_by_user_id=1,
            is_approved=1
        )
        if dummy_journal_success:
            print(f"Dummy journal added (ID: {dummy_journal_result}).")
        else:
            print(f"Failed to add dummy journal: {dummy_journal_result}. Error: {jm.get_last_error()}")


        ledger_data = gl_manager.get_general_ledger(cash_account['id'], "2024-01-01", "2025-12-31")
        if ledger_data and ledger_data['transactions']:
            print(f"Account: {ledger_data['account_info']['account_name']}")
            print(f"Opening Balance: {ledger_data['opening_balance']:,.2f}")
            print("Transactions:")
            for entry in ledger_data['transactions']:
                print(f"  Date: {entry['date']}, Journal: {entry['journal_number']}, Desc: {entry['description']}, Debit: {entry['debit']:,.2f}, Credit: {entry['credit']:,.2f}, Balance: {entry['balance']:,.2f} ({entry['balance_type']})")
            print(f"Closing Balance: {ledger_data['closing_balance']:,.2f}")
        else:
            print(f"No ledger entries found for {cash_account['account_name']} in the period or error: {gl_manager.get_last_error()}")
    else:
        print("Cash account not found (code '11201') for GL report testing. Please check database_setup_updated.py initial data.")

    print("\n--- Test Trial Balance Report ---")
    trial_balance_date = datetime.now().strftime("%Y-%m-%d")
    trial_balance_results = gl_manager.get_trial_balance(trial_balance_date)
    if trial_balance_results:
        print(f"Trial Balance as of {trial_balance_date}:")
        total_debit_tb = 0.0
        total_credit_tb = 0.0
        for row in trial_balance_results:
            print(f"  {row['account_code']} - {row['account_name']}: Debit: {row['debit_balance']:,.2f}, Credit: {row['credit_balance']:,.2f}")
            total_debit_tb += row['debit_balance']
            total_credit_tb += row['credit_balance']
        print(f"\nTotal Debit Balance: {total_debit_tb:,.2f}")
        print(f"Total Credit Balance: {total_credit_tb:,.2f}")
        if abs(total_debit_tb - total_credit_tb) < 0.01:
            print("Trial Balance is balanced!")
        else:
            print(f"Trial Balance IS NOT BALANCED! Difference: {total_debit_tb - total_credit_tb:,.2f}")
            print(f"Error: {gl_manager.get_last_error()}")
    else:
        print(f"No trial balance data found or error: {gl_manager.get_last_error()}")