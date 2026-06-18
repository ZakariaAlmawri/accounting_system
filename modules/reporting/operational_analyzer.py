"""
وحدة تحليل البيانات التشغيلية لنظام التقارير والتحليلات
تتضمن الفئات والدوال المسؤولة عن معالجة وتحليل البيانات التشغيلية
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
import os

# إضافة المسار الجذر للمشروع إلى مسار البحث
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

# استيراد مدير البيانات
from modules.reporting.reporting_data_manager import ReportingDataManager

def convert_numpy_types(data):
    """
    دالة مساعدة لتحويل أنواع بيانات NumPy إلى أنواع Python الأصلية بشكل متكرر.
    هذا يحل مشكلة "Object of type int64 is not JSON serializable".
    """
    if isinstance(data, dict):
        return {k: convert_numpy_types(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [convert_numpy_types(i) for i in data]
    elif isinstance(data, np.integer):
        return int(data)
    elif isinstance(data, np.floating):
        return float(data)
    elif isinstance(data, np.bool_):
        return bool(data)
    elif isinstance(data, pd.Timestamp):
        return data.to_pydatetime()
    return data


class OperationalAnalyzer:
    """
    فئة لتحليل البيانات التشغيلية وإعداد التقارير التشغيلية
    """
    
    def __init__(self):
        """تهيئة محلل البيانات التشغيلية"""
        self.data_manager = ReportingDataManager()

    
    
    def generate_sales_report(self, start_date=None, end_date=None, customer_id=None, item_id=None, period_type='monthly'):
        """
        إنشاء تقرير المبيعات
        """
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        if not start_date:
            start_date = datetime(datetime.now().year, 1, 1).strftime('%Y-%m-%d')
        
        sales_data = self.data_manager.get_sales_data(
            start_date=start_date,
            end_date=end_date,
            customer_id=customer_id,
            item_id=item_id
        )
        
        sales_df = self.data_manager.convert_to_dataframe(sales_data)
        
        if sales_df.empty:
            return {
                'report_title': 'تقرير المبيعات', 'start_date': start_date, 'end_date': end_date,
                'total_sales': 0, 'total_items_sold': 0, 'average_sale_value': 0,
                'sales_by_period': [], 'sales_by_customer': [], 'sales_by_item': [], 'sales_details': []
            }
        
        sales_df['invoice_date'] = pd.to_datetime(sales_df['invoice_date'])
        
        # نستخدم total_amount من الفاتورة نفسها لضمان عدم حساب الفاتورة الواحدة عدة مرات
        total_sales = sales_df.drop_duplicates(subset=['invoice_id'])['total_amount'].sum()
        total_items_sold = sales_df['quantity'].sum()
        average_sale_value = total_sales / len(sales_df['invoice_id'].unique()) if len(sales_df['invoice_id'].unique()) > 0 else 0
        
        sales_by_period_df = self._group_by_period(sales_df.drop_duplicates(subset=['invoice_id']), 'invoice_date', period_type)
        sales_by_period = []
        
        for period, group in sales_by_period_df:
            period_data = {
                'period': period.strftime('%Y-%m-%d') if not isinstance(period, str) else period,
                'total_sales': group['total_amount'].sum(),
                'invoice_count': len(group['invoice_id'].unique())
            }
            sales_by_period.append(period_data)
        
        sales_by_customer_df = sales_df.groupby(['customer_id', 'customer_name']).agg(
            total_sales=('total_amount', lambda x: sales_df.loc[x.index].drop_duplicates('invoice_id')['total_amount'].sum()),
            total_items_sold=('quantity', 'sum'),
            invoice_count=('invoice_id', pd.Series.nunique)
        ).reset_index()
        
        sales_by_customer = sales_by_customer_df.to_dict('records')
        
        sales_by_item_df = sales_df.groupby(['item_id', 'item_code', 'item_name']).agg(
            total_sales=('line_total', 'sum'),
            quantity_sold=('quantity', 'sum'),
            invoice_count=('invoice_id', pd.Series.nunique)
        ).reset_index()
        
        sales_by_item = sales_by_item_df.to_dict('records')
        sales_details = sales_df.to_dict('records')

        return {
            'report_title': 'تقرير المبيعات', 'start_date': start_date, 'end_date': end_date,
            'total_sales': total_sales, 'total_items_sold': total_items_sold, 'average_sale_value': average_sale_value,
            'sales_by_period': sales_by_period, 'sales_by_customer': sales_by_customer,
            'sales_by_item': sales_by_item, 'sales_details': sales_details
        }
    
    def generate_purchase_report(self, start_date=None, end_date=None, supplier_id=None, item_id=None, period_type='monthly'):
        """
        إنشاء تقرير المشتريات
        """
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        if not start_date:
            start_date = datetime(datetime.now().year, 1, 1).strftime('%Y-%m-%d')
        
        purchase_data = self.data_manager.get_purchase_data(
            start_date=start_date, end_date=end_date, supplier_id=supplier_id, item_id=item_id
        )
        purchase_df = self.data_manager.convert_to_dataframe(purchase_data)
        
        if purchase_df.empty:
            return {
                'report_title': 'تقرير المشتريات', 'start_date': start_date, 'end_date': end_date,
                'total_purchases': 0, 'total_items_purchased': 0, 'average_purchase_value': 0,
                'purchases_by_period': [], 'purchases_by_supplier': [], 'purchases_by_item': [], 'purchase_details': []
            }
            
        purchase_df['order_date'] = pd.to_datetime(purchase_df['order_date'])
        
        total_purchases = purchase_df.drop_duplicates(subset=['order_id'])['total_amount'].sum()
        total_items_purchased = purchase_df['quantity_in_selected_unit'].sum()
        average_purchase_value = total_purchases / len(purchase_df['order_id'].unique()) if len(purchase_df['order_id'].unique()) > 0 else 0
        
        purchases_by_period_df = self._group_by_period(purchase_df.drop_duplicates(subset=['order_id']), 'order_date', period_type)
        purchases_by_period = [
            {'period': period.strftime('%Y-%m-%d') if not isinstance(period, str) else period,
             'total_purchases': group['total_amount'].sum(),
             'order_count': len(group['order_id'].unique())}
            for period, group in purchases_by_period_df
        ]
        
        purchases_by_supplier_df = purchase_df.groupby(['supplier_id', 'supplier_name']).agg(
            total_purchases=('total_amount', lambda x: purchase_df.loc[x.index].drop_duplicates('order_id')['total_amount'].sum()),
            total_items_purchased=('quantity_in_selected_unit', 'sum'),
            order_count=('order_id', pd.Series.nunique)
        ).reset_index()
        purchases_by_supplier = purchases_by_supplier_df.to_dict('records')
        
        purchases_by_item_df = purchase_df.groupby(['item_id', 'item_code', 'item_name']).agg(
            total_purchases=('line_total', 'sum'),
            quantity_purchased=('quantity_in_selected_unit', 'sum'),
            order_count=('order_id', pd.Series.nunique)
        ).reset_index()
        purchases_by_item = purchases_by_item_df.to_dict('records')
        purchase_details = purchase_df.to_dict('records')

        return {
            'report_title': 'تقرير المشتريات', 'start_date': start_date, 'end_date': end_date,
            'total_purchases': total_purchases, 'total_items_purchased': total_items_purchased,
            'average_purchase_value': average_purchase_value, 'purchases_by_period': purchases_by_period,
            'purchases_by_supplier': purchases_by_supplier, 'purchases_by_item': purchases_by_item,
            'purchase_details': purchase_details
        }

    def generate_inventory_report(self, warehouse_id=None, item_id=None, as_of_date=None):
        """
        إنشاء تقرير المخزون مع إعادة منطق التلخيص
        """
        if not as_of_date:
            as_of_date = datetime.now().strftime('%Y-%m-%d')
        
        inventory_data = self.data_manager.get_inventory_data(warehouse_id=warehouse_id, item_id=item_id, as_of_date=as_of_date)
        inventory_df = self.data_manager.convert_to_dataframe(inventory_data)
        
        if inventory_df.empty:
            return {
                'report_title': 'تقرير المخزون', 'as_of_date': as_of_date, 'total_items': 0,
                'total_quantity': 0, 'total_value': 0, 'inventory_by_warehouse': [],
                'inventory_by_category': [], 'low_stock_items': [], 'inventory_details': []
            }
        
        # التأكد من وجود الأعمدة اللازمة وأنها رقمية
        for col in ['current_quantity', 'default_purchase_price', 'reorder_level']:
            if col not in inventory_df.columns:
                inventory_df[col] = 0
            inventory_df[col] = pd.to_numeric(inventory_df[col], errors='coerce').fillna(0)

        inventory_df['item_value'] = inventory_df['current_quantity'] * inventory_df['default_purchase_price']
        total_items = len(inventory_df['item_id'].unique())
        total_quantity = inventory_df['current_quantity'].sum()
        total_value = inventory_df['item_value'].sum()
        
        # ================== الحل للمشكلة ==================
        # إعادة إضافة منطق التلخيص المفقود
        
        # تجميع حسب المستودع
        inventory_by_warehouse_df = inventory_df.groupby(['warehouse_id', 'warehouse_name']).agg(
            total_quantity=('current_quantity', 'sum'),
            total_value=('item_value', 'sum'),
            item_count=('item_id', pd.Series.nunique)
        ).reset_index()
        
        # تجميع حسب فئة الصنف
        inventory_by_category_df = inventory_df.groupby(['item_category_id', 'category_name']).agg(
            total_quantity=('current_quantity', 'sum'),
            total_value=('item_value', 'sum'),
            item_count=('item_id', pd.Series.nunique)
        ).reset_index()
        
        # تحديد الأصناف منخفضة المخزون
        low_stock_items_df = inventory_df[inventory_df['current_quantity'] <= inventory_df['reorder_level']]
        
        # =================================================

        result = {
            'report_title': 'تقرير المخزون', 'as_of_date': as_of_date,
            'total_items': total_items, 
            'total_quantity': total_quantity, 
            'total_value': total_value,
            'inventory_by_warehouse': inventory_by_warehouse_df.to_dict('records'),
            'inventory_by_category': inventory_by_category_df.to_dict('records'),
            'low_stock_items': low_stock_items_df.to_dict('records'),
            'inventory_details': inventory_df.to_dict('records')
        }

        return convert_numpy_types(result)

    def generate_accounts_receivable_report(self, as_of_date=None, customer_id=None):
        """
        إنشاء تقرير الذمم المدينة مع التأكد من تحويل التواريخ.
        """
        if not as_of_date:
            as_of_date = datetime.now().strftime('%Y-%m-%d')
        
        receivables_data = self.data_manager.get_accounts_receivable(as_of_date=as_of_date, customer_id=customer_id)
        receivables_df = self.data_manager.convert_to_dataframe(receivables_data)
        
        if receivables_df.empty:
            return {'report_title': 'تقرير الذمم المدينة', 'as_of_date': as_of_date, 'total_receivables': 0, 'total_overdue': 0, 'aging_summary': [], 'receivables_details': []}
        
        # ================== الحل للمشكلة ==================
        # تحويل أعمدة التاريخ النصية إلى كائنات تاريخ حقيقية
        receivables_df['invoice_date'] = pd.to_datetime(receivables_df['invoice_date'])
        receivables_df['due_date'] = pd.to_datetime(receivables_df['due_date'])
        # =================================================

        receivables_df['days_overdue'] = receivables_df['days_overdue'].apply(lambda x: max(0, x))
        total_receivables = receivables_df['balance'].sum()
        total_overdue = receivables_df[receivables_df['days_overdue'] > 0]['balance'].sum()
        
        bins = [-np.inf, 0, 30, 60, 90, np.inf]
        labels = ['حالي', '1-30 يوم', '31-60 يوم', '61-90 يوم', 'أكثر من 90 يوم']
        receivables_df['age_category'] = pd.cut(receivables_df['days_overdue'], bins=bins, labels=labels, right=True)
        
        aging_summary_df = receivables_df.groupby('age_category', observed=False).agg(total_amount=('balance', 'sum')).reset_index()
        aging_summary_df['age_category'] = aging_summary_df['age_category'].astype(str)

        result = {
            'report_title': 'تقرير الذمم المدينة', 'as_of_date': as_of_date,
            'total_receivables': total_receivables, 'total_overdue': total_overdue,
            'aging_summary': aging_summary_df.to_dict('records'),
            'receivables_details': receivables_df.to_dict('records')
        }
        return convert_numpy_types(result)
 
    
    def generate_accounts_payable_report(self, as_of_date=None, supplier_id=None):
        """
        إنشاء تقرير الذمم الدائنة مع التأكد من تحويل التواريخ.
        """
        if not as_of_date:
            as_of_date = datetime.now().strftime('%Y-%m-%d')
        
        payables_data = self.data_manager.get_accounts_payable(as_of_date=as_of_date, supplier_id=supplier_id)
        payables_df = self.data_manager.convert_to_dataframe(payables_data)
        
        if payables_df.empty:
            return {'report_title': 'تقرير الذمم الدائنة', 'as_of_date': as_of_date, 'total_payables': 0, 'total_overdue': 0, 'aging_summary': [], 'payables_details': []}
        
        # ================== الحل للمشكلة ==================
        # تحويل أعمدة التاريخ النصية إلى كائنات تاريخ حقيقية
        payables_df['bill_date'] = pd.to_datetime(payables_df['bill_date'])
        payables_df['due_date'] = pd.to_datetime(payables_df['due_date'])
        # =================================================

        payables_df['days_overdue'] = payables_df['days_overdue'].apply(lambda x: max(0, x))
        total_payables = payables_df['balance'].sum()
        total_overdue = payables_df[payables_df['days_overdue'] > 0]['balance'].sum()
        
        bins = [-np.inf, 0, 30, 60, 90, np.inf]
        labels = ['حالي', '1-30 يوم', '31-60 يوم', '61-90 يوم', 'أكثر من 90 يوم']
        payables_df['age_category'] = pd.cut(payables_df['days_overdue'], bins=bins, labels=labels, right=True)
        
        aging_summary_df = payables_df.groupby('age_category', observed=False).agg(total_amount=('balance', 'sum')).reset_index()
        aging_summary_df['age_category'] = aging_summary_df['age_category'].astype(str)

        result = {
            'report_title': 'تقرير الذمم الدائنة', 'as_of_date': as_of_date,
            'total_payables': total_payables, 'total_overdue': total_overdue,
            'aging_summary': aging_summary_df.to_dict('records'),
            'payables_details': payables_df.to_dict('records')
        }
        return convert_numpy_types(result)

    
    def generate_cash_flow_report(self, start_date=None, end_date=None, period_type='monthly'):
        """
        إنشاء تقرير الحركة النقدية
        """
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        if not start_date:
            start_date = datetime(datetime.now().year, 1, 1).strftime('%Y-%m-%d')
        
        cash_flow_data = self.data_manager.get_cash_flow(
            start_date=start_date, end_date=end_date
        )
        cash_flow_df = self.data_manager.convert_to_dataframe(cash_flow_data)
        
        if cash_flow_df.empty:
            return {
                'report_title': 'تقرير الحركة النقدية', 'start_date': start_date, 'end_date': end_date,
                'total_receipts': 0, 'total_payments': 0, 'net_cash_flow': 0,
                'cash_flow_by_period': [], 'cash_flow_details': []
            }
        
        cash_flow_df['voucher_date'] = pd.to_datetime(cash_flow_df['voucher_date'])
        
        receipts_df = cash_flow_df[cash_flow_df['transaction_type'] == 'Receipt']
        payments_df = cash_flow_df[cash_flow_df['transaction_type'] == 'Payment']
        
        total_receipts = receipts_df['amount'].sum() if not receipts_df.empty else 0
        total_payments = payments_df['amount'].sum() if not payments_df.empty else 0
        net_cash_flow = total_receipts - total_payments
        
        cash_flow_by_period_df = self._group_by_period(cash_flow_df, 'voucher_date', period_type)
        cash_flow_by_period = []
        for period, group in cash_flow_by_period_df:
            period_receipts = group[group['transaction_type'] == 'Receipt']['amount'].sum()
            period_payments = group[group['transaction_type'] == 'Payment']['amount'].sum()
            
            period_data = {
                'period': period.strftime('%Y-%m-%d') if not isinstance(period, str) else period,
                'receipts': period_receipts,
                'payments': period_payments,
                'net_cash_flow': period_receipts - period_payments
            }
            cash_flow_by_period.append(period_data)
        
        cash_flow_details = cash_flow_df.to_dict('records')
        
        return {
            'report_title': 'تقرير الحركة النقدية', 'start_date': start_date, 'end_date': end_date,
            'total_receipts': total_receipts, 'total_payments': total_payments, 'net_cash_flow': net_cash_flow,
            'cash_flow_by_period': cash_flow_by_period, 'cash_flow_details': cash_flow_details
        }

    def generate_shift_inventory_report(self, start_date=None, end_date=None, warehouse_id=None):
        """
        إنشاء تقرير جرد الوردية
        """
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        if not start_date:
            start_date = (datetime.strptime(end_date, '%Y-%m-%d') - timedelta(days=1)).strftime('%Y-%m-%d')

        start_inventory_data = self.data_manager.get_inventory_data(
            warehouse_id=warehouse_id, as_of_date=start_date
        )
        end_inventory_data = self.data_manager.get_inventory_data(
            warehouse_id=warehouse_id, as_of_date=end_date
        )
        start_inventory_df = self.data_manager.convert_to_dataframe(start_inventory_data)
        end_inventory_df = self.data_manager.convert_to_dataframe(end_inventory_data)

        if start_inventory_df.empty and end_inventory_df.empty:
            return {
                'report_title': 'تقرير جرد الوردية', 'start_date': start_date, 'end_date': end_date,
                'warehouse_id': warehouse_id, 'total_items': 0, 'total_quantity_start': 0,
                'total_quantity_end': 0, 'total_quantity_difference': 0, 'inventory_changes': []
            }
        
        merged_df = pd.merge(
            start_inventory_df, end_inventory_df,
            on=['item_id', 'item_code', 'item_name', 'warehouse_id', 'warehouse_name', 'uom_name', 'default_purchase_price'],
            how='outer', suffixes=('_start', '_end')
        ).fillna(0)
        
        merged_df['quantity_difference'] = merged_df['current_quantity_end'] - merged_df['current_quantity_start']
        
        total_items = len(merged_df)
        total_quantity_start = merged_df['current_quantity_start'].sum()
        total_quantity_end = merged_df['current_quantity_end'].sum()
        total_quantity_difference = merged_df['quantity_difference'].sum()
        
        merged_df['value_difference'] = merged_df['quantity_difference'] * merged_df['default_purchase_price']
        inventory_changes = merged_df.to_dict('records')

        return {
            'report_title': 'تقرير جرد الوردية', 'start_date': start_date, 'end_date': end_date,
            'warehouse_id': warehouse_id, 'total_items': total_items, 'total_quantity_start': total_quantity_start,
            'total_quantity_end': total_quantity_end, 'total_quantity_difference': total_quantity_difference,
            'inventory_changes': inventory_changes
        }
    
    def _group_by_period(self, df, date_column, period_type):
        """
        تجميع البيانات حسب الفترة الزمنية
        """
        freq_map = {'daily': 'D', 'weekly': 'W-MON', 'monthly': 'M', 'quarterly': 'Q', 'yearly': 'A'}
        freq = freq_map.get(period_type, 'M') # Default to monthly
        
        return df.groupby(df[date_column].dt.to_period(freq))