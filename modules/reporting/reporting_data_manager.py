"""
وحدة استخراج البيانات لنظام التقارير والتحليلات
تتضمن الفئات والدوال المسؤولة عن استخراج البيانات من قاعدة البيانات وتجهيزها للمعالجة
"""

import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import sys
import os

# إضافة المسار الجذر للمشروع إلى مسار البحث
# استيراد مدير قاعدة البيانات من النظام الحالي
from core.db_manager import DBManager

class ReportingDataManager:
    """
    فئة مركزية لإدارة استخراج البيانات من قاعدة البيانات لأغراض التقارير والتحليلات
    """
    
    def __init__(self):
        """تهيئة مدير البيانات"""
        self.db_manager = DBManager()
        self._cache = {}  # تخزين مؤقت للاستعلامات المتكررة
        self._cache_timeout = 300  # مدة صلاحية التخزين المؤقت بالثواني (5 دقائق)
        self._cache_timestamps = {}  # توقيت آخر تحديث للتخزين المؤقت
    
    def _get_from_cache(self, cache_key):
        """استرجاع البيانات من التخزين المؤقت إذا كانت صالحة"""
        if cache_key in self._cache:
            timestamp = self._cache_timestamps.get(cache_key)
            if timestamp and (datetime.now() - timestamp).total_seconds() < self._cache_timeout:
                return self._cache[cache_key]
        return None
    
    def _store_in_cache(self, cache_key, data):
        """تخزين البيانات في التخزين المؤقت"""
        self._cache[cache_key] = data
        self._cache_timestamps[cache_key] = datetime.now()
    
    def clear_cache(self):
        """مسح التخزين المؤقت"""
        self._cache.clear()
        self._cache_timestamps.clear()
    
    # --- استعلامات البيانات المالية ---
    
    def get_chart_of_accounts(self):
        """استرجاع دليل الحسابات"""
        cache_key = "chart_of_accounts"
        cached_data = self._get_from_cache(cache_key)
        if cached_data is not None:
            return cached_data
        
        # تم التحقق من صحة هذا الاستعلام مقابل المخطط
        query = """
            SELECT
                coa.id,
                coa.account_code,
                coa.account_name,
                coa.account_type_id,
                at.name as account_type_name,
                at.base_type,
                at.normal_balance,
                coa.parent_account_id,
                (SELECT account_name FROM ChartOfAccounts WHERE id = coa.parent_account_id) as parent_account_name,
                coa.currency_id,
                c.currency_code,
                coa.description,
                coa.is_control_account,
                coa.is_active
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
            LEFT JOIN Currencies c ON coa.currency_id = c.id
            ORDER BY coa.account_code
        """
        
        result = self.db_manager.execute_query(query, fetch_all=True)
        self._store_in_cache(cache_key, result)
        return result
    
    def get_journal_entries(self, start_date=None, end_date=None, account_id=None):
        """
        استرجاع قيود اليومية
        
        المعلمات:
            start_date (str): تاريخ البداية بتنسيق 'YYYY-MM-DD'
            end_date (str): تاريخ النهاية بتنسيق 'YYYY-MM-DD'
            account_id (int): معرف الحساب للتصفية
        """
        params = []
        conditions = []
        
        if start_date:
            conditions.append("j.journal_date >= ?")
            params.append(start_date)
        
        if end_date:
            conditions.append("j.journal_date <= ?")
            params.append(end_date)
        
        account_condition = ""
        if account_id:
            account_condition = "AND jel.account_id = ?"
            params.append(account_id)
        
        cache_key = f"journal_entries_{start_date}_{end_date}_{account_id}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data is not None:
            return cached_data
        
        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)
        
        # تعديل: استخدام الجداول والحقول الصحيحة (Journals, JournalEntryLines)
        query = f"""
            SELECT
                j.id as journal_entry_id,
                j.journal_number as entry_number,
                j.journal_date as entry_date,
                j.source_document_type as reference,
                j.description as entry_description,
                j.is_posted,
                j.created_at,
                j.updated_at,
                jel.id as line_id,
                jel.account_id,
                coa.account_code,
                coa.account_name,
                at.base_type as account_base_type,
                at.normal_balance,
                jel.debit_amount,
                jel.credit_amount,
                jel.description as line_description
            FROM Journals j
            JOIN JournalEntryLines jel ON j.id = jel.journal_id
            JOIN ChartOfAccounts coa ON jel.account_id = coa.id
            JOIN AccountTypes at ON coa.account_type_id = at.id
            {where_clause}
            {account_condition}
            ORDER BY j.journal_date DESC, j.id DESC, jel.id
        """
        
        result = self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        self._store_in_cache(cache_key, result)
        return result
    
    def get_account_balances(self, account_type=None, as_of_date=None, start_date=None, end_date=None):
        """
        استرجاع أرصدة الحسابات.
        - لحسابات الميزانية (Assets, Liabilities, Equity), استخدم `as_of_date`.
        - لحسابات قائمة الدخل (Revenue, Expenses), استخدم `start_date` و `end_date`.
        """
        params = []
        date_condition = ""
        cache_key_parts = [account_type]

        # ================== الحل للمشكلة ==================
        # تحديد شرط التاريخ ديناميكياً بناءً على المعلمات المتوفرة
        if start_date and end_date:
            # لحساب حركة فترة (قائمة الدخل)
            date_condition = "AND j.journal_date BETWEEN ? AND ?"
            params.extend([start_date, end_date])
            cache_key_parts.extend([start_date, end_date])
        elif as_of_date:
            # لحساب رصيد تراكمي (ميزانية عمومية)
            date_condition = "AND j.journal_date <= ?"
            params.append(as_of_date)
            cache_key_parts.append(as_of_date)
        else:
            # حالة افتراضية إذا لم يتم توفير تاريخ
            default_date = datetime.now().strftime('%Y-%m-%d')
            date_condition = "AND j.journal_date <= ?"
            params.append(default_date)
            cache_key_parts.append(default_date)

        cache_key = "_".join(map(str, cache_key_parts))
        cached_data = self._get_from_cache(cache_key)
        if cached_data is not None:
            return cached_data

        account_type_condition = ""
        if account_type:
            account_type_condition = "AND at.base_type = ?"
            params.append(account_type)

        query = f"""
            SELECT
                coa.id,
                coa.account_code,
                coa.account_name,
                at.base_type,
                at.normal_balance,
                (
                    SELECT 
                        CASE 
                            WHEN at.normal_balance = 'Debit' THEN 
                                SUM(IFNULL(jel.debit_amount, 0) - IFNULL(jel.credit_amount, 0))
                            ELSE 
                                SUM(IFNULL(jel.credit_amount, 0) - IFNULL(jel.debit_amount, 0))
                        END
                    FROM JournalEntryLines jel
                    JOIN Journals j ON jel.journal_id = j.id
                    WHERE jel.account_id = coa.id
                    {date_condition}
                    AND j.is_posted = 1
                ) as balance
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
            WHERE coa.is_active = 1
            {account_type_condition}
            GROUP BY coa.id, coa.account_code, coa.account_name, at.base_type, at.normal_balance
            HAVING balance IS NOT NULL
            ORDER BY coa.account_code
        """
        
        result = self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        
        processed_result = []
        for row in result:
            row_dict = dict(row)
            if row_dict['balance'] is None:
                row_dict['balance'] = 0
            processed_result.append(row_dict)
        
        self._store_in_cache(cache_key, processed_result)
        return processed_result
    
    # --- استعلامات البيانات التشغيلية ---
    
    def get_sales_data(self, start_date=None, end_date=None, customer_id=None, item_id=None):
        """
        استرجاع بيانات المبيعات
        """
        params = []
        conditions = []
        
        if start_date:
            conditions.append("si.invoice_date >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("si.invoice_date <= ?")
            params.append(end_date)
        if customer_id:
            conditions.append("si.customer_id = ?")
            params.append(customer_id)
        
        item_condition = ""
        if item_id:
            item_condition = "AND sii.item_id = ?"
            params.append(item_id)
        
        cache_key = f"sales_data_{start_date}_{end_date}_{customer_id}_{item_id}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data is not None:
            return cached_data
        
        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
        
        # تعديل: استخدام الجداول والحقول الصحيحة (SalesInvoices, SalesInvoiceItems, Customers, Items)
        query = f"""
            SELECT
                si.id as invoice_id,
                si.invoice_number,
                si.invoice_date,
                si.due_date,
                si.customer_id,
                cust.full_name_company as customer_name,
                si.total_amount,
                si.status,
                sii.id as line_id,
                sii.item_id,
                i.item_code,
                i.name_ar as item_name,
                sii.quantity_in_selected_unit,
                sii.price_in_selected_unit,
                sii.discount_percentage,
                sii.tax_rate as tax_percentage,
                sii.total_line_amount as line_total,
                c.currency_code
            FROM SalesInvoices si
            JOIN SalesInvoiceItems sii ON si.id = sii.sales_invoice_id
            JOIN Customers cust ON si.customer_id = cust.id
            JOIN Items i ON sii.item_id = i.id
            LEFT JOIN Currencies c ON si.currency_id = c.id
            {where_clause}
            {item_condition}
            ORDER BY si.invoice_date DESC, si.id DESC, sii.id
        """
        
        result = self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        self._store_in_cache(cache_key, result)
        return result
    
    def get_purchase_data(self, start_date=None, end_date=None, supplier_id=None, item_id=None):
        """
        استرجاع بيانات المشتريات
        """
        params = []
        conditions = []
        
        if start_date:
            conditions.append("po.order_date >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("po.order_date <= ?")
            params.append(end_date)
        if supplier_id:
            conditions.append("po.vendor_id = ?")
            params.append(supplier_id)
        
        item_condition = ""
        if item_id:
            item_condition = "AND poi.item_id = ?"
            params.append(item_id)
        
        cache_key = f"purchase_data_{start_date}_{end_date}_{supplier_id}_{item_id}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data is not None:
            return cached_data
        
        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

        # تعديل: استخدام الجداول والحقول الصحيحة (PurchaseOrders, PurchaseOrderItems, Vendors, Items)
        query = f"""
            SELECT
                po.id as order_id,
                po.po_number as order_number,
                po.order_date,
                po.expected_delivery_date,
                po.vendor_id as supplier_id,
                v.full_name_company as supplier_name,
                po.total_amount,
                po.status,
                poi.id as line_id,
                poi.item_id,
                i.item_code,
                i.name_ar as item_name,
                poi.quantity_in_selected_unit,
                poi.price_in_selected_unit,
                poi.discount_percentage,
                poi.tax_rate as tax_percentage,
                poi.total_line_amount as line_total,
                c.currency_code
            FROM PurchaseOrders po
            JOIN PurchaseOrderItems poi ON po.id = poi.purchase_order_id
            JOIN Vendors v ON po.vendor_id = v.id
            JOIN Items i ON poi.item_id = i.id
            LEFT JOIN Currencies c ON po.currency_id = c.id
            {where_clause}
            {item_condition}
            ORDER BY po.order_date DESC, po.id DESC, poi.id
        """
        
        result = self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        self._store_in_cache(cache_key, result)
        return result
    
    def get_inventory_data(self, warehouse_id=None, item_id=None, as_of_date=None):
        """
        استرجاع بيانات المخزون
        """
        if not as_of_date:
            as_of_date = datetime.now().strftime('%Y-%m-%d')
        
        params = [as_of_date]
        conditions = []
        
        if warehouse_id:
            conditions.append("it.warehouse_id = ?")
            params.append(warehouse_id)
        if item_id:
            conditions.append("it.item_id = ?")
            params.append(item_id)
        
        cache_key = f"inventory_data_{warehouse_id}_{item_id}_{as_of_date}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data is not None:
            return cached_data
        
        where_clause = "AND " + " AND ".join(conditions) if conditions else ""
        
        # تعديل: إعادة كتابة الاستعلام بالكامل ليعتمد على InventoryTransactions
        query = f"""
            SELECT
                i.id as item_id,
                i.item_code,
                i.name_ar as item_name,
                i.item_type,
                i.item_category_id,
                ic.name as category_name,
                i.base_unit_of_measure_id as default_uom_id,
                uom.name as uom_name,
                w.id as warehouse_id,
                w.name as warehouse_name,
                (
                    SELECT SUM(IFNULL(it.quantity_in, 0) - IFNULL(it.quantity_out, 0))
                    FROM InventoryTransactions it
                    WHERE it.item_id = i.id
                    AND it.warehouse_id = w.id
                    AND it.transaction_date <= ?
                ) as current_quantity,
                i.reorder_level,
                i.default_sale_price as default_selling_price,
                i.default_purchase_price
            FROM Items i
            CROSS JOIN Warehouses w
            LEFT JOIN ItemCategories ic ON i.item_category_id = ic.id
            LEFT JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.is_active = 1
            AND w.is_active = 1
            {where_clause.replace("it.warehouse_id", "w.id").replace("it.item_id", "i.id")}
            ORDER BY i.item_code, w.name
        """
        
        result = self.db_manager.execute_query(query, tuple(params), fetch_all=True)
        
        processed_result = []
        for row in result:
            row_dict = dict(row)
            if row_dict['current_quantity'] is None:
                row_dict['current_quantity'] = 0
            processed_result.append(row_dict)
        
        self._store_in_cache(cache_key, processed_result)
        return processed_result
    

    def get_accounts_receivable(self, as_of_date=None, customer_id=None):
        """
        استرجاع بيانات الذمم المدينة مع تصحيح الاستعلام.
        """
        if not as_of_date:
            as_of_date = datetime.now().strftime('%Y-%m-%d')
        
        params = [as_of_date, as_of_date]
        customer_condition = ""
        if customer_id:
            customer_condition = "AND si.customer_id = ?"
            params.append(customer_id)
        
        # ================== الحل للمشكلة ==================
        # نقل شرط التحقق من الرصيد من HAVING إلى WHERE
        query = f"""
            SELECT
                si.id as invoice_id,
                si.invoice_number,
                si.invoice_date,
                si.due_date,
                si.customer_id,
                cust.full_name_company as customer_name,
                (si.total_amount - si.amount_paid) as balance,
                JULIANDAY(?) - JULIANDAY(si.due_date) as days_overdue
            FROM SalesInvoices si
            JOIN Customers cust ON si.customer_id = cust.id
            WHERE si.status NOT IN ('Paid', 'Cancelled', 'POS_Completed')
            AND si.invoice_date <= ?
            AND (si.total_amount - si.amount_paid) > 0.01  -- الشرط الصحيح هنا
            {customer_condition}
            ORDER BY si.due_date
        """
        # =================================================

        return self.db_manager.execute_query(query, tuple(params), fetch_all=True)
    
    
    def get_accounts_payable(self, as_of_date=None, supplier_id=None):
        """
        استرجاع بيانات الذمم الدائنة مع تصحيح الاستعلام.
        """
        if not as_of_date:
            as_of_date = datetime.now().strftime('%Y-%m-%d')
        
        params = [as_of_date, as_of_date]
        supplier_condition = ""
        if supplier_id:
            supplier_condition = "AND vb.vendor_id = ?"
            params.append(supplier_id)
        
        # ================== الحل للمشكلة ==================
        # نقل شرط التحقق من الرصيد من HAVING إلى WHERE
        query = f"""
            SELECT
                vb.id as bill_id,
                vb.bill_number,
                vb.vendor_bill_number,
                vb.bill_date,
                vb.due_date,
                vb.vendor_id as supplier_id,
                v.full_name_company as supplier_name,
                (vb.total_amount - vb.amount_paid) as balance,
                JULIANDAY(?) - JULIANDAY(vb.due_date) as days_overdue
            FROM VendorBills vb
            JOIN Vendors v ON vb.vendor_id = v.id
            WHERE vb.status NOT IN ('Paid', 'Cancelled')
            AND vb.bill_date <= ?
            AND (vb.total_amount - vb.amount_paid) > 0.01 -- الشرط الصحيح هنا
            {supplier_condition}
            ORDER BY vb.due_date
        """
        # =================================================

        return self.db_manager.execute_query(query, tuple(params), fetch_all=True)

    
    def get_cash_flow(self, start_date=None, end_date=None):
        """
        استرجاع بيانات التدفق النقدي
        """
        if not start_date:
            start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        cache_key = f"cash_flow_{start_date}_{end_date}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data is not None:
            return cached_data
        
        # تعديل: استخدام الجداول الصحيحة (Customers, Vendors)
        receipts_query = """
            SELECT
                rv.id,
                rv.voucher_number,
                rv.voucher_date,
                rv.amount_received as amount,
                rv.description,
                COALESCE(cust.full_name_company, rv.payer_name) as party_name,
                'Receipt' as transaction_type,
                c.currency_code
            FROM ReceiptVouchers rv
            LEFT JOIN Customers cust ON rv.customer_id = cust.id
            LEFT JOIN Currencies c ON rv.currency_id = c.id
            WHERE rv.voucher_date BETWEEN ? AND ? AND rv.status = 'Posted'
        """
        
        payments_query = """
            SELECT
                pv.id,
                pv.voucher_number,
                pv.voucher_date,
                pv.total_amount as amount,
                pv.description,
                COALESCE(v.full_name_company, pv.payee_name) as party_name,
                'Payment' as transaction_type,
                c.currency_code
            FROM PaymentVouchers pv
            LEFT JOIN Vendors v ON pv.vendor_id = v.id
            LEFT JOIN Currencies c ON pv.currency_id = c.id
            WHERE pv.voucher_date BETWEEN ? AND ? AND pv.is_posted = 1
        """
        
        receipts = self.db_manager.execute_query(receipts_query, (start_date, end_date), fetch_all=True)
        payments = self.db_manager.execute_query(payments_query, (start_date, end_date), fetch_all=True)
        
        result = []
        if receipts:
            result.extend([dict(row) for row in receipts])
        if payments:
            result.extend([dict(row) for row in payments])
        
        if result:
            result.sort(key=lambda x: x['voucher_date'])
        
        self._store_in_cache(cache_key, result)
        return result
    
    # --- دوال مساعدة ---
    
    def convert_to_dataframe(self, data):
        """تحويل البيانات إلى إطار بيانات pandas"""
        if not data:
            return pd.DataFrame()
        return pd.DataFrame([dict(row) for row in data])

    
    def get_period_data(self, data_function, period_type, start_date=None, end_date=None, **kwargs):
        """
        استرجاع بيانات لفترة زمنية محددة مع تقسيمها حسب نوع الفترة
        """
        if not start_date:
            start_date = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        data = data_function(start_date=start_date, end_date=end_date, **kwargs)
        df = self.convert_to_dataframe(data)
        
        if df.empty:
            return pd.DataFrame()
        
        date_column = None
        if 'invoice_date' in df.columns:
            date_column = 'invoice_date'
        elif 'order_date' in df.columns:
            date_column = 'order_date'
        elif 'voucher_date' in df.columns:
            date_column = 'voucher_date'
        elif 'entry_date' in df.columns:
            date_column = 'entry_date'
        elif 'bill_date' in df.columns:
            date_column = 'bill_date'

        if not date_column:
            return df
        
        df[date_column] = pd.to_datetime(df[date_column])
        
        if period_type == 'daily':
            df['period'] = df[date_column].dt.date
        elif period_type == 'weekly':
            df['period'] = df[date_column].dt.to_period('W').apply(lambda x: x.start_time.date())
        elif period_type == 'monthly':
            df['period'] = df[date_column].dt.to_period('M').apply(lambda x: x.start_time.date())
        elif period_type == 'quarterly':
            df['period'] = df[date_column].dt.to_period('Q').apply(lambda x: x.start_time.date())
        elif period_type == 'yearly':
            df['period'] = df[date_column].dt.to_period('Y').apply(lambda x: x.start_time.date())
        
        return df