# core/inventory_manager.py

from core.db_manager import DBManager
from datetime import datetime
from core.activity_logger import ActivityLogger # <<< إضافة: استيراد مسجل الأنشطة
from modules.inventory.item_manager import ItemManager

class InventoryManager:
    def __init__(self, db_manager: DBManager = None):
        self.db_manager = db_manager if db_manager is not None else DBManager()
        self.activity_logger = ActivityLogger()
        self.item_manager = ItemManager() # <<< هذا هو السطر الجديد والمهم
    def record_inventory_transaction(self, item_id, warehouse_id, transaction_type, quantity_change, unit_cost=None, 
                                     reference_document_type=None, reference_document_id=None, 
                                     transaction_date=None, notes="", is_transaction_part=False):
        """
        يسجل حركة مخزون عامة ويحدث رصيد الصنف في المخزن.
        quantity_change: موجب للوارد (استلام، تسوية زيادة) وسالب للصادر (صرف، تسوية نقصان).
        """
        if not transaction_date:
            transaction_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        current_stock_query = "SELECT current_quantity, average_cost FROM ItemWarehouseStock WHERE item_id = ? AND warehouse_id = ?"
        stock_info = self.db_manager.execute_query(current_stock_query, (item_id, warehouse_id), fetch_one=True, is_transaction_part=is_transaction_part)

        current_quantity = 0
        current_avg_cost = 0
        if stock_info:
            current_quantity = float(stock_info['current_quantity'] or 0)
            current_avg_cost = float(stock_info['average_cost'] or 0)
        
        if current_quantity + quantity_change < 0:
            raise ValueError(f"لا يمكن إتمام العملية. الكمية المتاحة للصنف (ID: {item_id}) هي {current_quantity} فقط.")

        new_quantity = current_quantity + quantity_change
        new_avg_cost = current_avg_cost

        if quantity_change > 0:
            if unit_cost is None:
                raise ValueError("تكلفة الوحدة مطلوبة للحركات الواردة.")
            if new_quantity > 0:
                 new_avg_cost = ((current_quantity * current_avg_cost) + (quantity_change * unit_cost)) / new_quantity
            else:
                 new_avg_cost = unit_cost
        elif quantity_change < 0:
            if unit_cost is None:
                 unit_cost = current_avg_cost
        
        total_value_change = quantity_change * (unit_cost if unit_cost is not None else current_avg_cost)

        tx_query = """
            INSERT INTO InventoryTransactions 
            (item_id, warehouse_id, transaction_type, transaction_date, quantity_in, quantity_out, unit_cost, total_value, reference_document_type, reference_document_id, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        qty_in = quantity_change if quantity_change > 0 else 0
        qty_out = abs(quantity_change) if quantity_change < 0 else 0
        
        tx_params = (item_id, warehouse_id, transaction_type, transaction_date, qty_in, qty_out, unit_cost, total_value_change, reference_document_type, reference_document_id, notes)
        inventory_transaction_id = self.db_manager.execute_query(tx_query, tx_params, is_transaction_part=is_transaction_part)

        if stock_info:
            update_stock_query = "UPDATE ItemWarehouseStock SET current_quantity = ?, average_cost = ?, last_updated = CURRENT_TIMESTAMP WHERE item_id = ? AND warehouse_id = ?"
            self.db_manager.execute_query(update_stock_query, (new_quantity, new_avg_cost, item_id, warehouse_id), is_transaction_part=is_transaction_part)
        else:
            insert_stock_query = "INSERT INTO ItemWarehouseStock (item_id, warehouse_id, current_quantity, average_cost, last_updated) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)"
            self.db_manager.execute_query(insert_stock_query, (item_id, warehouse_id, new_quantity, new_avg_cost), is_transaction_part=is_transaction_part)
        
        return inventory_transaction_id
    

    def _get_next_transfer_number(self, is_transaction_part=False):
        """يولد رقم التحويل المتسلسل التالي (TRF-X)."""
        query = "SELECT MAX(CAST(SUBSTR(transfer_number, 5) AS INTEGER)) FROM InventoryTransfers WHERE transfer_number LIKE 'TRF-%'"
        last_num_row = self.db_manager.execute_query(query, fetch_one=True, is_transaction_part=is_transaction_part)
        
        last_num = 0
        if last_num_row and last_num_row[0] is not None:
            last_num = int(last_num_row[0])
            
        next_num = last_num + 1
        return f"TRF-{next_num}"

    # --- إضافة: الدوال المساعدة التي تم إغفالها ---
    def receive_stock(self, item_id, warehouse_id, quantity, unit_cost, 
                      reference_document_type, reference_document_id, 
                      transaction_date, notes="", is_transaction_part=False):
        if quantity <= 0:
            raise ValueError("كمية الاستلام يجب أن تكون أكبر من صفر.")
        
        return self.record_inventory_transaction(
            item_id=item_id, warehouse_id=warehouse_id, transaction_type='Receipt',
            quantity_change=quantity, unit_cost=unit_cost,
            reference_document_type=reference_document_type,
            reference_document_id=reference_document_id,
            transaction_date=transaction_date,
            notes=notes, is_transaction_part=is_transaction_part
        )

    def decrease_stock(self, item_id, warehouse_id, quantity, unit_cost=None,
                       reference_document_type=None, reference_document_id=None, 
                       transaction_date=None, notes="", is_transaction_part=False):
        if quantity <= 0:
            raise ValueError("كمية الصرف يجب أن تكون أكبر من صفر.")
        
        return self.record_inventory_transaction(
            item_id=item_id, warehouse_id=warehouse_id, transaction_type='Issue',
            quantity_change=-quantity,
            unit_cost=unit_cost, # يمكن أن يكون None ليستخدم متوسط التكلفة
            reference_document_type=reference_document_type,
            reference_document_id=reference_document_id,
            transaction_date=transaction_date,
            notes=notes, is_transaction_part=is_transaction_part
        )
    
    def _get_next_adjustment_number(self, is_transaction_part=False):
        """يولد رقم التسوية المتسلسل التالي (ADJ-X)."""
        query = "SELECT MAX(CAST(SUBSTR(adjustment_number, 5) AS INTEGER)) FROM InventoryAdjustments WHERE adjustment_number LIKE 'ADJ-%'"
        last_num_row = self.db_manager.execute_query(query, fetch_one=True, is_transaction_part=is_transaction_part)
        
        last_num = 0
        if last_num_row and last_num_row[0] is not None:
            last_num = int(last_num_row[0])
            
        next_num = last_num + 1
        return f"ADJ-{next_num}"

    def get_all_adjustments(self):
        query = """
            SELECT 
                adj.id, 
                adj.adjustment_number, 
                adj.adjustment_date, 
                adj.adjustment_type, -- <-- إضافة هذا السطر مهم للفلترة
                w.name as warehouse_name,
                CASE adj.adjustment_type WHEN 'increase' THEN 'زيادة' ELSE 'نقصان' END as type_ar,
                adj.reason, 
                adj.description, 
                u.full_name as user_name
            FROM InventoryAdjustments adj
            JOIN Warehouses w ON adj.warehouse_id = w.id
            LEFT JOIN Users u ON adj.created_by_user_id = u.id
            ORDER BY adj.adjustment_date DESC, adj.id DESC
        """
        return self.db_manager.execute_query(query, fetch_all=True)
    

    def get_adjustment_details(self, adjustment_id):
        """
        [النسخة النهائية والمصححة] جلب تفاصيل التسوية كاملة شاملة كل المعرفات اللازمة.
        """
        header_query = """
            SELECT adj.*, w.name as warehouse_name, u.full_name as user_name
            FROM InventoryAdjustments adj
            JOIN Warehouses w ON adj.warehouse_id = w.id
            LEFT JOIN Users u ON adj.created_by_user_id = u.id
            WHERE adj.id = ?
        """
        header = self.db_manager.execute_query(header_query, (adjustment_id,), fetch_one=True)
        
        # <<< تم تعديل هذا الاستعلام لجلب البيانات الضرورية للحذف >>>
        items_query = """
            SELECT 
                adji.item_id,                       -- <<< تمت إضافة هذا الحقل
                i.item_code, 
                i.name_ar, 
                adji.quantity_in_selected_unit,
                adji.unit_of_measure_id,            -- <<< تمت إضافة هذا الحقل
                adji.unit_cost,                     -- <<< تمت إضافة هذا الحقل
                adji.notes,
                uom.name as unit_name
            FROM InventoryAdjustmentItems adji
            JOIN Items i ON adji.item_id = i.id
            LEFT JOIN UnitOfMeasures uom ON adji.unit_of_measure_id = uom.id
            WHERE adji.adjustment_id = ?
        """
        items = self.db_manager.execute_query(items_query, (adjustment_id,), fetch_all=True)

        return (dict(header) if header else None, [dict(item) for item in items] if items else [])


    def create_adjustment(self, data, user_id, is_part_of_larger_transaction=False):
        if not is_part_of_larger_transaction:
            self.db_manager.begin_transaction()
        try:
            adj_number = self._get_next_adjustment_number(is_transaction_part=True)
            adj_header_query = """
                INSERT INTO InventoryAdjustments (adjustment_number, adjustment_date, warehouse_id, adjustment_type, reason, description, created_by_user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            adj_id = self.db_manager.execute_query(adj_header_query, (
                adj_number, data['date'], data['warehouse_id'], data['type'], data['reason'], data['description'], user_id
            ), is_transaction_part=True)

            if not adj_id:
                raise Exception("فشل في إنشاء رأس التسوية.")

            for item in data['items']:
                # --- بداية منطق الوحدات المتعددة ---
                # 1. جلب البيانات الجديدة من الواجهة
                item_id = item['item_id']
                uom_id = item['unit_of_measure_id']
                qty_selected = item['quantity_in_selected_unit']

                # 2. تحويل الكمية المختارة إلى الوحدة الأساسية
                factor = self.item_manager.get_conversion_factor(item_id, uom_id, is_transaction_part=True)
                qty_base = qty_selected * factor
                
                # 3. تحديد كمية التغيير بالوحدة الأساسية (موجب أو سالب)
                quantity_change_base = qty_base if data['type'] == 'increase' else -qty_base
                
                # 4. جلب متوسط التكلفة (دائماً بالوحدة الأساسية)
                unit_cost = self.get_item_avg_cost(item_id, data['warehouse_id'])
                # --- نهاية منطق الوحدات المتعددة ---

                # تسجيل حركة المخزون بالكمية المحولة (الأساسية)
                tx_id = self.record_inventory_transaction(
                    item_id=item_id,
                    warehouse_id=data['warehouse_id'],
                    transaction_type='Adjustment',
                    quantity_change=quantity_change_base, # استخدام الكمية الأساسية
                    unit_cost=unit_cost,
                    reference_document_type='InventoryAdjustment',
                    reference_document_id=adj_id,
                    transaction_date=data['date'],
                    notes=item.get('notes', ''),
                    is_transaction_part=True
                )
                
                # حفظ تفاصيل بند التسوية مع كل بيانات الوحدات
                item_query = """
                    INSERT INTO InventoryAdjustmentItems (
                        adjustment_id, item_id, unit_of_measure_id, 
                        quantity_in_selected_unit, quantity_in_base_unit, 
                        unit_cost, notes, inventory_transaction_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """
                self.db_manager.execute_query(
                    item_query, 
                    (adj_id, item_id, uom_id, qty_selected, qty_base, unit_cost, item.get('notes', ''), tx_id), 
                    is_transaction_part=True
                )
            
            if not is_part_of_larger_transaction:
                self.db_manager.commit_transaction()
            
            details = {'number': adj_number, 'type': data['type'], 'warehouse_id': data['warehouse_id']}
            self.activity_logger.log_activity("STOCK_ADJUSTMENT_CREATED", adj_id, "InventoryAdjustments", details, user_id)

            return adj_id, f"تم إنشاء التسوية بنجاح برقم {adj_number}"

        except Exception as e:
            if not is_part_of_larger_transaction:
                self.db_manager.rollback_transaction()
            raise e
        
        
    def get_item_avg_cost(self, item_id, warehouse_id):
        query = "SELECT average_cost FROM ItemWarehouseStock WHERE item_id = ? AND warehouse_id = ?"
        result = self.db_manager.execute_query(query, (item_id, warehouse_id), fetch_one=True)
        return result['average_cost'] if result and result['average_cost'] is not None else 0.0
    
    def delete_stock_count(self, count_id, user_id):
        """
        [جديد ونهائي] حذف عملية جرد وتفاصيلها المرتبطة بها.
        الحذف مسموح فقط إذا كانت الحالة 'in_progress'.
        """
        self.db_manager.begin_transaction()
        try:
            # التحقق من حالة عملية الجرد قبل الحذف
            header = self.db_manager.execute_query(
                "SELECT status FROM StockCounts WHERE id = ?", 
                (count_id,), 
                fetch_one=True, 
                is_transaction_part=True
            )

            if not header:
                raise Exception("لم يتم العثور على عملية الجرد.")
            
            if header['status'] != 'in_progress':
                raise Exception("لا يمكن حذف إلا عمليات الجرد التي هي 'قيد التنفيذ'.")

            # الحذف سيتم تتاليًا بفضل ON DELETE CASCADE في قاعدة البيانات
            # مما يعني أن حذف الرأس سيؤدي إلى حذف كل التفاصيل المرتبطة به
            self.db_manager.execute_query(
                "DELETE FROM StockCounts WHERE id = ?", 
                (count_id,), 
                is_transaction_part=True
            )
            
            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("STOCK_COUNT_DELETED", count_id, "StockCounts", {'status_at_deletion': 'in_progress'}, user_id)
            return True, f"تم حذف عملية الجرد رقم {count_id} بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"ERROR in delete_stock_count: {e}")
            return False, f"فشل حذف عملية الجرد: {e}"
        

    def get_all_transfers(self):
        query = """
            SELECT t.id, t.transfer_number, t.transfer_date, w_from.name as from_warehouse, w_to.name as to_warehouse,
                   t.status, t.description, u.full_name as user_name
            FROM InventoryTransfers t
            LEFT JOIN Warehouses w_from ON t.from_warehouse_id = w_from.id
            LEFT JOIN Warehouses w_to ON t.to_warehouse_id = w_to.id
            LEFT JOIN Users u ON t.created_by_user_id = u.id
            ORDER BY t.id DESC
        """
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_transfer_details(self, transfer_id):
        header_query = """
            SELECT t.*, 
                w_from.name as from_warehouse_name, 
                w_to.name as to_warehouse_name, 
                u.full_name as user_name 
            FROM InventoryTransfers t 
            LEFT JOIN Warehouses w_from ON t.from_warehouse_id = w_from.id 
            LEFT JOIN Warehouses w_to ON t.to_warehouse_id = w_to.id 
            LEFT JOIN Users u ON t.created_by_user_id = u.id 
            WHERE t.id = ?
        """
        header = self.db_manager.execute_query(header_query, (transfer_id,), fetch_one=True)
        
        # <<< تم تعديل هذا الاستعلام لجلب بيانات الوحدة >>>
        items_query = """
            SELECT 
                i.item_code, 
                i.name_ar, 
                ti.quantity_in_selected_unit, 
                uom.name as unit_name,
                ti.unit_cost, 
                ti.notes 
            FROM InventoryTransferItems ti 
            JOIN Items i ON ti.item_id = i.id
            LEFT JOIN UnitOfMeasures uom ON ti.unit_of_measure_id = uom.id
            WHERE ti.transfer_id = ?
        """
        items = self.db_manager.execute_query(items_query, (transfer_id,), fetch_all=True)
        return (dict(header) if header else None, [dict(item) for item in items] if items else [])


    def create_transfer(self, data, user_id):
        self.db_manager.begin_transaction()
        try:
            from_wh = data['from_warehouse_id']
            to_wh = data['to_warehouse_id']
            if from_wh == to_wh:
                raise ValueError("لا يمكن التحويل إلى نفس المخزن.")

            tr_number = self._get_next_transfer_number(is_transaction_part=True)
            header_query = "INSERT INTO InventoryTransfers (transfer_number, transfer_date, from_warehouse_id, to_warehouse_id, description, created_by_user_id, status) VALUES (?, ?, ?, ?, ?, ?, 'in_transit')"
            tr_id = self.db_manager.execute_query(header_query, (tr_number, data['date'], from_wh, to_wh, data['description'], user_id), is_transaction_part=True)

            if not tr_id: 
                raise Exception("فشل في إنشاء رأس التحويل.")

            for item in data['items']:
                # --- بداية منطق الوحدات المتعددة ---
                item_id = item['item_id']
                uom_id = item['unit_of_measure_id']
                qty_selected = item['quantity_in_selected_unit']

                # 1. تحويل الكمية للوحدة الأساسية
                factor = self.item_manager.get_conversion_factor(item_id, uom_id, is_transaction_part=True)
                qty_base = qty_selected * factor
                # --- نهاية منطق الوحدات المتعددة ---

                unit_cost = self.get_item_avg_cost(item_id, from_wh)
                
                # 2. تسجيل الحركات بالكمية الأساسية
                # صرف من المخزن المصدر
                self.record_inventory_transaction(item_id, from_wh, 'Transfer Out', -qty_base, unit_cost, 'InventoryTransfer', tr_id, data['date'], is_transaction_part=True)
                
                # استلام (افتراضي) في المخزن الوجهة
                # ملاحظة: في بعض الأنظمة يتم تأخير هذه الحركة حتى تأكيد الاستلام الفعلي
                self.record_inventory_transaction(item_id, to_wh, 'Transfer In', qty_base, unit_cost, 'InventoryTransfer', tr_id, data['date'], is_transaction_part=True)

                # 3. حفظ تفاصيل البند بالبيانات الجديدة
                item_query = """
                    INSERT INTO InventoryTransferItems 
                    (transfer_id, item_id, unit_of_measure_id, quantity_in_selected_unit, quantity_in_base_unit, unit_cost, notes) 
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """
                self.db_manager.execute_query(
                    item_query, 
                    (tr_id, item_id, uom_id, qty_selected, qty_base, unit_cost, item.get('notes', '')), 
                    is_transaction_part=True
                )
            
            self.db_manager.commit_transaction()
            details = {'number': tr_number, 'from_wh_id': from_wh, 'to_wh_id': to_wh}
            self.activity_logger.log_activity("STOCK_TRANSFER_CREATED", tr_id, "InventoryTransfers", details, user_id)

            return tr_id, f"تم إنشاء التحويل بنجاح برقم {tr_number}"
        except Exception as e:
            self.db_manager.rollback_transaction()
            return None, f"فشل إنشاء التحويل: {e}"
    

    def update_transfer_status(self, transfer_id, new_status, user_id):
        """
        [النسخة النهائية والمصححة] تحديث حالة تحويل مخزني مع عكس الحركات بشكل صحيح.
        """
        self.db_manager.begin_transaction()
        try:
            header_query = "SELECT from_warehouse_id, to_warehouse_id, status, transfer_date FROM InventoryTransfers WHERE id = ?"
            transfer_header = self.db_manager.execute_query(header_query, (transfer_id,), fetch_one=True, is_transaction_part=True)

            if not transfer_header:
                raise Exception("لم يتم العثور على التحويل المحدد.")

            if transfer_header['status'] != 'in_transit':
                raise Exception(f"لا يمكن تحديث هذا التحويل لأنه ليس في حالة 'قيد التنفيذ'. حالته الآن: {transfer_header['status']}")

            activity_type = ""
            success_message = ""

            if new_status == 'cancelled':
                activity_type = "STOCK_TRANSFER_CANCELLED"
                
                # <<< هذا هو الاستعلام الذي تم تصحيحه >>>
                # تم تغيير quantity إلى quantity_in_base_unit
                items_query = "SELECT item_id, quantity_in_base_unit, unit_cost FROM InventoryTransferItems WHERE transfer_id = ?"
                items_to_reverse = self.db_manager.execute_query(items_query, (transfer_id,), fetch_all=True, is_transaction_part=True)

                from_wh = transfer_header['from_warehouse_id']
                to_wh = transfer_header['to_warehouse_id']
                transfer_date = datetime.now().strftime("%Y-%m-%d")

                for item in items_to_reverse:
                    item_id = item['item_id']
                    # <<< تم تصحيح اسم الحقل هنا أيضاً >>>
                    quantity = item['quantity_in_base_unit']
                    unit_cost = item['unit_cost']
                    
                    # 1. إرجاع الكمية إلى المخزن المصدر (زيادة)
                    self.record_inventory_transaction(
                        item_id=item_id, warehouse_id=from_wh, transaction_type='Transfer Cancellation',
                        quantity_change=quantity, # موجب
                        unit_cost=unit_cost,
                        reference_document_type='InventoryTransfer', reference_document_id=transfer_id,
                        transaction_date=transfer_date, notes=f"Reversal for cancelled transfer ID: {transfer_id}",
                        is_transaction_part=True
                    )

                    # 2. سحب الكمية من المخزن الوجهة (نقص)
                    self.record_inventory_transaction(
                        item_id=item_id, warehouse_id=to_wh, transaction_type='Transfer Cancellation',
                        quantity_change=-quantity, # سالب
                        unit_cost=unit_cost,
                        reference_document_type='InventoryTransfer', reference_document_id=transfer_id,
                        transaction_date=transfer_date, notes=f"Reversal for cancelled transfer ID: {transfer_id}",
                        is_transaction_part=True
                    )

                update_query = "UPDATE InventoryTransfers SET status = ?, cancelled_at = CURRENT_TIMESTAMP, cancelled_by_user_id = ? WHERE id = ?"
                self.db_manager.execute_query(update_query, (new_status, user_id, transfer_id), is_transaction_part=True)
                success_message = "تم إلغاء التحويل وإرجاع الكميات للمخزن المصدر بنجاح."

            elif new_status == 'completed':
                activity_type = "STOCK_TRANSFER_COMPLETED"
                update_query = "UPDATE InventoryTransfers SET status = ?, received_at = CURRENT_TIMESTAMP, received_by_user_id = ? WHERE id = ?"
                self.db_manager.execute_query(update_query, (new_status, user_id, transfer_id), is_transaction_part=True)
                success_message = "تم تأكيد استلام التحويل بنجاح."
                
            else:
                raise Exception(f"الحالة '{new_status}' غير معروفة.")

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity(activity_type, transfer_id, "InventoryTransfers", {'status': new_status}, user_id=user_id)
            return True, success_message

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"CRITICAL ERROR in update_transfer_status: {e}")
            return False, f"فشل تحديث حالة التحويل بسبب خطأ فني: {e}"
        
    # --- دوال إدارة الجرد (جديدة) ---
    def get_all_stock_counts(self):
        query = "SELECT sc.*, w.name as warehouse_name, u.full_name as user_name FROM StockCounts sc JOIN Warehouses w ON sc.warehouse_id = w.id LEFT JOIN Users u ON sc.created_by_user_id = u.id ORDER BY sc.id DESC"
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_stock_count_details(self, count_id):
        header_query = "SELECT sc.*, w.name as warehouse_name, u.full_name as user_name FROM StockCounts sc JOIN Warehouses w ON sc.warehouse_id = w.id LEFT JOIN Users u ON sc.created_by_user_id = u.id WHERE sc.id = ?"
        header = self.db_manager.execute_query(header_query, (count_id,), fetch_one=True)

        items_query = "SELECT sd.*, i.item_code, i.name_ar FROM StockCountDetails sd JOIN Items i ON sd.item_id = i.id WHERE sd.stock_count_id = ?"
        items = self.db_manager.execute_query(items_query, (count_id,), fetch_all=True)
        return (dict(header) if header else None, [dict(item) for item in items] if items else [])


    def create_stock_count(self, data, user_id):
        self.db_manager.begin_transaction()
        try:
            # 1. إنشاء رأس عملية الجرد (لا تغيير هنا)
            header_query = "INSERT INTO StockCounts (warehouse_id, count_date, status, notes, created_by_user_id) VALUES (?, ?, 'in_progress', ?, ?)"
            count_id = self.db_manager.execute_query(header_query, (data['warehouse_id'], data['date'], data['description'], user_id), is_transaction_part=True)
            if not count_id:
                raise Exception("فشل في إنشاء رأس عملية الجرد.")

            # 2. جلب الأصناف مع وحدتها الأساسية (تم تعديل الاستعلام هنا)
            items_to_count_query = """
                SELECT 
                    iws.item_id, 
                    iws.current_quantity, 
                    iws.average_cost,
                    i.base_unit_of_measure_id -- <<< تعديل: جلب الوحدة الأساسية
                FROM ItemWarehouseStock iws
                JOIN Items i ON iws.item_id = i.id -- <<< تعديل: ربط مع جدول الأصناف
                WHERE iws.warehouse_id = ?
            """
            params = [data['warehouse_id']]
            if data['count_type'] == 'category' and data['category_id']:
                items_to_count_query += " AND i.item_category_id = ?"
                params.append(data['category_id'])
            
            items_in_stock = self.db_manager.execute_query(items_to_count_query, tuple(params), fetch_all=True, is_transaction_part=True)
            
            # 3. إدراج بنود الجرد (تم تعديل الاستعلام والمعاملات هنا)
            detail_query = """
                INSERT INTO StockCountDetails (
                    stock_count_id, item_id, system_quantity, unit_cost_at_count, 
                    unit_of_measure_id, counted_quantity_in_selected_unit, counted_quantity
                ) VALUES (?, ?, ?, ?, ?, 0, 0)
            """
            for item in items_in_stock:
                if not item['base_unit_of_measure_id']:
                    raise Exception(f"الصنف {item['item_id']} ليس له وحدة أساسية محددة.")
                
                # <<< تعديل: إضافة الوحدة الأساسية للمعاملات >>>
                self.db_manager.execute_query(
                    detail_query, 
                    (
                        count_id, 
                        item['item_id'], 
                        item['current_quantity'], 
                        item['average_cost'],
                        item['base_unit_of_measure_id'] # <-- القيمة الجديدة
                    ), 
                    is_transaction_part=True
                )
            
            self.db_manager.commit_transaction()
            # تسجيل النشاط
            self.activity_logger.log_activity("STOCK_COUNT_CREATED", count_id, "StockCounts", {'warehouse_id': data['warehouse_id']}, user_id)
            return count_id, f"تم إنشاء عملية الجرد بنجاح برقم {count_id}"

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"ERROR in create_stock_count: {e}") # لطباعة الخطأ للمطور
            return None, f"فشل إنشاء عملية الجرد: {e}"
    

    def update_counted_quantities(self, count_id, items_data, user_id):
        """
        [مُحدَّث للوحدات المتعددة] تحديث الكميات المجردة، مع تحويلها للوحدة الأساسية.
        """
        self.db_manager.begin_transaction()
        try:
            # الاستعلام المحدث ليحفظ كل البيانات الجديدة
            query = """
                UPDATE StockCountDetails 
                SET 
                    unit_of_measure_id = ?,
                    counted_quantity_in_selected_unit = ?,
                    counted_quantity = ?,  -- الكمية بالوحدة الأساسية
                    difference_quantity = ? - system_quantity,
                    notes = ? 
                WHERE stock_count_id = ? AND item_id = ?
            """
            
            for item in items_data:
                # 1. جلب معامل التحويل للوحدة المختارة
                factor = self.item_manager.get_conversion_factor(
                    item['item_id'], 
                    item['unit_of_measure_id'], 
                    is_transaction_part=True
                )

                # 2. حساب الكمية المحسوبة بالوحدة الأساسية
                counted_quantity_base = item['counted_quantity_in_selected_unit'] * factor

                # 3. تنفيذ الاستعلام بالبيانات الجديدة والمحسوبة
                self.db_manager.execute_query(
                    query, 
                    (
                        item['unit_of_measure_id'],
                        item['counted_quantity_in_selected_unit'],
                        counted_quantity_base,
                        counted_quantity_base, # مرة أخرى لحساب الفرق
                        item.get('notes', ''),
                        count_id,
                        item['item_id']
                    ),
                    is_transaction_part=True
                )
            
            self.db_manager.execute_query(
                "UPDATE StockCounts SET status = 'completed', completed_by_user_id = ? WHERE id = ?",
                (user_id, count_id), 
                is_transaction_part=True
            )
            self.db_manager.commit_transaction()
            # تسجيل النشاط
            self.activity_logger.log_activity("STOCK_COUNT_COMPLETED", count_id, "StockCounts", {'items_counted': len(items_data)}, user_id)
            return True, "تم حفظ الكميات المجردة بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"ERROR in update_counted_quantities: {e}")
            return False, f"فشل حفظ الكميات: {e}"
        
    def process_stock_count_variances(self, count_id, user_id):
        self.db_manager.begin_transaction()
        try:
            header, items = self.get_stock_count_details(count_id)
            if not header or header['status'] != 'completed':
                raise ValueError("لا يمكن تسوية جرد غير مكتمل.")

            variances = [item for item in items if item['difference_quantity'] != 0]
            if not variances:
                self.db_manager.execute_query("UPDATE StockCounts SET status = 'adjusted' WHERE id = ?", (count_id,), is_transaction_part=True)
                self.db_manager.commit_transaction()
                return True, "لا توجد فروقات لتسويتها."

            # إنشاء تسوية مجمعة للفروقات
            adj_type = 'increase' if variances[0]['difference_quantity'] > 0 else 'decrease' # تبسيط، قد تحتاج تسويتين
            adj_data = {
                'date': header['count_date'],
                'warehouse_id': header['warehouse_id'],
                'type': adj_type,
                'reason': 'inventory_count',
                'description': f"تسوية تلقائية ناتجة عن عملية الجرد رقم {count_id}",
                'items': [{'item_id': v['item_id'], 'adjustment_quantity': abs(v['difference_quantity']), 'notes': v.get('notes', '')} for v in variances]
            }
            adj_id, msg = self.create_adjustment(adj_data, user_id, is_part_of_larger_transaction=True)
            if not adj_id:
                raise Exception(msg)
            
            self.db_manager.execute_query("UPDATE StockCounts SET status = 'adjusted' WHERE id = ?", (count_id,), is_transaction_part=True)
            self.db_manager.commit_transaction()
            return True, f"تمت تسوية الفروقات بنجاح من خلال التسوية رقم {adj_id}."
        except Exception as e:
            self.db_manager.rollback_transaction()
            return False, f"فشل في معالجة فروقات الجرد: {e}"
        
    # أضف هذه الدالة داخل فئة InventoryManager في core/inventory_manager.py

    # أضف هذه الدالة داخل فئة InventoryManager في ملف core/inventory_manager.py

    def get_item_current_stock(self, item_id, warehouse_id):
        """
        تجلب رصيد الكمية الحالية لصنف معين في مخزن معين.
        """
        # إذا لم يتم تحديد المخزن، لا يمكن جلب الرصيد
        if warehouse_id is None:
            return 0.0
            
        query = "SELECT current_quantity FROM ItemWarehouseStock WHERE item_id = ? AND warehouse_id = ?"
        result = self.db_manager.execute_query(query, (item_id, warehouse_id), fetch_one=True)
        
        # إذا تم العثور على سجل للصنف في المخزن وكانت الكمية موجودة، قم بإرجاعها
        if result and result['current_quantity'] is not None:
            return float(result['current_quantity'])
        else:
            # إذا لم يكن للصنف أي رصيد في هذا المخزن، فإن الكمية هي صفر
            return 0.0

