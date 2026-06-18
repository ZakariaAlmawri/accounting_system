# accounting_system/modules/sales/sales_manager.py
from core.db_manager import DBManager
from datetime import datetime,date
import traceback # لإضافة تتبع الخطأ الكامل
from modules.purchases.purchase_exceptions import ValidationError, DatabaseError, WorkflowError, PermissionError
from core.accounting_manager import AccountingManager
from core.inventory_manager import InventoryManager # <<< إضافة جديدة

import os
import jinja2
from weasyprint import HTML, CSS
from PyQt6.QtWidgets import QFileDialog
from core.session_manager import SessionManager
from core.activity_logger import ActivityLogger # <<< إضافة جديدة

# تعريف استثناءات مخصصة لتحسين معالجة الأخطاء
class SalesValidationError(Exception):
    pass

class SalesWorkflowError(Exception):
    pass
class SalesManager:
    def __init__(self):
        self.db_manager = DBManager()
        self.accounting_manager = AccountingManager(db_manager=self.db_manager)
        self.inventory_manager = InventoryManager(db_manager=self.db_manager)
        self.activity_logger = ActivityLogger() # <<< إضافة جديدة





    def _generate_document_pdf(self, template_name: str, context: dict, output_filename: str, page_size_override: str = None):
        """
        (النسخة النهائية والمبسطة) تولد PDF من قالب HTML.
        تعتمد على المتغيرات المحقونة في القالب للأنماط الديناميكية.
        """
        try:
            # 1. إعداد مسارات Jinja2
            project_root = os.path.abspath(os.path.dirname(__file__) + "/../../") # العودة للمجلد الجذر
            templates_path = os.path.join(project_root, 'templates')
            template_loader = jinja2.FileSystemLoader(searchpath=templates_path)
            template_env = jinja2.Environment(loader=template_loader)

            # 2. إضافة base_path إلى context (مهم جدًا)
            # هذا يسمح للقالب بالوصول لملفات CSS والصور
            context['base_path'] = f"file:///{project_root.replace('\\', '/')}"

            # 3. توليد الـ HTML
            template = template_env.get_template(template_name)
            rendered_html = template.render(context)

            # 4. إعداد مسار CSS الثابت
            static_css_path = os.path.join(project_root, 'static', 'css', 'style.css')
            
            # 5. إعداد WeasyPrint
            html = HTML(string=rendered_html, base_url=project_root) # base_url مهم للمسارات النسبية داخل الـ HTML

            # 6. إنشاء PDF
            output_dir = os.path.join(project_root, "Printed_Documents")
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(output_dir, output_filename)
            
            # لا حاجة لـ dynamic_css هنا بعد الآن لأنها في القالب
            html.write_pdf(output_path, stylesheets=[CSS(static_css_path)])
            
            return output_path, f"تم إنشاء ملف PDF بنجاح في: {os.path.abspath(output_path)}"
        
        except jinja2.TemplateNotFound:
            error_msg = f"خطأ فادح: لم يتم العثور على القالب '{template_name}' في المسار '{templates_path}'."
            traceback.print_exc()
            return None, error_msg
        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في إنشاء ملف الـ PDF: {e}"
        
    

    def generate_sales_return_pdf(self, return_id: int):
        """(جديدة) تجهز بيانات مرتجع المبيعات وتستدعي الدالة المساعدة لطباعته."""
        try:
            details = self.get_sales_return_details(return_id)
            if not details or not details['header']:
                return None, f"لم يتم العثور على تفاصيل المرتجع بالمعرف: {return_id}."
            
            header = details['header']
            items = details['items']
            
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}

            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
            else:
                print_settings['company_logo_path_url'] = None

        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في جلب بيانات مرتجع المبيعات: {e}"

        items_for_template = []
        if items:
            for item_dict in items:
                item_dict['quantity'] = item_dict.get('quantity_returned', 0)
                item_dict['description'] = item_dict.get('item_name', '')
                item_dict['discount_amount'] = 0 # افترض عدم وجود خصم على مستوى البند في المرتجع
                item_dict['tax_amount'] = 0 # افترض عدم وجود ضريبة على مستوى البند في المرتجع
                items_for_template.append(item_dict)

        context = {
            "doc": {
                "title": "إشعار دائن (مرتجع مبيعات)",
                "number": header.get('return_number'),
                "date": header.get('return_date'),
                "total_amount": header.get('total_amount', 0.0),
                "subtotal_amount": header.get('total_amount', 0.0), # في حالة عدم وجود خصم/ضريبة على مستوى الرأس
                "discount_amount": 0.0,
                "tax_amount": 0.0,
                "sales_order_number": header.get('invoice_number') # استخدام الحقل كمرجع للفاتورة
            },
            "items": items_for_template,
            "customer": {
                'name': header.get('customer_name', ''),
                'address': '', 
                'phone': ''
            },
            "print_settings": print_settings
        }
        
        safe_filename = f"Sales_Return_{str(header.get('return_number')).replace('/', '_')}.pdf"
        return self._generate_document_pdf("document_template.html", context, safe_filename)

        


    def generate_invoice_pdf(self, invoice_id: int, user_id: int):
        """(النسخة النهائية) تجهز بيانات الفاتورة وتستدعي الدالة المساعدة لطباعتها."""
        try:
            header, items = self.get_sales_invoice_details(invoice_id)
            if not header: return None, f"لم يتم العثور على الفاتورة بالمعرف: {invoice_id}."
            
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}

            # معالجة مسار الشعار
            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
            else:
                print_settings['company_logo_path_url'] = None

        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في جلب بيانات الفاتورة: {e}"

        # تجهيز قاموس البيانات (Context) للقالب
        context = {
            "doc": {
                "title": "فاتورة مبيعات",
                "number": header.get('invoice_number'),
                "date": header.get('invoice_date'),
                "due_date": header.get('due_date'),
                "subtotal_amount": header.get('subtotal_amount', 0.0),
                "discount_amount": header.get('discount_amount', 0.0),
                "tax_amount": header.get('tax_amount', 0.0),
                "total_amount": header.get('total_amount', 0.0),
                "sales_order_number": header.get('sales_order_number')
            },
            "items": [dict(item) for item in items] if items else [],
            "customer": {
                'name': header.get('customer_name', ''), 
                'address': header.get('customer_address', ''), # افترض أن هذا الحقل يتم جلبه
                'phone': header.get('customer_phone', '') # افترض أن هذا الحقل يتم جلبه
            },
            "print_settings": print_settings
        }
        
        safe_filename = f"Invoice_{str(header['invoice_number']).replace('/', '_')}.pdf"
        return self._generate_document_pdf("document_template.html", context, safe_filename)

    # >>>>> أضف هذه الدالة الجديدة بالكامل إلى الكلاس <<<<<<
        
    def generate_quotation_pdf(self, quotation_id: int, user_id: int):
        """(النسخة النهائية) تجهز بيانات عرض السعر وتستدعي الدالة المساعدة لطباعته."""
        if not SessionManager.has_permission('sales.quotations.view'):
            return None, "ليس لديك صلاحية لطباعة عروض الأسعار."
        try:
            header, items = self.get_sales_quotation_details(quotation_id)
            if not header: return None, f"لم يتم العثور على عرض السعر بالمعرف: {quotation_id}."
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}

            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
            else:
                print_settings['company_logo_path_url'] = None

        except Exception as e:
            traceback.print_exc(); return None, f"فشل في جلب بيانات عرض السعر: {e}"

       # في ملف sales_manager.py داخل دالة generate_quotation_pdf
        context = {
            "doc": {
                "title": "عرض سعر", "number": header['quotation_number'], "date": header['quotation_date'],
                "expiry_date": header.get('expiry_date'), "total_amount": header['total_amount'],
                "subtotal_amount": sum(float(i.get('price_in_selected_unit', 0)) * float(i.get('quantity_in_selected_unit', 0)) for i in items),
                "discount_amount": sum(float(i.get('discount_amount', 0)) for i in items),
                "tax_amount": sum(float(i.get('tax_amount', 0)) for i in items),
                "show_landed_cost": False  # <<< هذا هو السطر الجديد والمهم
            },
            "items": [dict(item) for item in items] if items else [],
            "customer": {'name': header.get('customer_name', ''), 'address': '', 'phone': ''},
            "print_settings": print_settings
        }
        
        safe_filename = f"Quotation_{str(header['quotation_number']).replace('/', '_')}.pdf"
        return self._generate_document_pdf("document_template.html", context, safe_filename)
        

    



    def generate_delivery_note_pdf(self, dn_id: int, user_id: int):
        """(النسخة المصححة) تجهز بيانات مذكرة التسليم وتستدعي الدالة المساعدة لطباعتها."""
        if not SessionManager.has_permission('sales.deliverynotes.view'):
            return None, "ليس لديك صلاحية لطباعة مذكرات التسليم."
        try:
            header, items = self.get_delivery_note_details(dn_id)
            if not header: return None, f"لم يتم العثور على مذكرة التسليم بالمعرف: {dn_id}."
            
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}

            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
            else:
                print_settings['company_logo_path_url'] = None

        except Exception as e:
            traceback.print_exc(); return None, f"فشل في جلب بيانات مذكرة التسليم: {e}"

        # تجهيز البنود للقالب (توحيد الأسماء لتناسب القالب document_template.html)
        items_for_template = []
        if items:
            for item in items:
                item_dict = dict(item)
                item_dict['description'] = item_dict.get('item_name', '')
                
                # --- التعديل هنا: تعيين المفاتيح التي يتوقعها القالب ---
                # القالب يتوقع: quantity_in_selected_unit و price_in_selected_unit
                
                # 1. تعيين الكمية (استخدام الكمية المشحونة بالوحدة المختارة)
                qty = float(item_dict.get('quantity_shipped_in_selected_unit', item_dict.get('quantity_shipped', 0)))
                item_dict['quantity_in_selected_unit'] = qty
                
                # 2. تعيين السعر (لأغراض العرض فقط في القالب)
                price = float(item_dict.get('unit_price', 0))
                item_dict['price_in_selected_unit'] = price
                
                # 3. حساب الإجمالي (للعرض فقط)
                item_dict['total_line_amount'] = qty * price
                
                items_for_template.append(item_dict)

        context = {
            "doc": {
                "title": "مذكرة تسليم",
                "number": header.get('delivery_note_number'), 
                "date": header.get('ship_date'),
                "sales_order_number": header.get('sales_order_number'), 
                "warehouse_name": header.get('warehouse_name'),
                "total_amount": 0.0, # مذكرة التسليم لا تحتوي على قيمة مالية إجمالية رسمية
                "show_landed_cost": False
            },
            "items": items_for_template,
            "customer": {
                'name': header.get('customer_name', ''), 
                'address': header.get('shipping_details', ''), 
                'phone': ''
            },
            "print_settings": print_settings
        }
        
        safe_filename = f"DeliveryNote_{str(header.get('delivery_note_number')).replace('/', '_')}.pdf"
        return self._generate_document_pdf("document_template.html", context, safe_filename)
    
    def _get_arabic_text(self, text):
        """دالة مساعدة لتحويل النص العربي ليكون متوافقاً مع reportlab."""
        import arabic_reshaper
        from bidi.algorithm import get_display
        if not text: return ""
        reshaped_text = arabic_reshaper.reshape(str(text))
        return get_display(reshaped_text)

    
    def get_total_sales_today(self) -> float:
        """
        جلب إجمالي قيمة فواتير المبيعات الموافق عليها لليوم الحالي.
        """
        today_date_str = date.today().strftime('%Y-%m-%d')
        query = """
            SELECT SUM(total_amount) 
            FROM SalesInvoices
            WHERE DATE(invoice_date) = ? 
            AND status = 'POS_Completed'; 
        """
        result = self.db_manager.execute_query(query, (today_date_str,), fetch_one=True)
        return float(result[0]) if result and result[0] is not None else 0.0
   
    def get_active_items_for_so(self): # يمكن استخدامها لعروض الأسعار أيضاً
        query = """
            SELECT i.id, i.item_code, i.name_ar, i.description, i.default_sale_price, 
                   i.base_unit_of_measure_id, uom.name as unit_name,
                   i.item_type, i.inventory_account_id, i.cogs_account_id, i.revenue_account_id
            FROM Items i
            JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.is_active = 1 AND (i.item_type = 'Stockable' OR i.item_type = 'Service' OR i.item_type = 'Non-Stockable')
            ORDER BY i.item_code
        """
        items = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in items] if items else []
    
    # accounting_system/modules/sales/sales_manager.py

    def _generate_sequential_number(self, table_name: str, column_name: str, prefix: str) -> str:
        """
        (دالة مساعدة جديدة)
        تنشئ رقماً تسلسلياً جديداً بناءً على أعلى رقم موجود في الجدول.
        مثال: إذا كان أعلى رقم هو SQ-10، ستعيد الدالة SQ-11.
        """
        try:
            # استعلام SQL لاستخراج الجزء الرقمي فقط من الحقل وتحويله إلى عدد صحيح لإيجاد القيمة القصوى
            # هذا الاستعلام قوي ويتعامل مع حالات مثل 'SQ-1' و 'SQ-10' بشكل صحيح
            query = f"""
                SELECT MAX(CAST(SUBSTR({column_name}, LENGTH('{prefix}') + 2) AS INTEGER)) 
                FROM {table_name} 
                WHERE {column_name} LIKE ?
            """
            
            # % يستخدم للبحث عن أي تسلسل بعد البادئة والواصلة
            like_pattern = f"{prefix}-%"
            
            max_id_row = self.db_manager.execute_query(query, (like_pattern,), fetch_one=True)
            
            max_id = 0
            if max_id_row and max_id_row[0] is not None:
                max_id = max_id_row[0]
            
            next_id = max_id + 1
            return f"{prefix}-{next_id}"

        except Exception as e:
            print(f"Error generating sequential number for prefix {prefix}: {e}")
            # في حالة حدوث خطأ، يتم إنشاء رقم فريد باستخدام الوقت لتجنب التوقف الكامل
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            return f"{prefix}-{timestamp}-ERR"

    

    def get_active_warehouses_for_selection(self):
        query = "SELECT id, name FROM Warehouses WHERE is_active = 1 ORDER BY name"
        warehouses = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in warehouses] if warehouses else []

    def get_currencies_for_selection(self):
        query = "SELECT id, currency_code, currency_name FROM Currencies ORDER BY currency_code"
        return self.db_manager.execute_query(query, fetch_all=True)
    
    
    def get_currencies_for_selection(self):
        """
        جلب العملات للاستخدام في القوائم المنسدلة.
        """
        query = """
            SELECT id, currency_name as name
            FROM Currencies
            WHERE is_active = 1
            ORDER BY currency_name
        """
        currencies = self.db_manager.execute_query(query, fetch_all=True)
        # التأكد من أن النتيجة هي قائمة، حتى لو كانت فارغة أو None
        return [dict(row) for row in currencies] if currencies else []

    def get_payment_terms_for_selection(self):
        """
        جلب شروط الدفع للاستخدام في القوائم المنسدلة.
        """
        query = """
            SELECT id, name
            FROM PaymentTerms
            ORDER BY name
        """
        payment_terms = self.db_manager.execute_query(query, fetch_all=True)
        # التأكد من أن النتيجة هي قائمة، حتى لو كانت فارغة أو None
        return [dict(row) for row in payment_terms] if payment_terms else []
    
    def _get_item_cost(self, item_id, warehouse_id, is_transaction_part=False):
        """
        (دالة مساعدة جديدة)
        تجلب تكلفة الصنف الحالية من المخزن المحدد.
        """
        cost_row = self.db_manager.execute_query(
            "SELECT average_cost FROM ItemWarehouseStock WHERE item_id = ? AND warehouse_id = ?",
            (item_id, warehouse_id), fetch_one=True, is_transaction_part=is_transaction_part
        )
        # إذا لم تكن هناك تكلفة متوسطة، يمكن استخدام آخر تكلفة شراء كخيار احتياطي
        return float(cost_row['average_cost']) if cost_row and cost_row['average_cost'] is not None else 0.0


    def generate_so_number(self):
        """(مُعدل) إنشاء رقم أمر بيع تسلسلي جديد."""
        return self._generate_sequential_number("SalesOrders", "order_number", "SO")


    def add_sales_order(self, so_header_data, so_items_data, user_id):
        """
        (مُعدلة لدعم الوحدات المتعددة)
        إضافة أمر بيع جديد.
        """
        if not so_header_data or not so_items_data:
            return None, "بيانات رأس أمر البيع أو البنود مفقودة."

        if not so_header_data.get("order_number"):
            print("DEBUG: order_number is missing in so_header_data for add_sales_order. Generating one now.")
            so_header_data["order_number"] = self.generate_so_number()
            if not so_header_data["order_number"]:
                 return None, "فشل في توليد رقم أمر البيع."

        print(f"DEBUG: Attempting to add Sales Order. Header: {so_header_data}")
        try:
            self.db_manager.begin_transaction()
            header_query = """
                INSERT INTO SalesOrders (
                    order_number, customer_id, warehouse_id, order_date, expected_ship_date,
                    currency_id, total_amount, status,
                    shipping_address_street, shipping_address_city, shipping_address_country,
                    notes, created_by_user_id, sales_quotation_id
                ) VALUES (
                    :order_number, :customer_id, :warehouse_id, :order_date, :expected_ship_date,
                    :currency_id, :total_amount, :status,
                    :shipping_address_street, :shipping_address_city, :shipping_address_country,
                    :notes, :created_by_user_id, :sales_quotation_id
                )
            """
            so_header_data['created_by_user_id'] = user_id
            so_header_data.setdefault('status', 'Draft')
            so_header_data.setdefault('shipping_address_street', None)
            so_header_data.setdefault('shipping_address_city', None)
            so_header_data.setdefault('shipping_address_country', None)
            so_header_data.setdefault('expected_ship_date', None)
            so_header_data.setdefault('sales_quotation_id', None) # للربط بعرض السعر

            # التأكد من وجود warehouse_id
            if 'warehouse_id' not in so_header_data or so_header_data['warehouse_id'] is None:
                 raise SalesValidationError("يجب تحديد مخزن الصرف في رأس أمر البيع.")


            so_id = self.db_manager.execute_query(header_query, so_header_data, is_transaction_part=True)
            if not so_id:
                self.db_manager.rollback_transaction()
                raise DatabaseError("فشل في إضافة رأس أمر البيع (لم يتم إرجاع ID).")

            print(f"DEBUG: Sales Order header inserted with ID: {so_id}")

            # --- تعديل استعلام البنود ---
            item_query = """
                INSERT INTO SalesOrderItems (
                    sales_order_id, item_id, description,
                    unit_of_measure_id, quantity_ordered_in_selected_unit, price_in_selected_unit, quantity_ordered_in_base_unit,
                    discount_percentage, discount_amount, tax_rate, tax_amount,
                    total_line_amount
                ) VALUES (
                    :sales_order_id, :item_id, :description,
                    :unit_of_measure_id, :quantity_ordered_in_selected_unit, :price_in_selected_unit, :quantity_ordered_in_base_unit,
                    :discount_percentage, :discount_amount, :tax_rate, :tax_amount,
                    :total_line_amount
                )
            """
            for item_data in so_items_data:
                item_data['sales_order_id'] = so_id

                # --- حساب الكمية بالوحدة الأساسية ---
                conversion_factor = self._get_conversion_factor(
                    item_data['item_id'],
                    item_data['unit_of_measure_id'],
                    is_transaction_part=True
                )
                item_data['quantity_ordered_in_base_unit'] = float(item_data['quantity_ordered_in_selected_unit']) * conversion_factor
                # --- نهاية الحساب ---

                # التأكد من وجود القيم الافتراضية للحقول الرقمية الأخرى
                item_data.setdefault('discount_percentage', 0.0)
                item_data.setdefault('discount_amount', 0.0)
                item_data.setdefault('tax_rate', 0.0)
                item_data.setdefault('tax_amount', 0.0)

                # التحقق من المفاتيح المطلوبة (مثل الكود الأصلي لكن للحقول الجديدة)
                required_item_keys = ["item_id", "description", "unit_of_measure_id",
                                      "quantity_ordered_in_selected_unit", "price_in_selected_unit",
                                      "quantity_ordered_in_base_unit", "discount_percentage", "discount_amount",
                                      "tax_rate", "tax_amount", "total_line_amount"]
                for item_key in required_item_keys:
                    if item_key not in item_data:
                         # التعامل مع القيم الافتراضية الممكنة
                         if item_key in ["discount_percentage", "discount_amount", "tax_rate", "tax_amount"]:
                              item_data[item_key] = 0.0
                         else:
                              raise KeyError(f"المفتاح المطلوب '{item_key}' غير موجود في item_data للبند {item_data.get('item_id')}.")

                if not self.db_manager.execute_query(item_query, item_data, is_transaction_part=True):
                    raise DatabaseError(f"فشل في إضافة بند الصنف لأمر البيع: {item_data.get('item_id')}")

            self.db_manager.commit_transaction()
            details = {'number': so_header_data.get('order_number'), 'customer_id': so_header_data.get('customer_id')}
            self.activity_logger.log_activity("SO_CREATED", so_id, "SalesOrders", details, user_id)

            return so_id, f"تم إنشاء أمر البيع رقم {so_header_data.get('order_number')} بنجاح."

        except (SalesValidationError, DatabaseError, KeyError) as e: # التقاط أخطاء محددة
            self.db_manager.rollback_transaction()
            print(f"ERROR in add_sales_order: {e}")
            # traceback.print_exc() # يمكن إضافته للتشخيص المفصل
            return None, f"فشل في إنشاء أمر البيع: {e}"
        except Exception as e_gen: # التقاط أي أخطاء أخرى غير متوقعة
            self.db_manager.rollback_transaction()
            print(f"UNEXPECTED ERROR in add_sales_order: {e_gen}")
            traceback.print_exc()
            return None, f"فشل في إنشاء أمر البيع بسبب خطأ غير متوقع: {e_gen}"
        
    def get_all_sales_orders_summary(self, filters: dict = None):
        """
        (دالة مُعدلة)
        تجلب ملخص بيانات أوامر البيع بناءً على الفلاتر.
        """
        query_parts = ["""
            SELECT
                so.id, so.order_number, c.full_name_company as customer_name,
                so.order_date, so.total_amount, curr.currency_code, so.status,
                so.customer_id, so.currency_id,
                so.warehouse_id, w.name as warehouse_name
            FROM SalesOrders so
            LEFT JOIN Customers c ON so.customer_id = c.id
            LEFT JOIN Currencies curr ON so.currency_id = curr.id
            LEFT JOIN Warehouses w ON so.warehouse_id = w.id
            WHERE 1=1
        """]
        params = {}
        if filters:
            if filters.get('start_date'):
                query_parts.append("AND so.order_date >= :start_date")
                params['start_date'] = filters['start_date']
            if filters.get('end_date'):
                query_parts.append("AND so.order_date <= :end_date")
                params['end_date'] = filters['end_date']
            if filters.get('customer_id'):
                query_parts.append("AND so.customer_id = :customer_id")
                params['customer_id'] = filters['customer_id']
            if filters.get('warehouse_id'):
                query_parts.append("AND so.warehouse_id = :warehouse_id")
                params['warehouse_id'] = filters['warehouse_id']
            if filters.get('status'):
                query_parts.append("AND so.status = :status")
                params['status'] = filters['status']
                
        query_parts.append("ORDER BY so.order_date DESC, so.id DESC")
        final_query = " ".join(query_parts)
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []

    def get_sales_order_details(self, so_id):
        """
        (مُعدلة لدعم الوحدات المتعددة)
        جلب تفاصيل أمر بيع محدد.
        """
        header_query = """
            SELECT so.*, c.full_name_company as customer_name, curr.currency_code, w.name as warehouse_name
            FROM SalesOrders so
            LEFT JOIN Customers c ON so.customer_id = c.id
            LEFT JOIN Currencies curr ON so.currency_id = curr.id
            LEFT JOIN Warehouses w ON so.warehouse_id = w.id
            WHERE so.id = ?
        """
        header = self.db_manager.execute_query(header_query, (so_id,), fetch_one=True)
        if not header: return None, None

        # --- تعديل استعلام البنود لجلب الحقول الجديدة ---
        items_query = """
            SELECT
                soi.*, i.item_code, i.name_ar as item_name,
                uom.name as unit_name, -- اسم الوحدة المختارة
                i.item_type, i.inventory_account_id, i.cogs_account_id, i.revenue_account_id,
                -- جلب الحقول الجديدة المتعلقة بالوحدات
                soi.unit_of_measure_id,
                soi.quantity_ordered_in_selected_unit,
                soi.price_in_selected_unit,
                soi.quantity_ordered_in_base_unit,
                soi.quantity_shipped_in_base_unit -- تأكد من جلب الكمية المشحونة بالوحدة الأساسية
            FROM SalesOrderItems soi
            JOIN Items i ON soi.item_id = i.id
            JOIN UnitOfMeasures uom ON soi.unit_of_measure_id = uom.id -- الربط بالوحدة المختارة
            WHERE soi.sales_order_id = ?
        """
        items = self.db_manager.execute_query(items_query, (so_id,), fetch_all=True)
        return dict(header) if header else None, [dict(item) for item in items] if items else []
    
    def get_unbilled_delivered_items_for_so(self, so_id):
        """
        (النسخة المصححة - Multi-UoM)
        تجلب بنود أمر البيع التي تم تسليمها ولم تتم فوترتها بعد، مع بيانات الوحدة المختارة.
        """
        query = """
            SELECT
                soi.id,
                soi.item_id,
                i.item_code,
                soi.description,
                i.name_ar,
                soi.unit_of_measure_id,      -- الوحدة المختارة في أمر البيع
                uom.name as unit_name,
                soi.price_in_selected_unit as unit_price, -- السعر بالوحدة المختارة
                soi.discount_percentage,
                soi.tax_rate,
                dn.warehouse_id,
                w.name as warehouse_name,
                SUM(dni.quantity_shipped_in_selected_unit) as total_shipped_from_warehouse -- الكمية المشحونة بالوحدة المختارة
            FROM SalesOrderItems soi
            JOIN Items i ON soi.item_id = i.id
            JOIN UnitOfMeasures uom ON soi.unit_of_measure_id = uom.id
            -- الربط بمذكرات التسليم وبنودها
            JOIN DeliveryNotes dn ON dn.sales_order_id = soi.sales_order_id
            JOIN DeliveryNoteItems dni ON dni.delivery_note_id = dn.id AND dni.sales_order_item_id = soi.id
            JOIN Warehouses w ON dn.warehouse_id = w.id
            WHERE
                soi.sales_order_id = ?
                AND dn.status != 'Cancelled'
            GROUP BY
                soi.id, dn.warehouse_id
            HAVING
                SUM(dni.quantity_shipped_in_selected_unit) > (
                    SELECT COALESCE(SUM(sii.quantity_in_selected_unit), 0)
                    FROM SalesInvoiceItems sii
                    JOIN SalesInvoices si ON sii.sales_invoice_id = si.id
                    WHERE sii.sales_order_item_id = soi.id AND si.status != 'Cancelled' AND sii.warehouse_id = dn.warehouse_id
                )
        """
        items_with_quantities = self.db_manager.execute_query(query, (so_id,), fetch_all=True)

        items_to_invoice = []
        if not items_with_quantities:
            return []

        for item in items_with_quantities:
            item_dict = dict(item)
            
            # حساب الكمية المفوترة سابقا بالوحدة المختارة
            invoiced_qty_query = """
                SELECT COALESCE(SUM(sii.quantity_in_selected_unit), 0)
                FROM SalesInvoiceItems sii
                JOIN SalesInvoices si ON sii.sales_invoice_id = si.id
                WHERE sii.sales_order_item_id = ? AND si.status != 'Cancelled' AND sii.warehouse_id = ?
            """
            total_invoiced = self.db_manager.execute_query(invoiced_qty_query, (item_dict['id'], item_dict['warehouse_id']), fetch_one=True)[0]
            
            quantity_to_invoice = float(item_dict['total_shipped_from_warehouse']) - float(total_invoiced)

            if quantity_to_invoice > 0.001:
                item_dict['quantity_ordered'] = quantity_to_invoice # الكمية المقترحة للفوترة (بالوحدة المختارة)
                
                # إعادة حساب الإجماليات
                gross_line = quantity_to_invoice * float(item_dict['unit_price'])
                discount_amount = gross_line * (float(item_dict.get('discount_percentage', 0)) / 100.0)
                net_after_discount = gross_line - discount_amount
                tax_amount = net_after_discount * (float(item_dict.get('tax_rate', 0)) / 100.0)
                item_dict['discount_amount'] = discount_amount
                item_dict['tax_amount'] = tax_amount
                item_dict['total_line_amount'] = net_after_discount + tax_amount
                
                items_to_invoice.append(item_dict)

        return items_to_invoice

    def update_sales_order(self, so_id, so_header_data, so_items_data, user_id):
        """
        (مُعدلة لدعم الوحدات المتعددة)
        تحديث أمر بيع موجود.
        """
        if not so_header_data or not so_items_data:
            return None, "بيانات رأس أمر البيع أو البنود مفقودة للتحديث."

        current_so_status_row = self.db_manager.execute_query("SELECT status FROM SalesOrders WHERE id = ?", (so_id,), fetch_one=True)
        if not current_so_status_row: return None, "أمر البيع غير موجود."
        current_status = current_so_status_row['status']
        if current_status != 'Draft':
            return None, f"لا يمكن تعديل أمر بيع في حالة '{current_status}'. التعديل مسموح فقط للمسودات."

        try:
            self.db_manager.begin_transaction()

            # إعادة حساب الإجمالي الكلي من البنود الجديدة
            calculated_total_amount = sum(float(item.get('total_line_amount', 0.0)) for item in so_items_data)
            so_header_data['total_amount'] = round(calculated_total_amount, 2)
            so_header_data['so_id'] = so_id
            # so_header_data['status'] = 'Draft' # التأكد من بقاء الحالة مسودة

            header_update_query = """
                UPDATE SalesOrders SET
                    customer_id = :customer_id, warehouse_id = :warehouse_id, order_date = :order_date,
                    expected_ship_date = :expected_ship_date, currency_id = :currency_id,
                    total_amount = :total_amount, shipping_address_street = :shipping_address_street,
                    shipping_address_city = :shipping_address_city,
                    shipping_address_country = :shipping_address_country,
                    notes = :notes, updated_at = CURRENT_TIMESTAMP
                WHERE id = :so_id AND status = 'Draft'
            """
            # التأكد من وجود القيم الافتراضية للحقول الاختيارية
            so_header_data.setdefault('shipping_address_street', None)
            so_header_data.setdefault('shipping_address_city', None)
            so_header_data.setdefault('shipping_address_country', None)
            so_header_data.setdefault('expected_ship_date', None)
            so_header_data.setdefault('notes', None)

             # التأكد من وجود warehouse_id
            if 'warehouse_id' not in so_header_data or so_header_data['warehouse_id'] is None:
                 raise SalesValidationError("يجب تحديد مخزن الصرف في رأس أمر البيع.")

            rows_affected = self.db_manager.execute_query(header_update_query, so_header_data, is_transaction_part=True)
            # لا نتحقق من rows_affected هنا لأننا تحققنا من الحالة 'Draft' مسبقًا

            # حذف البنود القديمة
            delete_items_query = "DELETE FROM SalesOrderItems WHERE sales_order_id = ?"
            self.db_manager.execute_query(delete_items_query, (so_id,), is_transaction_part=True)

            # إضافة البنود الجديدة (مع حساب الكمية الأساسية)
            item_insert_query = """
                INSERT INTO SalesOrderItems (
                    sales_order_id, item_id, description,
                    unit_of_measure_id, quantity_ordered_in_selected_unit, price_in_selected_unit, quantity_ordered_in_base_unit,
                    discount_percentage, discount_amount, tax_rate, tax_amount,
                    total_line_amount
                ) VALUES (
                    :sales_order_id, :item_id, :description,
                    :unit_of_measure_id, :quantity_ordered_in_selected_unit, :price_in_selected_unit, :quantity_ordered_in_base_unit,
                    :discount_percentage, :discount_amount, :tax_rate, :tax_amount,
                    :total_line_amount
                )
            """
            for item_data in so_items_data:
                item_data['sales_order_id'] = so_id

                # --- حساب الكمية بالوحدة الأساسية ---
                conversion_factor = self._get_conversion_factor(
                    item_data['item_id'],
                    item_data['unit_of_measure_id'],
                    is_transaction_part=True
                )
                item_data['quantity_ordered_in_base_unit'] = float(item_data['quantity_ordered_in_selected_unit']) * conversion_factor
                # --- نهاية الحساب ---

                # التأكد من وجود القيم الافتراضية
                item_data.setdefault('discount_percentage', 0.0)
                item_data.setdefault('discount_amount', 0.0)
                item_data.setdefault('tax_rate', 0.0)
                item_data.setdefault('tax_amount', 0.0)

                # التحقق من المفاتيح المطلوبة
                required_item_keys = ["item_id", "description", "unit_of_measure_id",
                                      "quantity_ordered_in_selected_unit", "price_in_selected_unit",
                                      "quantity_ordered_in_base_unit", "discount_percentage", "discount_amount",
                                      "tax_rate", "tax_amount", "total_line_amount"]
                for item_key in required_item_keys:
                     if item_key not in item_data:
                         # التعامل مع القيم الافتراضية الممكنة
                         if item_key in ["discount_percentage", "discount_amount", "tax_rate", "tax_amount"]:
                              item_data[item_key] = 0.0
                         else:
                              raise KeyError(f"المفتاح المطلوب '{item_key}' غير موجود في item_data للبند {item_data.get('item_id')}.")


                if not self.db_manager.execute_query(item_insert_query, item_data, is_transaction_part=True):
                    raise DatabaseError(f"فشل في إضافة بند الصنف المحدث لأمر البيع: {item_data.get('item_id')}")

            self.db_manager.commit_transaction()
            order_number_display = so_header_data.get('order_number', f"ID: {so_id}")
            # تسجيل النشاط (اختياري)
            self.activity_logger.log_activity("SO_UPDATED", so_id, "SalesOrders", user_id=user_id)
            return so_id, f"تم تحديث أمر البيع رقم {order_number_display} بنجاح."

        except (SalesValidationError, DatabaseError, KeyError) as e: # التقاط أخطاء محددة
            self.db_manager.rollback_transaction()
            print(f"ERROR in update_sales_order: {e}")
            # traceback.print_exc() # يمكن إضافته للتشخيص المفصل
            return None, f"فشل في تحديث أمر البيع: {e}"
        except Exception as e_gen: # التقاط أي أخطاء أخرى غير متوقعة
            self.db_manager.rollback_transaction()
            print(f"UNEXPECTED ERROR in update_sales_order: {e_gen}")
            traceback.print_exc()
            return None, f"فشل في تحديث أمر البيع بسبب خطأ غير متوقع: {e_gen}"
        
    def confirm_sales_order(self, so_id, user_id):
        # ... (الكود الحالي بدون تغيير جوهري، مع الأخذ في الاعتبار أن حجز المخزون لا يزال قيد التطوير) ...
        so_details = self.db_manager.execute_query("SELECT status FROM SalesOrders WHERE id = ?", (so_id,), fetch_one=True)
        if not so_details: return False, "أمر البيع غير موجود."
        if so_details['status'] != 'Draft': return False, f"لا يمكن تأكيد أمر بيع في حالة '{so_details['status']}'."
        
        query = "UPDATE SalesOrders SET status = 'Confirmed' WHERE id = ?"
        params = (so_id,)
        try:
            self.db_manager.execute_query(query, params)
            #  هنا يمكن إضافة منطق حجز المخزون في ItemWarehouseStock أو InventoryTransactions
            #  وتحديث كمية 'stock_reserved' في SalesOrderItems
            self.activity_logger.log_activity("SO_CONFIRMED", so_id, "SalesOrders", user_id=user_id)
            return True, "تم تأكيد أمر البيع بنجاح."
        except Exception as e:
            print(f"Error confirming SO {so_id}: {e}")
            return False, "فشل في تأكيد أمر البيع."


    def cancel_sales_order(self, so_id, user_id):
        # ... (الكود الحالي بدون تغيير جوهري، مع الأخذ في الاعتبار إلغاء حجز المخزون إذا تم تنفيذه) ...
        so_details = self.db_manager.execute_query("SELECT status FROM SalesOrders WHERE id = ?", (so_id,), fetch_one=True)
        if not so_details: return False, "أمر البيع غير موجود."
        allowed_statuses_for_cancel = ['Draft', 'Confirmed']
        if so_details['status'] not in allowed_statuses_for_cancel:
            return False, f"لا يمكن إلغاء أمر بيع في حالة '{so_details['status']}'."
        
        query = "UPDATE SalesOrders SET status = 'Cancelled' WHERE id = ?"
        params = (so_id,)
        try:
            self.db_manager.execute_query(query, params)
            #  إذا كان هناك حجز للمخزون، يجب عكسه هنا
            return True, "تم إلغاء أمر البيع بنجاح."
        except Exception as e:
            print(f"Error cancelling SO {so_id}: {e}")
            return False, "فشل في إلغاء أمر البيع."

    # --- دوال فواتير المبيعات (إضافة جديدة) ---
    def get_confirmed_unbilled_sales_orders(self):
        """
        (النسخة المصححة)
        يجلب أوامر البيع الجاهزة للفوترة.
        يشمل الأوامر المؤكدة، والتي تم شحنها جزئياً أو كلياً، والتي لم تتحول إلى فاتورة بعد.
        """
        query = """
            SELECT DISTINCT
                so.id, so.order_number, c.full_name_company as customer_name,
                so.order_date, so.total_amount, curr.currency_code, so.status
            FROM SalesOrders so
            JOIN Customers c ON so.customer_id = c.id
            JOIN Currencies curr ON so.currency_id = curr.id
            WHERE 
                so.status IN ('Confirmed', 'Partially Shipped', 'Fully Shipped')
                AND so.status != 'Invoiced' 
                AND so.status != 'Cancelled'
                AND NOT EXISTS (
                    SELECT 1 FROM SalesInvoices si 
                    WHERE si.sales_order_id = so.id AND si.status != 'Cancelled'
                )
            ORDER BY so.order_date DESC, so.id DESC
        """
        sales_orders = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in sales_orders] if sales_orders else []
    
    def generate_invoice_number(self):
        """(مُعدل) إنشاء رقم فاتورة مبيعات تسلسلي جديد."""
        return self._generate_sequential_number("SalesInvoices", "invoice_number", "INV")


    def create_invoice_from_so(self, so_id, invoice_date_str, due_date_str, notes, user_id):
        """
        (النسخة النهائية والمعدلة)
        إنشاء فاتورة من أمر بيع بناءً على الكميات المسلمة وغير المفوترة.
        """
        try:
            so_header, _ = self.get_sales_order_details(so_id)
            so_items_to_invoice = self.get_unbilled_delivered_items_for_so(so_id)

            if not so_header:
                return None, "لم يتم العثور на أمر البيع."
            if not so_items_to_invoice:
                return None, "لا توجد كميات مسلمة وغير مفوترة لإنشاء فاتورة لها."
                
            # --- بداية الجزء المُعدل ---
            # التحقق من وجود مخزن في رأس أمر البيع
            source_warehouse_id = so_header.get('warehouse_id')
            if not source_warehouse_id:
                return None, "أمر البيع المصدر لا يحتوي على مخزن محدد ولا يمكن إنشاء فاتورة منه."

            # حقن معرف المخزن من رأس أمر البيع في كل بند سيتم فوترته
            for item in so_items_to_invoice:
                item['warehouse_id'] = source_warehouse_id
            # --- نهاية الجزء المُعدل ---

            # حساب الإجماليات بناءً على البنود الجديدة
            total_amount = sum(float(item.get('total_line_amount', 0)) for item in so_items_to_invoice)
            subtotal_amount = sum(float(item.get('quantity_ordered', 0)) * float(item.get('unit_price', 0)) for item in so_items_to_invoice)
            discount_amount = sum(float(item.get('discount_amount', 0)) for item in so_items_to_invoice)
            tax_amount = sum(float(item.get('tax_amount', 0)) for item in so_items_to_invoice)

            # تجهيز رأس الفاتورة
            # لاحظ أننا نمرر warehouse_id الخاص برأس أمر البيع هنا أيضًا
            # على الرغم من أن _add_sales_invoice_entry لم يعد يستخدمه للرأس،
            # لكن من الجيد إبقائه متسقًا في حال احتجناه مستقبلاً.
            invoice_header_data = {
                'invoice_number': self.generate_invoice_number(),
                'customer_id': so_header['customer_id'],
                'sales_order_id': so_id,
                'warehouse_id': source_warehouse_id, # تمرير المخزن
                'invoice_date': invoice_date_str,
                'due_date': due_date_str,
                'currency_id': so_header['currency_id'],
                'subtotal_amount': subtotal_amount,
                'discount_amount': discount_amount,
                'tax_amount': tax_amount,
                'total_amount': total_amount,
                'notes': notes
            }

            # استدعاء الدالة المساعدة لحفظ الفاتورة كمسودة بالبيانات الصحيحة
            return self._add_sales_invoice_entry(invoice_header_data, so_items_to_invoice, user_id)

        except Exception as e:
            traceback.print_exc()
            return None, f"حدث خطأ غير متوقع: {e}"
    
    # في ملف: sales_manager.py

    def add_direct_sales_invoice(self, invoice_header_data, invoice_items_data, user_id):
        """
        (مُعدلة بالكامل - Multi-UoM)
        إنشاء فاتورة يدوية مباشرة. تم إصلاح خطأ الأعمدة غير الموجودة.
        """
        if not invoice_header_data.get('payee_type') or not invoice_header_data.get('payee_id'):
            raise SalesValidationError("يجب تحديد نوع المستفيد والمستفيد نفسه.")
        if not invoice_items_data:
            raise SalesValidationError("يجب إضافة بند واحد على الأقل للفاتورة.")

        try:
            self.db_manager.begin_transaction()
            
            subtotal = sum(float(item.get('quantity', 0)) * float(item.get('unit_price', 0)) for item in invoice_items_data)
            items_discount = sum(float(item.get('discount_amount', 0.0)) for item in invoice_items_data)
            overall_discount = float(invoice_header_data.get('overall_discount_amount', 0.0))
            total_amount = subtotal - items_discount - overall_discount

            header_params = {
                'invoice_number': self.generate_invoice_number(),
                'sales_order_id': None,
                'customer_id': invoice_header_data['payee_id'] if invoice_header_data['payee_type'] == 'customer' else None,
                'payee_type': invoice_header_data['payee_type'],
                'payee_id': invoice_header_data['payee_id'],
                'invoice_date': invoice_header_data['invoice_date'],
                'due_date': invoice_header_data.get('due_date'),
                'currency_id': invoice_header_data['currency_id'],
                'subtotal_amount': subtotal,
                'discount_amount': overall_discount,
                'tax_amount': 0.0,
                'total_amount': total_amount,
                'amount_due': total_amount,
                'status': 'Draft',
                'invoice_type': 'Standard',
                'notes': invoice_header_data.get('notes'),
                'created_by_user_id': user_id
            }

            header_query = """
                INSERT INTO SalesInvoices (
                    invoice_number, sales_order_id, customer_id, payee_type, payee_id,
                    invoice_date, due_date, currency_id, subtotal_amount, discount_amount, 
                    tax_amount, total_amount, amount_due, status, invoice_type, notes, created_by_user_id
                ) VALUES (
                    :invoice_number, :sales_order_id, :customer_id, :payee_type, :payee_id,
                    :invoice_date, :due_date, :currency_id, :subtotal_amount, :discount_amount,
                    :tax_amount, :total_amount, :amount_due, :status, :invoice_type, :notes, :created_by_user_id
                )
            """
            invoice_id = self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)
            if not invoice_id: raise DatabaseError("فشل في إضافة رأس الفاتورة اليدوية.")
            
            # --- التعديل هنا: إزالة quantity و unit_price من الاستعلام ---
            item_query = """
                INSERT INTO SalesInvoiceItems (
                    sales_invoice_id, item_id, description, 
                    unit_of_measure_id, quantity_in_selected_unit, price_in_selected_unit, quantity_in_base_unit,
                    discount_percentage, discount_amount, tax_rate, tax_amount, 
                    subtotal, total_line_amount, warehouse_id, cogs_per_unit
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            for item in invoice_items_data:
                # التحويل للوحدة الأساسية
                conversion_factor = self._get_conversion_factor(item['item_id'], item['unit_of_measure_id'], is_transaction_part=True)
                qty_selected = float(item.get('quantity', 0))
                qty_base = qty_selected * conversion_factor
                price_selected = float(item.get('unit_price', 0))
                
                item_subtotal = qty_selected * price_selected
                
                # حساب تكلفة الوحدة الأساسية
                item_cost_base = self._get_item_cost(item['item_id'], item['warehouse_id'], is_transaction_part=True)
                item['cogs_per_unit'] = item_cost_base 

                self.db_manager.execute_query(item_query, (
                    invoice_id, item['item_id'], item['description'], 
                    item['unit_of_measure_id'], qty_selected, price_selected, qty_base,
                    item.get('discount_percentage', 0), item.get('discount_amount', 0), 0.0, 0.0, 
                    item_subtotal, item.get('total_line_amount', 0), item['warehouse_id'], item['cogs_per_unit']
                ), is_transaction_part=True)

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("INVOICE_CREATED", invoice_id, "SalesInvoices", {'type': 'Direct'}, user_id)
            return invoice_id, f"تم حفظ الفاتورة اليدوية رقم {header_params['invoice_number']} كمسودة."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return None, f"فشل في حفظ الفاتورة اليدوية: {e}"
    # في ملف: modules/sales/sales_manager.py

    def _create_accounting_entries_for_direct_invoice(self, invoice_id, user_id, is_transaction_part=False):
        """
        (النسخة المصححة)
        تستدعي الآن الدالة الصحيحة لإنشاء قيد التكلفة.
        """
        header, items = self.get_sales_invoice_details(invoice_id)
        if not header or not items:
            raise SalesValidationError("بيانات الفاتورة غير موجودة لإنشاء القيود.")

        debit_account_id = None
        payee_type = header.get('payee_type')
        payee_id = header.get('payee_id')

        if payee_type == 'customer':
            cust_details = self.db_manager.execute_query("SELECT ar_account_id FROM Customers WHERE id = ?", (payee_id,), fetch_one=True, is_transaction_part=True)
            if not cust_details or not cust_details['ar_account_id']: raise SalesValidationError(f"لم يتم تحديد حساب الذمم للعميل ID: {payee_id}")
            debit_account_id = cust_details['ar_account_id']
        elif payee_type == 'vendor':
            vend_details = self.db_manager.execute_query("SELECT ap_account_id FROM Vendors WHERE id = ?", (payee_id,), fetch_one=True, is_transaction_part=True)
            if not vend_details or not vend_details['ap_account_id']: raise SalesValidationError(f"لم يتم تحديد حساب الذمم الدائنة للمورد ID: {payee_id}")
            debit_account_id = vend_details['ap_account_id']
        elif payee_type == 'account':
            debit_account_id = payee_id
        else:
            raise SalesValidationError(f"نوع المستفيد '{payee_type}' غير معروف.")

        rev_lines = []
        rev_lines.append({'account_id': debit_account_id, 'debit_amount': round(header['total_amount'], 2), 'credit_amount': 0, 'description': f"فاتورة مبيعات يدوية رقم {header['invoice_number']}"})

        if float(header.get('discount_amount', 0)) > 0:
            discount_account_id = self._get_system_account_id('SALES_DISCOUNT_ACCOUNT')
            rev_lines.append({'account_id': discount_account_id, 'debit_amount': round(header['discount_amount'], 2), 'credit_amount': 0, 'description': f"خصم على فاتورة {header['invoice_number']}"})

        items_discount_total = sum(float(i.get('discount_amount', 0)) for i in items)
        total_revenue_before_overall_discount = header['subtotal_amount'] - items_discount_total
        revenue_account_id = self._get_system_account_id('SALES_REVENUE_ACCOUNT')
        rev_lines.append({'account_id': revenue_account_id, 'debit_amount': 0, 'credit_amount': round(total_revenue_before_overall_discount, 2), 'description': f"إيرادات فاتورة {header['invoice_number']}"})

        journal_rev_id = self.accounting_manager.create_journal_entry(journal_date=header['invoice_date'], description=f"قيد إيرادات فاتورة يدوية {header['invoice_number']}", lines_data=rev_lines, user_id=user_id, source_doc_type='SalesInvoice', source_doc_id=invoice_id, is_transaction_part=is_transaction_part)

        # <<< بداية التصحيح: استدعاء الدالة الجديدة والمخصصة للفواتير >>>
        journal_cogs_id = self._create_cogs_entry_for_direct_invoice(invoice_id, user_id, is_transaction_part)
        # <<< نهاية التصحيح >>>
        
        self.db_manager.execute_query("UPDATE SalesInvoices SET journal_id_revenue = ?, journal_id_cogs = ? WHERE id = ?", (journal_rev_id, journal_cogs_id, invoice_id), is_transaction_part=is_transaction_part)

    def _add_sales_invoice_entry(self, header, items, user_id):
        """
        (النسخة المصححة - Multi-UoM)
        دالة موحدة لإضافة الفاتورة. تم إزالة الحقول القديمة (quantity, unit_price) من الاستعلام.
        """
        try:
            self.db_manager.begin_transaction()
            
            header_query = """
                INSERT INTO SalesInvoices (
                    invoice_number, sales_order_id, customer_id, warehouse_id, invoice_date, due_date, currency_id, 
                    subtotal_amount, discount_amount, tax_amount, total_amount, amount_due, status, invoice_type, notes, created_by_user_id
                ) VALUES (
                    :invoice_number, :sales_order_id, :customer_id, NULL, :invoice_date, :due_date, :currency_id,
                    :subtotal_amount, :discount_amount, :tax_amount, :total_amount, :amount_due, 'Draft', :invoice_type, :notes, :user_id
                )
            """
            header_params = {
                'invoice_number': header['invoice_number'], 'sales_order_id': header.get('sales_order_id'),
                'customer_id': header['customer_id'], 
                'invoice_date': header['invoice_date'], 'due_date': header.get('due_date'), 'currency_id': header['currency_id'],
                'subtotal_amount': header['subtotal_amount'], 'discount_amount': header['discount_amount'],
                'tax_amount': header['tax_amount'], 'total_amount': header['total_amount'],
                'amount_due': header['total_amount'], 
                'invoice_type': header.get('invoice_type', 'Standard'),
                'notes': header.get('notes'), 'user_id': user_id
            }

            invoice_id = self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)
            if not invoice_id: raise Exception("فشل في إضافة رأس الفاتورة.")

            # --- التعديل هنا: إزالة quantity و unit_price من الاستعلام ---
            item_query = """
                INSERT INTO SalesInvoiceItems (
                    sales_invoice_id, sales_order_item_id, item_id, description, 
                    unit_of_measure_id, quantity_in_selected_unit, price_in_selected_unit, quantity_in_base_unit,
                    discount_percentage, discount_amount, tax_rate, tax_amount, subtotal, total_line_amount, cogs_per_unit, warehouse_id
                ) VALUES (
                    :sales_invoice_id, :sales_order_item_id, :item_id, :description, 
                    :unit_of_measure_id, :quantity_in_selected_unit, :price_in_selected_unit, :quantity_in_base_unit,
                    :discount_percentage, :discount_amount, :tax_rate, :tax_amount, :subtotal, :total_line_amount, :cogs_per_unit, :warehouse_id
                )
            """
            for item in items:
                item_details = self.get_item_details_for_so(item['item_id'])
                if item_details and item_details['item_type'] == 'Stockable':
                    if not item.get('warehouse_id'):
                        raise SalesValidationError(f"يجب تحديد المخزن للبند المخزني: {item.get('description')}")
                
                # حساب الكمية الأساسية للتحويل (إذا لم تكن موجودة)
                if 'quantity_in_base_unit' not in item:
                    conversion = self._get_conversion_factor(item['item_id'], item['unit_of_measure_id'], is_transaction_part=True)
                    # استخدام quantity_ordered إذا كانت موجودة (من أمر البيع) أو quantity (من الواجهة اليدوية)
                    qty_selected = float(item.get('quantity_ordered', item.get('quantity', 0)))
                    item['quantity_in_base_unit'] = qty_selected * conversion

                item['sales_invoice_id'] = invoice_id
                item['sales_order_item_id'] = item.get('id') 
                
                # توحيد أسماء الحقول للاستعلام (استخدام الحقول الجديدة)
                qty_val = float(item.get('quantity_ordered', item.get('quantity', 0)))
                price_val = float(item.get('unit_price', 0))
                
                item['quantity_in_selected_unit'] = qty_val
                item['price_in_selected_unit'] = price_val
                item['subtotal'] = qty_val * price_val
                
                item['cogs_per_unit'] = self._get_item_cost(item['item_id'], item.get('warehouse_id'), is_transaction_part=True) if item.get('warehouse_id') else 0.0
                
                if not self.db_manager.execute_query(item_query, item, is_transaction_part=True):
                    raise Exception(f"فشل في إضافة بند الصنف: {item.get('item_id')}")

            self.db_manager.commit_transaction()
            details = {'number': header['invoice_number'], 'customer_id': header['customer_id']}
            self.activity_logger.log_activity("INVOICE_CREATED", invoice_id, "SalesInvoices", details, user_id)
            
            return invoice_id, f"تم حفظ الفاتورة رقم {header['invoice_number']} كمسودة بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return None, f"فشل في حفظ الفاتورة: {e}"
    
    def _update_inventory_on_sale(self, invoice_header, invoice_items, is_transaction_part=False):
        """
        (دالة مساعدة مُحدثة - Multi-UoM)
        تحديث كميات المخزون وتسجيل حركات الصرف. يتم الخصم بالوحدة الأساسية.
        """
        total_cogs_value = 0
        for item in invoice_items:
            item_details = self.get_item_details_for_so(item['item_id'])
            if item_details and item_details['item_type'] == 'Stockable':
                warehouse_id = item.get('warehouse_id')
                if not warehouse_id:
                    raise SalesValidationError(f"لم يتم تحديد مخزن الصرف للبند المخزني {item['item_id']} في الفاتورة.")
                    
                # استخدام الكمية الأساسية (لأن المخزون يُدار بالوحدة الأساسية)
                # ندعم الحقلين القديم والجديد للتوافق
                quantity_sold_base = float(item.get('quantity_in_base_unit', item.get('quantity', 0)))
                
                # تحديث رصيد المخزن
                stock_update_query = "UPDATE ItemWarehouseStock SET current_quantity = current_quantity - ? WHERE item_id = ? AND warehouse_id = ?"
                rows = self.db_manager.execute_query(stock_update_query, (quantity_sold_base, item['item_id'], warehouse_id), is_transaction_part=is_transaction_part)
                if rows == 0: raise SalesValidationError(f"لا يوجد رصيد مخزني للصنف {item['item_id']} في المخزن المحدد أو خطأ في التحديث.")
                
                # تسجيل حركة الصرف (يتم حفظ تكلفة الوحدة الأساسية والكمية الأساسية)
                cogs_per_unit_base = float(item['cogs_per_unit'])
                line_cogs = quantity_sold_base * cogs_per_unit_base
                total_cogs_value += line_cogs
                
                trans_query = """
                    INSERT INTO InventoryTransactions (
                        item_id, warehouse_id, transaction_type, transaction_date, quantity_out,
                        unit_cost, total_value, reference_document_type, reference_document_id
                    ) VALUES (?, ?, 'Sale', ?, ?, ?, ?, 'SalesInvoice', ?)
                """
                self.db_manager.execute_query(trans_query, (
                    item['item_id'], warehouse_id, invoice_header['invoice_date'], quantity_sold_base,
                    cogs_per_unit_base, line_cogs, invoice_header['id']
                ), is_transaction_part=is_transaction_part)

        return total_cogs_value

    
    def _create_accounting_entries_for_invoice(self, invoice_id, user_id, is_transaction_part=False, create_cogs_entry=True):
        """
        (النسخة المعدلة والمصححة - Multi-UoM)
        تنشئ القيود المحاسبية. تم تحديثها لاستخدام أسماء الحقول الجديدة.
        """
        invoice_header, invoice_items = self.get_sales_invoice_details(invoice_id)
        if not invoice_items:
            raise Exception(f"لا توجد بنود في الفاتورة {invoice_id} لإنشاء القيود.")

        # --- 1. إعداد قيد الإيرادات ---
        revenue_journal_lines = []
        customer_details = self.db_manager.execute_query("SELECT ar_account_id, full_name_company FROM Customers WHERE id = ?", (invoice_header['customer_id'],), fetch_one=True, is_transaction_part=is_transaction_part)
        if not customer_details or not customer_details['ar_account_id']:
            raise SalesValidationError(f"لم يتم تحديد حساب الذمم المدينة للعميل: {invoice_header.get('customer_name')}")
        
        customer_ar_account_id = customer_details['ar_account_id']
        customer_name = customer_details['full_name_company']
        
        revenue_journal_lines.append({
            'account_id': customer_ar_account_id,
            'debit_amount': round(invoice_header['total_amount'], 2), 
            'credit_amount': 0,
            'description': f"فاتورة مبيعات {invoice_header.get('invoice_number')} للعميل {customer_name}"
        })
        
        for item in invoice_items:
            item_details = self.get_item_details_for_so(item['item_id'])
            if not item_details or not item_details.get('revenue_account_id'):
                raise SalesValidationError(f"لم يتم تحديد حساب إيراد للصنف: {item.get('item_name')}")
            
            # --- التعديل هنا: استخدام الحقول الجديدة أو Fallback للقديمة ---
            qty = float(item.get('quantity_in_selected_unit', item.get('quantity', 0)))
            price = float(item.get('price_in_selected_unit', item.get('unit_price', 0)))
            
            line_revenue = (qty * price) - float(item.get('discount_amount', 0))
            
            revenue_journal_lines.append({
                'account_id': item_details['revenue_account_id'], 
                'debit_amount': 0, 
                'credit_amount': round(line_revenue, 2), 
                'description': f"إيراد - {item.get('item_name', '')}"
            })
            
        if float(invoice_header.get('tax_amount', 0)) > 0:
            sales_tax_account = self._get_system_account_id('SALES_TAX_PAYABLE_ACCOUNT')
            revenue_journal_lines.append({
                'account_id': sales_tax_account, 
                'debit_amount': 0, 
                'credit_amount': round(invoice_header['tax_amount'], 2), 
                'description': "ضريبة القيمة المضافة على المبيعات"
            })
            
        journal_rev_id = self.accounting_manager.create_journal_entry(
            journal_date=invoice_header['invoice_date'], 
            description=f"قيد إيرادات فاتورة {invoice_header.get('invoice_number')}",
            lines_data=revenue_journal_lines, user_id=user_id, source_doc_type='SalesInvoice', 
            source_doc_id=invoice_id, is_transaction_part=is_transaction_part
        )
        
        # --- 2. إعداد قيد تكلفة البضاعة المباعة (أصبح اختياريًا) ---
        journal_cogs_id = None
        if create_cogs_entry:
            cogs_debits = {}
            inventory_credits = {}
            for item in invoice_items:
                item_details = self.get_item_details_for_so(item['item_id'])
                if item_details and item_details.get('item_type') == 'Stockable':
                    
                    # --- التعديل هنا: استخدام الكمية الأساسية لحساب التكلفة ---
                    # التكلفة تحسب بناءً على الكمية الخارجة من المخزن (الأساسية)
                    qty_base = float(item.get('quantity_in_base_unit', item.get('quantity', 0)))
                    cogs_unit = float(item.get('cogs_per_unit', 0))
                    
                    line_cogs = qty_base * cogs_unit
                    
                    if line_cogs > 0:
                        cogs_account_id = item_details.get('cogs_account_id')
                        if not cogs_account_id: raise SalesValidationError(f"لم يتم تحديد حساب تكلفة البضاعة المباعة للصنف: {item.get('item_name')}")
                        cogs_debits[cogs_account_id] = cogs_debits.get(cogs_account_id, 0) + line_cogs

                        warehouse_id = item.get('warehouse_id')
                        if not warehouse_id: raise SalesValidationError(f"المخزن غير محدد للبند {item.get('item_name')} في الفاتورة.")
                        wh_details = self.db_manager.execute_query("SELECT chart_of_account_id FROM Warehouses WHERE id = ?", (warehouse_id,), fetch_one=True, is_transaction_part=is_transaction_part)
                        if not wh_details or not wh_details['chart_of_account_id']:
                            raise SalesValidationError(f"المخزن المحدد للبند {item.get('item_name')} غير مرتبط بحساب.")
                        inventory_account_id = wh_details['chart_of_account_id']
                        inventory_credits[inventory_account_id] = inventory_credits.get(inventory_account_id, 0) + line_cogs
            
            if cogs_debits:
                cogs_journal_lines = []
                for acc_id, total_cogs in cogs_debits.items():
                    cogs_journal_lines.append({'account_id': acc_id, 'debit_amount': round(total_cogs, 2), 'credit_amount': 0, 'description': "إثبات تكلفة البضاعة المباعة"})
                for acc_id, total_inv in inventory_credits.items():
                    cogs_journal_lines.append({'account_id': acc_id, 'debit_amount': 0, 'credit_amount': round(total_inv, 2), 'description': "صرف بضاعة من المخزن"})

                journal_cogs_id = self.accounting_manager.create_journal_entry(
                    journal_date=invoice_header['invoice_date'], 
                    description=f"قيد تكلفة فاتورة {invoice_header.get('invoice_number')}",
                    lines_data=cogs_journal_lines, user_id=user_id, source_doc_type='SalesInvoice_COGS', 
                    source_doc_id=invoice_id, is_transaction_part=is_transaction_part
                )
        
        # 3. ربط أرقام القيود بالفاتورة
        self.db_manager.execute_query(
            "UPDATE SalesInvoices SET journal_id_revenue = ?, journal_id_cogs = ? WHERE id = ?",
            (journal_rev_id, journal_cogs_id, invoice_id), is_transaction_part=is_transaction_part
        )
        return True


    def _create_journal_entry(self, journal_data, journal_lines_data, user_id, is_transaction_part=False):
        """
        (دالة مساعدة مُحسّنة)
        تنشئ قيد يومية جديد (رأس وبنود).
        """
        journal_number = f"JV-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
        journal_header_query = "INSERT INTO Journals (journal_number, journal_date, description, source_document_type, source_document_id, created_by_user_id, is_posted, posted_at, posted_by_user_id) VALUES (?, ?, ?, ?, ?, ?, 1, CURRENT_TIMESTAMP, ?)"
        journal_id = self.db_manager.execute_query(journal_header_query, (journal_number, journal_data['date'], journal_data['description'], journal_data.get('source_document_type'), journal_data.get('source_document_id'), user_id, user_id), is_transaction_part=is_transaction_part)
        if not journal_id: raise Exception("Failed to create journal header.")

        journal_line_query = "INSERT INTO JournalEntryLines (journal_id, account_id, debit_amount, credit_amount, description) VALUES (?, ?, ?, ?, ?)"
        total_debit, total_credit = 0, 0
        for line in journal_lines_data:
            debit = round(float(line.get('debit', 0)), 2)
            credit = round(float(line.get('credit', 0)), 2)
            total_debit += debit
            total_credit += credit
            self.db_manager.execute_query(journal_line_query, (journal_id, line['account_id'], debit, credit, line.get('description', '')), is_transaction_part=is_transaction_part)
        
        if abs(total_debit - total_credit) > 0.01: # استخدام هامش صغير للأخطاء العشرية
            raise SalesValidationError(f"القيد غير متوازن. إجمالي المدين: {total_debit}, إجمالي الدائن: {total_credit}")

        return journal_id
        
    def create_sales_invoice(self, invoice_header_data, sales_order_items, user_id):
        """
        إنشاء فاتورة مبيعات، بنودها، القيود المحاسبية، وتحديث المخزون.
        """
        if not invoice_header_data or not sales_order_items:
            return None, "بيانات رأس الفاتورة أو البنود مفقودة."

        try:
            self.db_manager.begin_transaction()

            # *** إضافة هذا الجزء لجلب بيانات رأس أمر البيع الأصلي ***
            sales_order_id = invoice_header_data.get('sales_order_id')
            if not sales_order_id:
                raise Exception("Sales Order ID is missing in invoice header data. Cannot link invoice to SO.")

            # جلب بيانات رأس أمر البيع الأصلي (warehouse_id و customer_id/customer_name)
            # نفترض أن جدول SalesOrderHeader يحتوي على customer_id و warehouse_id
            # ونفترض أن جدول Customers يحتوي على customer_name و يتم ربطه بـ SalesOrderHeader عبر customer_id
            so_header_original = self.db_manager.execute_query(
                """
                SELECT soh.warehouse_id, c.customer_name
                FROM SalesOrders soh
                JOIN Customers c ON c.id = soh.customer_id
                WHERE soh.id = ?
                """,
                (sales_order_id,),
                fetch_one=True,
                is_transaction_part=True # هذا الاستعلام جزء من عملية متكاملة
            )

            if not so_header_original:
                 # هذا قد يحدث إذا كان sales_order_id غير صالح أو أمر البيع غير موجود
                raise Exception(f"Could not fetch original Sales Order header details for ID: {sales_order_id}")
            # *** نهاية الجزء المضاف ***


            # 1. حساب إجماليات الفاتورة من بنود أمر البيع
            subtotal_amount = sum(item.get('quantity_ordered', 0) * item.get('unit_price', 0) for item in sales_order_items)
            total_discount_amount = sum(item.get('discount_amount', 0) for item in sales_order_items)
            total_tax_amount = sum(item.get('tax_amount', 0) for item in sales_order_items)
            total_invoice_amount = sum(item.get('total_line_amount', 0) for item in sales_order_items)

            invoice_header_data['subtotal_amount'] = round(subtotal_amount, 2)
            invoice_header_data['discount_amount'] = round(total_discount_amount, 2)
            invoice_header_data['tax_amount'] = round(total_tax_amount, 2)
            invoice_header_data['total_amount'] = round(total_invoice_amount, 2)
            invoice_header_data['created_by_user_id'] = user_id
            invoice_header_data.setdefault('payment_method', None) # يمكن تحديثه لاحقًا عند الدفع
            invoice_header_data.setdefault('cash_bank_account_id', None)
            # تأكد من أن warehouse_id موجود في invoice_header_data أو so_header_original
            # يفضل أن يكون في invoice_header_data إذا كانت الفاتورة تسمح باختيار مخزن مختلف
            # وإلا فاستخدم المخزن من أمر البيع الأصلي مباشرة في invoice_header_data
            if 'warehouse_id' not in invoice_header_data and so_header_original.get('warehouse_id') is not None:
                 invoice_header_data['warehouse_id'] = so_header_original['warehouse_id']
            if 'warehouse_id' not in invoice_header_data or invoice_header_data['warehouse_id'] is None:
                 raise Exception("Warehouse ID is missing. Could not create invoice.")


            # 2. إضافة رأس الفاتورة إلى SalesInvoices
            invoice_header_query = """
                INSERT INTO SalesInvoices (
                    invoice_number, sales_order_id, customer_id, invoice_date, due_date,
                    currency_id, subtotal_amount, discount_amount, tax_amount, total_amount,
                    status, invoice_type, notes, created_by_user_id, warehouse_id, -- إضافة warehouse_id لرأس الفاتورة
                    journal_id_revenue, journal_id_cogs
                ) VALUES (
                    :invoice_number, :sales_order_id, :customer_id, :invoice_date, :due_date,
                    :currency_id, :subtotal_amount, :discount_amount, :tax_amount, :total_amount,
                    :status, :invoice_type, :notes, :created_by_user_id, :warehouse_id, -- إضافة warehouse_id هنا
                    NULL, NULL
                )
            """
            # journal_id_revenue و journal_id_cogs سيتم تحديثهما لاحقًا
            # تحتاج للتأكد أن invoice_header_data تحتوي على customer_id بناءً على so_header_original أو من مكان آخر
            if 'customer_id' not in invoice_header_data and so_header_original.get('customer_id') is not None:
                 invoice_header_data['customer_id'] = so_header_original['customer_id']
            if 'customer_id' not in invoice_header_data or invoice_header_data['customer_id'] is None:
                 raise Exception("Customer ID is missing. Could not create invoice.")


            invoice_id = self.db_manager.execute_query(invoice_header_query, invoice_header_data, is_transaction_part=True)
            if not invoice_id:
                raise Exception("فشل في إنشاء رأس فاتورة المبيعات.")

            # 3. إضافة بنود الفاتورة إلى SalesInvoiceItems (نسخ من SalesOrderItems)
            #    وتحديث المخزون وتوليد قيد تكلفة البضاعة المباعة لكل بند مخزني
            cogs_journal_lines = []
            total_cogs_amount = 0

            invoice_item_insert_query = """
                INSERT INTO SalesInvoiceItems (
                    sales_invoice_id, item_id, description, quantity, unit_of_measure_id,
                    unit_price, discount_percentage, discount_amount, tax_rate, tax_amount,
                    subtotal, total_line_amount, cogs_per_unit, inventory_transaction_id
                ) VALUES (
                    :sales_invoice_id, :item_id, :description, :quantity, :unit_of_measure_id,
                    :unit_price, :discount_percentage, :discount_amount, :tax_rate, :tax_amount,
                    :subtotal, :total_line_amount, :cogs_per_unit, :inventory_transaction_id
                )
            """
            for so_item in sales_order_items:
                # حساب تكلفة البضاعة المباعة لهذا البند (تحتاج إلى دالة لحسابها بناءً على طريقة التقييم)
                # الآن نفترض تكلفة ثابتة من بيانات الصنف (مثل default_purchase_price أو average_cost)
                item_full_details = self.get_item_details_for_so(so_item['item_id']) # جلب تفاصيل الصنف كاملة
                cogs_per_unit = 0
                inventory_account_id = item_full_details.get('inventory_account_id') if item_full_details else None
                cogs_account_id = item_full_details.get('cogs_account_id') if item_full_details else None
                item_type = item_full_details.get('item_type') if item_full_details else 'Service'

                inventory_transaction_id = None

                if item_type == 'Stockable':

                    #  هنا يجب حساب تكلفة الوحدة الفعلية بناءً على طريقة تقييم الصنف (FIFO, Avg)
                    #  حالياً سنستخدم سعر الشراء الافتراضي كمثال، وهو ليس دقيقًا دائمًا
                    item_cost_details = self.db_manager.execute_query(

                        "SELECT average_cost, default_purchase_price FROM ItemWarehouseStock JOIN Items ON Items.id = ItemWarehouseStock.item_id WHERE item_id = ? AND warehouse_id = ?",
                        (so_item['item_id'], invoice_header_data['warehouse_id']), # الآن warehouse_id مضمون وجوده في invoice_header_data
                        fetch_one=True, is_transaction_part=True
                    )

                    if item_cost_details and item_cost_details['average_cost'] is not None:
                         cogs_per_unit = item_cost_details['average_cost']
                    elif item_full_details and item_full_details['default_purchase_price'] is not None:
                         cogs_per_unit = item_full_details['default_purchase_price']
                    else:
                         cogs_per_unit = 0 # أو التعامل مع هذا كخطأ إذا كان الصنف مخزنيًا

                    # إنشاء حركة مخزون (صرف)
                    inv_trans_data = {
                         'item_id': so_item['item_id'],
                         'warehouse_id': invoice_header_data['warehouse_id'], # استخدم warehouse_id من رأس الفاتورة المعالج
                         'transaction_type': 'Sale',
                         'transaction_date': invoice_header_data['invoice_date'],
                         'quantity_out': so_item['quantity_ordered'],
                         'unit_cost': cogs_per_unit,
                         'total_value': cogs_per_unit * so_item['quantity_ordered'],
                         'reference_document_type': 'SalesInvoice',
                         'reference_document_id': invoice_id,
                         'notes': f"Invoice: {invoice_header_data['invoice_number']}"
                    }
                    inv_trans_id_val = self.db_manager.execute_query(
                         """INSERT INTO InventoryTransactions (item_id, warehouse_id, transaction_type, transaction_date, quantity_out, unit_cost, total_value, reference_document_type, reference_document_id, notes)
                            VALUES (:item_id, :warehouse_id, :transaction_type, :transaction_date, :quantity_out, :unit_cost, :total_value, :reference_document_type, :reference_document_id, :notes)""",
                         inv_trans_data, is_transaction_part=True
                    )
                    if not inv_trans_id_val: raise Exception("Failed to create inventory transaction for sale.")
                    inventory_transaction_id = inv_trans_id_val

                    # تحديث رصيد ItemWarehouseStock (نحتاج لدالة مساعدة لهذا)
                    self._update_item_warehouse_stock_on_sale(
                         so_item['item_id'],
                         invoice_header_data['warehouse_id'], # استخدم warehouse_id من رأس الفاتورة
                         so_item['quantity_ordered'],
                         cogs_per_unit # التكلفة التي خرج بها الصنف
                    )

                    line_cogs_amount = so_item['quantity_ordered'] * cogs_per_unit
                    total_cogs_amount += line_cogs_amount

                    if inventory_account_id and cogs_account_id and line_cogs_amount > 0:
                         cogs_journal_lines.append({
                              'account_id': cogs_account_id, 'debit': round(line_cogs_amount,2), 'credit': 0,
                              'description': f"COGS for Item {so_item['item_code']} - Inv: {invoice_header_data['invoice_number']}",
                              'currency_id': invoice_header_data['currency_id'] # أو العملة الأساسية
                         })
                         cogs_journal_lines.append({
                              'account_id': inventory_account_id, 'debit': 0, 'credit': round(line_cogs_amount,2),
                              'description': f"Inventory out for Item {so_item['item_code']} - Inv: {invoice_header_data['invoice_number']}",
                              'currency_id': invoice_header_data['currency_id'] # أو العملة الأساسية
                         })


                # حساب subtotal للسطر
                line_subtotal = so_item['quantity_ordered'] * so_item['unit_price']

                inv_item_data = {
                    'sales_invoice_id': invoice_id,
                    'item_id': so_item['item_id'],
                    'description': so_item.get('description', item_full_details.get('name_ar', '') if item_full_details else ''),
                    'quantity': so_item['quantity_ordered'],
                    'unit_of_measure_id': so_item['unit_of_measure_id'],
                    'unit_price': so_item['unit_price'],
                    'discount_percentage': so_item.get('discount_percentage', 0),
                    'discount_amount': so_item.get('discount_amount', 0),
                    'tax_rate': so_item.get('tax_rate', 0),
                    'tax_amount': so_item.get('tax_amount', 0),
                    'subtotal': round(line_subtotal,2),
                    'total_line_amount': so_item.get('total_line_amount',0),
                    'cogs_per_unit': cogs_per_unit if item_type == 'Stockable' else None,
                    'inventory_transaction_id': inventory_transaction_id
                }
                if not self.db_manager.execute_query(invoice_item_insert_query, inv_item_data, is_transaction_part=True):
                    raise Exception(f"فشل في إضافة بند الفاتورة: {so_item['item_id']}")

            # 4. توليد قيد الإيرادات
            #    (مدين: حساب العميل/الذمم المدينة، دائن: حساب الإيرادات، دائن: حساب ضريبة المبيعات إن وجد)
            #    الحسابات يجب أن تأتي من إعدادات العميل أو إعدادات الأصناف أو إعدادات النظام
            customer_account_id = self._get_customer_receivable_account(invoice_header_data['customer_id']) # customer_id الآن مضمون وجوده
            #  إيرادات وضرائب: يمكن أن تكون أكثر تعقيدًا (حساب إيراد لكل صنف، حساب ضريبة لكل نوع ضريبة)
            #  حالياً، نفترض حساب إيراد عام وحساب ضريبة عام (تحتاج لإضافتهما لإعدادات النظام أو جلبهما)
            #  item_revenue_account_id = ... (من الصنف أو عام)
            #  sales_tax_account_id = ... (من إعدادات الضرائب)

            revenue_journal_lines = []
            # السطر الرئيسي: الذمم المدينة
            if not customer_account_id: raise Exception("لم يتم تحديد حساب الذمم المدينة للعميل.")
            revenue_journal_lines.append({
                'account_id': customer_account_id,
                'debit': invoice_header_data['total_amount'], 'credit': 0,
                'description': f"Sales Invoice {invoice_header_data['invoice_number']} to {so_header_original['customer_name']}", # الآن so_header_original معرف
                'currency_id': invoice_header_data['currency_id'] # أو العملة الأساسية للنظام
            })

            # بنود الإيرادات (يمكن أن يكون هناك أكثر من حساب إيراد إذا كانت الأصناف مختلفة)
            # للتبسيط، نستخدم حساب إيراد من أول صنف أو حساب إيراد عام
            # هذا الجزء يحتاج لتحسين ليعكس حساب الإيراد لكل صنف بدقة
            temp_total_revenue_for_lines = 0
            for so_item in sales_order_items:
                item_dtls = self.get_item_details_for_so(so_item['item_id'])
                rev_acc_id = item_dtls.get('revenue_account_id') if item_dtls else None
                if not rev_acc_id:
                    #  إذا لم يكن هناك حساب إيراد مخصص للصنف، استخدم حساب إيراد افتراضي
                    #  أو ارمي خطأ إذا كان إلزاميًا
                    raise Exception(f"لم يتم تحديد حساب إيراد للصنف {so_item.get('item_code')}")

                # الإيراد هو صافي المبلغ بعد الخصم وقبل الضريبة
                line_revenue = (so_item['quantity_ordered'] * so_item['unit_price']) - so_item.get('discount_amount',0)
                temp_total_revenue_for_lines += line_revenue
                revenue_journal_lines.append({
                    'account_id': rev_acc_id,
                    'debit': 0, 'credit': round(line_revenue, 2),
                    'description': f"Revenue for Item {so_item.get('item_code')} - Inv: {invoice_header_data['invoice_number']}",
                    'currency_id': invoice_header_data['currency_id']
                })

            #  إذا كان هناك ضرائب، يجب إضافة بند دائن لحساب الضرائب
            if invoice_header_data['tax_amount'] > 0:
                sales_tax_account_id = self._get_system_sales_tax_account() # دالة لجلب حساب ضريبة المبيعات
                if not sales_tax_account_id: raise Exception("لم يتم تحديد حساب ضريبة المبيعات في النظام.")
                revenue_journal_lines.append({
                    'account_id': sales_tax_account_id,
                    'debit': 0, 'credit': invoice_header_data['tax_amount'],
                    'description': f"Sales Tax - Inv: {invoice_header_data['invoice_number']}",
                    'currency_id': invoice_header_data['currency_id']
                })

            #  التحقق من التوازن قبل إنشاء القيد
            total_debit_rev = sum(line.get('debit',0) for line in revenue_journal_lines)
            total_credit_rev = sum(line.get('credit',0) for line in revenue_journal_lines)
            if abs(total_debit_rev - total_credit_rev) > 0.001 : #  تحقق من أن المجموع الفرعي للائتمانات (إيراد + ضريبة) يساوي إجمالي الفاتورة
                 print(f"Revenue Journal Lines: {revenue_journal_lines}")
                 raise Exception(f"Revenue journal entry is not balanced. Debit: {total_debit_rev}, Credit: {total_credit_rev} (Revenue + Tax should equal Total Invoice Amount)")


            journal_rev_data = {
                'date': invoice_header_data['invoice_date'],
                'description': f"Sales Invoice {invoice_header_data['invoice_number']}",
                'source_document_type': 'SalesInvoice', 'source_document_id': invoice_id
            }
            journal_id_revenue = self._create_journal_entry(journal_rev_data, revenue_journal_lines, user_id)
            if not journal_id_revenue:
                raise Exception("فشل في إنشاء قيد الإيرادات.")

            # 5. توليد قيد تكلفة البضاعة المباعة (إذا كانت هناك بنود مخزنية)
            journal_id_cogs = None
            if cogs_journal_lines: # إذا كانت هناك بنود مخزنية ولها تكلفة
                journal_cogs_data = {
                    'date': invoice_header_data['invoice_date'],
                    'description': f"COGS for Sales Invoice {invoice_header_data['invoice_number']}",
                    'source_document_type': 'SalesInvoice_COGS', 'source_document_id': invoice_id
                }
                journal_id_cogs = self._create_journal_entry(journal_cogs_data, cogs_journal_lines, user_id)
                if not journal_id_cogs:
                    raise Exception("فشل في إنشاء قيد تكلفة البضاعة المباعة.")

            # 6. تحديث رأس الفاتورة بمعرفات القيود (Revenue and COGS)
            self.db_manager.execute_query(
                 """
                 UPDATE SalesInvoices
                 SET journal_id_revenue = ?, journal_id_cogs = ?
                 WHERE id = ?
                 """,
                 (journal_id_revenue, journal_id_cogs, invoice_id),
                 is_transaction_part=True
            )


            # 7. تحديث حالة أمر البيع (مثلاً: 'Invoiced' أو 'Partially Invoiced')
            #    هذا يعتمد على ما إذا كنت تدعم الفوترة الجزئية. حالياً نفترض فوترة كاملة.
            self.db_manager.execute_query(
                 "UPDATE SalesOrders SET status = 'Invoiced' WHERE id = ?", #  أو 'Completed' إذا كان هذا هو التدفق
                 (invoice_header_data['sales_order_id'],),
                 is_transaction_part=True
            )

            self.db_manager.commit_transaction()
            return invoice_id, f"تم إنشاء فاتورة المبيعات رقم {invoice_header_data['invoice_number']} بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error in create_sales_invoice: {e}")
            return None, f"فشل في إنشاء فاتورة المبيعات: {e}"
        

    def _update_item_warehouse_stock_on_sale(self, item_id, warehouse_id, quantity_sold, is_transaction_part=False):
        """
        (دالة مساعدة جديدة)
        تُحدّث رصيد صنف معين في مخزن معين بعد عملية بيع.
        """
        if not warehouse_id:
            raise ValueError(f"معرف المخزن مفقود للصنف {item_id} عند تحديث المخزون.")

        stock_info = self.db_manager.execute_query(
            "SELECT current_quantity, average_cost FROM ItemWarehouseStock WHERE item_id = ? AND warehouse_id = ?",
            (item_id, warehouse_id), fetch_one=True, is_transaction_part=is_transaction_part
        )
        
        if not stock_info:
            raise Exception(f"لا يوجد سجل مخزون للصنف {item_id} في المخزن {warehouse_id} لتحديثه عند البيع.")

        current_qty = float(stock_info['current_quantity'])
        new_qty = current_qty - float(quantity_sold)
        
        # لا نعدل متوسط التكلفة عند البيع، بل يتم تحديثه عند الشراء
        self.db_manager.execute_query(
            "UPDATE ItemWarehouseStock SET current_quantity = ?, last_updated = CURRENT_TIMESTAMP WHERE item_id = ? AND warehouse_id = ?",
            (new_qty, item_id, warehouse_id), is_transaction_part=is_transaction_part
        )


    def _get_customer_receivable_account(self):
        """
        جلب العملاء (مع إزالة accounts_receivable_account_id بناءً على بنية الجدول المقدمة).
        إذا كان accounts_receivable_account_id مطلوبًا لاحقًا، فيجب إضافة العمود إلى جدول العملاء.
        """
        query = """
            SELECT id, full_name_company as name
            FROM Customers
            WHERE is_active = 1
            ORDER BY full_name_company
        """
        customers = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in customers] if customers else []

    def _get_system_sales_tax_account(self):
        #  دالة لجلب حساب ضريبة المبيعات من إعدادات النظام أو دليل الحسابات
        #  مثال:
        coa_entry = self.db_manager.execute_query(
            "SELECT id FROM ChartOfAccounts WHERE account_name LIKE '%ضريبة القيمة المضافة%' OR account_name LIKE '%ضريبة مبيعات%' AND is_control_account = 0 AND is_active = 1 LIMIT 1",
            fetch_one=True, is_transaction_part=True
        )
        return coa_entry['id'] if coa_entry else None # يجب أن يكون هناك حساب ضريبة مهيأ
    
    def get_sales_returns_for_report(self, filters: dict = None):
        """
        (دالة جديدة)
        تجلب ملخص بيانات مرتجعات المبيعات بناءً على الفلاتر.
        """
        query_parts = ["""
            SELECT sr.id, sr.return_number, c.full_name_company as customer_name,
                sr.return_date, sr.total_amount, curr.currency_code, sr.status,
                si.invoice_number as sales_invoice_number
            FROM SalesReturns sr
            LEFT JOIN Customers c ON sr.customer_id = c.id
            LEFT JOIN Currencies curr ON sr.currency_id = curr.id
            LEFT JOIN SalesInvoices si ON sr.sales_invoice_id = si.id
            WHERE 1=1
        """]
        params = {}
        if filters:
            if filters.get('start_date'):
                query_parts.append("AND sr.return_date >= :start_date")
                params['start_date'] = filters['start_date']
            if filters.get('end_date'):
                query_parts.append("AND sr.return_date <= :end_date")
                params['end_date'] = filters['end_date']
            if filters.get('customer_id'):
                query_parts.append("AND sr.customer_id = :customer_id")
                params['customer_id'] = filters['customer_id']
            if filters.get('status'):
                query_parts.append("AND sr.status = :status")
                params['status'] = filters['status']
                
        query_parts.append("ORDER BY sr.return_date DESC, sr.id DESC")
        final_query = " ".join(query_parts)
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []
    
    def generate_report_pdf_base(self, report_title, table_headers, report_data_rows, filters, summary_data):
        """دالة مساعدة أساسية لإنشاء أي تقرير PDF."""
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
        safe_filename = f"{report_title.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        return self._generate_document_pdf("report_template.html", context, safe_filename)

    def generate_sq_report_pdf(self, filters: dict):
        """تنشئ تقرير PDF لملخص عروض الأسعار."""
        report_data = self.get_all_sales_quotations_summary(filters)
        if not report_data: return None, "لا توجد بيانات تطابق الفلاتر المحددة."
        table_headers = ["رقم العرض", "التاريخ", "العميل", "الإجمالي", "الحالة"]
        data_rows = [[r['quotation_number'], r['quotation_date'], r['customer_name'], f"{r['total_amount']:,.2f} {r['currency_code']}", r['status']] for r in report_data]
        total_amount = sum(r['total_amount'] for r in report_data)
        summary_data = {"إجمالي قيمة العروض": f"{total_amount:,.2f}", "عدد العروض": len(data_rows)}
        return self.generate_report_pdf_base("تقرير عروض الأسعار", table_headers, data_rows, filters, summary_data)

    def generate_so_report_pdf(self, filters: dict):
        """تنشئ تقرير PDF لملخص أوامر البيع."""
        report_data = self.get_all_sales_orders_summary(filters)
        if not report_data: return None, "لا توجد بيانات تطابق الفلاتر المحددة."
        table_headers = ["رقم الأمر", "التاريخ", "العميل", "المخزن", "الإجمالي", "الحالة"]
        data_rows = [[r['order_number'], r['order_date'], r['customer_name'], r['warehouse_name'], f"{r['total_amount']:,.2f} {r['currency_code']}", r['status']] for r in report_data]
        total_amount = sum(r['total_amount'] for r in report_data)
        summary_data = {"إجمالي قيمة الأوامر": f"{total_amount:,.2f}", "عدد الأوامر": len(data_rows)}
        return self.generate_report_pdf_base("تقرير أوامر البيع", table_headers, data_rows, filters, summary_data)

    def generate_dn_report_pdf(self, filters: dict):
        """تنشئ تقرير PDF لملخص مذكرات التسليم."""
        report_data = self.get_all_delivery_notes_summary(filters)
        if not report_data: return None, "لا توجد بيانات تطابق الفلاتر المحددة."
        table_headers = ["رقم المذكرة", "تاريخ الشحن", "العميل", "المخزن", "أمر البيع", "الحالة"]
        data_rows = [[r['delivery_note_number'], r['ship_date'], r['customer_name'], r['warehouse_name'], r['sales_order_number'], r['status']] for r in report_data]
        summary_data = {"عدد المذكرات": len(data_rows)}
        return self.generate_report_pdf_base("تقرير مذكرات التسليم", table_headers, data_rows, filters, summary_data)

    def generate_si_report_pdf(self, filters: dict):
        """تنشئ تقرير PDF لملخص فواتير المبيعات."""
        report_data = self.get_all_sales_invoices_summary(filters)
        if not report_data: return None, "لا توجد بيانات تطابق الفلاتر المحددة."
        table_headers = ["رقم الفاتورة", "التاريخ", "العميل", "الإجمالي", "المدفوع", "الحالة"]
        data_rows = [[r['invoice_number'], r['invoice_date'], r['customer_name'], f"{r['total_amount']:,.2f} {r['currency_code']}", f"{r.get('amount_paid', 0.0):,.2f}", r['status']] for r in report_data]
        total_amount = sum(r['total_amount'] for r in report_data)
        summary_data = {"إجمالي قيمة الفواتير": f"{total_amount:,.2f}", "عدد الفواتير": len(data_rows)}
        return self.generate_report_pdf_base("تقرير فواتير المبيعات", table_headers, data_rows, filters, summary_data)

    def generate_sr_report_pdf(self, filters: dict):
        """(دالة جديدة) تنشئ تقرير PDF لملخص مرتجعات المبيعات."""
        report_data = self.get_sales_returns_for_report(filters)
        if not report_data: return None, "لا توجد بيانات تطابق الفلاتر المحددة."
        table_headers = ["رقم المرتجع", "التاريخ", "العميل", "الفاتورة المرجعية", "الإجمالي", "الحالة"]
        data_rows = [[r['return_number'], r['return_date'], r['customer_name'], r.get('sales_invoice_number', 'N/A'), f"{r['total_amount']:,.2f} {r['currency_code']}", r['status']] for r in report_data]
        total_amount = sum(r['total_amount'] for r in report_data)
        summary_data = {"إجمالي قيمة المرتجعات": f"{total_amount:,.2f}", "عدد المرتجعات": len(data_rows)}
        return self.generate_report_pdf_base("تقرير مرتجعات المبيعات", table_headers, data_rows, filters, summary_data)

    

    def get_sales_analytics(self, filter_data: dict = None):
        """
        (النسخة الكاملة والصحيحة)
        تجلب بيانات مجمعة لتحليلات المبيعات (حسب العميل، الصنف، الشهر).
        """
        analytics_results = {'by_customer': [], 'by_item': [], 'by_month': []}
        date_conditions = []
        params = {}
        
        # الفواتير المرحلة أو المدفوعة فقط هي التي تمثل مبيعات فعلية
        status_filter = "si.status IN ('Posted', 'Paid', 'Partially Paid', 'POS_Completed')"

        if filter_data:
            start_date = filter_data.get('start_date')
            end_date = filter_data.get('end_date')
            if start_date:
                date_conditions.append("si.invoice_date >= :start_date")
                params['start_date'] = start_date
            if end_date:
                date_conditions.append("si.invoice_date <= :end_date")
                params['end_date'] = end_date
        
        date_filter_clause = (" AND " + " AND ".join(date_conditions)) if date_conditions else ""

        # التحليل حسب العميل
        customer_analytics_query = f"""
            SELECT c.full_name_company AS customer_name, SUM(si.total_amount) AS total_amount
            FROM SalesInvoices si JOIN Customers c ON si.customer_id = c.id
            WHERE {status_filter} {date_filter_clause}
            GROUP BY c.full_name_company ORDER BY total_amount DESC LIMIT 10
        """
        customer_results = self.db_manager.execute_query(customer_analytics_query, params, fetch_all=True)
        analytics_results['by_customer'] = [dict(row) for row in customer_results] if customer_results else []

        # التحليل حسب الصنف
        item_analytics_query = f"""
            SELECT i.name_ar AS item_name, SUM(sii.quantity) as total_quantity, SUM(sii.total_line_amount) AS total_amount
            FROM SalesInvoiceItems sii
            JOIN Items i ON sii.item_id = i.id
            JOIN SalesInvoices si ON sii.sales_invoice_id = si.id
            WHERE {status_filter} {date_filter_clause}
            GROUP BY i.name_ar ORDER BY total_amount DESC LIMIT 10
        """
        item_results = self.db_manager.execute_query(item_analytics_query, params, fetch_all=True)
        analytics_results['by_item'] = [dict(row) for row in item_results] if item_results else []

        # التحليل حسب الشهر
        month_analytics_query = f"""
            SELECT STRFTIME('%Y-%m', si.invoice_date) AS month, SUM(si.total_amount) AS total_amount
            FROM SalesInvoices si
            WHERE {status_filter} {date_filter_clause}
            GROUP BY month ORDER BY month ASC
        """
        month_results = self.db_manager.execute_query(month_analytics_query, params, fetch_all=True)
        analytics_results['by_month'] = [dict(row) for row in month_results] if month_results else []

        return analytics_results


    def get_all_sales_invoices_summary(self, filters: dict = None):
        """
        (دالة مُعدلة)
        تجلب ملخص بيانات فواتير المبيعات بناءً على الفلاتر.
        """
        query_parts = ["""
            SELECT 
                si.id, si.invoice_number, c.full_name_company as customer_name, 
                si.invoice_date, si.due_date, si.total_amount, si.amount_paid, curr.currency_code, 
                si.status, so.order_number as sales_order_number,
                CASE
                    WHEN si.sales_order_id IS NOT NULL THEN 'SO_Based'
                    ELSE 'Standard'
                END as invoice_type
            FROM SalesInvoices si
            LEFT JOIN Customers c ON si.customer_id = c.id
            LEFT JOIN Currencies curr ON si.currency_id = curr.id
            LEFT JOIN SalesOrders so ON si.sales_order_id = so.id
            WHERE 1=1
        """]
        params = {}
        if filters:
            if filters.get('start_date'):
                query_parts.append("AND si.invoice_date >= :start_date")
                params['start_date'] = filters['start_date']
            if filters.get('end_date'):
                query_parts.append("AND si.invoice_date <= :end_date")
                params['end_date'] = filters['end_date']
            if filters.get('customer_id'):
                query_parts.append("AND si.customer_id = :customer_id")
                params['customer_id'] = filters['customer_id']
            if filters.get('status'):
                query_parts.append("AND si.status = :status")
                params['status'] = filters['status']
                
        query_parts.append("ORDER BY si.invoice_date DESC, si.id DESC")
        final_query = " ".join(query_parts)
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []

    def get_sales_invoice_details(self, invoice_id):
        header_query = """
            SELECT si.*, c.full_name_company as customer_name, curr.currency_code, so.order_number as sales_order_number
            FROM SalesInvoices si
            LEFT JOIN Customers c ON si.customer_id = c.id
            LEFT JOIN Currencies curr ON si.currency_id = curr.id
            LEFT JOIN SalesOrders so ON si.sales_order_id = so.id
            WHERE si.id = ?
        """
        header = self.db_manager.execute_query(header_query, (invoice_id,), fetch_one=True)
        if not header: return None, None
        
        # --- التعديل هنا: استخدام AS لتعيين الأسماء القديمة (quantity, unit_price) للقيم الجديدة ---
        items_query = """
            SELECT 
                sii.*, 
                sii.quantity_in_selected_unit as quantity,  -- <<< تصحيح: تعيين الكمية المختارة كـ quantity
                sii.price_in_selected_unit as unit_price,   -- <<< تصحيح: تعيين السعر المختار كـ unit_price
                i.item_code, 
                i.name_ar as item_name, 
                uom.name as unit_name, 
                w.name as warehouse_name
            FROM SalesInvoiceItems sii
            JOIN Items i ON sii.item_id = i.id
            JOIN UnitOfMeasures uom ON sii.unit_of_measure_id = uom.id
            LEFT JOIN Warehouses w ON sii.warehouse_id = w.id
            WHERE sii.sales_invoice_id = ?
        """
        items = self.db_manager.execute_query(items_query, (invoice_id,), fetch_all=True)
        return dict(header) if header else None, [dict(item) for item in items] if items else []

    def generate_sq_number(self):
        """(مُعدل) إنشاء رقم عرض سعر تسلسلي جديد."""
        return self._generate_sequential_number("SalesQuotations", "quotation_number", "SQ")


    # accounting_system/modules/sales/sales_manager.py

    def add_sales_quotation(self, header_data, items_data, user_id):
        """
        (دالة مُعدلة لدعم الوحدات المتعددة)
        إضافة عرض سعر جديد.
        """
        if not header_data or not items_data:
            return None, "بيانات رأس عرض السعر أو البنود مفقودة."
        try:
            self.db_manager.begin_transaction()

            header_data.setdefault('expiry_date', None)
            header_data.setdefault('notes', None)
            header_data.setdefault('payment_term_id', None)

            header_query = """
                INSERT INTO SalesQuotations (
                    quotation_number, customer_id, quotation_date, expiry_date,
                    currency_id, payment_term_id, notes, total_amount, status,
                    created_by_user_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
            header_params = (
                header_data["quotation_number"], header_data["customer_id"],
                header_data["quotation_date"], header_data["expiry_date"],
                header_data["currency_id"], header_data["payment_term_id"],
                header_data["notes"], header_data["total_amount"],
                "Draft", user_id
            )
            sq_id = self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)
            if not sq_id:
                raise Exception("فشل في إضافة رأس عرض السعر.")

            item_query = """
                INSERT INTO SalesQuotationItems (
                    sales_quotation_id, item_id, warehouse_id, description, 
                    unit_of_measure_id, quantity_in_selected_unit, price_in_selected_unit, quantity_in_base_unit,
                    discount_percentage, discount_amount, tax_rate, tax_amount,
                    total_line_amount
                ) VALUES (
                    :sales_quotation_id, :item_id, :warehouse_id, :description, 
                    :unit_of_measure_id, :quantity_in_selected_unit, :price_in_selected_unit, :quantity_in_base_unit,
                    :discount_percentage, :discount_amount, :tax_rate, :tax_amount,
                    :total_line_amount
                )
            """
            for item_data in items_data:
                item_data['sales_quotation_id'] = sq_id
                
                # --- بداية منطق الوحدات المتعددة ---
                conversion_factor = self._get_conversion_factor(
                    item_data['item_id'], 
                    item_data['unit_of_measure_id'], 
                    is_transaction_part=True
                )
                item_data['quantity_in_base_unit'] = float(item_data['quantity_in_selected_unit']) * conversion_factor
                # --- نهاية منطق الوحدات المتعددة ---

                if not self.db_manager.execute_query(item_query, item_data, is_transaction_part=True):
                    raise Exception(f"فشل في إضافة بند الصنف لعرض السعر: {item_data.get('item_id')}")

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("SQ_CREATED", sq_id, "SalesQuotations", {'number': header_data['quotation_number']}, user_id)
            return sq_id, f"تم حفظ عرض السعر رقم {header_data['quotation_number']} بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return None, f"فشل في حفظ عرض السعر: {e}"


    def get_active_vendors_for_selection(self):
        """(دالة جديدة) تجلب الموردين النشطين للاختيار في القوائم."""
        query = "SELECT id, full_name_company as name FROM Vendors WHERE is_active = 1 ORDER BY name"
        vendors = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in vendors] if vendors else []

    def get_payable_accounts_for_direct_invoice(self):
        """(دالة جديدة) تجلب الحسابات التي يمكن عمل فاتورة مباشرة لها (صناديق، بنوك)."""
        query = """
            SELECT coa.id, coa.account_name as name
            FROM ChartOfAccounts coa
            JOIN AccountTypes at ON coa.account_type_id = at.id
            WHERE coa.is_active = 1 
            AND coa.allow_manual_entry = 1
            AND at.name IN ('Cash Operational Account', 'Bank Operational Account')
            ORDER BY coa.account_code
        """
        accounts = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in accounts] if accounts else []


    def _generate_accounting_entries_for_invoice(self, invoice_id, user_id, is_transaction_part=False):
        """
        تنشئ القيود المحاسبية (إيرادات وتكلفة بضاعة مباعة) وتحدث المخزون لفاتورة معينة.
        يجب استدعاؤها ضمن معاملة (transaction).
        (نسخة محدثة لتتوافق مع شجرة الحسابات الفعلية)
        """
        try:
            # 1. جلب كل بيانات الفاتورة اللازمة
            invoice_header, invoice_items = self.get_sales_invoice_details(invoice_id)
            if not invoice_header or not invoice_items:
                raise Exception(f"لم يتم العثور على تفاصيل الفاتورة بالمعرف {invoice_id} لإنشاء القيود.")

            customer_details = self.db_manager.execute_query(
                "SELECT full_name_company FROM Customers WHERE id = ?",
                (invoice_header['customer_id'],), fetch_one=True, is_transaction_part=is_transaction_part
            )
            if not customer_details:
                raise Exception(f"لم يتم العثور على تفاصيل العميل بالمعرف {invoice_header['customer_id']}.")
            
            # --- بداية التعديلات على الحسابات ---
            
            # أ. جلب حساب الذمم المدينة الرئيسي من شجرة الحسابات
            ar_account = self.db_manager.execute_query(
                "SELECT id FROM ChartOfAccounts WHERE account_name = 'الذمم المدينة (العملاء)'",
                fetch_one=True, is_transaction_part=is_transaction_part
            )
            if not ar_account:
                raise Exception("لم يتم العثور على حساب 'الذمم المدينة (العملاء)' الرئيسي في شجرة الحسابات. يرجى التأكد من وجوده.")
            
            # ب. جلب حساب الإيرادات الرئيسي
            rev_account = self.db_manager.execute_query(
                "SELECT id FROM ChartOfAccounts WHERE account_name = 'إيراد المبيعات'",
                fetch_one=True, is_transaction_part=is_transaction_part
            )
            if not rev_account:
                raise Exception("لم يتم العثور على حساب 'إيراد المبيعات' في شجرة الحسابات. يرجى التأكد من وجوده.")
            
            # ج. جلب حساب ضريبة المبيعات المستحقة
            tax_account = self.db_manager.execute_query(
                "SELECT id FROM ChartOfAccounts WHERE account_name = 'ضريبة القيمة المضافة على المبيعات (المستحقة)'",
                fetch_one=True, is_transaction_part=is_transaction_part
            )
            # هذا الحساب اختياري، فقط إذا كانت الفاتورة تحتوي على ضريبة
            if invoice_header.get('tax_amount', 0) > 0 and not tax_account:
                raise Exception("الفاتورة تحتوي على ضريبة، ولكن لم يتم العثور على حساب 'ضريبة القيمة المضافة على المبيعات (المستحقة)' في شجرة الحسابات.")

            # --- نهاية التعديلات على الحسابات ---

            # 2. إعداد قيود تكلفة البضاعة المباعة (COGS) وتحديث المخزون
            cogs_journal_lines = []
            for item in invoice_items:
                # ... (هذا الجزء يبقى كما هو)
                item_full_details = self.get_item_details_for_so(item['item_id'])
                if not item_full_details:
                    raise Exception(f"لم يتم العثور على تفاصيل الصنف {item['item_id']}")

                if item_full_details.get('item_type') == 'Stockable':
                    cogs_per_unit = item_full_details.get('last_cost', item_full_details.get('average_cost', 0))
                    line_cogs_amount = float(item.get('quantity', 0)) * float(cogs_per_unit)

                    if line_cogs_amount > 0:
                        cogs_journal_lines.append({
                            'account_id': item_full_details['cogs_account_id'], 'debit': round(line_cogs_amount, 2), 'credit': 0,
                            'description': f"تكلفة البضاعة - {item.get('item_name', '')} - فاتورة {invoice_header.get('invoice_number')}",
                            'currency_id': invoice_header['currency_id']
                        })
                        cogs_journal_lines.append({
                            'account_id': item_full_details['inventory_account_id'], 'debit': 0, 'credit': round(line_cogs_amount, 2),
                            'description': f"صرف مخزون - {item.get('item_name', '')} - فاتورة {invoice_header.get('invoice_number')}",
                            'currency_id': invoice_header['currency_id']
                        })

            # 3. إعداد قيود الإيرادات
            revenue_journal_lines = []
            # مدين: حساب الذمم المدينة الرئيسي
            revenue_journal_lines.append({
                'account_id': ar_account['id'], # <-- استخدام الحساب الصحيح
                'debit': round(invoice_header['total_amount'], 2), 'credit': 0,
                'description': f"فاتورة مبيعات {invoice_header.get('invoice_number')} للعميل {customer_details['full_name_company']}",
                'currency_id': invoice_header['currency_id']
            })
            # دائن: حسابات الإيرادات والضرائب
            total_revenue_net_of_discount = invoice_header['subtotal_amount'] - invoice_header['discount_amount']
            
            revenue_journal_lines.append({
                'account_id': rev_account['id'], # <-- استخدام الحساب الصحيح
                'debit': 0, 'credit': round(total_revenue_net_of_discount, 2),
                'description': f"إيرادات - فاتورة {invoice_header.get('invoice_number')}",
                'currency_id': invoice_header['currency_id']
            })
            if invoice_header.get('tax_amount', 0) > 0:
                revenue_journal_lines.append({
                    'account_id': tax_account['id'], # <-- استخدام الحساب الصحيح
                    'debit': 0, 'credit': round(invoice_header['tax_amount'], 2),
                    'description': f"ضريبة القيمة المضافة - فاتورة {invoice_header.get('invoice_number')}",
                    'currency_id': invoice_header['currency_id']
                })

            # 4. إنشاء القيود الفعلية (هذا الجزء يبقى كما هو)
            journal_rev_id, journal_cogs_id = None, None
            if revenue_journal_lines:
                journal_rev_data = {'date': invoice_header['invoice_date'], 'description': f"قيد إيرادات فاتورة {invoice_header.get('invoice_number')}", 'source_document_type': 'SalesInvoice', 'source_document_id': invoice_id}
                journal_rev_id = self._create_journal_entry(journal_rev_data, revenue_journal_lines, user_id)
            if cogs_journal_lines:
                journal_cogs_data = {'date': invoice_header['invoice_date'], 'description': f"قيد تكلفة فاتورة {invoice_header.get('invoice_number')}", 'source_document_type': 'SalesInvoice_COGS', 'source_document_id': invoice_id}
                journal_cogs_id = self._create_journal_entry(journal_cogs_data, cogs_journal_lines, user_id)
            
            # 5. ربط أرقام القيود بالفاتورة (هذا الجزء يبقى كما هو)
            self.db_manager.execute_query(
                "UPDATE SalesInvoices SET journal_id_revenue = ?, journal_id_cogs = ? WHERE id = ?",
                (journal_rev_id, journal_cogs_id, invoice_id), is_transaction_part=is_transaction_part
            )
            return True
        except Exception as e:
            print(f"Error in _generate_accounting_entries_for_invoice: {e}")
            raise e





    # في ملف: modules/sales/sales_manager.py

    def post_sales_invoice(self, invoice_id, user_id):
        """
        (النسخة النهائية والمصححة)
        ترحيل فاتورة مبيعات، مع استدعاء الدالة المحاسبية الصحيحة بناءً على نوع الفاتورة.
        """
        try:
            self.db_manager.begin_transaction()
            
            # 1. جلب بيانات الفاتورة للتحقق
            status_query = "SELECT status, sales_order_id, invoice_type FROM SalesInvoices WHERE id = ?"
            current_invoice_details = self.db_manager.execute_query(status_query, (invoice_id,), fetch_one=True, is_transaction_part=True)
            
            if not current_invoice_details:
                raise WorkflowError(f"الفاتورة بالمعرف {invoice_id} غير موجودة.")
            if current_invoice_details['status'] != 'Draft':
                raise WorkflowError(f"لا يمكن ترحيل فاتورة ليست في حالة 'مسودة'. الحالة الحالية: '{current_invoice_details['status']}'.")

            # 2. تحديد ما إذا كانت الفاتورة يدوية أم من أمر بيع
            is_from_so = (current_invoice_details['sales_order_id'] is not None or 
                          current_invoice_details['invoice_type'] == 'SO_Based')

            # 3. جلب تفاصيل الفاتورة الكاملة مرة واحدة
            invoice_header, invoice_items = self.get_sales_invoice_details(invoice_id)
            if not invoice_header or not invoice_items:
                raise Exception(f"لم يتم العثور على تفاصيل الفاتورة بالمعرف {invoice_id}.")

            # 4. تنفيذ العمليات بناءً على نوع الفاتورة
            if not is_from_so:
                # --- هذه فاتورة يدوية ---
                # أ. تحديث المخزون
                self._update_inventory_on_sale(invoice_header, invoice_items, is_transaction_part=True)
                # ب. استدعاء الدالة المحاسبية المخصصة للفواتير اليدوية
                self._create_accounting_entries_for_direct_invoice(invoice_id, user_id, is_transaction_part=True)
            else:
                # --- هذه فاتورة من أمر بيع ---
                # أ. استدعاء الدالة المحاسبية القياسية (لا حاجة لتحديث المخزون هنا لأنه تم مع التسليم)
                self._create_accounting_entries_for_invoice(invoice_id, user_id, is_transaction_part=True, create_cogs_entry=True)

            # 5. تحديث حالة الفاتورة إلى "مرحّلة"
            update_status_query = "UPDATE SalesInvoices SET status = 'Posted', posted_at = CURRENT_TIMESTAMP, posted_by_user_id = ? WHERE id = ? AND status = 'Draft'"
            rows_affected = self.db_manager.execute_query(update_status_query, (user_id, invoice_id), is_transaction_part=True)
            if rows_affected == 0:
                raise Exception("فشل تحديث حالة الفاتورة إلى 'مرحّلة'.")

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("INVOICE_POSTED", invoice_id, "SalesInvoices", {'type': 'SO_Based' if is_from_so else 'Direct'}, user_id)
            return True, "تم ترحيل الفاتورة وإنشاء القيود المحاسبية بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return False, f"فشل في ترحيل الفاتورة: {e}"
            
    def _generate_and_link_accounting_entries(self, invoice_id, user_id, is_transaction_part=False):
        """
        (النسخة النهائية والمعدّلة)
        تنشئ القيود المحاسبية (إيرادات وتكلفة) باستخدام الحسابات التحليلية الصحيحة للعملاء والمخازن.
        """
        invoice_header, invoice_items = self.get_sales_invoice_details(invoice_id)
        if not invoice_items:
            raise Exception(f"لا توجد بنود في الفاتورة {invoice_id} لإنشاء القيود.")

        # --- 1. إعداد قيد الإيرادات ---
        revenue_journal_lines = []
        
        # الحل 1: جلب الحساب التحليلي للعميل
        customer_details = self.db_manager.execute_query(
            "SELECT ar_account_id, full_name_company FROM Customers WHERE id = ?",
            (invoice_header['customer_id'],), fetch_one=True, is_transaction_part=is_transaction_part
        )
        if not customer_details or not customer_details['ar_account_id']:
            raise SalesValidationError(f"لم يتم تحديد حساب الذمم المدينة للعميل: {invoice_header.get('customer_name')}")
        
        customer_ar_account_id = customer_details['ar_account_id']
        customer_name = customer_details['full_name_company']

        # الطرف المدين: الحساب التحليلي للعميل
        revenue_journal_lines.append({
            'account_id': customer_ar_account_id,
            'debit_amount': round(invoice_header['total_amount'], 2), 
            'credit_amount': 0,
            'description': f"فاتورة مبيعات {invoice_header.get('invoice_number')} للعميل {customer_name}"
        })
        
        # الأطراف الدائنة: حسابات الإيرادات والضرائب
        for item in invoice_items:
            item_details = self.get_item_details_for_so(item['item_id'])
            if not item_details or not item_details.get('revenue_account_id'):
                raise SalesValidationError(f"لم يتم تحديد حساب إيراد للصنف: {item.get('item_name')}")
            
            line_revenue = (float(item['quantity']) * float(item['unit_price'])) - float(item.get('discount_amount', 0))
            revenue_journal_lines.append({
                'account_id': item_details['revenue_account_id'], 
                'debit_amount': 0, 
                'credit_amount': round(line_revenue, 2), 
                'description': f"إيراد - {item.get('item_name', '')}"
            })
        
        if float(invoice_header.get('tax_amount', 0)) > 0:
            sales_tax_account = self._get_system_account_id('SALES_TAX_PAYABLE_ACCOUNT')
            revenue_journal_lines.append({
                'account_id': sales_tax_account, 
                'debit_amount': 0, 
                'credit_amount': round(invoice_header['tax_amount'], 2), 
                'description': "ضريبة القيمة المضافة على المبيعات"
            })

        # إنشاء قيد الإيرادات
        journal_rev_id = self.accounting_manager.create_journal_entry(
            journal_date=invoice_header['invoice_date'], 
            description=f"قيد إيرادات فاتورة {invoice_header.get('invoice_number')}",
            lines_data=revenue_journal_lines, 
            user_id=user_id, 
            source_doc_type='SalesInvoice', 
            source_doc_id=invoice_id, 
            is_transaction_part=is_transaction_part
        )
        
        # --- 2. إعداد قيد تكلفة البضاعة المباعة ---
        journal_cogs_id = None
        cogs_debits = {}
        inventory_credits = {}

        for item in invoice_items:
            item_details = self.get_item_details_for_so(item['item_id'])
            if item_details and item_details.get('item_type') == 'Stockable':
                line_cogs = float(item.get('quantity', 0)) * float(item.get('cogs_per_unit', 0))
                if line_cogs > 0:
                    # الطرف المدين: حساب تكلفة البضاعة المباعة (من الصنف)
                    cogs_account_id = item_details.get('cogs_account_id')
                    if not cogs_account_id: raise SalesValidationError(f"لم يتم تحديد حساب تكلفة البضاعة المباعة للصنف: {item.get('item_name')}")
                    cogs_debits[cogs_account_id] = cogs_debits.get(cogs_account_id, 0) + line_cogs

                    # الحل 2: الطرف الدائن: حساب المخزون (من المخزن الفرعي)
                    warehouse_id = item.get('warehouse_id')
                    if not warehouse_id: raise SalesValidationError(f"المخزن غير محدد للبند {item.get('item_name')} في الفاتورة.")
                    
                    wh_details = self.db_manager.execute_query("SELECT chart_of_account_id FROM Warehouses WHERE id = ?", (warehouse_id,), fetch_one=True, is_transaction_part=is_transaction_part)
                    if not wh_details or not wh_details['chart_of_account_id']:
                        raise SalesValidationError(f"المخزن المحدد للبند {item.get('item_name')} غير مرتبط بحساب في شجرة الحسابات.")
                    
                    inventory_account_id = wh_details['chart_of_account_id']
                    inventory_credits[inventory_account_id] = inventory_credits.get(inventory_account_id, 0) + line_cogs

        if cogs_debits:
            cogs_journal_lines = []
            for acc_id, total_cogs in cogs_debits.items():
                cogs_journal_lines.append({'account_id': acc_id, 'debit_amount': round(total_cogs, 2), 'credit_amount': 0, 'description': "إثبات تكلفة البضاعة المباعة"})
            for acc_id, total_inv in inventory_credits.items():
                cogs_journal_lines.append({'account_id': acc_id, 'debit_amount': 0, 'credit_amount': round(total_inv, 2), 'description': "صرف بضاعة من المخزن"})

            journal_cogs_id = self.accounting_manager.create_journal_entry(
                journal_date=invoice_header['invoice_date'], 
                description=f"قيد تكلفة فاتورة {invoice_header.get('invoice_number')}",
                lines_data=cogs_journal_lines, 
                user_id=user_id, 
                source_doc_type='SalesInvoice_COGS', 
                source_doc_id=invoice_id, 
                is_transaction_part=is_transaction_part
            )
        
        # 3. ربط أرقام القيود بالفاتورة
        self.db_manager.execute_query(
            "UPDATE SalesInvoices SET journal_id_revenue = ?, journal_id_cogs = ? WHERE id = ?",
            (journal_rev_id, journal_cogs_id, invoice_id), is_transaction_part=is_transaction_part
        )
        return True


    def _reverse_journal_entry(self, journal_id, user_id, is_transaction_part=False):
        """
        (دالة مساعدة جديدة)
        تنشئ قيدًا عكسيًا لقيد موجود.
        """
        original_journal = self.db_manager.execute_query("SELECT * FROM Journals WHERE id = ?", (journal_id,), fetch_one=True, is_transaction_part=is_transaction_part)
        original_lines = self.db_manager.execute_query("SELECT * FROM JournalEntryLines WHERE journal_id = ?", (journal_id,), fetch_all=True, is_transaction_part=is_transaction_part)
        
        if not original_journal or not original_lines:
            raise SalesValidationError(f"القيد الأصلي {journal_id} غير موجود لإنشاء قيد عكسي.")

        reversed_lines = []
        for line in original_lines:
            reversed_lines.append({'account_id': line['account_id'], 'debit': line['credit_amount'], 'credit': line['debit_amount']})
        
        reversed_journal_data = {
            'date': date.today().strftime('%Y-%m-%d'),
            'description': f"قيد عكسي للقيد رقم: {original_journal['journal_number']}",
            'source_document_type': 'JournalReversalsales',
            'source_document_id': journal_id
        }
        
        reversed_journal_id = self._create_journal_entry(reversed_journal_data, reversed_lines, user_id, is_transaction_part=is_transaction_part)
        
        # تحديث القيد الأصلي لربطه بالقيد العكسي
        self.db_manager.execute_query("UPDATE Journals SET is_reversed = 1, reversed_at = CURRENT_TIMESTAMP, reversed_by_journal_id = ? WHERE id = ?",
                                    (reversed_journal_id, journal_id), is_transaction_part=is_transaction_part)
        return reversed_journal_id
    
    # في ملف sales_manager.py، داخل كلاس SalesManager

    def _get_system_account_id(self, account_key: str) -> int:
        """
        (دالة مساعدة جديدة)
        تجلب معرف الحساب من شجرة الحسابات بناءً على رمز محدد مسبقًا.
        هذه الدالة مهمة لجعل الكود مرنًا وغير معتمد على أرقام ID ثابتة.
        """
        # هذا القاموس يربط بين مفاتيح منطقية وأكواد الحسابات الفعلية في شجرة الحسابات لديك
        account_map = {
            'ACCOUNTS_RECEIVABLE_CONTROL': '112000', # الذمم المدينة (العملاء)
            'SALES_TAX_PAYABLE_ACCOUNT': '214000',   # ضريبة القيمة المضافة على المبيعات (المستحقة)
            'SALES_DISCOUNT_ACCOUNT': '430000', 
            'SALES_RETURNS_ALLOWANCES':'420000',
            'SALES_REVENUE_ACCOUNT': '411000',        # حساب إيراد المبيعات الرئيسي
            'CASH_FUND_ACCOUNT': '111101' 

                      # الخصم المسموح به
        }
        
        code = account_map.get(account_key)
        if not code:
            raise SalesValidationError(f"مفتاح الحساب غير معروف في النظام: {account_key}")
        
        # استعلام لجلب الـ ID بناءً على الكود
        acc_row = self.db_manager.execute_query(
            "SELECT id FROM ChartOfAccounts WHERE account_code = ?", (code,), fetch_one=True
        )
        
        if not acc_row:
            raise SalesValidationError(f"الحساب بالكود {code} (المفتاح: {account_key}) غير موجود في شجرة الحسابات. يرجى التأكد من تهيئة شجرة الحسابات بشكل صحيح.")
            
        return acc_row['id']
        

    
    def cancel_sales_invoice(self, invoice_id, user_id, reason):
        """
        (دالة مُعدلة)
        إلغاء فاتورة مبيعات، مع عكس القيود والمخزون إذا كانت مرحّلة.
        """
        try:
            self.db_manager.begin_transaction()
            inv = self.db_manager.execute_query("SELECT * FROM SalesInvoices WHERE id = ?", (invoice_id,), fetch_one=True)
            if not inv: raise SalesValidationError("الفاتورة غير موجودة.")
            if inv['status'] == 'Cancelled': raise SalesWorkflowError("الفاتورة ملغاة بالفعل.")

            if inv['status'] == 'Posted':
    # ...
                items = self.db_manager.execute_query("SELECT * FROM SalesInvoiceItems WHERE sales_invoice_id = ?", (invoice_id,), fetch_all=True)
                for item_row in items:
                    item = dict(item_row) # التأكد من أننا نتعامل مع قاموس
                    item_details = self.get_item_details_for_so(item['item_id'])
                    if item_details and item_details['item_type'] == 'Stockable':
                        # التحقق من أن البند يحتوي على مخزن
                        if not item.get('warehouse_id'):
                            raise SalesValidationError(f"لا يمكن عكس حركة المخزون للبند {item.get('item_code')} لأنه لا يحتوي على مخزن محدد في الفاتورة.")

                        # استخدام item['warehouse_id'] بدلاً من inv['warehouse_id']
                        self.db_manager.execute_query("UPDATE ItemWarehouseStock SET current_quantity = current_quantity + ? WHERE item_id = ? AND warehouse_id = ?",
                                                    (item['quantity'], item['item_id'], item['warehouse_id']), is_transaction_part=True)
                        # إضافة حركة مخزون عكسية (إرجاع) مع استخدام المخزن الصحيح
                        self.db_manager.execute_query("INSERT INTO InventoryTransactions (item_id, warehouse_id, transaction_type, transaction_date, quantity_in, unit_cost, total_value, reference_document_type, reference_document_id) VALUES (?, ?, 'Sale Return', ?, ?, ?, ?, 'SalesInvoice', ?)",
                                                    (item['item_id'], item['warehouse_id'], inv['invoice_date'], item['quantity'], item['cogs_per_unit'], float(item['quantity']) * float(item['cogs_per_unit']), invoice_id), is_transaction_part=True)

                # 2. عكس القيود المحاسبية
                if inv['journal_id_revenue']:
                    self._reverse_journal_entry(inv['journal_id_revenue'], user_id, is_transaction_part=True)
                if inv['journal_id_cogs']:
                    self._reverse_journal_entry(inv['journal_id_cogs'], user_id, is_transaction_part=True)

            # تحديث حالة الفاتورة إلى "ملغاة"
            update_query = "UPDATE SalesInvoices SET status = 'Cancelled', cancellation_reason = ?, cancelled_at = CURRENT_TIMESTAMP, cancelled_by_user_id = ? WHERE id = ?"
            self.db_manager.execute_query(update_query, (reason, user_id, invoice_id), is_transaction_part=True)
            
            # (اختياري) إعادة فتح أمر البيع إذا كان مرتبطاً
            if inv['sales_order_id']:
                self.db_manager.execute_query("UPDATE SalesOrders SET status = 'Confirmed' WHERE id = ?", (inv['sales_order_id'],), is_transaction_part=True)


            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("INVOICE_CANCELLED", invoice_id, "SalesInvoices", {'reason': reason}, user_id)

            return True, "تم إلغاء الفاتورة بنجاح."
        except (SalesValidationError, SalesWorkflowError) as e:
            self.db_manager.rollback_transaction()
            return False, str(e)
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return False, f"فشل في إلغاء الفاتورة: {e}"

    def print_sales_invoice(self, invoice_id, user_id):
        """
        إعداد بيانات فاتورة للطباعة.
        الطباعة الفعلية (مثل PDF) تتطلب مكتبة إضافية.
        """
        header, items = self.get_sales_invoice_details(invoice_id)
        if not header:
            return None, "لم يتم العثور على تفاصيل الفاتورة للطباعة."

        # يمكنك إضافة تفاصيل الشركة هنا إذا لزم الأمر
        company_details = {"name": "اسم شركتك", "address": "عنوان شركتك", "phone": "رقم الهاتف", "tax_id": "الرقم الضريبي"}

        print_content = f"--- فاتورة مبيعات ---\n"
        print_content += f"شركة: {company_details['name']}\n"
        print_content += f"العنوان: {company_details['address']} | الهاتف: {company_details['phone']}\n"
        print_content += f"الرقم الضريبي: {company_details['tax_id']}\n"
        print_content += "----------------------------------------\n"
        print_content += f"رقم الفاتورة: {header['invoice_number']}\n"
        print_content += f"تاريخ الفاتورة: {header['invoice_date']}\n"
        print_content += f"تاريخ الاستحقاق: {header.get('due_date', '-')}\n"
        print_content += f"العميل: {header['customer_name']}\n"
        if header.get('sales_order_number'):
            print_content += f"أمر البيع المرجعي: {header['sales_order_number']}\n"
        print_content += f"العملة: {header['currency_code']}\n"
        print_content += "----------------------------------------\n"
        print_content += "البنود:\n"
        print_content += f"{'الصنف':<30} | {'الكمية':>7} | {'السعر':>10} | {'الإجمالي':>12}\n"
        print_content += "-" * 65 + "\n"
        for item in items:
            line_total = item['quantity'] * item['unit_price'] # تبسيط، يجب أخذ الخصم والضريبة في الاعتبار
            print_content += f"{item['item_name'] + ' (' + item['item_code'] + ')':<30} | {item['quantity']:>7.2f} | {item['unit_price']:>10.2f} | {item.get('total_line_amount', line_total):>12.2f}\n"
        print_content += "-" * 65 + "\n"
        print_content += f"{'الإجمالي الفرعي:':>52} {header.get('subtotal_amount', 0.0):>12.2f}\n"
        print_content += f"{'الخصم:':>52} {header.get('discount_amount', 0.0):>12.2f}\n"
        print_content += f"{'الضريبة:':>52} {header.get('tax_amount', 0.0):>12.2f}\n"
        print_content += f"{'الإجمالي الكلي:':>52} {header['total_amount']:>12.2f}\n"
        print_content += "----------------------------------------\n"
        if header.get('notes'):
            print_content += f"ملاحظات: {header['notes']}\n"
        print_content += f"تمت الطباعة بواسطة المستخدم ID: {user_id} في: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        
        # في تطبيق حقيقي، ستقوم بإنشاء PDF هنا
        # import fpdf
        # pdf = fpdf.FPDF()
        # pdf.add_page()
        # # ... إضافة محتوى للـ PDF ...
        # pdf_file_path = f"/tmp/invoice_{header['invoice_number']}.pdf"
        # pdf.output(pdf_file_path, "F")
        # return pdf_file_path, "تم إنشاء ملف PDF للفاتورة."
        
        return print_content, "تم تجهيز بيانات الفاتورة للطباعة (كنص)."
    
    # In file: sales_manager.py

    def _reverse_inventory_update_for_invoice(self, old_invoice_header, old_invoice_items, user_id, is_transaction_part=False):
        """
        (دالة مساعدة مُحدثة) 
        تعكس حركات المخزون لفاتورة قديمة باستخدام الكمية الأساسية.
        """
        for item in old_invoice_items:
            item_details = self.get_item_details_for_so(item['item_id'])
            if item_details and item_details['item_type'] == 'Stockable':
                warehouse_id = item.get('warehouse_id')
                if not warehouse_id: continue 
                
                # استخدام quantity_in_base_unit (الكمية التي تم خصمها فعلياً من المخزون)
                qty_to_return_base = float(item.get('quantity_in_base_unit', item.get('quantity', 0)))
                
                # إعادة الكمية إلى المخزون (تحديث مباشر للرصيد)
                self.db_manager.execute_query(
                    "UPDATE ItemWarehouseStock SET current_quantity = current_quantity + ? WHERE item_id = ? AND warehouse_id = ?",
                    (qty_to_return_base, item['item_id'], warehouse_id), 
                    is_transaction_part=is_transaction_part
                )

                # تسجيل حركة عكسية
                self.inventory_manager.record_inventory_transaction(
                    item_id=item['item_id'],
                    warehouse_id=warehouse_id,
                    transaction_type='Sale Cancel (Return)', 
                    quantity_change=qty_to_return_base, 
                    unit_cost=float(item.get('cogs_per_unit', 0)),
                    reference_document_type='SalesInvoice',
                    reference_document_id=old_invoice_header['id'],
                    transaction_date=date.today().strftime('%Y-%m-%d'),
                    notes=f"عكس حركة مخزون لإلغاء/تعديل الفاتورة رقم {old_invoice_header['invoice_number']}",
                    is_transaction_part=is_transaction_part
                )
        
  

    # في ملف: modules/sales/sales_manager.py

    def update_sales_invoice(self, invoice_id, new_header_data, new_items_data, user_id):
        """
        (النسخة النهائية والمصححة - Multi-UoM)
        تحديث فاتورة يدوية. تم إصلاح خطأ الأعمدة غير الموجودة.
        """
        self.db_manager.begin_transaction()
        try:
            old_header, old_items = self.get_sales_invoice_details(invoice_id)
            if not old_header: raise SalesValidationError("الفاتورة غير موجودة.")
            
            if old_header['invoice_type'] != 'Standard': raise SalesWorkflowError("لا يمكن تعديل فاتورة مرتبطة بأمر بيع.")
            if old_header['status'] == 'Cancelled': raise SalesWorkflowError("لا يمكن تعديل فاتورة ملغاة.")

            if old_header['status'] == 'Posted':
                # عكس العمليات السابقة (مخزون وقيود)
                self._reverse_inventory_update_for_invoice(old_header, old_items, user_id, is_transaction_part=True)
                if old_header.get('journal_id_revenue'):
                    self.accounting_manager.reverse_journal_entry(old_header['journal_id_revenue'], user_id, is_transaction_part=True)
                if old_header.get('journal_id_cogs'):
                    self.accounting_manager.reverse_journal_entry(old_header['journal_id_cogs'], user_id, is_transaction_part=True)

            # 1. حساب الإجماليات
            subtotal = sum(float(i.get('quantity',0)) * float(i.get('unit_price',0)) for i in new_items_data)
            items_discount = sum(float(i.get('discount_amount', 0.0)) for i in new_items_data)
            overall_discount = float(new_header_data.get('overall_discount_amount', 0.0))
            total_amount = subtotal - items_discount - overall_discount
            
            customer_id_for_db = new_header_data['payee_id'] if new_header_data['payee_type'] == 'customer' else None

            # 2. تحديث الرأس
            update_header_query = """
                UPDATE SalesInvoices SET
                    customer_id=?, payee_type=?, payee_id=?, invoice_date=?, due_date=?, currency_id=?,
                    subtotal_amount=?, discount_amount=?, tax_amount=?, total_amount=?,
                    amount_due=?, notes=?, updated_at=CURRENT_TIMESTAMP,
                    journal_id_revenue=NULL, journal_id_cogs=NULL
                WHERE id=?
            """
            self.db_manager.execute_query(update_header_query, (
                customer_id_for_db, new_header_data['payee_type'], new_header_data['payee_id'],
                new_header_data['invoice_date'], new_header_data['due_date'], 
                new_header_data['currency_id'], subtotal, overall_discount, 0.0, total_amount, 
                total_amount, new_header_data['notes'], invoice_id
            ), is_transaction_part=True)
            
            # 3. إعادة إنشاء البنود
            self.db_manager.execute_query("DELETE FROM SalesInvoiceItems WHERE sales_invoice_id = ?", (invoice_id,), is_transaction_part=True)
            
            # --- التعديل هنا: إزالة quantity و unit_price من الاستعلام ---
            item_insert_query = """
                INSERT INTO SalesInvoiceItems (
                    sales_invoice_id, item_id, description, 
                    unit_of_measure_id, quantity_in_selected_unit, price_in_selected_unit, quantity_in_base_unit,
                    discount_percentage, discount_amount, tax_rate, tax_amount, 
                    subtotal, total_line_amount, warehouse_id, cogs_per_unit
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            for item in new_items_data:
                # التحويل للوحدة الأساسية
                conversion_factor = self._get_conversion_factor(item['item_id'], item['unit_of_measure_id'], is_transaction_part=True)
                qty_selected = float(item.get('quantity', 0))
                qty_base = qty_selected * conversion_factor
                price_selected = float(item.get('unit_price', 0))
                
                item_subtotal = qty_selected * price_selected
                item['cogs_per_unit'] = self._get_item_cost(item['item_id'], item['warehouse_id'], is_transaction_part=True)

                self.db_manager.execute_query(item_insert_query, (
                    invoice_id, item['item_id'], item['description'], 
                    item['unit_of_measure_id'], qty_selected, price_selected, qty_base,
                    item.get('discount_percentage',0), item.get('discount_amount',0), 0.0, 0.0, 
                    item_subtotal, item.get('total_line_amount',0), item['warehouse_id'], item['cogs_per_unit']
                ), is_transaction_part=True)

            if old_header['status'] == 'Posted':
                # إعادة الترحيل بالبيانات الجديدة
                new_header_data_full, new_items_data_full = self.get_sales_invoice_details(invoice_id)
                self._update_inventory_on_sale(new_header_data_full, new_items_data_full, is_transaction_part=True)
                self._create_accounting_entries_for_direct_invoice(invoice_id, user_id, is_transaction_part=True)

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("INVOICE_UPDATED", invoice_id, "SalesInvoices", {'previous_status': old_header['status']}, user_id)
            return invoice_id, "تم تحديث الفاتورة بنجاح."

        except (SalesValidationError, SalesWorkflowError) as e:
            self.db_manager.rollback_transaction(); return None, str(e)
        except Exception as e:
            self.db_manager.rollback_transaction(); traceback.print_exc(); return None, f"فشل تحديث الفاتورة: {e}"
        
    def _reverse_inventory_update_for_return(self, return_header, return_items, user_id, is_transaction_part=False):
        """(دالة مساعدة جديدة) تعكس حركات المخزون لمرتجع مبيعات معتمد عند إلغائه."""
        if not return_header.get('restock_items'):
            return # لا يوجد شيء لفعله إذا لم يتم إعادة الأصناف للمخزون أصلاً

        for item in return_items:
            item_details = self.get_item_details_for_so(item['item_id'])
            if item_details and item_details['item_type'] == 'Stockable':
                warehouse_id = item.get('warehouse_id')
                if not warehouse_id: continue
                
                # خصم الكمية من المخزون (عكس الإضافة التي تمت)
                self.inventory_manager.record_inventory_transaction(
                    item_id=item['item_id'],
                    warehouse_id=warehouse_id,
                    transaction_type='Sales Return Reversal', # نوع حركة واضح
                    quantity_change=-float(item['quantity_returned']), # كمية سالبة للخصم
                    unit_cost=self._get_item_cost(item['item_id'], warehouse_id, is_transaction_part=True),
                    reference_document_type='SalesReturn',
                    reference_document_id=return_header['id'],
                    transaction_date=date.today().strftime('%Y-%m-%d'),
                    notes=f"إلغاء مرتجع المبيعات رقم {return_header['return_number']}",
                    is_transaction_part=is_transaction_part
                )

    # In file: sales_manager.py

    def cancel_sales_return(self, return_id, user_id, reason="إلغاء من قبل المستخدم"):
        """
        (دالة جديدة ومكتملة)
        إلغاء مرتجع مبيعات مع عكس كل العمليات المحاسبية والمخزنية.
        """
        self.db_manager.begin_transaction()
        try:
            # 1. جلب بيانات المرتجع والتحقق من حالته
            return_data = self.get_sales_return_details(return_id)
            header = return_data.get('header')
            items = return_data.get('items')

            if not header:
                raise SalesValidationError("مرتجع المبيعات غير موجود.")
            
            if header['status'] not in ['Draft', 'Approved']:
                raise SalesWorkflowError(f"لا يمكن إلغاء مرتجع في حالة '{header['status']}'.")

            # 2. إذا كان المرتجع معتمداً، قم بعكس العمليات
            if header['status'] == 'Approved':
                # عكس حركة المخزون
                self._reverse_inventory_update_for_return(header, items, user_id, is_transaction_part=True)
                
                # عكس القيود المحاسبية
                if header.get('journal_id_return'):
                    self.accounting_manager.reverse_journal_entry(header['journal_id_return'], user_id, is_transaction_part=True)
                if header.get('journal_id_inventory'):
                    self.accounting_manager.reverse_journal_entry(header['journal_id_inventory'], user_id, is_transaction_part=True)

            # 3. تحديث حالة المرتجع إلى "ملغى"
            update_query = """
                UPDATE SalesReturns SET 
                    status = 'Cancelled', 
                    cancelled_by_user_id = ?, 
                    cancellation_date = CURRENT_TIMESTAMP,
                    cancellation_reason = ?
                WHERE id = ?
            """
            self.db_manager.execute_query(update_query, (user_id, reason, return_id), is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("SALES_RETURN_CANCELLED", return_id, "SalesReturns", {'reason': reason}, user_id)
            return True, "تم إلغاء مرتجع المبيعات بنجاح."

        except (SalesValidationError, SalesWorkflowError) as e:
            self.db_manager.rollback_transaction()
            return False, str(e)
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return False, f"فشل إلغاء مرتجع المبيعات: {e}"
            
        
    def get_all_sales_quotations(self):
        """
        جلب جميع عروض الأسعار (بدون تفاصيل البنود لكل عرض).
        """
        query = """
            SELECT sq.id, sq.quotation_number, sq.quotation_date, c.full_name_company as customer_name,
                sq.total_amount, sq.status, curr.currency_code
            FROM SalesQuotations sq
            LEFT JOIN Customers c ON sq.customer_id = c.id
            LEFT JOIN Currencies curr ON sq.currency_id = curr.id
            ORDER BY sq.quotation_date DESC, sq.quotation_number DESC
        """
        # Assuming self.db_manager is accessible in this class
        results = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in results] if results else []


    def get_all_sales_quotations_summary(self, filters: dict = None):
        """
        (دالة جديدة)
        تجلب ملخص بيانات عروض الأسعار بناءً على الفلاتر.
        """
        query_parts = ["""
            SELECT
                sq.id, sq.quotation_number, c.full_name_company as customer_name,
                sq.quotation_date, sq.total_amount, curr.currency_code, sq.status
            FROM SalesQuotations sq
            LEFT JOIN Customers c ON sq.customer_id = c.id
            LEFT JOIN Currencies curr ON sq.currency_id = curr.id
            WHERE 1=1
        """]
        params = {}
        if filters:
            if filters.get('start_date'):
                query_parts.append("AND sq.quotation_date >= :start_date")
                params['start_date'] = filters['start_date']
            if filters.get('end_date'):
                query_parts.append("AND sq.quotation_date <= :end_date")
                params['end_date'] = filters['end_date']
            if filters.get('customer_id'):
                query_parts.append("AND sq.customer_id = :customer_id")
                params['customer_id'] = filters['customer_id']
            if filters.get('status'):
                query_parts.append("AND sq.status = :status")
                params['status'] = filters['status']

        query_parts.append("ORDER BY sq.quotation_date DESC, sq.id DESC")
        final_query = " ".join(query_parts)
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []


    def get_sales_orders_for_delivery(self, filters: dict = None):
        """
        (دالة جديدة)
        تجلب أوامر البيع الجاهزة للتسليم بناءً على الفلاتر (العميل، المخزن، التاريخ).
        """
        query_parts = ["""
            SELECT DISTINCT
                so.id, so.order_number, c.full_name_company as customer_name,
                so.order_date, w.id as warehouse_id, w.name as warehouse_name, so.status
            FROM SalesOrders so
            JOIN Customers c ON so.customer_id = c.id
            JOIN Warehouses w ON so.warehouse_id = w.id
            WHERE 
                so.status IN ('Confirmed', 'Partially Shipped')
        """]
        params = {}
        if filters:
            if filters.get('customer_id'):
                query_parts.append("AND so.customer_id = :customer_id")
                params['customer_id'] = filters['customer_id']
            if filters.get('warehouse_id'):
                query_parts.append("AND so.warehouse_id = :warehouse_id")
                params['warehouse_id'] = filters['warehouse_id']
            if filters.get('start_date'):
                query_parts.append("AND so.order_date >= :start_date")
                params['start_date'] = filters['start_date']
            if filters.get('end_date'):
                query_parts.append("AND so.order_date <= :end_date")
                params['end_date'] = filters['end_date']
                
        query_parts.append("ORDER BY so.order_date, so.id")
        final_query = " ".join(query_parts)
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []

 

    def create_delivery_note_from_so(self, so_ids: list[int], dn_header_data: dict, user_id: int):
        """
        (النسخة المصححة)
        تنشئ مذكرة تسليم واحدة من أمر بيع واحد أو أكثر.
        تقوم الآن بإدراج warehouse_id لكل بند في مذكرة التسليم.
        """
        if not so_ids:
            return None, "يجب تحديد أمر بيع واحد على الأقل."

        try:
            self.db_manager.begin_transaction()

            # 1. جلب بيانات الرأس والتحقق من تطابق العميل والمخزن
            headers = []
            for so_id in so_ids:
                header, _ = self.get_sales_order_details(so_id)
                if not header: raise SalesValidationError(f"أمر البيع ID {so_id} غير موجود.")
                if header['status'] not in ['Confirmed', 'Partially Shipped']:
                    raise SalesWorkflowError(f"أمر البيع {header['order_number']} ليس في حالة تسمح بالتسليم.")
                headers.append(header)

            first_header = headers[0]
            customer_id = first_header['customer_id']
            warehouse_id = first_header['warehouse_id'] # هذا هو المخزن الذي سنستخدمه

            if not all(h['customer_id'] == customer_id for h in headers):
                raise SalesValidationError("لا يمكن دمج أوامر بيع لعملاء مختلفين في مذكرة تسليم واحدة.")
            if not all(h['warehouse_id'] == warehouse_id for h in headers):
                raise SalesValidationError("لا يمكن دمج أوامر بيع من مخازن مختلفة في مذكرة تسليم واحدة.")
            if not warehouse_id:
                raise SalesValidationError("المخزن غير محدد في أوامر البيع المصدر.")


            # 2. تجميع كل البنود القابلة للتسليم
            items_to_deliver = []
            for so_id in so_ids:
                items_for_this_so = self.get_sales_order_items_for_delivery(so_id)
                items_to_deliver.extend(items_for_this_so)
            
            if not items_to_deliver:
                raise SalesValidationError("لا توجد بنود متبقية للتسليم في أوامر البيع المحددة.")

            # 3. إنشاء رأس مذكرة التسليم
            dn_header_data['delivery_note_number'] = self.generate_delivery_note_number()
            dn_header_data['customer_id'] = customer_id
            dn_header_data['warehouse_id'] = warehouse_id
            dn_header_data['created_by_user_id'] = user_id
            dn_header_data['sales_order_id'] = so_ids[0]
            dn_header_data.setdefault('status', 'Draft')
            
            header_query = """
                INSERT INTO DeliveryNotes (
                    delivery_note_number, sales_order_id, ship_date, customer_id, 
                    shipping_details, warehouse_id, status, notes, created_by_user_id
                ) VALUES (
                    :delivery_note_number, :sales_order_id, :ship_date, :customer_id,
                    :shipping_details, :warehouse_id, :status, :notes, :created_by_user_id
                )
            """
            dn_id = self.db_manager.execute_query(header_query, dn_header_data, is_transaction_part=True)
            if not dn_id: raise DatabaseError("فشل في إنشاء رأس مذكرة التسليم.")

            # 4. إضافة البنود إلى مذكرة التسليم وتحديث كميات أوامر البيع
            # *** تعديل هنا: إضافة warehouse_id إلى الاستعلام ***
            item_query = """
                INSERT INTO DeliveryNoteItems (
                    delivery_note_id, sales_order_item_id, item_id, 
                    quantity_shipped, unit_of_measure_id, notes, warehouse_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            for item in items_to_deliver:
                # *** تعديل هنا: إضافة warehouse_id إلى المعاملات ***
                item_params = (
                    dn_id, item['so_item_id'], item['item_id'],
                    item['balance_quantity'],
                    item['unit_of_measure_id'], None,
                    warehouse_id  # تمرير معرف المخزن المشترك لكل بند
                )
                self.db_manager.execute_query(item_query, item_params, is_transaction_part=True)
                
                update_soi_query = "UPDATE SalesOrderItems SET quantity_shipped = quantity_shipped + ? WHERE id = ?"
                self.db_manager.execute_query(update_soi_query, (item['balance_quantity'], item['so_item_id']), is_transaction_part=True)

            # 5. تحديث حالة جميع أوامر البيع المصدر
            for so_id in so_ids:
                self._update_sales_order_status_after_delivery(so_id, is_transaction_part=True)

            self.db_manager.commit_transaction()
            # إرجاع قاموس يحتوي على ID والرقم لسهولة الاستخدام في الواجهة
            return {"dn_id": dn_id, "dn_number": dn_header_data['delivery_note_number']}, "تم إنشاء مذكرة التسليم بنجاح."

        except (SalesValidationError, SalesWorkflowError, DatabaseError) as e:
            self.db_manager.rollback_transaction()
            return None, str(e)
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return None, f"حدث خطأ غير متوقع: {e}"


    def get_past_pos_receipts_summary(self, filters):
        base_query = """
            SELECT
                pr.id, pr.receipt_number, pr.receipt_date,
                COALESCE(c.full_name_company, c.full_name_person, 'عميل نقدي') as customer_name,
                pr.total_amount, pr.status, u.username as user_name
            FROM POSReceipts pr
            LEFT JOIN Customers c ON pr.customer_id = c.id
            JOIN Users u ON pr.created_by_user_id = u.id
        """
        where_clauses = []
        params = {}

        if filters.get("date_from"):
            where_clauses.append("DATE(pr.receipt_date) >= DATE(:date_from)")
            params["date_from"] = filters["date_from"]
        if filters.get("date_to"):
            where_clauses.append("DATE(pr.receipt_date) <= DATE(:date_to)")
            params["date_to"] = filters["date_to"]
        if filters.get("customer_query"):
            # This might need to search in both full_name_company and full_name_person
            where_clauses.append("(c.full_name_company LIKE :customer_like OR c.full_name_person LIKE :customer_like OR (pr.customer_id IS NULL AND 'عميل نقدي' LIKE :customer_like))")
            params["customer_like"] = f"%{filters['customer_query']}%"
        if filters.get("status") and filters["status"] != "الكل":
            where_clauses.append("pr.status = :status")
            params["status"] = filters["status"]
        
        if where_clauses:
            base_query += " WHERE " + " AND ".join(where_clauses)
        
        base_query += " ORDER BY pr.receipt_date DESC, pr.id DESC"
        
        try:
            return self.db_manager.execute_query(base_query, params, fetch_all=True)
        except Exception as e:
            print(f"Error fetching past POS receipts: {e}")
            return []

    def _get_conversion_factor(self, item_id: int, from_uom_id: int, is_transaction_part: bool = False) -> float:
        """
        (دالة مساعدة)
        تجلب معامل التحويل من وحدة معينة إلى الوحدة الأساسية للصنف.
        """
        if not from_uom_id:
            raise ValueError("يجب توفير معرف وحدة القياس (from_uom_id).")

        # أولاً، نحصل على الوحدة الأساسية للصنف
        base_uom_row = self.db_manager.execute_query(
            "SELECT base_unit_of_measure_id FROM Items WHERE id = ?",
            (item_id,), fetch_one=True, is_transaction_part=is_transaction_part
        )
        if not base_uom_row:
            raise ValueError(f"لم يتم العثور على الصنف بالمعرف: {item_id}")

        base_uom_id = base_uom_row['base_unit_of_measure_id']

        # إذا كانت الوحدة المطلوبة هي نفسها الوحدة الأساسية، فمعامل التحويل هو 1
        if int(from_uom_id) == int(base_uom_id):
            return 1.0

        # إذا كانت مختلفة، نبحث عن معامل التحويل في جدول التحويلات
        # نفترض أن to_uom_id في الجدول هو دائمًا الوحدة الأساسية
        conversion_row = self.db_manager.execute_query(
            "SELECT conversion_factor FROM UnitOfMeasureConversions WHERE item_id = ? AND from_uom_id = ? AND to_uom_id = ?",
            (item_id, from_uom_id, base_uom_id), fetch_one=True, is_transaction_part=is_transaction_part
        )

        if conversion_row and conversion_row['conversion_factor'] is not None:
            factor = float(conversion_row['conversion_factor'])
            if factor == 0:
                 raise ValueError(f"معامل التحويل المعرف للصنف {item_id} من الوحدة {from_uom_id} هو صفر، وهذا غير مسموح.")
            return factor

        # إذا لم يتم العثور على تحويل، فهذا خطأ في البيانات
        # محاولة البحث عن التحويل العكسي (من الأساسية إلى الوحدة المطلوبة)
        reverse_conversion_row = self.db_manager.execute_query(
            "SELECT conversion_factor FROM UnitOfMeasureConversions WHERE item_id = ? AND from_uom_id = ? AND to_uom_id = ?",
            (item_id, base_uom_id, from_uom_id), fetch_one=True, is_transaction_part=is_transaction_part
        )
        if reverse_conversion_row and reverse_conversion_row['conversion_factor'] is not None:
             reverse_factor = float(reverse_conversion_row['conversion_factor'])
             if reverse_factor == 0:
                 raise ValueError(f"معامل التحويل العكسي المعرف للصنف {item_id} إلى الوحدة {from_uom_id} هو صفر، وهذا غير مسموح.")
             return 1.0 / reverse_factor # إرجاع مقلوب المعامل

        raise ValueError(f"لم يتم العثور على معامل تحويل (أو عكسي) معرف للصنف {item_id} بين الوحدة {from_uom_id} والوحدة الأساسية {base_uom_id}.")
    
    def get_sales_quotation_details(self, sq_id):
        """
        (دالة مُعدلة لدعم الوحدات المتعددة)
        جلب تفاصيل عرض السعر.
        """
        header_query = """
            SELECT sq.*, c.full_name_company as customer_name, curr.currency_code, pt.name as payment_term_name
            FROM SalesQuotations sq
            LEFT JOIN Customers c ON sq.customer_id = c.id
            LEFT JOIN Currencies curr ON sq.currency_id = curr.id
            LEFT JOIN PaymentTerms pt ON sq.payment_term_id = pt.id
            WHERE sq.id = ?
        """
        header = self.db_manager.execute_query(header_query, (sq_id,), fetch_one=True)
        if not header: return None, None

        items_query = """
            SELECT 
                sqi.id,
                sqi.item_id,
                sqi.warehouse_id,
                sqi.description,
                sqi.unit_of_measure_id,
                sqi.quantity_in_selected_unit,
                sqi.price_in_selected_unit,
                sqi.quantity_in_base_unit,
                sqi.discount_percentage,
                sqi.discount_amount,
                sqi.tax_rate,
                sqi.tax_amount,
                sqi.total_line_amount,
                i.item_code, 
                i.name_ar as item_name, 
                uom.name as unit_name,
                w.name as warehouse_name
            FROM SalesQuotationItems sqi
            JOIN Items i ON sqi.item_id = i.id
            JOIN UnitOfMeasures uom ON sqi.unit_of_measure_id = uom.id
            LEFT JOIN Warehouses w ON sqi.warehouse_id = w.id
            WHERE sqi.sales_quotation_id = ?
        """
        items = self.db_manager.execute_query(items_query, (sq_id,), fetch_all=True)
        return dict(header) if header else None, [dict(item) for item in items] if items else []

    def update_sales_quotation(self, sq_id, sq_header_data, sq_items_data, user_id):
        """
        (دالة مُعدلة لدعم الوحدات المتعددة)
        تحديث عرض سعر موجود.
        """
        current_sq_status_row = self.db_manager.execute_query("SELECT status FROM SalesQuotations WHERE id = ?", (sq_id,), fetch_one=True)
        if not current_sq_status_row: return None, "عرض السعر غير موجود."
        if current_sq_status_row['status'] != 'Draft': return None, f"لا يمكن تعديل عرض سعر في حالة '{current_sq_status_row['status']}'."
        
        try:
            self.db_manager.begin_transaction()
            sq_header_data['total_amount'] = sum(float(item.get('total_line_amount', 0.0)) for item in sq_items_data)
            
            header_update_query = """
                UPDATE SalesQuotations SET
                    customer_id = :customer_id, quotation_date = :quotation_date,
                    expiry_date = :expiry_date, currency_id = :currency_id,
                    payment_term_id = :payment_term_id, total_amount = :total_amount, 
                    notes = :notes, updated_at = CURRENT_TIMESTAMP
                WHERE id = :sq_id AND status = 'Draft'
            """
            header_params = { **sq_header_data, 'sq_id': sq_id } # دمج القاموس مع المعرف
            rows_affected = self.db_manager.execute_query(header_update_query, header_params, is_transaction_part=True)
            if rows_affected == 0: raise Exception("فشل تحديث رأس عرض السعر أو أنه ليس مسودة.")

            self.db_manager.execute_query("DELETE FROM SalesQuotationItems WHERE sales_quotation_id = ?", (sq_id,), is_transaction_part=True)

            item_insert_query = """
                INSERT INTO SalesQuotationItems (
                    sales_quotation_id, item_id, warehouse_id, description, 
                    unit_of_measure_id, quantity_in_selected_unit, price_in_selected_unit, quantity_in_base_unit,
                    discount_percentage, discount_amount, tax_rate, tax_amount,
                    total_line_amount
                ) VALUES (
                    :sales_quotation_id, :item_id, :warehouse_id, :description, 
                    :unit_of_measure_id, :quantity_in_selected_unit, :price_in_selected_unit, :quantity_in_base_unit,
                    :discount_percentage, :discount_amount, :tax_rate, :tax_amount,
                    :total_line_amount
                )
            """
            for item_data in sq_items_data:
                item_data['sales_quotation_id'] = sq_id
                
                # --- بداية منطق الوحدات المتعددة ---
                conversion_factor = self._get_conversion_factor(
                    item_data['item_id'], 
                    item_data['unit_of_measure_id'], 
                    is_transaction_part=True
                )
                item_data['quantity_in_base_unit'] = float(item_data['quantity_in_selected_unit']) * conversion_factor
                # --- نهاية منطق الوحدات المتعددة ---

                if not self.db_manager.execute_query(item_insert_query, item_data, is_transaction_part=True):
                    raise Exception(f"فشل في إضافة بند الصنف المحدث لعرض السعر: {item_data.get('item_id')}")
            
            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("SQ_UPDATED", sq_id, "SalesQuotations", {'number': sq_header_data.get('quotation_number')}, user_id)
            return sq_id, f"تم تحديث عرض السعر رقم {sq_header_data.get('quotation_number', sq_id)} بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return None, f"فشل في تحديث عرض السعر: {e}"
   
    def cancel_sales_quotation(self, sq_id, user_id):
        sq_details = self.db_manager.execute_query("SELECT status FROM SalesQuotations WHERE id = ?", (sq_id,), fetch_one=True)
        if not sq_details: return False, "عرض السعر غير موجود."
        if sq_details['status'] not in ['Draft', 'Confirmed']: return False, f"لا يمكن إلغاء عرض سعر في حالة '{sq_details['status']}'."
        query = "UPDATE SalesQuotations SET status = 'Cancelled', cancelled_by_user_id = ?, cancelled_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
        try:
            rows_affected = self.db_manager.execute_query(query, (user_id, sq_id))
            return rows_affected > 0, "تم إلغاء عرض السعر بنجاح." if rows_affected > 0 else "فشل إلغاء عرض السعر."
        except Exception as e: print(f"Error cancelling SQ {sq_id}: {e}"); return False, "فشل في إلغاء عرض السعر."

    def confirm_sales_quotation(self, sq_id: int, user_id: int):
        """
        تأكيد عرض سعر، وتغيير حالته من 'مسودة' إلى 'مؤكد'.
        """
        # 1. التحقق من الحالة الحالية لعرض السعر
        sq_details = self.db_manager.execute_query(
            "SELECT status FROM SalesQuotations WHERE id = ?", (sq_id,), fetch_one=True
        )

        if not sq_details:
            return False, "عرض السعر غير موجود."

        if sq_details['status'] != 'Draft':
            return False, f"لا يمكن تأكيد عرض سعر في حالة '{sq_details['status']}'."

        # 2. تحديث الحالة في قاعدة البيانات
        query = """
            UPDATE SalesQuotations 
            SET status = 'Confirmed', 
                confirmed_by_user_id = ?, 
                confirmed_at = CURRENT_TIMESTAMP, 
                updated_at = CURRENT_TIMESTAMP 
            WHERE id = ? AND status = 'Draft'
        """
        try:
            # يجب أن تعيد الدالة عدد الصفوف التي تأثرت
            rows_affected = self.db_manager.execute_query(query, (user_id, sq_id))
            
            if rows_affected > 0:
                # تسجيل النشاط (اختياري ولكنه جيد)
                self.activity_logger.log_activity("SQ_CONFIRMED", sq_id, "SalesQuotations", user_id=user_id)
                return True, "تم تأكيد عرض السعر بنجاح."
            else:
                # هذه الحالة قد تحدث إذا قام مستخدم آخر بتغيير الحالة في نفس اللحظة
                return False, "فشل تأكيد عرض السعر (قد تكون الحالة تغيرت)."
        except Exception as e:
            print(f"Error confirming Sales Quotation {sq_id}: {e}")
            return False, f"فشل في تأكيد عرض السعر: {e}"

 

   

    def convert_quotation_to_so(self, sq_id: int, user_id: int):
        """
        (دالة مُعدلة لدعم الوحدات المتعددة)
        تحويل عرض سعر مؤكد إلى أمر بيع أو أكثر.
        """
        try:
            self.db_manager.begin_transaction()

            sq_header, sq_items = self.get_sales_quotation_details(sq_id)
            if not sq_header or not sq_items:
                raise SalesWorkflowError("عرض السعر غير موجود أو لا يحتوي على بنود.")
            if sq_header.get("status") != 'Confirmed':
                raise SalesWorkflowError("لا يمكن تحويل عرض سعر غير مؤكد.")

            items_by_warehouse = {}
            for item in sq_items:
                warehouse_id = item.get("warehouse_id")
                if not warehouse_id: raise SalesValidationError(f"البند '{item.get('item_name')}' لا يحتوي على مخزن محدد.")
                if warehouse_id not in items_by_warehouse: items_by_warehouse[warehouse_id] = []
                items_by_warehouse[warehouse_id].append(item)

            created_so_ids = []
            created_so_numbers = []
            for warehouse_id, items_for_so in items_by_warehouse.items():
                total_amount_for_so = sum(float(i.get('total_line_amount', 0)) for i in items_for_so)
                
                so_header_data = {
                    "order_number": self.generate_so_number(),
                    "customer_id": sq_header["customer_id"], "warehouse_id": warehouse_id,
                    "order_date": datetime.now().strftime("%Y-%m-%d"),
                    "currency_id": sq_header["currency_id"], "total_amount": total_amount_for_so,
                    "status": "Draft", "notes": f"تم التحويل من عرض السعر رقم: {sq_header['quotation_number']}",
                    "sales_quotation_id": sq_id, "created_by_user_id": user_id
                }
                
                # --- بداية منطق الوحدات المتعددة ---
                # تم تحديث أسماء الحقول لتطابق جدول SalesOrderItems
                so_items_data = []
                for item in items_for_so:
                    so_items_data.append({
                        "item_id": item['item_id'], "description": item['description'],
                        "unit_of_measure_id": item['unit_of_measure_id'],
                        "quantity_ordered_in_selected_unit": item['quantity_in_selected_unit'],
                        "price_in_selected_unit": item['price_in_selected_unit'],
                        "quantity_ordered_in_base_unit": item['quantity_in_base_unit'],
                        "discount_percentage": item['discount_percentage'], "discount_amount": item['discount_amount'],
                        "tax_rate": item['tax_rate'], "tax_amount": item['tax_amount'],
                        "total_line_amount": item['total_line_amount']
                    })
                # --- نهاية منطق الوحدات المتعددة ---
                
                # ملاحظة: دالة add_sales_order يجب أن يتم تحديثها أيضاً لتقبل هذه الحقول الجديدة
                # سنقوم بذلك في الخطوة التالية الخاصة بأوامر البيع
                so_id, message = self.add_sales_order(so_header_data, so_items_data, user_id)
                if not so_id:
                    raise Exception(f"فشل في إنشاء أمر البيع للمخزن ID {warehouse_id}: {message}")
                
                created_so_ids.append(so_id)
                created_so_numbers.append(so_header_data["order_number"])

            self.db_manager.execute_query(
                "UPDATE SalesQuotations SET status = 'Converted' WHERE id = ?",
                (sq_id,), is_transaction_part=True
            )
            self.db_manager.commit_transaction()
            
            success_message = f"تم التحويل بنجاح. تم إنشاء {len(created_so_numbers)} أمر/أوامر بيع:\n" + "\n".join(created_so_numbers)
            return created_so_ids, success_message

        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return None, f"فشل في تحويل عرض السعر: {e}"
    def get_uoms_for_item(self, item_id: int):
        """
        (دالة مساعدة للواجهة)
        تجلب كل وحدات القياس المتاحة للبيع لصنف معين مع أسعارها.
        """
        # أولاً: جلب الوحدة الأساسية وسعرها الافتراضي
        base_query = """
            SELECT
                i.base_unit_of_measure_id as uom_id,
                uom.name as uom_name,
                i.default_sale_price as sale_price
            FROM Items i
            JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.id = ?
        """
        base_uom = self.db_manager.execute_query(base_query, (item_id,), fetch_one=True)

        uoms_list = []
        base_uom_id = None
        if base_uom:
            base_uom_dict = dict(base_uom)
            base_uom_dict['is_base'] = True
            base_uom_id = base_uom_dict['uom_id'] # تخزين معرف الوحدة الأساسية
            uoms_list.append(base_uom_dict)

        # ثانياً: جلب الوحدات المحولة وأسعارها الخاصة (التي يتم التحويل منها إلى الأساسية)
        conversions_query = """
            SELECT
                uc.from_uom_id as uom_id,
                uom.name as uom_name,
                uc.sale_price,
                uc.conversion_factor -- قد نحتاجه إذا لم يكن السعر محدداً
            FROM UnitOfMeasureConversions uc
            JOIN UnitOfMeasures uom ON uc.from_uom_id = uom.id
            WHERE uc.item_id = ?
              AND uc.to_uom_id = ? -- التأكد من أن التحويل إلى الوحدة الأساسية
        """
        conversions = self.db_manager.execute_query(conversions_query, (item_id, base_uom_id), fetch_all=True)

        if conversions:
            processed_uom_ids = {base_uom_id} if base_uom_id else set()
            for conv in conversions:
                conv_dict = dict(conv)
                uom_id = conv_dict['uom_id']
                if uom_id not in processed_uom_ids: # تجنب إضافة نفس الوحدة مرتين
                    conv_dict['is_base'] = False
                    # إذا لم يكن هناك سعر بيع محدد للوحدة المحولة، يمكن حسابه تقديرياً
                    if conv_dict.get('sale_price') is None and base_uom and base_uom['sale_price'] is not None and conv_dict['conversion_factor'] is not None:
                         try:
                             conv_dict['sale_price'] = float(base_uom['sale_price']) * float(conv_dict['conversion_factor'])
                         except (ValueError, TypeError):
                             conv_dict['sale_price'] = None # اتركه فارغاً إذا لم نستطع الحساب

                    uoms_list.append(conv_dict)
                    processed_uom_ids.add(uom_id)

        # قد نحتاج لإضافة الوحدات التي يتم التحويل إليها من الأساسية (إذا كان لها سعر خاص)
        # هذا يعتمد على كيفية تعريف التحويلات، لكن الكود أعلاه يغطي الحالة الأكثر شيوعاً

        return uoms_list
    # --- دوال أوامر البيع الحالية (موجودة بالفعل) ---
    def get_active_customers_for_selection(self):
        """جلب العملاء النشطين للاختيار في القوائم."""
        query = "SELECT id, full_name_company as name FROM Customers WHERE is_active = 1 ORDER BY name"
        customers = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in customers] if customers else []
    
    def add_sales_order_header_only(self, so_header_data, is_transaction_part=False):
        """دالة مساعدة لإضافة رأس أمر بيع فقط، تُستخدم عند التحويل من عرض سعر."""
        header_query = """
            INSERT INTO SalesOrders (
                order_number, customer_id, order_date, expected_ship_date,
                currency_id, total_amount, status,
                shipping_address_street, shipping_address_city, shipping_address_country,
                notes, created_by_user_id, sales_quotation_id
            ) VALUES (
                :order_number, :customer_id, :order_date, :expected_ship_date, 
                :currency_id, :total_amount, :status,
                :shipping_address_street, :shipping_address_city, :shipping_address_country,
                :notes, :created_by_user_id, :sales_quotation_id
            )
        """
        # التأكد من وجود القيم الافتراضية
        so_header_data.setdefault('expected_ship_date', None)
        so_header_data.setdefault('shipping_address_street', None)
        so_header_data.setdefault('shipping_address_city', None)
        so_header_data.setdefault('shipping_address_country', None)
        so_header_data.setdefault('sales_quotation_id', None)

        return self.db_manager.execute_query(header_query, so_header_data, is_transaction_part=is_transaction_part)
    
    
   
    
    
    def get_item_details_for_so(self, item_id, by_code=False):
        # ... (الكود الخاص بك لهذه الدالة)
        # هذه دالة مهمة لجلب تفاصيل الصنف
        if by_code:
            query = """
                SELECT i.id, i.item_code, i.name_ar, i.description, i.default_sale_price,
                       i.base_unit_of_measure_id, uom.name as unit_name, uom.abbreviation as unit_abbreviation,
                       i.item_type, i.inventory_account_id, i.cogs_account_id, i.revenue_account_id
                FROM Items i
                JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
                WHERE i.item_code = ? AND i.is_active = 1
            """
            params = (item_id,)
        else:
            query = """
                SELECT i.id, i.item_code, i.name_ar, i.description, i.default_sale_price,
                       i.base_unit_of_measure_id, uom.name as unit_name, uom.abbreviation as unit_abbreviation,
                       i.item_type, i.inventory_account_id, i.cogs_account_id, i.revenue_account_id
                FROM Items i
                JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
                WHERE i.id = ? AND i.is_active = 1
            """
            params = (item_id,)
        item_details = self.db_manager.execute_query(query, params, fetch_one=True)
        return dict(item_details) if item_details else None

   

    
    
    def get_currency_details(self, currency_id): # دالة مساعدة لجلب تفاصيل العملة
        query = "SELECT id, currency_code, currency_name, symbol FROM Currencies WHERE id = ?"
        return self.db_manager.execute_query(query, (currency_id,), fetch_one=True)

    
   
    
  
    
    def confirm_sales_order(self, so_id, user_id):
        so_details = self.db_manager.execute_query("SELECT status FROM SalesOrders WHERE id = ?", (so_id,), fetch_one=True)
        if not so_details: return False, "أمر البيع غير موجود."
        if so_details['status'] != 'Draft': return False, f"لا يمكن تأكيد أمر بيع في حالة '{so_details['status']}'."
        
        query = "UPDATE SalesOrders SET status = 'Confirmed' WHERE id = ?"
        params = (so_id,)
        try:
            self.db_manager.execute_query(query, params)
            #  هنا يمكن إضافة منطق حجز المخزون في ItemWarehouseStock أو InventoryTransactions
            #  وتحديث كمية 'stock_reserved' في SalesOrderItems
            self.activity_logger.log_activity("SO_CONFIRMED", so_id, "SalesOrders", user_id=user_id)
            return True, "تم تأكيد أمر البيع بنجاح."
        except Exception as e:
            print(f"Error confirming SO {so_id}: {e}")
            return False, "فشل في تأكيد أمر البيع."


    def cancel_sales_order(self, so_id, user_id):
        so_details = self.db_manager.execute_query("SELECT status FROM SalesOrders WHERE id = ?", (so_id,), fetch_one=True)
        if not so_details: return False, "أمر البيع غير موجود."
        allowed_statuses_for_cancel = ['Draft', 'Confirmed']
        if so_details['status'] not in allowed_statuses_for_cancel:
            return False, f"لا يمكن إلغاء أمر بيع في حالة '{so_details['status']}'."
        
        query = "UPDATE SalesOrders SET status = 'Cancelled' WHERE id = ?"
        params = (so_id,)
        try:
            self.db_manager.execute_query(query, params)
            #  إذا كان هناك حجز للمخزون، يجب عكسه هنا
            return True, "تم إلغاء أمر البيع بنجاح."
        except Exception as e:
            print(f"Error cancelling SO {so_id}: {e}")
            return False, "فشل في إلغاء أمر البيع."
        

    def generate_delivery_note_number(self):
        """(مُعدل) إنشاء رقم مذكرة تسليم تسلسلي جديد."""
        return self._generate_sequential_number("DeliveryNotes", "delivery_note_number", "DN")



    def get_confirmed_sales_orders_for_delivery(self):
        """جلب أوامر البيع المؤكدة والتي لديها بنود لم يتم تسليمها بالكامل"""
        query = """
            SELECT DISTINCT so.id, so.order_number, c.full_name_company as customer_name, so.order_date
            FROM SalesOrders so
            JOIN Customers c ON so.customer_id = c.id
            JOIN SalesOrderItems soi ON so.id = soi.sales_order_id
            WHERE so.status = 'Confirmed' AND (
                soi.quantity_shipped > (
                    SELECT SUM(COALESCE(dni.quantity_shipped, 0))
                    FROM DeliveryNoteItems dni
                    JOIN DeliveryNotes dn ON dni.delivery_note_id = dn.id
                    WHERE dn.sales_order_id = so.id AND dni.item_id = soi.item_id
                ) OR NOT EXISTS (
                    SELECT 1 FROM DeliveryNoteItems dni_exists
                    JOIN DeliveryNotes dn_exists ON dni_exists.delivery_note_id = dn_exists.id
                    WHERE dn_exists.sales_order_id = so.id AND dni_exists.item_id = soi.item_id
                )
            )
            ORDER BY so.order_date ASC, so.id ASC
        """
        return self.db_manager.execute_query(query, fetch_all=True)
    


    def get_sales_order_items_for_delivery(self, so_id):
        """
        (مُعدلة لدعم الوحدات المتعددة)
        جلب بنود أمر بيع محدد مع الكميات المتبقية للتسليم بالوحدة الأصلية المختارة.
        """
        query = """
            SELECT
                soi.id as so_item_id,
                soi.item_id,
                i.item_code,
                i.name_ar as item_name,
                soi.unit_of_measure_id,      -- الوحدة الأصلية المختارة في أمر البيع
                uom.name as uom_name,
                soi.quantity_ordered_in_selected_unit,
                soi.price_in_selected_unit,  -- قد نحتاجه لعرض السعر في مذكرة التسليم
                soi.quantity_ordered_in_base_unit,
                soi.quantity_shipped_in_base_unit -- الكمية التي تم شحنها بالفعل (بالوحدة الأساسية)
            FROM SalesOrderItems soi
            JOIN Items i ON soi.item_id = i.id
            JOIN UnitOfMeasures uom ON soi.unit_of_measure_id = uom.id
            WHERE soi.sales_order_id = ?
            ORDER BY i.item_code;
        """
        items = self.db_manager.execute_query(query, (so_id,), fetch_all=True)

        items_with_balance = []
        if items:
            for item_row in items:
                item = dict(item_row)
                ordered_base = float(item['quantity_ordered_in_base_unit'])
                # التعامل مع القيمة NULL المحتملة للكمية المشحونة
                shipped_base = float(item.get('quantity_shipped_in_base_unit', 0.0) or 0.0)
                balance_base = ordered_base - shipped_base

                # استخدام هامش صغير للمقارنة بسبب الأخطاء المحتملة في الأرقام العشرية
                if balance_base > 0.001:
                    try:
                        # جلب معامل التحويل لتحويل الرصيد بالوحدة الأساسية مرة أخرى إلى الوحدة المختارة
                        conversion_factor = self._get_conversion_factor(
                            item['item_id'],
                            item['unit_of_measure_id']
                        )
                        if conversion_factor == 0:
                           raise ValueError("معامل التحويل لا يمكن أن يكون صفرًا.")

                        # حساب الرصيد بالوحدة المختارة
                        item['balance_quantity'] = round(balance_base / conversion_factor, 2)

                        # إعادة تسمية الحقول لتناسب واجهة مذكرة التسليم المتوقعة
                        # يتم استخدام price_in_selected_unit مباشرة في الواجهة
                        item['unit_price'] = item.get('price_in_selected_unit')


                        items_with_balance.append(item)
                    except ValueError as e:
                        print(f"Warning: Could not calculate balance in selected unit for SO Item {item.get('so_item_id')}: {e}")
                    except Exception as e_gen:
                        print(f"Unexpected error processing balance for SO Item {item.get('so_item_id')}: {e_gen}")
                        traceback.print_exc() # طباعة الخطأ الكامل للمساعدة

        return items_with_balance

      

    def create_delivery_note(self, dn_header_data, dn_items_data, user_id):
        """
        (نسخة محدثة - Multi-UoM)
        تنشئ مذكرة تسليم وتقوم بحساب وحفظ الكميات بالوحدة المختارة والوحدة الأساسية.
        """
        if not dn_header_data or not dn_items_data:
            return False, "بيانات رأس مذكرة التسليم أو البنود مفقودة."
        
        so_id = dn_header_data.get("sales_order_id")
        selected_warehouse_id = dn_header_data.get("warehouse_id")
        
        if not so_id: return False, "معرف أمر البيع المصدر مفقود."
        if not selected_warehouse_id: return False, "معرف مخزن الشحن مفقود."

        try:
            self.db_manager.begin_transaction()
            
            # 1. إعداد بيانات الرأس
            dn_header_data["delivery_note_number"] = self.generate_delivery_note_number()
            if "customer_id" not in dn_header_data:
                so_customer = self.db_manager.execute_query(
                    "SELECT customer_id FROM SalesOrders WHERE id = ?", (so_id,), 
                    fetch_one=True, is_transaction_part=True)
                if not so_customer: raise DatabaseError(f"أمر البيع المصدر ID: {so_id} غير موجود.")
                dn_header_data["customer_id"] = so_customer["customer_id"]
                
            dn_header_data["created_by_user_id"] = user_id
            dn_header_data.setdefault("status", "Draft")

            # 2. حفظ رأس المذكرة
            header_query = """
                INSERT INTO DeliveryNotes (
                    delivery_note_number, sales_order_id, ship_date, customer_id, 
                    shipping_details, warehouse_id, status, notes, created_by_user_id
                ) VALUES (
                    :delivery_note_number, :sales_order_id, :ship_date, :customer_id,
                    :shipping_details, :warehouse_id, :status, :notes, :created_by_user_id
                )
            """
            dn_id = self.db_manager.execute_query(header_query, dn_header_data, is_transaction_part=True)
            if not dn_id: raise DatabaseError("فشل في إنشاء رأس مذكرة التسليم.")

            # 3. معالجة وحفظ البنود (التحويل وحفظ الوحدتين)
            item_query = """
                INSERT INTO DeliveryNoteItems (
                    delivery_note_id, sales_order_item_id, item_id, 
                    unit_of_measure_id, 
                    quantity_shipped_in_selected_unit, 
                    quantity_shipped_in_base_unit,
                    notes, warehouse_id
                ) VALUES (
                    :delivery_note_id, :sales_order_item_id, :item_id, 
                    :unit_of_measure_id, 
                    :quantity_shipped_in_selected_unit, 
                    :quantity_shipped_in_base_unit,
                    :notes, :warehouse_id
                )
            """
            
            for item_data in dn_items_data:
                # تصحيح مفاتيح الربط
                if 'so_item_id' in item_data:
                    item_data['sales_order_item_id'] = item_data.pop('so_item_id')

                # التحقق من وجود unit_of_measure_id
                if "unit_of_measure_id" not in item_data or item_data["unit_of_measure_id"] is None:
                    # محاولة جلبه من بند أمر البيع إذا لم يتم تمريره
                    so_item_row = self.db_manager.execute_query(
                        "SELECT unit_of_measure_id FROM SalesOrderItems WHERE id = ?",
                        (item_data['sales_order_item_id'],), fetch_one=True, is_transaction_part=True)
                    if not so_item_row: raise DatabaseError(f"لم يتم العثور على وحدة قياس للبند {item_data['sales_order_item_id']}")
                    item_data['unit_of_measure_id'] = so_item_row['unit_of_measure_id']

                # --- الحساب والتحويل (جوهر التحديث) ---
                quantity_selected = float(item_data['quantity_shipped']) # الكمية التي أدخلها المستخدم (بالوحدة المختارة)
                
                # جلب معامل التحويل
                conversion_factor = self._get_conversion_factor(
                    item_data['item_id'], 
                    item_data['unit_of_measure_id'], 
                    is_transaction_part=True
                )
                
                # حساب الكمية الأساسية
                quantity_base = quantity_selected * conversion_factor
                
                # إعداد قاموس البيانات للحفظ
                db_item_data = {
                    "delivery_note_id": dn_id,
                    "sales_order_item_id": item_data['sales_order_item_id'],
                    "item_id": item_data['item_id'],
                    "unit_of_measure_id": item_data['unit_of_measure_id'],
                    "quantity_shipped_in_selected_unit": quantity_selected,
                    "quantity_shipped_in_base_unit": quantity_base,
                    "notes": item_data.get('notes'),
                    "warehouse_id": selected_warehouse_id
                }

                if not self.db_manager.execute_query(item_query, db_item_data, is_transaction_part=True):
                    raise DatabaseError(f"فشل في إضافة بند الصنف لمذكرة التسليم: {item_data.get('item_id')}")
                
                # تحديث الكمية المشحونة في أمر البيع (يجب تحديث الكمية الأساسية لضبط التوازن)
                # ملاحظة: SalesOrderItems يحتوي على quantity_shipped_in_base_unit
                update_soi_query = "UPDATE SalesOrderItems SET quantity_shipped_in_base_unit = quantity_shipped_in_base_unit + ? WHERE id = ?"
                self.db_manager.execute_query(update_soi_query, (quantity_base, item_data['sales_order_item_id']), is_transaction_part=True)

            # 4. تحديث حالة أمر البيع
            self._update_sales_order_status_after_delivery(so_id, is_transaction_part=True)

            self.db_manager.commit_transaction()
            return True, {"dn_id": dn_id, "dn_number": dn_header_data.get("delivery_note_number")}
            
        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"خطأ في دالة create_delivery_note: {e}")
            traceback.print_exc()
            return False, f"فشل في إنشاء مذكرة التسليم: {e}"

    def get_all_delivery_notes_summary(self, filters: dict = None):
        """
        (دالة جديدة)
        تجلب ملخص بيانات مذكرات التسليم بناءً على الفلاتر.
        """
        query_parts = ["""
            SELECT dn.id, dn.delivery_note_number, dn.ship_date, c.full_name_company as customer_name, 
                so.order_number as sales_order_number, dn.status, w.name as warehouse_name
            FROM DeliveryNotes dn
            JOIN SalesOrders so ON dn.sales_order_id = so.id
            JOIN Customers c ON dn.customer_id = c.id
            JOIN Warehouses w ON dn.warehouse_id = w.id
            WHERE 1=1
        """]
        params = {}
        if filters:
            if filters.get('start_date'):
                query_parts.append("AND dn.ship_date >= :start_date")
                params['start_date'] = filters['start_date']
            if filters.get('end_date'):
                query_parts.append("AND dn.ship_date <= :end_date")
                params['end_date'] = filters['end_date']
            if filters.get('customer_id'):
                query_parts.append("AND dn.customer_id = :customer_id")
                params['customer_id'] = filters['customer_id']
            if filters.get('warehouse_id'):
                query_parts.append("AND dn.warehouse_id = :warehouse_id")
                params['warehouse_id'] = filters['warehouse_id']
            if filters.get('status'):
                query_parts.append("AND dn.status = :status")
                params['status'] = filters['status']

        query_parts.append("ORDER BY dn.ship_date DESC, dn.id DESC")
        final_query = " ".join(query_parts)
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []


    def get_delivery_note_details(self, dn_id):
        """
        (النسخة المصححة)
        جلب تفاصيل مذكرة التسليم مع جلب سعر الوحدة (بالاسم الجديد) من أمر البيع الأصلي.
        """
        header_query = """
            SELECT 
                dn.*, 
                so.order_number as sales_order_number, 
                c.full_name_company as customer_name,
                u_created.username as created_by_username,
                w.name as warehouse_name
            FROM DeliveryNotes dn
            JOIN SalesOrders so ON dn.sales_order_id = so.id
            JOIN Customers c ON dn.customer_id = c.id
            LEFT JOIN Users u_created ON dn.created_by_user_id = u_created.id
            LEFT JOIN Warehouses w ON dn.warehouse_id = w.id
            WHERE dn.id = ?
        """
        header = self.db_manager.execute_query(header_query, (dn_id,), fetch_one=True)
        if not header:
            return None, None

        # --- تم تعديل اسم العمود هنا (soi.price_in_selected_unit) ---
        items_query = """
            SELECT 
                dni.*, 
                i.item_code, 
                i.name_ar as item_name, 
                uom.name as uom_name,
                COALESCE(soi.price_in_selected_unit, 0) as unit_price  -- استخدام الاسم الجديد للعمود
            FROM DeliveryNoteItems dni
            JOIN Items i ON dni.item_id = i.id
            JOIN UnitOfMeasures uom ON dni.unit_of_measure_id = uom.id
            LEFT JOIN SalesOrderItems soi ON dni.sales_order_item_id = soi.id -- الربط مع بنود أمر البيع
            WHERE dni.delivery_note_id = ?
        """
        
        items = self.db_manager.execute_query(items_query, (dn_id,), fetch_all=True)
        
        return dict(header) if header else None, [dict(item) for item in items] if items else []
    
    def _create_cogs_entry_for_delivery_note(self, dn_id: int, user_id: int, is_transaction_part: bool = False):
        """
        (دالة مساعدة جديدة)
        تنشئ قيد تكلفة البضاعة المباعة عند شحن مذكرة تسليم.
        """
        try:
            dn_header, dn_items = self.get_delivery_note_details(dn_id)
            if not dn_header or not dn_items:
                raise WorkflowError(f"لم يتم العثور على تفاصيل مذكرة التسليم {dn_id} لإنشاء قيد التكلفة.")

            journal_cogs_id = None
            cogs_debits = {}
            inventory_credits = {}

            for item in dn_items:
                item_details = self.get_item_details_for_so(item['item_id'])
                if item_details and item_details.get('item_type') == 'Stockable':
                    
                    item_cost = self._get_item_cost(item['item_id'], dn_header['warehouse_id'], is_transaction_part=is_transaction_part)
                    line_cogs = float(item.get('quantity_shipped', 0)) * item_cost

                    if line_cogs > 0:
                        cogs_account_id = item_details.get('cogs_account_id')
                        if not cogs_account_id: raise SalesValidationError(f"لم يتم تحديد حساب تكلفة البضاعة المباعة للصنف: {item.get('item_name')}")
                        cogs_debits[cogs_account_id] = cogs_debits.get(cogs_account_id, 0) + line_cogs

                        wh_details = self.db_manager.execute_query("SELECT chart_of_account_id FROM Warehouses WHERE id = ?", (dn_header['warehouse_id'],), fetch_one=True, is_transaction_part=is_transaction_part)
                        if not wh_details or not wh_details['chart_of_account_id']:
                            raise SalesValidationError(f"المخزن المحدد {dn_header.get('warehouse_name')} غير مرتبط بحساب.")
                        
                        inventory_account_id = wh_details['chart_of_account_id']
                        inventory_credits[inventory_account_id] = inventory_credits.get(inventory_account_id, 0) + line_cogs

            if cogs_debits:
                cogs_journal_lines = []
                for acc_id, total_cogs in cogs_debits.items():
                    cogs_journal_lines.append({'account_id': acc_id, 'debit_amount': round(total_cogs, 2), 'credit_amount': 0, 'description': "إثبات تكلفة بضاعة مشحونة"})
                for acc_id, total_inv in inventory_credits.items():
                    cogs_journal_lines.append({'account_id': acc_id, 'debit_amount': 0, 'credit_amount': round(total_inv, 2), 'description': "صرف بضاعة من المخزن"})

                journal_cogs_id = self.accounting_manager.create_journal_entry(
                    journal_date=dn_header['ship_date'], 
                    description=f"قيد تكلفة مذكرة تسليم {dn_header.get('delivery_note_number')}",
                    lines_data=cogs_journal_lines, 
                    user_id=user_id, 
                    source_doc_type='DeliveryNote_COGS', 
                    source_doc_id=dn_id, 
                    is_transaction_part=is_transaction_part
                )
            
            if journal_cogs_id:
                self.db_manager.execute_query(
                    "UPDATE DeliveryNotes SET journal_id_cogs = ? WHERE id = ?",
                    (journal_cogs_id, dn_id), is_transaction_part=is_transaction_part
                )
            return True
        except Exception as e:
            traceback.print_exc()
            # لا نرفع استثناءً للأعلى مباشرةً، بل نعيده كرسالة خطأ ليتم التعامل معه
            raise WorkflowError(f"فشل في إنشاء قيد التكلفة لمذكرة التسليم: {e}")


    def _create_cogs_entry_for_direct_invoice(self, invoice_id: int, user_id: int, is_transaction_part: bool = False):
        """
        (دالة جديدة ومصححة)
        تنشئ قيد تكلفة البضاعة المباعة خصيصًا من فاتورة مباشرة، وليس من مذكرة تسليم.
        """
        try:
            invoice_header, invoice_items = self.get_sales_invoice_details(invoice_id)
            if not invoice_header or not invoice_items:
                raise WorkflowError(f"لم يتم العثور على تفاصيل الفاتورة {invoice_id} لإنشاء قيد التكلفة.")

            journal_cogs_id = None
            cogs_debits = {}
            inventory_credits = {}

            for item in invoice_items:
                item_details = self.get_item_details_for_so(item['item_id'])
                if item_details and item_details.get('item_type') == 'Stockable':
                    
                    # التكلفة تم حسابها مسبقاً وحفظها في بند الفاتورة
                    line_cogs = float(item.get('quantity', 0)) * float(item.get('cogs_per_unit', 0))

                    if line_cogs > 0:
                        cogs_account_id = item_details.get('cogs_account_id')
                        if not cogs_account_id: raise SalesValidationError(f"لم يتم تحديد حساب تكلفة البضاعة المباعة للصنف: {item.get('item_name')}")
                        cogs_debits[cogs_account_id] = cogs_debits.get(cogs_account_id, 0) + line_cogs

                        warehouse_id = item.get('warehouse_id')
                        if not warehouse_id: raise SalesValidationError(f"المخزن غير محدد للبند {item.get('item_name')} في الفاتورة.")
                        
                        wh_details = self.db_manager.execute_query("SELECT chart_of_account_id FROM Warehouses WHERE id = ?", (warehouse_id,), fetch_one=True, is_transaction_part=is_transaction_part)
                        if not wh_details or not wh_details['chart_of_account_id']:
                            raise SalesValidationError(f"المخزن المحدد للبند {item.get('item_name')} غير مرتبط بحساب.")
                        
                        inventory_account_id = wh_details['chart_of_account_id']
                        inventory_credits[inventory_account_id] = inventory_credits.get(inventory_account_id, 0) + line_cogs

            if cogs_debits:
                cogs_journal_lines = []
                for acc_id, total_cogs in cogs_debits.items():
                    cogs_journal_lines.append({'account_id': acc_id, 'debit_amount': round(total_cogs, 2), 'credit_amount': 0, 'description': "إثبات تكلفة بضاعة مباعة"})
                for acc_id, total_inv in inventory_credits.items():
                    cogs_journal_lines.append({'account_id': acc_id, 'debit_amount': 0, 'credit_amount': round(total_inv, 2), 'description': "صرف بضاعة من المخزن"})

                journal_cogs_id = self.accounting_manager.create_journal_entry(
                    journal_date=invoice_header['invoice_date'], 
                    description=f"قيد تكلفة فاتورة {invoice_header.get('invoice_number')}",
                    lines_data=cogs_journal_lines, 
                    user_id=user_id, 
                    source_doc_type='SalesInvoice_COGS', 
                    source_doc_id=invoice_id, 
                    is_transaction_part=is_transaction_part
                )
            
            return journal_cogs_id # إرجاع رقم القيد أو None
        except Exception as e:
            traceback.print_exc()
            raise WorkflowError(f"فشل في إنشاء قيد التكلفة للفاتورة: {e}")




    def update_delivery_note_status(self, dn_id, new_status, user_id):
        """
        (نسخة محدثة - Multi-UoM)
        تحديث حالة مذكرة التسليم. عند الشحن، يتم خصم الكمية الأساسية من المخزون.
        """
        allowed_statuses_for_update = ["Prepared", "Shipped", "Delivered", "Cancelled"]
        if new_status not in allowed_statuses_for_update:
            return False, f"الحالة '{new_status}' غير مدعومة."

        dn_details_raw = self.db_manager.execute_query("SELECT status, sales_order_id, journal_id_cogs FROM DeliveryNotes WHERE id = ?", (dn_id,), fetch_one=True)
        if not dn_details_raw: return False, "مذكرة التسليم غير موجودة."
        current_status = dn_details_raw["status"]
        so_id = dn_details_raw["sales_order_id"]
        journal_id_cogs = dn_details_raw["journal_id_cogs"]
        
        if current_status == new_status: return True, "الحالة لم تتغير."
        if current_status == "Cancelled": return False, "لا يمكن تغيير حالة مذكرة ملغاة."
        if current_status == "Delivered" and new_status != "Cancelled": return False, "لا يمكن تغيير حالة مذكرة تم تسليمها بالفعل (إلا للإلغاء)."

        try:
            self.db_manager.begin_transaction()
            
            query = "UPDATE DeliveryNotes SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
            self.db_manager.execute_query(query, (new_status, dn_id), is_transaction_part=True)
            
            # جلب البنود مع الكمية الأساسية (Base Unit) لأن المخزون يعتمد عليها
            items_query = """
                SELECT item_id, quantity_shipped_in_base_unit, 
                       (SELECT warehouse_id FROM DeliveryNotes WHERE id = dni.delivery_note_id) as warehouse_id 
                FROM DeliveryNoteItems dni 
                WHERE delivery_note_id = ?
            """
            dn_items = self.db_manager.execute_query(items_query, (dn_id,), fetch_all=True, is_transaction_part=True)

            if new_status == "Shipped" and current_status not in ["Shipped", "Delivered"]:
                # خصم الكمية الأساسية من المخزون
                for item in dn_items:
                    # استخدام quantity_shipped_in_base_unit
                    qty_to_deduct = float(item["quantity_shipped_in_base_unit"])
                    
                    self.db_manager.execute_query(
                        "UPDATE ItemWarehouseStock SET current_quantity = current_quantity - ? WHERE item_id = ? AND warehouse_id = ?",
                        (qty_to_deduct, item["item_id"], item["warehouse_id"]), 
                        is_transaction_part=True
                    )
                    
                    # تسجيل حركة مخزنية (اختياري هنا، يفضل إضافته عبر InventoryManager لتوثيق الحركة)
                    # self.inventory_manager.record_inventory_transaction(...)

                # إنشاء قيد التكلفة
                self._create_cogs_entry_for_delivery_note(dn_id, user_id, is_transaction_part=True)

            elif new_status == "Cancelled" and current_status in ["Shipped", "Delivered"]:
                # إعادة الكمية الأساسية إلى المخزون (عكس الشحن)
                for item in dn_items:
                    qty_to_return = float(item["quantity_shipped_in_base_unit"])
                    
                    self.db_manager.execute_query(
                        "UPDATE ItemWarehouseStock SET current_quantity = current_quantity + ? WHERE item_id = ? AND warehouse_id = ?",
                        (qty_to_return, item["item_id"], item["warehouse_id"]), 
                        is_transaction_part=True
                    )
                
                # عكس قيد التكلفة
                if journal_id_cogs:
                    self.accounting_manager.reverse_journal_entry(journal_id_cogs, user_id, is_transaction_part=True)
            
            if so_id:
                self._update_sales_order_status_after_delivery(so_id, is_transaction_part=True)

            self.db_manager.commit_transaction()
            return True, "تم تحديث حالة مذكرة التسليم بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return False, f"فشل في تحديث حالة مذكرة التسليم: {e}"
        
    def _update_sales_order_status_after_delivery(self, so_id, is_transaction_part=False):
        """
        (نسخة محدثة ومصححة - Multi-UoM)
        تحديث حالة أمر البيع بناءً على الكميات المسلمة (مقارنة الكميات بالوحدة المختارة).
        """
        # جلب جميع بنود أمر البيع والكميات المسلمة لها عبر جميع مذكرات التسليم المرتبطة
        # تم تعديل أسماء الأعمدة لتتوافق مع نظام الوحدات المتعددة
        so_items_status_query = """
            SELECT 
                soi.id as sales_order_item_id, 
                soi.quantity_ordered_in_selected_unit, -- <--- الاسم الجديد للعمود
                COALESCE(SUM(dni.quantity_shipped_in_selected_unit), 0) as total_delivered_for_item -- <--- الاسم الجديد للعمود
            FROM SalesOrderItems soi
            LEFT JOIN DeliveryNoteItems dni ON dni.sales_order_item_id = soi.id 
            LEFT JOIN DeliveryNotes dn ON dni.delivery_note_id = dn.id AND dn.status != 'Cancelled'
            WHERE soi.sales_order_id = ?
            GROUP BY soi.id, soi.quantity_ordered_in_selected_unit
        """
        
        try:
            items_status = self.db_manager.execute_query(so_items_status_query, (so_id,), fetch_all=True, is_transaction_part=is_transaction_part)
            
            if not items_status: 
                print(f"SM DEBUG: No items found for SO ID {so_id}. Skipping status update.")
                return

            all_items_fully_delivered = True
            partially_delivered = False
            
            # تحويل النتائج إلى قائمة من القواميس
            items_status_dicts = [dict(row) for row in items_status]

            for item in items_status_dicts:
                qty_ordered = float(item["quantity_ordered_in_selected_unit"])
                qty_delivered = float(item["total_delivered_for_item"])

                # استخدام هامش صغير للمقارنة العشرية
                if qty_delivered < (qty_ordered - 0.001):
                    all_items_fully_delivered = False
                
                if qty_delivered > 0.001 and qty_delivered < qty_ordered:
                    partially_delivered = True
            
            new_so_status = None
            current_so_status_row = self.db_manager.execute_query(
                "SELECT status FROM SalesOrders WHERE id = ?", 
                (so_id,), 
                fetch_one=True, 
                is_transaction_part=is_transaction_part
            )
            current_so_status = current_so_status_row["status"] if current_so_status_row else "Unknown"

            if all_items_fully_delivered:
                new_so_status = "Fully Shipped"
            elif partially_delivered or any(float(item["total_delivered_for_item"]) > 0 for item in items_status_dicts):
                new_so_status = "Partially Shipped"
            
            # إذا لم يتم تحديد حالة جديدة (أي لم يتم تسليم شيء)، نحافظ على الحالة الحالية أو Confirmed
            
            if new_so_status and new_so_status != current_so_status:
                # تجنب تغيير الحالة إذا كانت الفاتورة ملغاة أو منتهية بشكل آخر
                if current_so_status not in ['Cancelled', 'Fulfilled']: 
                    update_so_query = "UPDATE SalesOrders SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
                    self.db_manager.execute_query(update_so_query, (new_so_status, so_id), is_transaction_part=is_transaction_part)
                    print(f"SM DEBUG: SalesOrder ID {so_id} status updated to {new_so_status}")
            else:
                print(f"SM DEBUG: No status change for SalesOrder ID {so_id}.")

        except Exception as e:
            print(f"Error in _update_sales_order_status_after_delivery: {e}")
            traceback.print_exc()
            # لا نرفع الاستثناء هنا لكي لا نوقف عملية الحفظ بالكامل، لكن يتم تسجيل الخطأ
      

    def print_delivery_note(self, dn_id):
        """
        (النسخة المصححة)
        إعداد بيانات مذكرة تسليم للطباعة مع استخدام اسم الحقل الصحيح لعنوان الشحن والمخزن.
        """
        header, items = self.get_delivery_note_details(dn_id)
        if not header:
            return None, "مذكرة التسليم غير موجودة للطباعة."

        company_details = {"name": "اسم شركتك", "address": "عنوان شركتك", "phone": "رقم الهاتف"}

        print_data = f"--- مذكرة تسليم رقم: {header['delivery_note_number']} ---\n\n"
        print_data += f"شركة: {company_details['name']}\n"
        print_data += "========================================\n"
        print_data += f"التاريخ: {header['ship_date']}\n"
        print_data += f"العميل: {header['customer_name']}\n"
        print_data += f"أمر البيع المرجعي: {header.get('sales_order_number', 'N/A')}\n"
        
        # --- التأكد من استخدام الحقول الصحيحة ---
        shipping_info = header.get('shipping_details', 'غير محدد')
        warehouse_name = header.get('warehouse_name', 'غير محدد') # <-- استخدام اسم المخزن من الهيدر
        print_data += f"تفاصيل الشحن: {shipping_info}\n"
        print_data += f"تم الصرف من مخزن: {warehouse_name}\n" # <-- إضافة اسم المخزن للطباعة
        print_data += f"الحالة: {header['status']}\n"
        print_data += "========================================\n"
        print_data += "البنود المسلمة:\n"
        print_data += f"{'الصنف':<40} | {'الكمية':>10} | {'الوحدة':>10}\n"
        print_data += "-" * 65 + "\n"

        if items:
            for item in items:
                item_name_code = f"{item.get('item_name', '')} ({item.get('item_code', '')})"
                quantity = item.get('quantity_shipped', 0)
                uom = item.get('uom_name', '')
                print_data += f"{item_name_code:<40} | {quantity:>10.2f} | {uom:>10}\n"
        else:
            print_data += "لا توجد بنود في هذه المذكرة.\n"

        print_data += "-" * 65 + "\n"
        if header.get('notes'):
            print_data += f"ملاحظات: {header['notes']}\n\n"
        
        print_data += "المستلم: ............................\n"
        print_data += "التوقيع: ............................\n"

        return print_data, "تم تجهيز بيانات الطباعة بنجاح (كنص)."

    def generate_pos_receipt_number(self):
        """توليد رقم إيصال نقطة بيع جديد بتنسيق POS-YYYYMMDD-XXXX"""
        now = datetime.now()
        date_str = now.strftime("%Y%m%d")
        query = "SELECT COUNT(*) FROM POSReceipts WHERE receipt_number LIKE ?"
        # Assuming POSReceipts table exists
        count_row = self.db_manager.execute_query(query, (f"POS-{date_str}-%",), fetch_one=True)
        next_seq = (count_row[0] if count_row else 0) + 1
        return f"POS-{date_str}-{next_seq:04d}"

    def create_pos_receipt(self, pos_header_data, pos_items_data, user_id, warehouse_id):
        """
        إنشاء إيصال نقطة بيع جديد مع تحديث المخزون وتوليد القيود المحاسبية.
        pos_header_data: dict containing customer_id (optional), total_amount, paid_amount, change_amount, payment_method, etc.
        pos_items_data: list of dicts, each for an item: item_id, quantity, unit_price, discount_value, tax_rate, tax_amount, line_total.
        warehouse_id: ID of the warehouse from which items are sold.
        """
        if not pos_header_data or not pos_items_data:
            return None, "بيانات رأس الإيصال أو البنود مفقودة."
        if not warehouse_id:
            return None, "معرف المستودع مطلوب لعملية نقطة البيع."

        receipt_number = self.generate_pos_receipt_number()
        pos_header_data["receipt_number"] = receipt_number
        pos_header_data["receipt_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pos_header_data["created_by_user_id"] = user_id
        pos_header_data["warehouse_id"] = warehouse_id
        pos_header_data.setdefault("status", "Completed") # POS receipts are typically completed immediately
        pos_header_data.setdefault("currency_id", 1) # Assuming a default currency ID, fetch from settings if needed

        try:
            self.db_manager.begin_transaction()

            # 1. Insert POSReceipt Header
            header_query = """
                INSERT INTO POSReceipts (
                    receipt_number, customer_id, receipt_date, warehouse_id, currency_id,
                    subtotal_amount, total_discount_amount, total_tax_amount, total_amount,
                    payment_method, amount_paid_cash, amount_paid_card, change_given,
                    status, notes, created_by_user_id
                ) VALUES (
                    :receipt_number, :customer_id, :receipt_date, :warehouse_id, :currency_id,
                    :subtotal_amount, :total_discount_amount, :total_tax_amount, :total_amount,
                    :payment_method, :amount_paid_cash, :amount_paid_card, :change_given,
                    :status, :notes, :created_by_user_id
                )
            """
            # Amounts need to be calculated and passed in pos_header_data by UI or here
            # For now, assuming they are passed in pos_header_data
            pos_header_data.setdefault("customer_id", None) 
            pos_header_data.setdefault("notes", "POS Transaction")
            pos_header_data.setdefault("amount_paid_cash", 0.0)
            pos_header_data.setdefault("amount_paid_card", 0.0)
            if pos_header_data.get("payment_method") == "نقداً":
                pos_header_data["amount_paid_cash"] = pos_header_data.get("paid_amount", 0.0)
            elif pos_header_data.get("payment_method") == "بطاقة ائتمان/خصم":
                 pos_header_data["amount_paid_card"] = pos_header_data.get("paid_amount", 0.0)
            # Add logic for mixed payments if UI supports it

            receipt_id = self.db_manager.execute_query(header_query, pos_header_data, is_transaction_part=True)
            if not receipt_id: raise Exception("فشل في إضافة رأس إيصال نقطة البيع.")

            # Journal Entry Lines Accumulation
            jv_lines = []
            total_cogs = 0.0
            total_revenue_for_jv = 0.0 # Revenue net of item discounts
            total_tax_for_jv = pos_header_data.get("total_tax_amount", 0.0)

            # 2. Insert POSReceiptItems and Update Inventory
            item_query = """
                INSERT INTO POSReceiptItems (
                    pos_receipt_id, item_id, description, quantity_sold, unit_price, 
                    discount_amount, tax_rate, tax_amount, line_total
                ) VALUES (
                    :pos_receipt_id, :item_id, :description, :quantity_sold, :unit_price, 
                    :discount_amount, :tax_rate, :tax_amount, :line_total
                )
            """
            for item_data in pos_items_data:
                item_data["pos_receipt_id"] = receipt_id
                item_data.setdefault("description", item_data.get("name"))
                item_data.setdefault("discount_amount", 0.0)
                item_data.setdefault("tax_rate", 0.0)
                item_data.setdefault("tax_amount", 0.0)
                item_data["line_total"] = (item_data["quantity_sold"] * item_data["unit_price"]) - item_data["discount_amount"] + item_data["tax_amount"]

                if not self.db_manager.execute_query(item_query, item_data, is_transaction_part=True):
                    raise Exception(f"فشل في إضافة بند الصنف لإيصال نقطة البيع: {item_data.get('item_id')}")

                # 2a. Update Inventory (Stockable items only)
                # item_full_details = self.item_manager.get_item_details(item_data["item_id"])
                # For now, let's assume item_full_details is fetched and contains item_type, inventory_account_id, cogs_account_id, revenue_account_id, current_cost
                # This is a placeholder for actual item detail fetching
                item_full_details = self.db_manager.execute_query("SELECT item_type, inventory_account_id, cogs_account_id, revenue_account_id, last_cost FROM Items WHERE id = ?", (item_data["item_id"],), fetch_one=True)
                if not item_full_details: raise Exception(f"لم يتم العثور على تفاصيل الصنف {item_data['item_id']}")
                item_full_details = dict(item_full_details)

                if item_full_details.get("item_type") == "Stockable":
                    # Check stock availability
                    stock_check_query = "SELECT quantity_on_hand FROM ItemWarehouses WHERE item_id = ? AND warehouse_id = ?"
                    current_stock_row = self.db_manager.execute_query(stock_check_query, (item_data["item_id"], warehouse_id), fetch_one=True, is_transaction_part=True)
                    if not current_stock_row or current_stock_row[0] < item_data["quantity_sold"]:
                        raise Exception(f"كمية غير كافية في المخزون للصنف: {item_data.get('name', item_data['item_id'])} في المستودع {warehouse_id}")
                    
                    update_stock_query = "UPDATE ItemWarehouses SET quantity_on_hand = quantity_on_hand - ? WHERE item_id = ? AND warehouse_id = ?"
                    self.db_manager.execute_query(update_stock_query, (item_data["quantity_sold"], item_data["item_id"], warehouse_id), is_transaction_part=True)
                    
                    # Add to COGS and Inventory for JV
                    item_cogs = item_data["quantity_sold"] * float(item_full_details.get("last_cost", 0.0))
                    total_cogs += item_cogs
                    jv_lines.append({
                        "account_id": item_full_details["inventory_account_id"],
                        "debit_amount": 0,
                        "credit_amount": item_cogs,
                        "description": f"مخزون صادر لإيصال نقطة بيع {receipt_number} - {item_data.get('name')}"
                    })

                # Accumulate revenue (net of item discount, before overall receipt discount)
                item_revenue = (item_data["quantity_sold"] * item_data["unit_price"]) - item_data["discount_amount"]
                total_revenue_for_jv += item_revenue
                jv_lines.append({
                    "account_id": item_full_details["revenue_account_id"],
                    "debit_amount": 0,
                    "credit_amount": item_revenue,
                    "description": f"إيراد مبيعات لإيصال نقطة بيع {receipt_number} - {item_data.get('name')}"
                })

            # 3. Prepare and Create Journal Voucher
            # Cash/Card Account - Assuming a default cash account or fetched from settings
            # This needs to be configured in the system (e.g., POS terminal settings)
            cash_account_id = pos_header_data["cash_account_id", 10101] # Placeholder for Cash Account ID
            card_account_id = pos_header_data["card_account_id", 10102] # Placeholder for Card Account ID
            tax_account_id = pos_header_data["tax_account_id", 20201]   # Placeholder for Tax Payable Account ID

            if pos_header_data.get("amount_paid_cash", 0.0) > 0:
                jv_lines.append({
                    "account_id": cash_account_id, 
                    "debit_amount": pos_header_data["amount_paid_cash"],
                    "credit_amount": 0,
                    "description": f"نقدية مستلمة لإيصال نقطة بيع {receipt_number}"
                })
            if pos_header_data.get("amount_paid_card", 0.0) > 0:
                jv_lines.append({
                    "account_id": card_account_id, 
                    "debit_amount": pos_header_data["amount_paid_card"],
                    "credit_amount": 0,
                    "description": f"مدفوعات بطاقة لإيصال نقطة بيع {receipt_number}"
                })
            
            if total_tax_for_jv > 0:
                 jv_lines.append({
                    "account_id": tax_account_id,
                    "debit_amount": 0,
                    "credit_amount": total_tax_for_jv,
                    "description": f"ضريبة القيمة المضافة لإيصال نقطة بيع {receipt_number}"
                })
            
            if total_cogs > 0: # Only if there were stockable items
                cogs_master_account_id = self.db_manager.execute_query("SELECT cogs_account_id FROM Items WHERE id = ? LIMIT 1", (pos_items_data[0]["item_id"],), fetch_one=True) # Get a sample COGS account
                if cogs_master_account_id and cogs_master_account_id[0]:
                     jv_lines.append({
                        "account_id": cogs_master_account_id[0], # Use one of the item's COGS accounts or a general one
                        "debit_amount": total_cogs,
                        "credit_amount": 0,
                        "description": f"تكلفة البضاعة المباعة لإيصال نقطة بيع {receipt_number}"
                    })
                else: # Fallback if item specific COGS account not found
                    # Use a default COGS account from settings if available
                    default_cogs_account_id = 50101 # Placeholder
                    jv_lines.append({
                        "account_id": default_cogs_account_id, 
                        "debit_amount": total_cogs,
                        "credit_amount": 0,
                        "description": f"تكلفة البضاعة المباعة لإيصال نقطة بيع {receipt_number}"
                    })

            # Create Journal Voucher (Placeholder for actual call)
            # jv_header = {
            #     "voucher_date": datetime.now().strftime("%Y-%m-%d"),
            #     "description": f"قيد آلي لإيصال نقطة البيع رقم: {receipt_number}",
            #     "voucher_type_id": ... # Get from settings for POS Journal
            # }
            # voucher_id, message = self.financial_voucher_manager.create_journal_voucher(jv_header, jv_lines, user_id, is_transaction_part=True)
            # if not voucher_id: raise Exception(f"فشل في إنشاء القيد المحاسبي: {message}")
            print(f"Journal Voucher lines for POS {receipt_number}: {jv_lines}") # Placeholder for JV creation

            self.db_manager.commit_transaction()
            return receipt_id, f"تم إنشاء إيصال نقطة البيع رقم {receipt_number} بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error in create_pos_receipt: {e}")
            return None, f"فشل في إنشاء إيصال نقطة البيع: {e}"

    def get_all_pos_receipts_summary(self):
        query = """
            SELECT
                pr.id, pr.receipt_number, c.full_name_company as customer_name,
                pr.receipt_date, pr.total_amount, curr.currency_code, pr.status,
                u.username as created_by_user
            FROM POSReceipts pr
            LEFT JOIN Customers c ON pr.customer_id = c.id
            LEFT JOIN Currencies curr ON pr.currency_id = curr.id
            LEFT JOIN Users u ON pr.created_by_user_id = u.id
            ORDER BY pr.receipt_date DESC, pr.id DESC
        """
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_pos_receipt_details(self, receipt_id):
        header_query = """
            SELECT pr.*, 
                   COALESCE(c.full_name_company, c.full_name_person, 'عميل نقدي') as customer_name,
                   curr.currency_code, u.username as created_by_username
            FROM POSReceipts pr
            LEFT JOIN Customers c ON pr.customer_id = c.id
            LEFT JOIN Currencies curr ON pr.currency_id = curr.id
            JOIN Users u ON pr.created_by_user_id = u.id
            WHERE pr.id = ?
        """
        header = self.db_manager.execute_query(header_query, (receipt_id,), fetch_one=True)
        if not header: return None, None
        
        items_query = """
            SELECT pri.*, i.item_code, i.name_ar as item_name
            FROM POSReceiptItems pri
            JOIN Items i ON pri.item_id = i.id
            WHERE pri.pos_receipt_id = ?
        """
        items = self.db_manager.execute_query(items_query, (receipt_id,), fetch_all=True)
        return dict(header) if header else None, [dict(item) for item in items] if items else []


    def get_pos_receipt_data_for_printing(self, receipt_id):
        """Prepares a dictionary with all data needed for printing a POS receipt."""
        header, items = self.get_pos_receipt_details(receipt_id)
        if not header:
            return None

        # You might want to fetch company details for the receipt header as well
        # company_details = self.db_manager.execute_query("SELECT * FROM CompanyProfile WHERE id = 1", fetch_one=True) # Assuming one company profile
        company_details = {"name": "اسم الشركة (مثال)", "address": "عنوان الشركة" , "phone": "123-456-7890", "tax_id": "VAT12345"} # Placeholder

        print_data = {
            "company": dict(company_details) if company_details else {},
            "receipt_header": dict(header),
            "receipt_items": [dict(item) for item in items]
        }
        return print_data



    def print_pos_receipt(self, receipt_id, user_id):
        """
        (النسخة النهائية)
        تجهز بيانات إيصال نقطة البيع وتستدعي الدالة المساعدة لطباعته.
        """
        try:
            header, items = self.get_pos_receipt_details(receipt_id)
            if not header: return None, "لم يتم العثور على تفاصيل الإيصال للطباعة."
            
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}

            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
            else:
                print_settings['company_logo_path_url'] = None

        except Exception as e:
            traceback.print_exc(); return None, f"فشل في جلب بيانات الإيصال: {e}"

        context = {
            "receipt": dict(header),
            "items": [dict(item) for item in items] if items else [],
            "print_settings": print_settings
        }
        
        safe_filename = f"POS_Receipt_{str(header['receipt_number']).replace('/', '_')}.pdf"
        
        # هنا لا نستخدم الدالة العامة لأن إيصال نقاط البيع له تصميم خاص
        # سنقوم بكتابة كود طباعة مخصص له هنا
        try:
            project_root = os.path.abspath(os.path.dirname(__file__) + "/../../")
            templates_path = os.path.join(project_root, 'templates')
            template_loader = jinja2.FileSystemLoader(searchpath=templates_path)
            template_env = jinja2.Environment(loader=template_loader)
            template = template_env.get_template("pos_receipt_template.html")
            
            rendered_html = template.render(context)
            
            # لا نحتاج لملف CSS خارجي هنا لأن الأنماط مضمنة
            html = HTML(string=rendered_html, base_url=project_root)
            
            output_dir = os.path.join(project_root, "Printed_Documents")
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(output_dir, safe_filename)
            
            # حجم مخصص لإيصال طابعة حرارية
            # يمكن تعريف هذه القيم في الإعدادات لاحقًا
            custom_css = CSS(string='@page { size: 80mm 297mm; margin: 2mm; }')
            html.write_pdf(output_path, stylesheets=[custom_css])
            
            return output_path, f"تم إنشاء إيصال PDF بنجاح في: {os.path.abspath(output_path)}"

        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في إنشاء إيصال PDF: {e}"
    
    def generate_sales_return_number(self):
        """(مُعدل) إنشاء رقم مرتجع مبيعات تسلسلي جديد."""
        return self._generate_sequential_number("SalesReturns", "return_number", "SR")

    def get_invoices_for_return(self, customer_id: int):
        """جلب قائمة الفواتير المعتمدة لعميل معين والتي يمكن عمل مرتجع منها."""
        query = """
            SELECT 
                si.id, 
                si.invoice_number, 
                si.invoice_date, 
                si.total_amount
            FROM SalesInvoices si
            WHERE si.customer_id = ? 
            AND si.status IN ('Posted', 'Paid', 'Partially Paid')
            ORDER BY si.invoice_date DESC
        """
        invoices = self.db_manager.execute_query(query, (customer_id,), fetch_all=True)
        return [dict(row) for row in invoices] if invoices else []

    # In file: sales_manager.py

    def get_invoice_items_for_return(self, invoice_id: int):
        """(مُحدث) جلب بنود فاتورة مع حساب الكمية المتبقية وجلب المخزن الأصلي لكل بند."""
        query = """
            SELECT
                sii.id as sales_invoice_item_id,
                sii.item_id,
                i.item_code,
                i.name_ar as item_name,
                sii.description,
                sii.quantity,
                sii.unit_of_measure_id,
                uom.name as unit_of_measure_name,
                sii.unit_price,
                sii.warehouse_id,                         -- <<< إضافة: جلب معرف المخزن الأصلي
                w.name as warehouse_name,                 -- <<< إضافة: جلب اسم المخزن الأصلي
                (SELECT COALESCE(SUM(sri.quantity_returned), 0)
                FROM SalesReturnItems sri
                JOIN SalesReturns sr ON sri.sales_return_id = sr.id
                WHERE sri.sales_invoice_item_id = sii.id AND sr.status != 'Cancelled') as total_returned
            FROM SalesInvoiceItems sii
            JOIN Items i ON sii.item_id = i.id
            JOIN UnitOfMeasures uom ON sii.unit_of_measure_id = uom.id
            LEFT JOIN Warehouses w ON sii.warehouse_id = w.id -- <<< إضافة: ربط مع جدول المخازن
            WHERE sii.sales_invoice_id = ?
        """
        items = self.db_manager.execute_query(query, (invoice_id,), fetch_all=True)
        
        returnable_items = []
        if items:
            for item in items:
                item_dict = dict(item)
                remaining_qty = float(item_dict['quantity']) - float(item_dict['total_returned'])
                if remaining_qty > 0.001:
                    item_dict['returnable_quantity'] = remaining_qty
                    returnable_items.append(item_dict)
        return returnable_items

    # In file: sales_manager.py

    def add_sales_return(self, header_data, items_data, user_id):
        """(مُحدث) إضافة مرتجع مبيعات. لم يعد المخزن في الرأس إجبارياً."""
        if not header_data.get('customer_id'): raise SalesValidationError("يجب تحديد العميل.")
        if not header_data.get('currency_id'): raise SalesValidationError("يجب تحديد العملة.")
        if not items_data: raise SalesValidationError("يجب إضافة بنود للمرتجع.")

        try:
            self.db_manager.begin_transaction()
            return_number = self.generate_sales_return_number()
            total_amount = sum(float(item.get('total_line_amount', 0.0)) for item in items_data)
            
            # تم إزالة warehouse_id من الاستعلام، سيتم إدخاله كـ NULL تلقائياً
            header_query = """
                INSERT INTO SalesReturns (
                    return_number, customer_id, sales_invoice_id, return_date, currency_id,
                    total_amount, reason, status, restock_items, created_by_user_id, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Draft', ?, ?, CURRENT_TIMESTAMP)
            """
            header_params = (
                return_number, header_data['customer_id'], header_data.get('sales_invoice_id'),
                header_data['return_date'], header_data['currency_id'], total_amount,
                header_data.get('reason'), 1 if header_data.get('restock_items', True) else 0, user_id
            )
            return_id = self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)
            if not return_id: raise DatabaseError("فشل في إضافة رأس مرتجع المبيعات.")

            item_query = """
                INSERT INTO SalesReturnItems (
                    sales_return_id, item_id, sales_invoice_item_id, quantity_returned,
                    unit_of_measure_id, unit_price, total_line_amount, warehouse_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """
            for item in items_data:
                if not item.get('warehouse_id'): raise ValidationError(f"المخزن غير محدد للبند: {item.get('item_id')}")
                item_params = (
                    return_id, item['item_id'], item.get('sales_invoice_item_id'),
                    item['quantity_returned'], item['unit_of_measure_id'],
                    item['unit_price'], item['total_line_amount'], item['warehouse_id']
                )
                self.db_manager.execute_query(item_query, item_params, is_transaction_part=True)

            self.db_manager.commit_transaction()
            return return_id, f"تم حفظ المرتجع برقم {return_number} كمسودة."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise DatabaseError(f"فشل في إضافة مرتجع المبيعات: {e}")
        
        
    def update_sales_return(self, return_id, header_data, items_data, user_id):
        """تحديث مرتجع مبيعات موجود بحالة 'مسودة'."""
        current_return = self.db_manager.execute_query("SELECT status FROM SalesReturns WHERE id=?", (return_id,), fetch_one=True)
        if not current_return: raise SalesValidationError("مرتجع المبيعات غير موجود.")
        if current_return['status'] != 'Draft': raise SalesWorkflowError("لا يمكن تعديل مرتجع ليس في حالة 'مسودة'.")
        
        if not header_data.get('customer_id'): raise SalesValidationError("يجب تحديد العميل.")
        if not header_data.get('warehouse_id'): raise SalesValidationError("يجب تحديد المخزن المستلم للمرتجع.")
        if not items_data: raise SalesValidationError("يجب إضافة بنود للمرتجع.")

        try:
            self.db_manager.begin_transaction()
            total_amount = sum(float(item.get('total_line_amount', 0.0)) for item in items_data)
            
            header_query = """
                UPDATE SalesReturns SET
                    customer_id = ?, sales_invoice_id = ?, return_date = ?, currency_id = ?,
                    total_amount = ?, reason = ?, restock_items = ?, warehouse_id = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """
            header_params = (
                header_data['customer_id'], header_data.get('sales_invoice_id'), header_data['return_date'],
                header_data['currency_id'], total_amount, header_data.get('reason'),
                1 if header_data.get('restock_items', True) else 0, header_data['warehouse_id'], return_id
            )
            self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)
            
            self.db_manager.execute_query("DELETE FROM SalesReturnItems WHERE sales_return_id = ?", (return_id,), is_transaction_part=True)
            
            item_query = """
                INSERT INTO SalesReturnItems (
                    sales_return_id, item_id, sales_invoice_item_id, quantity_returned,
                    unit_of_measure_id, unit_price, total_line_amount
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            for item in items_data:
                item_params = (
                    return_id, item['item_id'], item.get('sales_invoice_item_id'),
                    item['quantity_returned'], item['unit_of_measure_id'],
                    item['unit_price'], item['total_line_amount']
                )
                self.db_manager.execute_query(item_query, item_params, is_transaction_part=True)

            self.db_manager.commit_transaction()
            return return_id, "تم تحديث مرتجع المبيعات بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise DatabaseError(f"فشل في تحديث مرتجع المبيعات: {e}")

        # In sales_manager.py
    # In file: sales_manager.py

    def approve_sales_return(self, return_id, user_id):
        """(مُحدث) اعتماد مرتجع مبيعات: تحديث المخزون، إنشاء القيود المحاسبية، وتحديث الحالة."""
        try:
            self.db_manager.begin_transaction()
            
            # الخطوة 1: جلب بيانات المرتجع والتحقق من حالته
            pr_header_row = self.db_manager.execute_query("SELECT * FROM SalesReturns WHERE id = ?", (return_id,), fetch_one=True)
            if not pr_header_row: raise SalesValidationError("مرتجع المبيعات غير موجود.")
            pr_header = dict(pr_header_row)
            if pr_header['status'] != 'Draft': raise SalesWorkflowError("لا يمكن اعتماد مرتجع ليس في حالة 'مسودة'.")

            pr_items_rows = self.db_manager.execute_query("SELECT * FROM SalesReturnItems WHERE sales_return_id = ?", (return_id,), fetch_all=True)
            if not pr_items_rows: raise SalesValidationError("لا توجد بنود في هذا المرتجع.")
            pr_items = [dict(i) for i in pr_items_rows]

            # الخطوة 2: تحديث المخزون إذا كان خيار "إعادة التخزين" مفعلاً
            if pr_header.get('restock_items'):
                for item in pr_items:
                    warehouse_id_for_item = item.get('warehouse_id')
                    if not warehouse_id_for_item: raise ValidationError(f"لم يتم تحديد مخزن الإرجاع للبند {item['id']}")
                    
                    inv_tx_id = self.inventory_manager.record_inventory_transaction(
                        item_id=item['item_id'], warehouse_id=warehouse_id_for_item,
                        transaction_type='Sales Return', quantity_change=float(item['quantity_returned']),
                        unit_cost=self._get_item_cost(item['item_id'], warehouse_id_for_item, is_transaction_part=True),
                        reference_document_type='SalesReturn', reference_document_id=return_id,
                        transaction_date=pr_header['return_date'], is_transaction_part=True
                    )
                    self.db_manager.execute_query("UPDATE SalesReturnItems SET inventory_transaction_id = ? WHERE id = ?", (inv_tx_id, item['id']), is_transaction_part=True)

            # الخطوة 3: إنشاء القيود المحاسبية للمرتجع (الجزء الذي كان مفقوداً)
            journal_rev_id, journal_cogs_id = self._create_accounting_entries_for_return(pr_header, pr_items, user_id, is_transaction_part=True)
            
            # الخطوة 4: تحديث حالة المرتجع وربط أرقام القيود به (الجزء الذي كان مفقوداً)
            update_query = "UPDATE SalesReturns SET status = 'Approved', journal_id_return = ?, journal_id_inventory = ?,  updated_at = CURRENT_TIMESTAMP WHERE id = ?"
            self.db_manager.execute_query(update_query, (journal_rev_id, journal_cogs_id, return_id), is_transaction_part=True)

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("SALES_RETURN_APPROVED", return_id, "SalesReturns", user_id=user_id)
            return True, f"تم اعتماد مرتجع المبيعات رقم {pr_header['return_number']} بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise DatabaseError(f"فشل اعتماد مرتجع المبيعات: {e}")
        
    def get_item_details_for_so_by_id(self, item_id: int):
        """
        (دالة مساعدة جديدة)
        تجلب تفاصيل صنف واحد بالـ ID الخاص به.
        """
        query = """
            SELECT i.id, i.item_code, i.name_ar, i.description, i.default_sale_price, 
                   i.base_unit_of_measure_id, uom.name as unit_name,
                   i.item_type, i.inventory_account_id, i.cogs_account_id, i.revenue_account_id,
                   i.sales_return_account_id
            FROM Items i
            JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.id = ?
        """
        item = self.db_manager.execute_query(query, (item_id,), fetch_one=True)
        return dict(item) if item else None

    # In file: sales_manager.py

    def _create_accounting_entries_for_return(self, pr_header, pr_items, user_id, is_transaction_part=False):
        """
        (النسخة النهائية والمعدّلة)
        إنشاء قيود مرتجع المبيعات (عكس الإيراد وعكس التكلفة) باستخدام الحسابات التحليلية الصحيحة.
        """
        
        # --- القيد الأول: قيد عكس الإيرادات ---
        rev_return_lines = []
        
        # الحل 1: جلب الحساب التحليلي للعميل
        customer_details = self.db_manager.execute_query(
            "SELECT ar_account_id FROM Customers WHERE id = ?", 
            (pr_header['customer_id'],), fetch_one=True, is_transaction_part=is_transaction_part
        )
        if not customer_details or not customer_details['ar_account_id']:
            raise SalesValidationError(f"لم يتم تحديد حساب الذمم المدينة للعميل ID: {pr_header['customer_id']}")
        customer_ar_account_id = customer_details['ar_account_id']

        # الطرف المدين: حساب مردودات ومسموحات المبيعات (حساب عكسي للإيراد)
        total_return_value = float(pr_header['total_amount'])
        sales_return_account_id = self._get_system_account_id('SALES_RETURNS_ALLOWANCES')
        rev_return_lines.append({
            'account_id': sales_return_account_id, 
            'debit_amount': total_return_value, 
            'credit_amount': 0,
            'description': f"قيمة مرتجع مبيعات رقم {pr_header['return_number']}"
        })
        
        # الطرف الدائن: الحساب التحليلي للعميل لتخفيض مديونيته
        rev_return_lines.append({
            'account_id': customer_ar_account_id, 
            'debit_amount': 0, 
            'credit_amount': total_return_value,
            'description': f"تخفيض الذمة للمرتجع رقم {pr_header['return_number']}"
        })
        
        journal_rev_id = self.accounting_manager.create_journal_entry(
            journal_date=pr_header['return_date'], 
            description=f"قيد مرتجع مبيعات رقم: {pr_header['return_number']}",
            lines_data=rev_return_lines, 
            user_id=user_id, 
            source_doc_type='SalesReturn',
            source_doc_id=pr_header['id'], 
            is_transaction_part=is_transaction_part
        )

        # --- القيد الثاني: قيد عكس التكلفة وإعادة البضاعة للمخزون ---
        journal_cogs_id = None
        if pr_header.get('restock_items'):
            inventory_debits = {}
            cogs_credits = {}

            for item in pr_items:
                item_details = self.get_item_details_for_so_by_id(item['item_id'])
                if item_details and item_details.get('item_type') == 'Stockable':
                    warehouse_id = item['warehouse_id']
                    item_cost = self._get_item_cost(item['item_id'], warehouse_id, is_transaction_part=True)
                    line_cogs = float(item['quantity_returned']) * item_cost
                    
                    if line_cogs > 0:
                        # الحل 2: الطرف المدين: حساب المخزون (من المخزن الفرعي)
                        wh_details = self.db_manager.execute_query("SELECT chart_of_account_id FROM Warehouses WHERE id = ?", (warehouse_id,), fetch_one=True, is_transaction_part=is_transaction_part)
                        if not wh_details or not wh_details['chart_of_account_id']:
                            raise SalesValidationError(f"المخزن المحدد للبند {item.get('item_name')} غير مرتبط بحساب.")
                        
                        inventory_account_id = wh_details['chart_of_account_id']
                        inventory_debits[inventory_account_id] = inventory_debits.get(inventory_account_id, 0) + line_cogs

                        # الطرف الدائن: حساب تكلفة البضاعة المباعة (لإلغاء المصروف)
                        cogs_account_id = item_details.get('cogs_account_id')
                        if not cogs_account_id: raise SalesValidationError(f"لم يتم تحديد حساب تكلفة البضاعة المباعة للصنف: {item.get('item_name')}")
                        cogs_credits[cogs_account_id] = cogs_credits.get(cogs_account_id, 0) + line_cogs

            if inventory_debits:
                cogs_return_lines = []
                for acc_id, total_inv in inventory_debits.items():
                    cogs_return_lines.append({'account_id': acc_id, 'debit_amount': round(total_inv, 2), 'credit_amount': 0, 'description': "إعادة بضاعة للمخزن"})
                for acc_id, total_cogs in cogs_credits.items():
                    cogs_return_lines.append({'account_id': acc_id, 'debit_amount': 0, 'credit_amount': round(total_cogs, 2), 'description': "عكس تكلفة البضاعة المباعة"})

                journal_cogs_id = self.accounting_manager.create_journal_entry(
                    journal_date=pr_header['return_date'], 
                    description=f"قيد عكس تكلفة مرتجع رقم: {pr_header['return_number']}",
                    lines_data=cogs_return_lines, 
                    user_id=user_id, 
                    source_doc_type='SalesReturn_COGS',
                    source_doc_id=pr_header['id'], 
                    is_transaction_part=is_transaction_part
                )
        
        return journal_rev_id, journal_cogs_id



    def get_sales_orders_for_invoicing(self, filters: dict = None):
        """
        (النسخة النهائية والمحسنة - Multi-UoM)
        تجلب أوامر البيع الجاهزة للفوترة.
        تم تحديث الاستعلام لاستخدام أعمدة الوحدة الأساسية (Base Unit) للمقارنة الدقيقة.
        """
        params = {}
        
        # تم تحديث أسماء الأعمدة لتتوافق مع قاعدة البيانات الجديدة
        # نستخدم quantity_in_base_unit للمقارنة لضمان الدقة الحسابية
        query = """
            SELECT
                so.id,
                so.order_number,
                c.full_name_company as customer_name,
                so.order_date,
                so.total_amount,
                curr.currency_code,
                so.status,
                -- تجميع الكميات بالوحدة الأساسية للمقارنة
                SUM(soi.quantity_ordered_in_base_unit) as total_ordered_base,
                COALESCE(SUM(soi.quantity_shipped_in_base_unit), 0) as total_shipped_base,
                COALESCE(
                    (SELECT SUM(sii.quantity_in_base_unit) 
                    FROM SalesInvoiceItems sii 
                    JOIN SalesInvoices si ON sii.sales_invoice_id = si.id
                    WHERE sii.sales_order_item_id IN (SELECT id FROM SalesOrderItems WHERE sales_order_id = so.id)
                    AND si.status != 'Cancelled'), 0
                ) as total_invoiced_base
            FROM SalesOrders so
            JOIN Customers c ON so.customer_id = c.id
            JOIN Currencies curr ON so.currency_id = curr.id
            JOIN SalesOrderItems soi ON so.id = soi.sales_order_id
            WHERE so.status IN ('Confirmed', 'Partially Shipped', 'Fully Shipped')
        """

        # إضافة الفلاتر القياسية
        if filters:
            if filters.get('customer_id'):
                query += " AND so.customer_id = :customer_id"
                params['customer_id'] = filters['customer_id']
            if filters.get('start_date'):
                query += " AND so.order_date >= :start_date"
                params['start_date'] = filters['start_date']
            if filters.get('end_date'):
                query += " AND so.order_date <= :end_date"
                params['end_date'] = filters['end_date']
                
        query += " GROUP BY so.id"

        # إضافة فلتر حالة الفوترة المتقدم (مقارنة الكميات الأساسية)
        invoicing_status = filters.get('invoicing_status') if filters else 'ready_for_invoicing'

        if invoicing_status == 'ready_for_invoicing':
            # جاهز للفوترة: الكمية المشحونة (أساسي) أكبر من الكمية المفوترة (أساسي)
            # نستخدم فارق بسيط (0.001) لتجنب مشاكل الأرقام العشرية
            query += " HAVING (total_shipped_base - total_invoiced_base) > 0.001"
        elif invoicing_status == 'partially_invoiced':
            # تمت فوترته جزئياً
            query += " HAVING total_invoiced_base > 0.001 AND (total_shipped_base - total_invoiced_base) > 0.001"
        elif invoicing_status == 'not_invoiced':
            # لم تتم فوترته بعد
            query += " HAVING total_shipped_base > 0.001 AND total_invoiced_base < 0.001"
        
        # إذا كانت الحالة 'all'، لا نضيف شرط HAVING

        query += " ORDER BY so.order_date DESC, so.id DESC"
        
        results = self.db_manager.execute_query(query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []
    
    def get_data_for_consolidated_invoice(self, so_ids: list[int]):
        """
        (دالة جديدة)
        تجمع البيانات لإنشاء فاتورة مجمعة، وتتحقق من تطابق العميل والعملة.
        """
        if not so_ids: return None, None
        
        headers = [self.get_sales_order_details(so_id)[0] for so_id in so_ids]
        if not all(headers): return None, None # أحد الأوامر غير موجود

        first_header = headers[0]
        customer_id = first_header['customer_id']
        currency_id = first_header['currency_id']
        if not all(h['customer_id'] == customer_id for h in headers) or \
        not all(h['currency_id'] == currency_id for h in headers):
            return None, None # لا يمكن دمج أوامر لعملاء/عملات مختلفة

        consolidated_items = []
        for so_id in so_ids:
            items_to_invoice = self.get_unbilled_delivered_items_for_so(so_id)
            consolidated_items.extend(items_to_invoice)
            
        consolidated_header = {
            "customer_id": customer_id,
            "currency_id": currency_id,
            "customer_name": first_header['customer_name'],
            "currency_code": first_header['currency_code'],
            "source_order_numbers": [h['order_number'] for h in headers]
        }
        return consolidated_header, consolidated_items

 
    def create_invoice_from_multiple_so(self, so_ids: list[int], invoice_date_str: str, due_date_str: str, notes: str, user_id: int):
        """
        (دالة مُعدّلة)
        إنشاء فاتورة مبيعات واحدة مجمعة من عدة أوامر بيع.
        """
        try:
            self.db_manager.begin_transaction()
            header_data, consolidated_items = self.get_data_for_consolidated_invoice(so_ids)
            if not header_data or not consolidated_items:
                raise SalesValidationError("فشل تجميع البيانات من أوامر البيع المحددة.")

            total_amount = sum(float(item.get('total_line_amount', 0)) for item in consolidated_items)
            subtotal_amount = sum(float(item.get('quantity_ordered', 0)) * float(item.get('unit_price', 0)) for item in consolidated_items)
            discount_amount = sum(float(item.get('discount_amount', 0)) for item in consolidated_items)
            tax_amount = sum(float(item.get('tax_amount', 0)) for item in consolidated_items)
            
            invoice_header_data = {
                'invoice_number': self.generate_invoice_number(),
                'customer_id': header_data['customer_id'],
                'sales_order_id': None, 
                'invoice_date': invoice_date_str,
                'due_date': due_date_str,
                'currency_id': header_data['currency_id'],
                'subtotal_amount': subtotal_amount, 'discount_amount': discount_amount,
                'tax_amount': tax_amount, 'total_amount': total_amount, 'notes': notes,
                'invoice_type': 'SO_Based'  # <<< إضافة مهمة: تحديد نوع الفاتورة بشكل صريح
            }

            invoice_id, message = self._add_sales_invoice_entry(invoice_header_data, consolidated_items, user_id)
            if not invoice_id: raise DatabaseError(message)

            self.db_manager.commit_transaction()
            return invoice_id, f"تم إنشاء الفاتورة المجمعة رقم {invoice_header_data['invoice_number']} بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            return None, f"حدث خطأ غير متوقع: {e}"

    def get_all_sales_returns_summary(self):
        """جلب ملخص جميع مرتجعات المبيعات لعرضها في الجدول الرئيسي."""
        query = """
            SELECT 
                sr.id, sr.return_number, sr.return_date, c.full_name_company as customer_name,
                si.invoice_number, sr.total_amount, curr.currency_code, sr.status
            FROM SalesReturns sr
            JOIN Customers c ON sr.customer_id = c.id
            JOIN Currencies curr ON sr.currency_id = curr.id
            LEFT JOIN SalesInvoices si ON sr.sales_invoice_id = si.id
            ORDER BY sr.return_date DESC, sr.id DESC
        """
        returns = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in returns] if returns else []

    def get_sales_return_details(self, return_id):
        """جلب التفاصيل الكاملة لمرتجع مبيعات محدد (رأس وبنود)."""
        header_query = """
            SELECT sr.*, c.full_name_company as customer_name, curr.currency_code,
                   si.invoice_number, w.name as warehouse_name
            FROM SalesReturns sr
            JOIN Customers c ON sr.customer_id = c.id
            JOIN Currencies curr ON sr.currency_id = curr.id
            LEFT JOIN SalesInvoices si ON sr.sales_invoice_id = si.id
            LEFT JOIN Warehouses w ON sr.warehouse_id = w.id
            WHERE sr.id = ?
        """
        header = self.db_manager.execute_query(header_query, (return_id,), fetch_one=True)
        if not header: return {'header': None, 'items': []}

        items_query = """
            SELECT sri.*, i.item_code, i.name_ar as item_name, uom.name as unit_of_measure_name
            FROM SalesReturnItems sri
            JOIN Items i ON sri.item_id = i.id
            JOIN UnitOfMeasures uom ON sri.unit_of_measure_id = uom.id
            WHERE sri.sales_return_id = ?
        """
        items = self.db_manager.execute_query(items_query, (return_id,), fetch_all=True)
        return {'header': dict(header), 'items': [dict(item) for item in items] if items else []}
    
     

    def get_item_stock_across_warehouses(self, item_id: int):
        """
        (دالة جديدة)
        تجلب رصيد صنف معين في جميع المخازن التي يتواجد بها.
        تُرجع قائمة من القواميس، كل قاموس يحتوي على تفاصيل المخزن ورصيد الصنف فيه.
        """
        if not item_id:
            return []
        query = """
            SELECT
                w.id as warehouse_id,
                w.name as warehouse_name,
                iws.current_quantity
            FROM ItemWarehouseStock iws
            JOIN Warehouses w ON iws.warehouse_id = w.id
            WHERE iws.item_id = ? AND w.is_active = 1
            ORDER BY iws.current_quantity DESC
        """
        try:
            stock_data = self.db_manager.execute_query(query, (item_id,), fetch_all=True)
            return [dict(row) for row in stock_data] if stock_data else []
        except Exception as e:
            print(f"Error fetching item stock across warehouses for item_id {item_id}: {e}")
            return []

