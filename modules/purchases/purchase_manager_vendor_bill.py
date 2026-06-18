"""
تحديث مدير المشتريات لإضافة وظائف فاتورة المورد والربط المحاسبي
"""

import sqlite3
import datetime
import os
from core.db_manager import DBManager
#from core.accounting_manager import AccountingManager

class PurchaseManager:
    def __init__(self):
        self.db = DBManager()
 #       self.accounting_manager = AccountingManager()
    
    # الدوال الموجودة مسبقاً (تم الاحتفاظ بها)
    
    # دوال جديدة لفواتير الموردين
    
    def generate_vendor_bill_number(self):
        """توليد رقم فاتورة مورد جديد"""
        # الحصول على آخر رقم تسلسلي
        query = """
        SELECT MAX(CAST(SUBSTR(bill_number, 4) AS INTEGER)) as last_number
        FROM VendorBills
        WHERE bill_number LIKE 'VB-%'
        """
        result = self.db.execute_query(query, fetch_one=True)
        
        last_number = result['last_number'] if result and result['last_number'] else 0
        new_number = last_number + 1
        
        # تنسيق الرقم الجديد
        return f"VB-{new_number:06d}"
    
    def get_all_direct_purchases(self):
        """
        الحصول على جميع فواتير الشراء المباشرة لعرضها في القائمة الرئيسية.
        """
        query = """
        SELECT
            vb.id,
            vb.bill_number AS invoice_number, -- UI expects 'invoice_number'
            vb.bill_date AS invoice_date,     -- UI expects 'invoice_date'
            vb.total_amount,
            vb.status,
            v.full_name_company AS vendor_name,
            u.full_name AS created_by_user_name
        FROM VendorBills vb
        LEFT JOIN Vendors v ON vb.vendor_id = v.id
        LEFT JOIN Users u ON vb.created_by_user_id = u.id
        ORDER BY vb.bill_date DESC, vb.id DESC
        """
        return self.db.execute_query(query, fetch_all=True)
    

    def get_direct_purchase_details(self, invoice_id):
        """
        الحصول على كامل تفاصيل فاتورة شراء مباشر واحدة.
        """
        header_query = """
        SELECT
            vb.id,
            vb.bill_number AS invoice_number,
            vb.vendor_bill_number,
            vb.bill_date AS invoice_date,
            vb.due_date,
            vb.vendor_id,
            vb.warehouse_id,
            vb.currency_id,
            vb.payment_term_id,
            vb.notes,
            vb.status
        FROM VendorBills vb
        """
        header = self.db.execute_query(header_query, (invoice_id,), fetch_one=True)

        if not header:
            return None

        items_query = """
        SELECT
            vbi.item_id,
            vbi.description,
            vbi.quantity,
            vbi.unit_of_measure,
            vbi.unit_price,
            vbi.discount_percentage,
            vbi.discount_amount,
            vbi.tax_rate,
            vbi.total_line_amount
        FROM VendorBillItems vbi
        WHERE vbi.vendor_bill_id = ?
        """
        items = self.db.execute_query(items_query, (invoice_id,), fetch_all=True)

        return {'header': header, 'items': items}

    def add_direct_purchase(self, invoice_data):
        """
        إضافة فاتورة شراء مباشر جديدة.
        """
        # إضافة النوع للفاتورة لتمييزها
        invoice_data['header']['bill_type'] = 'DirectPurchase'
        return self.add_vendor_bill(invoice_data)

    def update_direct_purchase(self, invoice_data):
        """
        تحديث فاتورة شراء مباشر قائمة.
        """
        invoice_data['header']['bill_type'] = 'DirectPurchase'
        return self.update_vendor_bill(invoice_data)

    def approve_direct_purchase(self, invoice_id, user_id):
        """
        اعتماد فاتورة شراء مباشر. (تستخدم نفس منطق اعتماد فاتورة المورد)
        """
        # في المستقبل، قد يكون هناك منطق مختلف هنا، لكن حالياً هي نفس العملية
        return self.approve_vendor_bill(invoice_id, user_id)

    def delete_direct_purchase(self, invoice_id):
        """
        حذف فاتورة شراء مباشر (فقط إذا كانت مسودة).
        """
        check_query = "SELECT status FROM VendorBills WHERE id = ? AND bill_type = 'DirectPurchase'"
        bill = self.db.execute_query(check_query, (invoice_id,), fetch_one=True)

        if not bill:
            raise ValueError("الفاتورة غير موجودة.")
        
        if bill['status'] != 'draft':
            raise ValueError("لا يمكن حذف الفاتورة إلا إذا كانت في حالة 'مسودة'.")

        delete_query = "DELETE FROM VendorBills WHERE id = ?"
        self.db.execute_query(delete_query, (invoice_id,))
        return True
        
    def cancel_direct_purchase(self, invoice_id, user_id):
        """
        إلغاء فاتورة شراء مباشر.
        """
        return self.cancel_vendor_bill(invoice_id, user_id)

    

    def get_active_vendors_for_selection(self):
        query = "SELECT id, full_name_company FROM Vendors WHERE is_active = 1 ORDER BY full_name_company"
        return self.db.execute_query(query, fetch_all=True)


    

    
    def get_active_currencies_for_selection(self):
        """الحصول على قائمة العملات النشطة للاختيار"""
        query = """
        SELECT id, currency_code, currency_name, exchange_rate
        FROM Currencies
        WHERE is_active = 1
        ORDER BY currency_code
        """
        return self.db.execute_query(query, fetch_all=True)
    
    def get_active_payment_terms_for_selection(self):
        """الحصول على قائمة شروط الدفع النشطة للاختيار"""
        query = """
        SELECT id, name, days_due, description
        FROM PaymentTerms
        ORDER BY name
        """
        return self.db.execute_query(query, fetch_all=True)
    
    def get_all_items_summary(self):
        """Fetches a summary of all items for display in a table."""
        query = """
            SELECT 
                i.id, i.item_code, i.name_ar, i.name_en, ic.name as category_name, 
                uom.name as unit_name, i.item_type, i.default_sale_price, i.is_active
            FROM Items i
            LEFT JOIN ItemCategories ic ON i.item_category_id = ic.id
            LEFT JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            ORDER BY i.item_code
        """
        return self.db.execute_query(query, fetch_all=True)


    def get_item_details(self, item_id):
        query = """
            SELECT 
                i.description,
                uom.name AS uom_name,
                i.default_purchase_price AS cost_price
            FROM Items i
            LEFT JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.id = ?
        """
        return self.db.execute_query(query, (item_id,), fetch_one=True)

    
    def get_active_warehouses_for_selection(self):
        query = "SELECT id, name FROM Warehouses WHERE is_active = 1 ORDER BY name"
        return self.db.execute_query(query, fetch_all=True)

    
    def get_approved_goods_receipts_not_billed(self):
        """الحصول على مستندات استلام البضاعة المعتمدة وغير المفوترة"""
        query = """
        SELECT grn.id, grn.grn_number, grn.receipt_date, grn.vendor_id,
               v.name as vendor_name, grn.purchase_order_id, po.po_number
        FROM GoodsReceiptNotes grn
        LEFT JOIN Vendors v ON grn.vendor_id = v.id
        LEFT JOIN PurchaseOrders po ON grn.purchase_order_id = po.id
        WHERE grn.status = 'approved'
        AND grn.id NOT IN (
            SELECT goods_receipt_note_id FROM VendorBills
            WHERE goods_receipt_note_id IS NOT NULL
            AND status != 'cancelled'
        )
        ORDER BY grn.receipt_date DESC
        """
        return self.db.execute_query(query, fetch_all=True)
    
    def get_approved_purchase_orders_not_billed(self):
        """الحصول على أوامر الشراء المعتمدة وغير المفوترة بالكامل"""
        query = """
        SELECT po.id, po.po_number, po.order_date, po.vendor_id,
               v.name as vendor_name, po.total_amount, po.status
        FROM PurchaseOrders po
        LEFT JOIN Vendors v ON po.vendor_id = v.id
        WHERE po.status IN ('approved', 'partially_received', 'fully_received')
        AND po.id NOT IN (
            SELECT purchase_order_id FROM VendorBills
            WHERE purchase_order_id IS NOT NULL
            AND status != 'cancelled'
        )
        ORDER BY po.order_date DESC
        """
        return self.db.execute_query(query, fetch_all=True)
    
    def add_vendor_bill(self, bill_data):
        """إضافة فاتورة مورد جديدة"""
        # استخراج بيانات رأس الفاتورة
        header = bill_data['header']
        items = bill_data['items']
        
        # توليد رقم الفاتورة
        bill_number = self.generate_vendor_bill_number()
        
        # إدراج رأس الفاتورة
        header_query = """
        INSERT INTO VendorBills (
            bill_number, vendor_bill_number, vendor_id, bill_date, due_date,
            purchase_order_id, goods_receipt_note_id, currency_id, payment_term_id,
            subtotal_amount, discount_amount, tax_amount, total_amount,
            bill_type, status, notes, created_by_user_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        header_params = (
            bill_number,
            header['vendor_bill_number'],
            header['vendor_id'],
            header['bill_date'],
            header['due_date'],
            header.get('purchase_order_id'),
            header.get('goods_receipt_note_id'),
            header['currency_id'],
            header['payment_term_id'],
            header['subtotal_amount'],
            header['discount_amount'],
            header['tax_amount'],
            header['total_amount'],
            header['bill_type'],
            'draft',  # الحالة الافتراضية هي مسودة
            header.get('notes', ''),
            bill_data['created_by_user_id']
        )
        
        bill_id = self.db.execute_query(header_query, header_params)
        
        # إدراج بنود الفاتورة
        items_query = """
        INSERT INTO VendorBillItems (
            vendor_bill_id, item_id, description, quantity,
            unit_of_measure, unit_price, discount_percentage,
            discount_amount, tax_rate, total_line_amount
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        for item in items:
            item_params = (
                bill_id,
                item['item_id'],
                item['description'],
                item['quantity'],
                item['unit_of_measure'],
                item['unit_price'],
                item['discount_percentage'],
                item['discount_amount'],
                item['tax_rate'],
                item['total_line_amount']
            )
            
            self.db.execute_query(items_query, item_params)
        
        # إرجاع معرف الفاتورة ورقمها
        return {'id': bill_id, 'bill_number': bill_number}
    
    def update_vendor_bill(self, bill_data):
        """تحديث فاتورة مورد موجودة"""
        # استخراج بيانات رأس الفاتورة
        header = bill_data['header']
        items = bill_data['items']
        bill_id = header['id']
        
        # التحقق من وجود الفاتورة
        check_query = "SELECT id, status FROM VendorBills WHERE id = ?"
        bill_check = self.db.execute_query(check_query, (bill_id,), fetch_one=True)
        
        if not bill_check:
            raise ValueError(f"فاتورة المورد رقم {bill_id} غير موجودة")
        
        if bill_check['status'] not in ['draft']:
            raise ValueError(f"لا يمكن تعديل فاتورة المورد في الحالة {bill_check['status']}")
        
        # تحديث رأس الفاتورة
        header_query = """
        UPDATE VendorBills SET
            vendor_bill_number = ?, vendor_id = ?, bill_date = ?, due_date = ?,
            purchase_order_id = ?, goods_receipt_note_id = ?, currency_id = ?, payment_term_id = ?,
            subtotal_amount = ?, discount_amount = ?, tax_amount = ?, total_amount = ?,
            bill_type = ?, notes = ?
        WHERE id = ?
        """
        
        header_params = (
            header['vendor_bill_number'],
            header['vendor_id'],
            header['bill_date'],
            header['due_date'],
            header.get('purchase_order_id'),
            header.get('goods_receipt_note_id'),
            header['currency_id'],
            header['payment_term_id'],
            header['subtotal_amount'],
            header['discount_amount'],
            header['tax_amount'],
            header['total_amount'],
            header['bill_type'],
            header.get('notes', ''),
            bill_id
        )
        
        self.db.execute_query(header_query, header_params)
        
        # حذف بنود الفاتورة الحالية
        delete_items_query = "DELETE FROM VendorBillItems WHERE vendor_bill_id = ?"
        self.db.execute_query(delete_items_query, (bill_id,))
        
        # إدراج بنود الفاتورة الجديدة
        items_query = """
        INSERT INTO VendorBillItems (
            vendor_bill_id, item_id, description, quantity,
            unit_of_measure, unit_price, discount_percentage,
            discount_amount, tax_rate, total_line_amount
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        for item in items:
            item_params = (
                bill_id,
                item['item_id'],
                item['description'],
                item['quantity'],
                item['unit_of_measure'],
                item['unit_price'],
                item['discount_percentage'],
                item['discount_amount'],
                item['tax_rate'],
                item['total_line_amount']
            )
            
            self.db.execute_query(items_query, item_params)
        
        # الحصول على رقم الفاتورة
        bill_number_query = "SELECT bill_number FROM VendorBills WHERE id = ?"
        bill_number_result = self.db.execute_query(bill_number_query, (bill_id,), fetch_one=True)
        
        # إرجاع معرف الفاتورة ورقمها
        return {'id': bill_id, 'bill_number': bill_number_result['bill_number']}
    
    def approve_vendor_bill(self, bill_id, approved_by_user_id):
        """اعتماد فاتورة مورد"""
        # التحقق من وجود الفاتورة
        check_query = """
        SELECT vb.id, vb.status, vb.vendor_id, vb.total_amount, vb.bill_number,
               vb.purchase_order_id, vb.goods_receipt_note_id, vb.bill_date,
               v.name as vendor_name, v.account_id as vendor_account_id
        FROM VendorBills vb
        LEFT JOIN Vendors v ON vb.vendor_id = v.id
        WHERE vb.id = ?
        """
        bill_check = self.db.execute_query(check_query, (bill_id,), fetch_one=True)
        
        if not bill_check:
            raise ValueError(f"فاتورة المورد رقم {bill_id} غير موجودة")
        
        if bill_check['status'] != 'draft':
            raise ValueError(f"لا يمكن اعتماد فاتورة المورد في الحالة {bill_check['status']}")
        
        # التحقق من وجود حساب للمورد
        if not bill_check['vendor_account_id']:
            raise ValueError(f"المورد {bill_check['vendor_name']} ليس له حساب محاسبي مرتبط")
        
        # تحديث حالة الفاتورة
        update_query = """
        UPDATE VendorBills SET
            status = 'approved',
            approved_by_user_id = ?,
            approval_date = ?
        WHERE id = ?
        """
        
        current_date = datetime.datetime.now().strftime("%Y-%m-%d")
        
        self.db.execute_query(update_query, (approved_by_user_id, current_date, bill_id))
        
        # إنشاء القيد المحاسبي
        journal_entry_id = self._create_accounting_entry_for_vendor_bill(bill_id)
        
        # تحديث رصيد المورد
        self._update_vendor_balance_for_bill(bill_id)
        
        # تحديث معرف القيد المحاسبي في الفاتورة
        update_journal_query = """
        UPDATE VendorBills SET
            journal_entry_id = ?
        WHERE id = ?
        """
        
        self.db.execute_query(update_journal_query, (journal_entry_id, bill_id))
        
        return {'id': bill_id, 'status': 'approved', 'journal_entry_id': journal_entry_id}
    
    def _create_accounting_entry_for_vendor_bill(self, bill_id):
        """إنشاء القيد المحاسبي لفاتورة المورد"""
        # الحصول على تفاصيل الفاتورة
        bill_query = """
        SELECT vb.id, vb.bill_number, vb.vendor_id, vb.total_amount, vb.bill_date,
               vb.subtotal_amount, vb.tax_amount, vb.discount_amount,
               v.name as vendor_name, v.account_id as vendor_account_id
        FROM VendorBills vb
        LEFT JOIN Vendors v ON vb.vendor_id = v.id
        WHERE vb.id = ?
        """
        
        bill = self.db.execute_query(bill_query, (bill_id,), fetch_one=True)
        
        if not bill:
            raise ValueError(f"فاتورة المورد رقم {bill_id} غير موجودة")
        
        # الحصول على بنود الفاتورة
        items_query = """
        SELECT vbi.item_id, vbi.total_line_amount, i.name as item_name,
               i.inventory_account_id, i.expense_account_id
        FROM VendorBillItems vbi
        LEFT JOIN Items i ON vbi.item_id = i.id
        WHERE vbi.vendor_bill_id = ?
        """
        
        items = self.db.execute_query(items_query, (bill_id,), fetch_all=True)
        
        # الحصول على حسابات النظام الافتراضية
        system_accounts_query = """
        SELECT account_type, account_id
        FROM SystemAccounts
        WHERE account_type IN ('inventory', 'accounts_payable', 'purchase_tax', 'purchase_discount')
        """
        
        system_accounts = self.db.execute_query(system_accounts_query, fetch_all=True)
        
        # تحويل حسابات النظام إلى قاموس
        system_accounts_dict = {}
        for account in system_accounts:
            system_accounts_dict[account['account_type']] = account['account_id']
        
        # إعداد بيانات القيد المحاسبي
        journal_entry = {
            'journal_date': bill['bill_date'],
            'reference_type': 'vendor_bill',
            'reference_id': bill_id,
            'description': f"فاتورة مورد رقم {bill['bill_number']} - {bill['vendor_name']}",
            'is_posted': True,
            'lines': []
        }
        
        # إضافة سطر دائن لحساب المورد (الذمم الدائنة)
        vendor_account_id = bill['vendor_account_id']
        if not vendor_account_id:
            vendor_account_id = system_accounts_dict.get('accounts_payable')
        
        journal_entry['lines'].append({
            'account_id': vendor_account_id,
            'debit': 0,
            'credit': bill['total_amount'],
            'description': f"فاتورة مورد رقم {bill['bill_number']} - {bill['vendor_name']}"
        })
        
        # إضافة سطور مدينة لحسابات المخزون أو المصروفات
        for item in items:
            # تحديد الحساب المدين (مخزون أو مصروف)
            if item['inventory_account_id']:
                debit_account_id = item['inventory_account_id']
            elif item['expense_account_id']:
                debit_account_id = item['expense_account_id']
            else:
                debit_account_id = system_accounts_dict.get('inventory')
            
            journal_entry['lines'].append({
                'account_id': debit_account_id,
                'debit': item['total_line_amount'],
                'credit': 0,
                'description': f"فاتورة مورد - {item['item_name']}"
            })
        
        # إضافة سطر مدين للضريبة إذا وجدت
        if bill['tax_amount'] > 0:
            tax_account_id = system_accounts_dict.get('purchase_tax')
            if tax_account_id:
                journal_entry['lines'].append({
                    'account_id': tax_account_id,
                    'debit': bill['tax_amount'],
                    'credit': 0,
                    'description': f"ضريبة فاتورة مورد رقم {bill['bill_number']}"
                })
        
        # إضافة سطر دائن للخصم إذا وجد
        if bill['discount_amount'] > 0:
            discount_account_id = system_accounts_dict.get('purchase_discount')
            if discount_account_id:
                journal_entry['lines'].append({
                    'account_id': discount_account_id,
                    'debit': 0,
                    'credit': bill['discount_amount'],
                    'description': f"خصم فاتورة مورد رقم {bill['bill_number']}"
                })
        
        # إنشاء القيد المحاسبي
        journal_entry_id = self.accounting_manager.create_journal_entry(journal_entry)
        
        return journal_entry_id
    
    def _update_vendor_balance_for_bill(self, bill_id):
        """تحديث رصيد المورد لفاتورة المورد"""
        # الحصول على تفاصيل الفاتورة
        bill_query = """
        SELECT vb.id, vb.bill_number, vb.vendor_id, vb.total_amount, vb.bill_date,
               v.name as vendor_name
        FROM VendorBills vb
        LEFT JOIN Vendors v ON vb.vendor_id = v.id
        WHERE vb.id = ?
        """
        
        bill = self.db.execute_query(bill_query, (bill_id,), fetch_one=True)
        
        if not bill:
            raise ValueError(f"فاتورة المورد رقم {bill_id} غير موجودة")
        
        # إنشاء حركة رصيد المورد
        vendor_transaction = {
            'vendor_id': bill['vendor_id'],
            'transaction_date': bill['bill_date'],
            'transaction_type': 'bill',
            'reference_id': bill_id,
            'amount': bill['total_amount'],
            'description': f"فاتورة مورد رقم {bill['bill_number']}"
        }
        
        # إضافة حركة رصيد المورد
        self._add_vendor_transaction(vendor_transaction)
    
    def _add_vendor_transaction(self, transaction_data):
        """إضافة حركة رصيد مورد"""
        # إدراج حركة رصيد المورد
        transaction_query = """
        INSERT INTO VendorTransactions (
            vendor_id, transaction_date, transaction_type, reference_id,
            amount, description
        ) VALUES (?, ?, ?, ?, ?, ?)
        """
        
        transaction_params = (
            transaction_data['vendor_id'],
            transaction_data['transaction_date'],
            transaction_data['transaction_type'],
            transaction_data['reference_id'],
            transaction_data['amount'],
            transaction_data['description']
        )
        
        transaction_id = self.db.execute_query(transaction_query, transaction_params)
        
        # تحديث رصيد المورد
        self._update_vendor_balance(transaction_data['vendor_id'])
        
        return transaction_id
    
    def _update_vendor_balance(self, vendor_id):
        """تحديث رصيد المورد"""
        # حساب إجمالي الحركات
        balance_query = """
        SELECT SUM(CASE
                    WHEN transaction_type IN ('bill', 'debit_note') THEN amount
                    WHEN transaction_type IN ('payment', 'credit_note') THEN -amount
                    ELSE 0
                END) as balance
        FROM VendorTransactions
        WHERE vendor_id = ?
        """
        
        balance_result = self.db.execute_query(balance_query, (vendor_id,), fetch_one=True)
        
        balance = balance_result['balance'] if balance_result and balance_result['balance'] else 0
        
        # تحديث رصيد المورد
        update_query = """
        UPDATE Vendors SET
            current_balance = ?
        WHERE id = ?
        """
        
        self.db.execute_query(update_query, (balance, vendor_id))
        
        return balance
    
    def cancel_vendor_bill(self, bill_id, cancelled_by_user_id):
        """إلغاء فاتورة مورد"""
        # التحقق من وجود الفاتورة
        check_query = """
        SELECT vb.id, vb.status, vb.journal_entry_id
        FROM VendorBills vb
        WHERE vb.id = ?
        """
        
        bill_check = self.db.execute_query(check_query, (bill_id,), fetch_one=True)
        
        if not bill_check:
            raise ValueError(f"فاتورة المورد رقم {bill_id} غير موجودة")
        
        if bill_check['status'] not in ['draft', 'approved']:
            raise ValueError(f"لا يمكن إلغاء فاتورة المورد في الحالة {bill_check['status']}")
        
        # إذا كانت الفاتورة معتمدة، يجب عكس القيد المحاسبي وحركة رصيد المورد
        if bill_check['status'] == 'approved':
            # عكس القيد المحاسبي
            if bill_check['journal_entry_id']:
                self.accounting_manager.reverse_journal_entry(
                    bill_check['journal_entry_id'],
                    f"عكس قيد فاتورة مورد ملغاة رقم {bill_id}"
                )
            
            # عكس حركة رصيد المورد
            self._reverse_vendor_transaction_for_bill(bill_id)
        
        # تحديث حالة الفاتورة
        update_query = """
        UPDATE VendorBills SET
            status = 'cancelled',
            cancelled_by_user_id = ?,
            cancellation_date = ?
        WHERE id = ?
        """
        
        current_date = datetime.datetime.now().strftime("%Y-%m-%d")
        
        self.db.execute_query(update_query, (cancelled_by_user_id, current_date, bill_id))
        
        return {'id': bill_id, 'status': 'cancelled'}
    
    def _reverse_vendor_transaction_for_bill(self, bill_id):
        """عكس حركة رصيد المورد لفاتورة المورد"""
        # الحصول على تفاصيل الفاتورة
        bill_query = """
        SELECT vb.id, vb.bill_number, vb.vendor_id, vb.total_amount
        FROM VendorBills vb
        WHERE vb.id = ?
        """
        
        bill = self.db.execute_query(bill_query, (bill_id,), fetch_one=True)
        
        if not bill:
            raise ValueError(f"فاتورة المورد رقم {bill_id} غير موجودة")
        
        # الحصول على حركة رصيد المورد الأصلية
        transaction_query = """
        SELECT id, amount
        FROM VendorTransactions
        WHERE reference_id = ? AND transaction_type = 'bill'
        """
        
        transaction = self.db.execute_query(transaction_query, (bill_id,), fetch_one=True)
        
        if not transaction:
            return
        
        # إنشاء حركة رصيد المورد العكسية
        vendor_transaction = {
            'vendor_id': bill['vendor_id'],
            'transaction_date': datetime.datetime.now().strftime("%Y-%m-%d"),
            'transaction_type': 'bill_reversal',
            'reference_id': bill_id,
            'amount': transaction['amount'],
            'description': f"عكس فاتورة مورد ملغاة رقم {bill['bill_number']}",
            'reversed_transaction_id': transaction['id']
        }
        
        # إضافة حركة رصيد المورد العكسية
        transaction_query = """
        INSERT INTO VendorTransactions (
            vendor_id, transaction_date, transaction_type, reference_id,
            amount, description, reversed_transaction_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        
        transaction_params = (
            vendor_transaction['vendor_id'],
            vendor_transaction['transaction_date'],
            vendor_transaction['transaction_type'],
            vendor_transaction['reference_id'],
            vendor_transaction['amount'],
            vendor_transaction['description'],
            vendor_transaction['reversed_transaction_id']
        )
        
        transaction_id = self.db.execute_query(transaction_query, transaction_params)
        
        # تحديث حالة الحركة الأصلية
        update_original_transaction_query = """
        UPDATE VendorTransactions
        SET is_reversed = 1, reversed_transaction_id = ?
        WHERE id = ?
        """
        
        self.db.execute_query(
            update_original_transaction_query, 
            (transaction_id, transaction['id'])
        )
        
        # تحديث رصيد المورد
        self._update_vendor_balance(vendor_transaction['vendor_id'])
        
        return transaction_id
    
    def get_all_vendor_bills(self):
        """الحصول على جميع فواتير الموردين"""
        query = """
        SELECT vb.id, vb.bill_number, vb.vendor_bill_number, vb.bill_date,
               vb.total_amount, vb.status, v.name as vendor_name,
               u1.username as created_by_user_name
        FROM VendorBills vb
        LEFT JOIN Vendors v ON vb.vendor_id = v.id
        LEFT JOIN Users u1 ON vb.created_by_user_id = u1.id
        ORDER BY vb.bill_date DESC
        """
        
        return self.db.execute_query(query, fetch_all=True)
    
    def get_vendor_bill_details(self, bill_id):
        """الحصول على تفاصيل فاتورة مورد محددة"""
        # استعلام رأس الفاتورة
        header_query = """
        SELECT vb.*, v.name as vendor_name, c.code as currency_code,
               pt.name as payment_term_name, po.po_number, grn.grn_number,
               u1.username as created_by_username, u2.username as approved_by_username
        FROM VendorBills vb
        LEFT JOIN Vendors v ON vb.vendor_id = v.id
        LEFT JOIN Currencies c ON vb.currency_id = c.id
        LEFT JOIN PaymentTerms pt ON vb.payment_term_id = pt.id
        LEFT JOIN PurchaseOrders po ON vb.purchase_order_id = po.id
        LEFT JOIN GoodsReceiptNotes grn ON vb.goods_receipt_note_id = grn.id
        LEFT JOIN Users u1 ON vb.created_by_user_id = u1.id
        LEFT JOIN Users u2 ON vb.approved_by_user_id = u2.id
        WHERE vb.id = ?
        """
        
        header = self.db.execute_query(header_query, (bill_id,), fetch_one=True)
        
        if not header:
            return None
        
        # استعلام بنود الفاتورة
        items_query = """
        SELECT vbi.*, i.name as item_name
        FROM VendorBillItems vbi
        LEFT JOIN Items i ON vbi.item_id = i.id
        WHERE vbi.vendor_bill_id = ?
        """
        
        items = self.db.execute_query(items_query, (bill_id,), fetch_all=True)
        
        return {'header': header, 'items': items}
