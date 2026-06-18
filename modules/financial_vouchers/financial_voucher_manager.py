# modules/financial_vouchers/financial_voucher_manager.py

from core.db_manager import DBManager
from datetime import datetime
import sqlite3
import json
from decimal import Decimal, InvalidOperation
from typing import Optional, List, Dict, Any

# Determine the path to the database file relative to the project root
import os
import sys
import jinja2
import traceback
from weasyprint import HTML, CSS
from num2words import num2words

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__)) # Start from current file
# Navigate up to the project root 'accounting_system'
for _ in range(2): # Assuming the structure is accounting_system/modules/financial_vouchers
    PROJECT_ROOT = os.path.dirname(PROJECT_ROOT)
DATABASE_PATH = os.path.join(PROJECT_ROOT, 'database', 'accounting_system.db')
from core.session_manager import SessionManager
from core.activity_logger import ActivityLogger # <<< إضافة جديدة
class FinancialVoucherManager:
    def __init__(self, db_path: str = DATABASE_PATH):
        self.db_manager = DBManager(db_name=db_path)
          # نحتاج إلى مدير النقدية والبنوك لتسجيل الحركات لديه
        from modules.cash_bank.cash_bank_manager import CashBankManager
        self.cash_bank_manager = CashBankManager(db_path=db_path)
        self.activity_logger = ActivityLogger()
        # --- نهاية الإضافة الجديدة ---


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
            self.db_manager.execute_query(query, (log_user_id, activity_type, table_name, record_id, details_json), is_transaction_part=False)
        except Exception as e:
            # Log the error but don't stop the main process
            print(f"Error logging activity: {e}")

    def get_base_currency(self) -> Optional[Dict[str, Any]]:
        """
        (جديد) جلب بيانات العملة الأساسية للنظام.
        """
        query = "SELECT id, currency_code, symbol FROM Currencies WHERE is_base_currency = 1"
        row = self.db_manager.execute_query(query, fetch_one=True)
        return dict(row) if row else None
    
    def get_latest_exchange_rate(self, from_currency_id: int, to_currency_id: int) -> Optional[Decimal]:
        """
        (جديد) جلب آخر سعر صرف مسجل بين عملتين.
        يفترض أن سعر الصرف المسجل هو من العملة الأجنبية إلى الأساسية.
        """
        # في هذا المثال، نفترض أن الأسعار دائمًا مسجلة مقابل العملة الأساسية
        query = "SELECT rate FROM ExchangeRates WHERE from_currency_id = ? AND to_currency_id = ? ORDER BY rate_date DESC LIMIT 1"
        result = self.db_manager.execute_query(query, (from_currency_id, to_currency_id), fetch_one=True)
        return Decimal(str(result['rate'])) if result and result['rate'] is not None else Decimal('1.0')



    # في ملف: financial_voucher_manager.py

    def _generate_document_pdf(self, template_name: str, context: dict, output_filename: str, page_size_override: str = None):
        """(النسخة النهائية والمعدلة) تولد PDF مع إمكانية تمرير حجم صفحة مخصص."""
        try:
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            settings = {row['setting_key']: row['setting_value'] for row in settings_rows}

            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
            
            logo_path = settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
            else:
                settings['company_logo_path_url'] = None
                
            context['print_settings'] = settings
            context['base_path'] = f"file:///{project_root.replace('\\', '/')}"

            templates_path = os.path.join(project_root, 'templates')
            template_loader = jinja2.FileSystemLoader(searchpath=templates_path)
            template_env = jinja2.Environment(loader=template_loader)
            template = template_env.get_template(template_name)
            
            rendered_html = template.render(context)
            
            static_css_path = os.path.join(project_root, 'static', 'css', 'style.css')
            html = HTML(string=rendered_html, base_url=project_root)
            
            output_dir = os.path.join(project_root, "Printed_Documents")
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(output_dir, output_filename)
            
            # --- بداية التعديل ---
            # استخدم الحجم المخصص إذا تم تمريره، وإلا استخدم الحجم العام القديم كاحتياط
            page_size = page_size_override or settings.get('page_size', 'A4')
            dynamic_css = f"@page {{ size: {page_size}; margin: {settings.get('page_margin_top', '15')}mm; }}"
            # --- نهاية التعديل ---

            html.write_pdf(output_path, stylesheets=[CSS(static_css_path), CSS(string=dynamic_css)])
            
            return output_path, f"تم إنشاء ملف PDF بنجاح في: {os.path.abspath(output_path)}"
        
        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في إنشاء ملف الـ PDF: {e}"
        
        
    # في ملف: financial_voucher_manager.py

    def generate_receipt_voucher_pdf(self, voucher_id: int):
        """(النسخة المعدلة) تجهيز وطباعة سند القبض باستخدام حجم الطباعة المخصص."""
        try:
            # ... (نفس كود جلب البيانات وتجهيز context كما هو) ...
            details = self.get_receipt_voucher_details(voucher_id)
            if not details or not details.get('header'):
                return None, "لم يتم العثور على بيانات السند."
            
            header = details['header']
            amount = float(header.get('amount_received', 0.0))
            exchange_rate = float(header.get('exchange_rate', 1.0))

            base_currency_row = self.db_manager.execute_query("SELECT symbol FROM Currencies WHERE is_base_currency = 1", fetch_one=True)
            base_currency_symbol = base_currency_row['symbol'] if base_currency_row else 'العملة الأساسية'
            is_foreign = header.get('currency_symbol') != base_currency_symbol

            currency_name_parts = str(header.get('currency_symbol', '')).split(' ')
            currency_name_for_tafqeet = currency_name_parts[0] if currency_name_parts else ''

            voucher_details_list = []
            if details.get('invoice_links'):
                for link in details['invoice_links']:
                    voucher_details_list.append(f"سداد جزء من فاتورة {link['invoice_number']} بمبلغ {link['amount_applied']:.2f}")
            elif details.get('direct_income_lines'):
                for line in details['direct_income_lines']:
                    voucher_details_list.append(f"إيراد مباشر على حساب: {line['account_name']}")

            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}
            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"

            context = {
                "doc": {"title": "سند قبض", "payee_label": "استلمنا من السيد/السادة", "signature_label": "توقيع المستلم"},
                "voucher": {
                    "number": header.get('voucher_number'), "date": header.get('voucher_date'),
                    "payee_name": header.get('customer_name') or header.get('payer_name'),
                    "amount_in_figures": f"{amount:,.2f}",
                    "amount_in_words": num2words(int(amount), lang='ar') + " " + currency_name_for_tafqeet,
                    "currency_symbol": header.get('currency_symbol'),
                    "description": header.get('description') or '---',
                    "details": voucher_details_list,
                    "is_foreign_currency": is_foreign,
                    "exchange_rate": exchange_rate,
                    "local_currency_equivalent": amount * exchange_rate
                },
                "local_currency_symbol": base_currency_symbol,
                "print_settings": print_settings
            }
            
        except Exception as e:
            traceback.print_exc(); return None, f"فشل في جلب البيانات للطباعة: {e}"

        # --- بداية التعديل ---
        voucher_page_size = print_settings.get('page_size_vouchers', 'A5') # جلب حجم السندات
        safe_filename = f"ReceiptVoucher_{str(header.get('voucher_number')).replace('/', '_')}.pdf"
        
        # تمرير الحجم المخصص للدالة المساعدة
        return self._generate_document_pdf("voucher_template.html", context, safe_filename, page_size_override=voucher_page_size)
        # --- نهاية التعديل ---


        
    # في ملف: financial_voucher_manager.py

    def generate_payment_voucher_pdf(self, voucher_id: int):
        """(النسخة المعدلة) تجهيز وطباعة سند الصرف باستخدام حجم الطباعة المخصص."""
        try:
            # ... (نفس كود جلب البيانات وتجهيز context كما هو) ...
            details = self.get_payment_voucher_details(voucher_id)
            if not details or not details.get('voucher'):
                return None, "لم يتم العثور على بيانات السند."
            
            header = details['voucher']
            amount = float(header.get('total_amount', 0.0))
            exchange_rate = float(header.get('exchange_rate', 1.0))

            base_currency_row = self.db_manager.execute_query("SELECT symbol FROM Currencies WHERE is_base_currency = 1", fetch_one=True)
            base_currency_symbol = base_currency_row['symbol'] if base_currency_row else 'العملة الأساسية'
            is_foreign = header.get('currency_code') != base_currency_symbol

            currency_name_parts = str(header.get('currency_code', '')).split(' ')
            currency_name_for_tafqeet = currency_name_parts[0] if currency_name_parts else ''
            
            voucher_details_list = [f"مقابل: {line['account_name']} - {line['description']}" for line in details.get('lines', [])]

            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}
            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"

            context = {
                "doc": {"title": "سند صرف", "payee_label": "ادفعوا لأمر السيد/السادة", "signature_label": "توقيع المستلم"},
                "voucher": {
                    "number": header.get('voucher_number'), "date": header.get('voucher_date'),
                    "payee_name": header.get('payee_name'),
                    "amount_in_figures": f"{amount:,.2f}",
                    "amount_in_words": num2words(int(amount), lang='ar') + " " + currency_name_for_tafqeet,
                    "currency_symbol": header.get('currency_code'),
                    "description": header.get('description') or '---',
                    "details": voucher_details_list,
                    "is_foreign_currency": is_foreign,
                    "exchange_rate": exchange_rate,
                    "local_currency_equivalent": amount * exchange_rate
                },
                "local_currency_symbol": base_currency_symbol,
                "print_settings": print_settings
            }
            
        except Exception as e:
            traceback.print_exc(); return None, f"فشل في جلب البيانات للطباعة: {e}"

        # --- بداية التعديل ---
        voucher_page_size = print_settings.get('page_size_vouchers', 'A5') # جلب حجم السندات
        safe_filename = f"PaymentVoucher_{str(header.get('voucher_number')).replace('/', '_')}.pdf"
        
        # تمرير الحجم المخصص للدالة المساعدة
        return self._generate_document_pdf("voucher_template.html", context, safe_filename, page_size_override=voucher_page_size)
        # --- نهاية التعديل ---

    def save_payment_voucher_template(self, user_id: int, template_name: str, template_data: Dict[str, Any]):
        """
        [جديد] يحفظ بيانات سند كقالب لاستخدامه في المستقبل.
        """
        if not user_id or not template_name or not template_data:
            raise ValueError("بيانات القالب غير كافية للحفظ.")

        header = template_data.get("voucher_data", {})
        lines = template_data.get("lines_data", [])
        payment_method = template_data.get("payment_method_data", {})

        try:
            self.db_manager.begin_transaction()
            
            # 1. حفظ رأس القالب
            template_header_query = """
                INSERT INTO PaymentVoucherTemplates (user_id, template_name, payee_type, vendor_id, 
                                                    payee_name, description, currency_id, 
                                                    payment_method_type, payment_account_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            template_id = self.db_manager.execute_query(
                template_header_query,
                (
                    user_id,
                    template_name,
                    header.get("payee_type"),
                    header.get("vendor_id"),
                    header.get("payee_name"),
                    header.get("description"),
                    header.get("currency_id"),
                    payment_method.get("payment_type"),
                    payment_method.get("account_id")
                ),
                is_transaction_part=True
            )
            if not template_id:
                raise Exception("فشل إنشاء رأس القالب.")
                
            # 2. حفظ بنود القالب (الحسابات المدينة فقط)
            if lines:
                template_lines_query = "INSERT INTO PaymentVoucherTemplateLines (template_id, account_id, description) VALUES (?, ?, ?)"
                for line in lines:
                    self.db_manager.execute_query(
                        template_lines_query,
                        (template_id, line.get("account_id"), line.get("description")),
                        is_transaction_part=True
                    )

            self.db_manager.commit_transaction()
            self._log_activity(user_id, "TEMPLATE_CREATED", "PaymentVoucherTemplates", template_id, {"name": template_name})

        except sqlite3.IntegrityError:
            self.db_manager.rollback_transaction()
            raise ValueError(f"اسم القالب '{template_name}' موجود بالفعل. يرجى اختيار اسم آخر.")
        except Exception as e:
            self.db_manager.rollback_transaction()
            raise Exception(f"فشل حفظ القالب: {e}")

    def get_user_payment_voucher_templates(self, user_id: int) -> List[Dict[str, Any]]:
        """
        [جديد] يسترجع قائمة القوالب المحفوظة لمستخدم معين.
        """
        query = "SELECT id, template_name FROM PaymentVoucherTemplates WHERE user_id = ? ORDER BY template_name"
        results = self.db_manager.execute_query(query, (user_id,), fetch_all=True)
        return [dict(row) for row in results] if results else []

    def get_payment_voucher_template_details(self, template_id: int) -> Dict[str, Any]:
        """
        [جديد] يسترجع التفاصيل الكاملة لقالب معين لتحميلها في الواجهة.
        """
        details = {}
        header_query = "SELECT * FROM PaymentVoucherTemplates WHERE id = ?"
        header = self.db_manager.execute_query(header_query, (template_id,), fetch_one=True)
        if not header:
            return details
            
        details['header'] = dict(header)
        
        lines_query = "SELECT account_id, description FROM PaymentVoucherTemplateLines WHERE template_id = ?"
        lines = self.db_manager.execute_query(lines_query, (template_id,), fetch_all=True)
        details['lines'] = [dict(row) for row in lines] if lines else []
        
        return details
        
    # في ملف: financial_voucher_manager.py

    def get_voucher_data_for_duplication(self, voucher_id: int) -> Dict[str, Any]:
        """
        [مُصحَّح] يسترجع بيانات سند موجود لتهيئتها لعملية التكرار (إنشاء سند جديد).
        """
        details = self.get_payment_voucher_details(voucher_id)
        if not details or not details.get("voucher"):
            raise ValueError("لم يتم العثور على السند المصدر للتكرار.")

        # --- بداية التصحيح ---
        # 1. تحويل الكائن `sqlite3.Row` غير القابل للتعديل إلى قاموس عادي
        voucher_as_dict = dict(details["voucher"])

        # 2. إجراء التعديلات على القاموس الجديد القابل للتعديل
        voucher_as_dict["voucher_date"] = datetime.now().strftime('%Y-%m-%d')
        voucher_as_dict.pop("id", None)
        voucher_as_dict.pop("voucher_number", None)
        voucher_as_dict.pop("is_posted", None)
        voucher_as_dict.pop("posted_at", None)
        voucher_as_dict.pop("created_by", None)
        voucher_as_dict.pop("posted_by", None)
        voucher_as_dict.pop("created_at", None)
        voucher_as_dict.pop("updated_at", None)
        voucher_as_dict.pop("created_by_user_id", None)
        voucher_as_dict.pop("updated_by_user_id", None)
        voucher_as_dict.pop("posted_by_user_id", None)

        # 3. إعادة القاموس المعدل إلى هيكل البيانات الرئيسي
        details["voucher"] = voucher_as_dict
        # --- نهاية التصحيح ---

        return details

    def get_all_currencies_for_selection(self):
        """
        Retrieves all active currencies for selection in UI components.
        """
        # تعديل: تمت إضافة exchange_rate إلى قائمة الحقول المطلوبة
        query = "SELECT id, currency_code, currency_name, symbol, is_base_currency, exchange_rate FROM Currencies ORDER BY currency_code"
        return self.db_manager.execute_query(query, fetch_all=True)
    
    def get_debit_accounts_for_selection(self):
        """ 
        Retrieves active, sub-accounts allowed for manual entry for debit selection.
        This excludes accounts linked to BankAccounts (cash/bank funds).
        """
        query = """
            SELECT
                coa.id, coa.account_code, coa.account_name
            FROM ChartOfAccounts coa
            WHERE coa.is_active = 1
            AND coa.allow_manual_entry = 1
            AND coa.id NOT IN (SELECT chart_of_account_id FROM BankAccounts WHERE chart_of_account_id IS NOT NULL)
            ORDER BY coa.account_code
        """
        accounts = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(acc) for acc in accounts]
    
    def get_payment_accounts_for_selection(self):
        """ 
        Retrieves active Cash/Bank accounts from the BankAccounts table for payment selection.
        These are the credit-side accounts.
        """
        query = """
            SELECT
                ba.id as bank_account_id,
                ba.account_name as bank_account_name,
                coa.id as chart_of_account_id,
                coa.account_code,
                coa.account_name as chart_of_account_name
            FROM BankAccounts ba
            JOIN ChartOfAccounts coa ON ba.chart_of_account_id = coa.id
            WHERE ba.is_active = 1 AND coa.is_active = 1
            ORDER BY ba.account_type, ba.account_name
        """
        accounts = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(acc) for acc in accounts]
    
    def get_all_vendors_for_selection(self):
        """ Retrieves all active vendors. """
        query = "SELECT id, full_name_company FROM Vendors WHERE is_active = 1 ORDER BY full_name_company"
        return self.db_manager.execute_query(query, fetch_all=True)
    
    def get_vendor_unpaid_invoices(self, vendor_id: int):
        """ Retrieves unpaid or partially paid purchase invoices for a specific vendor. """
        query = """
            SELECT
                pi.id,
                pi.invoice_number,
                pi.invoice_date,
                pi.due_date,
                pi.total_amount,
                (pi.total_amount - COALESCE((SELECT SUM(amount) FROM PurchaseInvoicePayments pip WHERE pip.purchase_invoice_id = pi.id), 0)) as remaining_amount,
                pi.currency_id
            FROM PurchaseInvoices pi
            WHERE pi.vendor_id = ?
            AND (pi.status != 'Paid' AND pi.status != 'Cancelled')
            ORDER BY pi.invoice_date
        """
        results = self.db_manager.execute_query(query, (vendor_id,), fetch_all=True)
        unpaid_invoices = [inv for inv in results if Decimal(str(inv['remaining_amount'])) > Decimal('0.01')]
        return unpaid_invoices
    

    def _get_next_voucher_number(self, prefix: str) -> str:
        table_name = None
        number_column = None
        if prefix == "RV":
            table_name = "ReceiptVouchers"
            number_column = "voucher_number"
        elif prefix == "PV":
            table_name = "PaymentVouchers"
            number_column = "voucher_number"
        elif prefix == "JV":
             table_name = "Journals"
             number_column = "journal_number"
        else:
            raise ValueError(f"Unknown voucher prefix: {prefix}")

        query = f"SELECT {number_column} FROM {table_name} WHERE {number_column} LIKE ? ORDER BY {number_column} DESC LIMIT 1"
        last_number_row = self.db_manager.execute_query(query, (f"{prefix}-%",), fetch_one=True, is_transaction_part=False)
        last_number = 0
        if last_number_row:
            last_number_str = last_number_row[number_column]
            try: last_number = int(last_number_str.split('-')[-1])
            except (ValueError, IndexError): last_number = 0
        next_number = last_number + 1
        return f"{prefix}-{next_number:05d}"
    
    def _get_open_accounting_period_id(self) -> int:
        query = "SELECT id FROM AccountingPeriods WHERE status = 'Open' LIMIT 1"
        result = self.db_manager.execute_query(query, fetch_one=True, is_transaction_part=False)
        if result: return result['id']
        else: raise Exception("لا توجد فترة محاسبية مفتوحة حاليًا.")

    # (داخل كلاس FinancialVoucherManager)

    def get_manual_journal_entries_list(self) -> List[sqlite3.Row]:
        """
        [جديد] يجلب قائمة ملخصة بالقيود اليدوية فقط.
        """
        query = """
            SELECT je.id, je.journal_number, je.journal_date, je.description,
                SUM(jel.debit_amount) as total_debit, SUM(jel.credit_amount) as total_credit,
                je.is_posted,
                u.username as created_by_username,
                ap.period_name as accounting_period_name
            FROM Journals je
            LEFT JOIN JournalEntryLines jel ON je.id = jel.journal_id
            LEFT JOIN Users u ON je.created_by_user_id = u.id
            LEFT JOIN AccountingPeriods ap ON je.accounting_period_id = ap.id
            WHERE je.source_document_type = 'ManualJournalEntry' OR je.source_document_type IS NULL
            GROUP BY je.id, je.journal_number, je.journal_date, je.description, je.is_posted, u.username, ap.period_name
            ORDER BY je.journal_date DESC, je.journal_number DESC
        """
        # أضفنا OR je.source_document_type IS NULL للتعامل مع أي قيود قديمة لم يتم تحديد مصدرها
        return self.db_manager.execute_query(query, fetch_all=True, is_transaction_part=False)


    def save_payment_voucher(self, voucher_data: Dict[str, Any], lines_data: List[Dict[str, Any]], payment_method_data: Dict[str, Any], invoices_data: List[Dict[str, Any]]) -> tuple[int, str]:
        """
        [مُصحَّح] يحفظ سند صرف جديد أو يحدث سندًا موجودًا.
        - تم إزالة التحويل الصريح إلى float للسماح بمعالجة آمنة للبيانات الرقمية.
        """
        voucher_id = voucher_data.get('voucher_id')
        user_id = voucher_data.get('user_id')
        is_new = voucher_id is None

        # --- التحقق من صحة البيانات ---
        if not voucher_data.get('voucher_date') or not voucher_data.get('payee_name') or not voucher_data.get('currency_id'):
            raise ValueError("بيانات رأس السند (التاريخ، المستفيد، العملة) غير كاملة.")
        if not lines_data:
            raise ValueError("يجب إضافة بند مدين واحد على الأقل.")
        if not payment_method_data or not payment_method_data.get('account_id'):
            raise ValueError("يجب تحديد طريقة دفع وحساب دفع صالحين.")

        # --- حساب المجاميع من البيانات المستلمة ---
        total_amount = Decimal(str(voucher_data.get('total_amount', '0')))
        exchange_rate = Decimal(str(voucher_data.get('exchange_rate', '1.0')))
        total_amount_base = Decimal(str(voucher_data.get('total_amount_base_currency', '0')))
        
        if abs(total_amount * exchange_rate - total_amount_base) > Decimal('0.01'):
            raise ValueError("هناك تعارض بين المبلغ الإجمالي وسعر الصرف والمبلغ بالعملة الأساسية.")

        payment_method_data['amount'] = total_amount 

        try:
            self.db_manager.begin_transaction()
            accounting_period_id = self._get_open_accounting_period_id()
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            if is_new:
                voucher_number = self._get_next_voucher_number("PV")
                header_query = """
                    INSERT INTO PaymentVouchers (voucher_number, voucher_date, payee_name, payee_type, vendor_id,
                                                description, currency_id, total_amount, is_multi_payment,
                                                exchange_rate, total_amount_base_currency,
                                                accounting_period_id, is_posted, created_by_user_id, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                voucher_id = self.db_manager.execute_query(
                    header_query,
                    (
                        voucher_number, voucher_data['voucher_date'], voucher_data['payee_name'], voucher_data['payee_type'],
                        voucher_data.get('vendor_id'), voucher_data['description'], voucher_data['currency_id'],
                        total_amount, # <-- تم التعديل هنا
                        voucher_data['is_multi_payment'],
                        exchange_rate, # <-- تم التعديل هنا
                        total_amount_base, # <-- تم التعديل هنا
                        accounting_period_id, 0, user_id, current_time
                    ),
                    is_transaction_part=True
                )
                if voucher_id is None: raise Exception("فشل إنشاء رأس سند الصرف.")
                log_action = "Payment Voucher Created"
            else:
                # منطق التحديث
                if self.db_manager.execute_query("SELECT is_posted FROM PaymentVouchers WHERE id = ?", (voucher_id,), fetch_one=True, is_transaction_part=True)['is_posted']:
                    raise ValueError("لا يمكن تعديل سند مرحل.")
                
                voucher_number = voucher_data.get('voucher_number', '')
                header_query = """
                    UPDATE PaymentVouchers SET voucher_date=?, payee_name=?, payee_type=?, vendor_id=?, 
                                                description=?, currency_id=?, total_amount=?, is_multi_payment=?,
                                                exchange_rate=?, total_amount_base_currency=?,
                                                updated_by_user_id=?, updated_at=? 
                    WHERE id=? AND is_posted=0
                """
                params = (
                    voucher_data['voucher_date'], voucher_data['payee_name'], voucher_data['payee_type'], voucher_data.get('vendor_id'),
                    voucher_data['description'], voucher_data['currency_id'], 
                    total_amount, # <-- تم التعديل هنا
                    voucher_data['is_multi_payment'],
                    exchange_rate, # <-- تم التعديل هنا
                    total_amount_base, # <-- تم التعديل هنا
                    user_id, current_time, voucher_id
                )
                rows_affected = self.db_manager.execute_query(header_query, params, is_transaction_part=True)
                if rows_affected == 0:
                    raise Exception("فشل تحديث رأس السند أو أن السند مرحل.")
                log_action = "Payment Voucher Updated"
                
                self.db_manager.execute_query("DELETE FROM PaymentVoucherLines WHERE payment_voucher_id = ?", (voucher_id,), is_transaction_part=True)
                self.db_manager.execute_query("DELETE FROM PaymentMethods WHERE payment_voucher_id = ?", (voucher_id,), is_transaction_part=True)
                self.db_manager.execute_query("DELETE FROM PaymentVoucherInvoices WHERE payment_voucher_id = ?", (voucher_id,), is_transaction_part=True)

            line_query = "INSERT INTO PaymentVoucherLines (payment_voucher_id, account_id, description, amount) VALUES (?, ?, ?, ?)"
            for line in lines_data:
                # line['amount'] هنا هو integer من QSpinBox
                self.db_manager.execute_query(line_query, (voucher_id, line['account_id'], line.get('description', ''), line['amount']), is_transaction_part=True) # <-- تم التعديل هنا

            method_query = "INSERT INTO PaymentMethods (payment_voucher_id, account_id, payment_type, amount, reference_number, notes) VALUES (?, ?, ?, ?, ?, ?)"
            pm = payment_method_data
            self.db_manager.execute_query(method_query, (voucher_id, pm['account_id'], pm['payment_type'], pm['amount'], pm.get('reference_number'), pm.get('notes')), is_transaction_part=True) # <-- تم التعديل هنا
            
            if invoices_data:
                invoice_link_query = "INSERT INTO PaymentVoucherInvoices (payment_voucher_id, invoice_id, paid_amount) VALUES (?, ?, ?)"
                for inv in invoices_data:
                    self.db_manager.execute_query(invoice_link_query, (voucher_id, inv['invoice_id'], inv['paid_amount']), is_transaction_part=True) # <-- تم التعديل هنا

            self.db_manager.commit_transaction()
            log_details = {"number": voucher_number, "amount": float(total_amount)}
            self.activity_logger.log_activity(user_id, log_action, "PaymentVouchers", voucher_id, log_details)
            return voucher_id, voucher_number
        

        except Exception as e:
            self.db_manager.rollback_transaction()
            raise Exception(f"فشل حفظ سند الصرف: {e}")
        
        # في ملف financial_voucher_manager.py
    # استبدل هذه الدالة بالكامل

    def _create_and_post_journal_entry(self, journal_date: str, description: str, lines_data: List[Dict[str, Any]], created_by_user_id: Optional[int], source_document_type: Optional[str] = None, source_document_id: Optional[int] = None) -> Optional[int]:
        try:
            if not journal_date or not description:
                raise ValueError("بيانات رأس قيد اليومية (التاريخ أو الوصف) غير كاملة.")

            accounting_period_id = self._get_open_accounting_period_id()

            if lines_data:
                total_debit = sum(Decimal(str(line.get('debit_amount', 0))) for line in lines_data)
                total_credit = sum(Decimal(str(line.get('credit_amount', 0))) for line in lines_data)
                if abs(total_debit - total_credit) > Decimal('0.01'):
                    raise ValueError(f"القيد غير متوازن. المدين: {total_debit}, الدائن: {total_credit}")

            journal_number = self._get_next_voucher_number("JV")
            posted_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            header_query = """
                INSERT INTO Journals (journal_number, journal_date, description, source_document_type,
                                    source_document_id, accounting_period_id, is_posted,
                                    posted_by_user_id, posted_at, created_by_user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            journal_id = self.db_manager.execute_query(
                header_query,
                (journal_number, journal_date, description, source_document_type,
                source_document_id, accounting_period_id, 1,
                created_by_user_id, posted_at, created_by_user_id),
                is_transaction_part=True
            )
            if journal_id is None:
                raise Exception("فشل إنشاء رأس قيد اليومية (لم يتم إرجاع معرّف).")

            if lines_data:
                line_query = """
                    INSERT INTO JournalEntryLines (journal_id, account_id, description, debit_amount, credit_amount)
                    VALUES (?, ?, ?, ?, ?)
                """
                for line_param_data in lines_data:
                    account_id = line_param_data.get('account_id')
                    line_description = line_param_data.get('description')
                    try:
                        # نستخدم Decimal هنا للمعالجة الداخلية
                        debit = Decimal(str(line_param_data.get('debit_amount', '0.0')))
                        credit = Decimal(str(line_param_data.get('credit_amount', '0.0')))
                    except InvalidOperation:
                        raise ValueError(f"قيمة مبلغ غير صالحة في أحد بنود القيد.")

                    if account_id is None:
                        raise ValueError("معرّف الحساب مفقود في أحد بنود قيد اليومية.")
                    
                    # vvvvvvvvvvvvvvvvvvvvvv [  التصحيح الرئيسي هنا ] vvvvvvvvvvvvvvvvvvvvvv
                    # تم تمرير كائنات debit و credit مباشرة (وهي من نوع Decimal)
                    # الـ Adapter الذي أضفناه في db_manager سيتولى تحويلها إلى نص
                    self.db_manager.execute_query(
                        line_query,
                        (journal_id, account_id, line_description, debit, credit),
                        is_transaction_part=True
                    )
                    # ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

            self._log_activity(created_by_user_id, "Journal Entry Posted", "Journals", journal_id, {"number": journal_number})
            return journal_id

        except Exception as e:
            print(f"خطأ داخل _create_and_post_journal_entry: {e}")
            raise

    def _get_bank_account_coa_id(self, bank_account_id: int) -> Optional[int]:
        query = "SELECT chart_of_account_id FROM BankAccounts WHERE id = ?"
        result = self.db_manager.execute_query(query, (bank_account_id,), fetch_one=True, is_transaction_part=False)
        return result['chart_of_account_id'] if result else None
        





    
    

    def get_bank_accounts_for_selection(self, account_type=None):
        query = """
            SELECT ba.id, ba.account_name, ba.account_number, curr.currency_code, coa.account_code, ba.account_type, ba.current_balance, ba.chart_of_account_id, coa.account_name as coa_name,ba.currency_id  
            FROM BankAccounts ba
            JOIN Currencies curr ON ba.currency_id = curr.id
            JOIN ChartOfAccounts coa ON ba.chart_of_account_id = coa.id
            WHERE ba.is_active = 1
        """
        params = []
        if account_type:
            query += " AND ba.account_type = ?"
            params.append(account_type)
        query += " ORDER BY ba.account_name"
        return self.db_manager.execute_query(query, params, fetch_all=True)
    
    
    
    def get_all_accounts_for_selection(self):
        """ Retrieves all leaf accounts from ChartOfAccounts for selection. """
        # Modify this query based on your CoA structure (e.g., filter by is_leaf=1 or specific types)
        query = "SELECT id, account_code, account_name, account_type_id FROM ChartOfAccounts WHERE is_active = 1 ORDER BY account_code"
        # Fetch account types as well for better filtering in UI
        accounts = self.db_manager.execute_query(query, fetch_all=True)
        account_types = self.get_account_types()
        type_map = {t["id"]: t for t in account_types}

        accounts_with_type = []
        for acc in accounts:
            acc_dict = dict(acc) # Convert sqlite3.Row to dict
            acc_type = type_map.get(acc_dict["account_type_id"])
            acc_dict["account_type"] = acc_type["name"] if acc_type else "Unknown"
            acc_dict["base_type"] = acc_type["base_type"] if acc_type else "Unknown"
            accounts_with_type.append(acc_dict)
        return accounts_with_type
    
    def get_account_types(self):
        query = "SELECT id, name, base_type FROM AccountTypes"
        return self.db_manager.execute_query(query, fetch_all=True)

    
    

    def _get_account_id(self, account_name: str, currency_id: Optional[int] = None, base_type_filter: Optional[Any] = None) -> Optional[int]:
        """
        Helper to get account ID from ChartOfAccounts by name (and optionally currency and base_type).
        base_type_filter can be a string or a tuple of strings.
        NOTE: This is a basic lookup. Robust account finding (e.g., by code,
        considering parent/child, or linking customers/vendors/items to specific CoA)
        might need more complex logic or dedicated methods/managers.
        """
        query = "SELECT coa.id FROM ChartOfAccounts coa"
        params = []
        conditions = []

        # AccountTypes name or base_type filter
        if base_type_filter:
            query += " JOIN AccountTypes at ON coa.account_type_id = at.id"
            if isinstance(base_type_filter, (list, tuple)):
                placeholders = ','.join('?' for _ in base_type_filter)
                # Check both name and base_type for flexibility, or choose one
                conditions.append(f"(at.name IN ({placeholders}) OR at.base_type IN ({placeholders}))")
                params.extend(base_type_filter)
                params.extend(base_type_filter) # Add again for base_type check
            else:
                 # Check both name and base_type
                conditions.append("(at.name = ? OR at.base_type = ?)")
                params.append(base_type_filter)
                params.append(base_type_filter) # Add again for base_type check


        conditions.append("coa.account_name = ?")
        params.append(account_name)

        # Assuming ChartOfAccounts has currency_id if needed for specific accounts
        if currency_id is not None:
            conditions.append("coa.currency_id = ?")
            params.append(currency_id)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        else:
             # Avoid querying without account name
             return None


        result = self.db_manager.execute_query(query, tuple(params), fetch_one=True, is_transaction_part=False)
        # Access by index 0 as result might be a simple tuple even with row_factory if only one column is selected
        return result[0] if result else None

    def _get_currency_id_by_code(self, currency_code: str) -> Optional[int]:
        """Helper to get Currency ID from Currencies table by code."""
        query = "SELECT id FROM Currencies WHERE currency_code = ?" # Use currency_code column name
        result = self.db_manager.execute_query(query, (currency_code,), fetch_one=True, is_transaction_part=False)
        return result[0] if result else None

    def _get_customer_id_by_name(self, full_name_company: str) -> Optional[int]: # Use Customers table and full_name_company
         """Helper to get Customer ID by name."""
         query = "SELECT id FROM Customers WHERE full_name_company = ?"
         result = self.db_manager.execute_query(query, (full_name_company,), fetch_one=True, is_transaction_part=False)
         return result[0] if result else None

    def _get_vendor_id_by_name(self, full_name_company: str) -> Optional[int]: # Use Vendors table and full_name_company
         """Helper to get Vendor ID by name."""
         query = "SELECT id FROM Vendors WHERE full_name_company = ?"
         result = self.db_manager.execute_query(query, (full_name_company,), fetch_one=True, is_transaction_part=False)
         return result[0] if result else None


    def _get_cash_bank_account_id_by_name(self, account_name: str) -> Optional[int]: # Use BankAccounts table
         """Helper to get Cash/Bank Account ID by name."""
         query = "SELECT id FROM BankAccounts WHERE account_name = ?"
         result = self.db_manager.execute_query(query, (account_name,), fetch_one=True, is_transaction_part=False)
         return result[0] if result else None
    
    def _get_account_id_by_code(self, account_code: str) -> Optional[int]:
        query = "SELECT id FROM ChartOfAccounts WHERE account_code = ? AND is_active = 1"
        result = self.db_manager.execute_query(query, (account_code,), fetch_one=True, is_transaction_part=False)
        return result['id'] if result else None


  

    # في ملف financial_voucher_manager.py
# استبدل هذه الدالة بالكامل أيضًا

        # قم باستبدال الدالة القديمة بهذه النسخة المحدثة بالكامل

    def post_payment_voucher(self, voucher_id: int, user_id: Optional[int]) -> bool:
        """
        [مُعدَّل] يرحل سند الصرف، ويتأكد من تطبيق سعر الصرف الصحيح
        بناءً على ما إذا كانت العملة أساسية أم لا.
        """
        self.db_manager.begin_transaction()
        try:
            # استرجاع بيانات السند الأساسية
            voucher_query = "SELECT * FROM PaymentVouchers WHERE id = ?"
            voucher = self.db_manager.execute_query(voucher_query, (voucher_id,), fetch_one=True, is_transaction_part=True)
            
            if not voucher: raise ValueError(f"لم يتم العثور على سند الصرف بالمعرف ID: {voucher_id}")
            if voucher['is_posted']: raise ValueError("هذا السند مرحل بالفعل.")

            # استرجاع بنود السند وطرق الدفع
            lines = self.db_manager.execute_query("SELECT * FROM PaymentVoucherLines WHERE payment_voucher_id = ?", (voucher_id,), fetch_all=True, is_transaction_part=True)
            methods = self.db_manager.execute_query("SELECT * FROM PaymentMethods WHERE payment_voucher_id = ?", (voucher_id,), fetch_all=True, is_transaction_part=True)

            if not lines or not methods:
                raise ValueError("السند غير مكتمل، لا يحتوي على بنود مدينة أو طرق دفع.")

            # --- بداية التعديل المطلوب ---
            # 1. التحقق من نوع العملة لتحديد سعر الصرف الفعلي
            currency_info = self.db_manager.execute_query(
                "SELECT is_base_currency FROM Currencies WHERE id = ?",
                (voucher['currency_id'],),
                fetch_one=True,
                is_transaction_part=True
            )

            effective_exchange_rate = Decimal('1.0') # القيمة الافتراضية هي 1.0
            
            # 2. إذا كانت العملة ليست أساسية، استخدم سعر الصرف المحفوظ في السند
            if currency_info and not currency_info['is_base_currency']:
                effective_exchange_rate = Decimal(str(voucher['exchange_rate']))
            
            # 3. إذا كانت العملة أساسية، سيتم استخدام القيمة الافتراضية 1.0، وهو المطلوب.
            # --- نهاية التعديل المطلوب ---

            je_lines = []
            
            # الطرف المدين للقيد: يتم حسابه باستخدام سعر الصرف الفعلي
            for line in lines:
                line_amount_base = Decimal(str(line['amount'])) * effective_exchange_rate
                je_lines.append({
                    'account_id': line['account_id'],
                    'description': line['description'] or f"سند صرف رقم {voucher['voucher_number']}",
                    'debit_amount': line_amount_base,
                    'credit_amount': Decimal('0.0')
                })

            # الطرف الدائن للقيد: يتم حسابه باستخدام سعر الصرف الفعلي
            for method in methods:
                method_amount_base = Decimal(str(method['amount'])) * effective_exchange_rate
                je_lines.append({
                    'account_id': method['account_id'],
                    'description': f"دفع للمستفيد: {voucher['payee_name']} - {method['notes']}",
                    'debit_amount': Decimal('0.0'),
                    'credit_amount': method_amount_base
                })

            # إنشاء القيد المحاسبي بالبيانات المحسوبة
            je_description = f"ترحيل سند صرف رقم: {voucher['voucher_number']} - {voucher['description']}"
            journal_id = self._create_and_post_journal_entry(
                journal_date=voucher['voucher_date'],
                description=je_description,
                lines_data=je_lines,
                created_by_user_id=user_id,
                source_document_type='PaymentVoucher',
                source_document_id=voucher_id
            )

            if journal_id is None:
                raise Exception("فشل إنشاء قيد اليومية المرتبط.")

            # تحديث حالة السند
            update_query = "UPDATE PaymentVouchers SET is_posted = 1, posted_at = ?, posted_by_user_id = ? WHERE id = ?"
            posted_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            self.db_manager.execute_query(update_query, (posted_at, user_id, voucher_id), is_transaction_part=True)

            print("[5] محاولة تسجيل الحركة في سجل الوردية...")
            if methods:
                payment_method_info = methods[0]
                cash_bank_account_id_to_log = payment_method_info['account_id']
                transaction_date_to_log = voucher['voucher_date']
                amount_to_log = float(voucher['total_amount'])
                description_to_log = f"سند صرف رقم {voucher['voucher_number']}"
                
                print("   [أ] البيانات التي سيتم إرسالها لدالة التسجيل:")
                print(f"      - cash_bank_account_id: {cash_bank_account_id_to_log} (Type: {type(cash_bank_account_id_to_log)})")
                print(f"      - transaction_date: {transaction_date_to_log}")
                print(f"      - transaction_type: 'Payment'")
                print(f"      - amount: {amount_to_log}")
                print(f"      - description: '{description_to_log}'")
                print(f"      - reference_type: 'PaymentVoucher'")
                print(f"      - reference_id: {voucher_id}")
                print(f"      - user_id: {user_id}")

                # استدعاء دالة التسجيل
                self.cash_bank_manager.log_bank_account_transaction(
                    cash_bank_account_id=cash_bank_account_id_to_log, # تم تغيير الاسم هنا ليتوافق مع الدالة
                    transaction_date=transaction_date_to_log,
                    transaction_type='Payment',
                    amount=amount_to_log,
                    description=description_to_log,
                    reference_type='PaymentVoucher',
                    reference_id=voucher_id,
                    user_id=user_id
                )
                print("   [ب] تم الانتهاء من استدعاء دالة التسجيل.")
            # --- نهاية الجزء التشخيصي ---

            self.db_manager.commit_transaction()
            log_details = {"number": voucher['voucher_number'], "journal_id": journal_id}
            self.activity_logger.log_activity(user_id, "VOUCHER_POSTED", "PaymentVouchers", voucher_id, log_details)
            return True

        except (ValueError, Exception) as e:
            self.db_manager.rollback_transaction()
            print(f"[فشل] حدث خطأ وتم عمل Rollback للمعاملة. الخطأ: {e}")
            print("--- [نهاية تتبع ترحيل سند الصرف مع خطأ] ---\n")
            raise e
        
    def _get_default_ar_account_id(self, customer_id: int) -> Optional[int]:
        # منطق أكثر قوة: جلب الحساب المرتبط بالعميل مباشرةً، أو الحساب الافتراضي
        customer_ar_id = self.db_manager.execute_query("SELECT ar_account_id FROM Customers WHERE id = ?", (customer_id,), fetch_one=True, is_transaction_part=True)
        if customer_ar_id and customer_ar_id['ar_account_id']:
            return customer_ar_id['ar_account_id']
        
        # إذا لم يكن هناك حساب مخصص، جلب الحساب الرقابي العام
        control_ar_id = self.db_manager.execute_query("SELECT id FROM ChartOfAccounts WHERE account_code = '112000'", fetch_one=True, is_transaction_part=True) # رمز حساب الذمم المدينة
        return control_ar_id['id'] if control_ar_id else None
    
    def _get_default_ap_account_id(self) -> Optional[int]:
        """Gets the default Accounts Payable control account ID."""
        # Look up based on configuration or account type base_type='Liabilities', name='حسابات الدائنون'
        return self._get_account_id("حسابات الدائنون", base_type_filter="Liabilities")

    # Add similar helpers for default income/expense accounts if needed for direct postings


   

    
   

    def delete_payment_voucher(self, voucher_id: int, user_id: Optional[int]) -> bool:
        """
        Deletes a payment voucher if it is not posted.
        """
        try:
            self.db_manager.begin_transaction()

            check_posted_query = "SELECT is_posted, voucher_number FROM PaymentVouchers WHERE id = ?"
            voucher_status = self.db_manager.execute_query(check_posted_query, (voucher_id,), fetch_one=True, is_transaction_part=True)

            if not voucher_status:
                raise ValueError("لم يتم العثور على السند.")
            if voucher_status['is_posted']:
                raise ValueError("لا يمكن حذف سند مرحل.")

            voucher_number = voucher_status['voucher_number']

            self.db_manager.execute_query("DELETE FROM PaymentVoucherLines WHERE payment_voucher_id = ?", (voucher_id,), is_transaction_part=True)
            self.db_manager.execute_query("DELETE FROM PaymentMethods WHERE payment_voucher_id = ?", (voucher_id,), is_transaction_part=True)
            self.db_manager.execute_query("DELETE FROM PaymentVoucherInvoices WHERE payment_voucher_id = ?", (voucher_id,), is_transaction_part=True)

            delete_query = "DELETE FROM PaymentVouchers WHERE id = ? AND is_posted = 0"
            rows_affected = self.db_manager.execute_query(delete_query, (voucher_id,), is_transaction_part=True)

            if rows_affected == 0:
                raise Exception("فشل حذف السند (ربما تم ترحيله أو حذفه بواسطة مستخدم آخر).")

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity(user_id, "VOUCHER_DELETED", "PaymentVouchers", voucher_id, {"number": voucher_number})
            return True

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error deleting payment voucher {voucher_id}: {e}")
            raise Exception(f"فشل حذف سند الصرف: {e}")
        
    def get_payment_vouchers_for_selection(self, limit=100, offset=0):
        """ Retrieves a list of payment vouchers for display in the main widget. """
        query = """
            SELECT pv.id, pv.voucher_number, pv.voucher_date, pv.payee_name, pv.total_amount, c.currency_code, pv.is_posted
            FROM PaymentVouchers pv
            JOIN Currencies c ON pv.currency_id = c.id
            ORDER BY pv.voucher_date DESC, pv.id DESC
            LIMIT ? OFFSET ?
        """
        return self.db_manager.execute_query(query, (limit, offset), fetch_all=True)

       
    # financial_voucher_manager.py
# داخل كلاس FinancialVoucherManager

    def get_payment_voucher_details(self, voucher_id: int) -> Dict[str, Any]:
        """ [مُصحَّح] يسترجع تفاصيل سند الصرف، بما في ذلك الفواتير المرتبطة. """
        details = {'voucher': None, 'lines': [], 'payment_methods': [], 'invoices': []}

        try:
            voucher_query = """
                SELECT pv.*, c.currency_code, u_created.username as created_by, u_posted.username as posted_by
                FROM PaymentVouchers pv
                JOIN Currencies c ON pv.currency_id = c.id
                LEFT JOIN Users u_created ON pv.created_by_user_id = u_created.id
                LEFT JOIN Users u_posted ON pv.posted_by_user_id = u_posted.id
                WHERE pv.id = ?
            """
            voucher_row = self.db_manager.execute_query(voucher_query, (voucher_id,), fetch_one=True)
            if not voucher_row: return details
            
            # --- بداية التصحيح ---
            details['voucher'] = dict(voucher_row)
            
            lines_query = """
                SELECT pvl.*, coa.account_code, coa.account_name
                FROM PaymentVoucherLines pvl
                JOIN ChartOfAccounts coa ON pvl.account_id = coa.id
                WHERE pvl.payment_voucher_id = ?
            """
            lines_rows = self.db_manager.execute_query(lines_query, (voucher_id,), fetch_all=True)
            details['lines'] = [dict(row) for row in lines_rows] if lines_rows else []
                    
            methods_query = """
                SELECT pvm.*, coa.account_code, coa.account_name
                FROM PaymentMethods pvm
                JOIN ChartOfAccounts coa ON pvm.account_id = coa.id
                WHERE pvm.payment_voucher_id = ?
            """
            methods_rows = self.db_manager.execute_query(methods_query, (voucher_id,), fetch_all=True)
            details['payment_methods'] = [dict(row) for row in methods_rows] if methods_rows else []
                    
            # vvvvvvvvvvvvvvvvvvv [ هذا هو الاستعلام الذي تم تصحيحه ] vvvvvvvvvvvvvvvvvvv
            invoices_query = """
                SELECT pvil.*, pi.invoice_number, pi.invoice_date, pi.total_amount as invoice_total
                FROM PaymentVoucherInvoices pvil
                JOIN PurchaseInvoices pi ON pvil.invoice_id = pi.id
                WHERE pvil.payment_voucher_id = ?
            """
            # ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
            invoices_rows = self.db_manager.execute_query(invoices_query, (voucher_id,), fetch_all=True)
            details['invoices'] = [dict(row) for row in invoices_rows] if invoices_rows else []
                    # --- نهاية التصحيح ---
        except Exception as e:
            print(f"Error fetching payment voucher details for ID {voucher_id}: {e}")
        return details


   
        
  
    def create_multi_payment_voucher(self, voucher_data: Dict[str, Any], lines_data: List[Dict[str, Any]], 
                                    payment_methods_data: List[Dict[str, Any]], invoices_data: List[Dict[str, Any]] = None, 
                                    user_id: Optional[int] = None) -> int:
        """
        إنشاء سند صرف متعدد مع دعم طرق دفع متعددة وربط بفواتير متعددة.
        
        Args:
            voucher_data (dict): بيانات رأس السند
            lines_data (list): قائمة ببنود السند (الحسابات المدينة)
            payment_methods_data (list): قائمة بطرق الدفع المستخدمة
            invoices_data (list, optional): قائمة بالفواتير المرتبطة بالسند
            user_id (int, optional): معرف المستخدم الذي ينشئ السند
        
        Returns:
            int: معرف السند الجديد
        """
        # التحقق من البيانات الأساسية
        if not voucher_data or not lines_data or not payment_methods_data:
            raise ValueError("بيانات السند غير مكتملة. يرجى التأكد من إدخال بيانات السند وبنود السند وطرق الدفع.")
        
        # التحقق من توازن السند (مجموع البنود = مجموع طرق الدفع)
        total_lines_amount = sum(float(line.get('amount', 0)) for line in lines_data)
        total_payment_methods_amount = sum(float(method.get('amount', 0)) for method in payment_methods_data)
        
        if abs(total_lines_amount - total_payment_methods_amount) > 0.01:
            raise ValueError(f"السند غير متوازن. مجموع البنود: {total_lines_amount}، مجموع طرق الدفع: {total_payment_methods_amount}")
        
        # التحقق من مبلغ السند الإجمالي
        voucher_amount = float(voucher_data.get('total_amount', 0))
        if abs(voucher_amount - total_lines_amount) > 0.01:
            raise ValueError(f"مبلغ السند الإجمالي ({voucher_amount}) لا يساوي مجموع البنود ({total_lines_amount}).")
        
        try:
            self.db_manager.begin_transaction()
            
            # 1. إنشاء رأس السند
            voucher_number = self._get_next_voucher_number("PV")
            accounting_period_id = self._get_open_accounting_period_id()
            
            header_query = """
                INSERT INTO PaymentVouchers (
                    voucher_number, voucher_date, payee_name, description, 
                    total_amount, currency_id, is_posted, created_at, 
                    created_by_user_id, accounting_period_id, is_multi_payment, parent_voucher_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            
            created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            voucher_id = self.db_manager.execute_query(
                header_query,
                (
                    voucher_number, 
                    voucher_data.get('voucher_date'), 
                    voucher_data.get('payee_name'), 
                    voucher_data.get('description', ''),
                    voucher_data.get('total_amount'),
                    voucher_data.get('currency_id'),
                    0,  # is_posted = 0 (غير مرحل)
                    created_at,
                    user_id,
                    accounting_period_id,
                    1,  # is_multi_payment = 1 (سند متعدد)
                    voucher_data.get('parent_voucher_id')  # قد يكون None إذا لم يكن مستورداً
                ),
                is_transaction_part=True
            )
            
            if voucher_id is None:
                raise Exception("فشل إنشاء رأس سند الصرف.")
            
            # 2. إضافة بنود السند (الحسابات المدينة)
            lines_query = """
                INSERT INTO PaymentVoucherLines (
                    payment_voucher_id, account_id, description, amount
                ) VALUES (?, ?, ?, ?)
            """
            
            lines_params = []
            for line in lines_data:
                account_id = line.get('account_id')
                if not account_id:
                    raise ValueError("معرف الحساب مفقود في أحد بنود السند.")
                
                lines_params.append((
                    voucher_id,
                    account_id,
                    line.get('description', ''),
                    line.get('amount', 0)
                ))
            
            self.db_manager.execute_query(lines_query, lines_params, is_transaction_part=True)
            
            # 3. إضافة طرق الدفع
            payment_methods_query = """
                INSERT INTO PaymentMethods (
                    payment_voucher_id, payment_type, account_id, amount,
                    reference_number, reference_date, bank_name, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """
            
            payment_methods_params = []
            for method in payment_methods_data:
                account_id = method.get('account_id')
                if not account_id:
                    raise ValueError("معرف حساب الدفع مفقود في إحدى طرق الدفع.")
                
                payment_methods_params.append((
                    voucher_id,
                    method.get('payment_type'),
                    account_id,
                    method.get('amount', 0),
                    method.get('reference_number', ''),
                    method.get('reference_date', None),
                    method.get('bank_name', ''),
                    method.get('notes', '')
                ))
            
            self.db_manager.execute_query(payment_methods_query, payment_methods_params, is_transaction_part=True)
            
            # 4. إضافة الفواتير المرتبطة (إذا وجدت)
            if invoices_data:
                invoices_query = """
                    INSERT INTO PaymentVoucherInvoices (
                        payment_voucher_id, invoice_id, paid_amount
                    ) VALUES (?, ?, ?)
                """
                
                invoices_params = []
                for invoice in invoices_data:
                    invoice_id = invoice.get('invoice_id')
                    if not invoice_id:
                        raise ValueError("معرف الفاتورة مفقود في إحدى الفواتير المرتبطة.")
                    
                    # التحقق من الرصيد المتبقي للفاتورة
                    remaining_balance = self.get_invoice_remaining_balance(invoice_id)
                    paid_amount = float(invoice.get('paid_amount', 0))
                    
                    if paid_amount > remaining_balance:
                        raise ValueError(f"المبلغ المدفوع للفاتورة رقم {invoice_id} ({paid_amount}) يتجاوز الرصيد المتبقي ({remaining_balance}).")
                    
                    invoices_params.append((
                        voucher_id,
                        invoice_id,
                        paid_amount
                    ))
                
                self.db_manager.execute_query(invoices_query, invoices_params, is_transaction_part=True)
            
            # 5. إتمام المعاملة
            self.db_manager.commit_transaction()
            
            # 6. تسجيل النشاط
            self._log_activity(
                user_id=user_id,
                activity_type="create_multi_payment_voucher",
                table_name="PaymentVouchers",
                record_id=voucher_id,
                details={"voucher_number": voucher_number, "is_multi_payment": True}
            )
            
            return voucher_id
            
        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"خطأ في إنشاء سند الصرف المتعدد: {e}")
            raise e
        
    
    def post_multi_payment_voucher(self, voucher_id: int, user_id: Optional[int] = None) -> bool:
        """
        ترحيل سند الصرف المتعدد وإنشاء القيود المحاسبية المناسبة.
        
        Args:
            voucher_id (int): معرف سند الصرف
            user_id (int, optional): معرف المستخدم الذي يقوم بالترحيل
        
        Returns:
            bool: نجاح العملية
        """
        try:
            # 1. استرجاع بيانات السند
            voucher_query = """
                SELECT v.*, c.currency_code
                FROM PaymentVouchers v
                JOIN Currencies c ON v.currency_id = c.id
                WHERE v.id = ?
            """
            voucher = self.db_manager.execute_query(voucher_query, (voucher_id,), fetch_one=True)
            
            if not voucher:
                raise ValueError(f"سند الصرف رقم {voucher_id} غير موجود.")
            
            if voucher['is_posted']:
                raise ValueError(f"سند الصرف رقم {voucher_id} مرحل مسبقاً.")
            
            # 2. استرجاع بنود السند (الحسابات المدينة)
            lines_query = """
                SELECT l.*, coa.account_name
                FROM PaymentVoucherLines l
                JOIN ChartOfAccounts coa ON l.account_id = coa.id
                WHERE l.payment_voucher_id = ?
            """
            lines = self.db_manager.execute_query(lines_query, (voucher_id,), fetch_all=True)
            
            # 3. استرجاع طرق الدفع (الحسابات الدائنة)
            payment_methods_query = """
                SELECT pm.*, coa.account_name
                FROM PaymentMethods pm
                JOIN ChartOfAccounts coa ON pm.account_id = coa.id
                WHERE pm.payment_voucher_id = ?
            """
            payment_methods = self.db_manager.execute_query(payment_methods_query, (voucher_id,), fetch_all=True)
            
            # 4. إنشاء بيانات القيد المحاسبي
            journal_date = voucher['voucher_date']
            journal_description = f"قيد سند صرف رقم {voucher['voucher_number']}: {voucher['description']}"
            
            journal_lines = []
            
            # إضافة البنود المدينة
            for line in lines:
                journal_lines.append({
                    'account_id': line['account_id'],
                    'description': line['description'] or f"سند صرف رقم {voucher['voucher_number']}",
                    'debit_amount': float(line['amount']),
                    'credit_amount': 0
                })
            
            # إضافة طرق الدفع (دائنة)
            for method in payment_methods:
                journal_lines.append({
                    'account_id': method['account_id'],
                    'description': method['notes'] or f"سند صرف رقم {voucher['voucher_number']}",
                    'debit_amount': 0,
                    'credit_amount': float(method['amount'])
                })
            
            # 5. إنشاء القيد المحاسبي
            journal_id = self._create_and_post_journal_entry(
                journal_date=journal_date,
                description=journal_description,
                lines_data=journal_lines,
                created_by_user_id=user_id,
                source_document_type='PaymentVoucher',
                source_document_id=voucher_id
            )
            
            if not journal_id:
                raise Exception("فشل إنشاء القيد المحاسبي لسند الصرف.")
            
            # 6. تحديث حالة السند إلى مرحل
            update_query = """
                UPDATE PaymentVouchers
                SET is_posted = 1, posted_at = ?, posted_by_user_id = ?
                WHERE id = ?
            """
            
            posted_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            self.db_manager.execute_query(update_query, (posted_at, user_id, voucher_id))
            
            # 7. تحديث حالة الفواتير المرتبطة (إذا وجدت)
            self._update_linked_invoices_status(voucher_id)
            
            # 8. تسجيل النشاط
            self._log_activity(
                user_id=user_id,
                activity_type="post_multi_payment_voucher",
                table_name="PaymentVouchers",
                record_id=voucher_id,
                details={"voucher_number": voucher['voucher_number'], "journal_id": journal_id}
            )
            
            return True
            
        except Exception as e:
            print(f"خطأ في ترحيل سند الصرف المتعدد: {e}")
            raise e
 

    def import_payment_voucher(self, source_voucher_id: int):
        """ Imports data from a previous payment voucher to pre-fill a new one. """
        # This needs to fetch details of the source voucher and return them
        # in a format suitable for the PaymentVoucherDialog to load.
        # It should NOT save anything, just retrieve data.
        details = self.get_payment_voucher_details(source_voucher_id)
        if not details or not details['voucher']:
            raise ValueError("لم يتم العثور على السند المصدر للاستيراد.")

        # Remove fields that shouldn't be copied directly (like ID, posted status, journal ID)
        imported_data = details.copy()
        imported_data['voucher'].pop('id', None)
        imported_data['voucher'].pop('voucher_number', None)
        imported_data['voucher'].pop('is_posted', None)
        imported_data['voucher'].pop('posted_at', None)
        imported_data['voucher'].pop('posted_by_user_id', None)
        imported_data['voucher'].pop('journal_id', None)
        imported_data['voucher'].pop('created_at', None)
        imported_data['voucher'].pop('created_by_user_id', None)
        imported_data['voucher'].pop('updated_at', None)
        imported_data['voucher'].pop('updated_by_user_id', None)

        # Clear IDs from lines, methods, invoices as they will be new records
        for line in imported_data.get('lines', []): line.pop('id', None); line.pop('payment_voucher_id', None)
        for method in imported_data.get('payment_methods', []): method.pop('id', None); method.pop('payment_voucher_id', None)
        # Invoice links probably shouldn't be imported directly, maybe just the vendor?
        imported_data['invoices'] = []

        return imported_data
    
    def update_invoice_payment_status(self, invoice_id, paid_amount):
        """
        تحديث حالة دفع الفاتورة بعد إضافة دفعة.
        
        Args:
            invoice_id (int): معرف الفاتورة
            paid_amount (float): المبلغ المدفوع
        """
        # تحديث حالة الدفع للفاتورة
        pass



    def get_invoice_remaining_balance(self, invoice_id: int) -> float:
        """
        استرجاع الرصيد المتبقي للفاتورة.
        
        Args:
            invoice_id (int): معرف الفاتورة
        
        Returns:
            float: الرصيد المتبقي
        """
        try:
            query = """
                SELECT 
                    pi.total_amount,
                    COALESCE(SUM(pvi.paid_amount), 0) as paid_amount
                FROM 
                    PurchaseInvoices pi
                LEFT JOIN 
                    PaymentVoucherInvoices pvi ON pi.id = pvi.invoice_id
                LEFT JOIN 
                    PaymentVouchers pv ON pvi.payment_voucher_id = pv.id AND pv.is_posted = 1
                WHERE 
                    pi.id = ?
                GROUP BY 
                    pi.id
            """
            
            result = self.db_manager.execute_query(query, (invoice_id,), fetch_one=True)
            
            if not result:
                raise ValueError(f"الفاتورة رقم {invoice_id} غير موجودة.")
            
            total_amount = float(result['total_amount'])
            paid_amount = float(result['paid_amount'])
            
            return total_amount - paid_amount
            
        except Exception as e:
            print(f"خطأ في استرجاع الرصيد المتبقي للفاتورة: {e}")
            return 0.0
        

    def _update_linked_invoices_status(self, voucher_id: int) -> None:
        """
        تحديث حالة الفواتير المرتبطة بسند الصرف.
        
        Args:
            voucher_id (int): معرف سند الصرف
        """
        try:
            # 1. استرجاع الفواتير المرتبطة بالسند
            query = """
                SELECT 
                    pvi.invoice_id,
                    pvi.paid_amount,
                    pi.total_amount
                FROM 
                    PaymentVoucherInvoices pvi
                JOIN 
                    PurchaseInvoices pi ON pvi.invoice_id = pi.id
                WHERE 
                    pvi.payment_voucher_id = ?
            """
            
            invoices = self.db_manager.execute_query(query, (voucher_id,), fetch_all=True)
            
            # 2. تحديث حالة كل فاتورة
            for invoice in invoices:
                invoice_id = invoice['invoice_id']
                
                # استرجاع إجمالي المدفوع للفاتورة
                total_paid_query = """
                    SELECT 
                        COALESCE(SUM(pvi.paid_amount), 0) as total_paid
                    FROM 
                        PaymentVoucherInvoices pvi
                    JOIN 
                        PaymentVouchers pv ON pvi.payment_voucher_id = pv.id
                    WHERE 
                        pvi.invoice_id = ? AND
                        pv.is_posted = 1
                """
                
                total_paid_result = self.db_manager.execute_query(total_paid_query, (invoice_id,), fetch_one=True)
                total_paid = float(total_paid_result['total_paid'])
                total_amount = float(invoice['total_amount'])
                
                # تحديد حالة الدفع
                payment_status = 'Unpaid'
                if total_paid >= total_amount:
                    payment_status = 'Paid'
                elif total_paid > 0:
                    payment_status = 'Partially_Paid'
                
                # تحديث حالة الفاتورة
                update_query = """
                    UPDATE PurchaseInvoices
                    SET payment_status = ?, paid_amount = ?
                    WHERE id = ?
                """
                
                self.db_manager.execute_query(update_query, (payment_status, total_paid, invoice_id))
                
        except Exception as e:
            print(f"خطأ في تحديث حالة الفواتير المرتبطة: {e}")
            # لا نرفع الاستثناء هنا لتجنب إفشال عملية ترحيل السند

     
   
    def create_receipt_voucher(self, voucher_data: Dict[str, Any]) -> Optional[int]:
        """
        [مُصحح] إنشاء سند قبض جديد في حالة 'مسودة' مع استخدام الحقول الصحيحة.
        """
        header_info = voucher_data.get("header", {})
        invoice_allocations = voucher_data.get("invoice_allocations", {})
        direct_income_lines = voucher_data.get("direct_income_lines", [])
        user_id = header_info.get("created_by_id")

        if not all(k in header_info for k in ['voucher_date', 'currency_id', 'cash_bank_account_id']) or header_info.get('amount_received', 0) <= 0:
            raise ValueError("البيانات الأساسية في رأس السند (التاريخ، العملة، حساب الإيداع، المبلغ) غير مكتملة.")

        try:
            self.db_manager.begin_transaction()
            
            voucher_number = self._get_next_voucher_number("RV")
            
            total_received = Decimal(str(header_info.get('amount_received', '0')))
            exchange_rate = Decimal(str(header_info.get('exchange_rate', '1.0')))
            base_amount = total_received * exchange_rate

            query_header = """
                INSERT INTO ReceiptVouchers (
                    voucher_number, voucher_date, customer_id, payer_name, amount_received,
                    currency_id, payment_method, cash_bank_account_id, description, status, 
                    created_by_user_id, exchange_rate, amount_received_base_currency
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            params_header = (
                voucher_number,
                header_info.get('voucher_date'),
                header_info.get('customer_id'),
                header_info.get('payer_name'), 
                float(total_received),
                header_info.get('currency_id'),
                header_info.get('payment_method'),
                header_info.get('cash_bank_account_id'),
                header_info.get('description', ''),
                'Draft',
                user_id,
                float(exchange_rate),
                float(base_amount)
            )

            receipt_voucher_id = self.db_manager.execute_query(query_header, params_header, is_transaction_part=True)
            if not receipt_voucher_id:
                raise Exception("فشل إنشاء رأس سند القبض في قاعدة البيانات.")

            if invoice_allocations:
                link_query = "INSERT INTO ReceiptVoucherInvoiceLinks (receipt_voucher_id, sales_invoice_id, amount_applied) VALUES (?, ?, ?)"
                for inv_id, applied_amount in invoice_allocations.items():
                    if float(applied_amount) > 0:
                        self.db_manager.execute_query(link_query, (receipt_voucher_id, int(inv_id), float(applied_amount)), is_transaction_part=True)

            if direct_income_lines:
                income_query = "INSERT INTO ReceiptVoucherDirectIncomeLines (receipt_voucher_id, chart_of_account_id, amount, description) VALUES (?, ?, ?, ?)"
                for line in direct_income_lines:
                    self.db_manager.execute_query(income_query, (receipt_voucher_id, line['chart_of_account_id'], line['amount'], line['description']), is_transaction_part=True)

            self.db_manager.commit_transaction()

            log_details = {"number": voucher_number, "amount": float(total_received)}
            
            # <<< تم التصحيح هنا: التأكد من أن ترتيب المعاملات صحيح
            self._log_activity(user_id, "VOUCHER_CREATED", "ReceiptVouchers", receipt_voucher_id, log_details)
            
            return receipt_voucher_id

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error creating Receipt Voucher Draft: {e}")
            raise

    def update_receipt_voucher(self, voucher_id: int, voucher_data: Dict[str, Any], user_id: Optional[int]) -> bool:
        """
        Updates a Receipt Voucher only if its status is 'Draft'.
        voucher_data: dict containing fields to update. Includes 'invoice_links' for replacing links.
        """
        print(f"FinancialVoucherManager: Updating Receipt Voucher ID {voucher_id} Draft with data: {voucher_data}")

        # 1. Get current status to ensure it's Draft
        current_status_row = self.db_manager.execute_query("SELECT status FROM ReceiptVouchers WHERE id = ?", (voucher_id,), fetch_one=True, is_transaction_part=False)
        if not current_status_row or current_status_row['status'] != 'Draft':
             print(f"FinancialVoucherManager: Receipt Voucher ID {voucher_id} not found or not in Draft status. Cannot update.")
             return False

        fields = []
        params = []
        update_details = {}

        # Add fields from voucher_data that are allowed to be updated in Draft status
        # Use actual column names
        if 'voucher_date' in voucher_data:
             fields.append("voucher_date = ?")
             params.append(voucher_data['voucher_date'])
             update_details['voucher_date'] = voucher_data['voucher_date']
        if 'customer_id' in voucher_data:
             fields.append("customer_id = ?")
             params.append(voucher_data['customer_id'])
             update_details['customer_id'] = voucher_data['customer_id']
        if 'payer_name' in voucher_data:
             fields.append("payer_name = ?")
             params.append(voucher_data['payer_name'])
             update_details['payer_name'] = voucher_data['payer_name']
        if 'amount_received' in voucher_data: # Use amount_received
             fields.append("amount_received = ?")
             params.append(voucher_data['amount_received'])
             update_details['amount_received'] = voucher_data['amount_received']
        # ... add other updateable fields like currency_id, payment_method, cash_bank_account_id, check info, description

        if not fields and 'invoice_links' not in voucher_data:
             print("FinancialVoucherManager: No valid fields or invoice links provided to update for Receipt Voucher.")
             return False

        try:
            self.db_manager.begin_transaction() # Start transaction

            # Update header if there are fields to update
            if fields:
                query = f"UPDATE ReceiptVouchers SET {', '.join(fields)}, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND status = 'Draft'"
                params.append(voucher_id)
                success = self.db_manager.execute_query(query, tuple(params), is_transaction_part=True)
                # success for UPDATE returns rowcount. 0 means no rows affected (e.g., no changes)
                if success is None: # Error occurred in query execution
                     raise Exception(f"فشل تحديث رأس سند القبض ID {voucher_id}.")
                if success == 0:
                     print(f"FinancialVoucherManager: Warning - RV header update resulted in no changes for ID {voucher_id}.")


            # Handle update/replacement of invoice links if provided
            if 'invoice_links' in voucher_data:
                 invoice_links = voucher_data.get('invoice_links', []) # Use 'invoice_links' key
                 try:
                      # Delete old links for this voucher
                      delete_link_query = "DELETE FROM ReceiptVoucherInvoiceLinks WHERE receipt_voucher_id = ?"
                      self.db_manager.execute_query(delete_link_query, (voucher_id,), is_transaction_part=True)

                      # Insert new links
                      if invoice_links: # If the new list is not empty
                            link_query = "INSERT INTO ReceiptVoucherInvoiceLinks (receipt_voucher_id, sales_invoice_id, amount_applied) VALUES (?, ?, ?)" # Use amount_applied
                            link_params = [(voucher_id, link['sales_invoice_id'], link['amount_applied']) for link in invoice_links] # Use amount_applied
                            for lp in link_params:
                                 self.db_manager.execute_query(link_query, lp, is_transaction_part=True)
                      print(f"FinancialVoucherManager: Invoice links updated for RV ID {voucher_id}.")
                 except Exception as e:
                      # If linking fails, rollback the entire update
                      self.db_manager.rollback_transaction()
                      self._log_activity(user_id, "RECEIPT_VOUCHER_UPDATE_FAILED", table_name="ReceiptVouchers", record_id=voucher_id, details={"error": f"Failed to update invoice links: {e}", **update_details})
                      print(f"FinancialVoucherManager: Error updating invoice links for RV ID {voucher_id}. Transaction rolled back.")
                      raise Exception(f"فشل تحديث روابط الفواتير: {e}") # Re-raise error


            self.db_manager.commit_transaction() # Commit transaction

            # Log activity after successful commit
            self._log_activity(user_id, "RECEIPT_VOUCHER_UPDATED", table_name="ReceiptVouchers", record_id=voucher_id, details={"updated_fields": update_details, "invoice_links_updated": 'invoice_links' in voucher_data})

            print(f"FinancialVoucherManager: Receipt Voucher ID {voucher_id} updated successfully.")
            return True

        except Exception as e:
             self.db_manager.rollback_transaction() # Rollback transaction
             self._log_activity(user_id, "RECEIPT_VOUCHER_UPDATE_FAILED", table_name="ReceiptVouchers", record_id=voucher_id, details={"error": str(e), "updated_fields": update_details, "invoice_links_provided": 'invoice_links' in voucher_data})
             print(f"FinancialVoucherManager: Error updating Receipt Voucher ID {voucher_id}: {e}")
             return False

 

    # في ملف: modules/financial_vouchers/financial_voucher_manager.py

    def get_unpaid_or_partially_paid_sales_invoices(self, customer_id: int, currency_id: int) -> List[Dict[str, Any]]:
        """
        [مُصحح] يسترجع فواتير المبيعات غير المسددة أو المسددة جزئياً.
        يقوم بحساب الرصيد المتبقي ديناميكياً من سندات القبض المرتبطة والمرحّلة.
        """
        # هذا الاستعلام يستخدم استعلاماً فرعياً لحساب إجمالي المبالغ المدفوعة من جدول
        # ReceiptVoucherInvoiceLinks فقط للسندات التي حالتها 'Posted'.
        query = """
            SELECT
                iwb.id,
                iwb.invoice_number,
                iwb.invoice_date,
                iwb.total_amount,
                iwb.currency_id,
                iwb.balance_due
            FROM (
                SELECT
                    si.id,
                    si.invoice_number,
                    si.invoice_date,
                    si.total_amount,
                    si.currency_id,
                    (
                        si.total_amount - COALESCE(
                            (SELECT SUM(rvil.amount_applied)
                             FROM ReceiptVoucherInvoiceLinks rvil
                             JOIN ReceiptVouchers rv ON rvil.receipt_voucher_id = rv.id
                             WHERE rvil.sales_invoice_id = si.id AND rv.status = 'Posted'), 0
                        )
                    ) as balance_due
                FROM SalesInvoices si
                WHERE si.customer_id = ?
                  AND si.currency_id = ?
                  AND si.status NOT IN ('Paid', 'Cancelled')
            ) AS iwb
            WHERE iwb.balance_due > 0.01
            ORDER BY iwb.invoice_date;
        """
        try:
            results = self.db_manager.execute_query(query, (customer_id, currency_id), fetch_all=True)
            
            invoices = []
            if results:
                for row in results:
                    invoice_dict = dict(row) 
                    invoices.append({
                        'id': invoice_dict['id'],
                        'invoice_number': invoice_dict['invoice_number'],
                        'invoice_date': str(invoice_dict['invoice_date']),
                        'total_amount': float(invoice_dict['total_amount']),
                        'balance_due': round(float(invoice_dict['balance_due']), 2)
                    })
            return invoices
        except Exception as e:
            print(f"Error in get_unpaid_or_partially_paid_sales_invoices: {e}")
            raise

    def get_credit_accounts_for_selection(self):
        """ 
        [جديد] يجلب الحسابات التي يمكن استخدامها في الجانب الدائن لسند القبض.
        """
        query = """
            SELECT
                coa.id, coa.account_code, coa.account_name,
                at.base_type
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
            WHERE coa.is_active = 1
            AND coa.allow_manual_entry = 1
            ORDER BY coa.account_code
        """
        accounts = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(acc) for acc in accounts]


    def save_receipt_voucher(self, voucher_data: Dict[str, Any], credit_lines_data: List[Dict[str, Any]], debit_info_data: Dict[str, Any]) -> tuple[int, str]:
        """
        [جديد ومُعاد هيكلته] يحفظ سند قبض جديد أو يحدث سندًا موجودًا.
        """
        voucher_id = voucher_data.get('voucher_id')
        user_id = voucher_data.get('user_id')
        is_new = voucher_id is None

        # --- التحقق من صحة البيانات ---
        if not all(k in voucher_data for k in ['voucher_date', 'payer_name', 'currency_id']):
            raise ValueError("بيانات رأس السند (التاريخ، المستلم، العملة) غير كاملة.")
        if not credit_lines_data:
            raise ValueError("يجب إضافة بند دائن واحد على الأقل.")
        if not debit_info_data or not debit_info_data.get('deposit_account_id'):
            raise ValueError("يجب تحديد حساب الإيداع.")

        # --- حساب المجاميع ---
        total_amount = Decimal(str(voucher_data.get('total_amount', '0')))
        exchange_rate = Decimal(str(voucher_data.get('exchange_rate', '1.0')))
        total_amount_base = total_amount * exchange_rate

        # التحقق من توازن السند
        total_credit = sum(Decimal(str(line.get('amount', 0))) for line in credit_lines_data)
        if abs(total_amount - total_credit) > Decimal('0.01'):
            raise ValueError(f"إجمالي السند ({total_amount}) لا يساوي مجموع البنود الدائنة ({total_credit}).")

        try:
            self.db_manager.begin_transaction()
            accounting_period_id = self._get_open_accounting_period_id()
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            if is_new:
                voucher_number = self._get_next_voucher_number("RV")
                # تم تبسيط جدول سندات القبض ليشبه سندات الصرف
                header_query = """
                    INSERT INTO ReceiptVouchers (
                        voucher_number, voucher_date, payer_name, payer_type, customer_id,
                        description, currency_id, total_amount, exchange_rate, total_amount_base_currency,
                        deposit_account_id, status, is_posted,
                        accounting_period_id, created_by_user_id, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                voucher_id = self.db_manager.execute_query(
                    header_query,
                    (
                        voucher_number, voucher_data['voucher_date'], voucher_data['payer_name'], voucher_data['payer_type'],
                        voucher_data.get('customer_id'), voucher_data.get('description'), voucher_data['currency_id'],
                        total_amount, exchange_rate, total_amount_base,
                        debit_info_data['deposit_account_id'], 'Draft', 0,
                        accounting_period_id, user_id, current_time
                    ),
                    is_transaction_part=True
                )
                if not voucher_id: raise Exception("فشل إنشاء رأس سند القبض.")
                log_action = "Receipt Voucher Created"
            else:
                # منطق التحديث (إذا كان السند غير مرحل)
                if self.db_manager.execute_query("SELECT is_posted FROM ReceiptVouchers WHERE id = ?", (voucher_id,), fetch_one=True)['is_posted']:
                    raise ValueError("لا يمكن تعديل سند مرحل.")
                
                voucher_number = voucher_data.get('voucher_number', '')
                header_query = """
                    UPDATE ReceiptVouchers SET 
                        voucher_date=?, payer_name=?, payer_type=?, customer_id=?, description=?, 
                        currency_id=?, total_amount=?, exchange_rate=?, total_amount_base_currency=?,
                        deposit_account_id=?, updated_by_user_id=?, updated_at=? 
                    WHERE id=? AND is_posted=0
                """
                params = (
                    voucher_data['voucher_date'], voucher_data['payer_name'], voucher_data['payer_type'], voucher_data.get('customer_id'),
                    voucher_data.get('description'), voucher_data['currency_id'], total_amount, exchange_rate, total_amount_base,
                    debit_info_data['deposit_account_id'], user_id, current_time, voucher_id
                )
                rows_affected = self.db_manager.execute_query(header_query, params, is_transaction_part=True)
                if rows_affected == 0: raise Exception("فشل تحديث رأس السند أو أن السند مرحل.")
                log_action = "Receipt Voucher Updated"
                
                # حذف البنود القديمة لإعادة إضافتها
                self.db_manager.execute_query("DELETE FROM ReceiptVoucherCreditLines WHERE receipt_voucher_id = ?", (voucher_id,), is_transaction_part=True)

            # إضافة البنود الدائنة الجديدة
            line_query = "INSERT INTO ReceiptVoucherCreditLines (receipt_voucher_id, account_id, description, amount) VALUES (?, ?, ?, ?)"
            for line in credit_lines_data:
                self.db_manager.execute_query(line_query, (voucher_id, line['account_id'], line.get('description', ''), line['amount']), is_transaction_part=True)

            self.db_manager.commit_transaction()
            log_details = {"number": voucher_number, "amount": float(total_amount)}
            self.activity_logger.log_activity(user_id, log_action, "ReceiptVouchers", voucher_id, log_details)
            return voucher_id, voucher_number

        except Exception as e:
            self.db_manager.rollback_transaction()
            raise Exception(f"فشل حفظ سند القبض: {e}")

    def get_receipt_vouchers_list(self) -> List[sqlite3.Row]:
        """
        [مُصحح] يجلب قائمة ملخصة بسندات القبض باستخدام أسماء الحقول الصحيحة.
        """
        query = """
            SELECT 
                rv.id, rv.voucher_number, rv.voucher_date, rv.amount_received, 
                c.symbol as currency_symbol, rv.status,
                CASE
                   WHEN rv.customer_id IS NOT NULL THEN (SELECT full_name_company FROM Customers WHERE id = rv.customer_id)
                   ELSE rv.payer_name
                END as payer_entity_name,
                ba.account_name as cash_bank_account_name
            FROM ReceiptVouchers rv
            LEFT JOIN Currencies c ON rv.currency_id = c.id
            LEFT JOIN BankAccounts ba ON rv.cash_bank_account_id = ba.id
            ORDER BY rv.voucher_date DESC, rv.voucher_number DESC
        """
        return self.db_manager.execute_query(query, fetch_all=True, is_transaction_part=False)

    def get_receipt_voucher_details(self, voucher_id: int) -> Optional[Dict[str, Any]]:
        """
        [مُصحح] جلب كل تفاصيل سند قبض معين مع استخدام أسماء الحقول الصحيحة.
        """
        header_row = self.db_manager.execute_query(
            """
            SELECT rv.*, c.currency_code, c.symbol as currency_symbol,
                   cust.full_name_company as customer_name,
                   ba.account_name as cash_bank_account_name
            FROM ReceiptVouchers rv
            LEFT JOIN Currencies c ON rv.currency_id = c.id
            LEFT JOIN Customers cust ON rv.customer_id = cust.id
            LEFT JOIN BankAccounts ba ON rv.cash_bank_account_id = ba.id
            WHERE rv.id = ?
            """, (voucher_id,), fetch_one=True)

        if not header_row:
            return None

        details = {'header': dict(header_row)}

        # استرجاع بنود الفواتير المرتبطة (لأنها موجودة في مخططك)
        invoice_links_rows = self.db_manager.execute_query("SELECT rvil.*, si.invoice_number FROM ReceiptVoucherInvoiceLinks rvil JOIN SalesInvoices si ON rvil.sales_invoice_id = si.id WHERE rvil.receipt_voucher_id = ?", (voucher_id,), fetch_all=True)
        details["invoice_links"] = [dict(row) for row in invoice_links_rows] if invoice_links_rows else []

        # استرجاع بنود الإيراد المباشر (لأنها موجودة في مخططك)
        income_lines_rows = self.db_manager.execute_query("SELECT rvdil.*, coa.account_name FROM ReceiptVoucherDirectIncomeLines rvdil JOIN ChartOfAccounts coa ON rvdil.chart_of_account_id = coa.id WHERE rvdil.receipt_voucher_id = ?", (voucher_id,), fetch_all=True)
        details["direct_income_lines"] = [dict(row) for row in income_lines_rows] if income_lines_rows else []
        
        return details

    def delete_receipt_voucher(self, voucher_id: int, user_id: Optional[int]) -> bool:
        """
        [مُعدل] حذف سند قبض طالما كان غير مرحل.
        """
        self.db_manager.begin_transaction()
        try:
            voucher = self.db_manager.execute_query("SELECT is_posted, voucher_number FROM ReceiptVouchers WHERE id = ?", (voucher_id,), fetch_one=True, is_transaction_part=True)

            if not voucher: raise ValueError("السند غير موجود.")
            if voucher['is_posted']: raise ValueError("لا يمكن حذف سند مرحل.")

            self.db_manager.execute_query("DELETE FROM ReceiptVoucherCreditLines WHERE receipt_voucher_id = ?", (voucher_id,), is_transaction_part=True)
            rows_affected = self.db_manager.execute_query("DELETE FROM ReceiptVouchers WHERE id = ?", (voucher_id,), is_transaction_part=True)
            
            if rows_affected > 0:
                self.db_manager.commit_transaction()
                self.activity_logger.log_activity(user_id, "VOUCHER_DELETED", "ReceiptVouchers", voucher_id, {"number": voucher['voucher_number']})
                return True
            else:
                raise Exception("فشل حذف السند من قاعدة البيانات.")

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error deleting receipt voucher {voucher_id}: {e}")
            raise

    def confirm_receipt_voucher(self, voucher_id: int, user_id: Optional[int]) -> bool:
        """
        [مُصحح] ترحيل سند قبض مسودة، مما يؤدي إلى إنشاء قيد محاسبي.
        """
        self.db_manager.begin_transaction()
        try:
            voucher_details = self.get_receipt_voucher_details(voucher_id)

            # <<< تم التصحيح هنا: استخدام مفتاح 'header' الصحيح بدلاً من 'voucher'
            if not voucher_details or voucher_details['header'].get("status") != "Draft":
                raise ValueError("لا يمكن ترحيل السند. إما أنه غير موجود أو ليس في حالة مسودة.")

            journal_lines = []
            header = voucher_details['header']
            
            amount_base_currency = Decimal(str(header.get("amount_received_base_currency", 0.0)))
            if amount_base_currency <= 0:
                amount_received = Decimal(str(header.get("amount_received", 0.0)))
                exchange_rate = Decimal(str(header.get("exchange_rate", "1.0")))
                amount_base_currency = amount_received * exchange_rate
            
            if amount_base_currency <= 0:
                raise ValueError("قيمة القيد تساوي صفر. لا يمكن إنشاء قيد فارغ.")

            # الطرف المدين (حساب الإيداع)
            debit_account_coa_id = self._get_bank_account_coa_id(header['cash_bank_account_id'])
            if not debit_account_coa_id:
                raise ValueError("لم يتم ربط حساب الإيداع بحساب في دليل الحسابات.")

            journal_lines.append({
                'account_id': debit_account_coa_id,
                'description': f"إيداع من سند قبض رقم {header.get('voucher_number')}",
                'debit_amount': float(amount_base_currency),
                'credit_amount': 0.0
            })
            
            # الطرف الدائن
            if voucher_details.get('invoice_links'):
                # في حالة سداد الفواتير، الطرف الدائن هو حساب الذمم المدينة
                ar_account_id = self._get_default_ar_account_id(header.get('customer_id'))
                if not ar_account_id:
                    raise ValueError("لم يتم تحديد حساب الذمم المدينة (العملاء) الافتراضي.")
                journal_lines.append({
                    'account_id': ar_account_id,
                    'description': f"سداد من العميل: {header.get('customer_name')}",
                    'debit_amount': 0.0,
                    'credit_amount': float(amount_base_currency)
                })
            elif voucher_details.get('direct_income_lines'):
                # في حالة الإيراد المباشر، الطرف الدائن هو حساب الإيراد نفسه
                for income_line in voucher_details.get('direct_income_lines'):
                    journal_lines.append({
                        'account_id': income_line['chart_of_account_id'],
                        'description': income_line.get('description') or f"إيراد مباشر من {header.get('payer_name')}",
                        'debit_amount': 0.0,
                        'credit_amount': float(amount_base_currency) # المبلغ الكامل للسند
                    })
            else:
                raise ValueError("لا يمكن تحديد الطرف الدائن للسند (لا يوجد تخصيص فواتير أو بنود إيراد).")

            journal_id = self._create_and_post_journal_entry(
                journal_date=header.get("voucher_date"),
                description=f"قيد ترحيل سند قبض رقم {header.get('voucher_number')}",
                lines_data=journal_lines,
                created_by_user_id=user_id,
                source_document_type="ReceiptVoucher",
                source_document_id=voucher_id
            )

            if not journal_id:
                raise Exception("فشل إنشاء القيد المحاسبي المرتبط بالسند.")

            # تحديث حالة السند وحقول الترحيل
            update_voucher_query = "UPDATE ReceiptVouchers SET status = 'Posted', journal_id = ? WHERE id = ?"
            self.db_manager.execute_query(update_voucher_query, (journal_id, voucher_id), is_transaction_part=True)
            
            # تسجيل الحركة في سجل الخزينة/البنك
            self.cash_bank_manager.log_bank_account_transaction(
                cash_bank_account_id=header['cash_bank_account_id'],
                transaction_date=header['voucher_date'],
                transaction_type='Receipt',
                amount=float(header['amount_received']),
                description=f"سند قبض رقم {header['voucher_number']}",
                reference_type='ReceiptVoucher',
                reference_id=voucher_id,
                user_id=user_id
            )

            self.db_manager.commit_transaction()
            log_details = {"journal_id": journal_id, "number": header.get('voucher_number')}
            self._log_activity(user_id, "VOUCHER_POSTED", "ReceiptVouchers", voucher_id, log_details)
            return True

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error confirming Receipt Voucher {voucher_id}: {e}")
            raise e
        
    def cancel_receipt_voucher(self, voucher_id: int, reason: Optional[str], user_id: Optional[int]) -> bool:
        """[مُعدل] يلغي سند قبض ويقوم بعمل قيد عكسي إذا كان مرحلاً."""
        self.db_manager.begin_transaction()
        try:
            voucher_details = self.get_receipt_voucher_details(voucher_id)
            if not voucher_details: raise ValueError("السند غير موجود.")
            
            voucher_header = voucher_details.get("voucher",{})
            if voucher_header.get("status") == "Cancelled":
                raise ValueError("السند ملغي بالفعل.")

            reversing_journal_id = None
            if voucher_header.get("is_posted"):
                 original_journal_id = voucher_header.get("journal_id") 
                 if not original_journal_id: raise Exception("السند المرحل لا يحتوي على قيد مرتبط.")

                 original_entry_details = self.get_journal_entry_details(original_journal_id)
                 if not original_entry_details: raise Exception("لم يتم العثور على القيد الأصلي.")

                 reversing_lines = []
                 for line in original_entry_details.get('lines', []):
                      reversing_lines.append({
                          'account_id': line.get('account_id'),
                          'description': f"عكس: {line.get('description', '')}",
                          'debit_amount': line.get('credit_amount', 0.0),
                          'credit_amount': line.get('debit_amount', 0.0)
                      })

                 if reversing_lines: 
                     reversing_journal_id = self._create_and_post_journal_entry(
                        journal_date=datetime.now().strftime('%Y-%m-%d'),
                        description=f"قيد عكسي لسند قبض رقم {voucher_header.get('voucher_number')} بسبب: {reason}",
                        lines_data=reversing_lines, created_by_user_id=user_id,
                        source_document_type="ReceiptVoucher_Cancellation", source_document_id=voucher_id)
                     if not reversing_journal_id:
                         raise Exception("فشل إنشاء قيد اليومية العكسي.")

            update_voucher_query = "UPDATE ReceiptVouchers SET status = 'Cancelled', is_posted = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
            self.db_manager.execute_query(update_voucher_query, (voucher_id,), is_transaction_part=True)
            
            # [TODO]: عكس الحركة في سجل الخزينة/البنك
            
            self.db_manager.commit_transaction()
            self.activity_logger.log_activity(user_id, "VOUCHER_CANCELLED", "ReceiptVouchers", voucher_id, {"reason": reason, "reversing_journal_id": reversing_journal_id})
            return True

        except Exception as e:
            if self.db_manager.conn: self.db_manager.rollback_transaction()
            print(f"Error cancelling Receipt Voucher ID {voucher_id}. Transaction rolled back: {e}")
            raise e


    # --- Payment Voucher Management ---

    def create_payment_voucher(self, voucher_data: Dict[str, Any], user_id: Optional[int]) -> Optional[int]:
        """
        Creates a new Payment Voucher in Draft status in the PaymentVouchers table.
        voucher_data: dict containing voucher details (date, amount_paid, currency_id, etc.)
        Does NOT create a journal entry yet.
        """
        print(f"FinancialVoucherManager: Creating Payment Voucher Draft with data: {voucher_data}")
        try:
             voucher_number = self._get_next_voucher_number("PV")
             query = """
                 INSERT INTO PaymentVouchers (
                     voucher_number, voucher_date, vendor_id, payee_name, amount_paid,
                     currency_id, payment_method, cash_bank_account_id, check_number,
                     check_date, description, status, created_by_user_id
                 ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
             """
             # Map voucher_data keys to schema columns
             params = (
                 voucher_number,
                 voucher_data.get('voucher_date'),
                 voucher_data.get('vendor_id'), # Use vendor_id
                 voucher_data.get('payee_name'), # Use payee_name
                 voucher_data.get('amount_paid'), # Use amount_paid
                 voucher_data.get('currency_id'),
                 voucher_data.get('payment_method'),
                 voucher_data.get('cash_bank_account_id'), # Use cash_bank_account_id
                 voucher_data.get('check_number'),
                 voucher_data.get('check_date'),
                 voucher_data.get('description'),
                 'Draft', # Initial status
                 user_id # Use created_by_user_id
             )

             self.db_manager.begin_transaction() # Start transaction for voucher + links

             voucher_id = self.db_manager.execute_query(query, params, is_transaction_part=True) # Returns lastrowid

             if voucher_id:
                  # Handle bill links if provided in voucher_data['bill_links']
                  # Requires PaymentVoucherBillLinks table
                  bill_links = voucher_data.get('bill_links', []) # Assuming key is 'bill_links'
                  if bill_links:
                       link_query = "INSERT INTO PaymentVoucherBillLinks (payment_voucher_id, vendor_bill_id, amount_applied) VALUES (?, ?, ?)" # Use vendor_bill_id and amount_applied
                       link_params = [(voucher_id, link['vendor_bill_id'], link['amount_applied']) for link in bill_links] # Use vendor_bill_id and amount_applied
                       try:
                            for lp in link_params:
                                 self.db_manager.execute_query(link_query, lp, is_transaction_part=True)
                            print(f"FinancialVoucherManager: Bill links saved for PV ID {voucher_id}.")
                       except Exception as e:
                            # If linking fails, rollback the entire voucher creation
                            self.db_manager.rollback_transaction()
                            self._log_activity(user_id, "PAYMENT_VOUCHER_CREATE_FAILED", table_name="PaymentVouchers", record_id=None, details={"error": f"Failed to save bill links: {e}", **voucher_data})
                            print(f"FinancialVoucherManager: Error saving bill links for PV ID {voucher_id}. Transaction rolled back.")
                            raise Exception(f"فشل حفظ روابط الفواتير: {e}") # Re-raise error


                  self.db_manager.commit_transaction() # Commit transaction

                  # Log activity after successful commit
                  self._log_activity(user_id, "PAYMENT_VOUCHER_CREATED", table_name="PaymentVouchers", record_id=voucher_id, details={"voucher_number": voucher_number, "status": "Draft", **voucher_data})


                  print(f"FinancialVoucherManager: Payment Voucher Draft created with ID: {voucher_id}")
                  return voucher_id
             else:
                  # No ID returned, insert failed
                  if self.db_manager.conn: # Check if transaction was started
                       self.db_manager.rollback_transaction()
                  self._log_activity(user_id, "PAYMENT_VOUCHER_CREATE_FAILED", table_name="PaymentVouchers", record_id=None, details={"error": "DB insert failed", **voucher_data})
                  print("FinancialVoucherManager: Failed to create Payment Voucher Draft.")
                  return None

        except Exception as e:
             if self.db_manager.conn: # Check if transaction was started
                self.db_manager.rollback_transaction()
             self._log_activity(user_id, "PAYMENT_VOUCHER_CREATE_FAILED", table_name="PaymentVouchers", record_id=None, details={"error": str(e), **voucher_data})
             print(f"FinancialVoucherManager: Error creating Payment Voucher Draft: {e}")
             return None

    def update_payment_voucher(self, voucher_id: int, voucher_data: Dict[str, Any], user_id: Optional[int]) -> bool:
        """
        Updates a Payment Voucher only if its status is 'Draft'.
        voucher_data: dict containing fields to update. Includes 'bill_links' for replacing links.
        """
        print(f"FinancialVoucherManager: Updating Payment Voucher ID {voucher_id} Draft with data: {voucher_data}")

        # 1. Get current status to ensure it's Draft
        current_status_row = self.db_manager.execute_query("SELECT status FROM PaymentVouchers WHERE id = ?", (voucher_id,), fetch_one=True, is_transaction_part=False)
        if not current_status_row or current_status_row['status'] != 'Draft':
             print(f"FinancialVoucherManager: Payment Voucher ID {voucher_id} not found or not in Draft status. Cannot update.")
             return False

        fields = []
        params = []
        update_details = {}

        # Add fields from voucher_data that are allowed to be updated in Draft status
        # Use actual column names
        if 'voucher_date' in voucher_data:
             fields.append("voucher_date = ?")
             params.append(voucher_data['voucher_date'])
             update_details['voucher_date'] = voucher_data['voucher_date']
        if 'vendor_id' in voucher_data: # Use vendor_id
             fields.append("vendor_id = ?")
             params.append(voucher_data['vendor_id'])
             update_details['vendor_id'] = voucher_data['vendor_id']
        if 'payee_name' in voucher_data: # Use payee_name
             fields.append("payee_name = ?")
             params.append(voucher_data['payee_name'])
             update_details['payee_name'] = voucher_data['payee_name']
        if 'amount_paid' in voucher_data: # Use amount_paid
             fields.append("amount_paid = ?")
             params.append(voucher_data['amount_paid'])
             update_details['amount_paid'] = voucher_data['amount_paid']
        # ... add other updateable fields

        if not fields and 'bill_links' not in voucher_data:
             print("FinancialVoucherManager: No valid fields or bill links provided to update for Payment Voucher.")
             return False

        try:
            self.db_manager.begin_transaction() # Start transaction

            # Update header if there are fields to update
            if fields:
                query = f"UPDATE PaymentVouchers SET {', '.join(fields)}, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND status = 'Draft'"
                params.append(voucher_id)
                success = self.db_manager.execute_query(query, tuple(params), is_transaction_part=True)
                if success is None:
                     raise Exception(f"فشل تحديث رأس سند الصرف ID {voucher_id}.")
                if success == 0:
                     print(f"FinancialVoucherManager: Warning - PV header update resulted in no changes for ID {voucher_id}.")


            # Handle update/replacement of bill links if provided
            if 'bill_links' in voucher_data:
                 bill_links = voucher_data.get('bill_links', []) # Use 'bill_links' key
                 try:
                      # Delete old links for this voucher
                      delete_link_query = "DELETE FROM PaymentVoucherBillLinks WHERE payment_voucher_id = ?"
                      self.db_manager.execute_query(delete_link_query, (voucher_id,), is_transaction_part=True)

                      # Insert new links
                      if bill_links: # If the new list is not empty
                            link_query = "INSERT INTO PaymentVoucherBillLinks (payment_voucher_id, vendor_bill_id, amount_applied) VALUES (?, ?, ?)" # Use vendor_bill_id and amount_applied
                            link_params = [(voucher_id, link['vendor_bill_id'], link['amount_applied']) for link in bill_links] # Use vendor_bill_id and amount_applied
                            for lp in link_params:
                                 self.db_manager.execute_query(link_query, lp, is_transaction_part=True)
                      print(f"FinancialVoucherManager: Bill links updated for PV ID {voucher_id}.")
                 except Exception as e:
                      # If linking fails, rollback the entire update
                      self.db_manager.rollback_transaction()
                      self._log_activity(user_id, "PAYMENT_VOUCHER_UPDATE_FAILED", table_name="PaymentVouchers", record_id=voucher_id, details={"error": f"Failed to update bill links: {e}", **update_details})
                      print(f"FinancialVoucherManager: Error updating bill links for PV ID {voucher_id}. Transaction rolled back.")
                      raise Exception(f"فشل تحديث روابط الفواتير: {e}") # Re-raise error

            self.db_manager.commit_transaction() # Commit transaction

            # Log activity after successful commit
            self._log_activity(user_id, "PAYMENT_VOUCHER_UPDATED", table_name="PaymentVouchers", record_id=voucher_id, details={"updated_fields": update_details, "bill_links_updated": 'bill_links' in voucher_data})

            print(f"FinancialVoucherManager: Payment Voucher ID {voucher_id} updated successfully.")
            return True

        except Exception as e:
             self.db_manager.rollback_transaction() # Rollback transaction
             self._log_activity(user_id, "PAYMENT_VOUCHER_UPDATE_FAILED", table_name="PaymentVouchers", record_id=voucher_id, details={"error": str(e), "updated_fields": update_details, "bill_links_provided": 'bill_links' in voucher_data})
             print(f"FinancialVoucherManager: Error updating Payment Voucher ID {voucher_id}: {e}")
             return False


    def get_all_payment_vouchers_summary(self) -> List[sqlite3.Row]:
        """Retrieves a summary list of all Payment Vouchers."""
        query = """
            SELECT pv.id, pv.voucher_number, pv.voucher_date, pv.amount_paid, c.symbol as currency_symbol, -- Use amount_paid
                   pv.status, pv.description, pv.journal_id, -- Include journal_id
                   CASE
                       WHEN pv.vendor_id IS NOT NULL THEN (SELECT full_name_company FROM Vendors WHERE id = pv.vendor_id) -- Use Vendors and full_name_company
                       WHEN pv.payee_name IS NOT NULL THEN pv.payee_name -- Use payee_name
                       ELSE 'غير محدد'
                   END as payee_entity_name, -- Use payee_entity_name for clarity
                   ba.account_name as cash_bank_account_name -- Get bank account name
            FROM PaymentVouchers pv
            LEFT JOIN Currencies c ON pv.currency_id = c.id
            LEFT JOIN Vendors vend ON pv.vendor_id = vend.id -- Join Vendors
            LEFT JOIN BankAccounts ba ON pv.cash_bank_account_id = ba.id -- Join BankAccounts
            ORDER BY pv.voucher_date DESC, pv.voucher_number DESC
        """
        return self.db_manager.execute_query(query, fetch_all=True, is_transaction_part=False)
    

    def get_all_payment_vouchers_detailed(self) -> List[Dict[str, Any]]:
        """
        يجلب جميع سندات الصرف مع التفاصيل الإضافية (العملة، حساب الدفع).
        """
        query = """
            SELECT
                pv.id,
                pv.voucher_number,
                pv.voucher_date,
                pv.payee_name,
                pv.amount,
                pv.currency_id,
                c.currency_name,
                pv.payment_account_id,
                coa_pay.account_name AS payment_account_name,
                pv.description,
                pv.status,
                pv.created_at
            FROM PaymentVouchers pv
            LEFT JOIN Currencies c ON pv.currency_id = c.id
            LEFT JOIN ChartOfAccounts coa_pay ON pv.payment_account_id = coa_pay.id
            ORDER BY pv.voucher_date DESC, pv.voucher_number DESC;
        """
        vouchers = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(v) for v in vouchers] if vouchers else []
    
    
    
    def get_all_currencies(self) -> List[Dict[str, Any]]:
        """
        Fetches all active currencies from the database.
        Returns a list of dictionaries, each representing a currency.
        """
        query = "SELECT id, currency_name, currency_code, symbol, is_active FROM Currencies WHERE is_active = 1 ORDER BY currency_name"
        try:
            currencies_records = self.db_manager.execute_query(query, fetch_all=True)
            return [dict(row) for row in currencies_records]
        except Exception as e:
            print(f"Error fetching currencies: {e}")
            return []

    

    def confirm_payment_voucher(self, voucher_id: int, user_id: Optional[int]) -> bool:
        """Confirms a draft Payment Voucher (status='Draft') and creates the corresponding journal entry."""
        # 1. Get voucher details to ensure Draft status
        voucher_details = self.get_payment_voucher_details(voucher_id)
        if not voucher_details:
             print(f"FinancialVoucherManager: Payment Voucher with ID {voucher_id} not found.")
             return False

        if voucher_details.get("status") != "Draft":
             print(f"FinancialVoucherManager: Payment Voucher with ID {voucher_id} is not in Draft status ({voucher_details.get('status')}). Cannot confirm.")
             return False

        # 2. Prepare journal entry lines
        journal_lines = []

        # Standard PV Entry: Debit (Vendor/Expense/Asset) , Credit (Cash/Bank/Checks Issued)
        amount_paid = voucher_details.get("amount_paid", 0.0) # Use amount_paid
        payment_method = voucher_details.get("payment_method")
        cash_bank_account_id = voucher_details.get("cash_bank_account_id") # Our cash/bank account paid from
        vendor_id = voucher_details.get("vendor_id") # Use vendor_id
        payee_name = voucher_details.get("payee_name") # Use payee_name if no vendor_id
        description = voucher_details.get("description") # Use description for JE header/lines

        # --- Determine Credit Account (Based on payment method and linked bank account) ---
        credit_account_coa_id = None
        if cash_bank_account_id:
             # Get the CoA account ID linked to the selected BankAccount
             credit_account_coa_id = self._get_bank_account_coa_id(cash_bank_account_id)

        if credit_account_coa_id is None:
             raise ValueError("فشل تحديد حساب الدائن (النقدية/البنك) لسند الصرف. تأكد من ربط الحساب البنكي/النقدي بحساب في دليل الحسابات.")
        # --- End Determine Credit Account ---


        # --- Determine Debit Account (Based on vendor or direct expense/asset) ---
        debit_account_coa_id = None
        # TODO: Implement logic to get the correct Debit account.
        # If vendor_id exists, debit Accounts Payable (AP) control account.
        # If no vendor_id and no bill links, debit a Direct Expense/Asset account (if applicable).
        # Requires a way to get AP control account ID and potentially a default direct expense/asset account ID.

        if vendor_id:
             # Get the default Accounts Payable (AP) control account ID
             debit_account_coa_id = self._get_default_ap_account_id() # Use helper

        # TODO: Handle Direct Expense/Asset scenario if vendor_id is None and payee_name is used

        if debit_account_coa_id is None:
             raise ValueError("فشل تحديد حساب المدين (المورد/المصروف/الأصل) لسند الصرف. تأكد من إعداد حسابات الدائنون أو حساب مصروف/أصل مباشر.")
        # --- End Determine Debit Account ---


        # Debit line (Vendor or Expense/Asset)
        debit_description_source = f"للمورد {voucher_details.get('vendor_name')}" if vendor_id else f"لـ {payee_name}"
        journal_lines.append({
            'account_id': debit_account_coa_id,
            'description': f"مقابل سند صرف رقم {voucher_details.get('voucher_number')} - {debit_description_source}",
            'debit_amount': amount_paid, # Use debit_amount and amount_paid
            'credit_amount': 0.0 # Use credit_amount
        })

        # Credit line (Cash/Bank)
        journal_lines.append({
            'account_id': credit_account_coa_id,
            'description': f"صرف ({payment_method}) لسند صرف رقم {voucher_details.get('voucher_number')}",
            'debit_amount': 0.0, # Use debit_amount
            'credit_amount': amount_paid # Use credit_amount and amount_paid
        })

        # TODO: If linking to specific bills affects GL (e.g., sub-ledgers),
        # the journal entry logic needs to be more complex here.
        # For now, we are posting to the main AP control account.


        # 3. Create and post the journal entry using the helper
        journal_date = voucher_details.get("voucher_date")
        # Include voucher number and description in the journal entry description
        journal_description = f"قيد سند صرف رقم {voucher_details.get('voucher_number')} - {description or ''}"

        try:
            # _create_and_post_journal_entry manages its own transaction and posting
            journal_id = self._create_and_post_journal_entry(
                journal_date,
                journal_description,
                journal_lines,
                user_id,
                source_document_type="PaymentVoucher", # Use schema's SourceDocumentType value
                source_document_id=voucher_id
            )

            # 4. Update Payment Voucher status to 'Posted' if JE was created successfully
            # The journal_id in PaymentVouchers is updated inside _create_and_post_journal_entry
            if journal_id:
                update_voucher_query = "UPDATE PaymentVouchers SET status = 'Posted', updated_at = CURRENT_TIMESTAMP WHERE id = ?"
                 # This is a standalone update, _create_and_post_journal_entry already committed its transaction
                success = self.db_manager.execute_query(update_voucher_query, (voucher_id,), is_transaction_part=False)
                 # success for UPDATE returns rowcount
                if success is not None and success > 0:
                     # Log confirmation activity
                    self._log_activity(user_id, "PAYMENT_VOUCHER_CONFIRMED", table_name="PaymentVouchers", record_id=voucher_id, details={"voucher_number": voucher_details.get('voucher_number'), "journal_id": journal_id})
                    print(f"FinancialVoucherManager: Payment Voucher ID {voucher_id} confirmed successfully.")
                    return True
                else:
                     # Critical error: JE created, but voucher status not updated. Requires manual fix.
                     print(f"CRITICAL ERROR: Journal Entry {journal_id} created, but failed to update Payment Voucher {voucher_id} status to 'Posted'.")
                     return False

            return False # Failed to create journal entry

        except Exception as e:
            # Errors from _create_and_post_journal_entry are re-raised and handled here
            # _create_and_post_journal_entry already logs and rolls back its transaction
            print(f"FinancialVoucherManager: Error confirming Payment Voucher ID {voucher_id}: {e}")
            # Log confirmation failure activity
            self._log_activity(user_id, "PAYMENT_VOUCHER_CONFIRM_FAILED", table_name="PaymentVouchers", record_id=voucher_id, details={"voucher_number": voucher_details.get('voucher_number'), "error": str(e)})
            return False


    def cancel_payment_voucher(self, voucher_id: int, reason: Optional[str], user_id: Optional[int]) -> bool:
        """Cancels a Payment Voucher (only if status is not 'Cancelled') and creates a reversing journal entry if 'Posted'."""
        # 1. Get voucher details to ensure status is not Cancelled
        voucher_details = self.get_payment_voucher_details(voucher_id)
        if not voucher_details:
             print(f"FinancialVoucherManager: Payment Voucher with ID {voucher_id} not found for cancellation.")
             return False

        if voucher_details.get("status") == "Cancelled":
             print(f"FinancialVoucherManager: Payment Voucher with ID {voucher_id} is already cancelled.")
             return False

        # Use a single transaction for status update and potential reversal JE
        try:
            self.db_manager.begin_transaction() # Start transaction for cancellation

            # 2. If the voucher was 'Posted', create a reversing journal entry
            reversing_journal_id = None
            if voucher_details.get("status") == "Posted":
                 original_journal_id = voucher_details.get("journal_id") # Use journal_id

                 if original_journal_id is None:
                      # This is an inconsistency - a Posted voucher should have a linked journal_id
                      print(f"FinancialVoucherManager: Posted Payment Voucher {voucher_id} has no linked journal entry (journal_id is NULL). Cannot cancel via reversal.")
                      raise Exception(f"سند صرف مرحل {voucher_id} لا يحتوي على قيد يومية مرتبط.")

                 # Get details of the original journal entry
                 original_entry_details = self.get_journal_entry_details(original_journal_id)
                 if not original_entry_details:
                      raise Exception(f"لم يتم العثور على قيد اليومية الأصلي {original_journal_id} لسند الصرف {voucher_id} للإلغاء.")

                 # Prepare reversing journal lines by swapping debit/credit from original lines
                 reversing_lines = []
                 if original_entry_details and 'lines' in original_entry_details:
                     for line in original_entry_details['lines']:
                          reversing_lines.append({
                              'account_id': line.get('account_id'),
                              'description': f"عكس: {line.get('description', '')}", # Add prefix
                              'debit_amount': line.get('credit_amount', 0.0), # Swap debit_amount <-> credit_amount
                              'credit_amount': line.get('debit_amount', 0.0)
                          })

                 if not reversing_lines:
                      print(f"FinancialVoucherManager: No lines found in original JE {original_journal_id} for reversal.")
                      # Continue with status update even if no lines to reverse? Decide policy.


                 # Create and post the reversing journal entry within the same transaction
                 if reversing_lines: # Only create reversal JE if there are lines to reverse
                     reversing_entry_number = self._get_next_voucher_number("JV")
                     accounting_period_id = self._get_open_accounting_period_id() # Requires open period

                     reversing_total_debit = sum(line.get('debit_amount', 0) for line in reversing_lines)
                     reversing_total_credit = sum(line.get('credit_amount', 0) for line in reversing_lines)
                     # TODO: Add balance check for reversing_lines here

                     reversing_header_query = """
                         INSERT INTO Journals (journal_number, journal_date, description, source_document_type,
                                               source_document_id, accounting_period_id, is_posted,
                                               posted_by_user_id, posted_at, created_by_user_id)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                     """
                     # Reversing entry is posted immediately
                     reversing_journal_id = self.db_manager.execute_query(
                         reversing_header_query,
                         (reversing_entry_number, datetime.now().strftime('%Y-%m-%d'), # Use current date for reversal
                          f"قيد عكسي لسند صرف رقم {voucher_details.get('voucher_number')} بسبب الإلغاء: {reason or ''}", # Description
                          "PaymentVoucher_Cancellation", # Source Type
                          voucher_id, # Source ID is the cancelled voucher
                          accounting_period_id, 1, # is_posted = 1
                          user_id, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), user_id), # Posted/Created by canceller
                         is_transaction_part=True
                     )

                     if reversing_journal_id is None:
                         raise Exception("فشل إنشاء رأس قيد يومية عكسي.")

                     # Add reversing lines to JournalEntryLines
                     reversing_line_query = """
                         INSERT INTO JournalEntryLines (journal_id, account_id, description, debit_amount, credit_amount)
                         VALUES (?, ?, ?, ?, ?)
                     """
                     reversing_line_params = []
                     for line in reversing_lines:
                          account_id = line.get('account_id')
                          line_description = line.get('description')
                          debit = line.get('debit_amount', 0.0)
                          credit = line.get('credit_amount', 0.0)
                          if account_id is None:
                               raise ValueError("Account ID missing for one of the reversing journal lines.")
                          if not ((debit > 0 and credit == 0) or (debit == 0 and credit > 0)):
                               raise ValueError(f"بند القيد العكسي للحساب ID {account_id} غير صحيح.")
                          reversing_line_params.append((reversing_journal_id, account_id, line_description, debit, credit))

                     for rlp in reversing_line_params:
                          self.db_manager.execute_query(reversing_line_query, rlp, is_transaction_part=True)

                     # TODO: If your schema supported it, link original JE to reversing JE here.
                     # (e.g., UPDATE Journals SET reversed_by_journal_id = ? WHERE id = ?)
                     # But the schema doesn't have reversed_by_journal_id.

                 else:
                      # No reversing JE created if no lines to reverse
                      print(f"FinancialVoucherManager: No reversing journal entry created for PV ID {voucher_id} as original JE {original_journal_id} had no lines.")


            # 3. Update the Payment Voucher status to 'Cancelled'
            # The schema does not have a cancellation_reason field in PaymentVouchers.
            update_voucher_query = "UPDATE PaymentVouchers SET status = 'Cancelled', updated_at = CURRENT_TIMESTAMP WHERE id = ?"
            success = self.db_manager.execute_query(update_voucher_query, (voucher_id,), is_transaction_part=True)
            # success for UPDATE returns rowcount
            if success is None or success == 0:
                 # If this update fails, rollback the whole transaction including the reversal JE
                 raise Exception(f"فشل تحديث حالة سند الصرف {voucher_id} إلى 'Cancelled'.")


            self.db_manager.commit_transaction() # Commit the transaction

            # Log cancellation activity
            self._log_activity(user_id, "PAYMENT_VOUCHER_CANCELLED", table_name="PaymentVouchers", record_id=voucher_id, details={"status_before": voucher_details.get("status"), "reason": reason, "reversing_journal_id": reversing_journal_id})

            print(f"FinancialVoucherManager: Payment Voucher ID {voucher_id} cancelled successfully.")
            if reversing_journal_id:
                 print(f"FinancialVoucherManager: Reversing Journal Entry created with ID: {reversing_journal_id}")
            return True

        except Exception as e:
            # Rollback the transaction if any error occurred
            if self.db_manager.conn:
                 self.db_manager.rollback_transaction()
            # Log cancellation failure
            self._log_activity(user_id, "PAYMENT_VOUCHER_CANCEL_FAILED", table_name="PaymentVouchers", record_id=voucher_id, details={"error": str(e), "reason": reason, "status_at_cancel": voucher_details.get("status")})
            print(f"FinancialVoucherManager: Error cancelling Payment Voucher ID {voucher_id}. Transaction rolled back: {e}")
            return False


    # --- Journal Entry Management ---

    def create_journal_entry(self, header_data: Dict[str, Any], user_id: Optional[int]) -> Optional[int]:
        """
        Creates a new Journal Entry header in Draft status in the Journals table.
        header_data: dict with 'journal_date', 'description'.
        Does NOT add lines yet, nor does it post.
        """
        journal_date = header_data.get('journal_date')
        description = header_data.get('description')

        if not journal_date or not description:
            print("FinancialVoucherManager: Journal entry date and description are required.")
            # Log failure activity
            self._log_activity(user_id, "JOURNAL_ENTRY_CREATE_FAILED", table_name="Journals", record_id=None, details={"error": "Missing date or description", **header_data})
            return None

        journal_number = self._get_next_voucher_number("JV")
        # In Journals table, is_posted=0 means Draft
        query = """
            INSERT INTO Journals (journal_number, journal_date, description, is_posted, created_by_user_id)
            VALUES (?, ?, ?, ?, ?)
        """
        try:
            # is_transaction_part=False for this standalone insert
            journal_id = self.db_manager.execute_query(query, (journal_number, journal_date, description, 0, user_id), is_transaction_part=False) # is_posted = 0 for Draft
            if journal_id:
                 # Log creation activity
                 self._log_activity(user_id, "JOURNAL_ENTRY_DRAFT_CREATED", table_name="Journals", record_id=journal_id, details={"journal_number": journal_number, "description": description, "is_posted": 0})
                 print(f"FinancialVoucherManager: Journal Entry Draft created with ID: {journal_id}")
                 return journal_id
            else:
                 print("FinancialVoucherManager: Failed to create Journal Entry Draft.")
                 self._log_activity(user_id, "JOURNAL_ENTRY_CREATE_FAILED", table_name="Journals", record_id=None, details={"error": "DB insert failed", **header_data})
                 return None
        except Exception as e:
            print(f"FinancialVoucherManager: Error creating Journal Entry Draft: {e}")
            self._log_activity(user_id, "JOURNAL_ENTRY_CREATE_FAILED", table_name="Journals", record_id=None, details={"error": str(e), **header_data})
            return None


    def add_journal_line(self, journal_id: int, line_data: Dict[str, Any]) -> Optional[int]:
        """
        Adds a single line to a Journal Entry (assumes entry is in Draft status).
        line_data: dict with 'account_id', 'description', 'debit_amount', 'credit_amount'.
        Returns the ID of the created line or None on failure.
        """
        account_id = line_data.get('account_id')
        line_description = line_data.get('description')
        debit = line_data.get('debit_amount', 0.0) # Use debit_amount
        credit = line_data.get('credit_amount', 0.0) # Use credit_amount

        if journal_id is None or account_id is None:
            print("FinancialVoucherManager: Journal Entry ID and Account ID are required for journal line.")
            return None

        # TODO: Check if the parent journal entry is in Draft status (is_posted=0) before adding lines
        # This check should ideally be done in the UI or in a higher-level save function.
        # entry_is_posted = self.db_manager.execute_query("SELECT is_posted FROM Journals WHERE id = ?", (journal_id,), fetch_one=True, is_transaction_part=False)
        # if entry_is_posted is None or entry_is_posted[0] != 0:
        #     print(f"FinancialVoucherManager: Cannot add lines to Journal Entry {journal_id}. It's not in Draft status.")
        #     return False


        # Basic check for positive debit OR positive credit
        if not ((debit > 0 and credit == 0) or (debit == 0 and credit > 0)):
             print(f"FinancialVoucherManager: Journal line must have a positive value in either debit or credit, not both or none. Debit: {debit}, Credit: {credit}")
             return None # Failed validation

        query = """
            INSERT INTO JournalEntryLines (journal_id, account_id, description, debit_amount, credit_amount)
            VALUES (?, ?, ?, ?, ?)
        """
        try:
            # is_transaction_part=False for standalone line add (if UI allows)
            # If adding multiple lines in one go, use a transaction in the calling function.
            line_id = self.db_manager.execute_query(query, (journal_id, account_id, line_description, debit, credit), is_transaction_part=False) # Returns lastrowid
            if line_id:
                print(f"FinancialVoucherManager: Journal line added with ID: {line_id} to JE ID {journal_id}.")
                return line_id
            else:
                 print(f"FinancialVoucherManager: Failed to add journal line to JE ID {journal_id}.")
                 return None
        except Exception as e:
            print(f"FinancialVoucherManager: Error adding journal line to JE ID {journal_id}: {e}")
            return None

    def delete_journal_line(self, line_id: int) -> bool:
        """Deletes a single line from a Journal Entry (assumes parent entry is in Draft status)."""
        # TODO: Check if the parent journal entry is in Draft status (is_posted=0) before deleting
        # entry_is_posted = self.db_manager.execute_query("SELECT je.is_posted FROM Journals je JOIN JournalEntryLines jel ON je.id = jel.journal_id WHERE jel.id = ?", (line_id,), fetch_one=True, is_transaction_part=False)
        # if entry_is_posted is None:
        #     print(f"FinancialVoucherManager: Journal line {line_id} not found.")
        #     return False
        # if entry_is_posted[0] != 0:
        #     print(f"FinancialVoucherManager: Cannot delete line {line_id}. Parent Journal Entry status is not Draft.")
        #     return False


        query = "DELETE FROM JournalEntryLines WHERE id = ?"
        try:
            # is_transaction_part=False for standalone line delete
            success = self.db_manager.execute_query(query, (line_id,), is_transaction_part=False) # success returns rowcount
            if success is not None and success > 0:
                print(f"FinancialVoucherManager: Journal line with ID {line_id} deleted successfully.")
                return True
            else:
                 print(f"FinancialVoucherManager: Journal line with ID {line_id} not found or could not be deleted.")
                 return False
        except Exception as e:
            print(f"FinancialVoucherManager: Error deleting journal line {line_id}: {e}")
            return False


    def post_journal_entry(self, journal_id: int, user_id: Optional[int]) -> bool:
        """
        Posts a Draft Journal Entry (is_posted=0) to make it affect account balances.
        Calculates total debit/credit from lines and updates the Journal header.
        """
        # 1. Get entry details to ensure it's Draft
        entry_details = self.get_journal_entry_details(journal_id)
        if not entry_details:
             print(f"FinancialVoucherManager: Journal Entry with ID {journal_id} not found for posting.")
             return False

        if entry_details.get("is_posted", 0) != 0: # Check if is_posted is not 0 (i.e., already posted or cancelled conceptually)
             print(f"FinancialVoucherManager: Journal Entry ID {journal_id} is not in Draft status. Cannot post.")
             return False

        # 2. Get all lines for this entry
        lines_data = entry_details.get('lines', [])
        if not lines_data:
             print(f"FinancialVoucherManager: Journal Entry ID {journal_id} has no lines. Cannot post.")
             return False

        # 3. Calculate total debit and credit from lines
        total_debit = sum(line.get('debit_amount', 0) for line in lines_data) # Use debit_amount
        total_credit = sum(line.get('credit_amount', 0) for line in lines_data) # Use credit_amount

        # --- Balance Check ---
        from decimal import Decimal, InvalidOperation
        try:
            decimal_total_debit = Decimal(str(total_debit))
            decimal_total_credit = Decimal(str(total_credit))
            if abs(decimal_total_debit - decimal_total_credit) > Decimal('0.01'): # Check balance
                error_message = f"القيد غير متوازن. مجموع المدين: {total_debit}, مجموع الدائن: {total_credit}"
                print(f"FinancialVoucherManager: Validation Error - {error_message}")
                raise ValueError(error_message)
        except InvalidOperation:
            error_message = "خطأ في تنسيق الأرقام في بنود القيد."
            print(f"FinancialVoucherManager: Validation Error - {error_message}")
            raise ValueError(error_message)

        if total_debit == 0 and total_credit == 0:
             error_message = "القيد لا يحتوي على أي مبالغ (إجمالي المدين والدائن يساوي صفر)."
             print(f"FinancialVoucherManager: Validation Error - {error_message}")
             raise ValueError(error_message)
        # --- End Balance Check ---


        # 4. Get open accounting period ID
        try:
            accounting_period_id = self._get_open_accounting_period_id()
        except Exception as e:
            print(f"FinancialVoucherManager: Failed to get open accounting period for posting: {e}")
            # Log posting failure
            self._log_activity(user_id, "JOURNAL_ENTRY_POST_FAILED", table_name="Journals", record_id=journal_id, details={"error": str(e), "journal_number": entry_details.get("journal_number")})
            raise e # Re-raise the error


        # 5. Update Journal header: set is_posted=1, posted_by/at, accounting_period_id
        try:
            self.db_manager.begin_transaction() # Start transaction for header update

            update_query = """
                UPDATE Journals SET
                is_posted = 1,
                posted_by_user_id = ?,
                posted_at = ?,
                accounting_period_id = ?,
                updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND is_posted = 0
            """
            posted_at_timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            success = self.db_manager.execute_query(
                update_query,
                (user_id, posted_at_timestamp, accounting_period_id, journal_id),
                is_transaction_part=True
            )
            # success for UPDATE returns rowcount
            if success is None or success == 0:
                 # This means the entry was not found or not in Draft (is_posted=0)
                 raise Exception(f"فشل تحديث حالة قيد اليومية {journal_id} إلى مرحل (لم يتم العثور عليه أو لم يكن في حالة مسودة).")

            self.db_manager.commit_transaction() # Commit transaction

            # Log posting activity
            self._log_activity(user_id, "JOURNAL_ENTRY_POSTED", table_name="Journals", record_id=journal_id, details={"journal_number": entry_details.get('journal_number'), "description": entry_details.get('description')})

            print(f"FinancialVoucherManager: Journal Entry ID {journal_id} posted successfully.")
            return True

        except ValueError as ve: # Catch validation errors (balance check)
            print(f"FinancialVoucherManager: Posting failed due to validation error: {ve}")
            # Rollback is not needed here as validation happens before the transaction
            # Log validation failure
            self._log_activity(user_id, "JOURNAL_ENTRY_POST_FAILED", table_name="Journals", record_id=journal_id, details={"error": str(ve), "journal_number": entry_details.get('journal_number')})
            raise ve # Re-raise error

        except Exception as e:
             if self.db_manager.conn: # Check if transaction was started
                  self.db_manager.rollback_transaction()
             print(f"FinancialVoucherManager: Error posting Journal Entry ID {journal_id}. Transaction rolled back: {e}")
             # Log posting failure
             self._log_activity(user_id, "JOURNAL_ENTRY_POST_FAILED", table_name="Journals", record_id=journal_id, details={"error": str(e), "journal_number": entry_details.get('journal_number')})
             raise e # Re-raise error


    # save_journal_entry function role needs clarification based on schema.
    # The original requirement said "تأكيد الحفظ" under "إنشاء سند قيد / قيد يومية"
    # leads to "توليد قيد محاسبي مباشر". This suggests 'save' IS 'post'.
    # Based on the schema having is_posted, it's better to have create_journal_entry (Draft)
    # and post_journal_entry (Draft to Posted).
    # The original save_journal_entry function now maps closely to post_journal_entry.
    # If 'save' is intended to mean create a Draft *and* add lines atomically, a separate function is needed.
    # Let's redefine save_journal_entry to mean CREATE a Draft JE + ADD lines atomically in one transaction.
    # And keep post_journal_entry separate.

    def save_draft_journal_entry(self, header_data: Dict[str, Any], lines_data: List[Dict[str, Any]], created_by_user_id: Optional[int]) -> Optional[int]:
         """
         Creates a new Journal Entry in Draft status and adds lines atomically.
         Does NOT post the entry.
         header_data: dict with 'journal_date', 'description'.
         lines_data: list of dicts, each with 'account_id', 'description', 'debit_amount', 'credit_amount'.
         Returns the ID of the created Journal Entry or None on failure.
         """
         journal_date = header_data.get('journal_date')
         description = header_data.get('description')

         if not journal_date or not description or not lines_data:
              print("FinancialVoucherManager: Header data and line data are required to save draft journal entry.")
              # Log failure activity if header_data is available
              if header_data:
                   self._log_activity(created_by_user_id, "JOURNAL_ENTRY_SAVE_DRAFT_FAILED", table_name="Journals", record_id=None, details={"error": "Missing header or lines data", **header_data})
              return None

         # Optional: Basic balance check even for Draft, though not strictly required by schema
         # This helps catch input errors early in the UI.
         total_debit = sum(line.get('debit_amount', 0) for line in lines_data)
         total_credit = sum(line.get('credit_amount', 0) for line in lines_data)
         if abs(Decimal(str(total_debit)) - Decimal(str(total_credit))) > Decimal('0.01'):
              error_message = f"بنود القيد غير متوازنة مبدئياً للمسودة. مجموع المدين: {total_debit}, مجموع الدائن: {total_credit}"
              print(f"FinancialVoucherManager: Validation Warning - {error_message}")
              # We allow saving unbalanced drafts, but log a warning or handle in UI


         journal_id = None
         try:
            self.db_manager.begin_transaction() # Start transaction for Draft + lines

            # 1. Create Journal Entry header (Draft status: is_posted = 0)
            journal_number = self._get_next_voucher_number("JV")
            query = """
                INSERT INTO Journals (journal_number, journal_date, description, is_posted, created_by_user_id)
                VALUES (?, ?, ?, ?, ?)
            """
            journal_id = self.db_manager.execute_query(query, (journal_number, journal_date, description, 0, created_by_user_id), is_transaction_part=True)

            if journal_id is None:
                 raise Exception("فشل إنشاء رأس قيد يومية مسودة.")

            # 2. Add lines to JournalEntryLines
            line_query = """
                INSERT INTO JournalEntryLines (journal_id, account_id, description, debit_amount, credit_amount)
                VALUES (?, ?, ?, ?, ?)
            """
            line_params = []
            for line in lines_data:
                 account_id = line.get('account_id')
                 line_description = line.get('description')
                 debit = line.get('debit_amount', 0.0)
                 credit = line.get('credit_amount', 0.0)

                 if account_id is None:
                      raise ValueError("Account ID is missing for one of the journal lines.")
                 if not ((debit > 0 and credit == 0) or (debit == 0 and credit > 0)):
                      raise ValueError(f"بند القيد للحساب ID {account_id} غير صحيح (مدين أو دائن فقط).")

                 line_params.append((journal_id, account_id, line_description, debit, credit))

            for lp in line_params:
                 self.db_manager.execute_query(line_query, lp, is_transaction_part=True)

            self.db_manager.commit_transaction() # Commit transaction

            # Log success activity
            self._log_activity(created_by_user_id, "JOURNAL_ENTRY_DRAFT_SAVED", table_name="Journals", record_id=journal_id, details={"journal_number": journal_number, "description": description, "num_lines": len(lines_data)})

            print(f"FinancialVoucherManager: Journal Entry Draft ID {journal_id} saved successfully with lines.")
            return journal_id

         except Exception as e:
            if self.db_manager.conn: # Check if transaction was started
                 self.db_manager.rollback_transaction()
            # Log failure activity
            self._log_activity(created_by_user_id, "JOURNAL_ENTRY_SAVE_DRAFT_FAILED", table_name="Journals", record_id=None, details={"error": str(e), "header_data": header_data, "num_lines": len(lines_data)})
            print(f"FinancialVoucherManager: Error saving Draft Journal Entry: {e}")
            return None


    # The original 'save_journal_entry' requirement implies posting immediately.
    # Let's keep 'save_draft_journal_entry' for saving drafts and use 'post_journal_entry' to post them.
    # If "Save" in the UI for a new Journal Entry means "Create and Post", then call post_journal_entry after create_journal_entry and add_journal_line calls.
    # If "Save" means "Create Draft", call save_draft_journal_entry.
    # If "Save" for existing Draft means "Update Draft", call update_journal_entry.
    # If "Post" button is separate, call post_journal_entry.
    # The most common flow for Journal Vouchers is Create Draft -> Add Lines -> (Optional Save Draft) -> Post.
    # Let's assume the UI flow is: Create Header -> Add/Delete Lines -> Save Draft -> Post.
    # So, save_draft_journal_entry saves the header and current lines.
    # update_journal_entry updates header and replaces lines.
    # post_journal_entry changes status from Draft to Posted.


    def get_journal_entries_list(self) -> List[sqlite3.Row]:
        """Retrieves a summary list of all Journal Entries."""
        # Calculate total_debit/credit using a subquery or SUM() in the main query
        query = """
            SELECT je.id, je.journal_number, je.journal_date, je.description,
                   SUM(jel.debit_amount) as total_debit, SUM(jel.credit_amount) as total_credit, -- Calculate totals
                   je.is_posted, -- Use is_posted
                   u.username as created_by_username,
                   ap.period_name as accounting_period_name -- Get period name
            FROM Journals je
            LEFT JOIN JournalEntryLines jel ON je.id = jel.journal_id
            LEFT JOIN Users u ON je.created_by_user_id = u.id -- Use created_by_user_id
            LEFT JOIN AccountingPeriods ap ON je.accounting_period_id = ap.id -- Join AccountingPeriods
            GROUP BY je.id, je.journal_number, je.journal_date, je.description, je.is_posted, u.username, ap.period_name -- Group by non-aggregated columns
            ORDER BY je.journal_date DESC, je.journal_number DESC
        """
        return self.db_manager.execute_query(query, fetch_all=True, is_transaction_part=False)


    def get_journal_entry_details(self, journal_id: int) -> Optional[Dict[str, Any]]:
        """Retrieves header and lines for a specific Journal Entry."""
        # Get journal header
        header_query = """
            SELECT je.*, u_created.username as created_by_username, u_posted.username as posted_by_username, -- Use created_by_user_id, posted_by_user_id
                   ap.period_name as accounting_period_name -- Get period name
            FROM Journals je
            LEFT JOIN Users u_created ON je.created_by_user_id = u_created.id -- Use created_by_user_id
            LEFT JOIN Users u_posted ON je.posted_by_user_id = u_posted.id -- Use posted_by_user_id
            LEFT JOIN AccountingPeriods ap ON je.accounting_period_id = ap.id -- Join AccountingPeriods
            WHERE je.id = ?
        """
        header_row = self.db_manager.execute_query(header_query, (journal_id,), fetch_one=True, is_transaction_part=False)

        if not header_row:
            return None

        header_dict = dict(header_row)

        # Calculate total debit and credit from lines (since not stored in header)
        lines_totals_query = """
            SELECT SUM(debit_amount) as total_debit, SUM(credit_amount) as total_credit
            FROM JournalEntryLines
            WHERE journal_id = ?
        """
        totals_row = self.db_manager.execute_query(lines_totals_query, (journal_id,), fetch_one=True, is_transaction_part=False)
        header_dict['total_debit'] = totals_row['total_debit'] if totals_row and totals_row['total_debit'] is not None else 0.0
        header_dict['total_credit'] = totals_row['total_credit'] if totals_row and totals_row['total_credit'] is not None else 0.0


        # Get journal lines associated with this header
        lines_query = """
            SELECT jel.*, coa.account_code, coa.account_name -- Use jel, debit_amount, credit_amount
            FROM JournalEntryLines jel
            JOIN ChartOfAccounts coa ON jel.account_id = coa.id
            WHERE jel.journal_id = ? -- Use journal_id
            ORDER BY jel.id -- Or another logical order
        """
        lines_rows = self.db_manager.execute_query(lines_query, (journal_id,), fetch_all=True, is_transaction_part=False)
        header_dict["lines"] = [dict(row) for row in lines_rows] # Use 'lines' key

        return header_dict


    def update_journal_entry(self, journal_id: int, header_data: Optional[Dict[str, Any]] = None, lines_data: Optional[List[Dict[str, Any]]] = None, updated_by_user_id: Optional[int] = None) -> bool:
        """
        Updates a Journal Entry (only if is_posted is 0 - Draft).
        header_data: dict with fields to update ('journal_date', 'description').
        lines_data: list of dicts for the NEW set of lines. Pass None to leave lines unchanged.
        """
        # 1. Get entry details to ensure it's Draft (is_posted = 0)
        entry_details = self.get_journal_entry_details(journal_id)
        if not entry_details:
             print(f"FinancialVoucherManager: Journal Entry with ID {journal_id} not found for update.")
             return False

        if entry_details.get("is_posted", 0) != 0: # Check if is_posted is not 0
             print(f"FinancialVoucherManager: Journal Entry with ID {journal_id} is not in Draft status. Cannot update.")
             return False

        # Check if there's anything to update
        if not header_data and lines_data is None: # Note: lines_data can be an empty list, but not None
             print(f"FinancialVoucherManager: No data provided to update Journal Entry ID {journal_id}.")
             return False

        try:
            self.db_manager.begin_transaction() # Start transaction

            # 2. Update Journal header if new data provided
            if header_data:
                fields = []
                params = []
                update_details = {}

                if 'journal_date' in header_data:
                    fields.append("journal_date = ?") # Use journal_date
                    params.append(header_data['journal_date'])
                    update_details['journal_date'] = header_data['journal_date']
                if 'description' in header_data:
                    fields.append("description = ?") # Use description
                    params.append(header_data['description'])
                    update_details['description'] = header_data['description']
                 # Note: You cannot update is_posted here directly, use post_journal_entry

                if fields:
                    header_update_query = f"UPDATE Journals SET {', '.join(fields)}, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND is_posted = 0" # Update Journals, check is_posted
                    params.append(journal_id)
                    success = self.db_manager.execute_query(header_update_query, tuple(params), is_transaction_part=True)
                    if success is None: # Error occurred
                         raise Exception(f"فشل تحديث رأس قيد اليومية ID {journal_id}.")
                    if success == 0:
                        # This can happen if no fields changed or if somehow status was changed before this step
                        print(f"FinancialVoucherManager: Warning - JE header update resulted in no changes for ID {journal_id}.")


            # 3. Handle lines update if a new list of lines is provided
            if lines_data is not None: # If a list (can be empty) is provided
                # A. Check balance of the NEW lines
                total_debit = sum(line.get('debit_amount', 0) for line in lines_data) # Use debit_amount
                total_credit = sum(line.get('credit_amount', 0) for line in lines_data) # Use credit_amount
                from decimal import Decimal, InvalidOperation
                try:
                    decimal_total_debit = Decimal(str(total_debit))
                    decimal_total_credit = Decimal(str(total_credit))
                    if abs(decimal_total_debit - decimal_total_credit) > Decimal('0.01'): # Check balance
                        error_message = f"بنود القيد الجديدة غير متوازنة. مجموع المدين: {total_debit}, مجموع الدائن: {total_credit}"
                        print(f"FinancialVoucherManager: Validation Error - {error_message}")
                        raise ValueError(error_message)
                except InvalidOperation:
                    error_message = "خطأ في تنسيق الأرقام في بنود القيد الجديدة."
                    print(f"FinancialVoucherManager: Validation Error - {error_message}")
                    raise ValueError(error_message)

                 # Check if the new list is not empty but balances to zero
                if total_debit == 0 and total_credit == 0 and lines_data:
                      error_message = "القيد لا يحتوي على أي مبالغ (إجمالي المدين والدائن يساوي صفر) بعد التحديث."
                      print(f"FinancialVoucherManager: Validation Error - {error_message}")
                      raise ValueError(error_message)


                # B. Delete existing lines for this Journal Entry
                delete_lines_query = "DELETE FROM JournalEntryLines WHERE journal_id = ?" # Delete from JournalEntryLines
                self.db_manager.execute_query(delete_lines_query, (journal_id,), is_transaction_part=True)
                # print(f"FinancialVoucherManager: Deleted existing lines for Journal Entry ID {journal_id}.")


                # C. Insert the new set of lines
                if lines_data: # Only insert if the new list is not empty
                    line_insert_query = """
                        INSERT INTO JournalEntryLines (journal_id, account_id, description, debit_amount, credit_amount)
                        VALUES (?, ?, ?, ?, ?)
                    """
                    line_params = []
                    for line in lines_data:
                         account_id = line.get('account_id')
                         line_description = line.get('description')
                         debit = line.get('debit_amount', 0.0) # Use debit_amount
                         credit = line.get('credit_amount', 0.0) # Use credit_amount

                         if account_id is None:
                              raise ValueError("Account ID is missing for one of the new journal lines.")
                         if not ((debit > 0 and credit == 0) or (debit == 0 and credit > 0)):
                              raise ValueError(f"بند القيد الجديد للحساب ID {account_id} غير صحيح.")

                         line_params.append((journal_id, account_id, line_description, debit, credit))

                    for lp in line_params:
                         self.db_manager.execute_query(line_insert_query, lp, is_transaction_part=True)

                    # print(f"FinancialVoucherManager: Inserted {len(lines_data)} new lines for Journal Entry ID {journal_id}.")

                # Note: total_debit/credit are not stored in Journals table, no need to update header totals directly.
                # They are calculated on the fly in get_journal_entry_details and get_journal_entries_list.


            self.db_manager.commit_transaction() # Commit transaction

            # Log activity after successful commit
            self._log_activity(updated_by_user_id, "JOURNAL_ENTRY_UPDATED", table_name="Journals", record_id=journal_id, details={"header_changes": header_data, "lines_updated": lines_data is not None})

            print(f"FinancialVoucherManager: Journal Entry ID {journal_id} updated successfully.")
            return True

        except ValueError as ve: # Catch validation errors
            self._log_activity(updated_by_user_id, "JOURNAL_ENTRY_UPDATE_FAILED", table_name="Journals", record_id=journal_id, details={"error": str(ve), "header_changes": header_data, "lines_data_provided": lines_data is not None})
            if self.db_manager.conn:
                 self.db_manager.rollback_transaction()
            print(f"FinancialVoucherManager: Transaction rolled back due to validation error during update: {ve}")
            raise ve # Re-raise error

        except Exception as e:
            if self.db_manager.conn:
                 self.db_manager.rollback_transaction()
            self._log_activity(updated_by_user_id, "JOURNAL_ENTRY_UPDATE_FAILED", table_name="Journals", record_id=journal_id, details={"error": str(e), "header_changes": header_data, "lines_data_provided": lines_data is not None})
            print(f"FinancialVoucherManager: Transaction rolled back due to error during update: {e}")
            raise e # Re-raise error


    def cancel_journal_entry(self, journal_id: int, reason: Optional[str] = None, canceled_by_user_id: Optional[int] = None) -> bool:
        """
        Cancels a Journal Entry (only if is_posted is 0 or 1).
        If is_posted=1, creates a reversing entry.
        Note: The schema does not support a 'Cancelled' status directly in Journals.
        Cancellation of a Posted entry involves creating a reversal JE.
        Cancellation of a Draft entry might mean simply deleting it or marking it in description.
        Based on RV/PV status, let's assume 'Cancelled' status is desired conceptually,
        but implemented by setting is_posted=0 for Drafts and creating a reversal for Posted.
        Since Journals only has is_posted, we will create a reversal for posted entries
        and maybe add cancellation info to the description or just rely on Audit Log for Draft cancellation.
        Let's clarify the behaviour: If Draft (is_posted=0), simply delete it. If Posted (is_posted=1), create reversal.
        """
        # 1. Get entry details
        entry_details = self.get_journal_entry_details(journal_id)
        if not entry_details:
             print(f"FinancialVoucherManager: Journal Entry with ID {journal_id} not found for cancellation.")
             return False

        # Check if already cancelled conceptually (e.g., already reversed or deleted)
        # Since Journals doesn't have a status field, rely on is_posted.
        # If is_posted is already 0 for a supposed 'Posted' entry, it's inconsistent.
        # We will assume a Journal Entry is cancellable if is_posted is 0 (Draft) or 1 (Posted).

        is_posted = entry_details.get("is_posted", 0)

        try:
            self.db_manager.begin_transaction() # Start transaction for cancellation

            reversing_journal_id = None

            # 2. If the entry was 'Posted' (is_posted = 1), create a reversing journal entry
            if is_posted == 1:
                 original_journal_id = entry_details.get("id")

                 # Get lines of the original entry
                 original_lines = entry_details.get('lines', [])
                 if not original_lines:
                      print(f"FinancialVoucherManager: No lines found in original Posted JE {original_journal_id} for reversal. Cannot create reversal entry.")
                      # Decide if we should proceed with updating original JE status or fail cancellation.
                      # For now, we will update the original JE description but not create a reversal.
                 else:
                      # Prepare reversing journal lines by swapping debit/credit
                      reversing_lines = []
                      for line in original_lines:
                           reversing_lines.append({
                               'account_id': line.get('account_id'),
                               'description': f"عكس: {line.get('description', '')}", # Add prefix
                               'debit_amount': line.get('credit_amount', 0.0), # Swap debit_amount <-> credit_amount
                               'credit_amount': line.get('debit_amount', 0.0)
                           })

                      # Description for the reversing entry
                      reversing_description = f"قيد عكسي لقيد يومية رقم {entry_details.get('journal_number')} بسبب الإلغاء: {reason or ''}"

                      # Create and post the reversing journal entry within the same transaction
                      reversing_entry_number = self._get_next_voucher_number("JV")
                      accounting_period_id = self._get_open_accounting_period_id() # Requires open period

                      reversing_total_debit = sum(line.get('debit_amount', 0) for line in reversing_lines)
                      reversing_total_credit = sum(line.get('credit_amount', 0) for line in reversing_lines)
                      # TODO: Add balance check for reversing_lines here

                      reversing_header_query = """
                          INSERT INTO Journals (journal_number, journal_date, description, source_document_type,
                                                source_document_id, accounting_period_id, is_posted,
                                                posted_by_user_id, posted_at, created_by_user_id)
                          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                      """
                      # Reversing entry is posted immediately (is_posted = 1)
                      reversing_journal_id = self.db_manager.execute_query(
                          reversing_header_query,
                          (reversing_entry_number, datetime.now().strftime('%Y-%m-%d'), # Use current date for reversal
                           reversing_description,
                           "JournalVoucher_Cancellation", # Source Type indicates reversal of a JV
                           original_journal_id, # Source ID is the cancelled JE
                           accounting_period_id, 1, # is_posted = 1
                           canceled_by_user_id, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), canceled_by_user_id), # Posted/Created by canceller
                          is_transaction_part=True
                      )

                      if reversing_journal_id is None:
                          raise Exception("فشل إنشاء رأس قيد يومية عكسي.")

                      # Add reversing lines to JournalEntryLines
                      reversing_line_query = """
                          INSERT INTO JournalEntryLines (journal_id, account_id, description, debit_amount, credit_amount)
                          VALUES (?, ?, ?, ?, ?)
                      """
                      reversing_line_params = []
                      for line in reversing_lines:
                           account_id = line.get('account_id')
                           line_description = line.get('description')
                           debit = line.get('debit_amount', 0.0)
                           credit = line.get('credit_amount', 0.0)
                           if account_id is None: raise ValueError("Account ID missing for reversing line.")
                           if not ((debit > 0 and credit == 0) or (debit == 0 and credit > 0)): raise ValueError(f"بند القيد العكسي للحساب ID {account_id} غير صحيح.")
                           reversing_line_params.append((reversing_journal_id, account_id, line_description, debit, credit))

                      for rlp in reversing_line_params:
                           self.db_manager.execute_query(reversing_line_query, rlp, is_transaction_part=True)

                      # TODO: If schema supported it, link original JE to reversing JE.


            # 3. Handle cancellation of the original entry
            if is_posted == 0: # If it was a Draft entry
                 # Simply delete the Draft entry and its lines
                 # ON DELETE CASCADE on JournalEntryLines will handle the lines
                 delete_je_query = "DELETE FROM Journals WHERE id = ? AND is_posted = 0"
                 success = self.db_manager.execute_query(delete_je_query, (journal_id,), is_transaction_part=True)
                 if success is None or success == 0:
                      raise Exception(f"فشل حذف قيد اليومية المسودة ID {journal_id} (لم يتم العثور عليه أو لم يكن في حالة مسودة).")
                 print(f"FinancialVoucherManager: Draft Journal Entry ID {journal_id} deleted.")
                 # No need to create reversal for Draft

            elif is_posted == 1: # If it was a Posted entry
                 # The original entry remains with is_posted=1.
                 # We can update its description to note it's cancelled/reversed.
                 # Schema doesn't have a specific cancellation_reason field in Journals.
                 update_original_je_query = "UPDATE Journals SET description = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
                 updated_description = f"[ملغى] {entry_details.get('description', '')} - {reason or ''}"
                 # Optionally add info about the reversal JE ID to the description if reversal was created
                 if reversing_journal_id:
                      updated_description += f" (عكس بواسطة قيد {reversing_journal_id})"

                 success = self.db_manager.execute_query(update_original_je_query, (updated_description, journal_id), is_transaction_part=True)
                 if success is None or success == 0:
                     print(f"FinancialVoucherManager: Warning - Failed to update description of cancelled Posted JE {journal_id}.")


            self.db_manager.commit_transaction() # Commit the transaction

            # Log cancellation activity
            self._log_activity(canceled_by_user_id, "JOURNAL_ENTRY_CANCELLED", table_name="Journals", record_id=journal_id, details={"status_before": "Posted" if is_posted == 1 else "Draft", "reason": reason, "reversing_journal_id": reversing_journal_id})

            print(f"FinancialVoucherManager: Journal Entry ID {journal_id} cancelled successfully.")
            if reversing_journal_id:
                 print(f"FinancialVoucherManager: Reversing Journal Entry created with ID: {reversing_journal_id}")
            return True

        except Exception as e:
            # Rollback the transaction
            if self.db_manager.conn:
                 self.db_manager.rollback_transaction()
            # Log cancellation failure
            self._log_activity(canceled_by_user_id, "JOURNAL_ENTRY_CANCEL_FAILED", table_name="Journals", record_id=journal_id, details={"error": str(e), "reason": reason, "status_at_cancel": "Posted" if is_posted == 1 else "Draft"})
            print(f"FinancialVoucherManager: Error cancelling Journal Entry ID {journal_id}. Transaction rolled back: {e}")
            return False


    # --- Helper functions (Getters for dropdowns, etc.) ---

    def get_chart_of_accounts_for_vouchers(self) -> List[sqlite3.Row]:
        """
        Retrieves a simplified list of chart of accounts for selection in voucher forms.
        Includes ID, Code, Name, and Type Name.
        """
        query = """
            SELECT coa.id, coa.account_code, coa.account_name, at.name as account_type_name, at.base_type
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
            WHERE coa.is_active = 1
            ORDER BY coa.account_code
        """
        # You can filter based on at.base_type or at.name in the UI code that calls this function
        return self.db_manager.execute_query(query, fetch_all=True, is_transaction_part=False)

    def get_customers_for_vouchers(self) -> List[sqlite3.Row]: # Renamed to Customers
        """Retrieves active customers for selection."""
        query = "SELECT id, full_name_company FROM Customers WHERE is_active = 1 ORDER BY full_name_company" # Use Customers and full_name_company
        return self.db_manager.execute_query(query, fetch_all=True, is_transaction_part=False)

    def get_vendors_for_vouchers(self) -> List[sqlite3.Row]: # Renamed to Vendors
        """Retrieves active vendors for selection."""
        query = "SELECT id, full_name_company FROM Vendors WHERE is_active = 1 ORDER BY full_name_company" # Use Vendors and full_name_company
        return self.db_manager.execute_query(query, fetch_all=True, is_transaction_part=False)


    def get_cash_bank_accounts_for_vouchers(self) -> List[sqlite3.Row]: # Use BankAccounts
        """Retrieves active Cash and Bank accounts for selection."""
        # Assumes BankAccounts table has account_type and is_active
        query = "SELECT id, account_name, account_type FROM BankAccounts WHERE is_active = 1 AND account_type IN ('Bank', 'Cash_Safe', 'E-Wallet') ORDER BY account_name"
        return self.db_manager.execute_query(query, fetch_all=True, is_transaction_part=False)


    def get_outstanding_invoices(self, customer_id: int) -> List[sqlite3.Row]:
        """
        Retrieves sales invoices outstanding for a customer from SalesInvoices table.
        """
        # Use SalesInvoices table, customer_id, total_amount, amount_paid
        query = """
            SELECT id, invoice_number, invoice_date, total_amount, amount_paid, (total_amount - amount_paid) as outstanding_amount
            FROM SalesInvoices
            WHERE customer_id = ? AND status NOT IN ('Paid', 'Cancelled') AND (total_amount - amount_paid) > 0.01 -- Consider floating point
            ORDER BY invoice_date, invoice_number
        """
        return self.db_manager.execute_query(query, (customer_id,), fetch_all=True, is_transaction_part=False)

    def get_outstanding_bills(self, vendor_id: int) -> List[sqlite3.Row]: # Use vendor_id and VendorBills
        """
        Retrieves purchase bills outstanding for a vendor from VendorBills table.
        """
         # Use VendorBills table, vendor_id, total_amount, amount_paid
        query = """
            SELECT id, bill_number, bill_date, total_amount, amount_paid, (total_amount - amount_paid) as outstanding_amount
            FROM VendorBills
            WHERE vendor_id = ? AND status NOT IN ('Paid', 'Cancelled') AND (total_amount - amount_paid) > 0.01 -- Consider floating point
            ORDER BY bill_date, bill_number
        """
        return self.db_manager.execute_query(query, (vendor_id,), fetch_all=True, is_transaction_part=False)

    # modules/financial_vouchers/financial_voucher_manager.py
    # ضمن فئة FinancialVoucherManager
    def get_income_accounts(self) -> List[Dict[str, Any]]:
        """
        Retrieves all active income accounts from ChartOfAccounts.
        Assumes 'Income' is the string used for income account type.
        """
        # افترض أن جدول ChartOfAccounts يحتوي على عمود currency_id
        query = """
        SELECT
            coa.id, 
            coa.account_code, 
            coa.account_name,
            coa.currency_id  -- إضافة هذا الحقل
        FROM
            ChartOfAccounts coa
        JOIN 
            AccountTypes at ON coa.account_type_id = at.id -- الانضمام إلى جدول أنواع الحسابات
        WHERE
            coa.is_active = 1 AND 
            at.base_type = 'Revenue' -- أو at.name = 'إيرادات' حسب تصميمك
        ORDER BY
            coa.account_code;
        """
        # تأكد من أن اسم نوع الحساب 'إيرادات' أو النوع الأساسي 'Revenue' صحيح وموجود في جدول AccountTypes
        try:
            # افترض أن db_manager.execute_query(query, fetch_all=True) يعيد قائمة من sqlite3.Row أو ما شابه
            results = self.db_manager.execute_query(query, fetch_all=True) 
            accounts = []
            for row in results:
                # الوصول للبيانات كقاموس إذا كانت النتائج كذلك، أو بالفهرس إذا كانت tuples
                accounts.append({
                    'id': row['id'], # أو row[0]
                    'account_code': row['account_code'], # أو row[1]
                    'account_name': row['account_name'], # أو row[2]
                    'currency_id': row['currency_id'] # أو row[3] -- مهم لإضافته
                })
            return accounts
        except Exception as e:
            print(f"Error fetching income accounts: {e}")
            return []


