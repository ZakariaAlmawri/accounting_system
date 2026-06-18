"""
تحديث مدير المشتريات لإضافة وظائف مرتجعات المشتريات والربط المحاسبي
"""

import sqlite3
import datetime
import os
from core.db_manager import DBManager
#from core.accounting_manager import AccountingManager

class PurchaseManager:
    def __init__(self):
        self.db = DBManager()
     #   self.accounting_manager = AccountingManager()
    
    # الدوال الموجودة مسبقاً (تم الاحتفاظ بها)
    
    # دوال جديدة لمرتجعات المشتريات
    
    def generate_purchase_return_number(self):
        """توليد رقم مرتجع مشتريات جديد"""
        # الحصول على آخر رقم تسلسلي
        query = """
        SELECT MAX(CAST(SUBSTR(return_number, 4) AS INTEGER)) as last_number
        FROM PurchaseReturns
        WHERE return_number LIKE 'PR-%'
        """
        result = self.db.execute_query(query, fetch_one=True)
        
        last_number = result['last_number'] if result and result['last_number'] else 0
        new_number = last_number + 1
        
        # تنسيق الرقم الجديد
        return f"PR-{new_number:06d}"
    
    def get_approved_goods_receipts(self):
        """الحصول على مستندات استلام البضاعة المعتمدة"""
        query = """
        SELECT grn.id, grn.grn_number, grn.receipt_date, grn.vendor_id,
               v.name as vendor_name, grn.purchase_order_id, po.po_number,
               grn.warehouse_id, w.name as warehouse_name
        FROM GoodsReceiptNotes grn
        LEFT JOIN Vendors v ON grn.vendor_id = v.id
        LEFT JOIN PurchaseOrders po ON grn.purchase_order_id = po.id
        LEFT JOIN Warehouses w ON grn.warehouse_id = w.id
        WHERE grn.status = 'approved'
        ORDER BY grn.receipt_date DESC
        """
        return self.db.execute_query(query, fetch_all=True)
    
    def get_approved_vendor_bills(self):
        """الحصول على فواتير الموردين المعتمدة"""
        query = """
        SELECT vb.id, vb.bill_number, vb.bill_date,
               vb.vendor_id, v.name as vendor_name, vb.total_amount
        FROM VendorBills vb
        LEFT JOIN Vendors v ON vb.vendor_id = v.id
        WHERE vb.status = 'approved'
        ORDER BY vb.bill_date DESC
        """
        return self.db.execute_query(query, fetch_all=True)
    
    def add_purchase_return(self, return_data):
        """إضافة مرتجع مشتريات جديد"""
        # استخراج بيانات رأس المرتجع
        header = return_data['header']
        items = return_data['items']
        
        # توليد رقم المرتجع
        return_number = self.generate_purchase_return_number()
        
        # إدراج رأس المرتجع
        header_query = """
        INSERT INTO PurchaseReturns (
            return_number, vendor_ref_number, vendor_id, return_date,
            goods_receipt_note_id, vendor_bill_id, warehouse_id, currency_id,
            subtotal_amount, discount_amount, tax_amount, total_amount,
            return_type, status, notes, created_by_user_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        header_params = (
            return_number,
            header.get('vendor_ref_number', ''),
            header['vendor_id'],
            header['return_date'],
            header.get('goods_receipt_note_id'),
            header.get('vendor_bill_id'),
            header['warehouse_id'],
            header['currency_id'],
            header['subtotal_amount'],
            header['discount_amount'],
            header['tax_amount'],
            header['total_amount'],
            header['return_type'],
            'draft',  # الحالة الافتراضية هي مسودة
            header.get('notes', ''),
            return_data['created_by_user_id']
        )
        
        return_id = self.db.execute_query(header_query, header_params)
        
        # إدراج بنود المرتجع
        items_query = """
        INSERT INTO PurchaseReturnItems (
            purchase_return_id, item_id, description, quantity,
            unit_of_measure, unit_price, discount_percentage,
            discount_amount, tax_rate, total_line_amount
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        for item in items:
            item_params = (
                return_id,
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
        
        # إرجاع معرف المرتجع ورقمه
        return {'id': return_id, 'return_number': return_number}
    
    def update_purchase_return(self, return_data):
        """تحديث مرتجع مشتريات موجود"""
        # استخراج بيانات رأس المرتجع
        header = return_data['header']
        items = return_data['items']
        return_id = header['id']
        
        # التحقق من وجود المرتجع
        check_query = "SELECT id, status FROM PurchaseReturns WHERE id = ?"
        return_check = self.db.execute_query(check_query, (return_id,), fetch_one=True)
        
        if not return_check:
            raise ValueError(f"مرتجع المشتريات رقم {return_id} غير موجود")
        
        if return_check['status'] not in ['draft']:
            raise ValueError(f"لا يمكن تعديل مرتجع المشتريات في الحالة {return_check['status']}")
        
        # تحديث رأس المرتجع
        header_query = """
        UPDATE PurchaseReturns SET
            vendor_ref_number = ?, vendor_id = ?, return_date = ?,
            goods_receipt_note_id = ?, vendor_bill_id = ?, warehouse_id = ?, currency_id = ?,
            subtotal_amount = ?, discount_amount = ?, tax_amount = ?, total_amount = ?,
            return_type = ?, notes = ?
        WHERE id = ?
        """
        
        header_params = (
            header.get('vendor_ref_number', ''),
            header['vendor_id'],
            header['return_date'],
            header.get('goods_receipt_note_id'),
            header.get('vendor_bill_id'),
            header['warehouse_id'],
            header['currency_id'],
            header['subtotal_amount'],
            header['discount_amount'],
            header['tax_amount'],
            header['total_amount'],
            header['return_type'],
            header.get('notes', ''),
            return_id
        )
        
        self.db.execute_query(header_query, header_params)
        
        # حذف بنود المرتجع الحالية
        delete_items_query = "DELETE FROM PurchaseReturnItems WHERE purchase_return_id = ?"
        self.db.execute_query(delete_items_query, (return_id,))
        
        # إدراج بنود المرتجع الجديدة
        items_query = """
        INSERT INTO PurchaseReturnItems (
            purchase_return_id, item_id, description, quantity,
            unit_of_measure, unit_price, discount_percentage,
            discount_amount, tax_rate, total_line_amount
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        for item in items:
            item_params = (
                return_id,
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
        
        # الحصول على رقم المرتجع
        return_number_query = "SELECT return_number FROM PurchaseReturns WHERE id = ?"
        return_number_result = self.db.execute_query(return_number_query, (return_id,), fetch_one=True)
        
        # إرجاع معرف المرتجع ورقمه
        return {'id': return_id, 'return_number': return_number_result['return_number']}
    
    def approve_purchase_return(self, return_id, approved_by_user_id):
        """اعتماد مرتجع مشتريات"""
        # التحقق من وجود المرتجع
        check_query = """
        SELECT pr.id, pr.status, pr.vendor_id, pr.total_amount, pr.return_number,
               pr.goods_receipt_note_id, pr.vendor_bill_id, pr.return_date, pr.warehouse_id,
               v.name as vendor_name, v.account_id as vendor_account_id
        FROM PurchaseReturns pr
        LEFT JOIN Vendors v ON pr.vendor_id = v.id
        WHERE pr.id = ?
        """
        return_check = self.db.execute_query(check_query, (return_id,), fetch_one=True)
        
        if not return_check:
            raise ValueError(f"مرتجع المشتريات رقم {return_id} غير موجود")
        
        if return_check['status'] != 'draft':
            raise ValueError(f"لا يمكن اعتماد مرتجع المشتريات في الحالة {return_check['status']}")
        
        # التحقق من وجود حساب للمورد
        if not return_check['vendor_account_id']:
            raise ValueError(f"المورد {return_check['vendor_name']} ليس له حساب محاسبي مرتبط")
        
        # تحديث حالة المرتجع
        update_query = """
        UPDATE PurchaseReturns SET
            status = 'approved',
            approved_by_user_id = ?,
            approval_date = ?
        WHERE id = ?
        """
        
        current_date = datetime.datetime.now().strftime("%Y-%m-%d")
        
        self.db.execute_query(update_query, (approved_by_user_id, current_date, return_id))
        
        # إنشاء إشعار خصم للمورد
        credit_note_id = self._create_vendor_credit_note(return_id)
        
        # إنشاء القيد المحاسبي
        journal_entry_id = self._create_accounting_entry_for_purchase_return(return_id)
        
        # تحديث رصيد المورد
        self._update_vendor_balance_for_return(return_id)
        
        # توليد حركات المخزون
        self._generate_inventory_transactions_for_return(return_id)
        
        # تحديث معرف القيد المحاسبي وإشعار الخصم في المرتجع
        update_refs_query = """
        UPDATE PurchaseReturns SET
            journal_entry_id = ?,
            credit_note_id = ?
        WHERE id = ?
        """
        
        self.db.execute_query(update_refs_query, (journal_entry_id, credit_note_id, return_id))
        
        return {
            'id': return_id, 
            'status': 'approved', 
            'journal_entry_id': journal_entry_id,
            'credit_note_id': credit_note_id
        }
    
    def _create_vendor_credit_note(self, return_id):
        """إنشاء إشعار خصم للمورد من مرتجع المشتريات"""
        # الحصول على تفاصيل المرتجع
        return_query = """
        SELECT pr.id, pr.return_number, pr.vendor_id, pr.total_amount, pr.return_date,
               pr.subtotal_amount, pr.tax_amount, pr.discount_amount, pr.notes,
               v.name as vendor_name
        FROM PurchaseReturns pr
        LEFT JOIN Vendors v ON pr.vendor_id = v.id
        WHERE pr.id = ?
        """
        
        return_data = self.db.execute_query(return_query, (return_id,), fetch_one=True)
        
        if not return_data:
            raise ValueError(f"مرتجع المشتريات رقم {return_id} غير موجود")
        
        # توليد رقم إشعار الخصم
        credit_note_number = self._generate_credit_note_number()
        
        # إنشاء إشعار الخصم
        credit_note_query = """
        INSERT INTO VendorCreditNotes (
            credit_note_number, vendor_id, credit_date, purchase_return_id,
            amount, description, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        
        description = f"إشعار خصم لمرتجع المشتريات رقم {return_data['return_number']}"
        if return_data['notes']:
            description += f" - {return_data['notes']}"
        
        credit_note_params = (
            credit_note_number,
            return_data['vendor_id'],
            return_data['return_date'],
            return_id,
            return_data['total_amount'],
            description,
            'approved'  # إشعار الخصم معتمد تلقائياً عند إنشائه من مرتجع معتمد
        )
        
        credit_note_id = self.db.execute_query(credit_note_query, credit_note_params)
        
        return credit_note_id
    
    def _generate_credit_note_number(self):
        """توليد رقم إشعار خصم جديد"""
        # الحصول على آخر رقم تسلسلي
        query = """
        SELECT MAX(CAST(SUBSTR(credit_note_number, 4) AS INTEGER)) as last_number
        FROM VendorCreditNotes
        WHERE credit_note_number LIKE 'CN-%'
        """
        result = self.db.execute_query(query, fetch_one=True)
        
        last_number = result['last_number'] if result and result['last_number'] else 0
        new_number = last_number + 1
        
        # تنسيق الرقم الجديد
        return f"CN-{new_number:06d}"
    
    def _create_accounting_entry_for_purchase_return(self, return_id):
        """إنشاء القيد المحاسبي لمرتجع المشتريات"""
        # الحصول على تفاصيل المرتجع
        return_query = """
        SELECT pr.id, pr.return_number, pr.vendor_id, pr.total_amount, pr.return_date,
               pr.subtotal_amount, pr.tax_amount, pr.discount_amount,
               v.name as vendor_name, v.account_id as vendor_account_id
        FROM PurchaseReturns pr
        LEFT JOIN Vendors v ON pr.vendor_id = v.id
        WHERE pr.id = ?
        """
        
        return_data = self.db.execute_query(return_query, (return_id,), fetch_one=True)
        
        if not return_data:
            raise ValueError(f"مرتجع المشتريات رقم {return_id} غير موجود")
        
        # الحصول على بنود المرتجع
        items_query = """
        SELECT pri.item_id, pri.total_line_amount, i.name as item_name,
               i.inventory_account_id, i.expense_account_id
        FROM PurchaseReturnItems pri
        LEFT JOIN Items i ON pri.item_id = i.id
        WHERE pri.purchase_return_id = ?
        """
        
        items = self.db.execute_query(items_query, (return_id,), fetch_all=True)
        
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
            'journal_date': return_data['return_date'],
            'reference_type': 'purchase_return',
            'reference_id': return_id,
            'description': f"مرتجع مشتريات رقم {return_data['return_number']} - {return_data['vendor_name']}",
            'is_posted': True,
            'lines': []
        }
        
        # إضافة سطر مدين لحساب المورد (الذمم الدائنة)
        vendor_account_id = return_data['vendor_account_id']
        if not vendor_account_id:
            vendor_account_id = system_accounts_dict.get('accounts_payable')
        
        journal_entry['lines'].append({
            'account_id': vendor_account_id,
            'debit': return_data['total_amount'],
            'credit': 0,
            'description': f"مرتجع مشتريات رقم {return_data['return_number']} - {return_data['vendor_name']}"
        })
        
        # إضافة سطور دائنة لحسابات المخزون أو المصروفات
        for item in items:
            # تحديد الحساب الدائن (مخزون أو مصروف)
            if item['inventory_account_id']:
                credit_account_id = item['inventory_account_id']
            elif item['expense_account_id']:
                credit_account_id = item['expense_account_id']
            else:
                credit_account_id = system_accounts_dict.get('inventory')
            
            journal_entry['lines'].append({
                'account_id': credit_account_id,
                'debit': 0,
                'credit': item['total_line_amount'],
                'description': f"مرتجع مشتريات - {item['item_name']}"
            })
        
        # إضافة سطر دائن للضريبة إذا وجدت
        if return_data['tax_amount'] > 0:
            tax_account_id = system_accounts_dict.get('purchase_tax')
            if tax_account_id:
                journal_entry['lines'].append({
                    'account_id': tax_account_id,
                    'debit': 0,
                    'credit': return_data['tax_amount'],
                    'description': f"ضريبة مرتجع مشتريات رقم {return_data['return_number']}"
                })
        
        # إضافة سطر مدين للخصم إذا وجد
        if return_data['discount_amount'] > 0:
            discount_account_id = system_accounts_dict.get('purchase_discount')
            if discount_account_id:
                journal_entry['lines'].append({
                    'account_id': discount_account_id,
                    'debit': return_data['discount_amount'],
                    'credit': 0,
                    'description': f"خصم مرتجع مشتريات رقم {return_data['return_number']}"
                })
        
        # إنشاء القيد المحاسبي
        journal_entry_id = self.accounting_manager.create_journal_entry(journal_entry)
        
        return journal_entry_id
    
    def _update_vendor_balance_for_return(self, return_id):
        """تحديث رصيد المورد لمرتجع المشتريات"""
        # الحصول على تفاصيل المرتجع
        return_query = """
        SELECT pr.id, pr.return_number, pr.vendor_id, pr.total_amount, pr.return_date,
               v.name as vendor_name
        FROM PurchaseReturns pr
        LEFT JOIN Vendors v ON pr.vendor_id = v.id
        WHERE pr.id = ?
        """
        
        return_data = self.db.execute_query(return_query, (return_id,), fetch_one=True)
        
        if not return_data:
            raise ValueError(f"مرتجع المشتريات رقم {return_id} غير موجود")
        
        # إنشاء حركة رصيد المورد
        vendor_transaction = {
            'vendor_id': return_data['vendor_id'],
            'transaction_date': return_data['return_date'],
            'transaction_type': 'credit_note',
            'reference_id': return_id,
            'amount': return_data['total_amount'],
            'description': f"إشعار خصم لمرتجع مشتريات رقم {return_data['return_number']}"
        }
        
        # إضافة حركة رصيد المورد
        self._add_vendor_transaction(vendor_transaction)
    
    def _generate_inventory_transactions_for_return(self, return_id):
        """توليد حركات المخزون لمرتجع المشتريات"""
        # الحصول على تفاصيل المرتجع
        return_query = """
        SELECT pr.id, pr.return_number, pr.return_date, pr.warehouse_id,
               pr.vendor_id
        FROM PurchaseReturns pr
        WHERE pr.id = ?
        """
        
        return_data = self.db.execute_query(return_query, (return_id,), fetch_one=True)
        
        if not return_data:
            raise ValueError(f"مرتجع المشتريات رقم {return_id} غير موجود")
        
        # الحصول على بنود المرتجع
        return_items_query = """
        SELECT pri.id, pri.item_id, pri.quantity, pri.unit_price,
               i.name as item_name
        FROM PurchaseReturnItems pri
        LEFT JOIN Items i ON pri.item_id = i.id
        WHERE pri.purchase_return_id = ?
        """
        
        return_items = self.db.execute_query(return_items_query, (return_id,), fetch_all=True)
        
        # إنشاء حركة مخزون لكل بند
        for item in return_items:
            # إنشاء حركة مخزون (صادر)
            transaction_query = """
            INSERT INTO InventoryTransactions (
                transaction_date, transaction_type, reference_type, reference_id,
                item_id, warehouse_id, quantity, unit_cost, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            
            transaction_params = (
                return_data['return_date'],
                'out',  # نوع الحركة: صادر
                'purchase_return',  # نوع المرجع: مرتجع مشتريات
                return_id,  # معرف المرجع
                item['item_id'],  # معرف الصنف
                return_data['warehouse_id'],  # معرف المخزن
                item['quantity'],  # الكمية
                item['unit_price'],  # تكلفة الوحدة
                f"مرتجع مشتريات رقم {return_data['return_number']}"  # ملاحظات
            )
            
            transaction_id = self.db.execute_query(transaction_query, transaction_params)
            
            # تحديث معرف حركة المخزون في بند المرتجع
            update_return_item_query = """
            UPDATE PurchaseReturnItems
            SET inventory_transaction_id = ?
            WHERE id = ?
            """
            
            self.db.execute_query(update_return_item_query, (transaction_id, item['id']))
            
            # تحديث رصيد المخزون
            self._update_inventory_balance(
                item['item_id'],
                return_data['warehouse_id'],
                item['quantity'],
                item['unit_price'],
                'out'
            )
    
    def cancel_purchase_return(self, return_id, cancelled_by_user_id):
        """إلغاء مرتجع مشتريات"""
        # التحقق من وجود المرتجع
        check_query = """
        SELECT pr.id, pr.status, pr.journal_entry_id, pr.credit_note_id
        FROM PurchaseReturns pr
        WHERE pr.id = ?
        """
        
        return_check = self.db.execute_query(check_query, (return_id,), fetch_one=True)
        
        if not return_check:
            raise ValueError(f"مرتجع المشتريات رقم {return_id} غير موجود")
        
        if return_check['status'] not in ['draft', 'approved']:
            raise ValueError(f"لا يمكن إلغاء مرتجع المشتريات في الحالة {return_check['status']}")
        
        # إذا كان المرتجع معتمداً، يجب عكس القيد المحاسبي وحركة رصيد المورد وحركات المخزون
        if return_check['status'] == 'approved':
            # عكس القيد المحاسبي
            if return_check['journal_entry_id']:
                self.accounting_manager.reverse_journal_entry(
                    return_check['journal_entry_id'],
                    f"عكس قيد مرتجع مشتريات ملغي رقم {return_id}"
                )
            
            # عكس حركة رصيد المورد
            self._reverse_vendor_transaction_for_return(return_id)
            
            # عكس حركات المخزون
            self._reverse_inventory_transactions_for_return(return_id)
            
            # إلغاء إشعار الخصم
            if return_check['credit_note_id']:
                self._cancel_credit_note(return_check['credit_note_id'])
        
        # تحديث حالة المرتجع
        update_query = """
        UPDATE PurchaseReturns SET
            status = 'cancelled',
            cancelled_by_user_id = ?,
            cancellation_date = ?
        WHERE id = ?
        """
        
        current_date = datetime.datetime.now().strftime("%Y-%m-%d")
        
        self.db.execute_query(update_query, (cancelled_by_user_id, current_date, return_id))
        
        return {'id': return_id, 'status': 'cancelled'}
    
    def _cancel_credit_note(self, credit_note_id):
        """إلغاء إشعار خصم"""
        # تحديث حالة إشعار الخصم
        update_query = """
        UPDATE VendorCreditNotes SET
            status = 'cancelled',
            cancellation_date = ?
        WHERE id = ?
        """
        
        current_date = datetime.datetime.now().strftime("%Y-%m-%d")
        
        self.db.execute_query(update_query, (current_date, credit_note_id))
        
        return {'id': credit_note_id, 'status': 'cancelled'}
    
    def _reverse_vendor_transaction_for_return(self, return_id):
        """عكس حركة رصيد المورد لمرتجع المشتريات"""
        # الحصول على تفاصيل المرتجع
        return_query = """
        SELECT pr.id, pr.return_number, pr.vendor_id, pr.total_amount
        FROM PurchaseReturns pr
        WHERE pr.id = ?
        """
        
        return_data = self.db.execute_query(return_query, (return_id,), fetch_one=True)
        
        if not return_data:
            raise ValueError(f"مرتجع المشتريات رقم {return_id} غير موجود")
        
        # الحصول على حركة رصيد المورد الأصلية
        transaction_query = """
        SELECT id, amount
        FROM VendorTransactions
        WHERE reference_id = ? AND transaction_type = 'credit_note'
        """
        
        transaction = self.db.execute_query(transaction_query, (return_id,), fetch_one=True)
        
        if not transaction:
            return
        
        # إنشاء حركة رصيد المورد العكسية
        vendor_transaction = {
            'vendor_id': return_data['vendor_id'],
            'transaction_date': datetime.datetime.now().strftime("%Y-%m-%d"),
            'transaction_type': 'credit_note_reversal',
            'reference_id': return_id,
            'amount': transaction['amount'],
            'description': f"عكس إشعار خصم لمرتجع مشتريات ملغي رقم {return_data['return_number']}",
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
    
    
    
    def _reverse_inventory_transactions_for_return(self, return_id):
        """عكس حركات المخزون لمرتجع المشتريات"""
        # الحصول على تفاصيل المرتجع
        return_query = """
        SELECT pr.id, pr.return_number, pr.warehouse_id
        FROM PurchaseReturns pr
        WHERE pr.id = ?
        """
        
        return_data = self.db.execute_query(return_query, (return_id,), fetch_one=True)
        
        if not return_data:
            raise ValueError(f"مرتجع المشتريات رقم {return_id} غير موجود")
        
        # الحصول على بنود المرتجع مع حركات المخزون
        return_items_query = """
        SELECT pri.id, pri.item_id, pri.quantity, pri.unit_price,
               pri.inventory_transaction_id, i.name as item_name
        FROM PurchaseReturnItems pri
        LEFT JOIN Items i ON pri.item_id = i.id
        WHERE pri.purchase_return_id = ? AND pri.inventory_transaction_id IS NOT NULL
        """
        
        return_items = self.db.execute_query(return_items_query, (return_id,), fetch_all=True)
        
        # إنشاء حركة مخزون عكسية لكل بند
        for item in return_items:
            # إنشاء حركة مخزون (وارد)
            transaction_query = """
            INSERT INTO InventoryTransactions (
                transaction_date, transaction_type, reference_type, reference_id,
                item_id, warehouse_id, quantity, unit_cost, notes, reversed_transaction_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            
            current_date = datetime.datetime.now().strftime("%Y-%m-%d")
            
            transaction_params = (
                current_date,
                'in',  # نوع الحركة: وارد
                'purchase_return_reversal',  # نوع المرجع: عكس مرتجع مشتريات
                return_id,  # معرف المرجع
                item['item_id'],  # معرف الصنف
                return_data['warehouse_id'],  # معرف المخزن
                item['quantity'],  # الكمية
                item['unit_price'],  # تكلفة الوحدة
                f"عكس مرتجع مشتريات ملغي رقم {return_data['return_number']}",  # ملاحظات
                item['inventory_transaction_id']  # معرف الحركة المعكوسة
            )
            
            transaction_id = self.db.execute_query(transaction_query, transaction_params)
            
            # تحديث حالة الحركة الأصلية
            update_original_transaction_query = """
            UPDATE InventoryTransactions
            SET is_reversed = 1, reversed_transaction_id = ?
            WHERE id = ?
            """
            
            self.db.execute_query(
                update_original_transaction_query, 
                (transaction_id, item['inventory_transaction_id'])
            )
            
            # تحديث رصيد المخزون
            self._update_inventory_balance(
                item['item_id'],
                return_data['warehouse_id'],
                item['quantity'],
                item['unit_price'],
                'in'
            )
    
    def get_all_purchase_returns(self):
        """الحصول على جميع مرتجعات المشتريات"""
        query = """
        SELECT pr.id, pr.return_number, pr.vendor_ref_number, pr.return_date,
               pr.total_amount, pr.status, v.name as vendor_name,
               u1.username as created_by_user_name
        FROM PurchaseReturns pr
        LEFT JOIN Vendors v ON pr.vendor_id = v.id
        LEFT JOIN Users u1 ON pr.created_by_user_id = u1.id
        ORDER BY pr.return_date DESC
        """
        
        return self.db.execute_query(query, fetch_all=True)
    
    def get_purchase_return_details(self, return_id):
        """الحصول على تفاصيل مرتجع مشتريات محدد"""
        # استعلام رأس المرتجع
        header_query = """
        SELECT pr.*, v.name as vendor_name, c.code as currency_code,
               w.name as warehouse_name, grn.grn_number, vb.bill_number,
               u1.username as created_by_username, u2.username as approved_by_username
        FROM PurchaseReturns pr
        LEFT JOIN Vendors v ON pr.vendor_id = v.id
        LEFT JOIN Currencies c ON pr.currency_id = c.id
        LEFT JOIN Warehouses w ON pr.warehouse_id = w.id
        LEFT JOIN GoodsReceiptNotes grn ON pr.goods_receipt_note_id = grn.id
        LEFT JOIN VendorBills vb ON pr.vendor_bill_id = vb.id
        LEFT JOIN Users u1 ON pr.created_by_user_id = u1.id
        LEFT JOIN Users u2 ON pr.approved_by_user_id = u2.id
        WHERE pr.id = ?
        """
        
        header = self.db.execute_query(header_query, (return_id,), fetch_one=True)
        
        if not header:
            return None
        
        # استعلام بنود المرتجع
        items_query = """
        SELECT pri.*, i.name as item_name
        FROM PurchaseReturnItems pri
        LEFT JOIN Items i ON pri.item_id = i.id
        WHERE pri.purchase_return_id = ?
        """
        
        items = self.db.execute_query(items_query, (return_id,), fetch_all=True)
        
        return {
            'header': dict(header) if header else None,
            'items': [dict(item) for item in items] if items else []
        }
