# modules/general_ledger/journal_manager.py

import os
import sys
from datetime import datetime

# --- Adjust sys.path to allow imports from the project root ---
CURRENT_FILE_PATH = os.path.abspath(__file__)
JOURNAL_MANAGER_MODULE_DIR = os.path.dirname(CURRENT_FILE_PATH)  # .../modules/general_ledger
MODULES_DIR = os.path.dirname(JOURNAL_MANAGER_MODULE_DIR)        # .../modules
PROJECT_ROOT_DIR = os.path.dirname(MODULES_DIR)                   # .../accounting_system

if PROJECT_ROOT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_ROOT_DIR)
    print(f"JOURNAL_MANAGER: Added to sys.path: {PROJECT_ROOT_DIR}")
# --- End of sys.path adjustment ---
from core.activity_logger import ActivityLogger
from core.db_manager import DBManager
from core.accounting_data import AccountingData # لكي نتمكن من الوصول لبيانات الحسابات (مثل النوع والرصيد الطبيعي)
from modules.general_ledger.gl_manager import GeneralLedgerManager
class JournalManager:
    def __init__(self, gl_manager, db_manager=None):
        # استخدم الكائن الممرر إذا كان موجودًا، وإلا قم بإنشاء واحد جديد
        self.db_manager = db_manager if db_manager else DBManager()
        
        # قم بإسناد قيمة gl_manager مباشرة بدون استدعائها
        self.gl_manager = gl_manager
        
        # بقية الكود
        self.accounting_data = AccountingData()
        self.activity_logger = ActivityLogger()
        self._last_error = None

    def _set_error(self, message):
        """Internal helper to set the last error message."""
        self._last_error = message
        if message:
            print(f"JournalManager Error: {message}")

    def get_last_error(self):
        """Retrieves the last error message and clears it."""
        error = self._last_error
        self._last_error = None
        return error
    
   
 

    def _get_next_voucher_number(self, prefix: str):
        """
        Generates the next sequential voucher number based on a prefix (e.g., 'JV').
        """
        table_name = "Journals"
        number_column = "journal_number"
        
        query = f"SELECT {number_column} FROM {table_name} WHERE {number_column} LIKE ? ORDER BY {number_column} DESC LIMIT 1"
        
        # This query should run outside any ongoing transaction to get the latest saved number
        last_number_row = self.db_manager.execute_query(
            query, 
            (f"{prefix}-%",), 
            fetch_one=True, 
            is_transaction_part=False # <<< مهم جداً: لضمان الحصول على آخر رقم محفوظ فعلياً
        )
        
        last_number = 0
        if last_number_row and last_number_row[number_column]:
            last_number_str = last_number_row[number_column]
            try:
                # Assuming format JV-YYYYMMDD-NNNN or JV-NNNNN
                last_number = int(last_number_str.split('-')[-1])
            except (ValueError, IndexError):
                last_number = 0
        
        next_number = last_number + 1
        
        # يمكنك تعديل التنسيق هنا كما تشاء
        # تنسيق بسيط:
        return f"{prefix}-{next_number:05d}"

    # في ملف: modules/general_ledger/journal_manager.py

    def add_journal_entry(self, journal_date, description, journal_items,
                          created_by_user_id,
                          source_document_id=None, source_document_type=None
                          ):
        self._set_error(None)
        if not journal_items:
            self._set_error("Journal entry must have at least one item.")
            return False, "يجب أن يحتوي قيد اليومية على بند واحد على الأقل."

        total_debit = sum(item.get('debit', 0) for item in journal_items)
        total_credit = sum(item.get('credit', 0) for item in journal_items)

        if abs(total_debit - total_credit) > 0.001:
            self._set_error(f"Debit ({total_debit}) does not equal Credit ({total_credit}).")
            return False, "المدين لا يساوي الدائن."

        try:
            # --- بداية التصحيح ---
            # تفعيل السطر التالي لبدء المعاملة
            self.db_manager.begin_transaction()
            # --- نهاية التصحيح ---

            today_str = datetime.now().strftime("%Y%m%d")
            count_query = "SELECT COUNT(*) FROM Journals WHERE journal_date = ?"
            # تمرير is_transaction_part=True
            daily_count_result = self.db_manager.execute_query(count_query, (journal_date,), fetch_one=True, is_transaction_part=True)
            daily_count = daily_count_result['COUNT(*)'] if daily_count_result else 0
            journal_number = f"JE-{journal_date.replace('-', '')}-{daily_count + 1:04d}"

            entry_query = """
                INSERT INTO Journals (
                    journal_date, description, journal_number,
                    source_document_type, source_document_id, created_at, created_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            params = (journal_date, description, journal_number,
                     source_document_type, source_document_id, current_timestamp, created_by_user_id)
            journal_entry_id = self.db_manager.execute_query(
                entry_query,
                params,
                is_transaction_part=True
            )

            if not journal_entry_id:
                # --- بداية التصحيح ---
                # تفعيل السطر التالي للتراجع عن المعاملة عند الفشل
                self.db_manager.rollback_transaction()
                # --- نهاية التصحيح ---
                self._set_error("Failed to add journal entry header.")
                return False, "فشل في إضافة رأس قيد اليومية."

            item_query = """
                INSERT INTO JournalEntryLines (journal_id, account_id, debit_amount, credit_amount, description)
                VALUES (?, ?, ?, ?, ?)
            """
            for item in journal_items:
                account_id = item.get('account_id')
                debit_val = item.get('debit', 0)
                credit_val = item.get('credit', 0)
                item_description = item.get('line_description')

                account = self.accounting_data.get_account_by_id(account_id)
                if not account:
                    # --- بداية التصحيح ---
                    self.db_manager.rollback_transaction()
                    # --- نهاية التصحيح ---
                    self._set_error(f"Invalid account ID: {account_id}")
                    return False, f"معرف الحساب غير صالح: {account_id}"

                item_inserted_id = self.db_manager.execute_query(
                    item_query,
                    (journal_entry_id, account_id, debit_val, credit_val, item_description),
                    is_transaction_part=True
                )
                if not item_inserted_id:
                    # --- بداية التصحيح ---
                    self.db_manager.rollback_transaction()
                    # --- نهاية التصحيح ---
                    self._set_error(f"Failed to add journal line for account ID {account_id}.")
                    return False, f"فشل في إضافة بند قيد للحساب ID: {account_id}"

            # --- بداية التصحيح ---
            # تفعيل السطر التالي لحفظ المعاملة بعد نجاح كل العمليات
            self.db_manager.commit_transaction()
            # --- نهاية التصحيح ---

            self.activity_logger.log_activity(
                user_id=created_by_user_id,
                activity_type="JOURNAL_CREATED",
                record_id=journal_entry_id,
                table_name="Journals",
                details={"description": description, "total": total_debit}
            )
            return True, journal_entry_id

        except Exception as e:
            # --- بداية التصحيح ---
            # تفعيل السطر التالي للتراجع عن المعاملة في حال حدوث أي خطأ غير متوقع
            self.db_manager.rollback_transaction()
            # --- نهاية التصحيح ---
            self._set_error(f"Error adding journal entry: {e}")
            import traceback
            print(traceback.format_exc())
            raise
        
    def update_journal_entry(self, journal_entry_id, journal_date, description, journal_items,
                             modified_by_user_id,
                             source_document_id=None, source_document_type=None
                             ):
        """
        Updates an existing journal entry and its items.
        Ensures debit equals credit.
        """
        self._set_error(None)

        original_entry = self.get_journal_entry_by_id(journal_entry_id)
        if not original_entry:
            self._set_error(f"Journal entry with ID {journal_entry_id} not found.")
            return False, "القيد المراد تعديله غير موجود."
        
        if original_entry.get('is_posted'):
            self._set_error(f"Journal entry with ID {journal_entry_id} is posted and cannot be modified.")
            return False, "لا يمكن تعديل قيد تم ترحيله."

        if original_entry.get('is_reversed'):
            self._set_error(f"Journal entry with ID {journal_entry_id} is reversed and cannot be modified.")
            return False, "لا يمكن تعديل قيد تم عكسه."

        total_debit = sum(item.get('debit', 0) for item in journal_items)
        total_credit = sum(item.get('credit', 0) for item in journal_items)

        if abs(total_debit - total_credit) > 0.001:
            self._set_error(f"Debit ({total_debit}) does not equal Credit ({total_credit}).")
            return False, "المدين لا يساوي الدائن."
            
        try:
            # --- الخطوة 1: بدء المعاملة ---
            self.db_manager.begin_transaction()

            # --- الخطوة 2: تحديث رأس القيد ---
            entry_update_query = """
                UPDATE Journals SET
                    journal_date = ?, description = ?,
                    source_document_id = ?, source_document_type = ?,
                    updated_at = ?, updated_by_user_id = ?
                WHERE id = ?
            """
            current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            params = (
                journal_date, description,
                source_document_id, source_document_type,
                current_timestamp, modified_by_user_id,
                journal_entry_id
            )
            self.db_manager.execute_query(entry_update_query, params, is_transaction_part=True)
            
            # --- الخطوة 3: حذف البنود القديمة ---
            delete_items_query = "DELETE FROM JournalEntryLines WHERE journal_id = ?"
            self.db_manager.execute_query(delete_items_query, (journal_entry_id,), is_transaction_part=True)

            # --- الخطوة 4: إضافة البنود الجديدة ---
            item_insert_query = """
                INSERT INTO JournalEntryLines (journal_id, account_id, debit_amount, credit_amount, description)
                VALUES (?, ?, ?, ?, ?)
            """
            for item in journal_items:
                account_id = item.get('account_id')
                debit_val = item.get('debit', 0)
                credit_val = item.get('credit', 0)
                item_description = item.get('line_description')

                item_inserted_id = self.db_manager.execute_query(
                    item_insert_query,
                    (journal_entry_id, account_id, debit_val, credit_val, item_description),
                    is_transaction_part=True
                )
                if not item_inserted_id:
                    # إذا فشلت إضافة أي بند، تراجع عن كل شيء
                    self.db_manager.rollback_transaction()
                    self._set_error(f"Failed to update journal line for account ID {account_id}.")
                    return False, f"فشل في تحديث بند قيد للحساب ID: {account_id}"

            # --- الخطوة 5: حفظ كل التغييرات ---
            # تم نقلها من داخل الحلقة إلى هنا
            self.db_manager.commit_transaction()
            
            self.activity_logger.log_activity(
                user_id=modified_by_user_id,
                activity_type="JOURNAL_UPDATED",
                record_id=journal_entry_id,
                table_name="Journals",
                details={"description": description}
            )
            return True, journal_entry_id
        
        except Exception as e:
            # --- الخطوة 6: التراجع في حال حدوث أي خطأ ---
            self.db_manager.rollback_transaction()
            self._set_error(f"Error updating journal entry: {e}")
            import traceback
            print(traceback.format_exc())
            return False, f"حدث خطأ أثناء تحديث قيد اليومية: {e}"
    # في ملف: modules/general_ledger/journal_manager.py

    def get_journal_entry_by_id(self, journal_id):
        """
        Retrieves a single journal entry and its lines by ID using the DBManager's execute_query.
        Returns a dictionary containing journal details and a list of line items,
        or None if the journal entry is not found.
        """
        self._set_error(None)  # مسح أي خطأ سابق

        try:
            # جلب بيانات رأس القيد باستخدام execute_query
            query_journal = """
            SELECT
                j.id, j.journal_number, j.journal_date, j.description,
                j.source_document_type, j.source_document_id, j.accounting_period_id,
                j.is_posted, j.posted_by_user_id, j.posted_at,
                j.created_by_user_id, j.created_at, j.updated_at,
                COALESCE(u_created.username, 'N/A') AS created_by_username,
                COALESCE(u_posted.username, 'N/A') AS posted_by_username,
                j.is_reversed, j.reversed_by_journal_id
            FROM Journals AS j
            LEFT JOIN Users AS u_created ON j.created_by_user_id = u_created.id
            LEFT JOIN Users AS u_posted ON j.posted_by_user_id = u_posted.id
            WHERE j.id = ?;
            """
            journal_header = self.db_manager.execute_query(query_journal, (journal_id,), fetch_one=True)

            if not journal_header:
                self._set_error(f"Journal entry with ID {journal_id} not found.")
                return None

            journal_data = dict(journal_header)

            # جلب بنود القيد باستخدام execute_query
            query_lines = """
            SELECT
                jel.id, jel.journal_id, jel.account_id, jel.debit_amount,
                jel.credit_amount, jel.description,
                coa.account_name, coa.account_code, coa.account_type_id
            FROM JournalEntryLines AS jel
            JOIN ChartOfAccounts AS coa ON jel.account_id = coa.id
            WHERE jel.journal_id = ?;
            """
            journal_lines = self.db_manager.execute_query(query_lines, (journal_id,), fetch_all=True)

            # تحويل النتائج إلى قائمة من القواميس وإضافتها لبيانات القيد
            journal_data['items'] = [dict(line) for line in journal_lines] if journal_lines else []
            
            return journal_data

        except Exception as e:
            self._set_error(f"Error retrieving journal entry by ID {journal_id}: {e}")
            import traceback
            print(traceback.format_exc())
            return None
        # لا حاجة لـ finally لإغلاق الاتصال، لأن execute_query يقوم بذلك

    def reverse_journal_entry(self, original_journal_id, reversal_user_id, reversal_description_suffix="(عكس قيد)"):
        self._set_error(None)
        # get_journal_entry_by_id لا يحتاج لإدارة معاملات خارجية
        original_entry = self.get_journal_entry_by_id(original_journal_id)
        if not original_entry:
            # self._set_error تم تعيينها داخل get_journal_entry_by_id إذا فشلت
            return False, self.get_last_error() or f"Original journal entry with ID {original_journal_id} not found."

        if original_entry['is_reversed']:
            self._set_error(f"Journal entry with ID {original_journal_id} is already marked as reversed.")
            return False, "القيد المحدد تم عكسه بالفعل."
        
        # لا يمكن عكس قيد غير معتمد (حسب منطق العمل، قد يختلف)
        if not original_entry['is_approved']:
            self._set_error(f"Journal entry with ID {original_journal_id} is not approved and cannot be reversed yet.")
            return False, "لا يمكن عكس قيد غير معتمد. يرجى اعتماده أولاً."

        try:
            self.db_manager.begin_transaction() # *** بدء المعاملة ***

            reversal_items = []
            for item in original_entry['items']:
                reversal_items.append({
                    'account_id': item['account_id'],
                    'debit': item['credit'],
                    'credit': item['debit'],
                    'line_description': f"{item['line_description'] or ''} {reversal_description_suffix}".strip()
                })

            reversal_description = f"{original_entry['description'] or ''} {reversal_description_suffix} (القيد الأصلي: {original_entry['journal_number']})".strip()
            reversal_entry_date = datetime.now().strftime("%Y-%m-%d")

            # *** add_journal_entry سيدير معاملته الداخلية، وهذا خطأ إذا كنا داخل معاملة أكبر. ***
            # *** الحل: يجب أن يكون add_journal_entry قادراً على المشاركة في معاملة قائمة. ***
            # *** حالياً، add_journal_entry يبدأ وينهي معاملته الخاصة. هذا يتطلب تعديل add_journal_entry ***
            # *** أو إنشاء دالة مساعدة لإضافة القيد لا تدير المعاملات بنفسها. ***
            # *** للتبسيط الآن، سنجعل add_journal_entry يشارك في المعاملة إذا مُرر له ذلك. ***
            # *** لقد عدلت add_journal_entry أعلاه ليكون أكثر مرونة، ولكن هذا الاستدعاء يحتاج لمراجعة. ***
            # *** بما أن add_journal_entry الآن تم تعديله ليكون أكثر مرونة، يمكننا الاعتماد على ذلك. ***
            # *** ولكن يجب التأكد من أن استدعاء _get_transaction_type_id داخل add_journal_entry ***
            # *** و execute_query يتم مع is_transaction_part=True ***

            # بما أننا بدأنا معاملة هنا، يجب أن تكون كل العمليات اللاحقة جزءًا منها.
            # هذا يعني أن add_journal_entry يجب ألا يبدأ/ينهي معاملته الخاصة إذا كان جزءًا من معاملة أكبر.
            # الطريقة الأسهل هي تعديل add_journal_entry لقبول معامل is_outer_transaction_managed.
            # ولكن للتصحيح السريع، سنفترض أن add_journal_entry يستخدم is_transaction_part=True لكل استدعاءاته الداخلية
            # إذا لم يبدأ هو المعاملة. هذا يتطلب تعديل add_journal_entry كما فعلنا.

            # سنقوم بتعديل منطق add_journal_entry ليكون أكثر ذكاءً أو نضيف دالة "_add_journal_entry_internal"
            # التي لا تدير المعاملات.
            #
            # للخروج من هذا التعقيد حاليًا: سنقوم بإجراء عمليات الإضافة يدويًا هنا ضمن المعاملة الحالية.

         
            today_str_rev = datetime.now().strftime("%Y%m%d")
            count_query_rev = "SELECT COUNT(*) FROM Journals WHERE journal_date = ?"
            daily_count_rev_result = self.db_manager.execute_query(count_query_rev, (reversal_entry_date,), fetch_one=True, is_transaction_part=True)
            daily_count_rev = daily_count_rev_result['COUNT(*)'] if daily_count_rev_result else 0
            journal_number_rev = f"JE-{reversal_entry_date.replace('-', '')}-{daily_count_rev + 1:04d}"

            entry_query_rev = """
                INSERT INTO Journals (
                    journal_date, description, journal_number, 
                    source_document_id, source_document_type, created_at, created_by_user_id
                    
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            current_timestamp_rev = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            # قيود العكس عادة تعتمد تلقائياً
            reversal_journal_id = self.db_manager.execute_query(
                entry_query_rev,
                (reversal_entry_date, reversal_description, journal_number_rev,
                 original_journal_id, "Reversed Journal Entry", current_timestamp_rev, reversal_user_id,
                 1, reversal_user_id, current_timestamp_rev),
                is_transaction_part=True
            )

            if not reversal_journal_id:
                self.db_manager.rollback_transaction()
                self._set_error("Failed to create reversal journal entry header.")
                return False, "فشل في إضافة رأس قيد العكس."

            item_query_rev = """
                INSERT INTO JournalEntryLines (journal_id, account_id, debit_amount, credit_amount, description)
                VALUES (?, ?, ?, ?, ?)
            """ # تعديل اسم الجدول والحقول
            for item in reversal_items: # reversal_items تحتوي على 'debit', 'credit', 'line_description'
                item_inserted_rev = self.db_manager.execute_query(
                    item_query_rev,
                    (reversal_journal_id, item['account_id'], item['debit'], item['credit'], item['line_description']), # التعيين هنا صحيح
                    is_transaction_part=True
                )
                if not item_inserted_rev:
                    self.db_manager.rollback_transaction()
                    self._set_error(f"Failed to add reversal journal line for account ID {item['account_id']}.")
                    return False, f"فشل في إضافة بند قيد عكسي للحساب ID: {item['account_id']}"

            # Update the original entry
            update_original_query = """
                UPDATE Journals
                SET is_reversed = 1, reversed_by_journal_id = ?, reversed_at = ?
                WHERE id = ? AND is_reversed = 0 
            """ # добавлено AND is_reversed = 0 для идемпотентности
            current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            update_success = self.db_manager.execute_query(
                update_original_query,
                (reversal_journal_id, current_timestamp, original_journal_id),
                is_transaction_part=True # يتوقع أن يرجع عدد الصفوف المحدثة، أو لا شيء عند الفشل
            )
            # execute_query يرجع lastrowid للإدراج، أو عدد الصفوف لـ UPDATE/DELETE إذا كان cursor.rowcount متاحاً ومُرجعاً.
            # سنعتبر أن عدم حدوث خطأ يعني نجاح التحديث هنا.

            self.db_manager.commit_transaction() # *** إتمام المعاملة ***
            return True, reversal_journal_id

        except Exception as e:
            self.db_manager.rollback_transaction() # *** التراجع عن المعاملة ***
            self._set_error(f"Error reversing journal entry: {e}")
            import traceback
            print(traceback.format_exc())
            return False, f"حدث خطأ أثناء عكس قيد اليومية: {e}"
        
    def get_journal_entries(self, filters=None):
        """
        [مُصحح] يجلب قيود اليومية مع بناء الاستعلام بشكل صحيح.
        """
        self._set_error(None)
        
        # --- بداية التصحيح: إزالة ORDER BY من الاستعلام الأساسي ---
        base_query = """
            SELECT DISTINCT 
                je.id, je.journal_date, je.description, je.journal_number, 
                je.is_posted, je.is_reversed, u.username AS created_by_username,
                je.source_document_type,
                je.source_document_id
            FROM Journals je
            LEFT JOIN Users u ON je.created_by_user_id = u.id
            LEFT JOIN JournalEntryLines jel ON je.id = jel.journal_id
        """
        # --- نهاية التصحيح ---

        conditions = []
        params = []
        filters = filters or {}

        # الفلاتر الحالية تبقى كما هي
        if filters.get('from_date'):
            conditions.append("je.journal_date >= ?")
            params.append(filters['from_date'])
        if filters.get('to_date'):
            conditions.append("je.journal_date <= ?")
            params.append(filters['to_date'])
        if filters.get('account_id'):
            conditions.append("jel.account_id = ?")
            params.append(filters['account_id'])
        if filters.get('description_keyword'):
            keyword = f"%{filters['description_keyword']}%"
            conditions.append("(je.description LIKE ? OR jel.description LIKE ?)")
            params.extend([keyword, keyword])
        if filters.get('journal_number'):
            conditions.append("je.journal_number LIKE ?")
            params.append(f"%{filters['journal_number']}%")
        if filters.get('is_posted') is not None:
            conditions.append("je.is_posted = ?")
            params.append(int(filters['is_posted']))
        if filters.get('is_reversed') is not None:
            conditions.append("je.is_reversed = ?")
            params.append(int(filters['is_reversed']))
    
        # دعم الفلترة حسب قائمة من المصادر
        source_types = filters.get('source_document_types')
        if source_types and isinstance(source_types, list):
            if all(isinstance(s, str) for s in source_types):
                placeholders = ','.join('?' for _ in source_types)
                conditions.append(f"je.source_document_type IN ({placeholders})")
                params.extend(source_types)

        if conditions:
            base_query += " WHERE " + " AND ".join(conditions)
        
        # --- بداية التصحيح: إضافة ORDER BY في نهاية الاستعلام ---
        base_query += " ORDER BY je.journal_date DESC, je.id DESC"
        # --- نهاية التصحيح ---

        try:
            # طباعة الاستعلام النهائي والمعاملات للتحقق (اختياري للتشخيص)
            print("Final Query:", base_query)
            print("Params:", tuple(params))
            return self.db_manager.execute_query(base_query, tuple(params), fetch_all=True)
        except Exception as e:
            self._set_error(f"Error fetching journal entries: {e}")
            import traceback
            traceback.print_exc()
            return []
        
    # (أضف هذه الدالة داخل كلاس JournalManager في ملف journal_manager.py)

    def get_journal_total(self, journal_id: int) -> float:
        """
        [جديد] يحسب ويعيد إجمالي الجانب المدين (أو الدائن) لقيد معين.
        """
        self._set_error(None)
        query = "SELECT SUM(debit_amount) FROM JournalEntryLines WHERE journal_id = ?"
        
        try:
            result = self.db_manager.execute_query(query, (journal_id,), fetch_one=True)
            # إذا كان هناك نتيجة والرقم ليس None، قم بإعادته. وإلا أعد 0.0
            if result and result[0] is not None:
                return float(result[0])
            return 0.0
        except Exception as e:
            self._set_error(f"Error calculating journal total for ID {journal_id}: {e}")
            return 0.0
            

   

    
    def reverse_journal_entry(self, original_journal_id, reversal_user_id, reversal_description_suffix="(عكس قيد)"):
        self._set_error(None)
        original_entry = self.get_journal_entry_by_id(original_journal_id)
        if not original_entry: return False, self.get_last_error() or "القيد الأصلي غير موجود."
        if original_entry['is_reversed']: return False, "القيد تم عكسه بالفعل."
        if not original_entry['is_posted']: return False, "لا يمكن عكس قيد غير مرحّل."

        try:
            self.db_manager.begin_transaction()

            reversal_items = [{
                'account_id': item['account_id'],
                'debit': item['credit_amount'],
                'credit': item['debit_amount'],
                'line_description': f"{item.get('description','')} {reversal_description_suffix}".strip()
            } for item in original_entry['items']]

            reversal_desc = f"{original_entry['description']} {reversal_description_suffix}"
            reversal_date = datetime.now().strftime("%Y-%m-%d")

            success, new_journal_id = self.add_journal_entry(
                journal_date=reversal_date,
                description=reversal_desc,
                journal_items=reversal_items,
                created_by_user_id=reversal_user_id,
                source_document_id=original_journal_id,
                source_document_type="Reversed Journal"
            )

            if not success:
                raise Exception("فشل إنشاء قيد العكس.")
            
            update_original_query = "UPDATE Journals SET is_reversed = 1, reversed_by_journal_id = ?, reversed_at = ? WHERE id = ?"
            current_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.db_manager.execute_query(update_original_query, (new_journal_id, current_ts, original_journal_id), is_transaction_part=True)
            
            # Post the new reversal entry automatically
            self.post_journal_entry(new_journal_id, reversal_user_id)

            self.db_manager.commit_transaction()
            return True, new_journal_id
        except Exception as e:
            if self.db_manager.transaction_level: self.db_manager.rollback_transaction()
            self._set_error(str(e))
            return False, str(e)
    # --- نهاية التصحيح ---
    # استبدل دالة approve_journal_entry بالكامل
    def post_journal_entry(self, entry_id, user_id):
        self._set_error(None)
        # ... (نفس الكود للتحقق من أن القيد غير مرحل أو معكوس)

        # التحقق من أن تاريخ القيد يقع في فترة مفتوحة
        entry = self.get_journal_entry_by_id(entry_id)
        period = self.gl_manager.get_accounting_period_by_date(entry['journal_date'])
        if not period or period['status'] != 'Open':
            self._set_error("لا يمكن ترحيل قيد في فترة مغلقة.")
            return False, "لا يمكن ترحيل قيد في فترة مغلقة."

        query = """
            UPDATE Journals
            SET is_posted = 1, posted_by_user_id = ?, posted_at = ?
            WHERE id = ? AND is_posted = 0
        """
        current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            self.db_manager.execute_query(query, (user_id, current_timestamp, entry_id))
            self.activity_logger.log_activity(
                user_id=user_id,
                activity_type="JOURNAL_POSTED",
                record_id=entry_id,
                table_name="Journals"
            )
            return True, "تم ترحيل القيد بنجاح."
        except Exception as e:
        # ... (معالجة الخطأ)            self._set_error(f"Database error approving journal entry: {e}")
            import traceback
            print(traceback.format_exc())
            return False, f"حدث خطأ في قاعدة البيانات أثناء اعتماد القيد: {e}"

    


# --- مثال بسيط للاختبار المباشر لـ JournalManager ---
if __name__ == '__main__':
    print("Running JournalManager direct test...")
    import os
    import sys
    from core.database_setup_updated import DATABASE_NAME, setup_database
    from core.session_manager import SessionManager
    from core.auth_manager import AuthManager

    # Ensure database is set up
    if not os.path.exists(DATABASE_NAME):
        print(f"Database not found at {DATABASE_NAME}. Running setup...")
        setup_database()
    else:
        print(f"Database found at {DATABASE_NAME}. (Assuming setup_database() was run previously)")

    journal_manager = JournalManager()
    
    # Simulate a logged-in user
    test_user_id = 1
    # Ensure user 1 exists and has permissions. `database_setup_updated.py` creates default admin user (id=1).
    SessionManager.login(user_id=test_user_id, username="admin_test", full_name="Test Administrator", 
                         roles_details=[{"role_name": "Admin", "permissions": ["gl.journal.manage", "gl.journal.view", "gl.journal.approve"]}])

    # Get some accounts for testing
    acc_data = AccountingData()
    cash_account = acc_data.get_account_by_code("112001") # صندوق رئيسي (افتراضي)
    bank_account = acc_data.get_account_by_code("111001") # بنك رئيسي (افتراضي)
    expenses_account = acc_data.get_account_by_code("501001") # مصروفات عامة (افتراضي)
    revenue_account = acc_data.get_account_by_code("401001") # إيرادات مبيعات (افتراضي)

    if not all([cash_account, bank_account, expenses_account, revenue_account]):
        print("\nERROR: Required accounts (Cash, Bank, Expenses, Revenue) not found in ChartOfAccounts.")
        print("Please ensure database_setup_updated.py has inserted initial COA data correctly.")
        sys.exit(1)
    
    print("\n--- Testing add_journal_entry (Simple Expense) ---")
    entry_date_1 = datetime.now().strftime("%Y-%m-%d")
    journal_items_1 = [
        {'account_id': expenses_account['id'], 'debit': 150.0, 'credit': 0.0, 'line_description': 'Purchase office supplies'},
        {'account_id': cash_account['id'], 'debit': 0.0, 'credit': 150.0, 'line_description': 'Payment for office supplies'}
    ]
    success, result = journal_manager.add_journal_entry(
        journal_date=entry_date_1,
        description="Office supplies purchase",
        journal_items=journal_items_1,
        created_by_user_id=test_user_id,
        transaction_type_name="Purchase" # Example transaction type
    )
    if success:
        print(f"Successfully added journal entry. ID: {result}")
        entry_id_1 = result
    else:
        print(f"Failed to add journal entry: {result}")
        print(f"Last error: {journal_manager.get_last_error()}")
        entry_id_1 = None

    print("\n--- Testing add_journal_entry (Bank Transfer) ---")
    entry_date_2 = datetime.now().strftime("%Y-%m-%d")
    journal_items_2 = [
        {'account_id': bank_account['id'], 'debit': 500.0, 'credit': 0.0, 'line_description': 'Deposit from cash'},
        {'account_id': cash_account['id'], 'debit': 0.0, 'credit': 500.0, 'line_description': 'Withdrawal for bank deposit'}
    ]
    success, result = journal_manager.add_journal_entry(
        journal_date=entry_date_2,
        description="Cash to Bank Transfer",
        journal_items=journal_items_2,
        created_by_user_id=test_user_id,
        transaction_type_name="Bank Transfer",
        source_document_id=999, # Example reference ID
        source_document_type="Transfer"
    )
    if success:
        print(f"Successfully added bank transfer journal entry. ID: {result}")
        entry_id_2 = result
    else:
        print(f"Failed to add bank transfer journal entry: {result}")
        print(f"Last error: {journal_manager.get_last_error()}")
        entry_id_2 = None

    print("\n--- Testing get_journal_entry_by_id ---")
    if entry_id_1:
        retrieved_entry = journal_manager.get_journal_entry_by_id(entry_id_1)
        if retrieved_entry:
            print(f"Retrieved Entry {entry_id_1}:")
            print(f"  Description: {retrieved_entry['description']}")
            print(f"  Journal Number: {retrieved_entry['journal_number']}")
            print(f"  Transaction Type: {retrieved_entry['transaction_type_name']}")
            print("  Items:")
            for item in retrieved_entry['items']:
                print(f"    - {item['account_name']}: Debit={item['debit']}, Credit={item['credit']}")
        else:
            print(f"Failed to retrieve entry {entry_id_1}.")
            print(f"Last error: {journal_manager.get_last_error()}")

    print("\n--- Testing get_journal_entries (All) ---")
    all_entries = journal_manager.get_journal_entries()
    if all_entries:
        print(f"Total entries found: {len(all_entries)}")
        for i, entry in enumerate(all_entries[:3]): # Print first 3 for brevity
            print(f"  Entry {i+1}: ID={entry['id']}, Date={entry['journal_date']}, Desc={entry['description']}, Type={entry['transaction_type_name']}")
    else:
        print("No journal entries found.")

    print("\n--- Testing get_journal_entries (Filtered by date and transaction type) ---")
    filters = {
        'from_date': (datetime.now() - datetime.timedelta(days=1)).strftime("%Y-%m-%d"),
        'to_date': datetime.now().strftime("%Y-%m-%d"),
        'transaction_type_name': "Bank Transfer"
    }
    filtered_entries = journal_manager.get_journal_entries(filters)
    if filtered_entries:
        print(f"Filtered entries (Bank Transfer): {len(filtered_entries)}")
        for entry in filtered_entries:
            print(f"  ID={entry['id']}, Date={entry['journal_date']}, Desc={entry['description']}")
    else:
        print("No filtered entries found for 'Bank Transfer'.")
    
    print("\n--- Testing approve_journal_entry ---")
    if entry_id_1:
        success, msg = journal_manager.approve_journal_entry(entry_id_1, test_user_id)
        print(f"Approval for entry {entry_id_1}: {msg}")
        if success:
            approved_entry = journal_manager.get_journal_entry_by_id(entry_id_1)
            print(f"Entry {entry_id_1} is_approved: {approved_entry['is_approved']}")
    else:
        print("Cannot test approval, entry_id_1 not created.")


    print("\n--- Testing reverse_journal_entry ---")
    if entry_id_1 and not journal_manager.get_journal_entry_by_id(entry_id_1)['is_reversed']: # Only reverse if not already reversed
        success, reversal_id = journal_manager.reverse_journal_entry(entry_id_1, test_user_id)
        if success:
            print(f"Successfully reversed entry {entry_id_1}. New reversal entry ID: {reversal_id}")
            # Verify original is marked as reversed
            original_entry_after_reversal = journal_manager.get_journal_entry_by_id(entry_id_1)
            print(f"Original entry {entry_id_1} is_reversed: {original_entry_after_reversal['is_reversed']}")
            print(f"Original entry {entry_id_1} reversed_by_journal_id: {original_entry_after_reversal['reversed_by_journal_id']}")
            # Verify reversal entry exists
            reversal_entry = journal_manager.get_journal_entry_by_id(reversal_id)
            if reversal_entry:
                print(f"Reversal Entry {reversal_id} Details:")
                print(f"  Description: {reversal_entry['description']}")
                print("  Items:")
                for item in reversal_entry['items']:
                    print(f"    - {item['account_name']}: Debit={item['debit']}, Credit={item['credit']}")
        else:
            print(f"Failed to reverse journal entry {entry_id_1}: {reversal_id}")
            print(f"Last error: {journal_manager.get_last_error()}")
    else:
        print("Cannot test reversal for entry_id_1 (not created or already reversed).")
    
    print("\n--- Testing get_transaction_types ---")
    trans_types = journal_manager.get_transaction_types()
    if trans_types:
        print("Transaction Types:")
        for tt in trans_types:
            print(f"- {tt['type_name']} (ID: {tt['id']})")
    else:
        print("No transaction types found or error occurred.")
        print(f"Last error: {journal_manager.get_last_error()}")

    print("\nJournalManager direct test completed.")