# Example Usage (for testing FinancialVoucherManager functions)
if __name__ == "__main__":
    print("Simple test of FinancialVoucherManager functions...")
    try:
        # Note: This test block requires a populated database created by running database_setup_updated.py first.
        # It needs at least:
        # - User with ID 1
        # - Open Accounting Period
        # - Chart of Accounts with accounts named "الصندوق الرئيسي", "الإيرادات - مبيعات", "المصروفات - عامة", "حسابات المدينون", "حسابات الدائنون"
        # - BankAccount linked to "الصندوق الرئيسي" CoA
        # - At least one Customer and one Vendor
        # - Currencies (e.g., USD)

        from core.auth_manager import AuthManager
        from core.session_manager import SessionManager
        from core.db_manager import DBManager # Make sure DBManager is accessible

        # Get the absolute path to the database file
        db_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'database')
        database_file = os.path.join(db_folder, 'accounting_system.db')

        if not os.path.exists(database_file):
             print(f"ERROR: Database file not found at {database_file}. Please run database_setup_updated.py first.")
             sys.exit(1)


        auth_manager_instance = AuthManager() # DBManager path is handled inside AuthManager now


        # Simulate user login for logging activities
        test_user_id = 1 # Assuming user with ID 1 exists and is admin
        test_user_details_row = auth_manager_instance.get_user_details(test_user_id)
        test_user_details = {}
        if test_user_details_row:
             test_user_details = dict(test_user_details_row)
             # Get roles and permissions structure if user_has_permission is needed
             test_user_details['roles_details'] = auth_manager_instance.get_user_roles_with_permissions_structure(test_user_id)
        else:
             print(f"Test Mode: User with ID {test_user_id} not found. Cannot test logging or permissions.")
             test_user_details = {"id": 1, "username": "test_user", "full_name": "Test User", "roles_details": []} # Dummy user


        if test_user_details and test_user_details.get('id') is not None:
             SessionManager.initialize(auth_manager_instance)
             SessionManager.login(
                user_id=test_user_details.get('id'),
                username=test_user_details.get('username'),
                full_name=test_user_details.get('full_name'),
                roles_details=test_user_details.get('roles_details', [])
             )
             print(f"Test Mode: Logged in user ID: {SessionManager.get_current_user_id()}")
        else:
            print("Test Mode: Failed to log in test user.")
            SessionManager.initialize(None)
            SessionManager.login(user_id=None, username="Guest", full_name="Guest User", roles_details=[])
            print("Test Mode: Proceeding as Guest User (logging limited).")


        financial_manager = FinancialVoucherManager(db_path=database_file)
        current_user_id = SessionManager.get_current_user_id()


        # --- Test Journal Entry Management ---
        print("\n--- Testing Journal Entry Management ---")
        try:
             # Find necessary account IDs by name (requires these accounts to exist in DB)
             # Using _get_account_id which relies on AccountTypes names/base_types
             cash_coa_id = financial_manager._get_account_id("الصندوق الرئيسي", base_type_filter="Assets") # Example name
             sales_revenue_coa_id = financial_manager._get_account_id("الإيرادات - مبيعات", base_type_filter="Revenue") # Example name
             general_expense_coa_id = financial_manager._get_account_id("المصروفات - عامة", base_type_filter="Expenses") # Example name
             ar_coa_id = financial_manager._get_default_ar_account_id() # Use helper
             ap_coa_id = financial_manager._get_default_ap_account_id() # Use helper


             if cash_coa_id is None or sales_revenue_coa_id is None or general_expense_coa_id is None or ar_coa_id is None or ap_coa_id is None:
                  print("Test Setup Error: Could not find all required CoA accounts (e.g., الصندوق الرئيسي, الإيرادات - مبيعات, المصروفات - عامة, حسابات المدينون, حسابات الدائنون). Skipping Journal Entry tests.")
             else:
                  print(f"Found required CoA IDs: Cash={cash_coa_id}, Sales Revenue={sales_revenue_coa_id}, Expense={general_expense_coa_id}, AR={ar_coa_id}, AP={ap_coa_id}")

                  # --- Test Draft JE Creation, Add Lines, Update, Cancel Draft ---

                  # Test create_journal_entry (Draft)
                  print("\nAttempting to create a Draft journal entry header...")
                  draft_header_data = {'journal_date': datetime.now().strftime('%Y-%m-%d'), 'description': 'اختبار قيد مسودة رأس فقط'}
                  draft_entry_id = financial_manager.create_journal_entry(draft_header_data, created_by_user_id=current_user_id)
                  if draft_entry_id:
                       print(f"Draft Journal Entry header created successfully with ID: {draft_entry_id}")

                       # Test add_journal_line to Draft
                       print(f"\nAttempting to add lines to Draft JE ID {draft_entry_id}...")
                       line1_added = financial_manager.add_journal_line(draft_entry_id, {'account_id': cash_coa_id, 'description': 'بند مسودة مدين', 'debit_amount': 50.0, 'credit_amount': 0.0}) # Use debit_amount/credit_amount
                       line2_added = financial_manager.add_journal_line(draft_entry_id, {'account_id': general_expense_coa_id, 'description': 'بند مسودة مدين آخر', 'debit_amount': 25.0, 'credit_amount': 0.0})
                       line3_added = financial_manager.add_journal_line(draft_entry_id, {'account_id': sales_revenue_coa_id, 'description': 'بند مسودة دائن', 'debit_amount': 0.0, 'credit_amount': 75.0})
                       if line1_added and line2_added and line3_added:
                           print("Lines added to Draft JE successfully.")
                       else:
                           print("Failed to add lines to Draft JE.")

                       # Test get_journal_entry_details for Draft with lines
                       print(f"\nFetching details for Draft JE ID {draft_entry_id}...")
                       draft_entry_details = financial_manager.get_journal_entry_details(draft_entry_id)
                       if draft_entry_details:
                           print("Draft Journal Entry Details:")
                           print(f"  ID: {draft_entry_details.get('id')}, Number: {draft_entry_details.get('journal_number')}, is_posted: {draft_entry_details.get('is_posted')}") # Use journal_number, is_posted
                           print(f"  Totals: Debit={draft_entry_details.get('total_debit')}, Credit={draft_entry_details.get('total_credit')}") # Totals calculated in getter
                           print(f"  Lines Count: {len(draft_entry_details.get('lines', []))}")
                       else:
                           print(f"Failed to fetch details for Draft JE ID {draft_entry_id}.")


                       # Test update_journal_entry (Draft)
                       print(f"\nAttempting to update Draft JE ID {draft_entry_id}...")
                       updated_description = "اختبار قيد مسودة معدل بالكامل"
                       new_lines_data = [ # New set of lines for the update
                           {'account_id': cash_coa_id, 'description': 'بند معدل مدين', 'debit_amount': 100.0, 'credit_amount': 0.0}, # Use debit_amount/credit_amount
                           {'account_id': sales_revenue_coa_id, 'description': 'بند معدل دائن', 'debit_amount': 0.0, 'credit_amount': 100.0},
                       ]
                       update_success = financial_manager.update_journal_entry(
                           draft_entry_id,
                           header_data={'description': updated_description},
                           lines_data=new_lines_data, # Replace existing lines
                           updated_by_user_id=current_user_id
                       )
                       if update_success:
                           print(f"Draft Journal Entry ID {draft_entry_id} updated successfully.")
                            # Fetch details again after update
                           updated_draft_entry_details = financial_manager.get_journal_entry_details(draft_entry_id)
                           if updated_draft_entry_details:
                                print("Updated Draft Journal Entry Details:")
                                print(f"  ID: {updated_draft_entry_details.get('id')}, is_posted: {updated_draft_entry_details.get('is_posted')}")
                                print(f"  Description: {updated_draft_entry_details.get('description')}")
                                print(f"  Totals: Debit={updated_draft_entry_details.get('total_debit')}, Credit={updated_draft_entry_details.get('total_credit')}")
                                print(f"  Lines Count: {len(updated_draft_entry_details.get('lines', []))}")
                           else:
                               print(f"Failed to fetch details for Updated Draft JE ID {draft_entry_id}.")

                       else:
                           print(f"Failed to update Draft Journal Entry ID {draft_entry_id}.")

                       # Test cancel_journal_entry (Draft) - This should delete the entry
                       print(f"\nAttempting to cancel (delete) Draft JE ID {draft_entry_id}...")
                       cancel_draft_success = financial_manager.cancel_journal_entry(draft_entry_id, "اختبار إلغاء مسودة وحذف", current_user_id)
                       if cancel_draft_success:
                           print(f"Draft Journal Entry ID {draft_entry_id} cancelled (deleted) successfully.")
                            # Try fetching again to confirm deletion
                           deleted_je_check = financial_manager.get_journal_entry_details(draft_entry_id)
                           if deleted_je_check is None:
                               print(f"Confirmed: Journal Entry ID {draft_entry_id} is deleted.")
                           else:
                               print(f"Error: Journal Entry ID {draft_entry_id} still exists after cancellation attempt.")

                       else:
                           print(f"Failed to cancel (delete) Draft Journal Entry ID {draft_entry_id}.")


                  # --- Test Posting and Cancelling a Posted JE ---

                  # Test create Draft JE + save lines + Post
                  print("\nAttempting to create Draft JE, add lines, and then Post it...")
                  post_header_data = {'journal_date': datetime.now().strftime('%Y-%m-%d'), 'description': 'قيد للاختبار والترحيل ثم الإلغاء'}
                  post_draft_id = financial_manager.create_journal_entry(post_header_data, created_by_user_id=current_user_id)

                  if post_draft_id:
                       print(f"Draft JE created for posting test with ID: {post_draft_id}")
                       # Add balanced lines to this draft
                       lines_to_post = [
                            {'account_id': cash_coa_id, 'description': 'بند مدين للترحيل', 'debit_amount': 300.0, 'credit_amount': 0.0},
                            {'account_id': sales_revenue_coa_id, 'description': 'بند دائن للترحيل', 'debit_amount': 0.0, 'credit_amount': 300.0},
                       ]
                       print("Adding lines to JE for posting...")
                       for line_data in lines_to_post:
                           financial_manager.add_journal_line(post_draft_id, line_data) # Add lines to the draft

                       # Test Posting
                       print(f"\nAttempting to Post JE ID {post_draft_id}...")
                       post_success = financial_manager.post_journal_entry(post_draft_id, user_id=current_user_id)
                       if post_success:
                            print(f"Journal Entry ID {post_draft_id} posted successfully.")
                            # Fetch details again to confirm status
                            posted_je_details = financial_manager.get_journal_entry_details(post_draft_id)
                            if posted_je_details and posted_je_details.get('is_posted') == 1:
                                print(f"Confirmed: JE ID {post_draft_id} status is now Posted.")
                            else:
                                print(f"Error: JE ID {post_draft_id} status is not Posted after posting attempt.")

                            # Test cancel_journal_entry (Posted) - This should create a reversal
                            print(f"\nAttempting to cancel Posted JE ID {post_draft_id}...")
                            cancel_posted_reason = "اختبار إلغاء قيد مرحل"
                            cancel_posted_success = financial_manager.cancel_journal_entry(post_draft_id, cancel_posted_reason, current_user_id)
                            if cancel_posted_success:
                                print(f"Posted Journal Entry ID {post_draft_id} cancelled successfully (reversal created).")
                                # Fetch original JE again to see description change
                                cancelled_original_je = financial_manager.get_journal_entry_details(post_draft_id)
                                if cancelled_original_je:
                                     print(f"Original JE description after cancellation: {cancelled_original_je.get('description')}")
                                else:
                                     print("Error: Original JE not found after cancellation.")

                                # Optional: Fetch the reversal JE using AuditLog or by searching recent JEs
                                print("\nChecking for the reversal Journal Entry...")
                                je_list_after_cancel = financial_manager.get_journal_entries_list()
                                reversal_je_found = False
                                for je in je_list_after_cancel:
                                     if je.get('description') and f"قيد عكسي لقيد يومية رقم {entry_details.get('journal_number')}" in je.get('description', ''):
                                          print(f"Found potential reversal JE: ID={je.get('id')}, Number={je.get('journal_number')}, Description={je.get('description')}")
                                          reversal_je_found = True
                                          break
                                if not reversal_je_found:
                                     print("Could not find the reversal Journal Entry.")


                            else:
                                print(f"Failed to cancel Posted Journal Entry ID {post_draft_id}.")

                       else:
                           print(f"Failed to Post JE ID {post_draft_id}.")

                  else:
                       print("Failed to create Draft JE for posting test.")


                  # Test get_journal_entries_list after all operations
                  print("\nFetching Journal Entries list...")
                  journal_entries_list = financial_manager.get_journal_entries_list()
                  if journal_entries_list:
                      print("Journal Entries List:")
                      for entry in journal_entries_list:
                          # Access using column names
                          print(f"  ID: {entry['id']}, Number: {entry['journal_number']}, Date: {entry['journal_date']}, is_posted: {entry['is_posted']}, Desc: {entry['description']}, Debit: {entry['total_debit']}, Credit: {entry['total_credit']}, Created By: {entry['created_by_username']}, Period: {entry['accounting_period_name']}")
                  else:
                       print("No journal entries found.")


        except Exception as e:
             print(f"An error occurred during Journal Entry tests execution: {e}")


        # --- Test Added Receipt/Payment Voucher Management functions (requires data) ---
        print("\n--- Testing Added Receipt/Payment Voucher Management functions (requires existing data) ---")
        # These tests are basic list retrievals. Full confirm/cancel require existing RV/PV data in the DB.

        try:
             # Test get_receipt_vouchers_list
             print("\nFetching Receipt Vouchers list...")
             rv_list = financial_manager.get_receipt_vouchers_list()
             if rv_list:
                  print(f"Found {len(rv_list)} Receipt Vouchers.")
                  # Print first few for example
                  for i, rv in enumerate(rv_list[:3]):
                       print(f"  RV {i+1}: ID={rv.get('id')}, Number={rv.get('voucher_number')}, Status={rv.get('status')}, Amount={rv.get('amount_received')}, Payer={rv.get('payer_entity_name')}, JE ID: {rv.get('journal_id')}") # Use amount_received, payer_entity_name, journal_id
             else:
                  print("No Receipt Vouchers found.")

             # Test get_all_payment_vouchers_summary
             print("\nFetching Payment Vouchers summary list...")
             pv_list = financial_manager.get_all_payment_vouchers_summary()
             if pv_list:
                  print(f"Found {len(pv_list)} Payment Vouchers.")
                  for i, pv in enumerate(pv_list[:3]):
                       print(f"  PV {i+1}: ID={pv.get('id')}, Number={pv.get('voucher_number')}, Status={pv.get('status')}, Amount={pv.get('amount_paid')}, Payee={pv.get('payee_entity_name')}, JE ID: {pv.get('journal_id')}") # Use amount_paid, payee_entity_name, journal_id
             else:
                  print("No Payment Vouchers found.")


             # To test confirm/cancel for RV/PV fully:
             # 1. Need to create a Draft RV/PV first (using create_receipt_voucher/create_payment_voucher - which are placeholders)
             # 2. Get its ID.
             # 3. Call confirm_receipt_voucher/confirm_payment_voucher.
             # 4. Check status and linked JE.
             # 5. Call cancel_receipt_voucher/cancel_payment_voucher.
             # 6. Check status and new reversing JE.

             print("\nConfirm/Cancel Receipt/Payment Voucher tests skipped (require creating vouchers first and linked CoA setup).")


        except Exception as e:
             print(f"An error occurred during Receipt/Payment Voucher list tests: {e}")


        # --- Test Getters for Voucher Forms ---
        print("\n--- Testing Getter functions for Voucher Forms ---")
        try:
            print("\nFetching Chart of Accounts for Vouchers...")
            coa_list = financial_manager.get_chart_of_accounts_for_vouchers()
            if coa_list:
                print(f"Found {len(coa_list)} CoA accounts.")
                for i, acc in enumerate(coa_list[:5]):
                    print(f"  {i+1}: ID={acc.get('id')}, Code={acc.get('account_code')}, Name={acc.get('account_name')}, Type={acc.get('account_type_name')}, Base Type={acc.get('base_type')}")
            else:
                print("No CoA accounts found.")

            print("\nFetching Customers for Vouchers...")
            customers_list = financial_manager.get_customers_for_vouchers() # Use get_customers_for_vouchers
            if customers_list:
                print(f"Found {len(customers_list)} customers.")
                for i, cust in enumerate(customers_list[:3]):
                    print(f"  {i+1}: ID={cust.get('id')}, Name={cust.get('full_name_company')}") # Use full_name_company
            else:
                print("No customers found.")

            print("\nFetching Vendors for Vouchers...")
            vendors_list = financial_manager.get_vendors_for_vouchers() # Use get_vendors_for_vouchers
            if vendors_list:
                print(f"Found {len(vendors_list)} vendors.")
                for i, vend in enumerate(vendors_list[:3]):
                    print(f"  {i+1}: ID={vend.get('id')}, Name={vend.get('full_name_company')}") # Use full_name_company
            else:
                print("No vendors found.")

            print("\nFetching Cash and Bank Accounts for Vouchers...")
            cb_accounts_list = financial_manager.get_cash_bank_accounts_for_vouchers() # Use get_cash_bank_accounts_for_vouchers
            if cb_accounts_list:
                print(f"Found {len(cb_accounts_list)} cash/bank accounts.")
                for i, cb in enumerate(cb_accounts_list[:3]):
                    print(f"  {i+1}: ID={cb.get('id')}, Name={cb.get('account_name')}, Type={cb.get('account_type')}") # Use account_name, account_type
            else:
                print("No cash or bank accounts found.")

            # Outstanding invoices/bills tests would require creating invoices/bills first

        except Exception as e:
             print(f"An error occurred during getter functions tests: {e}")


        print("\n--- FinancialVoucherManager Tests Complete ---")


    except Exception as e:
        print(f"An unhandled error occurred during the overall test execution: {e}")