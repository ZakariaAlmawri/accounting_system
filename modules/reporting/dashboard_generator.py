"""
وحدة لوحات التحكم (Dashboards) لنظام المحاسبة المتكامل
## إصدار 3.0: حل جذري عبر تحديد حد أدنى لارتفاع المخططات لمنع تقليصها وتفعيل التمرير.
"""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QComboBox, QPushButton, QDateEdit, 
                             QHBoxLayout, QFormLayout, QScrollArea, QGridLayout, QFrame, 
                             QTableWidget, QTableWidgetItem, QHeaderView, QSizePolicy, QSpacerItem)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QFont
from PyQt6.QtCore import Qt, QDate, QTimer # <-- أضف QTimer هنا

import pandas as pd
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
from datetime import datetime
import numpy as np
import os
import sys

# استيراد المكتبات اللازمة لمعالجة اللغة العربية
import arabic_reshaper
from bidi.algorithm import get_display

# إضافة المسار الجذر للمشروع إلى مسار البحث
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

# استيراد المحللات لجلب البيانات الحقيقية
from modules.reporting.financial_analyzer import FinancialAnalyzer
from modules.reporting.operational_analyzer import OperationalAnalyzer

# ===================================================================
# ويدجت مخصص لعرض مؤشرات الأداء بشكل احترافي
# ===================================================================
class KPIWidget(QFrame):
    def __init__(self, icon_char, title, value, color, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setFrameShadow(QFrame.Shadow.Raised)
        self.setMinimumSize(220, 110)
        
        main_layout = QHBoxLayout(self)
        
        icon_label = QLabel(icon_char)
        icon_font = QFont()
        icon_font.setPointSize(28)
        icon_label.setFont(icon_font)
        icon_label.setStyleSheet(f"color: {color};")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        text_layout = QVBoxLayout()
        text_layout.setSpacing(5)
        
        title_label = QLabel(title)
        title_font = QFont()
        title_font.setPointSize(11)
        title_label.setFont(title_font)
        title_label.setStyleSheet("color: #555;")
        
        value_label = QLabel(value)
        value_font = QFont()
        value_font.setPointSize(16)
        value_font.setBold(True)
        value_label.setFont(value_font)
        value_label.setStyleSheet(f"color: #111;")

        text_layout.addWidget(title_label, alignment=Qt.AlignmentFlag.AlignRight)
        text_layout.addWidget(value_label, alignment=Qt.AlignmentFlag.AlignRight)
        text_layout.addStretch()

        main_layout.addLayout(text_layout)
        main_layout.addWidget(icon_label, alignment=Qt.AlignmentFlag.AlignCenter)
        
        self.setStyleSheet("""
            QFrame {
                background-color: #FFFFFF;
                border: 1px solid #E0E0E0;
                border-radius: 8px;
            }
        """)

# ===================================================================
# الفئة الرئيسية لمولد لوحات التحكم (النسخة النهائية)
# ===================================================================
class DashboardGenerator:

    def __init__(self):
        self.financial_analyzer = FinancialAnalyzer()
        self.operational_analyzer = OperationalAnalyzer()
        plt.style.use('seaborn-v0_8-whitegrid')
        plt.rcParams['font.family'] = 'Tahoma'

    def create_ui(self):
        main_widget = QWidget()
        main_layout = QVBoxLayout(main_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(15)

        criteria_frame = QFrame()
        criteria_frame.setFrameShape(QFrame.Shape.StyledPanel)
        criteria_layout = QFormLayout(criteria_frame)
        criteria_layout.setContentsMargins(15, 15, 15, 15)
        
        self.dashboard_type_combo = QComboBox()
        self.dashboard_type_combo.addItems(["لوحة التحكم الرئيسية", "لوحة تحكم المبيعات", "لوحة تحكم المشتريات", "لوحة تحكم المخزون", "لوحة تحكم مالية"])
        
        date_layout = QHBoxLayout()
        self.from_date_edit = QDateEdit(calendarPopup=True)
        self.from_date_edit.setDate(QDate(QDate.currentDate().year(), 1, 1))
        self.to_date_edit = QDateEdit(calendarPopup=True)
        self.to_date_edit.setDate(QDate.currentDate())
        date_layout.addWidget(QLabel("من:"))
        date_layout.addWidget(self.from_date_edit)
        date_layout.addWidget(QLabel("إلى:"))
        date_layout.addWidget(self.to_date_edit)
        
        update_button = QPushButton(" تحديث البيانات ")
        update_button.clicked.connect(self.update_dashboard)
        
        criteria_layout.addRow(QLabel("اختر لوحة التحكم:"), self.dashboard_type_combo)
        criteria_layout.addRow(QLabel("حدد الفترة:"), date_layout)
        criteria_layout.addRow("", update_button)
        
        main_layout.addWidget(criteria_frame)
        
        dashboard_scroll = QScrollArea()
        dashboard_scroll.setWidgetResizable(True)
        dashboard_scroll.setStyleSheet("QScrollArea { border: none; }")

        self.dashboard_content_widget = QWidget()
        self.dashboard_layout = QVBoxLayout(self.dashboard_content_widget)
        self.dashboard_layout.setAlignment(Qt.AlignmentFlag.AlignTop) # محاذاة المحتوى للأعلى
        self.dashboard_layout.setSpacing(20)

        self.kpi_layout = QHBoxLayout()
        self.charts_layout = QGridLayout()
        self.charts_layout.setSpacing(15)
        
        self.dashboard_layout.addLayout(self.kpi_layout)
        self.dashboard_layout.addLayout(self.charts_layout)
        
        dashboard_scroll.setWidget(self.dashboard_content_widget)
        main_layout.addWidget(dashboard_scroll)
        
        #self.update_dashboard()
        QTimer.singleShot(50, self.update_dashboard)
        return main_widget

    def clear_layout(self, layout):
        while layout.count():
            child = layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
            elif child.layout():
                self.clear_layout(child.layout())
            elif child.spacerItem():
                layout.removeItem(child)


    def update_dashboard(self):
        dashboard_type = self.dashboard_type_combo.currentText()
        from_date = self.from_date_edit.date().toString("yyyy-MM-dd")
        to_date = self.to_date_edit.date().toString("yyyy-MM-dd")

        self.clear_layout(self.kpi_layout)
        self.clear_layout(self.charts_layout)
        
        if dashboard_type == "لوحة التحكم الرئيسية":
            self.create_main_dashboard(from_date, to_date)
        elif dashboard_type == "لوحة تحكم المبيعات":
            self.create_sales_dashboard(from_date, to_date)
        elif dashboard_type == "لوحة تحكم المشتريات":
            self.create_purchases_dashboard(from_date, to_date)
        elif dashboard_type == "لوحة تحكم المخزون":
            self.create_inventory_dashboard(to_date)
        elif dashboard_type == "لوحة تحكم مالية":
            self.create_financial_dashboard(from_date, to_date)

    def format_matplotlib_text(self, text):
        return get_display(arabic_reshaper.reshape(str(text)))

    def create_main_dashboard(self, from_date, to_date):
        sales_report = self.operational_analyzer.generate_sales_report(start_date=from_date, end_date=to_date, period_type='monthly')
        purchase_report = self.operational_analyzer.generate_purchase_report(start_date=from_date, end_date=to_date)
        income_statement = self.financial_analyzer.generate_income_statement(start_date=from_date, end_date=to_date)
        ar_report = self.operational_analyzer.generate_accounts_receivable_report(as_of_date=to_date)

        self.kpi_layout.addWidget(KPIWidget("💰", "إجمالي المبيعات", f"{sales_report.get('total_sales', 0):,.2f}", "#27AE60"))
        self.kpi_layout.addWidget(KPIWidget("📦", "إجمالي المشتريات", f"{purchase_report.get('total_purchases', 0):,.2f}", "#2980B9"))
        self.kpi_layout.addWidget(KPIWidget("📈", "صافي الربح", f"{income_statement.get('net_income', 0):,.2f}", "#F39C12"))
        self.kpi_layout.addWidget(KPIWidget("👥", "الذمم المدينة", f"{ar_report.get('total_receivables', 0):,.2f}", "#E74C3C"))
        self.kpi_layout.addSpacerItem(QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))

        sales_data = {"type": "bar", "x": [p['period'] for p in sales_report['sales_by_period']], "y": [p['total_sales'] for p in sales_report['sales_by_period']], "color": "#27AE60"}
        self.charts_layout.addWidget(self.create_chart_widget("المبيعات الشهرية", sales_data), 0, 0, 1, 1)

        ar_aging_data = {"type": "pie", "x": [a['age_category'] for a in ar_report['aging_summary']], "y": [a['total_amount'] for a in ar_report['aging_summary']]}
        self.charts_layout.addWidget(self.create_chart_widget("توزيع أعمار الذمم المدينة", ar_aging_data), 0, 1, 1, 1)

        # مثال لإضافة المزيد من المخططات لإظهار التمرير
        self.charts_layout.addWidget(self.create_chart_widget("مثال مخطط إضافي 1", sales_data), 1, 0, 1, 1)
        self.charts_layout.addWidget(self.create_chart_widget("مثال مخطط إضافي 2", ar_aging_data), 1, 1, 1, 1)
        self.charts_layout.addWidget(self.create_chart_widget("مثال مخطط إضافي 3", sales_data), 2, 0, 1, 1)
        self.charts_layout.addWidget(self.create_chart_widget("مثال مخطط إضافي 4", ar_aging_data), 2, 1, 1, 1)


    def create_sales_dashboard(self, from_date, to_date):
        sales_report = self.operational_analyzer.generate_sales_report(start_date=from_date, end_date=to_date, period_type='daily')
        top_customer = max(sales_report.get('sales_by_customer', []), key=lambda x: x['total_sales']) if sales_report.get('sales_by_customer') else {}

        self.kpi_layout.addWidget(KPIWidget("💵", "إجمالي المبيعات", f"{sales_report.get('total_sales', 0):,.2f}", "#1ABC9C"))
        self.kpi_layout.addWidget(KPIWidget("🧾", "عدد الفواتير", str(len(sales_report.get('sales_details',[]))), "#3498DB"))
        self.kpi_layout.addWidget(KPIWidget("📊", "متوسط الفاتورة", f"{sales_report.get('average_sale_value', 0):,.2f}", "#9B59B6"))
        self.kpi_layout.addWidget(KPIWidget("⭐", "العميل الأبرز", top_customer.get('customer_name', 'N/A'), "#E67E22"))
        self.kpi_layout.addSpacerItem(QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))

        sales_over_time = {"type": "line", "x": [p['period'] for p in sales_report['sales_by_period']], "y": [p['total_sales'] for p in sales_report['sales_by_period']], "color": "#1ABC9C"}
        self.charts_layout.addWidget(self.create_chart_widget("المبيعات عبر الزمن", sales_over_time), 0, 0, 1, 2)
        
        top_items = sorted(sales_report.get('sales_by_item', []), key=lambda x: x['total_sales'], reverse=True)[:5]
        top_items_data = {"type": "hbar", "x": [i['item_name'] for i in top_items], "y": [i['total_sales'] for i in top_items], "color": "#3498DB"}
        self.charts_layout.addWidget(self.create_chart_widget("الأصناف الأعلى مبيعاً", top_items_data), 1, 0, 1, 1)

        top_customers_data = {"type": "hbar", "x": [c['customer_name'] for c in sorted(sales_report.get('sales_by_customer', []), key=lambda x: x['total_sales'], reverse=True)[:5]], "y": [c['total_sales'] for c in sorted(sales_report.get('sales_by_customer', []), key=lambda x: x['total_sales'], reverse=True)[:5]], "color": "#9B59B6"}
        self.charts_layout.addWidget(self.create_chart_widget("العملاء الأكثر شراءً", top_customers_data), 1, 1, 1, 1)

    def create_purchases_dashboard(self, from_date, to_date):
        purchase_report = self.operational_analyzer.generate_purchase_report(start_date=from_date, end_date=to_date, period_type='daily')
        top_supplier = max(purchase_report.get('purchases_by_supplier', []), key=lambda x: x['total_purchases']) if purchase_report.get('purchases_by_supplier') else {}
        
        self.kpi_layout.addWidget(KPIWidget("🛒", "إجمالي المشتريات", f"{purchase_report.get('total_purchases', 0):,.2f}", "#34495E"))
        self.kpi_layout.addWidget(KPIWidget("📝", "عدد أوامر الشراء", str(len(purchase_report.get('purchase_details', []))), "#2ECC71"))
        self.kpi_layout.addWidget(KPIWidget("📉", "متوسط أمر الشراء", f"{purchase_report.get('average_purchase_value', 0):,.2f}", "#E74C3C"))
        self.kpi_layout.addWidget(KPIWidget("🚚", "المورد الأبرز", top_supplier.get('supplier_name', 'N/A'), "#F1C40F"))
        self.kpi_layout.addSpacerItem(QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))

        purchases_over_time = {"type": "line", "x": [p['period'] for p in purchase_report['purchases_by_period']], "y": [p['total_purchases'] for p in purchase_report['purchases_by_period']], "color": "#34495E"}
        self.charts_layout.addWidget(self.create_chart_widget("المشتريات عبر الزمن", purchases_over_time), 0, 0, 1, 2)
        
        top_items = sorted(purchase_report.get('purchases_by_item', []), key=lambda x: x['total_purchases'], reverse=True)[:5]
        top_items_data = {"type": "hbar", "x": [i['item_name'] for i in top_items], "y": [i['total_purchases'] for i in top_items], "color": "#2ECC71"}
        self.charts_layout.addWidget(self.create_chart_widget("الأصناف الأكثر شراءً", top_items_data), 1, 0, 1, 1)

        top_suppliers_data = {"type": "hbar", "x": [s['supplier_name'] for s in sorted(purchase_report.get('purchases_by_supplier', []), key=lambda x: x['total_purchases'], reverse=True)[:5]], "y": [s['total_purchases'] for s in sorted(purchase_report.get('purchases_by_supplier', []), key=lambda x: x['total_purchases'], reverse=True)[:5]], "color": "#E74C3C"}
        self.charts_layout.addWidget(self.create_chart_widget("الموردون الأكثر تعاملاً", top_suppliers_data), 1, 1, 1, 1)

    def create_inventory_dashboard(self, to_date):
        inventory_report = self.operational_analyzer.generate_inventory_report(as_of_date=to_date)
        
        self.kpi_layout.addWidget(KPIWidget("📦", "قيمة المخزون", f"{inventory_report.get('total_value', 0):,.2f}", "#8E44AD"))
        self.kpi_layout.addWidget(KPIWidget("🔢", "إجمالي الأصناف", str(inventory_report.get('total_items', 0)), "#2C3E50"))
        self.kpi_layout.addWidget(KPIWidget("⚠️", "أصناف منخفضة", str(len(inventory_report.get('low_stock_items', []))), "#D35400"))
        self.kpi_layout.addWidget(KPIWidget("🏢", "إجمالي الكمية", f"{inventory_report.get('total_quantity', 0):,.0f}", "#7F8C8D"))
        self.kpi_layout.addSpacerItem(QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))

        value_by_cat = {"type": "pie", "x": [c['category_name'] for c in inventory_report['inventory_by_category']], "y": [c['total_value'] for c in inventory_report['inventory_by_category']]}
        self.charts_layout.addWidget(self.create_chart_widget("قيمة المخزون حسب الفئة", value_by_cat), 0, 0, 1, 1)
        
        value_by_wh = {"type": "bar", "x": [w['warehouse_name'] for w in inventory_report['inventory_by_warehouse']], "y": [w['total_value'] for w in inventory_report['inventory_by_warehouse']], "color": "#2C3E50"}
        self.charts_layout.addWidget(self.create_chart_widget("قيمة المخزون حسب المستودع", value_by_wh), 0, 1, 1, 1)

        low_stock_table = self.create_table_widget(
            "الأصناف التي وصلت حد إعادة الطلب",
            inventory_report.get('low_stock_items', []),
            headers={'item_code': 'كود الصنف', 'item_name': 'اسم الصنف', 'current_quantity': 'الكمية الحالية', 'reorder_level': 'حد الطلب'}
        )
        self.charts_layout.addWidget(low_stock_table, 1, 0, 1, 2)

    def create_financial_dashboard(self, from_date, to_date):
        income = self.financial_analyzer.generate_income_statement(start_date=from_date, end_date=to_date)
        balance_sheet = self.financial_analyzer.generate_balance_sheet(as_of_date=to_date)
        cash_flow = self.operational_analyzer.generate_cash_flow_report(start_date=from_date, end_date=to_date)
        
        revenue = income.get('revenue', {}).get('total', 0)
        expenses = income.get('expenses', {}).get('total', 0)
        net_income = income.get('net_income', 0)

        self.kpi_layout.addWidget(KPIWidget("💰", "إجمالي الإيرادات", f"{revenue:,.2f}", "#27AE60"))
        self.kpi_layout.addWidget(KPIWidget("💳", "إجمالي المصروفات", f"{expenses:,.2f}", "#C0392B"))
        self.kpi_layout.addWidget(KPIWidget("💸", "صافي التدفق النقدي", f"{cash_flow.get('net_cash_flow', 0):,.2f}", "#2980B9"))
        self.kpi_layout.addWidget(KPIWidget("⚖️", "إجمالي الأصول", f"{balance_sheet.get('assets', {}).get('total', 0):,.2f}", "#8E44AD"))
        self.kpi_layout.addSpacerItem(QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))

        income_data = {"type": "bar", "x": ["الإيرادات", "المصروفات", "صافي الربح"], "y": [revenue, expenses, net_income], "color": ["#27AE60", "#C0392B", "#F39C12"]}
        self.charts_layout.addWidget(self.create_chart_widget("ملخص قائمة الدخل", income_data), 0, 0, 1, 1)

        balance_data = {"type": "pie", "x": ["الأصول", "الخصوم", "حقوق الملكية"], "y": [balance_sheet.get('assets', {}).get('total', 0), balance_sheet.get('liabilities', {}).get('total', 0), balance_sheet.get('equity', {}).get('total', 0)]}
        self.charts_layout.addWidget(self.create_chart_widget("هيكل الميزانية العمومية", balance_data), 0, 1, 1, 1)

        cash_flow_data = {"type": "bar", "x": [p['period'] for p in cash_flow.get('cash_flow_by_period', [])], "y": [p['net_cash_flow'] for p in cash_flow.get('cash_flow_by_period', [])], "color": "#2980B9"}
        self.charts_layout.addWidget(self.create_chart_widget("صافي التدفق النقدي الشهري", cash_flow_data), 1, 0, 1, 2)

    def create_chart_widget(self, title, data):
        chart_frame = QFrame()
        chart_frame.setFrameShape(QFrame.Shape.StyledPanel)
        chart_frame.setStyleSheet("background-color: #FFFFFF; border-radius: 8px;")
        
        # ==================== الحل الجذري والنهائي ====================
        # تحديد حد أدنى للارتفاع لمنع المخطط من التقلص
        chart_frame.setMinimumHeight(400)
        
        chart_layout = QVBoxLayout(chart_frame)

        title_label = QLabel(title)
        title_font = QFont()
        title_font.setPointSize(12)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chart_layout.addWidget(title_label)

        fig = Figure(figsize=(5, 4), dpi=100, facecolor='#FFFFFF')
        ax = fig.add_subplot(111)
        ax.set_facecolor('#FFFFFF')

        if not data or not data.get('x') or not isinstance(data.get('y'), list) or not any(y for y in data.get('y', [])):
            ax.text(0.5, 0.5, self.format_matplotlib_text('لا توجد بيانات لعرضها'), ha='center', va='center', fontsize=14)
        else:
            formatted_labels = [self.format_matplotlib_text(label) for label in data["x"]]
            
            chart_type = data.get("type", "bar")
            colors = data.get("color", "#2980B9")

            if chart_type == "bar":
                ax.bar(formatted_labels, data["y"], color=colors)
            elif chart_type == "hbar":
                ax.barh(formatted_labels, data["y"], color=colors)
                ax.invert_yaxis()
            elif chart_type == "line":
                ax.plot(formatted_labels, data["y"], marker='o', linestyle='-', color=colors)
            elif chart_type == "pie":
                non_zero_data = [(label, value) for label, value in zip(formatted_labels, data['y']) if value > 0]
                if non_zero_data:
                    pie_labels, pie_values = zip(*non_zero_data)
                    pie_colors = plt.cm.viridis(np.linspace(0, 1, len(pie_values)))
                    ax.pie(pie_values, labels=pie_labels, autopct='%1.1f%%', startangle=90, colors=pie_colors, textprops={'fontsize': 10})
                    ax.axis('equal')
            
            ax.tick_params(axis='x', rotation=15, labelsize=9)
            ax.tick_params(axis='y', labelsize=9)
            ax.yaxis.grid(True, linestyle='--', which='major', color='grey', alpha=0.5)

        fig.tight_layout(pad=2.0)
        canvas = FigureCanvas(fig)
        chart_layout.addWidget(canvas)
        return chart_frame
    
    def create_table_widget(self, title, data, headers):
        table_frame = QFrame()
        table_frame.setFrameShape(QFrame.Shape.StyledPanel)
        table_frame.setStyleSheet("background-color: #FFFFFF; border-radius: 8px;")
        
        # ==================== الحل الجذري والنهائي ====================
        # تحديد حد أدنى للارتفاع لمنع الجدول من التقلص
        table_frame.setMinimumHeight(300)

        table_layout = QVBoxLayout(table_frame)

        title_label = QLabel(title)
        title_font = QFont()
        title_font.setPointSize(12)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        table_layout.addWidget(title_label)

        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(list(headers.values()))
        
        if data:
            table.setRowCount(len(data))
            for row_idx, row_data in enumerate(data):
                for col_idx, key in enumerate(headers.keys()):
                    item = QTableWidgetItem(str(row_data.get(key, '')))
                    table.setItem(row_idx, col_idx, item)

        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table_layout.addWidget(table)
        return table_frame