\
    def delete_adjustment(self, adjustment_id, user_id):
        """
        [النسخة النهائية والمصححة] حذف تسوية مخزنية مع إنشاء حركة عكسية صحيحة.
        """
        self.db_manager.begin_transaction()
        try:
            # الخطوة 1: جلب كل تفاصيل التسوية الأصلية قبل حذفها
            header, items = self.get_adjustment_details(adjustment_id)
            if not header:
                raise Exception("لم يتم العثور على التسوية المراد حذفها.")

            # الخطوة 2: المرور على كل صنف في التسوية وإنشاء حركة عكسية له
            for item in items:
                factor = self.item_manager.get_conversion_factor(item['item_id'], item['unit_of_measure_id'], is_transaction_part=True)
                quantity_base = item['quantity_in_selected_unit'] * factor

                # <<< هذا هو السطر الذي تم تصحيحه بالكامل >>>
                # إذا كانت التسوية "نقصان"، فالحركة العكسية هي "زيادة" (موجب)
                # إذا كانت التسوية "زيادة"، فالحركة العكسية هي "نقصان" (سالب)
                reversal_quantity_change = quantity_base if header['adjustment_type'] == 'decrease' else -quantity_base
                
                # تسجيل الحركة العكسية في المخزون
                self.record_inventory_transaction(
                    item_id=item['item_id'],
                    warehouse_id=header['warehouse_id'],
                    transaction_type='Adjustment Reversal',
                    quantity_change=reversal_quantity_change,
                    unit_cost=item.get('unit_cost', 0.0),
                    reference_document_type='InventoryAdjustment',
                    reference_document_id=adjustment_id,
                    transaction_date=datetime.now().strftime("%Y-%m-%d"),
                    notes=f"عكس التسوية رقم: {header['adjustment_number']}",
                    is_transaction_part=True
                )

            # الخطوة 3: الآن، قم بحذف سجل التسوية الأصلي
            self.db_manager.execute_query(
                "DELETE FROM InventoryAdjustments WHERE id = ?", 
                (adjustment_id,), 
                is_transaction_part=True
            )

            # الخطوة 4: تثبيت كل التغييرات
            self.db_manager.commit_transaction()
            
            self.activity_logger.log_activity(
                "STOCK_ADJUSTMENT_DELETED", 
                adjustment_id, 
                "InventoryAdjustments", 
                {'deleted_number': header['adjustment_number']}, 
                user_id
            )
            return True, "تم حذف التسوية وعكس تأثيرها على المخزون بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"CRITICAL adjustment delete error: {e}")
            return False, f"فشل حذف التسوية: {e}"