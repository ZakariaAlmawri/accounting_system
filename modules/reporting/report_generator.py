"""
وحدة توليد التقارير لنظام التقارير والتحليلات
## إصدار 4.1: تعديل شامل لدعم اللغة العربية في جميع قوالب التقارير الديناميكية.
"""

import os
import json
from datetime import datetime
import sys
import pandas as pd
import weasyprint
from jinja2 import Environment, FileSystemLoader

# إضافة المسار الجذر للمشروع إلى مسار البحث
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

# استيراد محللات البيانات
from modules.reporting.financial_analyzer import FinancialAnalyzer
from modules.reporting.operational_analyzer import OperationalAnalyzer

class ReportGenerator:
    """
    الفئة الأساسية لتوليد التقارير
    """

    def __init__(self):
        """تهيئة مولد التقارير"""
        self.financial_analyzer = FinancialAnalyzer()
        self.operational_analyzer = OperationalAnalyzer()

        self.templates_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'templates')
        os.makedirs(self.templates_dir, exist_ok=True)

        self.reports_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'reports')
        os.makedirs(self.reports_dir, exist_ok=True)

        self.jinja_env = Environment(loader=FileSystemLoader(self.templates_dir))

        # ## تعديل: إضافة قاموس الترجمة لتعريب رؤوس التقارير
        self.TRANSLATION_MAP = {
            # Report Titles
            "sales_report": "تقرير المبيعات",
            "purchase_report": "تقرير المشتريات",
            "income_statement": "قائمة الدخل",
            "balance_sheet": "قائمة المركز المالي",
            "inventory_report": "تقرير المخزون",
            "accounts_receivable": "تقرير الذمم المدينة",
            "accounts_payable": "تقرير الذمم الدائنة",

            # General
            "report_title": "عنوان التقرير", "start_date": "من تاريخ", "end_date": "إلى تاريخ",
            "as_of_date": "كما في تاريخ", "generation_time": "وقت الإنشاء",

            # Summaries
            "total_sales": "إجمالي المبيعات", "total_invoices": "عدد الفواتير",
            "average_invoice_value": "متوسط قيمة الفاتورة", "total_purchases": "إجمالي المشتريات",
            "net_income": "صافي الدخل", "total_revenue": "إجمالي الإيرادات", "total_expenses": "إجمالي المصروفات",

            # Details & Table Headers
            "sales_details": "تفاصيل المبيعات", "purchase_details": "تفاصيل المشتريات",
            "invoice_number": "رقم الفاتورة", "customer_name": "اسم العميل", "invoice_date": "تاريخ الفاتورة",
            "total_amount": "المبلغ الإجمالي", "supplier_name": "اسم المورد", "bill_date": "تاريخ الفاتورة",
            "item_name": "اسم الصنف", "quantity": "الكمية", "unit_price": "سعر الوحدة","sales_by_customer":"المبيعات حسب العميل",
            "sales_by_item": "المبيعات حسب الصنف", "sales_by_period": "المبيعات حسب الفترة", "invoice_id": "معرف الفاتورة",
            "total_items_sold": "أجمالي العناصر المباعة","average_sale_value":"متوسط ​​قيمة البيع", "invoice_count":"عدد الفواتير",
            "customer_id":"معرف العميل", "item_id": "معرف الصنف", "line_total":"أجمالي السطر","status":"الحالة", "line_id":"معرف السطر", "discount_percentage": "نسبة الخصم",
            "tax_percentage": "نسبة الضريبة", "currency_code": "معرف العملة","quantity_sold": "اجمالي الكمية",
            "total_items_purchased": "اجمالي العناصر التي تم شراؤها","average_purchase_value": "متوسط قيمة الشراء", "purchases_by_period":"المشتريات حسب الفترة","order_count":"عدد الطلبات",
            "supplier_id":"معرف المورد","quantity_purchased":"اجمالي الكمية المشتراة","order_id":"معرف الطلب","order_number":"رقم الطلب",
            "order_date":"تاريخ الطلب","expected_delivery_date":"تاريخ التسليم المتوقع","period":"الفترة","purchases_by_supplier":"المشتريات حسب المورد",
            "purchases_by_item": "المشتريات حسب الصنف",

            # Balance Sheet
            "assets": "الأصول", "liabilities": "الخصوم", "equity": "حقوق الملكية",
            "total": "الإجمالي", "accounts": "الحسابات", "account_name": "اسم الحساب",
            "balance": "الرصيد", "liabilities_and_equity_total": "الخصوم وحقوق الملكية",

            # Inventory Report
            "total_value": "إجمالي القيمة", "total_quantity": "إجمالي الكمية", "total_items": "عدد الأصناف",
            "inventory_details": "تفاصيل المخزون", "item_code": "كود الصنف", "warehouse_name": "المستودع",
            "current_quantity": "الكمية الحالية", "default_purchase_price": "سعر الشراء", "item_value": "القيمة الإجمالية",

            # AR/AP Reports
            "total_receivables": "إجمالي الذمم المدينة", "total_payables": "إجمالي الذمم الدائنة",
            "total_overdue": "المبالغ المستحقة", "aging_summary": "أعمار الديون",
            "age_category": "الفئة العمرية", "receivables_details": "تفاصيل الذمم المدينة",
            "payables_details": "تفاصيل الذمم الدائنة", "bill_number": "رقم الفاتورة",
            "due_date": "تاريخ الاستحقاق", "days_overdue": "أيام التأخير",
        }

    def generate_report(self, report_type, report_format='pdf', **kwargs):
        """
        توليد تقرير بناءً على النوع والتنسيق
        """
        report_data = self._get_report_data(report_type, **kwargs)

        if report_format == 'pdf':
            return self._generate_pdf_report(report_type, report_data)
        elif report_format == 'excel':
            return self._generate_excel_report(report_type, report_data)
        elif report_format == 'html':
            return self._generate_html_report(report_type, report_data)
        elif report_format == 'json':
            return self._generate_json_report(report_type, report_data)
        else:
            raise ValueError(f"تنسيق التقرير غير مدعوم: {report_format}")

    def _get_report_data(self, report_type, **kwargs):
        """
        استرجاع بيانات التقرير بناءً على النوع
        """
        report_functions = {
            'income_statement': self.financial_analyzer.generate_income_statement,
            'balance_sheet': self.financial_analyzer.generate_balance_sheet,
            'sales_report': self.operational_analyzer.generate_sales_report,
            'purchase_report': self.operational_analyzer.generate_purchase_report,
            'inventory_report': self.operational_analyzer.generate_inventory_report,
            'accounts_receivable': self.operational_analyzer.generate_accounts_receivable_report,
            'accounts_payable': self.operational_analyzer.generate_accounts_payable_report,
        }

        if report_type in report_functions:
            return report_functions[report_type](**kwargs)
        else:
            raise ValueError(f"نوع التقرير غير مدعوم: {report_type}")

    def _generate_pdf_report(self, report_type, report_data):
        """
        توليد تقرير بتنسيق PDF
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{report_type}_{timestamp}.pdf"
        filepath = os.path.join(self.reports_dir, filename)

        html_content = self._generate_html_content(report_type, report_data)

        weasyprint.HTML(string=html_content).write_pdf(filepath)

        return filepath

    def _generate_excel_report(self, report_type, report_data):
        """
        ## تعديل: توليد تقرير Excel مع رؤوس وأسماء أوراق معربة
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{report_type}_{timestamp}.xlsx"
        filepath = os.path.join(self.reports_dir, filename)

        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            # Main summary sheet
            summary_data = {self.TRANSLATION_MAP.get(k, k): v for k, v in report_data.items() if not isinstance(v, (list, dict))}
            if summary_data:
                pd.DataFrame([summary_data]).to_excel(writer, sheet_name='الملخص', index=False)

            # Detail sheets
            for key, value in report_data.items():
                if isinstance(value, list) and value and isinstance(value[0], dict):
                    df = pd.DataFrame(value)
                    # Clean up data for Excel
                    for col in df.columns:
                        if isinstance(df[col].iloc[0], dict):
                             df = df.drop(columns=[col])
                    # ترجمة الأعمدة
                    df.columns = [self.TRANSLATION_MAP.get(col, col) for col in df.columns]
                    # تحديد اسم الورقة المترجم
                    sheet_name = self.TRANSLATION_MAP.get(key, key)[:31]
                    df.to_excel(writer, sheet_name=sheet_name, index=False)

        return filepath

    def _generate_html_report(self, report_type, report_data):
        """
        توليد تقرير بتنسيق HTML
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{report_type}_{timestamp}.html"
        filepath = os.path.join(self.reports_dir, filename)

        html_content = self._generate_html_content(report_type, report_data)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return filepath

    def _generate_json_report(self, report_type, report_data):
        """
        توليد تقرير بتنسيق JSON
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{report_type}_{timestamp}.json"
        filepath = os.path.join(self.reports_dir, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            # The data should already be cleaned by the analyzers
            json.dump(report_data, f, ensure_ascii=False, indent=4)

        return filepath

    def _generate_html_content(self, report_type, report_data):
        """
        ## تعديل: توليد محتوى HTML للتقرير مع تمرير قاموس الترجمة
        """
        template_path_str = f"{report_type}.html"
        template_full_path = os.path.join(self.templates_dir, template_path_str)

        # Always recreate templates to ensure they are up to date
        self._create_report_template(report_type)

        template = self.jinja_env.get_template(template_path_str)
        generation_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # تمرير قاموس الترجمة إلى القالب
        html_content = template.render(
            report=report_data,
            generation_time=generation_time,
            t=self.TRANSLATION_MAP
        )

        return html_content

    def _create_report_template(self, report_type):
        """
        ## تعديل: إنشاء أو إعادة كتابة قالب HTML للتقرير مع استخدام الترجمات
        """

        style_template = """
<style>
    body { font-family: 'Tahoma', 'Arial', sans-serif; direction: rtl; margin: 20px; background-color: #f9f9f9; color: #333; }
    .container { max-width: 1200px; margin: auto; background-color: white; padding: 25px; box-shadow: 0 0 15px rgba(0,0,0,0.1); border-radius: 8px; }
    .header { text-align: center; margin-bottom: 30px; border-bottom: 2px solid #4a90e2; padding-bottom: 15px; }
    .header h1 { color: #2c3e50; margin-bottom: 5px; }
    .header p { color: #7f8c8d; margin: 5px 0; font-size: 1.1em; }
    .section { margin-bottom: 35px; }
    .section h2 { color: #4a90e2; border-bottom: 1px solid #e0e0e0; padding-bottom: 8px; margin-bottom: 20px; font-size: 1.4em;}
    table { width: 100%; border-collapse: collapse; margin-bottom: 20px; }
    th, td { padding: 12px 15px; text-align: right; border: 1px solid #ddd; }
    th { background-color: #f2f7fc; font-weight: bold; color: #333; }
    tr:nth-child(even) { background-color: #f9f9f9; }
    tr:hover { background-color: #eaf2fb; }
    .summary-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }
    .summary-card { background-color: #f8f9fa; padding: 20px; border-radius: 8px; border-left: 5px solid #4a90e2; }
    .summary-card h3 { margin-top: 0; color: #555; font-size: 1em; }
    .summary-card p { font-size: 1.8em; font-weight: bold; color: #2c3e50; margin-bottom: 0; }
    .footer { text-align: center; margin-top: 40px; padding-top: 15px; border-top: 1px solid #e0e0e0; color: #7f8c8d; font-size: 0.9em; }
    .total-row td { font-weight: bold; background-color: #eaf2fb; }
</style>
"""
        header_template = """
<!DOCTYPE html>
<html lang="ar">
<head>
    <meta charset="UTF-8">
    <title>{{ report.report_title }}</title>
    """ + style_template + """
</head>
<body><div class="container">
    <div class="header">
        <h1>{{ t.get(report.report_title, report.report_title) }}</h1>
        {% if report.start_date and report.end_date %}
        <p>للفترة من {{ report.start_date }} إلى {{ report.end_date }}</p>
        {% elif report.as_of_date %}
        <p>كما في تاريخ {{ report.as_of_date }}</p>
        {% endif %}
    </div>
"""
        footer_template = """
    <div class="footer">
        <p>تم إنشاء هذا التقرير في {{ generation_time }}</p>
    </div>
</div></body></html>
"""
        body_template = ""

        # --- Define Body Templates for each report type ---

        if report_type == 'balance_sheet':
            body_template = """
            <div class="summary-grid">
                <div class="summary-card"><h3>إجمالي الأصول</h3><p>{{ "%.2f"|format(report.assets.total) }}</p></div>
                <div class="summary-card"><h3>إجمالي الخصوم</h3><p>{{ "%.2f"|format(report.liabilities.total) }}</p></div>
                <div class="summary-card"><h3>إجمالي حقوق الملكية</h3><p>{{ "%.2f"|format(report.equity.total) }}</p></div>
                <div class="summary-card"><h3>الخصوم + حقوق الملكية</h3><p>{{ "%.2f"|format(report.liabilities_and_equity_total) }}</p></div>
            </div>
            <div class="section"><h2>الأصول</h2>
                <table><thead><tr><th>الحساب</th><th>المبلغ</th></tr></thead><tbody>
                {% for acc in report.assets.accounts %}<tr><td>{{ acc.account_name }}</td><td>{{ "%.2f"|format(acc.balance) }}</td></tr>{% endfor %}
                <tr class="total-row"><td><strong>الإجمالي</strong></td><td><strong>{{ "%.2f"|format(report.assets.total) }}</strong></td></tr>
                </tbody></table></div>
            <div class="section"><h2>الخصوم</h2>
                <table><thead><tr><th>الحساب</th><th>المبلغ</th></tr></thead><tbody>
                {% for acc in report.liabilities.accounts %}<tr><td>{{ acc.account_name }}</td><td>{{ "%.2f"|format(acc.balance) }}</td></tr>{% endfor %}
                <tr class="total-row"><td><strong>الإجمالي</strong></td><td><strong>{{ "%.2f"|format(report.liabilities.total) }}</strong></td></tr>
                </tbody></table></div>
            <div class="section"><h2>حقوق الملكية</h2>
                <table><thead><tr><th>الحساب</th><th>المبلغ</th></tr></thead><tbody>
                {% for acc in report.equity.accounts %}<tr><td>{{ acc.account_name }}</td><td>{{ "%.2f"|format(acc.balance) }}</td></tr>{% endfor %}
                <tr class="total-row"><td><strong>الإجمالي</strong></td><td><strong>{{ "%.2f"|format(report.equity.total) }}</strong></td></tr>
                </tbody></table></div>
            """
        elif report_type == 'inventory_report':
            body_template = """
            <div class="summary-grid">
                <div class="summary-card"><h3>إجمالي قيمة المخزون</h3><p>{{ "%.2f"|format(report.total_value) }}</p></div>
                <div class="summary-card"><h3>إجمالي الكمية</h3><p>{{ "%.2f"|format(report.total_quantity) }}</p></div>
                <div class="summary-card"><h3>عدد الأصناف</h3><p>{{ report.total_items }}</p></div>
            </div>
            <div class="section"><h2>تفاصيل المخزون</h2>
                <table><thead><tr><th>كود الصنف</th><th>اسم الصنف</th><th>المستودع</th><th>الكمية الحالية</th><th>سعر الشراء</th><th>القيمة الإجمالية</th></tr></thead><tbody>
                {% for item in report.inventory_details %}
                <tr>
                    <td>{{ item.item_code }}</td>
                    <td>{{ item.item_name }}</td>
                    <td>{{ item.warehouse_name }}</td>
                    <td>{{ "%.2f"|format(item.current_quantity) }}</td>
                    <td>{{ "%.2f"|format(item.default_purchase_price) }}</td>
                    <td>{{ "%.2f"|format(item.item_value) }}</td>
                </tr>
                {% endfor %}
                </tbody></table></div>
            """
        elif report_type == 'accounts_receivable':
            body_template = """
            <div class="summary-grid">
                <div class="summary-card"><h3>إجمالي الذمم المدينة</h3><p>{{ "%.2f"|format(report.total_receivables) }}</p></div>
                <div class="summary-card"><h3>المبالغ المستحقة</h3><p>{{ "%.2f"|format(report.total_overdue) }}</p></div>
            </div>
            <div class="section"><h2>أعمار الديون</h2>
                <table><thead><tr><th>الفئة العمرية</th><th>المبلغ الإجمالي</th></tr></thead><tbody>
                {% for age in report.aging_summary %}<tr><td>{{ age.age_category }}</td><td>{{ "%.2f"|format(age.total_amount) }}</td></tr>{% endfor %}
                </tbody></table></div>
            <div class="section"><h2>تفاصيل الذمم المدينة</h2>
                <table><thead><tr><th>العميل</th><th>رقم الفاتورة</th><th>تاريخ الفاتورة</th><th>تاريخ الاستحقاق</th><th>المبلغ المتبقي</th><th>أيام التأخير</th></tr></thead><tbody>
                {% for inv in report.receivables_details %}
                <tr>
                    <td>{{ inv.customer_name }}</td>
                    <td>{{ inv.invoice_number }}</td>
                    <td>{{ inv.invoice_date.strftime('%Y-%m-%d') }}</td>
                    <td>{{ inv.due_date.strftime('%Y-%m-%d') }}</td>
                    <td>{{ "%.2f"|format(inv.balance) }}</td>
                    <td>{{ "%.0f"|format(inv.days_overdue) }}</td>
                </tr>
                {% endfor %}
                </tbody></table></div>
            """
        elif report_type == 'accounts_payable':
            body_template = """
            <div class="summary-grid">
                <div class="summary-card"><h3>إجمالي الذمم الدائنة</h3><p>{{ "%.2f"|format(report.total_payables) }}</p></div>
                <div class="summary-card"><h3>المبالغ المستحقة</h3><p>{{ "%.2f"|format(report.total_overdue) }}</p></div>
            </div>
            <div class="section"><h2>أعمار الديون</h2>
                <table><thead><tr><th>الفئة العمرية</th><th>المبلغ الإجمالي</th></tr></thead><tbody>
                {% for age in report.aging_summary %}<tr><td>{{ age.age_category }}</td><td>{{ "%.2f"|format(age.total_amount) }}</td></tr>{% endfor %}
                </tbody></table></div>
            <div class="section"><h2>تفاصيل الذمم الدائنة</h2>
                <table><thead><tr><th>المورد</th><th>رقم الفاتورة</th><th>تاريخ الفاتورة</th><th>تاريخ الاستحقاق</th><th>المبلغ المتبقي</th><th>أيام التأخير</th></tr></thead><tbody>
                {% for bill in report.payables_details %}
                <tr>
                    <td>{{ bill.supplier_name }}</td>
                    <td>{{ bill.bill_number }}</td>
                    <td>{{ bill.bill_date.strftime('%Y-%m-%d') }}</td>
                    <td>{{ bill.due_date.strftime('%Y-%m-%d') }}</td>
                    <td>{{ "%.2f"|format(bill.balance) }}</td>
                    <td>{{ "%.0f"|format(bill.days_overdue) }}</td>
                </tr>
                {% endfor %}
                </tbody></table></div>
            """
        else: # Fallback for other reports like income_statement, sales, etc.
            body_template = """
            <div class="section"><h2>ملخص البيانات</h2><div class="summary-grid">
            {% for key, value in report.items() %}
                {% if value is number and key not in ['total_items'] %}
                <div class="summary-card"><h3>{{ t.get(key, key|replace("_", " ")|title) }}</h3><p>{{ "%.2f"|format(value) }}</p></div>
                {% endif %}
            {% endfor %}
            </div></div>
            {% for key, value in report.items() %}
                {% if value is sequence and value and value[0] is mapping %}
                <div class="section"><h2>{{ t.get(key, key|replace("_", " ")|title) }}</h2><table><thead><tr>
                {% for col in value[0].keys() %}<th>{{ t.get(col, col|replace("_", " ")|title) }}</th>{% endfor %}
                </tr></thead><tbody>
                {% for row in value %}<tr>
                {% for cell in row.values() %}<td>{{ cell }}</td>{% endfor %}
                </tr>{% endfor %}
                </tbody></table></div>
                {% endif %}
            {% endfor %}
            """

        template_content = header_template + body_template + footer_template
        template_path = os.path.join(self.templates_dir, f"{report_type}.html")
        with open(template_path, 'w', encoding='utf-8') as f:
            f.write(template_content)