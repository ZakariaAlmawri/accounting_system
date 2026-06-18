# modules/accounting/accounting_manager.py
from core.db_manager import DBManager
from datetime import date, datetime
import sqlite3
import json
from decimal import Decimal, InvalidOperation
from typing import Optional, List, Dict, Any,Tuple
from core.activity_logger import ActivityLogger

class AccountingManager:
    def __init__(self, db_manager: DBManager = None):
        """
        Initializes the AccountingManager.

        Args:
            db_manager (DBManager, optional): An instance of DBManager. 
                                              If None, a new one is created.
                                              This allows sharing a single DB connection.
        """
        self.db_manager = db_manager if db_manager is not None else DBManager()
        self.activity_logger = ActivityLogger()
        # نفترض وجود هذه الدالة في ItemManager، يمكن نقلها إلى مدير مشترك لاحقاً
        from modules.inventory.item_manager import ItemManager 
        self.item_manager = ItemManager()

    # ** FIX END **
    
    def _log_activity(self, user_id: Optional[int], activity_type: str, table_name: Optional[str] = None, record_id: Optional[int] = None, details: Optional[Dict[str, Any]] = None):
        """Helper function to log user activity."""
        try:
            # Ensure user_id is None if not logged in, or a valid int
            log_user_id = user_id if user_id is not None else None

            details_json = json.dumps(details) if details is not None else None
            query = """
                INSERT INTO AuditLog (user_id, activity_type, table_name, record_id, details)
                VALUES (?, ?, ?, ?, ?)
            """
            # Pass log_user_id which can be None
            # Using is_transaction_part=False here to make log independent of main transaction
            self.db_manager.execute_query(query, (log_user_id, activity_type, table_name, record_id, details_json))
        except Exception as e:
            # Log the error but don't stop the main process
            print(f"Error logging activity: {e}")



    def _get_next_voucher_number(self, prefix: str) -> str:
        """
        (النسخة المصححة والمحسنة)
        تولد رقم القيد/السند التالي بشكل تسلسلي مضمون.
        """
        table_name = None
        number_column = None
        # تحديد الجدول والعمود بناءً على النوع
        if prefix == "RV": table_name, number_column = "ReceiptVouchers", "voucher_number"
        elif prefix == "PV": table_name, number_column = "PaymentVouchers", "voucher_number"
        elif prefix == "JV": table_name, number_column = "Journals", "journal_number"
        else: raise ValueError(f"Unknown voucher prefix: {prefix}")

        # استعلام لجلب أعلى قيمة رقمية موجودة في الجدول بأكمله
        # نستخدم CAST(... AS INTEGER) للتأكد من المقارنة الرقمية الصحيحة
        query = f"SELECT MAX(CAST({number_column} AS INTEGER)) FROM {table_name}"
        
        max_number_row = self.db_manager.execute_query(query, fetch_one=True, is_transaction_part=False)
        
        last_id = 0
        if max_number_row and max_number_row[0] is not None:
            try:
                # الرقم الأعلى الموجود فعلياً
                last_id = int(max_number_row[0])
            except (ValueError, TypeError):
                # كقيمة احتياطية في حال وجود قيم غير رقمية، نعتمد على عدد الصفوف
                count_query = f"SELECT COUNT(id) FROM {table_name}"
                count_row = self.db_manager.execute_query(count_query, fetch_one=True)
                last_id = count_row[0] if count_row else 0
                
        # الرقم التالي هو الرقم الأعلى + 1
        next_id = last_id + 1
        
        # إرجاع الرقم كسلسلة نصية
        return str(next_id)
    
    def _get_system_account_id(self, account_key_name):
        # نفس الدالة المساعدة المستخدمة في PurchaseManager (يمكن نقلها لمكان مشترك)
        coa_map = {
            'INVENTORY_CONTROL': '113000',  # افترض هذا هو حساب مراقبة المخزون الرئيسي
            'GOODS_RECEIVED_NOT_INVOICED': '210501', # حساب وسيط: بضاعة مستلمة لم تُفوتر (التزام)
            # ... أضف حسابات أخرى ...
        }
        acc_code = coa_map.get(account_key_name)
        if acc_code:
            acc = self.db_manager.execute_query("SELECT id FROM ChartOfAccounts WHERE account_code = ?", (acc_code,), fetch_one=True)
            return acc['id'] if acc else None
        print(f"AccountingManager Error: System account for key '{account_key_name}' not found.")
        return None

    def create_journal_entry(self, journal_date, description, lines_data, user_id, 
                             source_doc_type=None, source_doc_id=None, is_transaction_part=False):
        """
        دالة عامة لإنشاء قيد يومية.
        lines_data: قائمة من القواميس، كل قاموس يمثل بند قيد: {'account_id': id, 'debit_amount': amount, 'credit_amount': amount, 'description': desc}
        """
        if not lines_data:
            raise ValueError("لا يمكن إنشاء قيد يومية بدون بنود.")

        total_debit = sum(Decimal(str(line.get('debit_amount', 0))) for line in lines_data)
        total_credit = sum(Decimal(str(line.get('credit_amount', 0))) for line in lines_data)

        if total_debit.quantize(Decimal('0.01')) != total_credit.quantize(Decimal('0.01')):
            raise ValueError(f"القيد غير متوازن: المدين {total_debit} != الدائن {total_credit}")

        journal_header_sql = """
            INSERT INTO Journals (journal_number, journal_date, description, source_document_type, source_document_id, 
                                  created_by_user_id, is_posted, posted_by_user_id, posted_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP) 
        """
        
        journal_number = self._get_next_voucher_number("JV")
        
        params_header = (journal_number, journal_date, description, source_doc_type, source_doc_id, user_id, user_id)
        
        # ** FIX: Removed the 'return_last_row_id' argument to match your db_manager.py **
        journal_id = self.db_manager.execute_query(
            journal_header_sql, 
            params_header, 
            is_transaction_part=is_transaction_part
        )
        
        if not journal_id:
            raise Exception("فشل في إنشاء رأس القيد.")

        journal_line_sql = """
            INSERT INTO JournalEntryLines (journal_id, account_id, debit_amount, credit_amount, description)
            VALUES (?, ?, ?, ?, ?)
        """
        for line in lines_data:
            params_line = (
                journal_id, 
                line['account_id'], 
                line.get('debit_amount', 0), 
                line.get('credit_amount', 0), 
                line.get('description', '')
            )
            self.db_manager.execute_query(
                journal_line_sql, params_line, 
                is_transaction_part=is_transaction_part
            )
        
        print(f"AccountingManager: Journal entry {journal_id} ({journal_number}) created for {source_doc_type} {source_doc_id}.")
        return journal_id

    def reverse_journal_entry(self, original_journal_id: int, user_id: int, reversal_date: Optional[str] = None, is_transaction_part: bool = False):
        """
        (النسخة النهائية)
        تنشئ قيدًا محاسبيًا عكسيًا لقيد موجود.
        1. تجلب القيد الأصلي وبنوده.
        2. تنشئ قيدًا جديدًا مع عكس مبالغ المدين والدائن.
        3. تحدّث القيد الأصلي لتشير إلى أنه تم عكسه.
        """
        if not reversal_date:
            from datetime import date
            reversal_date = date.today().strftime('%Y-%m-%d')

        # 1. جلب البيانات الأصلية والتحقق منها
        original_journal = self.db_manager.execute_query("SELECT * FROM Journals WHERE id = ?", (original_journal_id,), fetch_one=True, is_transaction_part=is_transaction_part)
        if not original_journal: raise ValueError(f"القيد الأصلي بالمعرف {original_journal_id} غير موجود.")
        if original_journal['is_reversed']: raise ValueError(f"القيد {original_journal['journal_number']} تم عكسه مسبقًا.")

        original_lines = self.db_manager.execute_query("SELECT * FROM JournalEntryLines WHERE journal_id = ?", (original_journal_id,), fetch_all=True, is_transaction_part=is_transaction_part)
        if not original_lines: raise ValueError(f"لا توجد بنود في القيد الأصلي {original_journal['journal_number']}.")

        # 2. تجهيز البنود المعكوسة
        reversed_lines = []
        for line in original_lines:
            reversed_lines.append({
                'account_id': line['account_id'], 
                'debit_amount': line['credit_amount'], # تبديل الدائن بالمدين
                'credit_amount': line['debit_amount'], # تبديل المدين بالدائن
                'description': f"عكس: {line['description']}"
                })
        
        # 3. إنشاء القيد العكسي الجديد
        reversed_description = f"قيد عكسي للقيد رقم: {original_journal['journal_number']}"
        reversed_journal_id = self.create_journal_entry(
            journal_date=reversal_date, 
            description=reversed_description, 
            lines_data=reversed_lines, 
            user_id=user_id, 
            source_doc_type='JournalReversal', 
            source_doc_id=original_journal_id, 
            is_transaction_part=is_transaction_part
            )
        if not reversed_journal_id: 
            raise Exception("فشل في إنشاء القيد العكسي.")

        # 4. تحديث القيد الأصلي
        self.db_manager.execute_query(
            "UPDATE Journals SET is_reversed = 1, reversed_at=CURRENT_TIMESTAMP, reversed_by_journal_id = ? WHERE id = ?", 
            (reversed_journal_id, original_journal_id), 
            is_transaction_part=is_transaction_part
            )
        
        return reversed_journal_id
    
 





    def post_grn_entry(self, grn_id, user_id, is_transaction_part=False):
        """
        (النسخة المعدلة)
        تنشئ القيد المحاسبي عند اعتماد مستند استلام بضاعة (للجرد المستمر).
        القيد:
            مدين: حساب المخزون (المرتبط بالمخزن المحدد في المستند)
            دائن: حساب وسيط "بضاعة مستلمة غير مفوترة"
        """
        # 1. جلب بيانات رأس المستند، بما في ذلك معرّف المخزن
        grn_header_query = """
            SELECT grn.grn_number, grn.receipt_date, grn.warehouse_id, w.name as warehouse_name
            FROM GoodsReceiptNotes grn
            JOIN Warehouses w ON grn.warehouse_id = w.id
            WHERE grn.id = ? AND grn.status = 'Completed'
        """
        grn_header = self.db_manager.execute_query(
            grn_header_query,
            (grn_id,), fetch_one=True, is_transaction_part=is_transaction_part
        )
        if not grn_header:
            raise ValueError(f"مستند الاستلام {grn_id} غير موجود أو ليس في حالة 'مكتمل'.")

        # 2. جلب حساب المخزون من المخزن نفسه
        warehouse_id = grn_header['warehouse_id']
        warehouse_account_query = "SELECT chart_of_account_id FROM Warehouses WHERE id = ?"
        warehouse_info = self.db_manager.execute_query(
            warehouse_account_query, (warehouse_id,), fetch_one=True, is_transaction_part=is_transaction_part
        )
        if not warehouse_info or not warehouse_info['chart_of_account_id']:
            raise ValueError(f"حساب المخزون غير محدد للمخزن '{grn_header['warehouse_name']}' (ID: {warehouse_id}) في إعدادات النظام.")
        
        debit_account_id = warehouse_info['chart_of_account_id']

        # 3. حساب القيمة الإجمالية للبضاعة المستلمة
        items_value_query = """
                SELECT SUM(quantity_received_in_selected_unit * unit_cost) as total_value
                FROM GoodsReceiptNoteItems
                WHERE goods_receipt_note_id = ?
            """        
        total_value_row = self.db_manager.execute_query(
            items_value_query, (grn_id,), fetch_one=True, is_transaction_part=is_transaction_part
        )
        total_grn_value = total_value_row['total_value'] if total_value_row and total_value_row['total_value'] is not None else 0

        if total_grn_value <= 0:
            print(f"AccountingManager: GRN {grn_id} has zero or negative value. No journal entry posted.")
            return None # لا يتم إنشاء قيد إذا كانت القيمة صفر

        # 4. تجهيز بنود القيد (بند مدين واحد، وبند دائن واحد)
        journal_lines = []
        
        # الطرف المدين: حساب المخزون الخاص بالمخزن
        journal_lines.append({
            'account_id': debit_account_id,
            'debit_amount': total_grn_value,
            'credit_amount': 0,
            'description': f"استلام بضاعة في {grn_header['warehouse_name']} (GRN: {grn_header['grn_number']})"
        })

        # الطرف الدائن: الحساب الوسيط
        grni_clearing_account_id = self._get_system_account_id('GOODS_RECEIVED_NOT_INVOICED') 
        if not grni_clearing_account_id:
            raise ValueError("الحساب الوسيط (بضاعة مستلمة غير مفوترة) غير محدد في إعدادات النظام.")

        journal_lines.append({
            'account_id': grni_clearing_account_id,
            'debit_amount': 0,
            'credit_amount': total_grn_value,
            'description': f"إثبات التزام مقابل استلام بضاعة (GRN: {grn_header['grn_number']})"
        })
        
        # 5. إنشاء القيد
        journal_description = f"قيد استلام بضاعة للمستند رقم: {grn_header['grn_number']}"
        
        try:
            journal_id = self.create_journal_entry(
                journal_date=grn_header['receipt_date'],
                description=journal_description,
                lines_data=journal_lines,
                source_doc_type='GRN',
                source_doc_id=grn_id,
                user_id=user_id,
                is_transaction_part=is_transaction_part
            )
            return journal_id
        except Exception as e:
            print(f"AccountingManager: Error posting GRN journal entry for GRN {grn_id}: {e}")
            raise
    
    def get_accounts_for_opening_balance(self) -> List[Dict]:
        """
        تجلب جميع الحسابات الفرعية (التحليلية) التي يمكن إدخال قيود يدوية عليها.
        """
        query = """
            SELECT 
                id, account_code, account_name,
                (SELECT normal_balance FROM AccountTypes WHERE id = a.account_type_id) as normal_balance
            FROM ChartOfAccounts a
            WHERE a.is_active = 1 AND a.allow_manual_entry = 1
            ORDER BY a.account_code
        """
        accounts = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in accounts] if accounts else []

    def add_bulk_gl_opening_balances(self, accounts_data: List[Dict], common_data: Dict) -> Tuple[bool, str]:
        """
        إضافة مجموعة من الأرصدة الافتتاحية للحسابات دفعة واحدة مع إنشاء قيد محاسبي مجمع واحد.
        """
        # 1. التحقق من صحة البيانات
        if not accounts_data:
            return False, "لم يتم تقديم أي حسابات للحفظ."
        
        required_keys = ['opening_date', 'equity_account_id', 'user_id', 'description']
        if not all(key in common_data for key in required_keys):
            return False, "بيانات أساسية ناقصة (التاريخ، الحساب المقابل، المستخدم, الوصف)."

        total_debit = sum(acc.get('debit', 0) for acc in accounts_data)
        total_credit = sum(acc.get('credit', 0) for acc in accounts_data)

        if total_debit != total_credit:
            return False, f"القيد غير متوازن. إجمالي المدين: {total_debit:,.2f}, إجمالي الدائن: {total_credit:,.2f}"
        
        if total_debit == 0 and total_credit == 0:
             return False, "لا يمكن حفظ قيد بقيم صفرية."

        self.db_manager.begin_transaction()
        try:
            # 2. إنشاء رأس القيد المحاسبي
            journal_number = self._get_next_voucher_number("JV")
            journal_description = common_data.get('description', f"إثبات الأرصدة الافتتاحية للحسابات بتاريخ {common_data['opening_date']}")
            
            journal_query = """
                INSERT INTO Journals (journal_number, journal_date, description, source_document_type, created_by_user_id, is_posted, posted_by_user_id, posted_at)
                VALUES (?, ?, ?, 'GLOpeningBalance', ?, 1, ?, CURRENT_TIMESTAMP)
            """
            journal_id = self.db_manager.execute_query(
                journal_query,
                (journal_number, common_data['opening_date'], journal_description, common_data['user_id'], common_data['user_id']),
                is_transaction_part=True
            )
            if not journal_id:
                raise Exception("فشل في إنشاء رأس القيد المحاسبي.")

            # 3. المرور على كل حساب لإضافة سطور القيد وسجل الرصيد الافتتاحي
            for account in accounts_data:
                debit = account.get('debit', 0)
                credit = account.get('credit', 0)
                account_id = account['account_id']
                
                # أ. إضافة سطر القيد
                self.db_manager.execute_query(
                    "INSERT INTO JournalEntryLines (journal_id, account_id, debit_amount, credit_amount, description) VALUES (?, ?, ?, ?, ?)",
                    (journal_id, account_id, debit, credit, "رصيد افتتاحي"),
                    is_transaction_part=True
                )

                # ب. إضافة سجل الرصيد الافتتاحي للحساب
                ob_query = """
                    INSERT INTO AccountOpeningBalances (account_id, opening_date, debit_amount, credit_amount, journal_id, created_by_user_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                """
                ob_id = self.db_manager.execute_query(
                    ob_query,
                    (account_id, common_data['opening_date'], debit, credit, journal_id, common_data['user_id']),
                    is_transaction_part=True
                )
                if not ob_id:
                    raise Exception(f"فشل في إنشاء سجل الرصيد الافتتاحي للحساب ID: {account_id}")
            
            # 4. إضافة سطر القيد المقابل (حقوق الملكية)
            # بما أن الإجمالي متوازن، فإن هذا الحساب غير ضروري في هذه الطريقة
            # حيث أن كل طرف مدين يقابله طرف دائن في نفس القيد.

            # 5. إنهاء المعاملة
            self.db_manager.commit_transaction()
            details = {'accounts_count': len(accounts_data), 'total_value': total_debit}
            self.activity_logger.log_activity("GL_OPENING_BALANCE_ADDED", journal_id, "Journals", details, user_id=common_data['user_id'])
            
            return True, f"تم حفظ الأرصدة لـ {len(accounts_data)} حساب بنجاح تحت القيد رقم {journal_number}."

        except Exception as e:
            self.db_manager.rollback_transaction()
            return False, f"فشلت العملية. خطأ: {e}"

    def get_all_gl_opening_balances_summary(self):
        """
 
        جلب ملخص لكل قيود الأرصدة الافتتاحية للحسابات مع تضمين حالة القيد.
        """
        query = """
            SELECT
                j.id as journal_id,
                j.journal_number,
                j.is_reversed,
                j.journal_date,
                j.description,
                SUM(jel.debit_amount) as total_value,
                COUNT(jel.id) as lines_count,
                u.full_name as created_by
            FROM Journals j
            JOIN JournalEntryLines jel ON j.id = jel.journal_id
            JOIN Users u ON j.created_by_user_id = u.id
            WHERE j.source_document_type = 'GLOpeningBalance'
            GROUP BY j.id, j.journal_number, j.is_reversed, j.journal_date, j.description, u.full_name
            ORDER BY j.journal_date DESC, j.id DESC
        """
        summaries = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in summaries] if summaries else []
    
    def delete_gl_opening_balance_journal(self, journal_id: int, user_id: int) -> Tuple[bool, str]:
        """
        يحذف قيد رصيد افتتاحي عن طريق إنشاء قيد عكسي له.
        هذا يضمن بقاء أثر محاسبي للعملية الملغاة.

        Args:
            journal_id (int): معرّف القيد الأصلي المراد حذفه.
            user_id (int): معرّف المستخدم الذي يقوم بالعملية.

        Returns:
            Tuple[bool, str]: حالة النجاح والرسالة.
        """
        self.db_manager.begin_transaction()
        try:
            # 1. التحقق من أن القيد من نوع رصيد افتتاحي وأنه غير معكوس
            journal_header = self.db_manager.execute_query(
                "SELECT journal_number, is_reversed FROM Journals WHERE id = ? AND source_document_type = 'GLOpeningBalance'",
                (journal_id,), fetch_one=True, is_transaction_part=True
            )
            if not journal_header:
                raise ValueError("لم يتم العثور على قيد رصيد افتتاحي بهذا المعرف.")
            if journal_header['is_reversed']:
                raise ValueError(f"لا يمكن حذف القيد {journal_header['journal_number']} لأنه تم عكسه مسبقًا.")

            # 2. إنشاء القيد العكسي (الدالة reverse_journal_entry تقوم بكل العمل)
            reversing_journal_id = self.reverse_journal_entry(
                original_journal_id=journal_id,
                user_id=user_id,
                is_transaction_part=True
            )
            if not reversing_journal_id:
                raise Exception("فشل في إنشاء القيد المحاسبي العكسي.")

            # 3. حذف السجلات من جدول تتبع الأرصدة الافتتاحية
            # هذا يحذف السجلات من الواجهة، بينما القيد العكسي يعالج الأثر المالي
            self.db_manager.execute_query(
                "DELETE FROM AccountOpeningBalances WHERE journal_id = ?",
                (journal_id,), is_transaction_part=True
            )

            # 4. تسجيل النشاط
            details = {'reversed_journal_id': journal_id, 'reversing_journal_id': reversing_journal_id}
            # تم استخدام self._log_activity لتسجيل النشاط
            self._log_activity(user_id, "GL_OPENING_BALANCE_DELETED", "Journals", journal_id, details)

            # 5. تأكيد المعاملة
            self.db_manager.commit_transaction()
            return True, f"تم حذف القيد {journal_header['journal_number']} بنجاح عبر إنشاء قيد عكسي."

        except Exception as e:
            self.db_manager.rollback_transaction()
            # print(f"Error in delete_gl_opening_balance_journal: {e}") # لغايات التصحيح
            return False, f"فشلت عملية الحذف: {e}"
        

    def get_journal_details(self, journal_id: int) -> Dict:
        """
        تجلب تفاصيل قيد معين مع بنوده وأسماء الحسابات.
        """
        details = {}
        # جلب بيانات الرأس
        header_q = """
            SELECT j.*, u.full_name as created_by
            FROM Journals j LEFT JOIN Users u ON j.created_by_user_id = u.id
            WHERE j.id = ?
        """
        header = self.db_manager.execute_query(header_q, (journal_id,), fetch_one=True)
        if not header:
            return None
        details['header'] = dict(header)

        # جلب بيانات البنود
        lines_q = """
            SELECT jel.*, coa.account_code, coa.account_name
            FROM JournalEntryLines jel
            JOIN ChartOfAccounts coa ON jel.account_id = coa.id
            WHERE jel.journal_id = ?
            ORDER BY jel.id
        """
        lines = self.db_manager.execute_query(lines_q, (journal_id,), fetch_all=True)
        details['lines'] = [dict(line) for line in lines] if lines else []
        
        return details
    
    # ... داخل الكلاس AccountingManager

    def edit_gl_opening_balance(self, original_journal_id: int, new_accounts_data: List[Dict], common_data: Dict) -> Tuple[bool, str]:
        """
        تعديل قيد رصيد افتتاحي عن طريق عكس القيد القديم وإنشاء قيد جديد.
        """
        self.db_manager.begin_transaction()
        try:
            # الخطوة 1: عكس القيد القديم
            self.delete_gl_opening_balance_journal(original_journal_id, common_data['user_id'])

            # الخطوة 2: إنشاء القيد الجديد بالبيانات المحدثة
            original_journal_number = self.db_manager.execute_query(
                "SELECT journal_number FROM Journals WHERE id = ?", (original_journal_id,), fetch_one=True
            )['journal_number']
            
            common_data['description'] = f"تعديل للقيد الافتتاحي رقم: {original_journal_number}"
            
            success, message = self.add_bulk_gl_opening_balances(new_accounts_data, common_data)
            
            if not success:
                # إذا فشل إنشاء القيد الجديد، يجب التراجع عن كل شيء
                raise Exception(f"فشل إنشاء القيد الجديد أثناء التعديل: {message}")

            self.db_manager.commit_transaction()
            return True, f"تم تعديل القيد بنجاح. {message}"

        except Exception as e:
            self.db_manager.rollback_transaction()
            return False, f"فشلت عملية التعديل: {e}"

