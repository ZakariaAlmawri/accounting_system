"""
وحدة تحليل البيانات المالية لنظام التقارير والتحليلات
تتضمن الفئات والدوال المسؤولة عن معالجة وتحليل البيانات المالية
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

class FinancialAnalyzer:
    """
    فئة لتحليل البيانات المالية وإعداد التقارير المالية الرئيسية
    """
    
    def __init__(self):
        """تهيئة محلل البيانات المالية"""
        self.data_manager = ReportingDataManager()
    
    def generate_income_statement(self, start_date=None, end_date=None):
        """
        إنشاء قائمة الدخل (قائمة الأرباح والخسائر)
        """
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        if not start_date:
            start_date = datetime(datetime.now().year, 1, 1).strftime('%Y-%m-%d')
        
        revenue_data = self.data_manager.get_account_balances(start_date=start_date, end_date=end_date, account_type='Revenue')
        expense_data = self.data_manager.get_account_balances(start_date=start_date, end_date=end_date, account_type='Expenses')
        
        revenue_df = self.data_manager.convert_to_dataframe(revenue_data)
        expense_df = self.data_manager.convert_to_dataframe(expense_data)
        
        total_revenue = revenue_df['balance'].sum() if not revenue_df.empty else 0
        total_expenses = expense_df['balance'].sum() if not expense_df.empty else 0
        net_income = total_revenue - total_expenses
        
        income_statement = {
            'report_title': 'قائمة الدخل',
            'start_date': start_date,
            'end_date': end_date,
            'revenue': {
                'accounts': revenue_df.to_dict('records'),
                'total': total_revenue
            },
            'expenses': {
                'accounts': expense_df.to_dict('records'),
                'total': total_expenses
            },
            'net_income': net_income
        }
        
        return convert_numpy_types(income_statement)
    
    
    def generate_balance_sheet(self, as_of_date=None):
        """
        إنشاء قائمة المركز المالي (الميزانية العمومية)
        """
        if not as_of_date:
            as_of_date = datetime.now().strftime('%Y-%m-%d')
        
        assets_data = self.data_manager.get_account_balances(as_of_date=as_of_date, account_type='Assets')
        liabilities_data = self.data_manager.get_account_balances(as_of_date=as_of_date, account_type='Liabilities')
        equity_data = self.data_manager.get_account_balances(as_of_date=as_of_date, account_type='Equity')
        
        assets_df = self.data_manager.convert_to_dataframe(assets_data)
        liabilities_df = self.data_manager.convert_to_dataframe(liabilities_data)
        equity_df = self.data_manager.convert_to_dataframe(equity_data)
        
        total_assets = assets_df['balance'].sum() if not assets_df.empty else 0
        total_liabilities = liabilities_df['balance'].sum() if not liabilities_df.empty else 0
        total_equity = equity_df['balance'].sum() if not equity_df.empty else 0
        
        balance_sheet = {
            'report_title': 'قائمة المركز المالي',
            'as_of_date': as_of_date,
            'assets': {
                'accounts': assets_df.to_dict('records'),
                'total': total_assets
            },
            'liabilities': {
                'accounts': liabilities_df.to_dict('records'),
                'total': total_liabilities
            },
            'equity': {
                'accounts': equity_df.to_dict('records'),
                'total': total_equity
            },
            'liabilities_and_equity_total': total_liabilities + total_equity
        }
        
        return convert_numpy_types(balance_sheet)


    
    def generate_cash_flow_statement(self, start_date=None, end_date=None, comparative=False, prev_period=False):
        """
        إنشاء قائمة التدفقات النقدية
        
        المعلمات:
            start_date (str): تاريخ البداية بتنسيق 'YYYY-MM-DD'
            end_date (str): تاريخ النهاية بتنسيق 'YYYY-MM-DD'
            comparative (bool): إذا كان True، يتم إنشاء تقرير مقارن مع الفترة السابقة
            prev_period (bool): إذا كان True، يتم استخدام الفترة السابقة بدلاً من نفس الفترة من العام السابق
        
        العائد:
            dict: قاموس يحتوي على بيانات قائمة التدفقات النقدية
        """
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        if not start_date:
            # افتراضياً، استخدم بداية السنة الحالية
            start_date = datetime(datetime.now().year, 1, 1).strftime('%Y-%m-%d')
        
        # استرجاع بيانات التدفق النقدي
        cash_flow_data = self.data_manager.get_cash_flow(start_date=start_date, end_date=end_date)
        
        # تحويل البيانات إلى إطار بيانات
        cash_flow_df = self.data_manager.convert_to_dataframe(cash_flow_data)
        
        # تصنيف التدفقات النقدية
        operating_activities = []
        investing_activities = []
        financing_activities = []
        
        if not cash_flow_df.empty:
            # تصنيف التدفقات النقدية بناءً على الوصف أو نوع المعاملة
            # هذا تصنيف بسيط، يمكن تحسينه بناءً على بيانات أكثر تفصيلاً
            
            # افتراضياً، نعتبر جميع الإيصالات من العملاء كأنشطة تشغيلية
            # وجميع المدفوعات للموردين كأنشطة تشغيلية أيضاً
            
            for _, row in cash_flow_df.iterrows():
                transaction = row.to_dict()
                
                # تصنيف بسيط بناءً على نوع المعاملة والوصف
                if transaction['transaction_type'] == 'Receipt':
                    if 'customer' in transaction.get('description', '').lower():
                        operating_activities.append(transaction)
                    elif 'investment' in transaction.get('description', '').lower() or 'asset' in transaction.get('description', '').lower():
                        investing_activities.append(transaction)
                    elif 'loan' in transaction.get('description', '').lower() or 'capital' in transaction.get('description', '').lower():
                        financing_activities.append(transaction)
                    else:
                        operating_activities.append(transaction)
                else:  # Payment
                    if 'supplier' in transaction.get('description', '').lower() or 'expense' in transaction.get('description', '').lower():
                        operating_activities.append(transaction)
                    elif 'purchase' in transaction.get('description', '').lower() and ('asset' in transaction.get('description', '').lower() or 'equipment' in transaction.get('description', '').lower()):
                        investing_activities.append(transaction)
                    elif 'loan' in transaction.get('description', '').lower() or 'dividend' in transaction.get('description', '').lower():
                        financing_activities.append(transaction)
                    else:
                        operating_activities.append(transaction)
        
        # حساب إجمالي التدفقات النقدية لكل نوع
        operating_total = sum(item['amount'] if item['transaction_type'] == 'Receipt' else -item['amount'] for item in operating_activities)
        investing_total = sum(item['amount'] if item['transaction_type'] == 'Receipt' else -item['amount'] for item in investing_activities)
        financing_total = sum(item['amount'] if item['transaction_type'] == 'Receipt' else -item['amount'] for item in financing_activities)
        
        # حساب صافي التغير في النقد
        net_change = operating_total + investing_total + financing_total
        
        # إعداد بيانات قائمة التدفقات النقدية
        cash_flow_statement = {
            'report_title': 'قائمة التدفقات النقدية',
            'start_date': start_date,
            'end_date': end_date,
            'operating_activities': {
                'transactions': operating_activities,
                'total': operating_total
            },
            'investing_activities': {
                'transactions': investing_activities,
                'total': investing_total
            },
            'financing_activities': {
                'transactions': financing_activities,
                'total': financing_total
            },
            'net_change': net_change
        }
        
        # إذا كان التقرير مقارناً، أضف بيانات الفترة السابقة
        if comparative:
            # حساب الفترة السابقة
            if prev_period:
                # استخدام الفترة السابقة (نفس المدة)
                current_start = datetime.strptime(start_date, '%Y-%m-%d')
                current_end = datetime.strptime(end_date, '%Y-%m-%d')
                period_length = (current_end - current_start).days
                
                prev_end = current_start - timedelta(days=1)
                prev_start = prev_end - timedelta(days=period_length)
                
                prev_start_date = prev_start.strftime('%Y-%m-%d')
                prev_end_date = prev_end.strftime('%Y-%m-%d')
            else:
                # استخدام نفس الفترة من العام السابق
                current_start = datetime.strptime(start_date, '%Y-%m-%d')
                current_end = datetime.strptime(end_date, '%Y-%m-%d')
                
                prev_start = datetime(current_start.year - 1, current_start.month, current_start.day)
                prev_end = datetime(current_end.year - 1, current_end.month, current_end.day)
                
                prev_start_date = prev_start.strftime('%Y-%m-%d')
                prev_end_date = prev_end.strftime('%Y-%m-%d')
            
            # استرجاع بيانات الفترة السابقة
            prev_cash_flow_data = self.data_manager.get_cash_flow(start_date=prev_start_date, end_date=prev_end_date)
            
            # تحويل البيانات إلى إطار بيانات
            prev_cash_flow_df = self.data_manager.convert_to_dataframe(prev_cash_flow_data)
            
            # تصنيف التدفقات النقدية للفترة السابقة
            prev_operating_activities = []
            prev_investing_activities = []
            prev_financing_activities = []
            
            if not prev_cash_flow_df.empty:
                for _, row in prev_cash_flow_df.iterrows():
                    transaction = row.to_dict()
                    
                    # نفس منطق التصنيف المستخدم للفترة الحالية
                    if transaction['transaction_type'] == 'Receipt':
                        if 'customer' in transaction.get('description', '').lower():
                            prev_operating_activities.append(transaction)
                        elif 'investment' in transaction.get('description', '').lower() or 'asset' in transaction.get('description', '').lower():
                            prev_investing_activities.append(transaction)
                        elif 'loan' in transaction.get('description', '').lower() or 'capital' in transaction.get('description', '').lower():
                            prev_financing_activities.append(transaction)
                        else:
                            prev_operating_activities.append(transaction)
                    else:  # Payment
                        if 'supplier' in transaction.get('description', '').lower() or 'expense' in transaction.get('description', '').lower():
                            prev_operating_activities.append(transaction)
                        elif 'purchase' in transaction.get('description', '').lower() and ('asset' in transaction.get('description', '').lower() or 'equipment' in transaction.get('description', '').lower()):
                            prev_investing_activities.append(transaction)
                        elif 'loan' in transaction.get('description', '').lower() or 'dividend' in transaction.get('description', '').lower():
                            prev_financing_activities.append(transaction)
                        else:
                            prev_operating_activities.append(transaction)
            
            # حساب إجمالي التدفقات النقدية لكل نوع للفترة السابقة
            prev_operating_total = sum(item['amount'] if item['transaction_type'] == 'Receipt' else -item['amount'] for item in prev_operating_activities)
            prev_investing_total = sum(item['amount'] if item['transaction_type'] == 'Receipt' else -item['amount'] for item in prev_investing_activities)
            prev_financing_total = sum(item['amount'] if item['transaction_type'] == 'Receipt' else -item['amount'] for item in prev_financing_activities)
            
            # حساب صافي التغير في النقد للفترة السابقة
            prev_net_change = prev_operating_total + prev_investing_total + prev_financing_total
            
            # إضافة بيانات الفترة السابقة إلى قائمة التدفقات النقدية
            cash_flow_statement['comparative'] = {
                'start_date': prev_start_date,
                'end_date': prev_end_date,
                'operating_activities': {
                    'transactions': prev_operating_activities,
                    'total': prev_operating_total
                },
                'investing_activities': {
                    'transactions': prev_investing_activities,
                    'total': prev_investing_total
                },
                'financing_activities': {
                    'transactions': prev_financing_activities,
                    'total': prev_financing_total
                },
                'net_change': prev_net_change
            }
            
            # حساب نسب التغيير
            cash_flow_statement['change'] = {
                'operating_activities': self._calculate_percentage_change(operating_total, prev_operating_total),
                'investing_activities': self._calculate_percentage_change(investing_total, prev_investing_total),
                'financing_activities': self._calculate_percentage_change(financing_total, prev_financing_total),
                'net_change': self._calculate_percentage_change(net_change, prev_net_change)
            }
        
        return cash_flow_statement
    
    def generate_financial_ratios(self, as_of_date=None, comparative=False, prev_year=False):
        """
        حساب النسب المالية الرئيسية
        
        المعلمات:
            as_of_date (str): تاريخ حساب النسب بتنسيق 'YYYY-MM-DD'
            comparative (bool): إذا كان True، يتم حساب النسب للفترة السابقة أيضاً
            prev_year (bool): إذا كان True، يتم استخدام العام السابق بدلاً من الربع السابق
        
        العائد:
            dict: قاموس يحتوي على النسب المالية
        """
        if not as_of_date:
            as_of_date = datetime.now().strftime('%Y-%m-%d')
        
        # استرجاع بيانات الميزانية وقائمة الدخل
        balance_sheet = self.generate_balance_sheet(as_of_date=as_of_date)
        
        # حساب تاريخ بداية السنة المالية
        current_date = datetime.strptime(as_of_date, '%Y-%m-%d')
        start_of_year = datetime(current_date.year, 1, 1).strftime('%Y-%m-%d')
        
        income_statement = self.generate_income_statement(start_date=start_of_year, end_date=as_of_date)
        
        # استخراج القيم المطلوبة لحساب النسب
        total_assets = balance_sheet['assets']['total']
        total_liabilities = balance_sheet['liabilities']['total']
        total_equity = balance_sheet['equity']['total']
        
        # استرجاع بيانات الأصول المتداولة والخصوم المتداولة
        current_assets = sum(account['balance'] for account in balance_sheet['assets']['accounts'] if 'current' in account.get('account_name', '').lower())
        current_liabilities = sum(account['balance'] for account in balance_sheet['liabilities']['accounts'] if 'current' in account.get('account_name', '').lower())
        
        # استرجاع بيانات المبيعات وصافي الدخل
        revenue = income_statement['revenue']['total']
        net_income = income_statement['net_income']
        
        # حساب النسب المالية
        # نسبة التداول
        current_ratio = current_assets / current_liabilities if current_liabilities != 0 else float('inf')
        
        # نسبة الديون إلى الأصول
        debt_to_assets_ratio = total_liabilities / total_assets if total_assets != 0 else 0
        
        # نسبة الديون إلى حقوق الملكية
        debt_to_equity_ratio = total_liabilities / total_equity if total_equity != 0 else float('inf')
        
        # العائد على الأصول
        return_on_assets = net_income / total_assets if total_assets != 0 else 0
        
        # العائد على حقوق الملكية
        return_on_equity = net_income / total_equity if total_equity != 0 else 0
        
        # هامش صافي الربح
        net_profit_margin = net_income / revenue if revenue != 0 else 0
        
        # إعداد بيانات النسب المالية
        financial_ratios = {
            'report_title': 'النسب المالية',
            'as_of_date': as_of_date,
            'liquidity_ratios': {
                'current_ratio': current_ratio
            },
            'solvency_ratios': {
                'debt_to_assets_ratio': debt_to_assets_ratio,
                'debt_to_equity_ratio': debt_to_equity_ratio
            },
            'profitability_ratios': {
                'return_on_assets': return_on_assets,
                'return_on_equity': return_on_equity,
                'net_profit_margin': net_profit_margin
            }
        }
        
        # إذا كان التقرير مقارناً، أضف بيانات الفترة السابقة
        if comparative:
            # حساب التاريخ السابق
            if prev_year:
                # استخدام نفس التاريخ من العام السابق
                prev_date = datetime(current_date.year - 1, current_date.month, current_date.day)
                prev_start_of_year = datetime(prev_date.year, 1, 1)
            else:
                # استخدام نهاية الربع السابق
                if current_date.month <= 3:
                    prev_date = datetime(current_date.year - 1, 12, 31)
                    prev_start_of_year = datetime(prev_date.year, 1, 1)
                elif current_date.month <= 6:
                    prev_date = datetime(current_date.year, 3, 31)
                    prev_start_of_year = datetime(prev_date.year, 1, 1)
                elif current_date.month <= 9:
                    prev_date = datetime(current_date.year, 6, 30)
                    prev_start_of_year = datetime(prev_date.year, 1, 1)
                else:
                    prev_date = datetime(current_date.year, 9, 30)
                    prev_start_of_year = datetime(prev_date.year, 1, 1)
            
            prev_date_str = prev_date.strftime('%Y-%m-%d')
            prev_start_of_year_str = prev_start_of_year.strftime('%Y-%m-%d')
            
            # استرجاع بيانات الفترة السابقة
            prev_balance_sheet = self.generate_balance_sheet(as_of_date=prev_date_str)
            prev_income_statement = self.generate_income_statement(start_date=prev_start_of_year_str, end_date=prev_date_str)
            
            # استخراج القيم المطلوبة لحساب النسب للفترة السابقة
            prev_total_assets = prev_balance_sheet['assets']['total']
            prev_total_liabilities = prev_balance_sheet['liabilities']['total']
            prev_total_equity = prev_balance_sheet['equity']['total']
            
            # استرجاع بيانات الأصول المتداولة والخصوم المتداولة للفترة السابقة
            prev_current_assets = sum(account['balance'] for account in prev_balance_sheet['assets']['accounts'] if 'current' in account.get('account_name', '').lower())
            prev_current_liabilities = sum(account['balance'] for account in prev_balance_sheet['liabilities']['accounts'] if 'current' in account.get('account_name', '').lower())
            
            # استرجاع بيانات المبيعات وصافي الدخل للفترة السابقة
            prev_revenue = prev_income_statement['revenue']['total']
            prev_net_income = prev_income_statement['net_income']
            
            # حساب النسب المالية للفترة السابقة
            # نسبة التداول
            prev_current_ratio = prev_current_assets / prev_current_liabilities if prev_current_liabilities != 0 else float('inf')
            
            # نسبة الديون إلى الأصول
            prev_debt_to_assets_ratio = prev_total_liabilities / prev_total_assets if prev_total_assets != 0 else 0
            
            # نسبة الديون إلى حقوق الملكية
            prev_debt_to_equity_ratio = prev_total_liabilities / prev_total_equity if prev_total_equity != 0 else float('inf')
            
            # العائد على الأصول
            prev_return_on_assets = prev_net_income / prev_total_assets if prev_total_assets != 0 else 0
            
            # العائد على حقوق الملكية
            prev_return_on_equity = prev_net_income / prev_total_equity if prev_total_equity != 0 else 0
            
            # هامش صافي الربح
            prev_net_profit_margin = prev_net_income / prev_revenue if prev_revenue != 0 else 0
            
            # إضافة بيانات الفترة السابقة إلى النسب المالية
            financial_ratios['comparative'] = {
                'as_of_date': prev_date_str,
                'liquidity_ratios': {
                    'current_ratio': prev_current_ratio
                },
                'solvency_ratios': {
                    'debt_to_assets_ratio': prev_debt_to_assets_ratio,
                    'debt_to_equity_ratio': prev_debt_to_equity_ratio
                },
                'profitability_ratios': {
                    'return_on_assets': prev_return_on_assets,
                    'return_on_equity': prev_return_on_equity,
                    'net_profit_margin': prev_net_profit_margin
                }
            }
            
            # حساب التغيير في النسب
            financial_ratios['change'] = {
                'liquidity_ratios': {
                    'current_ratio': self._calculate_percentage_change(current_ratio, prev_current_ratio)
                },
                'solvency_ratios': {
                    'debt_to_assets_ratio': self._calculate_percentage_change(debt_to_assets_ratio, prev_debt_to_assets_ratio),
                    'debt_to_equity_ratio': self._calculate_percentage_change(debt_to_equity_ratio, prev_debt_to_equity_ratio)
                },
                'profitability_ratios': {
                    'return_on_assets': self._calculate_percentage_change(return_on_assets, prev_return_on_assets),
                    'return_on_equity': self._calculate_percentage_change(return_on_equity, prev_return_on_equity),
                    'net_profit_margin': self._calculate_percentage_change(net_profit_margin, prev_net_profit_margin)
                }
            }
        
        return financial_ratios
    
    def _calculate_percentage_change(self, current_value, previous_value):
        """حساب نسبة التغيير بين قيمتين"""
        if previous_value == 0:
            return float('inf') if current_value > 0 else float('-inf') if current_value < 0 else 0
        
        return (current_value - previous_value) / abs(previous_value)
