"""
وحدة تكامل المشتريات - تربط بين مختلف مكونات وحدة المشتريات وتضمن تكاملها
"""

from PyQt6.QtWidgets import QMessageBox
from core.db_manager import DBManager
from modules.purchases.purchase_manager import PurchaseManager
from modules.financial_vouchers.financial_voucher_manager import FinancialVoucherManager
from modules.sales.sales_manager import SalesManager

class PurchaseIntegrationManager:
    """مدير تكامل المشتريات - يضمن التكامل بين مختلف مكونات وحدة المشتريات"""
    
    def __init__(self):
        """تهيئة مدير تكامل المشتريات"""
        self.db_manager = DBManager()
        self.purchase_manager = PurchaseManager()
        self.inventory_manager = SalesManager()
        self.accounting_manager = FinancialVoucherManager()
    def validate_purchase_order(self, po_id):
        """التحقق من صحة أمر الشراء"""
        # التحقق من وجود أمر الشراء
        po = self.purchase_manager.get_purchase_order_by_id(po_id)
        if not po:
            return False, "أمر الشراء غير موجود"
        
        # التحقق من حالة أمر الشراء
        if po['status'].lower() != 'draft':
            return False, f"لا يمكن التحقق من أمر الشراء في الحالة {po['status']}"
        
        # التحقق من وجود بنود في أمر الشراء
        po_items = self.purchase_manager.get_purchase_order_items(po_id)
        if not po_items:
            return False, "لا توجد بنود في أمر الشراء"
        
        
        # التحقق من صحة بيانات البنود
        for item in po_items:
            # التحقق من وجود الصنف
            if not self.inventory_manager.get_item_by_id(item['item_id']):
                return False, f"الصنف غير موجود: {item['item_id']}"
            
            # التحقق من صحة الكمية والسعر
            if item['quantity'] <= 0:
                return False, f"الكمية يجب أن تكون أكبر من صفر: {item['item_name']}"
            
            if item['price'] < 0:
                return False, f"السعر يجب أن يكون أكبر من أو يساوي صفر: {item['item_name']}"
        
        # التحقق من وجود المورد
        vendor = self.purchase_manager.get_vendor_by_id(po['vendor_id'])
        if not vendor:
            return False, "المورد غير موجود"
        
        # التحقق من وجود المخزن
        warehouse = self.inventory_manager.get_warehouse_by_id(po['warehouse_id'])
        if not warehouse:
            return False, "المخزن غير موجود"
        
        return True, "أمر الشراء صحيح"
    
    def validate_goods_receipt(self, grn_id):
        """التحقق من صحة مستند استلام البضاعة"""
        # التحقق من وجود مستند الاستلام
        grn = self.purchase_manager.get_goods_receipt_by_id(grn_id)
        if not grn:
            return False, "مستند الاستلام غير موجود"
        
        # التحقق من حالة مستند الاستلام
        if grn['status'] != 'draft':
            return False, f"لا يمكن التحقق من مستند الاستلام في الحالة {grn['status']}"
        
        # التحقق من وجود بنود في مستند الاستلام
        grn_items = self.purchase_manager.get_goods_receipt_items(grn_id)
        if not grn_items:
            return False, "لا توجد بنود في مستند الاستلام"
        
        # التحقق من صحة بيانات البنود
        for item in grn_items:
            # التحقق من وجود الصنف
            if not self.inventory_manager.get_item_by_id(item['item_id']):
                return False, f"الصنف غير موجود: {item['item_id']}"
            
            # التحقق من صحة الكمية
            if item['received_quantity'] <= 0:
                return False, f"الكمية المستلمة يجب أن تكون أكبر من صفر: {item['item_name']}"
        
        # التحقق من وجود المورد
        vendor = self.purchase_manager.get_vendor_by_id(grn['vendor_id'])
        if not vendor:
            return False, "المورد غير موجود"
        
        # التحقق من وجود المخزن
        warehouse = self.inventory_manager.get_warehouse_by_id(grn['warehouse_id'])
        if not warehouse:
            return False, "المخزن غير موجود"
        
        # التحقق من وجود أمر الشراء المرتبط (إذا كان مرتبطاً)
        if grn['po_id']:
            po = self.purchase_manager.get_purchase_order_by_id(grn['po_id'])
            if not po:
                return False, "أمر الشراء المرتبط غير موجود"
            
            # التحقق من حالة أمر الشراء
            if po['status'] != 'approved':
                return False, "أمر الشراء المرتبط غير معتمد"
        
        return True, "مستند الاستلام صحيح"
    
    def validate_vendor_bill(self, bill_id):
        """التحقق من صحة فاتورة المورد"""
        # التحقق من وجود الفاتورة
        bill = self.purchase_manager.get_vendor_bill_by_id(bill_id)
        if not bill:
            return False, "فاتورة المورد غير موجودة"
        
        # التحقق من حالة الفاتورة
        if bill['status'] != 'draft':
            return False, f"لا يمكن التحقق من فاتورة المورد في الحالة {bill['status']}"
        
        # التحقق من وجود بنود في الفاتورة
        bill_items = self.purchase_manager.get_vendor_bill_items(bill_id)
        if not bill_items:
            return False, "لا توجد بنود في فاتورة المورد"
        
        # التحقق من صحة بيانات البنود
        for item in bill_items:
            # التحقق من وجود الصنف
            if not self.inventory_manager.get_item_by_id(item['item_id']):
                return False, f"الصنف غير موجود: {item['item_id']}"
            
            # التحقق من صحة الكمية والسعر
            if item['quantity'] <= 0:
                return False, f"الكمية يجب أن تكون أكبر من صفر: {item['item_name']}"
            
            if item['price'] < 0:
                return False, f"السعر يجب أن يكون أكبر من أو يساوي صفر: {item['item_name']}"
        
        # التحقق من وجود المورد
        vendor = self.purchase_manager.get_vendor_by_id(bill['vendor_id'])
        if not vendor:
            return False, "المورد غير موجود"
        
        # التحقق من وجود المخزن (إذا كان مرتبطاً)
        if bill['warehouse_id']:
            warehouse = self.inventory_manager.get_warehouse_by_id(bill['warehouse_id'])
            if not warehouse:
                return False, "المخزن غير موجود"
        
        # التحقق من وجود مستند الاستلام المرتبط (إذا كان مرتبطاً)
        if bill['grn_id']:
            grn = self.purchase_manager.get_goods_receipt_by_id(bill['grn_id'])
            if not grn:
                return False, "مستند الاستلام المرتبط غير موجود"
            
            # التحقق من حالة مستند الاستلام
            if grn['status'] != 'approved':
                return False, "مستند الاستلام المرتبط غير معتمد"
        
        # التحقق من وجود أمر الشراء المرتبط (إذا كان مرتبطاً)
        if bill['po_id']:
            po = self.purchase_manager.get_purchase_order_by_id(bill['po_id'])
            if not po:
                return False, "أمر الشراء المرتبط غير موجود"
            
            # التحقق من حالة أمر الشراء
            if po['status'] != 'approved':
                return False, "أمر الشراء المرتبط غير معتمد"
        
        return True, "فاتورة المورد صحيحة"
    
    def validate_purchase_return(self, return_id):
        """التحقق من صحة مرتجع المشتريات"""
        # التحقق من وجود المرتجع
        return_doc = self.purchase_manager.get_purchase_return_by_id(return_id)
        if not return_doc:
            return False, "مرتجع المشتريات غير موجود"
        
        # التحقق من حالة المرتجع
        if return_doc['status'] != 'draft':
            return False, f"لا يمكن التحقق من مرتجع المشتريات في الحالة {return_doc['status']}"
        
        # التحقق من وجود بنود في المرتجع
        return_items = self.purchase_manager.get_purchase_return_items(return_id)
        if not return_items:
            return False, "لا توجد بنود في مرتجع المشتريات"
        
        # التحقق من صحة بيانات البنود
        for item in return_items:
            # التحقق من وجود الصنف
            if not self.inventory_manager.get_item_by_id(item['item_id']):
                return False, f"الصنف غير موجود: {item['item_id']}"
            
            # التحقق من صحة الكمية والسعر
            if item['quantity'] <= 0:
                return False, f"الكمية يجب أن تكون أكبر من صفر: {item['item_name']}"
            
            if item['price'] < 0:
                return False, f"السعر يجب أن يكون أكبر من أو يساوي صفر: {item['item_name']}"
            
            # التحقق من توفر الكمية في المخزن
            stock = self.inventory_manager.get_item_stock(item['item_id'], return_doc['warehouse_id'])
            if stock < item['quantity']:
                return False, f"الكمية المتوفرة في المخزن غير كافية: {item['item_name']}"
        
        # التحقق من وجود المورد
        vendor = self.purchase_manager.get_vendor_by_id(return_doc['vendor_id'])
        if not vendor:
            return False, "المورد غير موجود"
        
        # التحقق من وجود المخزن
        warehouse = self.inventory_manager.get_warehouse_by_id(return_doc['warehouse_id'])
        if not warehouse:
            return False, "المخزن غير موجود"
        
        # التحقق من وجود مستند الاستلام المرتبط (إذا كان مرتبطاً)
        if return_doc['grn_id']:
            grn = self.purchase_manager.get_goods_receipt_by_id(return_doc['grn_id'])
            if not grn:
                return False, "مستند الاستلام المرتبط غير موجود"
            
            # التحقق من حالة مستند الاستلام
            if grn['status'] != 'approved':
                return False, "مستند الاستلام المرتبط غير معتمد"
        
        # التحقق من وجود فاتورة المورد المرتبطة (إذا كان مرتبطاً)
        if return_doc['bill_id']:
            bill = self.purchase_manager.get_vendor_bill_by_id(return_doc['bill_id'])
            if not bill:
                return False, "فاتورة المورد المرتبطة غير موجودة"
            
            # التحقق من حالة فاتورة المورد
            if bill['status'] != 'approved':
                return False, "فاتورة المورد المرتبطة غير معتمدة"
        
        return True, "مرتجع المشتريات صحيح"
    
    def validate_direct_purchase(self, direct_id):
        """التحقق من صحة الفاتورة المباشرة"""
        # التحقق من وجود الفاتورة المباشرة
        direct = self.purchase_manager.get_direct_purchase_by_id(direct_id)
        if not direct:
            return False, "الفاتورة المباشرة غير موجودة"
        
        # التحقق من حالة الفاتورة المباشرة
        if direct['status'] != 'draft':
            return False, f"لا يمكن التحقق من الفاتورة المباشرة في الحالة {direct['status']}"
        
        # التحقق من وجود بنود في الفاتورة المباشرة
        direct_items = self.purchase_manager.get_direct_purchase_items(direct_id)
        if not direct_items:
            return False, "لا توجد بنود في الفاتورة المباشرة"
        
        # التحقق من صحة بيانات البنود
        for item in direct_items:
            # التحقق من وجود الصنف
            if not self.inventory_manager.get_item_by_id(item['item_id']):
                return False, f"الصنف غير موجود: {item['item_id']}"
            
            # التحقق من صحة الكمية والسعر
            if item['quantity'] <= 0:
                return False, f"الكمية يجب أن تكون أكبر من صفر: {item['item_name']}"
            
            if item['price'] < 0:
                return False, f"السعر يجب أن يكون أكبر من أو يساوي صفر: {item['item_name']}"
        
        # التحقق من وجود المورد
        vendor = self.purchase_manager.get_vendor_by_id(direct['vendor_id'])
        if not vendor:
            return False, "المورد غير موجود"
        
        # التحقق من وجود المخزن
        warehouse = self.inventory_manager.get_warehouse_by_id(direct['warehouse_id'])
        if not warehouse:
            return False, "المخزن غير موجود"
        
        return True, "الفاتورة المباشرة صحيحة"
    
    def update_purchase_order_status(self, po_id):
        """تحديث حالة أمر الشراء بناءً على حالة مستندات الاستلام والفواتير المرتبطة"""
        # الحصول على أمر الشراء
        po = self.purchase_manager.get_purchase_order_by_id(po_id)
        if not po or po['status'] != 'approved':
            return False
        
        # الحصول على بنود أمر الشراء
        po_items = self.purchase_manager.get_purchase_order_items(po_id)
        if not po_items:
            return False
        
        # الحصول على مستندات الاستلام المرتبطة
        grn_list = self.purchase_manager.get_goods_receipts_by_po(po_id)
        
        # حساب الكميات المستلمة لكل صنف
        received_quantities = {}
        for grn in grn_list:
            if grn['status'] == 'approved':
                grn_items = self.purchase_manager.get_goods_receipt_items(grn['id'])
                for item in grn_items:
                    item_id = item['item_id']
                    if item_id not in received_quantities:
                        received_quantities[item_id] = 0
                    received_quantities[item_id] += item['received_quantity']
        
        # حساب الكميات المفوترة لكل صنف
        billed_quantities = {}
        bill_list = self.purchase_manager.get_vendor_bills_by_po(po_id)
        for bill in bill_list:
            if bill['status'] == 'approved':
                bill_items = self.purchase_manager.get_vendor_bill_items(bill['id'])
                for item in bill_items:
                    item_id = item['item_id']
                    if item_id not in billed_quantities:
                        billed_quantities[item_id] = 0
                    billed_quantities[item_id] += item['quantity']
        
        # تحديد حالة الاستلام
        all_received = True
        partially_received = False
        
        for item in po_items:
            item_id = item['item_id']
            ordered_quantity = item['quantity']
            received_quantity = received_quantities.get(item_id, 0)
            
            if received_quantity == 0:
                all_received = False
            elif received_quantity < ordered_quantity:
                all_received = False
                partially_received = True
            elif received_quantity >= ordered_quantity:
                partially_received = True
        
        # تحديد حالة الفوترة
        all_billed = True
        partially_billed = False
        
        for item in po_items:
            item_id = item['item_id']
            ordered_quantity = item['quantity']
            billed_quantity = billed_quantities.get(item_id, 0)
            
            if billed_quantity == 0:
                all_billed = False
            elif billed_quantity < ordered_quantity:
                all_billed = False
                partially_billed = True
            elif billed_quantity >= ordered_quantity:
                partially_billed = True
        
        # تحديث حالة أمر الشراء
        receipt_status = 'not_received'
        if all_received:
            receipt_status = 'fully_received'
        elif partially_received:
            receipt_status = 'partially_received'
        
        billing_status = 'not_billed'
        if all_billed:
            billing_status = 'fully_billed'
        elif partially_billed:
            billing_status = 'partially_billed'
        
        # تحديث حالة أمر الشراء في قاعدة البيانات
        self.purchase_manager.update_purchase_order_status(po_id, receipt_status, billing_status)
        
        return True
    
    def update_goods_receipt_status(self, grn_id):
        """تحديث حالة مستند استلام البضاعة بناءً على حالة الفواتير المرتبطة"""
        # الحصول على مستند الاستلام
        grn = self.purchase_manager.get_goods_receipt_by_id(grn_id)
        if not grn or grn['status'] != 'approved':
            return False
        
        # الحصول على بنود مستند الاستلام
        grn_items = self.purchase_manager.get_goods_receipt_items(grn_id)
        if not grn_items:
            return False
        
        # الحصول على الفواتير المرتبطة
        bill_list = self.purchase_manager.get_vendor_bills_by_grn(grn_id)
        
        # حساب الكميات المفوترة لكل صنف
        billed_quantities = {}
        for bill in bill_list:
            if bill['status'] == 'approved':
                bill_items = self.purchase_manager.get_vendor_bill_items(bill['id'])
                for item in bill_items:
                    item_id = item['item_id']
                    if item_id not in billed_quantities:
                        billed_quantities[item_id] = 0
                    billed_quantities[item_id] += item['quantity']
        
        # تحديد حالة الفوترة
        all_billed = True
        partially_billed = False
        
        for item in grn_items:
            item_id = item['item_id']
            received_quantity = item['received_quantity']
            billed_quantity = billed_quantities.get(item_id, 0)
            
            if billed_quantity == 0:
                all_billed = False
            elif billed_quantity < received_quantity:
                all_billed = False
                partially_billed = True
            elif billed_quantity >= received_quantity:
                partially_billed = True
        
        # تحديث حالة مستند الاستلام
        billing_status = 'not_billed'
        if all_billed:
            billing_status = 'fully_billed'
        elif partially_billed:
            billing_status = 'partially_billed'
        
        # تحديث حالة مستند الاستلام في قاعدة البيانات
        self.purchase_manager.update_goods_receipt_billing_status(grn_id, billing_status)
        
        return True
    
    def check_purchase_module_integrity(self):
        """التحقق من تكامل وحدة المشتريات"""
        issues = []
        
        # التحقق من تكامل أوامر الشراء
        try:
            # التحقق من وجود أوامر شراء بدون بنود
            po_without_items = self.purchase_manager.get_purchase_orders_without_items()
            if po_without_items:
                issues.append(f"يوجد {len(po_without_items)} أمر شراء بدون بنود")
            
            # التحقق من وجود أوامر شراء معتمدة بدون مستندات استلام
            approved_po_without_grn = self.purchase_manager.get_approved_purchase_orders_without_grn()
            if approved_po_without_grn:
                issues.append(f"يوجد {len(approved_po_without_grn)} أمر شراء معتمد بدون مستندات استلام")
        except Exception as e:
            issues.append(f"خطأ في التحقق من تكامل أوامر الشراء: {str(e)}")
        
        # التحقق من تكامل مستندات الاستلام
        try:
            # التحقق من وجود مستندات استلام بدون بنود
            grn_without_items = self.purchase_manager.get_goods_receipts_without_items()
            if grn_without_items:
                issues.append(f"يوجد {len(grn_without_items)} مستند استلام بدون بنود")
            
            # التحقق من وجود مستندات استلام معتمدة بدون فواتير
            approved_grn_without_bill = self.purchase_manager.get_approved_goods_receipts_without_bill()
            if approved_grn_without_bill:
                issues.append(f"يوجد {len(approved_grn_without_bill)} مستند استلام معتمد بدون فواتير")
        except Exception as e:
            issues.append(f"خطأ في التحقق من تكامل مستندات الاستلام: {str(e)}")
        
        # التحقق من تكامل فواتير الموردين
        try:
            # التحقق من وجود فواتير بدون بنود
            bill_without_items = self.purchase_manager.get_vendor_bills_without_items()
            if bill_without_items:
                issues.append(f"يوجد {len(bill_without_items)} فاتورة مورد بدون بنود")
        except Exception as e:
            issues.append(f"خطأ في التحقق من تكامل فواتير الموردين: {str(e)}")
        
        # التحقق من تكامل مرتجعات المشتريات
        try:
            # التحقق من وجود مرتجعات بدون بنود
            return_without_items = self.purchase_manager.get_purchase_returns_without_items()
            if return_without_items:
                issues.append(f"يوجد {len(return_without_items)} مرتجع مشتريات بدون بنود")
        except Exception as e:
            issues.append(f"خطأ في التحقق من تكامل مرتجعات المشتريات: {str(e)}")
        
        # التحقق من تكامل الفواتير المباشرة
        try:
            # التحقق من وجود فواتير مباشرة بدون بنود
            direct_without_items = self.purchase_manager.get_direct_purchases_without_items()
            if direct_without_items:
                issues.append(f"يوجد {len(direct_without_items)} فاتورة مباشرة بدون بنود")
        except Exception as e:
            issues.append(f"خطأ في التحقق من تكامل الفواتير المباشرة: {str(e)}")
        
        return issues
    
    def fix_purchase_module_issues(self):
        """إصلاح مشاكل وحدة المشتريات"""
        fixed_issues = []
        
        # إصلاح مشاكل أوامر الشراء
        try:
            # حذف أوامر الشراء بدون بنود
            po_without_items = self.purchase_manager.get_purchase_orders_without_items()
            for po in po_without_items:
                if po['status'] == 'draft':
                    self.purchase_manager.delete_purchase_order(po['id'])
                    fixed_issues.append(f"تم حذف أمر الشراء رقم {po['po_number']} (بدون بنود)")
            
            # تحديث حالة أوامر الشراء المعتمدة
            approved_pos = self.purchase_manager.get_approved_purchase_orders()
            for po in approved_pos:
                self.update_purchase_order_status(po['id'])
                fixed_issues.append(f"تم تحديث حالة أمر الشراء رقم {po['po_number']}")
        except Exception as e:
            fixed_issues.append(f"خطأ في إصلاح مشاكل أوامر الشراء: {str(e)}")
        
        # إصلاح مشاكل مستندات الاستلام
        try:
            # حذف مستندات الاستلام بدون بنود
            grn_without_items = self.purchase_manager.get_goods_receipts_without_items()
            for grn in grn_without_items:
                if grn['status'] == 'draft':
                    self.purchase_manager.delete_goods_receipt(grn['id'])
                    fixed_issues.append(f"تم حذف مستند الاستلام رقم {grn['grn_number']} (بدون بنود)")
            
            # تحديث حالة مستندات الاستلام المعتمدة
            approved_grns = self.purchase_manager.get_approved_goods_receipts()
            for grn in approved_grns:
                self.update_goods_receipt_status(grn['id'])
                fixed_issues.append(f"تم تحديث حالة مستند الاستلام رقم {grn['grn_number']}")
        except Exception as e:
            fixed_issues.append(f"خطأ في إصلاح مشاكل مستندات الاستلام: {str(e)}")
        
        # إصلاح مشاكل فواتير الموردين
        try:
            # حذف فواتير الموردين بدون بنود
            bill_without_items = self.purchase_manager.get_vendor_bills_without_items()
            for bill in bill_without_items:
                if bill['status'] == 'draft':
                    self.purchase_manager.delete_vendor_bill(bill['id'])
                    fixed_issues.append(f"تم حذف فاتورة المورد رقم {bill['bill_number']} (بدون بنود)")
        except Exception as e:
            fixed_issues.append(f"خطأ في إصلاح مشاكل فواتير الموردين: {str(e)}")
        
        # إصلاح مشاكل مرتجعات المشتريات
        try:
            # حذف مرتجعات المشتريات بدون بنود
            return_without_items = self.purchase_manager.get_purchase_returns_without_items()
            for return_doc in return_without_items:
                if return_doc['status'] == 'draft':
                    self.purchase_manager.delete_purchase_return(return_doc['id'])
                    fixed_issues.append(f"تم حذف مرتجع المشتريات رقم {return_doc['return_number']} (بدون بنود)")
        except Exception as e:
            fixed_issues.append(f"خطأ في إصلاح مشاكل مرتجعات المشتريات: {str(e)}")
        
        # إصلاح مشاكل الفواتير المباشرة
        try:
            # حذف الفواتير المباشرة بدون بنود
            direct_without_items = self.purchase_manager.get_direct_purchases_without_items()
            for direct in direct_without_items:
                if direct['status'] == 'draft':
                    self.purchase_manager.delete_direct_purchase(direct['id'])
                    fixed_issues.append(f"تم حذف الفاتورة المباشرة رقم {direct['direct_number']} (بدون بنود)")
        except Exception as e:
            fixed_issues.append(f"خطأ في إصلاح مشاكل الفواتير المباشرة: {str(e)}")
        
        return fixed_issues
    
    def optimize_purchase_module_performance(self):
        """تحسين أداء وحدة المشتريات"""
        optimizations = []
        
        # تحسين أداء قاعدة البيانات
        try:
            # إنشاء فهارس لتحسين الأداء
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_purchase_order_vendor ON purchase_orders (vendor_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_purchase_order_warehouse ON purchase_orders (warehouse_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_purchase_order_status ON purchase_orders (status)")
            
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_goods_receipt_po ON goods_receipts (po_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_goods_receipt_vendor ON goods_receipts (vendor_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_goods_receipt_warehouse ON goods_receipts (warehouse_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_goods_receipt_status ON goods_receipts (status)")
            
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_vendor_bill_po ON vendor_bills (po_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_vendor_bill_grn ON vendor_bills (grn_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_vendor_bill_vendor ON vendor_bills (vendor_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_vendor_bill_status ON vendor_bills (status)")
            
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_purchase_return_vendor ON purchase_returns (vendor_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_purchase_return_warehouse ON purchase_returns (warehouse_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_purchase_return_status ON purchase_returns (status)")
            
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_direct_purchase_vendor ON direct_purchases (vendor_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_direct_purchase_warehouse ON direct_purchases (warehouse_id)")
            self.db_manager.execute_query("CREATE INDEX IF NOT EXISTS idx_direct_purchase_status ON direct_purchases (status)")
            
            optimizations.append("تم إنشاء فهارس لتحسين أداء قاعدة البيانات")
        except Exception as e:
            optimizations.append(f"خطأ في تحسين أداء قاعدة البيانات: {str(e)}")
        
        # تنظيف البيانات القديمة
        try:
            # حذف المسودات القديمة (أكثر من 90 يوماً)
            self.db_manager.execute_query("DELETE FROM purchase_orders WHERE status = 'draft' AND created_at < datetime('now', '-90 days')")
            self.db_manager.execute_query("DELETE FROM goods_receipts WHERE status = 'draft' AND created_at < datetime('now', '-90 days')")
            self.db_manager.execute_query("DELETE FROM vendor_bills WHERE status = 'draft' AND created_at < datetime('now', '-90 days')")
            self.db_manager.execute_query("DELETE FROM purchase_returns WHERE status = 'draft' AND created_at < datetime('now', '-90 days')")
            self.db_manager.execute_query("DELETE FROM direct_purchases WHERE status = 'draft' AND created_at < datetime('now', '-90 days')")
            
            optimizations.append("تم تنظيف المسودات القديمة (أكثر من 90 يوماً)")
        except Exception as e:
            optimizations.append(f"خطأ في تنظيف البيانات القديمة: {str(e)}")
        
        return optimizations
