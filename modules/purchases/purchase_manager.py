# accounting_system/modules/purchases/purchase_manager.py
import os
import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_RIGHT, TA_CENTER, TA_LEFT
import traceback
import os
import jinja2
from weasyprint import HTML, CSS
from PyQt6.QtWidgets import QFileDialog
from core.db_manager import DBManager
from datetime import datetime, date
# from ui.purchases.direct_purchase_widget import DirectPurchaseListWindow # Should not be imported by manager
from modules.purchases.purchase_exceptions import ValidationError, DatabaseError, WorkflowError, PermissionError
from core.session_manager import SessionManager
from core.accounting_manager import AccountingManager # Placeholder for future integration
from core.inventory_manager import InventoryManager # Placeholder for future integration
from core.activity_logger import ActivityLogger # <<< إضافة جديدة
from modules.inventory.item_manager import ItemManager
import sys

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller. """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        # Not running in a bundle, so the path is relative to the script
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)
class PurchaseManager:
    def __init__(self, db_manager=None):
        # This approach ensures that all managers initialized from here
        # share the exact same database connection, preventing lock errors.
        self.db_manager = db_manager if db_manager is not None else DBManager()
        
        self.accounting_manager = AccountingManager(db_manager=self.db_manager)
        self.inventory_manager = InventoryManager(db_manager=self.db_manager)
        self.item_manager = ItemManager() 
        self.activity_logger = ActivityLogger() # <<< إضافة جديدة

        
        self._register_arabic_font()


    def _generate_document_pdf(self, template_name: str, context: dict, output_filename: str):
        """
        (دالة مساعدة عامة) تولد PDF من قالب HTML.
        """
        try:
            # 1. إعداد مسارات Jinja2
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
            templates_path = os.path.join(project_root, 'templates')
            template_loader = jinja2.FileSystemLoader(searchpath=templates_path)
            template_env = jinja2.Environment(loader=template_loader)

            # 2. إضافة base_path إلى context للسماح بالوصول لملفات CSS
            context['base_path'] = f"file:///{project_root.replace('\\', '/')}"

            # 3. توليد الـ HTML
            template = template_env.get_template(template_name)
            rendered_html = template.render(context)

            # 4. إعداد مسار CSS الثابت
            static_css_path = os.path.join(project_root, 'static', 'css', 'style.css')
            
            # 5. إنشاء PDF
            html = HTML(string=rendered_html, base_url=project_root)
            output_dir = os.path.join(project_root, "Printed_Documents")
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(output_dir, output_filename)
            
            html.write_pdf(output_path, stylesheets=[CSS(static_css_path)])
            
            return output_path, f"تم إنشاء ملف PDF بنجاح في: {os.path.abspath(output_path)}"
        
        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في إنشاء ملف الـ PDF: {e}"
        
        
    def _register_arabic_font(self):
        """
        Registers different styles (Normal, Bold) of an Arabic font 
        for ReportLab to use in PDF generation.
        """
        # ** FIX: Corrected file paths **
        font_paths = {
            'DejaVuSans':resource_path("assets/fonts/DejaVuSans.ttf"),
            'DejaVuSans-Bold':resource_path("assets/fonts/DejaVuSans-Bold.ttf"),
        }

        # Check for font existence and register them
        font_registered = False
        bold_font_registered = False
        
        # Register Normal font
        normal_font_path = font_paths['DejaVuSans']
        if os.path.exists(normal_font_path):
            pdfmetrics.registerFont(TTFont('DejaVuSans', normal_font_path))
            font_registered = True
        else:
            print(f"Warning: Font file not found at {normal_font_path}. PDF styling may not work correctly.")
            return # Exit if base font is missing

        # Register Bold font
        bold_font_path = font_paths['DejaVuSans-Bold']
        if os.path.exists(bold_font_path):
            pdfmetrics.registerFont(TTFont('DejaVuSans-Bold', bold_font_path))
            bold_font_registered = True
        else:
            print(f"Warning: Bold font file not found at {bold_font_path}. Bold text will not be rendered in PDF.")

        # Register family if both variants are available
        if font_registered and bold_font_registered:
            pdfmetrics.registerFontFamily('DejaVuSans', normal='DejaVuSans', bold='DejaVuSans-Bold')
            print("Successfully registered DejaVuSans font family with normal and bold variants.")
        elif font_registered:
            # If only normal font is available, make bold an alias for normal to prevent crashes
            pdfmetrics.registerFontFamily('DejaVuSans', normal='DejaVuSans', bold='DejaVuSans')
            print("Warning: Bold font variant not found. Bold text will render as normal.")

    def get_base_currency_info(self):
        query = "SELECT id, currency_code FROM Currencies WHERE is_base_currency = 1"
        return self.db_manager.execute_query(query, fetch_one=True)
    



    def generate_vendor_bill_pdf(self, bill_id: int):
        """
        (النسخة المصححة) تجهز بيانات فاتورة المورد وتستدعي الدالة المساعدة لطباعتها.
        """
        try:
            details = self.get_vendor_bill_details(bill_id)
            if not details or not details.get('header'):
                return None, f"لم يتم العثور على تفاصيل فاتورة المورد بالمعرف: {bill_id}."
            
            header = details['header']
            items_original = details['items']

            # ▼▼▼ بداية التعديل: إضافة الحقل المفقود لضمان التوافق مع القالب ▼▼▼
            items_for_print = []
            for item in items_original:
                item_dict = dict(item) # تحويل الصف إلى قاموس
                # إضافة الحقل المتوقع من القالب. نستخدم سعر الوحدة كقيمة له.
                item_dict['landed_unit_cost'] = item_dict.get('price_in_selected_unit', 0.0)
                items_for_print.append(item_dict)
            # ▲▲▲ نهاية التعديل ▲▲▲

            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}

            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
            else:
                print_settings['company_logo_path_url'] = None

        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في جلب بيانات فاتورة المورد: {e}"

        context = {
            "doc": {
                "title": "فاتورة مورد",
                "number": header.get('bill_number'),
                "date": header.get('bill_date'),
                "due_date": header.get('due_date'),
                "total_amount": header.get('total_amount', 0.0),
                "subtotal_amount": header.get('subtotal_amount', 0.0),
                "discount_amount": header.get('discount_amount', 0.0),
                "tax_amount": header.get('tax_amount', 0.0),
                "sales_order_number": header.get('po_number')
            },
            "items": items_for_print, # استخدام قائمة البنود المعدلة
            "customer": {
                'name': header.get('payee_name', ''), 
                'address': '', 
                'phone': ''
            },
            "print_settings": print_settings
        }
        
        safe_filename = f"Vendor_Bill_{str(header.get('bill_number')).replace('/', '_')}.pdf"
        return self._generate_document_pdf("document_template.html", context, safe_filename)
    


    # purchase_manager.py

    def get_active_vendors_for_selection(self):
        """
        (نسخة معدلة)
        تجلب الموردين النشطين مع اسم فئة المورد (مثل 'محلي' أو 'دولي').
        """
        query = """
            SELECT v.id, v.full_name_company, vc.name as category_name
            FROM Vendors v
            LEFT JOIN VendorCategories vc ON v.vendor_category_id = vc.id
            WHERE v.is_active = 1 
            ORDER BY v.full_name_company
        """
        vendors = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in vendors] if vendors else []

    def get_active_items_for_po(self): # Also used for direct purchases/returns potentially
        query = """
            SELECT i.id, i.item_code, i.name_ar, i.default_purchase_price, 
                   i.base_unit_of_measure_id, uom.name as unit_name,
                   i.inventory_account_id, i.cogs_account_id , i.expense_account_id, i.item_type
            FROM Items i
            JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.is_active = 1 AND (i.item_type = 'Stockable' OR i.item_type = 'Non-Stockable' OR i.item_type = 'Service')
            ORDER BY i.item_code
        """
        items = self.db_manager.execute_query(query, fetch_all=True)
        # تحويل كل صف من نوع sqlite3.Row إلى قاموس dict
        return [dict(item) for item in items] if items else []

    def get_currencies_for_selection(self):
        """
        Fetches currencies for use in dropdowns, now including rate and base flag.
        """
        query = """
            SELECT id, currency_code,currency_name, exchange_rate, is_base_currency
            FROM Currencies
            WHERE is_active = 1
            ORDER BY is_base_currency DESC, currency_code
        """
        currencies = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in currencies] if currencies else []

    # استبدل هذه الدالة بالكامل في purchase_manager.py
    def get_item_details_for_po(self, item_id):
        query = """
            SELECT i.id, i.item_code, i.name_ar, i.description, i.default_purchase_price,
                   i.base_unit_of_measure_id, uom.name as unit_name, uom.abbreviation as unit_abbreviation,
                   i.inventory_account_id, i.cogs_account_id, i.item_type, i.expense_account_id
            FROM Items i
            JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.id = ? AND i.is_active = 1
        """
        # --- بداية التعديل ---
        result = self.db_manager.execute_query(query, (item_id,), fetch_one=True)
        # قم بتحويل النتيجة إلى قاموس قبل إرجاعها
        return dict(result) if result else None
        # --- نهاية التعديل ---
    def get_item_details_for_po_by_code(self, item_code): # For item code lookup
        query = """
            SELECT i.id, i.item_code, i.name_ar, i.description, i.default_purchase_price,
                   i.base_unit_of_measure_id, uom.name as unit_name, uom.abbreviation as unit_abbreviation,
                   i.inventory_account_id, i.cogs_account_id, i.item_type, i.expense_account_id
            FROM Items i
            JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.item_code = ? AND i.is_active = 1
        """
        return self.db_manager.execute_query(query, (item_code,), fetch_one=True)


    def get_active_currencies_for_selection(self):
        query = "SELECT id, currency_code, currency_name, exchange_rate FROM Currencies WHERE is_active = 1 ORDER BY currency_code" # Added exchange_rate
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_active_payment_terms_for_selection(self):
        query = "SELECT id, name, days_due FROM PaymentTerms ORDER BY name" # Added days_due
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_payment_terms_for_selection(self): # Kept this as it was used in PO widget
        query = "SELECT id, name, days_due FROM PaymentTerms ORDER BY name"
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_active_warehouses_for_selection(self):
        query = "SELECT id, name FROM Warehouses WHERE is_active = 1 ORDER BY name"
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_vendor_by_id(self, vendor_id):
        query = "SELECT * FROM Vendors WHERE id = ?"
        vendor = self.db_manager.execute_query(query, (vendor_id,), fetch_one=True)
        return dict(vendor) if vendor else None

    def get_warehouse_by_id(self, warehouse_id):
        query = "SELECT * FROM Warehouses WHERE id = ?"
        warehouse = self.db_manager.execute_query(query, (warehouse_id,), fetch_one=True)
        return dict(warehouse) if warehouse else None
        

    # purchase_manager.py

    def get_active_expense_or_inventory_accounts(self):
        """
        (النسخة النهائية والمصححة 100%)
        تجلب جميع الحسابات القابلة للاستخدام في فواتير المشتريات،
        بما في ذلك الحسابات الفرعية العادية والحسابات الرقابية الهامة مثل المخزون.
        """
        query = """
            SELECT ca.id, ca.account_code, ca.account_name
            FROM ChartOfAccounts ca
            JOIN AccountTypes at ON ca.account_type_id = at.id
            WHERE ca.is_active = 1 
            AND at.base_type IN ('Assets', 'Expenses', 'Cost of Goods Sold')
            AND (ca.is_sub_account = 1 OR ca.is_control_account = 1) -- تم تصحيح اسم العمود هنا
            ORDER BY ca.account_code;
        """
        # تحويل النتائج إلى قائمة من القواميس لضمان التوافق
        accounts = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(acc) for acc in accounts] if accounts else []
    
    def get_default_account_for_item(self, item_id):
        item_details = self.db_manager.execute_query(
            "SELECT item_type, inventory_account_id, expense_account_id, cogs_account_id FROM Items WHERE id = ?",
            (item_id,), fetch_one=True
        )
        if item_details:
            if item_details['item_type'] == 'Stockable' and item_details['inventory_account_id']:
                return item_details['inventory_account_id']
            # For Non-Stockable or Service, it might be an expense account
            if item_details['item_type'] in ['Non-Stockable', 'Service'] and item_details['expense_account_id']:
                 return item_details['expense_account_id']
            # Fallback or further logic might be needed if specific expense_account_id isn't set
        return None
    
    def _calculate_item_line_totals(self, quantity, unit_price, discount_percentage, tax_rate):
        """
        Calculates various amounts for an item line.
        Returns a dictionary with:
        - subtotal_before_discount (qty * price)
        - discount_amount
        - subtotal_after_discount
        - tax_amount (calculated on subtotal_after_discount)
        - total_line_amount
        """
        subtotal_before_discount = quantity * unit_price
        discount_amount = subtotal_before_discount * (discount_percentage / 100.0)
        subtotal_after_discount = subtotal_before_discount - discount_amount
        tax_amount = subtotal_after_discount * (tax_rate / 100.0)
        total_line_amount = subtotal_after_discount + tax_amount
        return {
            'subtotal_before_discount': subtotal_before_discount,
            'discount_amount': discount_amount,
            'subtotal_after_discount': subtotal_after_discount,
            'tax_amount': tax_amount,
            'total_line_amount': total_line_amount
        }



  # --- Purchase Order (PO) Methods ---
    def generate_po_number(self):
        """
        (معدلة) تولد رقم أمر شراء تسلسلي بسيط (مثال: PO-1, PO-2).
        """
        # نعتمد على أعلى 'id' في الجدول لتحديد الرقم التالي، 
        # فهذه الطريقة هي الأكثر ضمانًا للحصول على تسلسل صحيح.
        query = "SELECT MAX(id) FROM PurchaseOrders"
        last_id_row = self.db_manager.execute_query(query, fetch_one=True)
        
        last_id = 0
        if last_id_row and last_id_row[0] is not None:
            last_id = last_id_row[0]
            
        next_seq = last_id + 1
        return f"PO-{next_seq}"

    def create_purchase_order(self, po_header_data, po_items_data, user_id):
        if not SessionManager.has_permission('purchases.po.create'):
            raise PermissionError("ليس لديك صلاحية إنشاء أمر شراء جديد.")
        
        if not po_header_data or not po_items_data:
            raise ValidationError("بيانات رأس أمر الشراء أو البنود مفقودة.")
        
        payee_type = po_header_data.get('payee_type')
        if not payee_type:
            raise ValidationError("يجب تحديد نوع المستفيد.")
        if payee_type in ['vendor', 'customer', 'account'] and not po_header_data.get('payee_id'):
            raise ValidationError(f"يجب تحديد المستفيد من نوع '{payee_type}'.")
        if payee_type == 'external' and not po_header_data.get('external_payee_name'):
             raise ValidationError("يجب إدخال اسم المستفيد الخارجي.")
        if not po_header_data.get('currency_id'): 
             raise ValidationError("يجب تحديد العملة.")
        
        valid_items = []
        for idx, item_data in enumerate(po_items_data):
            if not item_data.get('item_id'): raise ValidationError(f"البند رقم {idx+1}: يجب تحديد الصنف.")
            if not item_data.get('warehouse_id'): raise ValidationError(f"البند رقم {idx+1}: يجب تحديد المخزن.")
            
            qty_selected = float(item_data.get('quantity_in_selected_unit', 0))
            if qty_selected <= 0: raise ValidationError(f"البند رقم {idx+1}: يجب أن تكون الكمية أكبر من صفر.")
            
            price_selected = float(item_data.get('price_in_selected_unit', 0.0))
            
            line_calcs = self._calculate_item_line_totals(qty_selected, price_selected, float(item_data.get('discount_percentage', 0.0)), float(item_data.get('tax_rate', 0.0)))
            item_data.update(line_calcs)
            item_data['subtotal'] = line_calcs['subtotal_before_discount']
            
            # --- منطق الوحدات المتعددة ---
            factor = self.item_manager.get_conversion_factor(item_data['item_id'], item_data['unit_of_measure_id'])
            item_data['quantity_in_base_unit'] = qty_selected * factor
            
            valid_items.append(item_data)

        if not valid_items:
            raise ValidationError("يجب إضافة بند واحد على الأقل بكمية صالحة.")

        try:
            self.db_manager.begin_transaction()

            landed_costs_data = {'shipping_fees': float(po_header_data.get('shipping_fees', 0.0)), 'customs_fees': float(po_header_data.get('customs_fees', 0.0)), 'insurance_fees': float(po_header_data.get('insurance_fees', 0.0)), 'other_taxes_fees': float(po_header_data.get('other_taxes_fees', 0.0))}
            items_with_landed_cost = self._distribute_landed_costs(valid_items, landed_costs_data)
            base_total_amount = sum(item['total_line_amount'] for item in items_with_landed_cost)
            total_landed_costs = sum(landed_costs_data.values())
            overall_total_amount = base_total_amount + total_landed_costs

            header_query = """
                INSERT INTO PurchaseOrders (
                    po_number, order_date, expected_delivery_date, 
                    payee_type, payee_id, external_payee_name, vendor_id,
                    currency_id, total_amount, status, payment_term_id, shipping_address,
                    notes, created_by_user_id, created_at, updated_at,
                    shipping_fees, customs_fees, insurance_fees, other_taxes_fees,
                    shipping_account_id, customs_account_id, insurance_account_id, other_taxes_account_id
                ) VALUES (
                    :po_number, :order_date, :expected_delivery_date,
                    :payee_type, :payee_id, :external_payee_name, :vendor_id,
                    :currency_id, :total_amount, :status, :payment_term_id, :shipping_address,
                    :notes, :created_by_user_id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP,
                    :shipping_fees, :customs_fees, :insurance_fees, :other_taxes_fees,
                    :shipping_account_id, :customs_account_id, :insurance_account_id, :other_taxes_account_id
                )
            """
            header_params = {**po_header_data, **landed_costs_data}
            header_params.update({
                'po_number': po_header_data.get('po_number') or self.generate_po_number(),
                'total_amount': overall_total_amount,
                'status': 'Draft',
                'created_by_user_id': user_id,
                'vendor_id': po_header_data.get('payee_id') if po_header_data.get('payee_type') == 'vendor' else None
            })
            po_id = self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)
            if not po_id: raise DatabaseError("فشل في إضافة رأس أمر الشراء.")

            item_query = """
                INSERT INTO PurchaseOrderItems (
                    purchase_order_id, item_id, description, 
                    unit_of_measure_id, quantity_in_selected_unit, price_in_selected_unit, quantity_in_base_unit,
                    discount_percentage, discount_amount, tax_rate, tax_amount,
                    subtotal, total_line_amount, warehouse_id, landed_unit_cost
                ) VALUES (
                    :purchase_order_id, :item_id, :description, 
                    :unit_of_measure_id, :quantity_in_selected_unit, :price_in_selected_unit, :quantity_in_base_unit,
                    :discount_percentage, :discount_amount, :tax_rate, :tax_amount,
                    :subtotal, :total_line_amount, :warehouse_id, :landed_unit_cost
                )
            """
            for item_data in items_with_landed_cost:
                item_data['purchase_order_id'] = po_id
                if not self.db_manager.execute_query(item_query, item_data, is_transaction_part=True):
                    raise DatabaseError(f"فشل في إضافة بند الصنف: {item_data.get('item_id')}")
            
            self._log_po_status_change(po_id, None, 'Draft', user_id, "إنشاء أمر شراء", is_transaction_part=True)
            self.db_manager.commit_transaction()
            
            details = {'number': header_params['po_number'], 'payee_id': header_params.get('payee_id')}
            self.activity_logger.log_activity("PO_CREATED", po_id, "PurchaseOrders", details, user_id)

            return po_id, f"تم إنشاء أمر الشراء رقم {header_params['po_number']} بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise

    def can_edit_or_cancel_approved_po(self, po_id: int) -> tuple[bool, str]:
        """
        (دالة جديدة)
        تتحقق مما إذا كان يمكن تعديل أو إلغاء أمر شراء معتمد.
        الشرط هو عدم استلام أي كمية من أي بند فيه.
        """
        try:
            is_received = self.db_manager.execute_query(
                "SELECT 1 FROM PurchaseOrderItems WHERE purchase_order_id = ? AND received_quantity > 0 LIMIT 1",
                (po_id,), fetch_one=True
            )
            if is_received:
                return False, "لا يمكن تعديل أو إلغاء أمر الشراء لأنه تم استلام بضاعة بناءً عليه."
            
            # يمكنك إضافة شروط أخرى هنا مستقبلاً، مثل التحقق من الفواتير
            
            return True, "يمكن تعديل أمر الشراء."
        except Exception as e:
            traceback.print_exc()
            return False, f"حدث خطأ أثناء التحقق: {e}"



    def update_purchase_order(self, po_id, po_header_data, po_items_data, user_id):
        if not SessionManager.has_permission('purchases.po.edit'):
            raise PermissionError("ليس لديك صلاحية تعديل أمر الشراء.")
        
        current_po = self.get_purchase_order_details(po_id)
        if not current_po: raise ValidationError("أمر الشراء غير موجود.")
        
        payee_type = po_header_data.get('payee_type')
        if not payee_type: raise ValidationError("يجب تحديد نوع المستفيد.")
        if payee_type in ['vendor', 'customer', 'account'] and not po_header_data.get('payee_id'):
            raise ValidationError(f"يجب تحديد المستفيد من نوع '{payee_type}'.")
        if not po_header_data.get('currency_id'): raise ValidationError("يجب تحديد العملة.")
        
        valid_items = []
        for idx, item_data in enumerate(po_items_data):
            if not item_data.get('item_id'): raise ValidationError(f"البند رقم {idx+1}: يجب تحديد الصنف.")
            if not item_data.get('warehouse_id'): raise ValidationError(f"البند رقم {idx+1}: يجب تحديد المخزن.")
            
            qty_selected = float(item_data.get('quantity_in_selected_unit', 0))
            if qty_selected <= 0: raise ValidationError(f"البند رقم {idx+1}: يجب أن تكون الكمية أكبر من صفر.")
            
            price_selected = float(item_data.get('price_in_selected_unit', 0.0))
            
            line_calcs = self._calculate_item_line_totals(qty_selected, price_selected, float(item_data.get('discount_percentage', 0.0)), float(item_data.get('tax_rate', 0.0)))
            item_data.update(line_calcs)
            item_data['subtotal'] = line_calcs['subtotal_before_discount']
            
            factor = self.item_manager.get_conversion_factor(item_data['item_id'], item_data['unit_of_measure_id'])
            item_data['quantity_in_base_unit'] = qty_selected * factor
            
            valid_items.append(item_data)
        
        if not valid_items: raise ValidationError("يجب إضافة بند واحد على الأقل بكمية صالحة.")

        try:
            self.db_manager.begin_transaction()

            landed_costs_data = {'shipping_fees': float(po_header_data.get('shipping_fees', 0.0)),'customs_fees': float(po_header_data.get('customs_fees', 0.0)),'insurance_fees': float(po_header_data.get('insurance_fees', 0.0)),'other_taxes_fees': float(po_header_data.get('other_taxes_fees', 0.0))}
            items_with_landed_cost = self._distribute_landed_costs(valid_items, landed_costs_data)
            base_total_amount = sum(item['total_line_amount'] for item in items_with_landed_cost)
            total_landed_costs = sum(landed_costs_data.values())
            overall_total_amount = base_total_amount + total_landed_costs

            header_update_query = """
                UPDATE PurchaseOrders SET
                    order_date = :order_date, expected_delivery_date = :expected_delivery_date,
                    payee_type = :payee_type, payee_id = :payee_id, 
                    external_payee_name = :external_payee_name, vendor_id = :vendor_id,
                    currency_id = :currency_id, total_amount = :total_amount,
                    payment_term_id = :payment_term_id, shipping_address = :shipping_address,
                    notes = :notes, updated_at = CURRENT_TIMESTAMP, updated_by_user_id = :user_id,
                    shipping_fees = :shipping_fees, customs_fees = :customs_fees, 
                    insurance_fees = :insurance_fees, other_taxes_fees = :other_taxes_fees,
                    shipping_account_id = :shipping_account_id, customs_account_id = :customs_account_id, 
                    insurance_account_id = :insurance_account_id, other_taxes_account_id = :other_taxes_account_id
                WHERE id = :po_id
            """
            header_params = {**po_header_data, **landed_costs_data}
            header_params.update({
                'po_id': po_id,
                'total_amount': overall_total_amount,
                'user_id': user_id,
                'vendor_id': po_header_data.get('payee_id') if po_header_data.get('payee_type') == 'vendor' else None
            })
            self.db_manager.execute_query(header_update_query, header_params, is_transaction_part=True)

            self.db_manager.execute_query("DELETE FROM PurchaseOrderItems WHERE purchase_order_id = ?", (po_id,), is_transaction_part=True)
            
            item_insert_query = """
                INSERT INTO PurchaseOrderItems (
                    purchase_order_id, item_id, description, 
                    unit_of_measure_id, quantity_in_selected_unit, price_in_selected_unit, quantity_in_base_unit,
                    discount_percentage, discount_amount, tax_rate, tax_amount,
                    subtotal, total_line_amount, warehouse_id, landed_unit_cost
                ) VALUES (
                    :purchase_order_id, :item_id, :description, 
                    :unit_of_measure_id, :quantity_in_selected_unit, :price_in_selected_unit, :quantity_in_base_unit,
                    :discount_percentage, :discount_amount, :tax_rate, :tax_amount,
                    :subtotal, :total_line_amount, :warehouse_id, :landed_unit_cost
                )
            """
            for item_data in items_with_landed_cost:
                item_data['purchase_order_id'] = po_id
                if not self.db_manager.execute_query(item_insert_query, item_data, is_transaction_part=True):
                    raise DatabaseError(f"فشل في إضافة بند الصنف المحدث: {item_data.get('item_id')}")
            
            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("PO_UPDATED", po_id, "PurchaseOrders", user_id=user_id)
            return True, f"تم تحديث أمر الشراء رقم {current_po['header']['po_number']} بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise

        
    def get_purchase_order_details(self, po_id):
        if not po_id: return None
        
        header_query = """
            SELECT po.*, c.currency_code, c.currency_name as currency_full_name, pt.name as payment_term_name,
                   u_created.username as created_by_username, u_approved.username as approved_by_username,
                   u_updated.username as updated_by_username, u_cancelled.username as cancelled_by_username,
                   CASE WHEN po.payee_type = 'vendor' THEN v.full_name_company WHEN po.payee_type = 'customer' THEN cust.full_name_company
                        WHEN po.payee_type = 'account' THEN coa.account_name WHEN po.payee_type = 'external' THEN po.external_payee_name
                        ELSE 'غير محدد' END as payee_name, v.full_name_company as vendor_name
            FROM PurchaseOrders po
            LEFT JOIN Vendors v ON po.payee_id = v.id AND po.payee_type = 'vendor'
            LEFT JOIN Customers cust ON po.payee_id = cust.id AND po.payee_type = 'customer'
            LEFT JOIN ChartOfAccounts coa ON po.payee_id = coa.id AND po.payee_type = 'account'
            JOIN Currencies c ON po.currency_id = c.id
            LEFT JOIN PaymentTerms pt ON po.payment_term_id = pt.id
            LEFT JOIN Users u_created ON po.created_by_user_id = u_created.id
            LEFT JOIN Users u_approved ON po.approved_by_user_id = u_approved.id
            LEFT JOIN Users u_updated ON po.updated_by_user_id = u_updated.id
            LEFT JOIN Users u_cancelled ON po.cancelled_by_user_id = u_cancelled.id
            WHERE po.id = ?
        """
        header = self.db_manager.execute_query(header_query, (po_id,), fetch_one=True)
        if not header: return None

        # <<< تعديل: استعلام جلب البنود بالحقول الجديدة >>>
        items_query = """
            SELECT poi.*, i.item_code, i.name_ar as item_name,
                uom.name as unit_name, w.name as warehouse_name
            FROM PurchaseOrderItems poi
            JOIN Items i ON poi.item_id = i.id
            JOIN UnitOfMeasures uom ON poi.unit_of_measure_id = uom.id
            JOIN Warehouses w ON poi.warehouse_id = w.id
            WHERE poi.purchase_order_id = ?
        """
        items = self.db_manager.execute_query(items_query, (po_id,), fetch_all=True)
        
        return {
            'header': dict(header) if header else None,
            'items': [dict(item) for item in items] if items else []
        }

        
    def _get_arabic_text(self, text):
        """Helper to reshape and prepare Arabic text for ReportLab."""
        if not text:
            return ""
        reshaped_text = arabic_reshaper.reshape(str(text))
        return get_display(reshaped_text)


    def generate_po_pdf(self, purchase_order_id: int):
        """
        (معدلة) تجهز بيانات أمر الشراء للطباعة مع عرض اسم المستفيد الصحيح.
        """
        try:
            details = self.get_purchase_order_details(purchase_order_id)
            if not details or not details.get('header'):
                return None, f"لم يتم العثور على تفاصيل أمر الشراء بالمعرف: {purchase_order_id}."
            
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
            return None, f"فشل في جلب بيانات أمر الشراء: {e}"

        subtotal = sum(float(i.get('quantity', 0)) * float(i.get('unit_price', 0)) for i in items)
        discount = sum(float(i.get('discount_amount', 0)) for i in items)

        context = {
            "doc": {
                "title": "أمر شراء",
                "number": header.get('po_number'),
                "date": header.get('order_date'),
                "due_date": header.get('expected_delivery_date'),
                "total_amount": header.get('total_amount', 0.0),
                "subtotal_amount": subtotal,
                "discount_amount": discount,
                "tax_amount": 0.0
            },
            "items": items,
            "customer": { # هذا الحقل يستخدم الآن لعرض المستفيد بشكل عام
                'name': header.get('payee_name', ''), # <<-- التعديل هنا، استخدام الحقل الموحد
                'address': header.get('shipping_address', ''),
                'phone': ''
            },
            "print_settings": print_settings
        }
        
        safe_filename = f"Purchase_Order_{str(header.get('po_number')).replace('/', '_')}.pdf"
        return self._generate_document_pdf("document_template.html", context, safe_filename)


    def generate_goods_receipt_pdf(self, grn_id: int):
        try:
            details = self.get_goods_receipt_details(grn_id)
            if not details or not details.get('header'):
                return None, f"لم يتم العثور على إذن الاستلام بالمعرف: {grn_id}."

            header = details['header']
            items = details.get('items', [])
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}

            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
            else:
                print_settings['company_logo_path_url'] = None

        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في جلب بيانات إذن الاستلام: {e}"
        
        # --- بداية التعديل: تجهيز بيانات البنود لتتوافق مع القالب ---
        # القالب يتوقع أسماء حقول معينة، لذا نقوم بمواءمتها هنا
        items_for_template = []
        if items:
            for item_dict in items:
                # item_dict هو قاموس بالفعل، لا داعي لتحويله
                # إضافة الحقول التي يتوقعها القالب بأسماء عامة
                item_dict['quantity'] = item_dict.get('quantity_received_in_selected_unit', 0.0)
                item_dict['description'] = item_dict.get('item_name', item_dict.get('description', ''))
                item_dict['unit_price'] = item_dict.get('unit_cost', 0.0) # في الاستلام، التكلفة هي السعر
                item_dict['total_line_amount'] = float(item_dict.get('quantity', 0.0)) * float(item_dict.get('unit_price', 0.0))
                
                # التأكد من وجود الحقول التي يستخدمها القالب مباشرة
                item_dict['quantity_in_selected_unit'] = item_dict.get('quantity_received_in_selected_unit', 0.0)
                item_dict['price_in_selected_unit'] = item_dict.get('unit_cost', 0.0)
                item_dict['landed_unit_cost'] = item_dict.get('unit_cost', 0.0) # لا توجد تكاليف إضافية في الاستلام
                item_dict['total_line_amount'] = float(item_dict.get('quantity_in_selected_unit', 0.0)) * float(item_dict.get('price_in_selected_unit', 0.0))
                items_for_template.append(item_dict)
        # --- نهاية التعديل ---

        context = {
            "doc": {
                "title": "إذن استلام بضاعة",
                "number": header.get('grn_number'),
                "date": header.get('receipt_date'),
                "sales_order_number": header.get('po_number'),
                "warehouse_name": header.get('warehouse_name'),
                # الإجماليات لا معنى لها في إذن الاستلام، لذا نرسل صفر
                "total_amount": 0.0, "subtotal_amount": 0.0, "discount_amount": 0.0, "tax_amount": 0.0,
            },
            "items": items_for_template, # <-- نستخدم القائمة المجهزة
            "customer": {'name': header.get('payee_name', ''), 'address': '', 'phone': ''},
            "print_settings": print_settings
        }
        
        safe_filename = f"Goods_Receipt_{str(header.get('grn_number')).replace('/', '_')}.pdf"
        return self._generate_document_pdf("document_template.html", context, safe_filename)

    def generate_grn_report_pdf(self, filters: dict):
        """(جديدة) تجهز بيانات تقرير استلام البضاعة وتستدعي الدالة المساعدة لطباعته."""
        try:
            report_data = self.get_goods_receipts_for_report(filters=filters)
            if not report_data:
                return None, "لا توجد بيانات تطابق الفلاتر المحددة."
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}
            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
        except Exception as e:
            traceback.print_exc(); return None, f"فشل في جلب بيانات التقرير: {e}"

        table_headers = ["رقم الاستلام", "التاريخ", "المورد", "المخزن", "أمر الشراء", "الإجمالي", "الحالة"]
        data_rows = []; total_amount_summary = 0.0
        for row in report_data:
            total_amount = float(row['total_amount'])
            data_rows.append([
                row['grn_number'], row['receipt_date'], row['payee_name'],
                row['warehouse_name'], row['po_number'], f"{total_amount:,.2f}", row['status']
            ])
            total_amount_summary += total_amount

        context = {
            "report_title": "تقرير استلام البضاعة", "table_headers": table_headers, "data_rows": data_rows,
            "filters": {k: v for k, v in filters.items() if v},
            "print_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "print_settings": print_settings,
            "summary_data": {"إجمالي قيمة المستلمات": f"{total_amount_summary:,.2f}", "عدد المستندات": len(data_rows)}
        }
        
        safe_filename = f"Goods_Receipts_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        return self._generate_document_pdf("report_template.html", context, safe_filename)


    def generate_purchase_report_pdf(self, filters: dict):
        """
        (جديدة) تجهز بيانات تقرير المشتريات وتستدعي الدالة المساعدة لطباعته.
        """
        try:
            # 1. جلب البيانات باستخدام الدالة الموجودة بالفعل
            report_data = self.get_purchase_report_data(filters)
            if not report_data:
                return None, "لا توجد بيانات لعرضها في التقرير بهذه الفلاتر."

            # 2. جلب إعدادات الطباعة العامة
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}

        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في جلب بيانات التقرير: {e}"

        # 3. تجهيز البيانات بشكل آمن للقالب
        table_headers = ["رقم الفاتورة", "المستفيد", "التاريخ", "الحالة", "الإجمالي"]
        data_rows = []
        total_amount_summary = 0.0

        for row in report_data:
            # إنشاء صف للجدول
            data_rows.append([
                row['bill_number'],
                row['payee_name'],
                row['bill_date'],
                row['status'],
                f"{float(row['total_amount']):,.2f}"
            ])
            total_amount_summary += float(row['total_amount'])

        # 4. تجهيز قاموس البيانات (Context) للقالب
        from datetime import datetime
        context = {
            "report_title": "تقرير فواتير المشتريات",
            "table_headers": table_headers,
            "data_rows": data_rows,
            "filters": {k: v for k, v in filters.items() if v}, # عرض الفلاتر المستخدمة فقط
            "print_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "company": {k.replace('company_', ''): v for k, v in print_settings.items() if k.startswith('company_')},
            "summary_data": {
                "إجمالي الفواتير": f"{total_amount_summary:,.2f}",
                "عدد السجلات": len(data_rows)
            }
        }
        
        logo_path = context['company'].get('logo_path', '')
        if logo_path and os.path.exists(logo_path):
            context['company']['logo_path'] = f"file:///{os.path.abspath(logo_path)}"
        else:
            context['company']['logo_path'] = None

        safe_filename = f"Purchase_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        return self._generate_document_pdf("report_template.html", context, safe_filename)


 
    def generate_vendor_bill_report_pdf(self, filters: dict):
        """(جديدة) تجهز بيانات تقرير فواتير الموردين وتستدعي الدالة المساعدة لطباعته."""
        try:
            report_data = self.get_all_vendor_bills_summary(filters=filters)
            if not report_data:
                return None, "لا توجد بيانات تطابق الفلاتر المحددة."
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}
            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
        except Exception as e:
            traceback.print_exc(); return None, f"فشل في جلب بيانات التقرير: {e}"

        table_headers = ["رقم الفاتورة", "فاتورة المورد", "التاريخ", "المورد", "الإجمالي", "الحالة"]
        data_rows = []; total_amount_summary = 0.0
        for row in report_data:
            total_amount = float(row['total_amount'])
            data_rows.append([
                row['bill_number'], row['vendor_bill_number'], row['bill_date'],
                row['payee_name'], f"{total_amount:,.2f} {row['currency_code']}", row['status']
            ])
            total_amount_summary += total_amount

        context = {
            "report_title": "تقرير فواتير الموردين", "table_headers": table_headers, "data_rows": data_rows,
            "filters": {k: v for k, v in filters.items() if v},
            "print_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "print_settings": print_settings,
            "summary_data": {"إجمالي قيمة الفواتير": f"{total_amount_summary:,.2f}", "عدد الفواتير": len(data_rows)}
        }
        
        safe_filename = f"Vendor_Bills_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        return self._generate_document_pdf("report_template.html", context, safe_filename)

     


    def generate_po_report_pdf(self, filters: dict):
        """(جديدة) تجهز بيانات تقرير أوامر الشراء وتستدعي الدالة المساعدة لطباعته."""
        try:
            report_data = self.get_all_purchase_orders_summary(filters=filters)
            if not report_data:
                return None, "لا توجد بيانات تطابق الفلاتر المحددة."
            
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}
            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
        except Exception as e:
            traceback.print_exc()
            return None, f"فشل في جلب بيانات التقرير: {e}"

        table_headers = ["رقم الأمر", "التاريخ", "المورد", "المخزن", "الإجمالي", "الحالة"]
        data_rows = []
        total_amount_summary = 0.0

        for row in report_data:
            total_amount = float(row.get('total_amount', 0.0))
            data_rows.append([
                row.get('po_number', ''), row.get('order_date', ''), row.get('vendor_name', ''),
                row.get('warehouse_name', ''), f"{total_amount:,.2f} {row.get('currency_code', '')}",
                row.get('status', '')
            ])
            total_amount_summary += total_amount

        context = {
            "report_title": "تقرير أوامر الشراء", "table_headers": table_headers, "data_rows": data_rows,
            "filters": {k: v for k, v in filters.items() if v},
            "print_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "print_settings": print_settings,
            "summary_data": {"إجمالي قيمة الأوامر": f"{total_amount_summary:,.2f}", "عدد الأوامر": len(data_rows)}
        }
        
        safe_filename = f"Purchase_Orders_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        return self._generate_document_pdf("report_template.html", context, safe_filename)


    def generate_purchase_return_report_pdf(self, filters: dict):
        """(جديدة) تجهز بيانات تقرير مرتجعات المشتريات وتستدعي الدالة المساعدة لطباعته."""
        try:
            report_data = self.get_purchase_returns_for_report(filters)
            if not report_data:
                return None, "لا توجد بيانات تطابق الفلاتر المحددة."
            settings_rows = self.db_manager.execute_query("SELECT setting_key, setting_value FROM PrintSettings", fetch_all=True)
            print_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}
            logo_path = print_settings.get('company_logo_path', '')
            if logo_path and os.path.exists(logo_path):
                print_settings['company_logo_path_url'] = f"file:///{os.path.abspath(logo_path).replace('\\', '/')}"
        except Exception as e:
            traceback.print_exc(); return None, f"فشل في جلب بيانات التقرير: {e}"

        table_headers = ["رقم المرتجع", "تاريخ المرتجع", "المستفيد", "المخزن", "المبلغ", "الحالة"]
        data_rows = []; total_amount_summary = 0.0
        for row in report_data:
            total_amount = float(row['total_amount'])
            data_rows.append([
                row['return_number'], row['return_date'], row['payee_name'],
                row['warehouse_name'], f"{total_amount:,.2f} {row['currency_code']}", row['status']
            ])
            total_amount_summary += total_amount

        context = {
            "report_title": "تقرير مرتجعات المشتريات", "table_headers": table_headers, "data_rows": data_rows,
            "filters": {k: v for k, v in filters.items() if v},
            "print_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "print_settings": print_settings,
            "summary_data": {"إجمالي قيمة المرتجعات": f"{total_amount_summary:,.2f}", "عدد المرتجعات": len(data_rows)}
        }
        
        safe_filename = f"Purchase_Returns_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        return self._generate_document_pdf("report_template.html", context, safe_filename)


    def generate_purchase_return_pdf(self, return_id: int):
        try:
            details = self.get_purchase_return_details(return_id)
            if not details or not details.get('header'):
                return None, f"لم يتم العثور على تفاصيل مردود المشتريات بالمعرف: {return_id}."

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
            return None, f"فشل في جلب بيانات مردود المشتريات: {e}"

        # --- بداية التعديل: تجهيز بيانات البنود لتتوافق مع القالب ---
        items_for_template = []
        if items:
            for item_dict in items:
                # التأكد من وجود الحقول التي يستخدمها القالب مباشرة
                item_dict['quantity_in_selected_unit'] = item_dict.get('quantity_returned_in_selected_unit', 0.0) #  الحقل الصحيح من قاعدة البيانات
                item_dict['price_in_selected_unit'] = item_dict.get('price_in_selected_unit', 0.0)
                item_dict['landed_unit_cost'] = item_dict.get('price_in_selected_unit', 0.0) # لا توجد تكاليف إضافية في المرتجع
                item_dict['total_line_amount'] = float(item_dict.get('quantity_in_selected_unit', 0.0)) * float(item_dict.get('price_in_selected_unit', 0.0))
                items_for_template.append(item_dict)
        # --- نهاية التعديل ---

        context = {
            "doc": {
                "title": "إشعار خصم (مردود مشتريات)",
                "number": header.get('return_number'),
                "date": header.get('return_date'),
                "total_amount": header.get('total_amount', 0.0),
                "subtotal_amount": header.get('subtotal_amount', 0.0),
                "discount_amount": header.get('discount_amount', 0.0),
                "tax_amount": header.get('tax_amount', 0.0)
            },
            "items": items_for_template, # <-- نستخدم القائمة المجهزة
            "customer": { 'name': header.get('payee_name', ''), 'address': '', 'phone': '' },
            "print_settings": print_settings
        }
        
        safe_filename = f"Purchase_Return_{str(header.get('return_number')).replace('/', '_')}.pdf"
        return self._generate_document_pdf("document_template.html", context, safe_filename)

    def print_purchase_order(self, po_id, user_id):
        if not SessionManager.has_permission('purchases.po.view'): 
            raise PermissionError("ليس لديك صلاحية طباعة أمر الشراء.")
        
        po_details = self.get_purchase_order_details(po_id)
        if not po_details:
            return False, "أمر الشراء غير موجود."
        try:
            # TODO: Implement actual PDF generation here
            # For now, simulate success
            print(f"PDF Generation Placeholder: PO {po_id} would be generated.")
            return True, f"تم تجهيز أمر الشراء {po_details['header']['po_number']} للطباعة (محاكاة)."
        except Exception as e:
            print(f"Error generating PO PDF for {po_id}: {e}")
            return False, f"فشل في إنشاء PDF لأمر الشراء: {e}"

    # استبدل الدالة الحالية بهذه النسخة المحسنة في purchase_manager.py

    def update_purchase_order_linked_status(self, po_id, user_id, is_transaction_part: bool = False):
        """
        (نسخة محدثة)
        تقوم بتحديث حالة رأس أمر الشراء بناءً على إجمالي الكميات المستلمة والمفوترة.
        يتم استدعاؤها بعد اعتماد استلام أو فاتورة.
        """
        if not po_id:
            return

        # جلب بيانات رأس أمر الشراء الحالية
        po_header = self.db_manager.execute_query(
            "SELECT status FROM PurchaseOrders WHERE id = ?",
            (po_id,), fetch_one=True, is_transaction_part=is_transaction_part
        )
        if not po_header or po_header['status'] in ['Draft', 'Cancelled', 'Closed']:
            return # لا تقم بتحديث المسودات أو الملغاة أو المغلقة بالفعل

        # جلب كل بنود أمر الشراء مع الكميات المطلوبة، المستلمة، والمفوترة
        po_items = self.db_manager.execute_query(
            "SELECT quantity_in_base_unit, received_quantity, billed_quantity FROM PurchaseOrderItems WHERE purchase_order_id = ?",
            (po_id,), fetch_all=True, is_transaction_part=is_transaction_part
        )
        if not po_items:
            return
            
        # حساب الإجماليات
        total_ordered = sum(item['quantity_in_base_unit'] for item in po_items)
        total_received = sum(item['received_quantity'] for item in po_items)
        total_billed = sum(item['billed_quantity'] for item in po_items)

        # تحديد الحالة الجديدة بناءً على المقارنات
        new_status = po_header['status']
        
        # التحقق من حالة الاستلام
        is_fully_received = total_received >= total_ordered
        is_partially_received = 0 < total_received < total_ordered
        
        # التحقق من حالة الفوترة
        is_fully_billed = total_billed >= total_ordered

        # تحديد الحالة النهائية
        if is_fully_received and is_fully_billed:
            new_status = 'Closed'
        elif is_fully_received:
            new_status = 'Fully Received'
        elif is_partially_received:
            new_status = 'Partially Received'
        else: # لم يتم استلام أي شيء بعد
            new_status = 'Approved'
        
        # تحديث قاعدة البيانات فقط إذا تغيرت الحالة
        if new_status != po_header['status']:
            self.db_manager.execute_query(
                "UPDATE PurchaseOrders SET status = ?, updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ? WHERE id = ?",
                (new_status, user_id, po_id), is_transaction_part=is_transaction_part
            )
            log_notes = "تحديث تلقائي للحالة بناءً على الاستلام/الفوترة"
            self._log_po_status_change(po_id, po_header['status'], new_status, user_id, log_notes, is_transaction_part=is_transaction_part)
            print(f"PO {po_id} status updated from {po_header['status']} to {new_status}")

    # --- Vendor Bill Methods (includes Direct Purchase logic via bill_type) ---
    # ... (approve_vendor_bill, add_vendor_bill, update_vendor_bill as in pre-stage, but with refinements)


    def _log_po_status_change(self, po_id, old_status, new_status, user_id, notes="", is_transaction_part=False):
        log_query = """
            INSERT INTO PurchaseOrderStatusLog 
            (purchase_order_id, old_status, new_status, changed_by_user_id, notes, changed_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """
        self.db_manager.execute_query(log_query, (po_id, old_status, new_status, user_id, notes), is_transaction_part=is_transaction_part)

    def approve_purchase_order(self, po_id, user_id):
        if not SessionManager.has_permission('purchases.po.approve'):
            raise PermissionError("ليس لديك صلاحية اعتماد أمر الشراء.")
        
        po_details = self.get_purchase_order_details(po_id)
        if not po_details: raise ValidationError("أمر الشراء غير موجود.")
        current_status = po_details['header']['status']
        if current_status != 'Draft': 
            raise WorkflowError(f"لا يمكن الموافقة على أمر شراء في حالة '{current_status}'.")
        
        query = "UPDATE PurchaseOrders SET status = 'Approved', approved_by_user_id = ?, approved_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ? WHERE id = ?"
        try:
            self.db_manager.begin_transaction()
            self.db_manager.execute_query(query, (user_id, user_id, po_id), is_transaction_part=True)
            self._log_po_status_change(po_id, current_status, 'Approved', user_id, "اعتماد أمر الشراء", is_transaction_part=True)
            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("PO_APPROVED", po_id, "PurchaseOrders", user_id=user_id)
            return True, "تمت الموافقة على أمر الشراء بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error approving PO {po_id}: {e}")
            raise DatabaseError("فشل في الموافقة على أمر الشراء.")
            # return False, "فشل في الموافقة على أمر الشراء."

    def cancel_purchase_order(self, po_id, user_id):
        if not SessionManager.has_permission('purchases.po.cancel'):
            raise PermissionError("ليس لديك صلاحية إلغاء أمر الشراء.")

        po_details = self.get_purchase_order_details(po_id)
        if not po_details: raise ValidationError("أمر الشراء غير موجود.")
        
        # <<-- بداية التعديل على الشروط
        current_status = po_details['header']['status']
        allowed_statuses_for_cancel = ['Draft', 'Approved']
        
        if current_status not in allowed_statuses_for_cancel:
            raise WorkflowError(f"لا يمكن إلغاء أمر شراء في حالة '{current_status}'.")

        if current_status == 'Approved':
            # التحقق مما إذا كان قد تم استلام أي كمية منه
            is_received = self.db_manager.execute_query(
                "SELECT 1 FROM PurchaseOrderItems WHERE purchase_order_id = ? AND received_quantity > 0",
                (po_id,), fetch_one=True
            )
            if is_received:
                raise WorkflowError("لا يمكن إلغاء أمر الشراء المعتمد لأنه تم استلام بضاعة بناءً عليه.")
        # <<-- نهاية التعديل على الشروط
            
        query = "UPDATE PurchaseOrders SET status = 'Cancelled', cancelled_by_user_id = ?, cancelled_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ? WHERE id = ?"
        try:
            self.db_manager.begin_transaction()
            self.db_manager.execute_query(query, (user_id, user_id, po_id), is_transaction_part=True)
            self._log_po_status_change(po_id, current_status, 'Cancelled', user_id, "إلغاء أمر الشراء", is_transaction_part=True)
            self.db_manager.commit_transaction()
            return True, "تم إلغاء أمر الشراء بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            raise DatabaseError("فشل في إلغاء أمر الشراء.")
    
    def get_all_purchase_orders_summary(self, filters=None):
        """
        (النسخة المعدلة)
        تجلب ملخص أوامر الشراء مع استخدام حقل "payee_name" الموحد لعرض اسم المستفيد.
        """
        query_parts = ["""
            SELECT
                po.id, po.po_number,
                -- استخدام CASE لجلب اسم المستفيد من المصدر الصحيح
                CASE
                    WHEN po.payee_type = 'vendor' THEN v.full_name_company
                    WHEN po.payee_type = 'customer' THEN cust.full_name_company
                    WHEN po.payee_type = 'account' THEN coa.account_name || ' (' || coa.account_code || ')'
                    WHEN po.payee_type = 'external' THEN po.external_payee_name
                    ELSE 'غير محدد'
                END as payee_name, -- <<-- هذا هو الحقل الموحد للمستفيد
                po.order_date, po.total_amount, c.currency_code, po.status,
                CASE
                    WHEN (SELECT COUNT(DISTINCT poi.warehouse_id) FROM PurchaseOrderItems poi WHERE poi.purchase_order_id = po.id) > 1
                    THEN 'مخازن متعددة'
                    ELSE (SELECT w.name FROM Warehouses w JOIN PurchaseOrderItems poi ON w.id = poi.warehouse_id WHERE poi.purchase_order_id = po.id LIMIT 1)
                END as warehouse_name
            FROM PurchaseOrders po
            LEFT JOIN Vendors v ON po.payee_id = v.id AND po.payee_type = 'vendor'
            LEFT JOIN Customers cust ON po.payee_id = cust.id AND po.payee_type = 'customer'
            LEFT JOIN ChartOfAccounts coa ON po.payee_id = coa.id AND po.payee_type = 'account'
            LEFT JOIN Currencies c ON po.currency_id = c.id
            WHERE 1=1
        """]
        params = {}
        
        if filters:
            payee_name_filter = filters.get('payee_name_like') # <-- تم تغيير اسم الفلتر
            if payee_name_filter:
                query_parts.append("""
                    AND (v.full_name_company LIKE :payee_name 
                        OR cust.full_name_company LIKE :payee_name 
                        OR coa.account_name LIKE :payee_name
                        OR po.external_payee_name LIKE :payee_name)
                """)
                params['payee_name'] = f"%{payee_name_filter}%"
            
            status = filters.get('status')
            if status and status.lower() not in ['all', 'الكل']:
                query_parts.append("AND po.status = :status")
                params['status'] = status
        
        query_parts.append("ORDER BY po.order_date DESC, po.id DESC")
        final_query = " ".join(query_parts)
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        
        return [dict(row) for row in results] if results else []

    def get_all_purchase_orders_summary1(self, filter_data=None): # Used by report, keep for now
        # This should be merged with get_all_purchase_orders_summary
        return self.get_all_purchase_orders_summary(filters=filter_data)

  

    # --- Goods Receipt Note (GRN) Methods ---
    # In class PurchaseManager

    def generate_grn_number(self):
        """
        (معدلة) تولد رقم مستند استلام تسلسلي بسيط (مثال: GRN-1, GRN-2).
        """
        # الاعتماد على أعلى 'id' في الجدول هو الطريقة الأكثر ضمانًا للحصول على تسلسل صحيح.
        query = "SELECT MAX(id) FROM GoodsReceiptNotes"
        last_id_row = self.db_manager.execute_query(query, fetch_one=True)
        
        last_id = 0
        if last_id_row and last_id_row[0] is not None:
            last_id = last_id_row[0]
            
        next_seq = last_id + 1
        return f"GRN-{next_seq}"

    def add_goods_receipt(self, grn_header_data, grn_items_data, user_id):
        """
        (Versión actualizada para UoM)
        Crea un nuevo documento de recepción de mercancías, calculando y almacenando
        las cantidades en la unidad base y la unidad seleccionada.
        """
        if not SessionManager.has_permission('purchases.grn.create'):
            raise PermissionError("ليس لديك صلاحية إنشاء مستند استلام بضاعة.")
        if not grn_header_data.get('warehouse_id'): 
            raise ValidationError("يجب تحديد المخزن.")
        
        payee_type = grn_header_data.get('payee_type')
        if not payee_type:
            raise ValidationError("يجب تحديد نوع المستفيد.")
        if payee_type in ['vendor', 'customer', 'account'] and not grn_header_data.get('payee_id'):
            raise ValidationError(f"يجب تحديد المستفيد من نوع '{payee_type}'.")

        try:
            self.db_manager.begin_transaction()
            
            # Procesar datos de encabezado
            header_params = {
                'grn_number': grn_header_data.get('grn_number') or self.generate_grn_number(),
                'purchase_order_id': grn_header_data.get('purchase_order_id'),
                'receipt_date': grn_header_data['receipt_date'],
                'warehouse_id': grn_header_data['warehouse_id'],
                'payee_type': grn_header_data['payee_type'],
                'payee_id': grn_header_data.get('payee_id'),
                'external_payee_name': grn_header_data.get('external_payee_name'),
                'vendor_id': grn_header_data.get('payee_id') if grn_header_data.get('payee_type') == 'vendor' else None,
                'status': 'Draft',
                'notes': grn_header_data.get('notes'),
                'created_by_user_id': user_id
            }
            
            # Insertar encabezado
            header_query = """
                INSERT INTO GoodsReceiptNotes (
                    grn_number, purchase_order_id, receipt_date, warehouse_id, 
                    payee_type, payee_id, external_payee_name, vendor_id,
                    status, notes, created_by_user_id, created_at, updated_at 
                ) VALUES (
                    :grn_number, :purchase_order_id, :receipt_date, :warehouse_id,
                    :payee_type, :payee_id, :external_payee_name, :vendor_id,
                    :status, :notes, :created_by_user_id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
            """
            grn_id = self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)
            if not grn_id: raise DatabaseError("فشل في إضافة رأس مستند الاستلام.")

            # Procesar e insertar ítems
            item_query = """
                INSERT INTO GoodsReceiptNoteItems (
                    goods_receipt_note_id, purchase_order_item_id, item_id, description,
                    unit_of_measure_id, quantity_received_in_selected_unit, quantity_received_in_base_unit,
                    unit_cost, notes
                ) VALUES (
                    :goods_receipt_note_id, :purchase_order_item_id, :item_id, :description,
                    :unit_of_measure_id, :quantity_received_in_selected_unit, :quantity_received_in_base_unit,
                    :unit_cost, :notes
                )
            """
            for item_data in grn_items_data:
                qty_selected = float(item_data.get('quantity_received', 0))
                if qty_selected <= 0: continue # Omitir ítems con cantidad cero

                uom_id = item_data.get('unit_of_measure_id')
                if not uom_id: raise ValidationError(f"وحدة القياس مفقودة للبند {item_data.get('item_id')}")

                # Calcular cantidad en unidad base
                conversion_factor = self.item_manager.get_conversion_factor(item_data['item_id'], uom_id)
                qty_base = qty_selected * conversion_factor

                item_params_final = {
                    'goods_receipt_note_id': grn_id,
                    'purchase_order_item_id': item_data.get('purchase_order_item_id'), 
                    'item_id': item_data['item_id'], 
                    'description': item_data.get('description', ''),
                    'unit_of_measure_id': uom_id,
                    'quantity_received_in_selected_unit': qty_selected,
                    'quantity_received_in_base_unit': qty_base,
                    'unit_cost': item_data.get('unit_cost', 0.0), 
                    'notes': item_data.get('notes', '')
                }
                if not self.db_manager.execute_query(item_query, item_params_final, is_transaction_part=True):
                    raise DatabaseError(f"فشل في إضافة بند الاستلام: {item_data.get('item_id')}")

            self._log_grn_status_change(grn_id, None, 'Draft', user_id, "إنشاء مستند استلام", is_transaction_part=True)
            self.db_manager.commit_transaction()
            
            details = {'number': header_params['grn_number'], 'payee_id': header_params.get('payee_id')}
            self.activity_logger.log_activity("GRN_CREATED", grn_id, "GoodsReceiptNotes", details, user_id)

            return grn_id, f"تم إنشاء مستند استلام البضاعة رقم {header_params['grn_number']} بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise DatabaseError(f"فشل في إنشاء مستند استلام البضاعة: {e}")


    def get_goods_receipt_details(self, grn_id):
        """
        (Versión actualizada para UoM)
        Obtiene los detalles de un GRN, incluyendo los nuevos campos de cantidad y unidad.
        """
        if not grn_id: return None
        
        header_query = """
            SELECT 
                grn.*, w.name as warehouse_name, po.po_number,
                u_created.username as created_by_username, u_approved.username as approved_by_username,
                CASE
                    WHEN grn.payee_type = 'vendor' THEN v.full_name_company
                    WHEN grn.payee_type = 'customer' THEN cust.full_name_company
                    WHEN grn.payee_type = 'account' THEN coa.account_name
                    WHEN grn.payee_type = 'external' THEN grn.external_payee_name
                    ELSE 'غير محدد'
                END as payee_name,
                v.full_name_company as vendor_name
            FROM GoodsReceiptNotes grn
            LEFT JOIN Vendors v ON grn.payee_id = v.id AND grn.payee_type = 'vendor'
            LEFT JOIN Customers cust ON grn.payee_id = cust.id AND grn.payee_type = 'customer'
            LEFT JOIN ChartOfAccounts coa ON grn.payee_id = coa.id AND grn.payee_type = 'account'
            JOIN Warehouses w ON grn.warehouse_id = w.id
            LEFT JOIN PurchaseOrders po ON grn.purchase_order_id = po.id
            LEFT JOIN Users u_created ON grn.created_by_user_id = u_created.id
            LEFT JOIN Users u_approved ON grn.approved_by_user_id = u_approved.id
            WHERE grn.id = ?
        """
        header = self.db_manager.execute_query(header_query, (grn_id,), fetch_one=True)
        if not header: return None

        # الاستعلام المحدث لجلب البنود
        items_query = """
            SELECT 
                gri.*, 
                i.item_code, 
                i.name_ar as item_name, 
                gri.unit_of_measure_id, 
                uom.name as unit_name,
                -- نستخدم COALESCE لضمان وجود قيمة رقمية دائمًا حتى لو لم يكن هناك أمر شراء مرتبط
                COALESCE(poi.quantity_in_base_unit, 0.0) as quantity_ordered_base,
                COALESCE(poi.received_quantity, 0.0) as quantity_received_previously_base,
                gri.returned_quantity as returned_quantity_base
            FROM GoodsReceiptNoteItems gri
            JOIN Items i ON gri.item_id = i.id
            JOIN UnitOfMeasures uom ON gri.unit_of_measure_id = uom.id
            LEFT JOIN PurchaseOrderItems poi ON gri.purchase_order_item_id = poi.id
            WHERE gri.goods_receipt_note_id = ?
        """
        items = self.db_manager.execute_query(items_query, (grn_id,), fetch_all=True)
        
        return {
            'header': dict(header) if header else None,
            'items': [dict(item) for item in items] if items else []
        }
    
    def _log_grn_status_change(self, grn_id, old_status, new_status, user_id, notes="", is_transaction_part=False):
        log_query = """
            INSERT INTO GoodsReceiptStatusLog 
            (goods_receipt_id, old_status, new_status, changed_by_user_id, notes, changed_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """
        self.db_manager.execute_query(log_query, (grn_id, old_status, new_status, user_id, notes), is_transaction_part=is_transaction_part)


    def get_warehouses_for_po_receipt(self, po_id: int):
        """
        (دالة جديدة)
        تجلب قائمة بالمخازن الفريدة التي لا تزال تحتوي على كميات غير مستلمة في أمر شراء معين.
        """
        query = """
            SELECT DISTINCT w.id, w.name
            FROM Warehouses w
            JOIN PurchaseOrderItems poi ON w.id = poi.warehouse_id
            WHERE poi.purchase_order_id = ? AND (poi.quantity_in_base_unit - poi.received_quantity > 0.001)
            ORDER BY w.name;
        """
        results = self.db_manager.execute_query(query, (po_id,), fetch_all=True)
        return [dict(row) for row in results] if results else []

    def approve_goods_receipt(self, grn_id, user_id):
        """
        (Versión actualizada para UoM)
        Aprueba un GRN, asegurando que la transacción de inventario utilice
        la cantidad en la unidad base (quantity_received_in_base_unit).
        """
        if not SessionManager.has_permission('purchases.grn.approve'):
            raise PermissionError("ليس لديك صلاحية اعتماد مستند استلام البضاعة.")
        
        grn_details = self.get_goods_receipt_details(grn_id)
        if not grn_details: 
            raise ValidationError("مستند استلام البضاعة غير موجود.")
        
        header = grn_details['header']
        items = grn_details['items']
        if header['status'] != 'Draft': 
            raise WorkflowError(f"لا يمكن الموافقة على مستند استلام بضاعة في حالة '{header['status']}'.")
        
        try:
            self.db_manager.begin_transaction()
            
            # 1. Actualizar estado del GRN
            query_update_grn = "UPDATE GoodsReceiptNotes SET status = 'Completed', approved_by_user_id = ?, approved_at = CURRENT_TIMESTAMP WHERE id = ?"
            self.db_manager.execute_query(query_update_grn, (user_id, grn_id), is_transaction_part=True)
            self._log_grn_status_change(grn_id, header['status'], 'Completed', user_id, "اعتماد مستند الاستلام", is_transaction_part=True)
            
            # 2. Registrar movimiento de inventario para cada ítem
            for item_data in items:
                base_quantity = float(item_data['quantity_received_in_base_unit'])
                total_value = float(item_data['quantity_received_in_selected_unit']) * float(item_data.get('unit_cost', 0.0))
                base_unit_cost = (total_value / base_quantity) if base_quantity != 0 else 0

                inv_tx_id = self.inventory_manager.record_inventory_transaction(
                    item_id=item_data['item_id'],
                    warehouse_id=header['warehouse_id'],
                    transaction_type='Receipt',
                    quantity_change=base_quantity, # <-- USO DE LA CANTIDAD EN UNIDAD BASE
                    unit_cost=base_unit_cost,      # <-- USO DE LA TASA DE LA UNIDAD BASE
                    reference_document_type='GRN',
                    reference_document_id=grn_id,
                    transaction_date=header['receipt_date'],
                    notes=f"استلام من GRN: {header['grn_number']}",
                    is_transaction_part=True
                )
                if not inv_tx_id: raise DatabaseError(f"فشل في تسجيل حركة المخزون للصنف: {item_data.get('item_code')}")
                
                # Vincular la transacción de inventario con el ítem del GRN
                self.db_manager.execute_query(
                    "UPDATE GoodsReceiptNoteItems SET inventory_transaction_id = ? WHERE id = ?", 
                    (inv_tx_id, item_data['id']), is_transaction_part=True
                )
            
            # 3. Crear asiento contable
            journal_id = self.accounting_manager.post_grn_entry(grn_id, user_id, is_transaction_part=True)
            if not journal_id:
                raise DatabaseError("فشل في إنشاء القيد المحاسبي لمستند الاستلام.")

            # 4. Vincular asiento con el GRN
            self.db_manager.execute_query(
                "UPDATE GoodsReceiptNotes SET journal_id = ? WHERE id = ?",
                (journal_id, grn_id), is_transaction_part=True
            )

            # 5. Actualizar estado de la orden de compra vinculada
            po_id = header.get('purchase_order_id')
            if po_id:
                self.update_purchase_order_status_after_grn_approval(po_id, user_id, is_transaction_part=True)

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("GRN_APPROVED", grn_id, "GoodsReceiptNotes", {'journal_id': journal_id}, user_id)
            
            return True, "تم اعتماد مستند الاستلام وتحديث المخزون وإنشاء القيد المحاسبي بنجاح."
        
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise DatabaseError(f"فشل في اعتماد مستند استلام البضاعة: {e}")

    def cancel_goods_receipt(self, grn_id, user_id):
        """
        (Versión actualizada para UoM)
        Cancela un GRN, revirtiendo la transacción de inventario usando
        la cantidad en la unidad base (quantity_received_in_base_unit).
        """
        if not SessionManager.has_permission('purchases.grn.cancel'):
            raise PermissionError("ليس لديك صلاحية إلغاء مستند استلام البضاعة.")

        self.db_manager.begin_transaction()
        try:
            grn_details = self.get_goods_receipt_details(grn_id)
            if not grn_details: raise ValidationError("مستند استلام البضاعة غير موجود.")
            
            header = grn_details['header']
            items = grn_details['items']
            current_status = header['status']

            if current_status not in ['Draft', 'Completed']:
                raise WorkflowError(f"لا يمكن إلغاء مستند استلام في حالة '{current_status}'.")
            
            # ... (la verificación de facturación permanece igual) ...

            if current_status == 'Completed':
                # 1. Revertir asiento contable
                if header.get('journal_id'):
                    self.accounting_manager.reverse_journal_entry(header['journal_id'], user_id, is_transaction_part=True)
                
                # 2. Revertir movimiento de inventario
                for item in items:
                    base_quantity_to_reverse = float(item['quantity_received_in_base_unit'])
                    total_value = float(item['quantity_received_in_selected_unit']) * float(item.get('unit_cost', 0.0))
                    base_unit_cost = (total_value / base_quantity_to_reverse) if base_quantity_to_reverse != 0 else 0

                    self.inventory_manager.record_inventory_transaction(
                        item_id=item['item_id'],
                        warehouse_id=header['warehouse_id'],
                        transaction_type='Receipt Reversal',
                        quantity_change=-base_quantity_to_reverse, # <-- REVERSIÓN CON UNIDAD BASE
                        unit_cost=base_unit_cost,
                        reference_document_type='GRN_Cancel',
                        reference_document_id=grn_id,
                        notes=f"إلغاء المستند {header['grn_number']}",
                        is_transaction_part=True
                    )

            # ... (el resto de la lógica de cancelación y actualización de estado permanece igual) ...
            # 3. Actualizar estado del GRN a 'Cancelled'
            query = "UPDATE GoodsReceiptNotes SET status = 'Cancelled', updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ? WHERE id = ?"
            self.db_manager.execute_query(query, (user_id, grn_id), is_transaction_part=True)
            self._log_grn_status_change(grn_id, current_status, 'Cancelled', user_id, "إلغاء مستند الاستلام", is_transaction_part=True)

            # 4. Actualizar estado de la orden de compra vinculada
            po_id = header.get('purchase_order_id')
            if po_id:
                self.update_purchase_order_status_after_grn_approval(po_id, user_id, is_transaction_part=True, is_cancellation=True)

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("GRN_CANCELLED", grn_id, "GoodsReceiptNotes", user_id=user_id)
            
            if po_id:
                self.update_purchase_order_linked_status(po_id, user_id)
            
            return True, "تم إلغاء مستند استلام البضاعة وعكس آثاره بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise DatabaseError(f"فشل في إلغاء مستند استلام البضاعة: {e}")



    def get_goods_receipts_for_report(self, filters=None):
        """
        (النسخة الكاملة والمصححة)
        تجلب ملخص مستندات الاستلام مع عرض اسم "المستفيد" الصحيح وحساب الإجمالي.
        """
        query_parts = ["""
            SELECT 
                grn.id, grn.grn_number, grn.receipt_date, 
                w.name as warehouse_name, po.po_number, grn.status,
                
                -- --- بداية التعديل: استخدام الحقول الجديدة لحساب الإجمالي ---
                (SELECT SUM(gri.quantity_received_in_selected_unit * gri.unit_cost) 
                FROM GoodsReceiptNoteItems gri 
                WHERE gri.goods_receipt_note_id = grn.id) as total_amount,
                -- --- نهاية التعديل ---

                CASE
                    WHEN grn.payee_type = 'vendor' THEN v.full_name_company
                    WHEN grn.payee_type = 'customer' THEN cust.full_name_company
                    WHEN grn.payee_type = 'account' THEN coa.account_name
                    WHEN grn.payee_type = 'external' THEN grn.external_payee_name
                    ELSE 'غير محدد'
                END as payee_name
            FROM GoodsReceiptNotes grn
            LEFT JOIN Warehouses w ON grn.warehouse_id = w.id
            LEFT JOIN PurchaseOrders po ON grn.purchase_order_id = po.id
            LEFT JOIN Vendors v ON grn.payee_id = v.id AND grn.payee_type = 'vendor'
            LEFT JOIN Customers cust ON grn.payee_id = cust.id AND grn.payee_type = 'customer'
            LEFT JOIN ChartOfAccounts coa ON grn.payee_id = coa.id AND grn.payee_type = 'account'
            WHERE 1=1
        """]
        params = {}

        if filters:
            payee_name_like = filters.get('payee_name_like') # تم التعديل ليناسب الواجهة
            if payee_name_like and payee_name_like.strip():
                query_parts.append("""
                    AND (v.full_name_company LIKE :payee_name_like OR
                        cust.full_name_company LIKE :payee_name_like OR
                        coa.account_name LIKE :payee_name_like OR
                        grn.external_payee_name LIKE :payee_name_like)
                """)
                params['payee_name_like'] = f"%{payee_name_like}%"
            
            status = filters.get('status')
            if status and status.lower() != 'الكل':
                query_parts.append("AND grn.status = :status")
                params['status'] = status

        query_parts.append("ORDER BY grn.receipt_date DESC, grn.id DESC")
        final_query = " ".join(query_parts)
        
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []

    def get_all_payee_names_for_filter(self):
        """
        (دالة جديدة)
        تجلب قائمة موحدة بأسماء جميع المستفيدين (موردين، عملاء، حسابات)
        للاستخدام في فلاتر البحث مع الإكمال التلقائي.
        """
        queries = {
            'vendors': "SELECT full_name_company FROM Vendors WHERE is_active = 1",
            'customers': "SELECT full_name_company FROM Customers WHERE is_active = 1",
            'accounts': """
                SELECT (account_code || ' - ' || account_name) as name
                FROM ChartOfAccounts ca
                JOIN AccountTypes at ON ca.account_type_id = at.id
                WHERE ca.is_active = 1 AND ca.is_sub_account = 1
                AND at.base_type IN ('Assets', 'Expenses', 'Cost of Goods Sold')
            """
        }
        
        all_names = set() # نستخدم set لمنع التكرار
        
        try:
            for key, query in queries.items():
                results = self.db_manager.execute_query(query, fetch_all=True)
                if results:
                    # العمود الأول دائمًا هو الاسم
                    names = {row[0] for row in results if row[0]}
                    all_names.update(names)
        except Exception as e:
            print(f"Error fetching payee names for filter: {e}")
            # في حالة الخطأ، نرجع قائمة فارغة بدلاً من إيقاف البرنامج
            return []
            
        return sorted(list(all_names))




    def get_approved_goods_receipts_not_fully_billed(self, filters: dict | None = None):
        """
        (النسخة النهائية والمصححة)
        تجلب مستندات الاستلام المعتمدة والقابلة للفوترة مع اسم المستفيد الصحيح، وتدعم الفلترة باسم المستفيد.
        """
        query_parts = ["""
            SELECT 
                grn.id, grn.grn_number, grn.receipt_date, 
                w.name as warehouse_name, po.po_number,
                CASE
                    WHEN grn.payee_type = 'vendor' THEN v.full_name_company
                    WHEN grn.payee_type = 'customer' THEN cust.full_name_company
                    WHEN grn.payee_type = 'account' THEN coa.account_name
                    WHEN grn.payee_type = 'external' THEN grn.external_payee_name
                    ELSE 'غير محدد'
                END as payee_name
            FROM GoodsReceiptNotes grn
            LEFT JOIN Warehouses w ON grn.warehouse_id = w.id
            LEFT JOIN PurchaseOrders po ON grn.purchase_order_id = po.id
            LEFT JOIN Vendors v ON grn.payee_id = v.id AND grn.payee_type = 'vendor'
            LEFT JOIN Customers cust ON grn.payee_id = cust.id AND grn.payee_type = 'customer'
            LEFT JOIN ChartOfAccounts coa ON grn.payee_id = coa.id AND grn.payee_type = 'account'
            WHERE grn.status IN ('Completed', 'Partially Returned')
        """]
        params = {}

        if filters:
            payee_name_like = filters.get("vendor_id")
            if payee_name_like:
                query_parts.append("""
                    AND (v.full_name_company LIKE :payee_name 
                        OR cust.full_name_company LIKE :payee_name 
                        OR coa.account_name LIKE :payee_name
                        OR grn.external_payee_name LIKE :payee_name)
                """)
                params['payee_name'] = f"%{payee_name_like}%"

            from_date = filters.get('from_date')
            if from_date:
                query_parts.append("AND grn.receipt_date >= :from_date")
                params['from_date'] = from_date

            to_date = filters.get('to_date')
            if to_date:
                query_parts.append("AND grn.receipt_date <= :to_date")
                params['to_date'] = to_date

            billing_status = filters.get('billing_status')
            if billing_status == 'not_billed':
                query_parts.append("""
                    AND NOT EXISTS (
                        SELECT 1 FROM GoodsReceiptNoteItems gri 
                        WHERE gri.goods_receipt_note_id = grn.id AND gri.billed_quantity > 0
                    )
                """)
            elif billing_status == 'partially_billed':
                # --- بداية التعديل هنا ---
                query_parts.append("""
                    AND EXISTS (
                        SELECT 1 FROM GoodsReceiptNoteItems gri 
                        WHERE gri.goods_receipt_note_id = grn.id AND gri.billed_quantity > 0
                    ) AND EXISTS (
                        SELECT 1 FROM GoodsReceiptNoteItems gri 
                        WHERE gri.goods_receipt_note_id = grn.id AND gri.quantity_received_in_base_unit > gri.billed_quantity
                    )
                """)
                # --- نهاية التعديل هنا ---
            else: # 'all' or no filter
                # --- بداية التعديل هنا ---
                query_parts.append("""
                    AND EXISTS (
                        SELECT 1 FROM GoodsReceiptNoteItems gri
                        WHERE gri.goods_receipt_note_id = grn.id 
                        AND (gri.quantity_received_in_base_unit - gri.returned_quantity - gri.billed_quantity) > 0.001
                    )
                """)
                # --- نهاية التعديل هنا ---

        query_parts.append("ORDER BY grn.receipt_date DESC")
        
        final_query = " ".join(query_parts)
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []
    
    def get_items_from_multiple_grns(self, grn_ids: list):
        """
        (النسخة النهائية والمصححة)
        تجلب كل البنود القابلة للفوترة من قائمة مستندات استلام، مع حساب الكمية المتبقية
        بدقة بناءً على الوحدات الأساسية وعرضها بوحدة الاستلام الأصلية.
        """
        if not grn_ids:
            return []
        
        placeholders = ', '.join('?' for _ in grn_ids)
        
        # --- بداية التعديل: استخدام أعمدة الوحدات الصحيحة للحساب والفلترة ---
        query = f"""
            SELECT 
                gri.id as goods_receipt_note_item_id, 
                gri.item_id, i.item_code, i.name_ar as item_name,
                gri.description, 
                gri.unit_of_measure_id, uom.name as unit_of_measure_name,
                gri.unit_cost as unit_price,
                poi.discount_percentage,
                poi.tax_rate,
                i.inventory_account_id, i.expense_account_id, i.item_type,
                gri.purchase_order_item_id,
                grn.warehouse_id,
                
                -- جلب حقول الكميات الأصلية لإجراء الحساب بدقة في بايثون
                gri.quantity_received_in_selected_unit,
                gri.quantity_received_in_base_unit,
                gri.billed_quantity,
                gri.returned_quantity

            FROM GoodsReceiptNoteItems gri
            JOIN Items i ON gri.item_id = i.id
            JOIN UnitOfMeasures uom ON gri.unit_of_measure_id = uom.id
            JOIN GoodsReceiptNotes grn ON gri.goods_receipt_note_id = grn.id 
            LEFT JOIN PurchaseOrderItems poi ON gri.purchase_order_item_id = poi.id
            WHERE gri.goods_receipt_note_id IN ({placeholders})
            -- يتم الآن التحقق من الكمية المتبقية باستخدام الوحدة الأساسية لضمان الدقة المحاسبية
            AND (gri.quantity_received_in_base_unit - gri.billed_quantity - gri.returned_quantity) > 0.001;
        """
        
        items_raw = self.db_manager.execute_query(query, tuple(grn_ids), fetch_all=True)
        
        billable_items = []
        if items_raw:
            for item_data in items_raw:
                item_dict = dict(item_data)
                
                # حساب الكمية المتبقية بالوحدة التي تم استلامها بها (Selected Unit)
                base_received = float(item_dict.get('quantity_received_in_base_unit', 0))
                selected_received = float(item_dict.get('quantity_received_in_selected_unit', 0))
                base_billed = float(item_dict.get('billed_quantity', 0))
                base_returned = float(item_dict.get('returned_quantity', 0))
                
                remaining_base_qty = base_received - base_billed - base_returned
                
                # حساب معامل التحويل بشكل آمن لتجنب القسمة على صفر
                conversion_factor = 1.0
                if selected_received > 0:
                    conversion_factor = base_received / selected_received
                
                remaining_selected_qty = remaining_base_qty / conversion_factor if conversion_factor != 0 else 0
                
                # هذه هي الكمية النهائية التي ستظهر للمستخدم لإنشاء الفاتورة بها
                item_dict['quantity'] = remaining_selected_qty
                
                item_dict['discount_percentage'] = item_dict.get('discount_percentage') or 0.0
                item_dict['tax_rate'] = item_dict.get('tax_rate') or 0.0
                
                item_dict['account_id'] = self.get_default_account_for_item(item_dict['item_id'])
                billable_items.append(item_dict)
                
        return billable_items
    # --- نهاية التعديل ---


    def get_account_for_warehouse(self, warehouse_id: int):
        """
        (دالة جديدة)
        تجلب الحساب المحاسبي المرتبط بمخزن معين.
        """
        if not warehouse_id:
            return None
        
        query = "SELECT chart_of_account_id FROM Warehouses WHERE id = ?"
        result = self.db_manager.execute_query(query, (warehouse_id,), fetch_one=True)
        
        # ترجع القيمة مباشرة من القاموس إذا وجدت، وإلا ترجع None
        return result['chart_of_account_id'] if result else None

    def update_purchase_order_status_after_grn_approval(self, po_id: int, user_id: int, is_transaction_part: bool = False, is_cancellation: bool = False):
        """
        (نسخة محسّنة)
        تقوم بتحديث كميات الأصناف المستلمة في أمر الشراء وحالة أمر الشراء الكلية
        بناءً على جميع مستندات الاستلام المعتمدة (Completed) المرتبطة به.
        """
        if not po_id:
            return

        po_items = self.db_manager.execute_query(
            "SELECT id, quantity_in_base_unit  FROM PurchaseOrderItems WHERE purchase_order_id = ?",
            (po_id,), fetch_all=True, is_transaction_part=is_transaction_part
        )
        if not po_items:
            return

        grand_total_ordered = 0
        grand_total_received = 0

        for po_item in po_items:
            po_item_id = po_item['id']
            ordered_qty = float(po_item['quantity_in_base_unit'])
            grand_total_ordered += ordered_qty

            # استعلام واحد وبسيط لحساب "كل" الكميات المستلمة لهذا البند
            total_received_query = """
                SELECT SUM(gri.quantity_received_in_base_unit) as total_received
                FROM GoodsReceiptNoteItems gri
                JOIN GoodsReceiptNotes grn ON gri.goods_receipt_note_id = grn.id
                WHERE gri.purchase_order_item_id = ? AND grn.status = 'Completed'
            """
            received_sum_row = self.db_manager.execute_query(
                total_received_query, (po_item_id,),
                fetch_one=True, is_transaction_part=is_transaction_part
            )

            total_received_for_item = received_sum_row['total_received'] if received_sum_row and received_sum_row['total_received'] is not None else 0.0

            # تحديث حقل الكمية المستلمة في جدول بنود أمر الشراء
            self.db_manager.execute_query(
                "UPDATE PurchaseOrderItems SET received_quantity  = ? WHERE id = ?",
                (total_received_for_item, po_item_id), is_transaction_part=is_transaction_part
            )
            grand_total_received += total_received_for_item

        current_po_status_row = self.db_manager.execute_query(
            "SELECT status FROM PurchaseOrders WHERE id = ?", (po_id,),
            fetch_one=True, is_transaction_part=is_transaction_part
        )
        current_po_status = current_po_status_row['status'] if current_po_status_row else 'Unknown'
        new_po_status = current_po_status

        if grand_total_ordered > 0:
            # استخدام نسبة صغيرة للتسامح مع أخطاء الفاصلة العائمة
            if abs(grand_total_received - grand_total_ordered) < 0.001:
                new_po_status = 'Fully Received'
            elif grand_total_received > 0:
                new_po_status = 'Partially Received'
            elif grand_total_received == 0 and current_po_status not in ['Draft', 'Cancelled']:
                new_po_status = 'Approved'

        if new_po_status != current_po_status and current_po_status not in ['Draft', 'Cancelled', 'Closed']:
            self.db_manager.execute_query(
                "UPDATE PurchaseOrders SET status = ?, updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ? WHERE id = ?",
                (new_po_status, user_id, po_id), is_transaction_part=is_transaction_part
            )
            log_notes = f"تحديث تلقائي للحالة بعد عملية استلام (إلغاء: {is_cancellation})."
            self._log_po_status_change(po_id, current_po_status, new_po_status, user_id, log_notes, is_transaction_part=is_transaction_part)

    
    def get_approved_purchase_orders_not_billed(self, filters=None):
        query_parts = ["""
            SELECT po.id, po.po_number, po.order_date, v.full_name_company as vendor_name, 
                   po.total_amount, po.status
            FROM PurchaseOrders po
            JOIN Vendors v ON po.vendor_id = v.id
            WHERE po.status IN ('Approved', 'Partially Received', 'Fully Received') 
            AND EXISTS (
                SELECT 1 FROM PurchaseOrderItems poi
                WHERE poi.purchase_order_id = po.id AND poi.quantity > poi.billed_quantity
            )
        """]
        params = {}
        if filters:
            if filters.get('vendor_name_like'):
                query_parts.append("AND v.full_name_company LIKE :vendor_name_like")
                params['vendor_name_like'] = f"%{filters['vendor_name_like']}%"
        
        query_parts.append("ORDER BY po.order_date DESC")
        return self.db_manager.execute_query(" ".join(query_parts), params, fetch_all=True)


    # --- Vendor Bill Methods (includes Direct Purchase logic via bill_type) ---
    def generate_vendor_bill_system_number(self):
        """
        (معدلة) تولد رقم فاتورة مورد تسلسلي بسيط (مثال: VB-1, VB-2).
        """
        # الاعتماد على أعلى 'id' في الجدول هو الطريقة الأكثر ضمانًا للحصول على تسلسل صحيح.
        query = "SELECT MAX(id) FROM VendorBills"
        last_id_row = self.db_manager.execute_query(query, fetch_one=True)
        
        last_id = 0
        if last_id_row and last_id_row[0] is not None:
            last_id = last_id_row[0]
            
        next_seq = last_id + 1
        return f"VB-{next_seq}"

    # استبدل هذه الدالة بالكامل في purchase_manager.py
    def add_vendor_bill(self, header_data, items_data, user_id):
       
        if not SessionManager.has_permission('purchases.bill.create'):
            raise PermissionError("ليس لديك صلاحية لانشاء الفواتير.")

        payee_type = header_data.get('payee_type')
        if not payee_type:
            raise ValidationError("يجب تحديد نوع المستفيد.")
        if payee_type in ['vendor', 'customer', 'account'] and not header_data.get('payee_id'):
            raise ValidationError(f"يجب تحديد المستفيد لنوع '{payee_type}'.")
        if not header_data.get('bill_date'): 
            raise ValidationError("يجب إدخال تاريخ الفاتورة.")
        if not header_data.get('currency_id'): 
            raise ValidationError("يجب تحديد العملة.")
        if not items_data: 
            raise ValidationError("يجب إضافة عناصر إلى الفاتورة.")

        bill_type = header_data.get('bill_type', 'Standard')
        
        if bill_type == 'DirectPurchase':
            for item in items_data:
                if not item.get('warehouse_id'):
                    raise ValidationError(f"يجب تحديد المستودع لجميع العناصر في فاتورة الشراء المباشر. خطأ في العنصر: {item.get('description')}")

        # --- بداية التعديل (المرحلة 2): التحقق من صحة وحساب الكمية الأساسية ---
        processed_items = []
        for item_draft in items_data:
            if not item_draft.get('item_id'): raise ValidationError("يجب تحديد منتج لكل عنصر.")
            if float(item_draft.get('quantity_in_selected_unit', 0)) <= 0: raise ValidationError("يجب أن تكون كمية العنصر أكبر من الصفر.")
            if item_draft.get('account_id') is None: raise ValidationError("يجب تحديد حساب المصروفات/المخزون لكل عنصر.")

            # حساب الكمية الأساسية
            uom_id = item_draft.get('unit_of_measure_id')
            qty_selected = float(item_draft.get('quantity_in_selected_unit', 0))
            factor = self.item_manager.get_conversion_factor(item_draft['item_id'], uom_id)
            item_draft['quantity_in_base_unit'] = qty_selected * factor

            # Calculer les totaux de ligne
            price_selected = float(item_draft.get('price_in_selected_unit', 0.0))
            item_calcs = self._calculate_item_line_totals(
                qty_selected, 
                price_selected, 
                item_draft.get('discount_percentage', 0), 
                item_draft.get('tax_rate', 0)
            )
            item_draft.update(item_calcs)
            item_draft['subtotal'] = item_calcs['subtotal_after_discount'] # s'assurer que le sous-total est après la remise
            processed_items.append(item_draft)
        # --- FIN DE LA MODIFICATION ---
            
        try:
            self.db_manager.begin_transaction()
            
            final_totals = self._calculate_bill_totals(processed_items, header_data)
            header_data.update(final_totals)

            header_query = """
                INSERT INTO VendorBills (
                    bill_number, vendor_bill_number, 
                    payee_type, payee_id, external_payee_name, vendor_id,
                    bill_date, due_date, currency_id, subtotal_amount, discount_amount, tax_amount, total_amount, 
                    status, payment_term_id, notes, bill_type, created_by_user_id
                ) VALUES (
                    :bill_number, :vendor_bill_number, 
                    :payee_type, :payee_id, :external_payee_name, :vendor_id,
                    :bill_date, :due_date, :currency_id, :subtotal_amount, :discount_amount, :tax_amount, :total_amount,
                    'Draft', :payment_term_id, :notes, :bill_type, :user_id
                )
            """
            header_params = {
                **header_data, 
                'user_id': user_id, 
                'bill_number': self.generate_vendor_bill_system_number(),
                'vendor_id': header_data.get('payee_id') if header_data.get('payee_type') == 'vendor' else None
            }
            bill_id = self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)
            if not bill_id: raise DatabaseError("فشل إنشاء رأس الفاتورة.")

            # --- بداية التعديل (المرحلة 2): تحديث استعلام INSERT للعناصر ---
            item_query = """
                INSERT INTO VendorBillItems (
                    vendor_bill_id, goods_receipt_note_item_id, purchase_order_item_id, 
                    item_id, description, 
                    quantity_in_selected_unit, quantity_in_base_unit, price_in_selected_unit, 
                    unit_of_measure_id, discount_percentage, discount_amount, tax_rate, tax_amount, 
                    subtotal, total_line_amount, account_id, warehouse_id
                ) VALUES (
                    :vendor_bill_id, :goods_receipt_note_item_id, :purchase_order_item_id, 
                    :item_id, :description, 
                    :quantity_in_selected_unit, :quantity_in_base_unit, :price_in_selected_unit,
                    :unit_of_measure_id, :discount_percentage, :discount_amount, :tax_rate, :tax_amount, 
                    :subtotal, :total_line_amount, :account_id, :warehouse_id
                )
            """
            for item in processed_items:
                item_params = {**item, 'vendor_bill_id': bill_id}
                self.db_manager.execute_query(item_query, item_params, is_transaction_part=True)
            # --- FIN DE LA MODIFICATION ---

            grn_ids = header_data.get('grn_ids', [])
            if grn_ids:
                link_sql = "INSERT INTO VendorBillGRNLinks (vendor_bill_id, goods_receipt_note_id) VALUES (?, ?)"
                for grn_id in grn_ids:
                    self.db_manager.execute_query(link_sql, (bill_id, grn_id), is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            return bill_id, f" فاتورة مشتريات {header_params['bill_number']} تم إنشاؤه بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise DatabaseError(f"فشل في انشاء الفاتورة: {e}")
        
    def update_vendor_bill(self, bill_id, header_data, items_data, user_id):
       
        if not SessionManager.has_permission('purchases.bill.edit'):
            raise PermissionError("ليس لديك صلاحية لتعديل فواتير المشتريات.")

        current_bill = self.get_vendor_bill_details(bill_id)
        if not current_bill or current_bill['header']['status'] != 'Draft':
            raise WorkflowError("لا يمكن تعديل الفاتورة لأنها ليست في حالة 'مسودة'.")

        payee_type = header_data.get('payee_type')
        if not payee_type:
            raise ValidationError("يجب تحديد نوع المستفيد.")
        if payee_type in ['vendor', 'customer', 'account'] and not header_data.get('payee_id'):
            raise ValidationError(f"يجب اختيار المستفيد لنوع '{payee_type}'.")

        # --- بداية التعديل (المرحلة 2): التحقق من صحة وحساب كمية الوحدة الأساسية ---
        processed_items = []
        for item_draft in items_data:
            uom_id = item_draft.get('unit_of_measure_id')
            qty_selected = float(item_draft.get('quantity_in_selected_unit', 0))
            factor = self.item_manager.get_conversion_factor(item_draft['item_id'], uom_id)
            item_draft['quantity_in_base_unit'] = qty_selected * factor

            price_selected = float(item_draft.get('price_in_selected_unit', 0.0))
            item_calcs = self._calculate_item_line_totals(
                qty_selected, 
                price_selected, 
                item_draft.get('discount_percentage', 0), 
                item_draft.get('tax_rate', 0)
            )
            item_draft.update(item_calcs)
            item_draft['subtotal'] = item_calcs['subtotal_after_discount']
            processed_items.append(item_draft)
        # --- FIN DE LA MODIFICATION ---
            
        try:
            self.db_manager.begin_transaction()
            
            final_totals = self._calculate_bill_totals(processed_items, header_data)
            header_data.update(final_totals)

            header_query = """
                UPDATE VendorBills SET
                    vendor_bill_number = :vendor_bill_number, 
                    payee_type = :payee_type, payee_id = :payee_id, external_payee_name = :external_payee_name, vendor_id = :vendor_id,
                    bill_date = :bill_date, due_date = :due_date, currency_id = :currency_id, 
                    subtotal_amount = :subtotal_amount, discount_amount = :discount_amount, tax_amount = :tax_amount, 
                    total_amount = :total_amount, payment_term_id = :payment_term_id, notes = :notes,
                    updated_at = CURRENT_TIMESTAMP, updated_by_user_id = :user_id
                WHERE id = :bill_id
            """
            header_params = {
                **header_data, 
                'bill_id': bill_id, 
                'user_id': user_id,
                'vendor_id': header_data.get('payee_id') if header_data.get('payee_type') == 'vendor' else None
            }
            self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)

            self.db_manager.execute_query("DELETE FROM VendorBillItems WHERE vendor_bill_id = ?", (bill_id,), is_transaction_part=True)
            self.db_manager.execute_query("DELETE FROM VendorBillGRNLinks WHERE vendor_bill_id = ?", (bill_id,), is_transaction_part=True)
            
            # --- DÉBUT DE LA MODIFICATION (Phase 2) : Mise à jour de la requête INSERT des articles ---
            item_query = """
                INSERT INTO VendorBillItems (
                    vendor_bill_id, goods_receipt_note_item_id, purchase_order_item_id, 
                    item_id, description, 
                    quantity_in_selected_unit, quantity_in_base_unit, price_in_selected_unit, 
                    unit_of_measure_id, discount_percentage, discount_amount, tax_rate, tax_amount, 
                    subtotal, total_line_amount, account_id, warehouse_id
                ) VALUES (
                    :vendor_bill_id, :goods_receipt_note_item_id, :purchase_order_item_id, 
                    :item_id, :description, 
                    :quantity_in_selected_unit, :quantity_in_base_unit, :price_in_selected_unit,
                    :unit_of_measure_id, :discount_percentage, :discount_amount, :tax_rate, :tax_amount, 
                    :subtotal, :total_line_amount, :account_id, :warehouse_id
                )
            """
            for item in processed_items:
                item_params = {**item, 'vendor_bill_id': bill_id}
                self.db_manager.execute_query(item_query, item_params, is_transaction_part=True)
            # --- FIN DE LA MODIFICATION ---
                
            grn_ids = header_data.get('grn_ids', [])
            if grn_ids:
                link_sql = "INSERT INTO VendorBillGRNLinks (vendor_bill_id, goods_receipt_note_id) VALUES (?, ?)"
                for grn_id in grn_ids:
                    self.db_manager.execute_query(link_sql, (bill_id, grn_id), is_transaction_part=True)

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("BILL_UPDATED", bill_id, "VendorBills", user_id=user_id)
            return True, "تم تحديث الفاتورة بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            raise DatabaseError(f"فشل في تحديث الفاتورة: {e}")

    def _update_inventory_for_direct_bill(self, bill_id, items_data, is_transaction_part=False):
       
        for item in items_data:
            item_master = self.item_manager.get_item_details(item['item_id'])
            
            if item_master and item_master['item_type'] == 'Stockable':
                self.inventory_manager.record_inventory_transaction(
                    item_id=item['item_id'],
                    warehouse_id=item['warehouse_id'],
                    transaction_type='DirectPurchase',
                    quantity_change=float(item['quantity_in_base_unit']),
                    unit_cost=float(item['price_in_selected_unit']), 
                    reference_document_type='VendorBill',
                    reference_document_id=bill_id,
                    notes=f"فاتورة مباشرة من رقم الفاتورة  : {bill_id}",
                    is_transaction_part=is_transaction_part
                )

    def _create_bill_journal_entry(self, bill_id, header_data, items_data, user_id, is_transaction_part=False):
        """
        (النسخة المصححة النهائية)
        تجهز وتنشئ القيد المحاسبي لفاتورة مورد، مع توزيع قيمة التكاليف الإضافية
        بشكل صحيح على حسابات البنود المدينة.
        """
        journal_lines = []
        
        # --- 1. تحديد الطرف الدائن (الالتزام) بناءً على نوع المستفيد (لا تغيير هنا) ---
        credit_account_id = None
        payee_type = header_data.get('payee_type')
        payee_id = header_data.get('payee_id')

        if payee_type == 'vendor':
            vendor_info = self.db_manager.execute_query("SELECT ap_account_id FROM Vendors WHERE id = ?", (payee_id,), fetch_one=True, is_transaction_part=is_transaction_part)
            credit_account_id = vendor_info['ap_account_id'] if vendor_info and vendor_info['ap_account_id'] else self._get_system_account_id('ACCOUNTS_PAYABLE_CONTROL')
        elif payee_type == 'customer':
            customer_info = self.db_manager.execute_query("SELECT ar_account_id FROM Customers WHERE id = ?", (payee_id,), fetch_one=True, is_transaction_part=is_transaction_part)
            credit_account_id = customer_info['ar_account_id'] if customer_info and customer_info['ar_account_id'] else None
        elif payee_type == 'account':
            credit_account_id = payee_id
        else:  # External
            credit_account_id = self._get_system_account_id('ACCOUNTS_PAYABLE_CONTROL') 

        if not credit_account_id:
            raise DatabaseError(f"لا يمكن تحديد الحساب الدائن للمستفيد من نوع '{payee_type}'. يرجى مراجعة إعدادات الحسابات.")
        
        journal_lines.append({
            'account_id': credit_account_id,
            'debit_amount': 0,
            'credit_amount': header_data['total_amount'],
            'description': f"إثبات استحقاق فاتورة للمستفيد: {header_data.get('payee_name', '')}"
        })

        # --- 2. تجميع وتوزيع التكاليف على الأطراف المدينة ---

        # <<< بداية التعديل الجوهري >>>
        # حساب إجمالي التكاليف الإضافية وإجمالي قيمة البنود قبل التكاليف
        total_landed_costs = sum(float(header_data.get(k, 0.0)) for k in ['shipping_fees', 'customs_fees', 'insurance_fees', 'other_taxes_fees'])
        total_items_subtotal = sum(float(i.get('subtotal', 0.0)) for i in items_data)

        debit_totals_by_account = {}

        # تحديد الحساب المدين الرئيسي (بضاعة مستلمة أو حسابات البنود)
        if header_data.get('bill_type') == 'DirectPurchase':
            # فاتورة مباشرة: نوزع التكاليف على حسابات البنود
            for item in items_data:
                item_account_id = item.get('account_id')
                if not item_account_id:
                    raise ValidationError(f"لم يتم تحديد الحساب المدين للبند '{item.get('description')}'.")
                
                item_subtotal = float(item.get('subtotal', 0.0))
                
                # حساب حصة البند من التكاليف الإضافية
                item_share_of_landed_costs = 0
                if total_items_subtotal > 0:
                    item_share_of_landed_costs = (item_subtotal / total_items_subtotal) * total_landed_costs
                
                # القيمة المدينة للحساب هي قيمة البند + حصته من التكاليف
                debit_value = item_subtotal + item_share_of_landed_costs
                debit_totals_by_account[item_account_id] = debit_totals_by_account.get(item_account_id, 0) + debit_value
        else:
            # فاتورة من استلام: كل القيمة المدينة (البنود + التكاليف) تذهب لحساب GRNI
            grni_account_id = self._get_system_account_id('GOODS_RECEIVED_NOT_INVOICED')
            if not grni_account_id:
                raise DatabaseError("إعداد خاطئ: حساب بضاعة مستلمة غير مفوترة غير محدد.")
            
            debit_value = total_items_subtotal + total_landed_costs
            debit_totals_by_account[grni_account_id] = debit_totals_by_account.get(grni_account_id, 0) + debit_value

        # إضافة القيود المدينة المجمعة
        for acc_id, total_value in debit_totals_by_account.items():
            journal_lines.append({
                'account_id': acc_id,
                'debit_amount': total_value,
                'credit_amount': 0,
                'description': "إثبات تكلفة المشتريات شاملة التكاليف الإضافية"
            })
        # <<< نهاية التعديل الجوهري >>>

        # --- 3. معالجة الضريبة (إن وجدت) ---
        tax_amount = float(header_data.get('tax_amount', 0.0))
        if tax_amount > 0:
            vat_account_id = self._get_system_account_id('VAT_PURCHASES_ACCOUNT')
            if not vat_account_id:
                raise DatabaseError("إعداد خاطئ: حساب ضريبة المشتريات غير محدد.")
            journal_lines.append({
                'account_id': vat_account_id, 'debit_amount': tax_amount, 'credit_amount': 0,
                'description': 'ضريبة القيمة المضافة على المشتريات'
            })

        # --- 4. التحقق من توازن القيد النهائي (لا تغيير هنا) ---
        total_debit = sum(line.get('debit_amount', 0) for line in journal_lines)
        total_credit = sum(line.get('credit_amount', 0) for line in journal_lines)
        if abs(total_debit - total_credit) > 0.01:
            difference = round(total_credit - total_debit, 2)
            if difference != 0 and any(line['debit_amount'] > 0 for line in journal_lines):
                for line in journal_lines:
                    if line['debit_amount'] > 0:
                        line['debit_amount'] += difference
                        break
            total_debit = sum(line.get('debit_amount', 0) for line in journal_lines)
            if abs(total_debit - total_credit) > 0.01:
                raise WorkflowError(f"القيد المحاسبي للفاتورة غير متوازن! المدين: {total_debit}, الدائن: {total_credit}")

        # --- 5. إنشاء القيد باستخدام الـ AccountingManager (لا تغيير هنا) ---
        journal_id = self.accounting_manager.create_journal_entry(
            journal_date=header_data['bill_date'],
            description=f"فاتورة مستفيد رقم: {header_data.get('vendor_bill_number', header_data.get('bill_number'))}",
            lines_data=journal_lines,
            user_id=user_id,
            source_doc_type='VendorBill',
            source_doc_id=bill_id,
            is_transaction_part=is_transaction_part
        )
        return journal_id



    def _calculate_bill_totals(self, items_data, header_data):
        """
        (معدلة) تحسب الإجماليات النهائية للفاتورة بدون ضريبة.
        """
        subtotal = sum(float(item.get('subtotal', 0.0)) for item in items_data)
        # تم حذف حساب الضريبة من هنا
        
        total_after_items = subtotal # الإجمالي بعد بنود الأصناف هو المجموع الفرعي فقط
        
        overall_discount = float(header_data.get('discount_amount', 0.0))
        grand_total = total_after_items - overall_discount
        
        return {
            'subtotal_amount': subtotal,
            'tax_amount': 0.0, # إرسال قيمة صفرية للضريبة دائمًا
            'total_amount': grand_total
        }
  


    def update_approved_vendor_bill(self, bill_id, header_data, items_data, user_id):
        """
        (النسخة الكاملة والمصححة)
        تحديث فاتورة معتمدة عبر عكسها بالكامل ثم إعادة إنشائها وترحilها بالبيانات الجديدة.
        """
        if not SessionManager.has_permission('purchases.bill.edit'):
            raise PermissionError("ليس لديك صلاحية تعديل الفواتير المعتمدة.")

        original_bill = self.get_vendor_bill_details(bill_id)
        if not original_bill or original_bill['header']['status'] != 'Approved':
            raise WorkflowError("لا يمكن تعديل فاتورة ليست في حالة 'معتمدة'.")

        self.db_manager.begin_transaction()
        try:
            # --- الخطوة 1: عكس الفاتورة القديمة بالكامل ---
            self._reverse_approved_bill_effects(bill_id, original_bill, user_id, is_transaction_part=True)

            # --- الخطوة 2: تحديث بيانات الفاتورة (كأنها مسودة) ---
            final_totals = self._calculate_bill_totals(items_data, header_data)
            header_data.update(final_totals)

            header_query = """
                UPDATE VendorBills SET
                    vendor_bill_number = :vendor_bill_number, payee_type = :payee_type, payee_id = :payee_id, 
                    external_payee_name = :external_payee_name, vendor_id = :vendor_id, bill_date = :bill_date, 
                    due_date = :due_date, currency_id = :currency_id, subtotal_amount = :subtotal_amount, 
                    discount_amount = :discount_amount, tax_amount = :tax_amount, total_amount = :total_amount, 
                    payment_term_id = :payment_term_id, notes = :notes, updated_at = CURRENT_TIMESTAMP, 
                    updated_by_user_id = :user_id
                WHERE id = :bill_id
            """
            header_params = {
                **header_data, 'bill_id': bill_id, 'user_id': user_id,
                'vendor_id': header_data.get('payee_id') if header_data.get('payee_type') == 'vendor' else None
            }
            self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)

            self.db_manager.execute_query("DELETE FROM VendorBillItems WHERE vendor_bill_id = ?", (bill_id,), is_transaction_part=True)
            self.db_manager.execute_query("DELETE FROM VendorBillGRNLinks WHERE vendor_bill_id = ?", (bill_id,), is_transaction_part=True)

            # ▼▼▼ بداية التعديل: إضافة حلقة معالجة البنود لحساب الكمية الأساسية ▼▼▼
            processed_items = []
            for item_draft in items_data:
                uom_id = item_draft.get('unit_of_measure_id')
                qty_selected = float(item_draft.get('quantity_in_selected_unit', 0))
                factor = self.item_manager.get_conversion_factor(item_draft['item_id'], uom_id)
                item_draft['quantity_in_base_unit'] = qty_selected * factor
                processed_items.append(item_draft)
            # ▲▲▲ نهاية التعديل ▲▲▲

            item_query = """
                INSERT INTO VendorBillItems (
                    vendor_bill_id, goods_receipt_note_item_id, purchase_order_item_id, 
                    item_id, description, 
                    quantity_in_selected_unit, quantity_in_base_unit, price_in_selected_unit, 
                    unit_of_measure_id, discount_percentage, discount_amount, tax_rate, tax_amount, 
                    subtotal, total_line_amount, account_id, warehouse_id
                ) VALUES (
                    :vendor_bill_id, :goods_receipt_note_item_id, :purchase_order_item_id, 
                    :item_id, :description, 
                    :quantity_in_selected_unit, :quantity_in_base_unit, :price_in_selected_unit,
                    :unit_of_measure_id, :discount_percentage, :discount_amount, :tax_rate, :tax_amount, 
                    :subtotal, :total_line_amount, :account_id, :warehouse_id
                )
            """
            
            # ▼▼▼ بداية التعديل: استخدام قائمة البنود المعالجة بدلاً من الأصلية ▼▼▼
            for item in processed_items:
                item_params = {**item, 'vendor_bill_id': bill_id}
                self.db_manager.execute_query(item_query, item_params, is_transaction_part=True)
            # ▲▲▲ نهاية التعديل ▲▲▲
                
            grn_ids = header_data.get('grn_ids', [])
            if grn_ids:
                link_sql = "INSERT INTO VendorBillGRNLinks (vendor_bill_id, goods_receipt_note_id) VALUES (?, ?)"
                for grn_id in grn_ids:
                    self.db_manager.execute_query(link_sql, (bill_id, grn_id), is_transaction_part=True)

            # --- الخطوة 3: إعادة اعتماد الفاتورة بالبيانات الجديدة ---
            journal_id = self._create_bill_journal_entry(bill_id, header_data, processed_items, user_id, is_transaction_part=True)
            
            if header_data.get('bill_type') == 'DirectPurchase':
                self._update_inventory_for_direct_bill(bill_id, processed_items, is_transaction_part=True)

            self.update_billing_status_on_linked_docs(bill_id, user_id, is_cancellation=False, is_transaction_part=True)

            self.db_manager.execute_query(
                "UPDATE VendorBills SET status = 'Approved', journal_id = ?, approved_by_user_id = ?, approval_date = CURRENT_TIMESTAMP WHERE id = ?", 
                (journal_id, user_id, bill_id), is_transaction_part=True
            )

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("APPROVED_BILL_EDITED", bill_id, "VendorBills", user_id=user_id)
            return True, "تم تحديث الفاتورة المعتمدة وعكس وإنشاء القيود الجديدة بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise WorkflowError(f"فشل تحديث الفاتورة المعتمدة: {e}")
    # --- دالة مساعدة داخلية للعكس ---
    def _reverse_approved_bill_effects(self, bill_id, bill_details, user_id, is_transaction_part=False):
        """
        (النسخة المصححة)
        تعكس كل الآثار المالية والمخزنية لفاتورة معتمدة باستخدام أسماء الحقول الصحيحة.
        """
        header = bill_details['header']
        items = bill_details['items']
        
        # 1. عكس القيد المحاسبي (لا تغيير هنا)
        original_journal_id = header.get('journal_id')
        if original_journal_id:
            self.accounting_manager.reverse_journal_entry(original_journal_id, user_id, is_transaction_part=is_transaction_part)

        # 2. عكس حركة المخزون (فقط للفواتير المباشرة)
        if header['bill_type'] == 'DirectPurchase':
            for item in items:
                item_master = self.item_manager.get_item_details(item['item_id'])
                if item_master and item_master['item_type'] == 'Stockable':
                    
                    # ▼▼▼ بداية التعديل: استخدام الحقول الصحيحة وحساب التكلفة الأساسية ▼▼▼
                    qty_base_to_reverse = float(item['quantity_in_base_unit'])
                    qty_selected = float(item['quantity_in_selected_unit'])
                    price_selected = float(item['price_in_selected_unit'])
                    
                    # حساب تكلفة الوحدة الأساسية بدقة
                    total_value = qty_selected * price_selected
                    base_unit_cost = (total_value / qty_base_to_reverse) if qty_base_to_reverse != 0 else 0

                    self.inventory_manager.record_inventory_transaction(
                        item_id=item['item_id'], warehouse_id=item['warehouse_id'], 
                        transaction_type='DirectPurchaseReversal', 
                        quantity_change=-qty_base_to_reverse, # عكس الكمية بالوحدة الأساسية
                        unit_cost=base_unit_cost,             # استخدام التكلفة المحسوبة للوحدة الأساسية
                        reference_document_id=bill_id, is_transaction_part=is_transaction_part
                    )
                    # ▲▲▲ نهاية التعديل ▲▲▲
        
        # 3. عكس تحديث حالات الفوترة في المستندات المرتبطة (لا تغيير هنا)
        self.update_billing_status_on_linked_docs(bill_id, is_cancellation=True, user_id=user_id, is_transaction_part=is_transaction_part)

    def update_purchase_order_billing_status(self, po_id: int, user_id: int, is_transaction_part: bool = False):
        """
        (النسخة المصححة)
        تقوم بتحديث الكميات المفوترة في كل بند من بنود أمر الشراء
        بناءً على جميع الفواتير المعتمدة والمرتبطة به، باستخدام الوحدة الأساسية.
        """
        if not po_id:
            return

        po_items = self.db_manager.execute_query(
            "SELECT id FROM PurchaseOrderItems WHERE purchase_order_id = ?",
            (po_id,),
            fetch_all=True,
            is_transaction_part=is_transaction_part
        )
        if not po_items:
            return

        for po_item in po_items:
            po_item_id = po_item['id']

            # ▼▼▼ بداية التعديل: استخدام اسم العمود الصحيح للكمية ▼▼▼
            total_billed_query = """
                SELECT SUM(vbi.quantity_in_base_unit) as total_billed
                FROM VendorBillItems vbi
                JOIN VendorBills vb ON vbi.vendor_bill_id = vb.id
                WHERE vbi.purchase_order_item_id = ? 
                AND vb.status IN ('Approved', 'Paid', 'Partially Paid')
            """
            # ▲▲▲ نهاية التعديل ▲▲▲

            billed_sum_row = self.db_manager.execute_query(
                total_billed_query,
                (po_item_id,),
                fetch_one=True,
                is_transaction_part=is_transaction_part
            )
            
            total_billed_for_item = billed_sum_row['total_billed'] if billed_sum_row and billed_sum_row['total_billed'] is not None else 0.0

            self.db_manager.execute_query(
                "UPDATE PurchaseOrderItems SET billed_quantity = ? WHERE id = ?",
                (total_billed_for_item, po_item_id),
                is_transaction_part=is_transaction_part
            )

        self.update_purchase_order_linked_status(po_id, user_id, is_transaction_part)

    def approve_vendor_bill(self, bill_id, user_id):
        
        if not SessionManager.has_permission('purchases.bill.approve'):
            raise PermissionError("ليس لديك صلاحية لاعتماد فواتير المشتريات.")
        
        # get_vendor_bill_details est maintenant mis à jour pour récupérer les champs corrects.
        bill_details = self.get_vendor_bill_details(bill_id)
        if not bill_details or bill_details['header']['status'] != 'Draft':
            raise WorkflowError("الفاتورة غير موجودة او ليست في حالة مسودة'.")

        bill_header = bill_details['header']
        bill_items = bill_details['items']

        try:
            self.db_manager.begin_transaction()

            # Étape 1 : Créer l'écriture de journal (logique inchangée)
            journal_id = self._create_bill_journal_entry(bill_id, bill_header, bill_items, user_id, is_transaction_part=True)
            if not journal_id:
                raise DatabaseError("فشل انشاء القيد اليومي للفاتورة.")

            # Étape 2 : Mettre à jour le statut de la facture et lier le journal (logique inchangée)
            self.db_manager.execute_query(
                "UPDATE VendorBills SET status = 'Approved', journal_id = ?, approved_by_user_id = ?, approval_date = CURRENT_TIMESTAMP WHERE id = ?",
                (journal_id, user_id, bill_id), is_transaction_part=True
            )
            
            # Étape 3 : Mettre à jour l'inventaire (uniquement pour les factures directes)
            # Cette fonction a été modifiée pour utiliser la quantité de base.
            if bill_header['bill_type'] == 'DirectPurchase':
                self._update_inventory_for_direct_bill(bill_id, bill_items, is_transaction_part=True)

            # Étape 4 : Mettre à jour les statuts des documents liés (GRN et PO) (logique inchangée)
            self.update_billing_status_on_linked_docs(bill_id, user_id, is_cancellation=False, is_transaction_part=True)

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("BILL_APPROVED", bill_id, "VendorBills", {'journal_id': journal_id}, user_id)

            return True, "تم اعتماد الفاتورة، وتم تمرير القيود وتحديث الحالات بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise DatabaseError(f"فشل اعتماد الفاتورة : {e}")

        
    def delete_vendor_bill(self, bill_id, user_id):
        if not SessionManager.has_permission('purchases.bill.delete'):
            raise PermissionError("ليس لديك صلاحية حذف فواتير الموردين.")

        current_bill = self.get_vendor_bill_details(bill_id)
        if not current_bill: raise ValidationError("الفاتورة غير موجودة.")
        if current_bill['header']['status'] != 'Draft':
            raise WorkflowError(f"لا يمكن حذف فاتورة بحالة '{current_bill['header']['status']}'.")

        try:
            self.db_manager.begin_transaction()
            self.db_manager.execute_query("DELETE FROM VendorBillItems WHERE vendor_bill_id = ?", (bill_id,), is_transaction_part=True)
            self.db_manager.execute_query("DELETE FROM VendorBills WHERE id = ?", (bill_id,), is_transaction_part=True)

            grn_id = current_bill['header'].get('goods_receipt_note_id')
            if grn_id:
                # Revert GRN status if it was marked 'Billed' solely due to this bill
                other_bills_exist = self.db_manager.execute_query(
                    "SELECT 1 FROM VendorBills WHERE goods_receipt_note_id = ? AND id != ? AND status != 'Cancelled' LIMIT 1",
                    (grn_id, bill_id), fetch_one=True, is_transaction_part=True 
                ) # Added is_transaction_part
                if not other_bills_exist:
                    self.db_manager.execute_query(
                        "UPDATE GoodsReceiptNotes SET status = 'Completed' WHERE id = ? AND status = 'Billed'",
                        (grn_id,), is_transaction_part=True
                    )
            
            self.db_manager.commit_transaction()
            # TODO: Update GRN/PO status via PurchaseIntegrationManager
            return True
        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Error deleting vendor bill {bill_id}: {e}")
            raise DatabaseError(f"حدث خطأ أثناء حذف الفاتورة: {e}")
            
    def cancel_vendor_bill(self, bill_id, user_id, cancellation_reason=""):
        """
        (النسخة الكاملة والنهائية)
        إلغاء فاتورة مورد، مع عكس كل الآثار المالية والمخزنية.
        """
        if not SessionManager.has_permission('purchases.bill.cancel'):
            raise PermissionError("ليس لديك صلاحية إلغاء الفواتير.")
        
        bill_details = self.get_vendor_bill_details(bill_id)
        if not bill_details: raise ValidationError("الفاتورة غير موجودة.")
        
        header = bill_details['header']
        items = bill_details['items']
        original_status = header['status']

        if original_status not in ['Draft', 'Approved']:
            raise WorkflowError(f"لا يمكن إلغاء فاتورة بحالة '{original_status}'.")

        try:
            self.db_manager.begin_transaction()
            
            if original_status == 'Approved':
                # 1. عكس القيد المحاسبي
                if header.get('journal_id'):
                    self.accounting_manager.reverse_journal_entry(header['journal_id'], user_id, is_transaction_part=True)

                # 2. عكس حركة المخزون (فقط للفواتير المباشرة)
                if header['bill_type'] == 'DirectPurchase':
                    for item in items:
                        item_master = self.get_item_details_for_po(item['item_id'])
                        if item_master and item_master['item_type'] == 'Stockable':
                            self.inventory_manager.record_inventory_transaction(
                                item_id=item['item_id'], warehouse_id=item['warehouse_id'], 
                                transaction_type='DirectPurchaseReversal', 
                                quantity_change=-float(item['quantity']), # عكس الكمية
                                unit_cost=item['unit_price'],
                                reference_document_id=bill_id, is_transaction_part=True
                            )
                
                # 3. عكس تحديث حالات الفوترة في المستندات المرتبطة
                self.update_billing_status_on_linked_docs(bill_id,user_id, is_cancellation=True, is_transaction_part=True)

            # 4. تحديث حالة الفاتورة إلى "ملغاة"
            self.db_manager.execute_query("UPDATE VendorBills SET status = 'Cancelled', updated_by_user_id = ? WHERE id = ?", (user_id, bill_id), is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            return True, "تم إلغاء الفاتورة وعكس آثارها بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            raise DatabaseError(f"فشل إلغاء الفاتورة: {e}")
        



    def update_approved_goods_receipt(self, grn_id: int, header_data: dict, items_data: list, user_id: int):
        """
        (النسخة الكاملة والمفصلة والمصححة)
        تحديث مستند استلام معتمد، مما يتضمن عكس القيود القديمة وإنشاء قيود جديدة.
        """
        self.db_manager.begin_transaction()
        try:
            original_grn = self.get_goods_receipt_details(grn_id)
            if not original_grn or original_grn['header']['status'] != 'Completed':
                raise WorkflowError("المستند غير موجود أو ليس في الحالة المعتمدة 'Completed'.")

            original_journal_id = original_grn['header'].get('journal_id')

            if original_journal_id:
                self.accounting_manager.reverse_journal_entry(original_journal_id, user_id, is_transaction_part=True)

            # --- بداية التصحيح 1: عكس حركة المخزون بالوحدة الأساسية ---
            for item in original_grn['items']:
                self.inventory_manager.record_inventory_transaction(
                    item_id=item['item_id'],
                    warehouse_id=original_grn['header']['warehouse_id'],
                    transaction_type='Receipt Reversal',
                    # استخدام 'quantity_received_in_base_unit' لأنه القيمة المخزنية الفعلية
                    quantity_change=-float(item['quantity_received_in_base_unit']),
                    unit_cost=float(item.get('unit_cost', 0.0)),
                    reference_document_type='GRN_Update',
                    reference_document_id=grn_id,
                    notes=f"عكس استلام لتحديث المستند {original_grn['header']['grn_number']}",
                    is_transaction_part=True
                )
            # --- نهاية التصحيح 1 ---

            update_header_sql = "UPDATE GoodsReceiptNotes SET notes = ?, updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ? WHERE id = ?"
            self.db_manager.execute_query(update_header_sql, (header_data.get('notes', ''), user_id, grn_id), is_transaction_part=True)
            
            self.db_manager.execute_query("DELETE FROM GoodsReceiptNoteItems WHERE goods_receipt_note_id = ?", (grn_id,), is_transaction_part=True)
            
            item_query = """
                INSERT INTO GoodsReceiptNoteItems (
                    goods_receipt_note_id, purchase_order_item_id, item_id, 
                    quantity_received_in_selected_unit, quantity_received_in_base_unit,
                    unit_of_measure_id, unit_cost, notes, description 
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            
            # --- بداية التصحيح 2: تسجيل حركات المخزون والبيانات الجديدة بالوحدة الأساسية ---
            for item_data in items_data:
                # تحويل الكمية الجديدة إلى الوحدة الأساسية قبل حفظها
                qty_selected = float(item_data.get('quantity_received', 0))
                uom_id = item_data.get('unit_of_measure_id')
                conversion_factor = self.item_manager.get_conversion_factor(item_data['item_id'], uom_id)
                qty_base = qty_selected * conversion_factor
                
                # تسجيل حركة المخزون الجديدة بالكمية الصحيحة (الوحدة الأساسية)
                self.inventory_manager.record_inventory_transaction(
                    item_id=item_data['item_id'],
                    warehouse_id=header_data['warehouse_id'],
                    transaction_type='Receipt',
                    quantity_change=qty_base,
                    unit_cost=float(item_data.get('unit_cost', 0.0)),
                    reference_document_type='GRN',
                    reference_document_id=grn_id,
                    notes=f"استلام محدّث للمستند {original_grn['header']['grn_number']}",
                    is_transaction_part=True
                )

                # إضافة البنود الجديدة المحدثة مع الكمية بالوحدتين
                self.db_manager.execute_query(item_query, (
                    grn_id, item_data.get('purchase_order_item_id'), item_data['item_id'], 
                    qty_selected, qty_base, # حفظ الكميتين
                    uom_id, item_data['unit_cost'], item_data['notes'], item_data['description']
                ), is_transaction_part=True)
            # --- نهاية التصحيح 2 ---

            new_journal_id = self.accounting_manager.post_grn_entry(grn_id, user_id, is_transaction_part=True)
            if not new_journal_id:
                raise DatabaseError("فشل في إنشاء القيد المحاسبي الجديد بعد التعديل.")
            
            self.db_manager.execute_query("UPDATE GoodsReceiptNotes SET journal_id = ? WHERE id = ?", (new_journal_id, grn_id), is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            return True, "تم تحديث المستند المعتمد والقيود المرتبطة به بنجاح."

        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise WorkflowError(f"فشل تحديث المستند المعتمد: '{e}'")

    def get_all_vendor_bills_summary(self, filters=None):
        query_parts = ["""
            SELECT 
                vb.id, vb.bill_number, vb.vendor_bill_number, 
                vb.bill_date, vb.due_date, vb.total_amount, c.currency_code, vb.status,
                vb.bill_type, po.po_number,
                -- <<< بداية التعديل: جلب اسم المستفيد >>>
                CASE
                    WHEN vb.payee_type = 'vendor' THEN v.full_name_company
                    WHEN vb.payee_type = 'customer' THEN cust.full_name_company
                    WHEN vb.payee_type = 'account' THEN coa.account_name
                    WHEN vb.payee_type = 'external' THEN vb.external_payee_name
                    ELSE 'غير محدد'
                END as payee_name,
                (SELECT GROUP_CONCAT(grn.grn_number, ', ') 
                 FROM VendorBillGRNLinks link
                 JOIN GoodsReceiptNotes grn ON link.goods_receipt_note_id = grn.id
                 WHERE link.vendor_bill_id = vb.id) as grn_numbers
            FROM VendorBills vb
            LEFT JOIN Vendors v ON vb.payee_id = v.id AND vb.payee_type = 'vendor'
            LEFT JOIN Customers cust ON vb.payee_id = cust.id AND vb.payee_type = 'customer'
            LEFT JOIN ChartOfAccounts coa ON vb.payee_id = coa.id AND vb.payee_type = 'account'
            JOIN Currencies c ON vb.currency_id = c.id
            LEFT JOIN PurchaseOrders po ON vb.purchase_order_id = po.id
            WHERE 1=1
        """]
        params = {}
        if filters:
            # --- تعديل الفلتر للبحث باسم المستفيد ---
            payee_name_like = filters.get('payee_name_like')
            if payee_name_like:
                query_parts.append("""
                    AND (v.full_name_company LIKE :payee_name_like OR
                         cust.full_name_company LIKE :payee_name_like OR
                         coa.account_name LIKE :payee_name_like OR
                         vb.external_payee_name LIKE :payee_name_like)
                """)
                params['payee_name_like'] = f"%{payee_name_like}%"
            # (باقي الفلاتر تبقى كما هي)
            if filters.get('status') and filters.get('status') != 'الكل':
                query_parts.append("AND vb.status = :status")
                params['status'] = filters['status']
            if filters.get('bill_type') and filters.get('bill_type') != 'الكل':
                query_parts.append("AND vb.bill_type = :bill_type")
                params['bill_type'] = filters['bill_type']
            if filters.get('from_date'):
                query_parts.append("AND vb.bill_date >= :from_date")
                params['from_date'] = filters['from_date']
            if filters.get('to_date'):
                query_parts.append("AND vb.bill_date <= :to_date")
                params['to_date'] = filters['to_date']
        
        query_parts.append("ORDER BY vb.bill_date DESC, vb.id DESC")
        final_query = " ".join(query_parts)
        
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []
    
    def get_vendor_bill_details(self, bill_id):
        
        if not bill_id: return None
        
        header_query = """
            SELECT 
                vb.*, c.currency_code, c.currency_name as currency_full_name,
                pt.name as payment_term_name,
                CASE
                    WHEN vb.payee_type = 'vendor' THEN v.full_name_company
                    WHEN vb.payee_type = 'customer' THEN cust.full_name_company
                    WHEN vb.payee_type = 'account' THEN coa.account_name
                    WHEN vb.payee_type = 'external' THEN vb.external_payee_name
                    ELSE 'non spécifié'
                END as payee_name,
                v.full_name_company as vendor_name -- pour la compatibilité
            FROM VendorBills vb
            LEFT JOIN Vendors v ON vb.payee_id = v.id AND vb.payee_type = 'vendor'
            LEFT JOIN Customers cust ON vb.payee_id = cust.id AND vb.payee_type = 'customer'
            LEFT JOIN ChartOfAccounts coa ON vb.payee_id = coa.id AND vb.payee_type = 'account'
            JOIN Currencies c ON vb.currency_id = c.id
            LEFT JOIN PaymentTerms pt ON vb.payment_term_id = pt.id
            WHERE vb.id = ?
        """
        header = self.db_manager.execute_query(header_query, (bill_id,), fetch_one=True)
        if not header: return None

        # --- DÉBUT DE LA MODIFICATION (Phase 2) : Mise à jour de la requête des articles ---
        items_query = """
            SELECT 
                vbi.id, vbi.vendor_bill_id, vbi.goods_receipt_note_item_id, vbi.item_id,
                vbi.description, vbi.unit_of_measure_id, vbi.discount_percentage, vbi.discount_amount,
                vbi.tax_rate, vbi.tax_amount, vbi.subtotal, vbi.total_line_amount, vbi.account_id,
                vbi.warehouse_id,
                -- Renommage et sélection explicite des champs clés
                vbi.quantity_in_selected_unit,
                vbi.quantity_in_base_unit,
                vbi.price_in_selected_unit,
                -- Jointures pour obtenir les noms
                i.item_code, i.name_ar as item_name, uom.name as unit_of_measure_name,
                coa.account_code as item_account_code, coa.account_name as item_account_name,
                w.name as warehouse_name
            FROM VendorBillItems vbi
            JOIN Items i ON vbi.item_id = i.id
            JOIN UnitOfMeasures uom ON vbi.unit_of_measure_id = uom.id
            JOIN ChartOfAccounts coa ON vbi.account_id = coa.id
            LEFT JOIN Warehouses w ON vbi.warehouse_id = w.id
            WHERE vbi.vendor_bill_id = ?
        """
        # --- FIN DE LA MODIFICATION ---
        items = self.db_manager.execute_query(items_query, (bill_id,), fetch_all=True)

        linked_grns_query = """
            SELECT grn.grn_number 
            FROM GoodsReceiptNotes grn
            JOIN VendorBillGRNLinks link ON grn.id = link.goods_receipt_note_id
            WHERE link.vendor_bill_id = ?
        """
        linked_grns = self.db_manager.execute_query(linked_grns_query, (bill_id,), fetch_all=True)
        
        header_dict = dict(header)
        if linked_grns:
            header_dict['grn_numbers_display'] = ', '.join([row['grn_number'] for row in linked_grns])
        else:
            header_dict['grn_numbers_display'] = 'Facture directe'
            
        return {'header': header_dict, 'items': [dict(item) for item in items] if items else []}


    def update_billing_status_on_linked_docs(self, bill_id, user_id, is_cancellation=False, is_transaction_part=False):
      
        # --- DÉBUT DE LA MODIFICATION (Phase 2) : Sélectionner la quantité de base ---
        bill_items = self.db_manager.execute_query(
            "SELECT goods_receipt_note_item_id, quantity_in_base_unit FROM VendorBillItems WHERE vendor_bill_id = ?",
            (bill_id,), fetch_all=True, is_transaction_part=is_transaction_part
        )
        # --- FIN DE LA MODIFICATION ---
        if not bill_items: return

        affected_grn_ids = set()
        affected_po_ids = set() # Ajout pour suivre les bons de commande affectés
        for item in bill_items:
            grn_item_id = item['goods_receipt_note_item_id']
            if not grn_item_id: continue
            
            # --- DÉBUT DE LA MODIFICATION (Phase 2) : Utiliser la quantité de base pour la mise à jour ---
            # La quantité facturée sur le document source doit toujours être suivie dans l'unité de base
            quantity_change = -float(item['quantity_in_base_unit']) if is_cancellation else float(item['quantity_in_base_unit'])
            # --- FIN DE LA MODIFICATION ---
            
            self.db_manager.execute_query(
                "UPDATE GoodsReceiptNoteItems SET billed_quantity = billed_quantity + ? WHERE id = ?",
                (quantity_change, grn_item_id), is_transaction_part=is_transaction_part
            )
            
            # Récupérer les informations pour mettre à jour les documents parents (GRN et PO)
            source_info = self.db_manager.execute_query(
                """SELECT gri.goods_receipt_note_id, po.id as purchase_order_id
                   FROM GoodsReceiptNoteItems gri
                   LEFT JOIN PurchaseOrderItems poi ON gri.purchase_order_item_id = poi.id
                   LEFT JOIN PurchaseOrders po ON poi.purchase_order_id = po.id
                   WHERE gri.id = ?""",
                (grn_item_id,), fetch_one=True, is_transaction_part=is_transaction_part
            )
            if source_info:
                if source_info['goods_receipt_note_id']:
                    affected_grn_ids.add(source_info['goods_receipt_note_id'])
                if source_info['purchase_order_id']:
                    affected_po_ids.add(source_info['purchase_order_id'])

        # Mettre à jour le statut de chaque GRN affecté
        for grn_id in affected_grn_ids:
            self.update_goods_receipt_billing_status(grn_id, user_id, is_transaction_part)
            
        # Mettre à jour le statut de facturation de chaque bon de commande affecté
        for po_id in affected_po_ids:
            self.update_purchase_order_billing_status(po_id, user_id, is_transaction_part)
    
    def get_items_from_grn_for_billing(self, grn_id):
        # Fetches GRN items and calculates remaining quantity to be billed.
        query = """
            SELECT gri.id as goods_receipt_note_item_id, gri.item_id, i.item_code, i.name_ar as item_name,
                   gri.description, gri.quantity_received, gri.unit_of_measure_id, uom.name as unit_of_measure_name,
                   gri.unit_cost as unit_price, -- Cost from GRN becomes price
                   gri.billed_quantity, -- Crucial for calculating remaining
                   i.inventory_account_id, i.expense_account_id, i.item_type,
                   gri.purchase_order_item_id -- To link back if needed
            FROM GoodsReceiptNoteItems gri
            JOIN Items i ON gri.item_id = i.id
            JOIN UnitOfMeasures uom ON gri.unit_of_measure_id = uom.id
            WHERE gri.goods_receipt_note_id = ? AND gri.quantity_received > gri.billed_quantity;
        """ # Filter for items that still have quantity to bill
        grn_items_raw = self.db_manager.execute_query(query, (grn_id,), fetch_all=True)
        billable_items = []
        if grn_items_raw:
            for item_data in grn_items_raw:
                item_dict = dict(item_data)
                remaining_qty = float(item_dict['quantity_received']) - float(item_dict.get('billed_quantity', 0.0))
                if remaining_qty > 0.0001: # Small tolerance
                    item_dict['quantity'] = remaining_qty # This is the quantity to be billed now
                    item_dict['account_id'] = self.get_default_account_for_item(item_dict['item_id'])
                    # Tax and discount might need to be fetched from linked PO item if GRN item doesn't store them
                    # For simplicity, assume they are 0 for now or handled in UI/copied from PO item if available.
                    item_dict['discount_percentage'] = 0.0 
                    item_dict['tax_rate'] = 0.0
                    billable_items.append(item_dict)
        return billable_items


    def get_items_from_po_for_billing(self, po_id):
        # Fetches PO items and calculates remaining quantity to be billed.
        query = """
            SELECT poi.id as purchase_order_item_id, poi.item_id, i.item_code, i.name_ar as item_name, 
                   poi.description, poi.quantity as quantity_ordered, poi.unit_of_measure_id, 
                   uom.name as unit_of_measure_name, poi.unit_price, poi.discount_percentage, poi.tax_rate,
                   poi.billed_quantity, -- Crucial for calculating remaining
                   i.inventory_account_id, i.expense_account_id, i.item_type
            FROM PurchaseOrderItems poi
            JOIN Items i ON poi.item_id = i.id
            JOIN UnitOfMeasures uom ON poi.unit_of_measure_id = uom.id
            WHERE poi.purchase_order_id = ? AND poi.quantity > poi.billed_quantity; 
        """ # Filter for items that still have quantity to bill
        po_items_raw = self.db_manager.execute_query(query, (po_id,), fetch_all=True)
        billable_items = []
        if po_items_raw:
            for item_data in po_items_raw:
                item_dict = dict(item_data)
                remaining_qty = float(item_dict['quantity_ordered']) - float(item_dict['billed_quantity'])
                if remaining_qty > 0.0001: # Small tolerance
                    item_dict['quantity'] = remaining_qty # This is the quantity to be billed now
                    # Determine default account (same logic as before)
                    item_dict['account_id'] = self.get_default_account_for_item(item_dict['item_id'])
                    billable_items.append(item_dict)
        return billable_items

    # --- Direct Purchase Methods (Adapting VendorBill methods) ---
    def get_all_direct_purchases(self): # From purchase_manager_vendor_bill.py
        query = """
            SELECT
                vb.id, vb.bill_number, vb.vendor_bill_number, 
                v.full_name_company AS vendor_name,
                vb.bill_date, vb.total_amount, vb.status,
                u.full_name AS created_by_user_name
            FROM VendorBills vb
            LEFT JOIN Vendors v ON vb.vendor_id = v.id
            LEFT JOIN Users u ON vb.created_by_user_id = u.id
            WHERE vb.bill_type = 'DirectPurchase'
            ORDER BY vb.bill_date DESC, vb.id DESC
        """
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_direct_purchase_details(self, bill_id): 
        details = self.get_vendor_bill_details(bill_id)
        if details and details['header'].get('bill_type') == 'DirectPurchase':
            return details
        return None 
   
   

    # --- Purchase Return Methods (Integrated from purchase_manager_return.py) ---
    def generate_purchase_return_number(self):
        """
        (معدلة) تولد رقم مرتجع مشتريات تسلسلي بسيط (مثال: PR-1, PR-2).
        """
        # الاعتماد على أعلى 'id' في الجدول هو الطريقة الأكثر ضمانًا للحصول على تسلسل صحيح.
        query = "SELECT MAX(id) FROM PurchaseReturns"
        last_id_row = self.db_manager.execute_query(query, fetch_one=True)
        
        last_id = 0
        if last_id_row and last_id_row[0] is not None:
            last_id = last_id_row[0]
            
        next_seq = last_id + 1
        return f"PR-{next_seq}"



    def add_purchase_return(self, header_data, items_data, user_id):
        if not SessionManager.has_permission('purchases.return.create'): 
            raise PermissionError("ليس لديك صلاحية إنشاء مرتجع مشتريات.")
        
        payee_type = header_data.get('payee_type')
        if not payee_type:
            raise ValidationError("يجب تحديد نوع المستفيد للمرتجع.")
        if payee_type in ['vendor', 'customer', 'account'] and not header_data.get('payee_id'):
            raise ValidationError(f"يجب تحديد المستفيد من نوع '{payee_type}'.")
        
        if not header_data.get('currency_id'): raise ValidationError("يجب تحديد العملة للمرتجع.")
        if not header_data.get('return_type'): raise ValidationError("يجب تحديد نوع المرتجع.")
        if not items_data: raise ValidationError("يجب إضافة بنود للمرتجع.")

        # Warehouse is now validated per-item, but we can take the first one for the header
        if items_data and 'warehouse_id' in items_data[0]:
            header_data['warehouse_id'] = items_data[0]['warehouse_id']
        else:
            raise ValidationError("بيانات البنود المرسلة لا تحتوي على مخزن.")

        self.db_manager.begin_transaction()
        try:
            return_number = self.generate_purchase_return_number()
            
            pr_header_sql = """
                INSERT INTO PurchaseReturns (
                    return_number, vendor_ref_number, 
                    payee_type, payee_id, external_payee_name, vendor_id, 
                    return_date, goods_receipt_note_id, vendor_bill_id, warehouse_id, currency_id, 
                    subtotal_amount, discount_amount, tax_amount, total_amount, 
                    return_type, status, reason, restock_items, 
                    created_by_user_id, created_at, updated_at
                ) VALUES (
                    :return_number, :vendor_ref_number,
                    :payee_type, :payee_id, :external_payee_name, :vendor_id,
                    :return_date, :goods_receipt_note_id, :vendor_bill_id, :warehouse_id, :currency_id, 
                    :subtotal_amount, :discount_amount, :tax_amount, :total_amount, 
                    :return_type, :status, :reason, :restock_items, 
                    :user_id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
            """
            
            full_reason = header_data.get('reason', ''); notes_text = header_data.get('notes', '')
            if notes_text:
                if full_reason: full_reason = f"{full_reason}\n\nملاحظات: {notes_text}"
                else: full_reason = notes_text
            
            header_params = {
                'return_number': return_number, 
                'vendor_ref_number': header_data.get('vendor_ref_number'), 
                'payee_type': header_data['payee_type'],
                'payee_id': header_data.get('payee_id'),
                'external_payee_name': header_data.get('external_payee_name'),
                'vendor_id': header_data.get('payee_id') if header_data.get('payee_type') == 'vendor' else None,
                'return_date': header_data['return_date'], 
                'goods_receipt_note_id': header_data.get('goods_receipt_note_id'), 
                'vendor_bill_id': header_data.get('vendor_bill_id'), 
                'warehouse_id': header_data['warehouse_id'],
                'currency_id': header_data['currency_id'], 
                'subtotal_amount': header_data.get('subtotal_amount', 0.0), 
                'discount_amount': header_data.get('discount_amount', 0.0), 
                'tax_amount': header_data.get('tax_amount', 0.0), 
                'total_amount': header_data.get('total_amount', 0.0), 
                'return_type': header_data['return_type'], 
                'status': 'Draft', 
                'reason': full_reason, 
                'restock_items': header_data.get('restock_items', 1), 
                'user_id': user_id
            }
            
            return_id = self.db_manager.execute_query(pr_header_sql, header_params, is_transaction_part=True)
            if not return_id: raise DatabaseError("فشل في إضافة رأس مرتجع المشتريات.")
                
            # ▼▼▼ بداية التعديل: تحديث استعلام الإدخال للبنود ▼▼▼
            pr_item_sql = """
                INSERT INTO PurchaseReturnItems (
                    purchase_return_id, item_id, warehouse_id, description, 
                    unit_of_measure_id, quantity_returned_in_selected_unit, price_in_selected_unit, 
                    quantity_returned_in_base_unit, discount_percentage, discount_amount, 
                    tax_rate, total_line_amount, vendor_bill_item_id, goods_receipt_note_item_id
                ) VALUES (
                    :purchase_return_id, :item_id, :warehouse_id, :description, 
                    :unit_of_measure_id, :quantity_returned_in_selected_unit, :price_in_selected_unit,
                    :quantity_returned_in_base_unit, :discount_percentage, :discount_amount, 
                    :tax_rate, :total_line_amount, :vendor_bill_item_id, :goods_receipt_note_item_id
                )
            """
            for item_row in items_data:
                # ▼▼▼ بداية التعديل: حساب الكمية بالوحدة الأساسية ▼▼▼
                qty_selected = float(item_row.get('quantity_returned_in_selected_unit', 0))
                uom_id = item_row.get('unit_of_measure_id')
                if not uom_id: raise ValidationError("وحدة القياس مفقودة لأحد البنود.")
                
                conversion_factor = self.item_manager.get_conversion_factor(item_row['item_id'], uom_id)
                qty_base = qty_selected * conversion_factor
                item_row['quantity_returned_in_base_unit'] = qty_base
                # ▲▲▲ نهاية التعديل ▲▲▲

                item_params_final = {**item_row, 'purchase_return_id': return_id}
                self.db_manager.execute_query(pr_item_sql, item_params_final, is_transaction_part=True)
            # ▲▲▲ نهاية التعديل ▲▲▲
                
            self.db_manager.commit_transaction()
            return return_id, return_number
        except Exception as e: 
            self.db_manager.rollback_transaction()
            traceback.print_exc() # For debugging
            raise DatabaseError(f"فشل في إضافة مرتجع المشتريات: {e}")
        
    def update_purchase_return(self, return_id, header_data, items_data, user_id):
        if not SessionManager.has_permission('purchases.return.edit'): 
            raise PermissionError("ليس لديك صلاحية تعديل مرتجع مشتريات.")
            
        current_return = self.get_purchase_return_details(return_id)
        if not current_return: raise ValidationError("مرتجع المشتريات غير موجود.")
        if current_return['header']['status'] != 'Draft': 
            raise WorkflowError("لا يمكن تعديل مرتجع ليس في حالة 'مسودة'.")
        
        if items_data and 'warehouse_id' in items_data[0]:
            header_data['warehouse_id'] = items_data[0]['warehouse_id']
        else:
            raise ValidationError("بيانات البنود المرسلة للتحديث لا تحتوي على مخزن.")

        self.db_manager.begin_transaction()
        try:
            pr_header_sql = """
                UPDATE PurchaseReturns SET 
                    vendor_ref_number = :vendor_ref_number, 
                    payee_type = :payee_type, payee_id = :payee_id, external_payee_name = :external_payee_name, vendor_id = :vendor_id, 
                    return_date = :return_date, 
                    goods_receipt_note_id = :goods_receipt_note_id, vendor_bill_id = :vendor_bill_id, 
                    warehouse_id = :warehouse_id, currency_id = :currency_id, subtotal_amount = :subtotal_amount, 
                    discount_amount = :discount_amount, tax_amount = :tax_amount, total_amount = :total_amount, 
                    return_type = :return_type, reason = :reason, restock_items = :restock_items, 
                    updated_at = CURRENT_TIMESTAMP, updated_by_user_id = :user_id 
                WHERE id = :return_id
            """
            
            full_reason = header_data.get('reason', ''); notes_text = header_data.get('notes', '')
            if notes_text:
                if full_reason: full_reason = f"{full_reason}\n\nملاحظات: {notes_text}"
                else: full_reason = notes_text
            
            header_params = {
                **header_data, 
                'reason': full_reason,
                'return_id': return_id, 
                'user_id': user_id,
                'vendor_id': header_data.get('payee_id') if header_data.get('payee_type') == 'vendor' else None
            }
            self.db_manager.execute_query(pr_header_sql, header_params, is_transaction_part=True)
            
            self.db_manager.execute_query("DELETE FROM PurchaseReturnItems WHERE purchase_return_id = ?", (return_id,), is_transaction_part=True)
            
            # ▼▼▼ بداية التعديل: تحديث استعلام الإدخال للبنود ▼▼▼
            pr_item_sql = """
                INSERT INTO PurchaseReturnItems (
                    purchase_return_id, item_id, warehouse_id, description, 
                    unit_of_measure_id, quantity_returned_in_selected_unit, price_in_selected_unit, 
                    quantity_returned_in_base_unit, discount_percentage, discount_amount, 
                    tax_rate, total_line_amount, vendor_bill_item_id, goods_receipt_note_item_id
                ) VALUES (
                    :purchase_return_id, :item_id, :warehouse_id, :description, 
                    :unit_of_measure_id, :quantity_returned_in_selected_unit, :price_in_selected_unit,
                    :quantity_returned_in_base_unit, :discount_percentage, :discount_amount, 
                    :tax_rate, :total_line_amount, :vendor_bill_item_id, :goods_receipt_note_item_id
                )
            """
            for item_row in items_data:
                # ▼▼▼ بداية التعديل: حساب الكمية بالوحدة الأساسية ▼▼▼
                qty_selected = float(item_row.get('quantity_returned_in_selected_unit', 0))
                uom_id = item_row.get('unit_of_measure_id')
                if not uom_id: raise ValidationError("وحدة القياس مفقودة لأحد البنود.")
                
                conversion_factor = self.item_manager.get_conversion_factor(item_row['item_id'], uom_id)
                qty_base = qty_selected * conversion_factor
                item_row['quantity_returned_in_base_unit'] = qty_base
                # ▲▲▲ نهاية التعديل ▲▲▲
                
                item_params_final = {**item_row, 'purchase_return_id': return_id}
                self.db_manager.execute_query(pr_item_sql, item_params_final, is_transaction_part=True)
            # ▲▲▲ نهاية التعديل ▲▲▲
                
            self.db_manager.commit_transaction()
            return True, "تم تحديث مرتجع المشتريات بنجاح."
        except Exception as e: 
            self.db_manager.rollback_transaction()
            traceback.print_exc() # For debugging
            raise DatabaseError(f"فشل في تحديث مرتجع المشتريات: {e}")



    def approve_purchase_return(self, return_id, user_id):
        if not SessionManager.has_permission('purchases.return.approve'):
            raise PermissionError("ليس لديك صلاحية اعتماد مرتجع المشتريات.")

        return_details = self.get_purchase_return_details(return_id)
        if not return_details: 
            raise ValidationError("مرتجع المشتريات غير موجود.")
        
        pr_header = return_details['header']
        pr_items = return_details['items']
        if pr_header['status'] != 'Draft':
            raise WorkflowError("لا يمكن اعتماد مرتجع ليس في حالة 'مسودة'.")

        self.db_manager.begin_transaction()
        try:
            # --- الخطوة 1: تجهيز وإنشاء القيد المحاسبي (لا تغيير جوهري هنا) ---
            journal_lines = []
            journal_desc = f"مرتجع مشتريات رقم: {pr_header['return_number']} للمستفيد: {pr_header.get('payee_name', '')}"
            
            debit_account_id = None; debit_desc = ""
            payee_type = pr_header.get('payee_type'); payee_id = pr_header.get('payee_id')

            if pr_header['return_type'] == 'grn_based':
                debit_account_id = self._get_system_account_id('GOODS_RECEIVED_NOT_INVOICED')
                debit_desc = "تخفيض قيمة بضاعة مستلمة لم تفوتر"
            else: 
                if payee_type == 'vendor':
                    vendor_info = self.db_manager.execute_query("SELECT ap_account_id FROM Vendors WHERE id = ?", (payee_id,), fetch_one=True, is_transaction_part=True)
                    debit_account_id = vendor_info['ap_account_id'] if vendor_info else self._get_system_account_id('ACCOUNTS_PAYABLE_CONTROL')
                    debit_desc = "تخفيض رصيد المورد مقابل مرتجع"
                elif payee_type == 'customer':
                    customer_info = self.db_manager.execute_query("SELECT ar_account_id FROM Customers WHERE id = ?", (payee_id,), fetch_one=True, is_transaction_part=True)
                    debit_account_id = customer_info['ar_account_id'] if customer_info else None
                    debit_desc = "إثبات رصيد دائن للعميل مقابل مرتجع"
                elif payee_type == 'account':
                    debit_account_id = payee_id; debit_desc = f"إثبات رصيد دائن للحساب مقابل مرتجع"
                else: 
                    debit_account_id = self._get_system_account_id('ACCOUNTS_PAYABLE_CONTROL'); debit_desc = "تخفيض رصيد الذمم الدائنة مقابل مرتجع"

            if not debit_account_id: raise DatabaseError("الحساب المدين للمرتجع غير محدد.")
            journal_lines.append({'account_id': debit_account_id, 'debit_amount': pr_header['total_amount'], 'credit_amount': 0, 'description': debit_desc})
            
            credit_totals_by_account = {}
            for item in pr_items:
                warehouse_id = item['warehouse_id']
                warehouse_info = self.db_manager.execute_query("SELECT chart_of_account_id FROM Warehouses WHERE id = ?", (warehouse_id,), fetch_one=True, is_transaction_part=True)
                if not warehouse_info or not warehouse_info['chart_of_account_id']:
                    raise DatabaseError(f"حساب المخزون غير مرتبط بالمخزن المحدد للبند '{item['item_name']}'.")
                credit_acc_id = warehouse_info['chart_of_account_id']
                item_subtotal_after_discount = float(item['total_line_amount']) - float(item.get('tax_amount', 0.0))
                credit_totals_by_account[credit_acc_id] = credit_totals_by_account.get(credit_acc_id, 0) + item_subtotal_after_discount

            for acc_id, total_value in credit_totals_by_account.items():
                 journal_lines.append({'account_id': acc_id, 'debit_amount': 0, 'credit_amount': total_value, 'description': "مرتجع بضاعة من المخزن"})

            if float(pr_header.get('tax_amount', 0.0)) > 0:
                vat_return_acc_id = self._get_system_account_id('VAT_PURCHASES_RETURN_ACCOUNT')
                if not vat_return_acc_id: raise DatabaseError("حساب ضريبة مرتجع المشتريات غير محدد.")
                journal_lines.append({'account_id': vat_return_acc_id, 'debit_amount': 0, 'credit_amount': pr_header['tax_amount'], 'description': "ضريبة مرتجع مشتريات"})
            
            journal_id = self.accounting_manager.create_journal_entry(
                journal_date=pr_header['return_date'], description=journal_desc, lines_data=journal_lines,
                user_id=user_id, source_doc_type='PurchaseReturn', source_doc_id=return_id, is_transaction_part=True
            )
            if not journal_id: raise DatabaseError("فشل إنشاء القيد المحاسبي للمرتجع.")

            # --- الخطوة 2: تحديث المخزون (التعديل الأهم) ---
            if pr_header.get('restock_items', 1):
                for item in pr_items:
                    # ▼▼▼ بداية التعديل: استخدام الكمية بالوحدة الأساسية ▼▼▼
                    qty_base_to_return = float(item.get('quantity_returned_in_base_unit', 0))
                    if qty_base_to_return <= 0: continue # Skip if base quantity is zero

                    # حساب تكلفة الوحدة الأساسية بدقة
                    total_line_value = float(item.get('total_line_amount', 0.0))
                    base_unit_cost = (total_line_value / qty_base_to_return) if qty_base_to_return > 0 else 0
                    
                    self.inventory_manager.record_inventory_transaction(
                        item_id=item['item_id'], 
                        warehouse_id=item['warehouse_id'], 
                        transaction_type='Purchase Return',
                        quantity_change=-qty_base_to_return, # <-- الأهم: استخدام الكمية الأساسية
                        unit_cost=base_unit_cost, # <-- استخدام تكلفة الوحدة الأساسية
                        reference_document_type='PurchaseReturn', 
                        reference_document_id=return_id,
                        transaction_date=pr_header['return_date'], 
                        notes=f"إرجاع للمورد من مرتجع رقم: {pr_header['return_number']}",
                        is_transaction_part=True)
                    # ▲▲▲ نهاية التعديل ▲▲▲

            # --- الخطوة 3: تحديث المستندات المصدر (لا تغيير جوهري هنا، لكن يعتمد على الخطوة 4) ---
            affected_grn_ids = set()
            for item in pr_items:
                source_table, source_item_id, qty_field, returned_qty_base = None, None, None, None
                
                returned_qty_base = float(item.get('quantity_returned_in_base_unit', 0))
                
                if pr_header['return_type'] == 'grn_based' and item.get('goods_receipt_note_item_id'):
                    source_table, source_item_id, qty_field = 'GoodsReceiptNoteItems', item['goods_receipt_note_item_id'], 'quantity_received_in_base_unit'
                    grn_id = pr_header.get('goods_receipt_note_id'); 
                    if grn_id: affected_grn_ids.add(grn_id)
                elif pr_header['return_type'] == 'bill_based' and item.get('vendor_bill_item_id'):
                    source_table, source_item_id, qty_field = 'VendorBillItems', item['vendor_bill_item_id'], 'quantity_in_base_unit'
                
                if source_table and source_item_id and returned_qty_base > 0:
                    update_qty_sql = f"UPDATE {source_table} SET returned_quantity = returned_quantity + ? WHERE id = ?"
                    self.db_manager.execute_query(update_qty_sql, (returned_qty_base, source_item_id), is_transaction_part=True)
                    self._update_source_item_return_status(source_table, source_item_id, qty_field, is_transaction_part=True)
            
            for grn_id in affected_grn_ids:
                self._update_grn_header_status_after_change(grn_id, is_transaction_part=True)

            # --- الخطوة 4: تحديث رأس المرتجع وتأكيد العملية ---
            update_pr_sql = "UPDATE PurchaseReturns SET status = 'Approved', journal_entry_id = ?, approved_by_user_id = ?, approval_date = CURRENT_TIMESTAMP WHERE id = ?"
            self.db_manager.execute_query(update_pr_sql, (journal_id, user_id, return_id), is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            return True, "تم اعتماد مرتجع المشتريات بنجاح.", None
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise WorkflowError(f"حدث خطأ أثناء اعتماد مرتجع المشتريات: {e}")
        
    def _update_grn_header_status_after_change(self, grn_id, is_transaction_part=False):
        if not grn_id: return

        # ▼▼▼ بداية التعديل: استخدام حقول الكميات بالوحدة الأساسية ▼▼▼
        query = """
            SELECT 
                SUM(quantity_received_in_base_unit) as total_received,
                SUM(billed_quantity) as total_billed,
                SUM(returned_quantity) as total_returned
            FROM GoodsReceiptNoteItems
            WHERE goods_receipt_note_id = ?
        """
        # ▲▲▲ نهاية التعديل ▲▲▲
        stats = self.db_manager.execute_query(query, (grn_id,), fetch_one=True, is_transaction_part=is_transaction_part)
        
        if not stats: return

        total_received = stats['total_received'] or 0
        total_billed = stats['total_billed'] or 0
        total_returned = stats['total_returned'] or 0
        
        net_quantity = total_received - total_returned
        
        new_status = 'Completed' 
        if total_returned > 0:
            new_status = 'Partially Returned'
        
        # إذا كانت الكمية الصافية (المستلمة - المرتجعة) أقل من أو تساوي الكمية المفوترة
        if net_quantity <= total_billed and net_quantity > 0:
            new_status = 'Billed'
        # إذا تمت إعادة كل البضاعة
        elif net_quantity <= 0.001:
             new_status = 'Fully Returned' # يمكنك إضافة هذه الحالة إذا أردت

        self.db_manager.execute_query(
            "UPDATE GoodsReceiptNotes SET status = ? WHERE id = ?",
            (new_status, grn_id),
            is_transaction_part=is_transaction_part
        )

    def _update_source_item_return_status(self, table_name, item_id, original_qty_field, is_transaction_part=False):
        """
        (دالة مساعدة ضرورية)
        تحدث حالة الإرجاع لبند في مستند مصدر (استلام أو فاتورة).
        """
        query = f"SELECT {original_qty_field}, returned_quantity FROM {table_name} WHERE id = ?"
        item_stats = self.db_manager.execute_query(query, (item_id,), fetch_one=True, is_transaction_part=is_transaction_part)
        
        if not item_stats:
            return

        original_qty = float(item_stats[0])
        returned_qty = float(item_stats[1])
        new_status = 'Not Returned'

        if returned_qty > 0.001:
            if original_qty - returned_qty < 0.001:
                new_status = 'Fully Returned'
            else:
                new_status = 'Partially Returned'
        
        update_query = f"UPDATE {table_name} SET return_status = ? WHERE id = ?"
        self.db_manager.execute_query(update_query, (new_status, item_id), is_transaction_part=is_transaction_part)
        

            
    def cancel_purchase_return(self, return_id, user_id, cancellation_reason=""):
        if not SessionManager.has_permission('purchases.return.cancel'):
            raise PermissionError("ليس لديك صلاحية إلغاء مرتجع المشتريات.")

        pr_details = self.get_purchase_return_details(return_id)
        if not pr_details: raise ValidationError("مرتجع المشتريات غير موجود.")
        
        pr_header = pr_details['header']
        pr_items = pr_details['items']
        original_status = pr_header['status']
        return_number = pr_header['return_number']

        if original_status not in ['Draft', 'Approved']:
            raise WorkflowError(f"لا يمكن إلغاء مرتجع بحالة '{original_status}'.")
        
        self.db_manager.begin_transaction()
        try:
            if original_status == 'Approved':
                # 1. Reverse Journal Entry
                if pr_header.get('journal_entry_id'):
                    self.accounting_manager.reverse_journal_entry(pr_header['journal_entry_id'], user_id, is_transaction_part=True)
                
                # 2. Reverse Inventory transactions if items were restocked
                # ▼▼▼ بداية التعديل: عكس حركة المخزون بالوحدة الأساسية ▼▼▼
                if pr_header.get('restock_items', 1):
                    for item in pr_items:
                        qty_base_to_restore = float(item.get('quantity_returned_in_base_unit', 0))
                        if qty_base_to_restore <= 0: continue
                        
                        total_line_value = float(item.get('total_line_amount', 0.0))
                        base_unit_cost = (total_line_value / qty_base_to_restore) if qty_base_to_restore > 0 else 0

                        self.inventory_manager.record_inventory_transaction(
                            item_id=item['item_id'], warehouse_id=item['warehouse_id'],
                            transaction_type='Purchase Return Reversal',
                            quantity_change=qty_base_to_restore, # <-- عكس الإشارة (إضافة للمخزون)
                            unit_cost=base_unit_cost,
                            reference_document_type='PurchaseReturn_Cancel',
                            reference_document_id=return_id,
                            transaction_date=datetime.now().strftime('%Y-%m-%d'),
                            notes=f"إلغاء المرتجع رقم: {return_number}",
                            is_transaction_part=True)
                # ▲▲▲ نهاية التعديل ▲▲▲
                
                # 3. Reverse the returned quantity on the source documents
                # ▼▼▼ بداية التعديل: عكس تحديث الكميات المرتجعة على المصدر ▼▼▼
                affected_grn_ids = set()
                for item in pr_items:
                    source_table, source_item_id, returned_qty_base = None, None, None
                    returned_qty_base = float(item.get('quantity_returned_in_base_unit', 0))

                    if pr_header['return_type'] == 'grn_based' and item.get('goods_receipt_note_item_id'):
                        source_table, source_item_id = 'GoodsReceiptNoteItems', item.get('goods_receipt_note_item_id')
                        grn_id = pr_header.get('goods_receipt_note_id'); 
                        if grn_id: affected_grn_ids.add(grn_id)
                    elif pr_header['return_type'] == 'bill_based' and item.get('vendor_bill_item_id'):
                        source_table, source_item_id = 'VendorBillItems', item.get('vendor_bill_item_id')

                    if source_table and source_item_id and returned_qty_base > 0:
                        # إنقاص الكمية المرتجعة من سجل المصدر
                        update_sql = f"UPDATE {source_table} SET returned_quantity = returned_quantity - ? WHERE id = ?"
                        self.db_manager.execute_query(update_sql, (returned_qty_base, source_item_id), is_transaction_part=True)
                
                # إعادة تقييم حالة مستندات الاستلام المتأثرة
                for grn_id in affected_grn_ids:
                    self._update_grn_header_status_after_change(grn_id, is_transaction_part=True)
                # ▲▲▲ نهاية التعديل ▲▲▲

            # 4. Update the PurchaseReturn header to 'Cancelled'
            update_pr_sql = """
            UPDATE PurchaseReturns SET
                status = 'Cancelled', cancelled_by_user_id = ?, cancellation_date = CURRENT_TIMESTAMP,
                cancellation_reason = ?, updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ?
            WHERE id = ?
            """
            self.db_manager.execute_query(update_pr_sql, (user_id, cancellation_reason, user_id, return_id), is_transaction_part=True)

            self.db_manager.commit_transaction()
            updated_details = self.get_purchase_return_details(return_id)
            return True, f"تم إلغاء مرتجع المشتريات رقم {return_number} بنجاح.", updated_details.get('header') if updated_details else None
        except Exception as e:
            self.db_manager.rollback_transaction()
            traceback.print_exc()
            raise WorkflowError(f"حدث خطأ أثناء إلغاء مرتجع المشتريات: {e}")


    def get_grns_for_return(self):
        """
        [جديد] يجلب فقط مستندات الاستلام التي يمكن إنشاء مرتجع منها.
        الشروط: الحالة 'Completed' أو 'Partially Returned' وأن تحتوي على كميات لم يتم إرجاعها بالكامل.
        """
        query = """
            SELECT DISTINCT
                grn.id, grn.grn_number, grn.receipt_date, grn.status,
                w.name as warehouse_name, po.po_number,
                CASE
                    WHEN grn.payee_type = 'vendor' THEN v.full_name_company
                    ELSE grn.external_payee_name
                END as payee_name
            FROM GoodsReceiptNotes grn
            JOIN Warehouses w ON grn.warehouse_id = w.id
            LEFT JOIN PurchaseOrders po ON grn.purchase_order_id = po.id
            LEFT JOIN Vendors v ON grn.payee_id = v.id AND grn.payee_type = 'vendor'
            WHERE grn.status IN ('Completed', 'Partially Returned')
            AND EXISTS (
                SELECT 1 FROM GoodsReceiptNoteItems gri 
                WHERE gri.goods_receipt_note_id = grn.id 
                AND (gri.quantity_received_in_base_unit - gri.returned_quantity) > 0.001
            )
            ORDER BY grn.receipt_date DESC;
        """
        grns = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in grns] if grns else []

    def get_bills_for_return(self):
        """
        [جديد] يجلب فقط فواتير الموردين التي يمكن إنشاء مرتجع منها.
        الشروط: الحالة 'Approved', 'Paid', 'Partially Paid' وأن تحتوي على كميات لم يتم إرجاعها بالكامل.
        """
        query = """
            SELECT DISTINCT
                vb.id, vb.bill_number, vb.vendor_bill_number, vb.bill_date, vb.status,
                vb.total_amount, vb.bill_type,
                CASE
                    WHEN vb.payee_type = 'vendor' THEN v.full_name_company
                    ELSE vb.external_payee_name
                END as payee_name
            FROM VendorBills vb
            LEFT JOIN Vendors v ON vb.payee_id = v.id AND vb.payee_type = 'vendor'
            WHERE vb.status IN ('Approved', 'Paid', 'Partially Paid')
            AND EXISTS (
                SELECT 1 FROM VendorBillItems vbi
                WHERE vbi.vendor_bill_id = vb.id
                AND (vbi.quantity_in_base_unit - vbi.returned_quantity) > 0.001
            )
            ORDER BY vb.bill_date DESC;
        """
        bills = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in bills] if bills else []
        
    def get_all_purchase_returns_summary(self, filters=None): # Renamed from get_all_purchase_returns
        query = """
            SELECT pr.id, pr.return_number, pr.return_date, v.full_name_company as vendor_name,
                   pr.total_amount, c.currency_code, pr.status
            FROM PurchaseReturns pr
            LEFT JOIN Vendors v ON pr.vendor_id = v.id
            LEFT JOIN Currencies c ON pr.currency_id = c.id
            ORDER BY pr.return_date DESC, pr.id DESC
        """
        # Add filtering logic if filters are provided
        return self.db_manager.execute_query(query, fetch_all=True)


    def get_purchase_return_details(self, return_id):
        header_query = """
            SELECT pr.*, 
                c.currency_code, w.name as warehouse_name,
                grn.grn_number, vb.bill_number as vendor_bill_number_ref,
                u_created.username as created_by_username,
                u_approved.username as approved_by_username,
                u_cancelled.username as cancelled_by_username,
                CASE
                    WHEN pr.payee_type = 'vendor' THEN v.full_name_company
                    WHEN pr.payee_type = 'customer' THEN cust.full_name_company
                    WHEN pr.payee_type = 'account' THEN coa.account_name
                    WHEN pr.payee_type = 'external' THEN pr.external_payee_name
                    ELSE 'غير محدد'
                END as payee_name,
                v.full_name_company as vendor_name
            FROM PurchaseReturns pr
            LEFT JOIN Vendors v ON pr.payee_id = v.id AND pr.payee_type = 'vendor'
            LEFT JOIN Customers cust ON pr.payee_id = cust.id AND pr.payee_type = 'customer'
            LEFT JOIN ChartOfAccounts coa ON pr.payee_id = coa.id AND pr.payee_type = 'account'
            LEFT JOIN Currencies c ON pr.currency_id = c.id
            LEFT JOIN Warehouses w ON pr.warehouse_id = w.id
            LEFT JOIN GoodsReceiptNotes grn ON pr.goods_receipt_note_id = grn.id
            LEFT JOIN VendorBills vb ON pr.vendor_bill_id = vb.id
            LEFT JOIN Users u_created ON pr.created_by_user_id = u_created.id
            LEFT JOIN Users u_approved ON pr.approved_by_user_id = u_approved.id
            LEFT JOIN Users u_cancelled ON pr.cancelled_by_user_id = u_cancelled.id
            WHERE pr.id = ?
        """
        header = self.db_manager.execute_query(header_query, (return_id,), fetch_one=True)
        if not header: return None

        # ▼▼▼ بداية التعديل: تحديث استعلام البنود لجلب حقول الوحدات الجديدة ▼▼▼
        items_query = """
            SELECT 
                pri.*, 
                i.item_code, i.name_ar as item_name,
                uom.name as unit_of_measure_name,
                w.name as warehouse_name
            FROM PurchaseReturnItems pri
            JOIN Items i ON pri.item_id = i.id
            JOIN UnitOfMeasures uom ON pri.unit_of_measure_id = uom.id
            LEFT JOIN Warehouses w ON pri.warehouse_id = w.id
            WHERE pri.purchase_return_id = ?
        """
        # ▲▲▲ نهاية التعديل ▲▲▲
        items = self.db_manager.execute_query(items_query, (return_id,), fetch_all=True)
        return {
            'header': dict(header) if header else None,
            'items': [dict(item) for item in items] if items else []
        }

    def get_purchase_returns_for_report(self, filters=None):
        """
        (النسخة الكاملة والمصححة)
        تجلب ملخص مرتجعات المشتريات مع دعم كامل لنظام المستفيد والفلترة الديناميكية.
        """
        query_parts = ["""
            SELECT 
                pr.id, pr.return_number, pr.vendor_ref_number, pr.return_date,
                pr.total_amount, c.currency_code, pr.status, pr.return_type,
                w.name as warehouse_name,
                -- --- بداية التعديل: استخدام CASE لجلب اسم المستفيد الصحيح ---
                CASE
                    WHEN pr.payee_type = 'vendor' THEN v.full_name_company
                    WHEN pr.payee_type = 'customer' THEN cust.full_name_company
                    WHEN pr.payee_type = 'account' THEN coa.account_name
                    WHEN pr.payee_type = 'external' THEN pr.external_payee_name
                    ELSE 'غير محدد'
                END as payee_name
                -- --- نهاية التعديل ---
            FROM PurchaseReturns pr
            -- --- بداية التعديل: إضافة JOINs اللازمة لجلب الأسماء ---
            LEFT JOIN Vendors v ON pr.payee_id = v.id AND pr.payee_type = 'vendor'
            LEFT JOIN Customers cust ON pr.payee_id = cust.id AND pr.payee_type = 'customer'
            LEFT JOIN ChartOfAccounts coa ON pr.payee_id = coa.id AND pr.payee_type = 'account'
            -- --- نهاية التعديل ---
            LEFT JOIN Warehouses w ON pr.warehouse_id = w.id
            LEFT JOIN Currencies c ON pr.currency_id = c.id
            WHERE 1=1
        """]
        params = {}

        if filters:
            payee_name_like = filters.get('payee_name_like')
            if payee_name_like and payee_name_like.strip():
                query_parts.append("""
                    AND (v.full_name_company LIKE :payee_name_like OR
                         cust.full_name_company LIKE :payee_name_like OR
                         coa.account_name LIKE :payee_name_like OR
                         pr.external_payee_name LIKE :payee_name_like)
                """)
                params['payee_name_like'] = f"%{payee_name_like}%"

            status = filters.get('status')
            if status and status != 'الكل':
                query_parts.append("AND pr.status = :status")
                params['status'] = status

        query_parts.append("ORDER BY pr.return_date DESC, pr.id DESC")
        final_query = " ".join(query_parts)
        
        results = self.db_manager.execute_query(final_query, params, fetch_all=True)
        return [dict(row) for row in results] if results else []

    # --- Helper methods for Accounting and Vendor Balance (Placeholders/Simplified) ---
    def _get_system_account_id(self, account_key_name):
        coa_map = { 'VAT_PURCHASES_ACCOUNT': '115000', 'GOODS_RECEIVED_NOT_INVOICED':'210501','PURCHASE_DISCOUNT_ACCOUNT': '490001', 'ACCOUNTS_PAYABLE_CONTROL': '211000','ACCOUNTS_PAYABLE_FOREIGN': '211002', 'PURCHASE_RETURNS_ACCOUNT': '515000', 'GENERAL_PURCHASE_EXPENSE': '510101', 'VAT_PURCHASES_RETURN_ACCOUNT': '115000', 'INVENTORY_ACCOUNT': '113000'}
        acc_code = coa_map.get(account_key_name)
        if acc_code:
            acc = self.db_manager.execute_query("SELECT id FROM ChartOfAccounts WHERE account_code = ?", (acc_code,), fetch_one=True)
            return acc['id'] if acc else None
        return None
    
    def get_foreign_ap_account_id(self):
        """
        (دالة جديدة)
        تجلب الـ ID الخاص بحساب الموردين الخارجيين الرئيسي من إعدادات النظام.
        """
        return self._get_system_account_id('ACCOUNTS_PAYABLE_FOREIGN')
        
    
   


    
    def _update_vendor_balance(self, vendor_id, amount_change, transaction_date, transaction_type, reference_id, reference_number_or_desc, is_transaction_part=False):
        # (Implementation as previously provided)
        vt_sql = "INSERT INTO VendorTransactions (vendor_id, transaction_date, transaction_type, reference_id, reference_type, amount, description, created_by_user_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
        ref_type_map = { 'bill': 'VendorBill', 'credit_note': 'PurchaseReturn', 'payment': 'PaymentVoucher' }
        ref_type = ref_type_map.get(transaction_type, transaction_type.capitalize())
        desc = f"{transaction_type.replace('_',' ').capitalize()} No: {reference_number_or_desc}"
        current_user_id = SessionManager.get_current_user_id()
        self.db_manager.execute_query(vt_sql, (vendor_id, transaction_date, transaction_type, reference_id, ref_type, amount_change, desc, current_user_id), is_transaction_part=is_transaction_part)
        print(f"Vendor Balance Recalculation Placeholder for vendor {vendor_id}.")

  
    def _recalculate_and_update_vendor_master_balance(self, vendor_id, is_transaction_part=False):
        # This should be called carefully, preferably within the same transaction as the vendor_transaction insert.
        sum_query = "SELECT SUM(amount) FROM VendorTransactions WHERE vendor_id = ?"
        balance_result = self.db_manager.execute_query(sum_query, (vendor_id,), fetch_one=True, is_transaction_part=is_transaction_part)
        new_balance = balance_result[0] if balance_result and balance_result[0] is not None else 0.0
        
        update_vendor_sql = "UPDATE Vendors SET current_balance = ? WHERE id = ?"
        self.db_manager.execute_query(update_vendor_sql, (new_balance, vendor_id), is_transaction_part=is_transaction_part)
        print(f"Vendor master balance for ID {vendor_id} updated to: {new_balance}")



    def _reverse_vendor_transaction(self, vendor_id, original_transaction_type, original_reference_id, user_id, is_transaction_part=False):
        # Find the original transaction
        original_tx = self.db_manager.execute_query(
            "SELECT * FROM VendorTransactions WHERE vendor_id = ? AND transaction_type = ? AND reference_id = ? AND is_reversed = 0",
            (vendor_id, original_transaction_type, original_reference_id),
            fetch_one=True, is_transaction_part=True
        )
        if original_tx:
            reversal_amount = -original_tx['amount'] # Reverse the amount
            reversal_type = f"{original_transaction_type}_reversal"
            reversal_desc = f"عكس الحركة: {original_tx['description']}"
            
            # Insert reversal transaction
            reversal_vt_sql = """
            INSERT INTO VendorTransactions (vendor_id, transaction_date, transaction_type, reference_id, reference_type, amount, description, reversed_transaction_id)
            VALUES (?, CURRENT_DATE, ?, ?, ?, ?, ?, ?)
            """
            reversed_tx_id = self.db_manager.execute_query(reversal_vt_sql, (
                vendor_id, reversal_type, original_reference_id, original_tx['reference_type'], 
                reversal_amount, reversal_desc, original_tx['id']
            ), is_transaction_part=is_transaction_part)

            # Mark original transaction as reversed
            mark_reversed_sql = "UPDATE VendorTransactions SET is_reversed = 1, reversed_transaction_id = ? WHERE id = ?"
            self.db_manager.execute_query(mark_reversed_sql, (reversed_tx_id, original_tx['id']), is_transaction_part=is_transaction_part)
            
            # Update vendor balance (effectively by adding reversal_amount)
            # update_vendor_sql = "UPDATE Vendors SET current_balance = current_balance + ? WHERE id = ?"
            # self.db_manager.execute_query(update_vendor_sql, (reversal_amount, vendor_id), is_transaction_part=is_transaction_part)
            print(f"Vendor Balance Placeholder: Transaction {original_tx['id']} for vendor {vendor_id} reversed.")
        else:
            print(f"Warning: No unreversed transaction found to reverse for vendor {vendor_id}, type {original_transaction_type}, ref {original_reference_id}")


    def _create_placeholder_credit_note(self, return_id, pr_header, user_id, is_transaction_part=False):
        cn_number = f"CN-FROM-PR-{pr_header['return_number']}"; cn_sql = "INSERT OR IGNORE INTO VendorCreditNotes (credit_note_number, vendor_id, credit_date, purchase_return_id, amount, description, status, created_by_user_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
        # FIX: Remove the unexpected keyword argument
        credit_note_id = self.db_manager.execute_query(cn_sql, (cn_number, pr_header['vendor_id'], pr_header['return_date'], return_id, pr_header['total_amount'], f"إشعار دائن لمرتجع رقم {pr_header['return_number']}", 'Approved', user_id), is_transaction_part=is_transaction_part)
        if not credit_note_id:
            existing_cn = self.db_manager.execute_query("SELECT id FROM VendorCreditNotes WHERE purchase_return_id = ?", (return_id,), fetch_one=True, is_transaction_part=is_transaction_part)
            credit_note_id = existing_cn['id'] if existing_cn else None
        return credit_note_id

    def _cancel_placeholder_credit_note(self, credit_note_id, user_id, is_transaction_part=False):
        # (Implementation as previously provided)
        cn_sql = "UPDATE VendorCreditNotes SET status = 'Cancelled', updated_by_user_id = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
        self.db_manager.execute_query(cn_sql, (user_id, credit_note_id,), is_transaction_part=is_transaction_part)
        print(f"Placeholder: Vendor Credit Note {credit_note_id} cancelled.")
        

    def get_purchase_analytics(self, filter_data: dict = None):
        """
        (النسخة المصححة والكاملة)
        تجلب بيانات مجمعة لتحليلات المشتريات، مع دعم كامل لنظام المستفيد.
        """
        analytics_results = {'by_vendor': [], 'by_item': [], 'by_month': []}
        date_conditions = []
        params = {}
        
        status_filter = "vb.status IN ('Approved', 'Paid', 'Partially Paid')"

        if filter_data:
            start_date = filter_data.get('start_date')
            end_date = filter_data.get('end_date')
            if start_date:
                date_conditions.append("vb.bill_date >= :start_date")
                params['start_date'] = start_date
            if end_date:
                date_conditions.append("vb.bill_date <= :end_date")
                params['end_date'] = end_date
        
        date_filter_clause = (" AND " + " AND ".join(date_conditions)) if date_conditions else ""

        # --- بداية التعديل: تحديث استعلام التحليل حسب المستفيد ---
        vendor_analytics_query = f"""
            SELECT 
                CASE
                    WHEN vb.payee_type = 'vendor' THEN v.full_name_company
                    WHEN vb.payee_type = 'customer' THEN cust.full_name_company
                    WHEN vb.payee_type = 'account' THEN coa.account_name
                    WHEN vb.payee_type = 'external' THEN vb.external_payee_name
                    ELSE 'غير محدد'
                END as payee_name, 
                SUM(vb.total_amount) AS total_amount
            FROM VendorBills vb
            LEFT JOIN Vendors v ON vb.payee_id = v.id AND vb.payee_type = 'vendor'
            LEFT JOIN Customers cust ON vb.payee_id = cust.id AND vb.payee_type = 'customer'
            LEFT JOIN ChartOfAccounts coa ON vb.payee_id = coa.id AND vb.payee_type = 'account'
            WHERE {status_filter} {date_filter_clause}
            GROUP BY payee_name ORDER BY total_amount DESC LIMIT 10
        """
        # --- نهاية التعديل ---
        vendor_results = self.db_manager.execute_query(vendor_analytics_query, params, fetch_all=True)
        analytics_results['by_vendor'] = [dict(row) for row in vendor_results] if vendor_results else []

        # (باقي أجزاء الدالة تبقى كما هي)
        item_analytics_query = f"""
            SELECT i.name_ar AS item_name, SUM(vbi.quantity_in_base_unit) as total_quantity, SUM(vbi.total_line_amount) AS total_amount
            FROM VendorBillItems vbi
            JOIN Items i ON vbi.item_id = i.id
            JOIN VendorBills vb ON vbi.vendor_bill_id = vb.id
            WHERE {status_filter} {date_filter_clause}
            GROUP BY i.name_ar ORDER BY total_amount DESC LIMIT 10
        """
        item_results = self.db_manager.execute_query(item_analytics_query, params, fetch_all=True)
        analytics_results['by_item'] = [dict(row) for row in item_results] if item_results else []

        month_analytics_query = f"""
            SELECT STRFTIME('%Y-%m', vb.bill_date) AS month, SUM(vb.total_amount) AS total_amount
            FROM VendorBills vb
            WHERE {status_filter} {date_filter_clause}
            GROUP BY month ORDER BY month ASC LIMIT 12
        """
        month_results = self.db_manager.execute_query(month_analytics_query, params, fetch_all=True)
        analytics_results['by_month'] = [dict(row) for row in month_results] if month_results else []
        
        return analytics_results
    
    def get_total_purchases_today(self) -> float:
        today_date_str = date.today().strftime('%Y-%m-%d')
        query = """
            SELECT SUM(total_amount) 
            FROM VendorBills 
            WHERE DATE(bill_date) = ? 
            AND status IN ('Approved', 'Paid'); 
        """ # Changed to VendorBills as it's more representative of actual purchase cost
        result = self.db_manager.execute_query(query, (today_date_str,), fetch_one=True)
        return float(result[0]) if result and result[0] is not None else 0.0
        
    # Methods for PurchaseIntegrationManager (review if they are still needed or handled by specific get_details)
    def get_purchase_order_by_id(self, po_id): # Used by integration manager
        # This is a simplified version, get_purchase_order_details returns more
        query = "SELECT * FROM PurchaseOrders WHERE id = ?"
        po = self.db_manager.execute_query(query, (po_id,), fetch_one=True)
        return dict(po) if po else None

    def get_goods_receipt_by_id(self, grn_id): # Used by integration manager
        query = "SELECT * FROM GoodsReceiptNotes WHERE id = ?"
        grn = self.db_manager.execute_query(query, (grn_id,), fetch_one=True)
        return dict(grn) if grn else None

    def get_vendor_bill_by_id(self, bill_id): # Used by integration manager
        query = "SELECT * FROM VendorBills WHERE id = ?"
        bill = self.db_manager.execute_query(query, (bill_id,), fetch_one=True)
        return dict(bill) if bill else None

    def get_purchase_return_by_id(self, return_id): # Used by integration manager
        query = "SELECT * FROM PurchaseReturns WHERE id = ?"
        ret = self.db_manager.execute_query(query, (return_id,), fetch_one=True)
        return dict(ret) if ret else None
    
    def get_purchase_order_items(self, po_id): # Used by integration manager & GRN UI
        items_query = """
            SELECT poi.*, i.item_code, i.name_ar as item_name, uom.name as unit_name, poi.quantity as ordered_quantity
            FROM PurchaseOrderItems poi
            JOIN Items i ON poi.item_id = i.id
            JOIN UnitOfMeasures uom ON poi.unit_of_measure_id = uom.id
            WHERE poi.purchase_order_id = ?
        """ # Added ordered_quantity alias for clarity
        items = self.db_manager.execute_query(items_query, (po_id,), fetch_all=True)
        return [dict(item) for item in items] if items else []

    def get_goods_receipt_items(self, grn_id): # Used by integration manager & return UI
        query = """
            SELECT gri.*, i.item_code, i.name_ar as item_name, uom.name as unit_name
            FROM GoodsReceiptNoteItems gri
            JOIN Items i ON gri.item_id = i.id
            JOIN UnitOfMeasures uom ON gri.unit_of_measure_id = uom.id
            WHERE gri.goods_receipt_note_id = ?
        """
        items = self.db_manager.execute_query(query, (grn_id,), fetch_all=True)
        return [dict(item) for item in items] if items else []



    def get_vendor_bill_items(self, bill_id):
        """
        (النسخة المحدثة)
        تجلب بنود فاتورة مورد مع معلومات المخزن الخاصة بكل بند.
        """
        query = """
            SELECT vbi.*, i.item_code, i.name_ar as item_name, uom.name as unit_name,
                w.name as warehouse_name -- <<< الإضافة الجديدة
            FROM VendorBillItems vbi
            JOIN Items i ON vbi.item_id = i.id
            JOIN UnitOfMeasures uom ON vbi.unit_of_measure_id = uom.id
            LEFT JOIN Warehouses w ON vbi.warehouse_id = w.id -- <<< الإضافة الجديدة
            WHERE vbi.vendor_bill_id = ?
        """
        items = self.db_manager.execute_query(query, (bill_id,), fetch_all=True)
        return [dict(item) for item in items] if items else []

    def get_purchase_return_items(self, return_id): # Used by integration manager
        query = """
            SELECT pri.*, i.item_code, i.name_ar as item_name, uom.name as unit_name
            FROM PurchaseReturnItems pri
            JOIN Items i ON pri.item_id = i.id
            JOIN UnitOfMeasures uom ON pri.unit_of_measure_id = uom.id
            WHERE pri.purchase_return_id = ?
        """
        items = self.db_manager.execute_query(query, (return_id,), fetch_all=True)
        return [dict(item) for item in items] if items else []

    # Methods for integration manager checks (to be implemented or adapted)
    def get_purchase_orders_without_items(self): return [] # Placeholder
    def get_approved_purchase_orders_without_grn(self): return [] # Placeholder
    def get_goods_receipts_without_items(self): return [] # Placeholder
    def get_approved_goods_receipts_without_bill(self): return [] # Placeholder for specific integration check logic
    def get_vendor_bills_without_items(self): return [] # Placeholder
    def get_purchase_returns_without_items(self): return [] # Placeholder
    def get_direct_purchases_without_items(self): return [] # Placeholder (direct purchases are vendor bills)
    def get_approved_purchase_orders(self): # Used by integration manager
        query = "SELECT id, po_number, status FROM PurchaseOrders WHERE status = 'Approved'"
        return self.db_manager.execute_query(query, fetch_all=True)
    
    def get_approved_purchase_orders(self): 
        query = "SELECT id, po_number, status FROM PurchaseOrders WHERE status = 'Approved'"
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_approved_goods_receipts(self): 
        query = """
        SELECT grn.id, grn.grn_number, grn.receipt_date, grn.vendor_id,
               v.full_name_company as vendor_name, grn.purchase_order_id, po.po_number,
               grn.warehouse_id, w.name as warehouse_name, grn.status
        FROM GoodsReceiptNotes grn
        LEFT JOIN Vendors v ON grn.vendor_id = v.id
        LEFT JOIN PurchaseOrders po ON grn.purchase_order_id = po.id
        LEFT JOIN Warehouses w ON grn.warehouse_id = w.id
        WHERE grn.status = 'Completed' 
        ORDER BY grn.receipt_date DESC
        """ 
        return self.db_manager.execute_query(query, fetch_all=True)
    
    def update_purchase_order_status_based_on_links(self, po_id, user_id): # Called by IntegrationManager
        # This is a more complex logic that needs to check GRN and Bill statuses related to the PO
        # For now, a placeholder. PurchaseIntegrationManager might handle this better.
        print(f"Placeholder: Status of PO {po_id} would be re-evaluated by user {user_id}.")
        pass



    def update_goods_receipt(self, grn_id, header_data, items_data, user_id):
        """
        (نسخة محدثة ومصححة)
        تحديث مستند استلام بضاعة في حالة 'مسودة'.
        """
        if not SessionManager.has_permission('purchases.grn.edit'):
            raise PermissionError("ليس لديك صلاحية تعديل مستندات استلام البضاعة.")

        current_grn = self.get_goods_receipt_details(grn_id)
        if not current_grn or current_grn['header']['status'] != 'Draft':
            raise WorkflowError("لا يمكن تعديل المستند لأنه ليس في حالة 'مسودة'.")

        try:
            self.db_manager.begin_transaction()

            header_query = """
                UPDATE GoodsReceiptNotes SET
                    receipt_date = :receipt_date, warehouse_id = :warehouse_id,
                    notes = :notes, updated_at = CURRENT_TIMESTAMP, updated_by_user_id = :user_id
                WHERE id = :grn_id
            """
            header_params = {
                'receipt_date': header_data['receipt_date'],
                'warehouse_id': header_data['warehouse_id'],
                'notes': header_data.get('notes', ''),
                'user_id': user_id,
                'grn_id': grn_id
            }
            self.db_manager.execute_query(header_query, header_params, is_transaction_part=True)

            self.db_manager.execute_query("DELETE FROM GoodsReceiptNoteItems WHERE goods_receipt_note_id = ?", (grn_id,), is_transaction_part=True)

            item_query = """
                INSERT INTO GoodsReceiptNoteItems (
                    goods_receipt_note_id, purchase_order_item_id, item_id, description,
                    unit_of_measure_id, quantity_received_in_selected_unit, quantity_received_in_base_unit,
                    unit_cost, notes
                ) VALUES (
                    :goods_receipt_note_id, :purchase_order_item_id, :item_id, :description,
                    :unit_of_measure_id, :quantity_received_in_selected_unit, :quantity_received_in_base_unit,
                    :unit_cost, :notes
                )
            """
            for item_data in items_data:
                qty_selected = float(item_data.get('quantity_received', 0))
                if qty_selected <= 0: continue

                uom_id = item_data.get('unit_of_measure_id')
                if not uom_id: raise ValidationError(f"وحدة القياس مفقودة للبند {item_data.get('item_id')}")

                # --- التصحيح هنا: تحويل الكمية إلى الوحدة الأساسية قبل الحفظ ---
                conversion_factor = self.item_manager.get_conversion_factor(item_data['item_id'], uom_id)
                qty_base = qty_selected * conversion_factor
                
                item_params_final = {
                    'goods_receipt_note_id': grn_id,
                    'purchase_order_item_id': item_data.get('purchase_order_item_id'),
                    'item_id': item_data['item_id'],
                    'description': item_data.get('description', ''),
                    'unit_of_measure_id': uom_id,
                    'quantity_received_in_selected_unit': qty_selected,
                    'quantity_received_in_base_unit': qty_base, # حفظ الكمية المحولة
                    'unit_cost': item_data.get('unit_cost', 0.0),
                    'notes': item_data.get('notes', '')
                }
                self.db_manager.execute_query(item_query, item_params_final, is_transaction_part=True)

            self.db_manager.commit_transaction()
            self.activity_logger.log_activity("GRN_UPDATED", grn_id, "GoodsReceiptNotes", user_id=user_id)
            return True, "تم تحديث مستند الاستلام بنجاح."
        except Exception as e:
            self.db_manager.rollback_transaction()
            raise DatabaseError(f"فشل في تحديث مستند الاستلام: {e}")
        
    def update_goods_receipt_billing_status(self, grn_id, user_id, is_transaction_part: bool = False):
        """
        (النسخة المصححة)
        تحدث حالة رأس مستند الاستلام بناءً على حالة فوترة بنوده باستخدام أسماء الأعمدة الصحيحة.
        """
        # ▼▼▼ بداية التعديل: استخدام اسم العمود الصحيح ▼▼▼
        grn_items = self.db_manager.execute_query(
            "SELECT quantity_received_in_base_unit, billed_quantity FROM GoodsReceiptNoteItems WHERE goods_receipt_note_id = ?",
            (grn_id,), fetch_all=True, is_transaction_part=is_transaction_part
        )
        if not grn_items: return

        is_fully_billed = all(
            abs(float(item['quantity_received_in_base_unit']) - float(item['billed_quantity'])) < 0.001 
            for item in grn_items
        )
        # ▲▲▲ نهاية التعديل ▲▲▲
        
        new_status = 'Billed' if is_fully_billed else 'Completed' # Or 'Partially Billed' if you add that status
        
        self.db_manager.execute_query(
            "UPDATE GoodsReceiptNotes SET status = ? WHERE id = ?",
            (new_status, grn_id), is_transaction_part=is_transaction_part
        )
        print(f"GRN {grn_id} status updated to {new_status}")

    # accounting_system/modules/purchases/purchase_manager.py

    def get_items_from_bill_for_return(self, bill_id: int):
        """
        (النسخة المصححة والنهائية 2.0)
        تجلب البنود من فاتورة مورد معينة والتي لا تزال متاحة للإرجاع، مع جلب المخزن الصحيح
        لكل من الفواتير المباشرة والفواتير القياسية (المرتبطة بـ GRN).
        """
        if not bill_id:
            return []

        # ▼▼▼ بداية التعديل: تم تحديث الاستعلام بالكامل ليعمل بشكل صحيح مع كل أنواع الفواتير ▼▼▼
        query = """
            SELECT
                vbi.id as vendor_bill_item_id, 
                vbi.item_id, 
                i.item_code, 
                i.name_ar as item_name,
                vbi.description, 
                vbi.unit_of_measure_id, 
                uom.name as unit_of_measure_name,
                vbi.price_in_selected_unit as unit_price,
                vbi.discount_percentage, 
                vbi.tax_rate,
                
                -- --- الجزء الجوهري في الإصلاح: استخدام COALESCE لجلب المخزن الصحيح ---
                COALESCE(vbi.warehouse_id, grn.warehouse_id) as warehouse_id, 
                w.name as warehouse_name,
                
                vbi.quantity_in_selected_unit,
                vbi.quantity_in_base_unit,
                vbi.returned_quantity
            FROM VendorBillItems vbi
            JOIN Items i ON vbi.item_id = i.id
            JOIN UnitOfMeasures uom ON vbi.unit_of_measure_id = uom.id
            
            -- الربط مع بنود الاستلام ورأس الاستلام لجلب المخزن في حالة الفواتير القياسية
            LEFT JOIN GoodsReceiptNoteItems gri ON vbi.goods_receipt_note_item_id = gri.id
            LEFT JOIN GoodsReceiptNotes grn ON gri.goods_receipt_note_id = grn.id
            
            -- الربط مع جدول المخازن بناءً على المعرف الصحيح الذي تم تحديده بواسطة COALESCE
            LEFT JOIN Warehouses w ON w.id = COALESCE(vbi.warehouse_id, grn.warehouse_id)
            
            WHERE vbi.vendor_bill_id = ?
            AND (vbi.quantity_in_base_unit - vbi.returned_quantity) > 0.001;
        """
        # ▲▲▲ نهاية التعديل ▲▲▲
        
        items_raw = self.db_manager.execute_query(query, (bill_id,), fetch_all=True)
        items_for_return = []
        if not items_raw:
            return []

        for item_data in items_raw:
            item_dict = dict(item_data)

            base_billed = float(item_dict.get('quantity_in_base_unit', 0))
            selected_billed = float(item_dict.get('quantity_in_selected_unit', 0))
            base_returned = float(item_dict.get('returned_quantity', 0))
            
            remaining_base_qty = base_billed - base_returned
            
            conversion_factor = (base_billed / selected_billed) if selected_billed > 0 else 1.0
            remaining_selected_qty = remaining_base_qty / conversion_factor if conversion_factor != 0 else 0

            # الدالة الآن تعيد حقلي المخزن (ID والاسم) بشكل صحيح
            items_for_return.append({
                'item_id': item_dict.get('item_id'),
                'item_code': item_dict.get('item_code'),
                'item_name': item_dict.get('item_name'),
                'description': item_dict.get('description'),
                'unit_of_measure_id': item_dict.get('unit_of_measure_id'),
                'unit_of_measure_name': item_dict.get('unit_of_measure_name'),
                'quantity_returned': remaining_selected_qty, # اسم الحقل 'quantity_returned' متوافق مع ما تتوقعه الواجهة
                'unit_price': item_dict.get('unit_price'),
                'discount_percentage': item_dict.get('discount_percentage', 0.0),
                'tax_rate': item_dict.get('tax_rate', 0.0),
                'vendor_bill_item_id': item_dict.get('vendor_bill_item_id'),
                'warehouse_id': item_dict.get('warehouse_id'),
                'warehouse_name': item_dict.get('warehouse_name')
            })
                
        return items_for_return

    def get_items_from_grn_for_return(self, grn_id: int):
        if not grn_id:
            return []

        # ▼▼▼ بداية التعديل: استعلام جديد بالكامل يعتمد على الوحدات الأساسية ▼▼▼
        query = """
            SELECT 
                gri.id as goods_receipt_note_item_id, 
                gri.item_id, i.item_code, i.name_ar as item_name,
                gri.description, gri.unit_of_measure_id, uom.name as unit_of_measure_name,
                gri.unit_cost, gri.purchase_order_item_id,
                grn.warehouse_id, w.name as warehouse_name,
                gri.quantity_received_in_selected_unit,
                gri.quantity_received_in_base_unit,
                gri.returned_quantity -- هذا الحقل مخزن بالوحدة الأساسية
            FROM GoodsReceiptNoteItems gri
            JOIN Items i ON gri.item_id = i.id
            JOIN UnitOfMeasures uom ON gri.unit_of_measure_id = uom.id
            JOIN GoodsReceiptNotes grn ON gri.goods_receipt_note_id = grn.id
            JOIN Warehouses w ON grn.warehouse_id = w.id 
            WHERE gri.goods_receipt_note_id = ?
            AND (gri.quantity_received_in_base_unit - gri.returned_quantity) > 0.001;
        """
        
        items_raw = self.db_manager.execute_query(query, (grn_id,), fetch_all=True)
        items_for_return = []
        if not items_raw:
            return []

        for item_data in items_raw:
            item_dict = dict(item_data)
            
            # حساب الكمية المتاحة للإرجاع بالوحدة التي تم استلامها بها
            base_received = float(item_dict.get('quantity_received_in_base_unit', 0))
            selected_received = float(item_dict.get('quantity_received_in_selected_unit', 0))
            base_returned = float(item_dict.get('returned_quantity', 0))
            
            remaining_base_qty = base_received - base_returned
            
            conversion_factor = (base_received / selected_received) if selected_received > 0 else 1.0
            remaining_selected_qty = remaining_base_qty / conversion_factor if conversion_factor != 0 else 0
            
            # تجهيز البيانات للواجهة
            items_for_return.append({
                'item_id': item_dict.get('item_id'),
                'item_code': item_dict.get('item_code'),
                'item_name': item_dict.get('item_name'),
                'description': item_dict.get('description'),
                'unit_of_measure_id': item_dict.get('unit_of_measure_id'),
                'unit_of_measure_name': item_dict.get('unit_of_measure_name'),
                'quantity_returned': remaining_selected_qty, # الكمية المعروضة هي المتاحة بالوحدة المختارة
                'unit_price': item_dict.get('unit_cost'), # السعر هو التكلفة
                'goods_receipt_note_item_id': item_dict.get('goods_receipt_note_item_id'),
                'warehouse_id': item_dict.get('warehouse_id'),
                'warehouse_name': item_dict.get('warehouse_name')
            })
        # ▲▲▲ نهاية التعديل ▲▲▲
            
        return items_for_return

    def _distribute_landed_costs(self, items_data, landed_costs):
        # <<< تعديل: استخدام الحقول الجديدة للكمية والسعر >>>
        total_base_value = sum(
            float(item.get('quantity_in_selected_unit', 0)) * float(item.get('price_in_selected_unit', 0))
            for item in items_data
        )

        if total_base_value == 0:
            for item in items_data:
                item['landed_unit_cost'] = item.get('price_in_selected_unit', 0.0)
            return items_data

        updated_items = []
        for item in items_data:
            quantity = float(item.get('quantity_in_selected_unit', 0))
            unit_price = float(item.get('price_in_selected_unit', 0))
            item_base_value = quantity * unit_price

            item_ratio = item_base_value / total_base_value if total_base_value else 0
            
            total_landed_cost_for_item = sum(landed_costs.get(key, 0.0) * item_ratio for key in landed_costs if key.endswith('_fees'))
            additional_cost_per_unit = total_landed_cost_for_item / quantity if quantity else 0
            
            item['landed_unit_cost'] = unit_price + additional_cost_per_unit
            updated_items.append(item)

        return updated_items
    def get_customers_for_selection(self):
        """
        تجلب العملاء النشطين للاستخدام في قوائم الاختيار.
        """
        query = """
            SELECT id, full_name_company 
            FROM Customers 
            WHERE is_active = 1 
            ORDER BY full_name_company
        """
        customers = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(row) for row in customers] if customers else []

    def get_sub_accounts_for_po(self):
        """
        تجلب الحسابات الفرعية التي يمكن استخدامها في أمر الشراء.
        هنا نختار حسابات المصروفات والأصول التي ليست حسابات رقابية رئيسية.
        """
        query = """
            SELECT ca.id, ca.account_code, ca.account_name
            FROM ChartOfAccounts ca
            JOIN AccountTypes at ON ca.account_type_id = at.id
            WHERE ca.is_active = 1 
            AND ca.is_sub_account = 1
            AND at.base_type IN ('Assets', 'Expenses', 'Cost of Goods Sold')
            ORDER BY ca.account_code;
        """
        accounts = self.db_manager.execute_query(query, fetch_all=True)
        return [dict(acc) for acc in accounts] if accounts else []