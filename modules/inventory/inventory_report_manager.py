"""
وحدة تقارير المخزون المتقدمة في نظام المحاسبة المتكامل
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QAbstractItemView, QGroupBox, QDialog, QDateEdit, QComboBox, QDoubleSpinBox,
    QTabWidget, QSplitter, QFrame, QCheckBox, QSpinBox, QCompleter, QFileDialog,QScrollArea
)
from PyQt6.QtCore import Qt, pyqtSignal, QDate
from PyQt6.QtGui import QIcon, QColor,QPageLayout
from PyQt6.QtCharts import QChart, QChartView, QBarSeries, QBarSet, QBarCategoryAxis, QValueAxis, QPieSeries
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from modules.inventory.item_manager import ItemManager
from core.session_manager import SessionManager
import datetime
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import io
import os
from PyQt6.QtGui import QPainter
from modules.inventory.item_manager import ItemManager as CoreItemManager
from core.inventory_manager import InventoryManager
from core.session_manager import SessionManager

class InventoryReportManagerLogic:
    """
    فئة مسؤولة عن منطق واستعلامات تقارير المخزون
    """
    def __init__(self):
        # تستخدم المدير الأساسي لجلب البيانات
        self.item_manager = CoreItemManager()
    def get_warehouses(self):
        return self.item_manager.get_active_warehouses()

    def get_categories(self):
        return self.item_manager.get_item_categories()

    def get_items(self):
        return self.item_manager.get_all_items_summary()

    
    def get_stock_valuation_report(self, warehouse_id=None, category_id=None, as_of_date=None):
        """
        الحصول على تقرير تقييم المخزون
        
        المعلمات:
            warehouse_id (int): معرف المخزن (اختياري)
            category_id (int): معرف الفئة (اختياري)
            as_of_date (str): تاريخ التقييم (اختياري)
            
        العائد:
            list: قائمة بتقييم المخزون
        """
        query = """
            SELECT i.id, i.item_code, i.name_ar, i.name_en, c.name as category_name,
                   w.name as warehouse_name, iws.current_quantity, uom.name as unit_name,
                   iws.average_cost, (iws.current_quantity * iws.average_cost) as total_value
            FROM Items i
            JOIN ItemCategories c ON i.item_category_id = c.id
            JOIN ItemWarehouseStock iws ON i.id = iws.item_id
            JOIN Warehouses w ON iws.warehouse_id = w.id
            LEFT JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.item_type = 'Stockable' AND i.is_active = 1
                AND iws.current_quantity > 0
        """
        
        params = []
        
        if warehouse_id:
            query += " AND iws.warehouse_id = ?"
            params.append(warehouse_id)
        
        if category_id:
            query += " AND i.item_category_id = ?"
            params.append(category_id)
        
        # إذا تم تحديد تاريخ، نحتاج إلى تعديل الاستعلام للحصول على الأرصدة حتى ذلك التاريخ
        # هذا يتطلب منطق أكثر تعقيدًا للحصول على الأرصدة التاريخية
        
        query += " ORDER BY i.item_code"
        
        return self.item_manager.db_manager.execute_query(query, tuple(params), fetch_all=True)
    
    def get_stock_movement_report(self, item_id=None, warehouse_id=None, from_date=None, to_date=None):
        """
        الحصول على تقرير حركة المخزون
        
        المعلمات:
            item_id (int): معرف الصنف (اختياري)
            warehouse_id (int): معرف المخزن (اختياري)
            from_date (str): تاريخ البداية (اختياري)
            to_date (str): تاريخ النهاية (اختياري)
            
        العائد:
            list: قائمة بحركات المخزون
        """
        query = """
            SELECT it.id, it.transaction_date, i.item_code, i.name_ar as item_name,
                   w.name as warehouse_name, it.transaction_type, it.quantity_in,
                   it.quantity_out, it.unit_cost, it.total_value,
                   it.reference_document_type, it.reference_document_id, it.notes
            FROM InventoryTransactions it
            JOIN Items i ON it.item_id = i.id
            JOIN Warehouses w ON it.warehouse_id = w.id
            WHERE 1=1
        """
        
        params = []
        
        if item_id:
            query += " AND it.item_id = ?"
            params.append(item_id)
        
        if warehouse_id:
            query += " AND it.warehouse_id = ?"
            params.append(warehouse_id)
        
        if from_date:
            query += " AND it.transaction_date >= ?"
            params.append(from_date)
        
        if to_date:
            query += " AND it.transaction_date <= ?"
            params.append(to_date)
        
        query += " ORDER BY it.transaction_date DESC, it.id DESC"
        
        return self.item_manager.db_manager.execute_query(query, tuple(params), fetch_all=True)
    
   # (في ملف modules/inventory/inventory_report_manager.py)

    def get_slow_moving_items_report(self, days=90, warehouse_id=None):
        """
        الحصول على تقرير الأصناف بطيئة الحركة
        """
        cutoff_date = (datetime.datetime.now() - datetime.timedelta(days=days)).strftime("%Y-%m-%d")

        # --- بداية التعديل: استخدام CTE لإعادة هيكلة الاستعلام ---
        query = """
            WITH ItemMovements AS (
                SELECT 
                    i.id, i.item_code, i.name_ar, i.name_en, c.name as category_name,
                    w.name as warehouse_name, iws.current_quantity, uom.name as unit_name,
                    iws.average_cost, (iws.current_quantity * iws.average_cost) as total_value,
                    (SELECT MAX(transaction_date) FROM InventoryTransactions 
                    WHERE item_id = i.id AND warehouse_id = iws.warehouse_id) as last_movement_date,
                    (SELECT COUNT(*) FROM InventoryTransactions 
                    WHERE item_id = i.id AND warehouse_id = iws.warehouse_id
                    AND transaction_date >= ?) as movement_count
                FROM Items i
                JOIN ItemCategories c ON i.item_category_id = c.id
                JOIN ItemWarehouseStock iws ON i.id = iws.item_id
                JOIN Warehouses w ON iws.warehouse_id = w.id
                LEFT JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
                WHERE i.item_type = 'Stockable' AND i.is_active = 1
                AND iws.current_quantity > 0
            )
            SELECT * FROM ItemMovements
            WHERE movement_count = 0 OR last_movement_date < ?
            ORDER BY last_movement_date ASC, item_code
        """
        
        # المعلمات (Parameters) تبقى كما هي لأنها تستخدم مرتين
        params = [cutoff_date, cutoff_date]
        # --- نهاية التعديل ---
        
        if warehouse_id:
            # لا يمكن إضافة الفلترة هنا مباشرة في الاستعلام الرئيسي
            # يجب تعديل الاستعلام الداخلي أو الفلترة بعد جلب البيانات
            # للتبسيط، سنتركها كما هي حالياً، ولكن هذا قد يكون تعديلاً مستقبلياً مطلوباً
            # إذا أردت تفعيلها، يجب تعديل الاستعلام أعلاه بشكل أكثر تعقيداً
            pass # التبسيط حالياً

        return self.item_manager.db_manager.execute_query(query, tuple(params), fetch_all=True)

    def get_reorder_point_report(self, warehouse_id=None):
        """
        الحصول على تقرير نقاط إعادة الطلب
        
        المعلمات:
            warehouse_id (int): معرف المخزن (اختياري)
            
        العائد:
            list: قائمة بالأصناف التي وصلت إلى نقطة إعادة الطلب
        """
        query = """
            SELECT i.id, i.item_code, i.name_ar, i.name_en, c.name as category_name,
                   w.name as warehouse_name, iws.current_quantity, i.reorder_level,
                   i.reorder_quantity, uom.name as unit_name
            FROM Items i
            JOIN ItemCategories c ON i.item_category_id = c.id
            JOIN ItemWarehouseStock iws ON i.id = iws.item_id
            JOIN Warehouses w ON iws.warehouse_id = w.id
            LEFT JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.item_type = 'Stockable' AND i.is_active = 1
                AND i.reorder_level IS NOT NULL AND i.reorder_level > 0
                AND iws.current_quantity <= i.reorder_level
        """
        
        params = []
        
        if warehouse_id:
            query += " AND iws.warehouse_id = ?"
            params.append(warehouse_id)
        
        query += " ORDER BY (iws.current_quantity / i.reorder_level) ASC, i.item_code"
        
        return self.item_manager.db_manager.execute_query(query, tuple(params), fetch_all=True)
    
    def get_expiry_date_report(self, days=90, warehouse_id=None):
        """
        الحصول على تقرير الأصناف قريبة انتهاء الصلاحية
        
        المعلمات:
            days (int): عدد الأيام للتحليل
            warehouse_id (int): معرف المخزن (اختياري)
            
        العائد:
            list: قائمة بالأصناف قريبة انتهاء الصلاحية
        """
        # حساب التاريخ بعد عدد الأيام المحدد
        future_date = (datetime.datetime.now() + datetime.timedelta(days=days)).strftime("%Y-%m-%d")
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        
        query = """
            SELECT i.id, i.item_code, i.name_ar, i.name_en, c.name as category_name,
                   w.name as warehouse_name, ib.quantity, ib.expiry_date,
                   uom.name as unit_name, ib.batch_number, ib.location_code
            FROM Items i
            JOIN ItemCategories c ON i.item_category_id = c.id
            JOIN ItemBatches ib ON i.id = ib.item_id
            JOIN Warehouses w ON ib.warehouse_id = w.id
            LEFT JOIN UnitOfMeasures uom ON i.base_unit_of_measure_id = uom.id
            WHERE i.item_type = 'Stockable' AND i.is_active = 1
                AND ib.quantity > 0
                AND ib.expiry_date IS NOT NULL
                AND ib.expiry_date >= ?
                AND ib.expiry_date <= ?
        """
        
        params = [today, future_date]
        
        if warehouse_id:
            query += " AND ib.warehouse_id = ?"
            params.append(warehouse_id)
        
        query += " ORDER BY ib.expiry_date ASC, i.item_code"
        
        return self.item_manager.db_manager.execute_query(query, tuple(params), fetch_all=True)
    
    # (في ملف modules/inventory/inventory_report_manager.py)

    def get_inventory_turnover_report(self, from_date, to_date, warehouse_id=None, category_id=None):
        """
        الحصول على تقرير معدل دوران المخزون
        """
        # 1. حساب متوسط المخزون
        # --- بداية التعديل الأول: إضافة w.id as warehouse_id إلى SELECT ---
        avg_inventory_query = """
            SELECT i.id, i.item_code, i.name_ar, i.name_en, c.name as category_name,
                w.name as warehouse_name, w.id as warehouse_id, -- تمت إضافة هذا الحقل
                AVG(iws.current_quantity) as avg_quantity,
                AVG(iws.average_cost) as avg_cost,
                AVG(iws.current_quantity * iws.average_cost) as avg_value
            FROM Items i
            JOIN ItemCategories c ON i.item_category_id = c.id
            JOIN ItemWarehouseStock iws ON i.id = iws.item_id
            JOIN Warehouses w ON iws.warehouse_id = w.id
            WHERE i.item_type = 'Stockable' AND i.is_active = 1
        """
        
        avg_params = []
        
        if warehouse_id:
            avg_inventory_query += " AND iws.warehouse_id = ?"
            avg_params.append(warehouse_id)
        
        if category_id:
            avg_inventory_query += " AND i.item_category_id = ?"
            avg_params.append(category_id)
        
        avg_inventory_query += " GROUP BY i.id, w.id"
        
        avg_inventory = self.item_manager.db_manager.execute_query(
            avg_inventory_query, tuple(avg_params), fetch_all=True
        )
        
        # 2. حساب تكلفة البضاعة المباعة
        cogs_query = """
            SELECT it.item_id, it.warehouse_id, SUM(it.total_value) as cogs
            FROM InventoryTransactions it
            WHERE (it.transaction_type LIKE '%Sale%' OR it.transaction_type = 'Issue')
                AND it.transaction_date BETWEEN ? AND ?
        """
        
        cogs_params = [from_date, to_date]
        
        if warehouse_id:
            cogs_query += " AND it.warehouse_id = ?"
            cogs_params.append(warehouse_id)
        
        cogs_query += " GROUP BY it.item_id, it.warehouse_id"
        
        cogs = self.item_manager.db_manager.execute_query(
            cogs_query, tuple(cogs_params), fetch_all=True
        )
        
        # 3. دمج النتائج وحساب معدل الدوران
        result = []
        
        cogs_map = {(c['item_id'], c['warehouse_id']): c['cogs'] for c in cogs}

        for inv in avg_inventory:
            item_id = inv['id']
            # --- بداية التعديل الثاني: استخدام ['warehouse_id'] بدلاً من .get() ---
            wh_id = inv['warehouse_id']
            
            cogs_value = cogs_map.get((item_id, wh_id), 0)
            # --- نهاية التعديل الثاني ---
            
            # حساب معدل الدوران
            turnover_ratio = 0
            if inv['avg_value'] and inv['avg_value'] > 0:
                # تكلفة البضاعة المباعة تكون سالبة في حركات الصرف، لذا نستخدم القيمة المطلقة
                turnover_ratio = abs(cogs_value) / inv['avg_value']
            
            # حساب متوسط أيام المخزون
            days_on_hand = 0
            if turnover_ratio > 0:
                days_in_period = (datetime.datetime.strptime(to_date, "%Y-%m-%d") - 
                                datetime.datetime.strptime(from_date, "%Y-%m-%d")).days
                if days_in_period == 0: days_in_period = 1 # تجنب القسمة على صفر
                days_on_hand = days_in_period / turnover_ratio
            
            result.append({
                'id': item_id,
                'item_code': inv['item_code'],
                'name_ar': inv['name_ar'],
                'name_en': inv['name_en'],
                'category_name': inv['category_name'],
                'warehouse_name': inv['warehouse_name'],
                'avg_quantity': inv['avg_quantity'],
                'avg_cost': inv['avg_cost'],
                'avg_value': inv['avg_value'],
                'cogs': abs(cogs_value),
                'turnover_ratio': turnover_ratio,
                'days_on_hand': days_on_hand
            })
        
        result.sort(key=lambda x: x['turnover_ratio'], reverse=True)
        
        return result
        
    # (في ملف modules/inventory/inventory_report_manager.py)
    def get_abc_analysis_report(self, warehouse_id=None, category_id=None):
        """
        الحصول على تقرير تحليل ABC للمخزون
        """
        # --- بداية التعديل ---
        # الحصول على البيانات ككائنات للقراءة فقط
        stock_valuation_rows = self.get_stock_valuation_report(warehouse_id, category_id)
        
        # تحويل قائمة الكائنات إلى قائمة قواميس قابلة للتعديل
        stock_valuation = [dict(row) for row in stock_valuation_rows]
        # --- نهاية التعديل ---
        
        if not stock_valuation:
            return {
                'items': [],
                'summary': {
                    'a_count': 0,
                    'a_value': 0,
                    'a_percentage': 0,
                    'b_count': 0,
                    'b_value': 0,
                    'b_percentage': 0,
                    'c_count': 0,
                    'c_value': 0,
                    'c_percentage': 0,
                    'total_count': 0,
                    'total_value': 0
                }
            }
    # ... بقية الكود يبقى كما هو دون تغيير
        
        # حساب القيمة الإجمالية للمخزون
        total_value = sum(item['total_value'] for item in stock_valuation)
        
        # ترتيب الأصناف حسب القيمة (تنازلياً)
        sorted_items = sorted(stock_valuation, key=lambda x: x['total_value'], reverse=True)
        
        # حساب النسبة التراكمية
        cumulative_percentage = 0
        for item in sorted_items:
            item['percentage'] = (item['total_value'] / total_value) * 100 if total_value > 0 else 0
            cumulative_percentage += item['percentage']
            item['cumulative_percentage'] = cumulative_percentage
            
            # تحديد فئة ABC
            if item['cumulative_percentage'] <= 80:
                item['abc_class'] = 'A'
            elif item['cumulative_percentage'] <= 95:
                item['abc_class'] = 'B'
            else:
                item['abc_class'] = 'C'
        
        # حساب ملخص التحليل
        a_items = [item for item in sorted_items if item['abc_class'] == 'A']
        b_items = [item for item in sorted_items if item['abc_class'] == 'B']
        c_items = [item for item in sorted_items if item['abc_class'] == 'C']
        
        a_value = sum(item['total_value'] for item in a_items)
        b_value = sum(item['total_value'] for item in b_items)
        c_value = sum(item['total_value'] for item in c_items)
        
        summary = {
            'a_count': len(a_items),
            'a_value': a_value,
            'a_percentage': (a_value / total_value) * 100 if total_value > 0 else 0,
            'b_count': len(b_items),
            'b_value': b_value,
            'b_percentage': (b_value / total_value) * 100 if total_value > 0 else 0,
            'c_count': len(c_items),
            'c_value': c_value,
            'c_percentage': (c_value / total_value) * 100 if total_value > 0 else 0,
            'total_count': len(sorted_items),
            'total_value': total_value
        }
        
        return {
            'items': sorted_items,
            'summary': summary
        }
    
    def get_warehouses(self):
        """
        الحصول على قائمة المخازن
        
        العائد:
            list: قائمة بالمخازن
        """
        return self.item_manager.get_active_warehouses()
    
    def get_categories(self):
        """
        الحصول على قائمة فئات الأصناف
        
        العائد:
            list: قائمة بفئات الأصناف
        """
        return self.item_manager.get_item_categories()
    
    def get_items(self, category_id=None):
        """
        الحصول على قائمة الأصناف
        
        المعلمات:
            category_id (int): معرف الفئة (اختياري)
            
        العائد:
            list: قائمة بالأصناف
        """
        return self.item_manager.get_all_items_summary()


class InventoryReportWidget(QWidget):
    """
    واجهة تقارير المخزون
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.report_logic = InventoryReportManagerLogic() # استخدام فئة المنطق
        self.user_id = SessionManager.get_current_user_id()
        
        self.init_ui()
        self.load_initial_data()
    
    def init_ui(self):
        """
        تهيئة واجهة المستخدم
        """
        main_layout = QVBoxLayout(self)
        self.setWindowTitle("تقارير المخزون")
        
        # تبويبات التقارير
        self.tabs = QTabWidget()
        
        # تبويب تقرير تقييم المخزون
        self.stock_valuation_tab = QWidget()
        self.init_stock_valuation_tab()
        self.tabs.addTab(self.stock_valuation_tab, "تقييم المخزون")
        
        # تبويب تقرير حركة المخزون
        self.stock_movement_tab = QWidget()
        self.init_stock_movement_tab()
        self.tabs.addTab(self.stock_movement_tab, "حركة المخزون")
        
        # تبويب تقرير الأصناف بطيئة الحركة
        self.slow_moving_tab = QWidget()
        self.init_slow_moving_tab()
        self.tabs.addTab(self.slow_moving_tab, "الأصناف بطيئة الحركة")
        
        # تبويب تقرير نقاط إعادة الطلب
        self.reorder_point_tab = QWidget()
        self.init_reorder_point_tab()
        self.tabs.addTab(self.reorder_point_tab, "نقاط إعادة الطلب")
        
        # تبويب تقرير الأصناف قريبة انتهاء الصلاحية
        self.expiry_date_tab = QWidget()
        self.init_expiry_date_tab()
        self.tabs.addTab(self.expiry_date_tab, "انتهاء الصلاحية")
        
        # تبويب تقرير معدل دوران المخزون
        self.inventory_turnover_tab = QWidget()
        self.init_inventory_turnover_tab()
        self.tabs.addTab(self.inventory_turnover_tab, "معدل دوران المخزون")
        
        # تبويب تقرير تحليل ABC
        self.abc_analysis_tab = QWidget()
        self.init_abc_analysis_tab()
        self.tabs.addTab(self.abc_analysis_tab, "تحليل ABC")
        
        main_layout.addWidget(self.tabs)
    
    # (في ملف modules/inventory/inventory_report_manager.py)

    def init_stock_valuation_tab(self):
        """
        تهيئة تبويب تقرير تقييم المخزون (مع إضافة QScrollArea)
        """
        # 1. إنشاء التخطيط الرئيسي لعلامة التبويب
        # هذا التخطيط سيحتوي على QScrollArea فقط
        tab_layout = QVBoxLayout(self.stock_valuation_tab)
        
        # 2. إنشاء QScrollArea لجعل المحتوى قابلاً للتمرير
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)  # هام جداً: للسماح للمحتوى بالتمدد أفقياً
        
        # 3. إنشاء "ويدجت حاوية" وتخطيط خاص بها لوضع كل المحتوى الأصلي بداخلها
        scroll_content_widget = QWidget()
        content_layout = QVBoxLayout(scroll_content_widget)
        
        # --- ابدأ بإضافة كل مكوناتك الأصلية إلى "content_layout" بدلاً من التخطيط القديم ---

        # فلاتر التقرير (الكود الأصلي بدون تغيير)
        filter_group = QGroupBox("فلاتر التقرير")
        filter_layout = QHBoxLayout(filter_group)
        
        filter_layout.addWidget(QLabel("المخزن:"))
        self.valuation_warehouse_combo = QComboBox()
        self.valuation_warehouse_combo.setMinimumWidth(150)
        filter_layout.addWidget(self.valuation_warehouse_combo)
        
        filter_layout.addWidget(QLabel("الفئة:"))
        self.valuation_category_combo = QComboBox()
        self.valuation_category_combo.setMinimumWidth(150)
        filter_layout.addWidget(self.valuation_category_combo)
        
        filter_layout.addWidget(QLabel("التاريخ:"))
        self.valuation_date = QDateEdit(QDate.currentDate())
        self.valuation_date.setCalendarPopup(True)
        self.valuation_date.setDisplayFormat("yyyy-MM-dd")
        filter_layout.addWidget(self.valuation_date)
        
        self.valuation_run_button = QPushButton("تشغيل التقرير")
        self.valuation_run_button.clicked.connect(self.run_stock_valuation_report)
        filter_layout.addWidget(self.valuation_run_button)
        filter_layout.addStretch()
        
        content_layout.addWidget(filter_group) # إضافة إلى تخطيط المحتوى
        
        # جدول نتائج التقرير (الكود الأصلي بدون تغيير)
        self.valuation_table = QTableWidget()
        self.valuation_table.setColumnCount(8)
        self.valuation_table.setHorizontalHeaderLabels([
            "كود الصنف", "اسم الصنف", "الفئة", "المخزن", "الكمية", "الوحدة", "متوسط التكلفة", "القيمة الإجمالية"
        ])
        self.valuation_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.valuation_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.valuation_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        # ملاحظة: يمكنك تحديد ارتفاع مبدئي للجدول إذا أردت، مثال: self.valuation_table.setMinimumHeight(400)
        
        content_layout.addWidget(self.valuation_table) # إضافة إلى تخطيط المحتوى
        
        # ملخص التقرير والأزرار (الكود الأصلي بدون تغيير)
        summary_layout = QHBoxLayout()
        
        summary_layout.addWidget(QLabel("إجمالي عدد الأصناف:"))
        self.valuation_total_items = QLabel("0")
        self.valuation_total_items.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.valuation_total_items)
        
        summary_layout.addWidget(QLabel("إجمالي الكمية:"))
        self.valuation_total_quantity = QLabel("0")
        self.valuation_total_quantity.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.valuation_total_quantity)
        
        summary_layout.addWidget(QLabel("إجمالي القيمة:"))
        self.valuation_total_value = QLabel("0")
        self.valuation_total_value.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.valuation_total_value)
        summary_layout.addStretch()
        
        self.valuation_export_excel = QPushButton("تصدير Excel")
        self.valuation_export_excel.clicked.connect(lambda: self.export_report_to_excel("valuation"))
        summary_layout.addWidget(self.valuation_export_excel)
        
        self.valuation_export_pdf = QPushButton("تصدير PDF")
        self.valuation_export_pdf.clicked.connect(lambda: self.export_report_to_pdf("valuation"))
        summary_layout.addWidget(self.valuation_export_pdf)
        
        self.valuation_print = QPushButton("طباعة")
        self.valuation_print.clicked.connect(lambda: self.print_report("valuation"))
        summary_layout.addWidget(self.valuation_print)
        
        content_layout.addLayout(summary_layout) # إضافة إلى تخطيط المحتوى
        
        # --- نهاية إضافة المكونات الأصلية ---

        # 4. تعيين "الويدجت الحاوية" (التي تحتوي على كل شيء) كعنصر أساسي لمنطقة التمرير
        scroll_area.setWidget(scroll_content_widget)
        
        # 5. وأخيراً، إضافة منطقة التمرير إلى التخطيط الرئيسي لعلامة التبويب
        tab_layout.addWidget(scroll_area)

    def init_stock_movement_tab(self):
        """
        تهيئة تبويب تقرير حركة المخزون (مع إضافة QScrollArea)
        """
        tab_layout = QVBoxLayout(self.stock_movement_tab)
        
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        scroll_content_widget = QWidget()
        content_layout = QVBoxLayout(scroll_content_widget)
        
        # --- المحتوى الأصلي يضاف إلى content_layout ---
        
        # فلاتر التقرير
        filter_group = QGroupBox("فلاتر التقرير")
        filter_layout = QHBoxLayout(filter_group)
        
        filter_layout.addWidget(QLabel("الصنف:"))
        self.movement_item_combo = QComboBox()
        self.movement_item_combo.setMinimumWidth(200)
        filter_layout.addWidget(self.movement_item_combo)
        
        filter_layout.addWidget(QLabel("المخزن:"))
        self.movement_warehouse_combo = QComboBox()
        self.movement_warehouse_combo.setMinimumWidth(150)
        filter_layout.addWidget(self.movement_warehouse_combo)
        
        filter_layout.addWidget(QLabel("من تاريخ:"))
        self.movement_from_date = QDateEdit(QDate.currentDate().addMonths(-1))
        self.movement_from_date.setCalendarPopup(True)
        self.movement_from_date.setDisplayFormat("yyyy-MM-dd")
        filter_layout.addWidget(self.movement_from_date)
        
        filter_layout.addWidget(QLabel("إلى تاريخ:"))
        self.movement_to_date = QDateEdit(QDate.currentDate())
        self.movement_to_date.setCalendarPopup(True)
        self.movement_to_date.setDisplayFormat("yyyy-MM-dd")
        filter_layout.addWidget(self.movement_to_date)
        
        self.movement_run_button = QPushButton("تشغيل التقرير")
        self.movement_run_button.clicked.connect(self.run_stock_movement_report)
        filter_layout.addWidget(self.movement_run_button)
        
        filter_layout.addStretch()
        
        content_layout.addWidget(filter_group)
        
        # جدول نتائج التقرير
        self.movement_table = QTableWidget()
        self.movement_table.setColumnCount(9)
        self.movement_table.setHorizontalHeaderLabels([
            "التاريخ", "كود الصنف", "اسم الصنف", "المخزن", "نوع الحركة", "الكمية الواردة",
            "الكمية الصادرة", "التكلفة", "المرجع"
        ])
        self.movement_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.movement_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.movement_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        content_layout.addWidget(self.movement_table)
        
        # ملخص التقرير والأزرار
        summary_layout = QHBoxLayout()
        
        summary_layout.addWidget(QLabel("إجمالي الحركات:"))
        self.movement_total_transactions = QLabel("0")
        self.movement_total_transactions.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.movement_total_transactions)
        
        summary_layout.addWidget(QLabel("إجمالي الكمية الواردة:"))
        self.movement_total_in = QLabel("0")
        self.movement_total_in.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.movement_total_in)
        
        summary_layout.addWidget(QLabel("إجمالي الكمية الصادرة:"))
        self.movement_total_out = QLabel("0")
        self.movement_total_out.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.movement_total_out)
        
        summary_layout.addStretch()
        
        self.movement_export_excel = QPushButton("تصدير Excel")
        self.movement_export_excel.clicked.connect(lambda: self.export_report_to_excel("movement"))
        summary_layout.addWidget(self.movement_export_excel)
        
        self.movement_export_pdf = QPushButton("تصدير PDF")
        self.movement_export_pdf.clicked.connect(lambda: self.export_report_to_pdf("movement"))
        summary_layout.addWidget(self.movement_export_pdf)
        
        self.movement_print = QPushButton("طباعة")
        self.movement_print.clicked.connect(lambda: self.print_report("movement"))
        summary_layout.addWidget(self.movement_print)
        
        content_layout.addLayout(summary_layout)

        # --- نهاية المحتوى الأصلي ---

        scroll_area.setWidget(scroll_content_widget)
        tab_layout.addWidget(scroll_area)
        
    def init_slow_moving_tab(self):
        """
        تهيئة تبويب تقرير الأصناف بطيئة الحركة (مع إضافة QScrollArea)
        """
        tab_layout = QVBoxLayout(self.slow_moving_tab)
        
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        scroll_content_widget = QWidget()
        content_layout = QVBoxLayout(scroll_content_widget)
        
        # --- المحتوى الأصلي يضاف إلى content_layout ---
        
        # فلاتر التقرير
        filter_group = QGroupBox("فلاتر التقرير")
        filter_layout = QHBoxLayout(filter_group)
        
        filter_layout.addWidget(QLabel("المخزن:"))
        self.slow_moving_warehouse_combo = QComboBox()
        self.slow_moving_warehouse_combo.setMinimumWidth(150)
        filter_layout.addWidget(self.slow_moving_warehouse_combo)
        
        filter_layout.addWidget(QLabel("عدد الأيام:"))
        self.slow_moving_days = QSpinBox()
        self.slow_moving_days.setRange(30, 365)
        self.slow_moving_days.setValue(90)
        filter_layout.addWidget(self.slow_moving_days)
        
        self.slow_moving_run_button = QPushButton("تشغيل التقرير")
        self.slow_moving_run_button.clicked.connect(self.run_slow_moving_report)
        filter_layout.addWidget(self.slow_moving_run_button)
        
        filter_layout.addStretch()
        
        content_layout.addWidget(filter_group)
        
        # جدول نتائج التقرير
        self.slow_moving_table = QTableWidget()
        self.slow_moving_table.setColumnCount(8)
        self.slow_moving_table.setHorizontalHeaderLabels([
            "كود الصنف", "اسم الصنف", "الفئة", "المخزن", "الكمية", "القيمة", "آخر حركة", "عدد الحركات"
        ])
        self.slow_moving_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.slow_moving_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.slow_moving_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        content_layout.addWidget(self.slow_moving_table)
        
        # ملخص التقرير والأزرار
        summary_layout = QHBoxLayout()
        
        summary_layout.addWidget(QLabel("إجمالي الأصناف:"))
        self.slow_moving_total_items = QLabel("0")
        self.slow_moving_total_items.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.slow_moving_total_items)
        
        summary_layout.addWidget(QLabel("إجمالي القيمة:"))
        self.slow_moving_total_value = QLabel("0")
        self.slow_moving_total_value.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.slow_moving_total_value)
        
        summary_layout.addStretch()
        
        self.slow_moving_export_excel = QPushButton("تصدير Excel")
        self.slow_moving_export_excel.clicked.connect(lambda: self.export_report_to_excel("slow_moving"))
        summary_layout.addWidget(self.slow_moving_export_excel)
        
        self.slow_moving_export_pdf = QPushButton("تصدير PDF")
        self.slow_moving_export_pdf.clicked.connect(lambda: self.export_report_to_pdf("slow_moving"))
        summary_layout.addWidget(self.slow_moving_export_pdf)
        
        self.slow_moving_print = QPushButton("طباعة")
        self.slow_moving_print.clicked.connect(lambda: self.print_report("slow_moving"))
        summary_layout.addWidget(self.slow_moving_print)
        
        content_layout.addLayout(summary_layout)

        # --- نهاية المحتوى الأصلي ---
        
        scroll_area.setWidget(scroll_content_widget)
        tab_layout.addWidget(scroll_area)

    def init_reorder_point_tab(self):
        """
        تهيئة تبويب تقرير نقاط إعادة الطلب (مع إضافة QScrollArea)
        """
        tab_layout = QVBoxLayout(self.reorder_point_tab)
        
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        scroll_content_widget = QWidget()
        content_layout = QVBoxLayout(scroll_content_widget)

        # --- المحتوى الأصلي يضاف إلى content_layout ---

        # فلاتر التقرير
        filter_group = QGroupBox("فلاتر التقرير")
        filter_layout = QHBoxLayout(filter_group)
        
        filter_layout.addWidget(QLabel("المخزن:"))
        self.reorder_warehouse_combo = QComboBox()
        self.reorder_warehouse_combo.setMinimumWidth(150)
        filter_layout.addWidget(self.reorder_warehouse_combo)
        
        self.reorder_run_button = QPushButton("تشغيل التقرير")
        self.reorder_run_button.clicked.connect(self.run_reorder_point_report)
        filter_layout.addWidget(self.reorder_run_button)
        
        filter_layout.addStretch()
        
        content_layout.addWidget(filter_group)
        
        # جدول نتائج التقرير
        self.reorder_table = QTableWidget()
        self.reorder_table.setColumnCount(7)
        self.reorder_table.setHorizontalHeaderLabels([
            "كود الصنف", "اسم الصنف", "الفئة", "المخزن", "الكمية الحالية", "نقطة إعادة الطلب", "كمية الطلب"
        ])
        self.reorder_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.reorder_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.reorder_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        content_layout.addWidget(self.reorder_table)
        
        # ملخص التقرير والأزرار
        summary_layout = QHBoxLayout()
        
        summary_layout.addWidget(QLabel("إجمالي الأصناف:"))
        self.reorder_total_items = QLabel("0")
        self.reorder_total_items.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.reorder_total_items)
        
        summary_layout.addStretch()
        
        self.reorder_export_excel = QPushButton("تصدير Excel")
        self.reorder_export_excel.clicked.connect(lambda: self.export_report_to_excel("reorder"))
        summary_layout.addWidget(self.reorder_export_excel)
        
        self.reorder_export_pdf = QPushButton("تصدير PDF")
        self.reorder_export_pdf.clicked.connect(lambda: self.export_report_to_pdf("reorder"))
        summary_layout.addWidget(self.reorder_export_pdf)
        
        self.reorder_print = QPushButton("طباعة")
        self.reorder_print.clicked.connect(lambda: self.print_report("reorder"))
        summary_layout.addWidget(self.reorder_print)
        
        content_layout.addLayout(summary_layout)

        # --- نهاية المحتوى الأصلي ---

        scroll_area.setWidget(scroll_content_widget)
        tab_layout.addWidget(scroll_area)
    
    def init_expiry_date_tab(self):
        """
        تهيئة تبويب تقرير الأصناف قريبة انتهاء الصلاحية (مع إضافة QScrollArea)
        """
        tab_layout = QVBoxLayout(self.expiry_date_tab)
        
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        scroll_content_widget = QWidget()
        content_layout = QVBoxLayout(scroll_content_widget)

        # --- المحتوى الأصلي يضاف إلى content_layout ---

        # فلاتر التقرير
        filter_group = QGroupBox("فلاتر التقرير")
        filter_layout = QHBoxLayout(filter_group)
        
        filter_layout.addWidget(QLabel("المخزن:"))
        self.expiry_warehouse_combo = QComboBox()
        self.expiry_warehouse_combo.setMinimumWidth(150)
        filter_layout.addWidget(self.expiry_warehouse_combo)
        
        filter_layout.addWidget(QLabel("عدد الأيام:"))
        self.expiry_days = QSpinBox()
        self.expiry_days.setRange(1, 365)
        self.expiry_days.setValue(90)
        filter_layout.addWidget(self.expiry_days)
        
        self.expiry_run_button = QPushButton("تشغيل التقرير")
        self.expiry_run_button.clicked.connect(self.run_expiry_date_report)
        filter_layout.addWidget(self.expiry_run_button)
        
        filter_layout.addStretch()
        
        content_layout.addWidget(filter_group)
        
        # جدول نتائج التقرير
        self.expiry_table = QTableWidget()
        self.expiry_table.setColumnCount(8)
        self.expiry_table.setHorizontalHeaderLabels([
            "كود الصنف", "اسم الصنف", "الفئة", "المخزن", "الكمية", "تاريخ انتهاء الصلاحية", "رقم الدفعة", "الموقع"
        ])
        self.expiry_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.expiry_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.expiry_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        content_layout.addWidget(self.expiry_table)
        
        # ملخص التقرير والأزرار
        summary_layout = QHBoxLayout()
        
        summary_layout.addWidget(QLabel("إجمالي الأصناف:"))
        self.expiry_total_items = QLabel("0")
        self.expiry_total_items.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.expiry_total_items)
        
        summary_layout.addWidget(QLabel("إجمالي الكمية:"))
        self.expiry_total_quantity = QLabel("0")
        self.expiry_total_quantity.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.expiry_total_quantity)
        
        summary_layout.addStretch()
        
        self.expiry_export_excel = QPushButton("تصدير Excel")
        self.expiry_export_excel.clicked.connect(lambda: self.export_report_to_excel("expiry"))
        summary_layout.addWidget(self.expiry_export_excel)
        
        self.expiry_export_pdf = QPushButton("تصدير PDF")
        self.expiry_export_pdf.clicked.connect(lambda: self.export_report_to_pdf("expiry"))
        summary_layout.addWidget(self.expiry_export_pdf)
        
        self.expiry_print = QPushButton("طباعة")
        self.expiry_print.clicked.connect(lambda: self.print_report("expiry"))
        summary_layout.addWidget(self.expiry_print)
        
        content_layout.addLayout(summary_layout)

        # --- نهاية المحتوى الأصلي ---

        scroll_area.setWidget(scroll_content_widget)
        tab_layout.addWidget(scroll_area)
    
    def init_inventory_turnover_tab(self):
        """
        تهيئة تبويب تقرير معدل دوران المخزون (مع إضافة QScrollArea)
        """
        tab_layout = QVBoxLayout(self.inventory_turnover_tab)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        scroll_content_widget = QWidget()
        content_layout = QVBoxLayout(scroll_content_widget)

        # --- المحتوى الأصلي يضاف إلى content_layout ---

        # فلاتر التقرير
        filter_group = QGroupBox("فلاتر التقرير")
        filter_layout = QHBoxLayout(filter_group)
        
        filter_layout.addWidget(QLabel("المخزن:"))
        self.turnover_warehouse_combo = QComboBox()
        self.turnover_warehouse_combo.setMinimumWidth(150)
        filter_layout.addWidget(self.turnover_warehouse_combo)
        
        filter_layout.addWidget(QLabel("الفئة:"))
        self.turnover_category_combo = QComboBox()
        self.turnover_category_combo.setMinimumWidth(150)
        filter_layout.addWidget(self.turnover_category_combo)
        
        filter_layout.addWidget(QLabel("من تاريخ:"))
        self.turnover_from_date = QDateEdit(QDate.currentDate().addMonths(-3))
        self.turnover_from_date.setCalendarPopup(True)
        self.turnover_from_date.setDisplayFormat("yyyy-MM-dd")
        filter_layout.addWidget(self.turnover_from_date)
        
        filter_layout.addWidget(QLabel("إلى تاريخ:"))
        self.turnover_to_date = QDateEdit(QDate.currentDate())
        self.turnover_to_date.setCalendarPopup(True)
        self.turnover_to_date.setDisplayFormat("yyyy-MM-dd")
        filter_layout.addWidget(self.turnover_to_date)
        
        self.turnover_run_button = QPushButton("تشغيل التقرير")
        self.turnover_run_button.clicked.connect(self.run_inventory_turnover_report)
        filter_layout.addWidget(self.turnover_run_button)
        
        filter_layout.addStretch()
        
        content_layout.addWidget(filter_group)
        
        # جدول نتائج التقرير
        self.turnover_table = QTableWidget()
        self.turnover_table.setColumnCount(9)
        self.turnover_table.setHorizontalHeaderLabels([
            "كود الصنف", "اسم الصنف", "الفئة", "المخزن", "متوسط الكمية", "متوسط القيمة",
            "تكلفة المبيعات", "معدل الدوران", "متوسط أيام المخزون"
        ])
        self.turnover_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.turnover_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.turnover_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        content_layout.addWidget(self.turnover_table)
        
        # ملخص التقرير والأزرار
        summary_layout = QHBoxLayout()
        
        summary_layout.addWidget(QLabel("إجمالي الأصناف:"))
        self.turnover_total_items = QLabel("0")
        self.turnover_total_items.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.turnover_total_items)
        
        summary_layout.addWidget(QLabel("متوسط معدل الدوران:"))
        self.turnover_avg_ratio = QLabel("0")
        self.turnover_avg_ratio.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.turnover_avg_ratio)
        
        summary_layout.addStretch()
        
        self.turnover_export_excel = QPushButton("تصدير Excel")
        self.turnover_export_excel.clicked.connect(lambda: self.export_report_to_excel("turnover"))
        summary_layout.addWidget(self.turnover_export_excel)
        
        self.turnover_export_pdf = QPushButton("تصدير PDF")
        self.turnover_export_pdf.clicked.connect(lambda: self.export_report_to_pdf("turnover"))
        summary_layout.addWidget(self.turnover_export_pdf)
        
        self.turnover_print = QPushButton("طباعة")
        self.turnover_print.clicked.connect(lambda: self.print_report("turnover"))
        summary_layout.addWidget(self.turnover_print)
        
        content_layout.addLayout(summary_layout)

        # --- نهاية المحتوى الأصلي ---

        scroll_area.setWidget(scroll_content_widget)
        tab_layout.addWidget(scroll_area)
    
    def init_abc_analysis_tab(self):
        """
        تهيئة تبويب تقرير تحليل ABC (مع تحديد ارتفاع أدنى للجدول لضمان حجمه)
        """
        # استخدام التخطيط والتمرير الأساسي
        tab_layout = QVBoxLayout(self.abc_analysis_tab)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_content_widget = QWidget()
        content_layout = QVBoxLayout(scroll_content_widget)

        # --- 1. فلاتر التقرير ---
        filter_group = QGroupBox("فلاتر التقرير")
        filter_layout = QHBoxLayout(filter_group)
        filter_layout.addWidget(QLabel("المخزن:"))
        self.abc_warehouse_combo = QComboBox()
        self.abc_warehouse_combo.setMinimumWidth(150)
        filter_layout.addWidget(self.abc_warehouse_combo)
        filter_layout.addWidget(QLabel("الفئة:"))
        self.abc_category_combo = QComboBox()
        self.abc_category_combo.setMinimumWidth(150)
        filter_layout.addWidget(self.abc_category_combo)
        self.abc_run_button = QPushButton("تشغيل التقرير")
        self.abc_run_button.clicked.connect(self.run_abc_analysis_report)
        filter_layout.addWidget(self.abc_run_button)
        filter_layout.addStretch()
        content_layout.addWidget(filter_group)

        # --- 2. إنشاء مقسّم عمودي ---
        splitter = QSplitter(Qt.Orientation.Vertical)
        
        # --- القسم العلوي من المقسّم ---
        table_container_widget = QWidget()
        table_layout = QVBoxLayout(table_container_widget)
        
        # الجدول
        self.abc_table = QTableWidget()
        self.abc_table.setColumnCount(8)
        self.abc_table.setHorizontalHeaderLabels([
            "كود الصنف", "اسم الصنف", "الفئة", "المخزن", "القيمة", "النسبة %", "النسبة التراكمية %", "فئة ABC"
        ])
        self.abc_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.abc_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.abc_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        # --- السطر الجديد والمهم: تحديد الحد الأدنى لارتفاع الجدول ---
        self.abc_table.setMinimumHeight(300) # هذا يجبر الجدول على أن يكون طويلاً
        
        table_layout.addWidget(self.abc_table)
        
        # الملخص
        summary_group = QGroupBox("ملخص التحليل")
        summary_layout = QFormLayout(summary_group)
        a_layout = QHBoxLayout()
        a_layout.addWidget(QLabel("عدد الأصناف:"))
        self.abc_a_count = QLabel("0")
        a_layout.addWidget(self.abc_a_count)
        a_layout.addWidget(QLabel("القيمة:"))
        self.abc_a_value = QLabel("0")
        a_layout.addWidget(self.abc_a_value)
        a_layout.addWidget(QLabel("النسبة:"))
        self.abc_a_percentage = QLabel("0%")
        a_layout.addWidget(self.abc_a_percentage)
        summary_layout.addRow("فئة A:", a_layout)
        
        b_layout = QHBoxLayout()
        b_layout.addWidget(QLabel("عدد الأصناف:"))
        self.abc_b_count = QLabel("0")
        b_layout.addWidget(self.abc_b_count)
        b_layout.addWidget(QLabel("القيمة:"))
        self.abc_b_value = QLabel("0")
        b_layout.addWidget(self.abc_b_value)
        b_layout.addWidget(QLabel("النسبة:"))
        self.abc_b_percentage = QLabel("0%")
        b_layout.addWidget(self.abc_b_percentage)
        summary_layout.addRow("فئة B:", b_layout)
        
        c_layout = QHBoxLayout()
        c_layout.addWidget(QLabel("عدد الأصناف:"))
        self.abc_c_count = QLabel("0")
        c_layout.addWidget(self.abc_c_count)
        c_layout.addWidget(QLabel("القيمة:"))
        self.abc_c_value = QLabel("0")
        c_layout.addWidget(self.abc_c_value)
        c_layout.addWidget(QLabel("النسبة:"))
        self.abc_c_percentage = QLabel("0%")
        c_layout.addWidget(self.abc_c_percentage)
        summary_layout.addRow("فئة C:", c_layout)
        
        total_layout = QHBoxLayout()
        total_layout.addWidget(QLabel("عدد الأصناف:"))
        self.abc_total_count = QLabel("0")
        self.abc_total_count.setStyleSheet("font-weight: bold;")
        total_layout.addWidget(self.abc_total_count)
        total_layout.addWidget(QLabel("القيمة:"))
        self.abc_total_value = QLabel("0")
        self.abc_total_value.setStyleSheet("font-weight: bold;")
        total_layout.addWidget(self.abc_total_value)
        summary_layout.addRow("الإجمالي:", total_layout)
        table_layout.addWidget(summary_group)
        
        # الأزرار
        export_layout = QHBoxLayout()
        export_layout.addStretch()
        self.abc_export_excel = QPushButton("تصدير Excel")
        self.abc_export_excel.clicked.connect(lambda: self.export_report_to_excel("abc"))
        export_layout.addWidget(self.abc_export_excel)
        self.abc_export_pdf = QPushButton("تصدير PDF")
        self.abc_export_pdf.clicked.connect(lambda: self.export_report_to_pdf("abc"))
        export_layout.addWidget(self.abc_export_pdf)
        self.abc_print = QPushButton("طباعة")
        self.abc_print.clicked.connect(lambda: self.print_report("abc"))
        export_layout.addWidget(self.abc_print)
        table_layout.addLayout(export_layout)
        
        splitter.addWidget(table_container_widget)
        
        # --- القسم السفلي من المقسّم ---
        chart_widget = QWidget()
        chart_layout = QVBoxLayout(chart_widget)
        self.abc_chart_view = QChartView()
        self.abc_chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
        chart_layout.addWidget(self.abc_chart_view)
        splitter.addWidget(chart_widget)
        
        content_layout.addWidget(splitter)


        # --- نهاية بناء الواجهة ---
        scroll_area.setWidget(scroll_content_widget)
        tab_layout.addWidget(scroll_area)
        
    def load_initial_data(self):
        """ # تعديل: تحميل البيانات الحقيقية للفلاتر """
        try:
            warehouses = self.report_logic.get_warehouses()
            categories = self.report_logic.get_categories()
            items = self.report_logic.get_items()
            
            # تعبئة قوائم المخازن
            for combo in [self.valuation_warehouse_combo, self.movement_warehouse_combo, self.slow_moving_warehouse_combo, self.reorder_warehouse_combo, self.expiry_warehouse_combo, self.turnover_warehouse_combo, self.abc_warehouse_combo]:
                combo.clear()
                combo.addItem("الكل", None)
                if warehouses:
                    for wh in warehouses:
                        combo.addItem(wh['name'], wh['id'])
            
            # تعبئة قوائم الفئات
            for combo in [self.valuation_category_combo, self.turnover_category_combo, self.abc_category_combo]:
                combo.clear()
                combo.addItem("الكل", None)
                if categories:
                    for cat in categories:
                        combo.addItem(cat['name'], cat['id'])
            
            # تعبئة قائمة الأصناف
            self.movement_item_combo.clear()
            self.movement_item_combo.addItem("الكل", None)
            if items:
                for item in items:
                    self.movement_item_combo.addItem(f"{item['item_code']} - {item['name_ar']}", item['id'])
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل بيانات الفلاتر: {e}")

    def run_stock_valuation_report(self):
        """ # تعديل: تفعيل تشغيل التقرير بالكامل """
        try:
            warehouse_id = self.valuation_warehouse_combo.currentData()
            category_id = self.valuation_category_combo.currentData()
            as_of_date = self.valuation_date.date().toString("yyyy-MM-dd")
            data = self.report_logic.get_stock_valuation_report(warehouse_id, category_id, as_of_date)
            
            self.valuation_table.setRowCount(0)
            if not data:
                QMessageBox.information(self, "تقرير فارغ", "لا توجد بيانات لعرضها حسب الفلاتر المحددة.")
                return

            total_quantity = 0
            total_value = 0
            for row_idx, item_row in enumerate(data):
                item = dict(item_row)
                self.valuation_table.insertRow(row_idx)
                self.valuation_table.setItem(row_idx, 0, QTableWidgetItem(item['item_code']))
                self.valuation_table.setItem(row_idx, 1, QTableWidgetItem(item['name_ar']))
                self.valuation_table.setItem(row_idx, 2, QTableWidgetItem(item['category_name']))
                self.valuation_table.setItem(row_idx, 3, QTableWidgetItem(item['warehouse_name']))
                self.valuation_table.setItem(row_idx, 4, QTableWidgetItem(str(item['current_quantity'])))
                self.valuation_table.setItem(row_idx, 5, QTableWidgetItem(item['unit_name'] or ""))
                self.valuation_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['average_cost']:.2f}"))
                self.valuation_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['total_value']:.2f}"))
                
                total_quantity += item.get('current_quantity', 0)
                total_value += item.get('total_value', 0)
            
            self.valuation_total_items.setText(str(len(data)))
            self.valuation_total_quantity.setText(f"{total_quantity:.2f}")
            self.valuation_total_value.setText(f"{total_value:,.2f}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تشغيل التقرير: {e}")

    def run_stock_movement_report(self):
        """
        تشغيل تقرير حركة المخزون
        """
        item_id = self.movement_item_combo.currentData()
        warehouse_id = self.movement_warehouse_combo.currentData()
        from_date = self.movement_from_date.date().toString("yyyy-MM-dd")
        to_date = self.movement_to_date.date().toString("yyyy-MM-dd")
        data = self.report_logic.get_stock_movement_report(item_id, warehouse_id, from_date, to_date)

        
        # الحصول على بيانات التقرير
        
        # عرض البيانات في الجدول
        self.movement_table.setRowCount(0)
        
        total_in = 0
        total_out = 0
        
        if data:
            for row_idx, item in enumerate(data):
                self.movement_table.insertRow(row_idx)
                self.movement_table.setItem(row_idx, 0, QTableWidgetItem(item['transaction_date']))
                self.movement_table.setItem(row_idx, 1, QTableWidgetItem(item['item_code']))
                self.movement_table.setItem(row_idx, 2, QTableWidgetItem(item['item_name']))
                self.movement_table.setItem(row_idx, 3, QTableWidgetItem(item['warehouse_name']))
                self.movement_table.setItem(row_idx, 4, QTableWidgetItem(item['transaction_type']))
                self.movement_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['quantity_in']:.2f}"))
                self.movement_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['quantity_out']:.2f}"))
                self.movement_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['unit_cost']:.2f}"))
                
                reference = f"{item['reference_document_type']} #{item['reference_document_id']}"
                if item['notes']:
                    reference += f" - {item['notes']}"
                self.movement_table.setItem(row_idx, 8, QTableWidgetItem(reference))
                
                total_in += item['quantity_in']
                total_out += item['quantity_out']
        
        # تحديث ملخص التقرير
        self.movement_total_transactions.setText(str(self.movement_table.rowCount()))
        self.movement_total_in.setText(f"{total_in:.2f}")
        self.movement_total_out.setText(f"{total_out:.2f}")
    
    def run_slow_moving_report(self):
        """
        تشغيل تقرير الأصناف بطيئة الحركة
        """
        warehouse_id = self.slow_moving_warehouse_combo.currentData()
        days = self.slow_moving_days.value()
        
        # الحصول على بيانات التقرير
        data = self.report_logic.get_slow_moving_items_report(days, warehouse_id)
        
        # عرض البيانات في الجدول
        self.slow_moving_table.setRowCount(0)
        
        total_value = 0
        
        if data:
            for row_idx, item in enumerate(data):
                self.slow_moving_table.insertRow(row_idx)
                self.slow_moving_table.setItem(row_idx, 0, QTableWidgetItem(item['item_code']))
                self.slow_moving_table.setItem(row_idx, 1, QTableWidgetItem(item['name_ar']))
                self.slow_moving_table.setItem(row_idx, 2, QTableWidgetItem(item['category_name']))
                self.slow_moving_table.setItem(row_idx, 3, QTableWidgetItem(item['warehouse_name']))
                self.slow_moving_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['current_quantity']:.2f}"))
                self.slow_moving_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['total_value']:.2f}"))
                
                last_movement = item['last_movement_date'] or "لا توجد حركة"
                self.slow_moving_table.setItem(row_idx, 6, QTableWidgetItem(last_movement))
                self.slow_moving_table.setItem(row_idx, 7, QTableWidgetItem(str(item['movement_count'])))
                
                total_value += item['total_value']
        
        # تحديث ملخص التقرير
        self.slow_moving_total_items.setText(str(self.slow_moving_table.rowCount()))
        self.slow_moving_total_value.setText(f"{total_value:.2f}")
    
    def run_reorder_point_report(self):
        """
        تشغيل تقرير نقاط إعادة الطلب
        """
        warehouse_id = self.reorder_warehouse_combo.currentData()
        
        # الحصول على بيانات التقرير
        data = self.report_logic.get_reorder_point_report(warehouse_id)
        
        # عرض البيانات في الجدول
        self.reorder_table.setRowCount(0)
        
        if data:
            for row_idx, item in enumerate(data):
                self.reorder_table.insertRow(row_idx)
                self.reorder_table.setItem(row_idx, 0, QTableWidgetItem(item['item_code']))
                self.reorder_table.setItem(row_idx, 1, QTableWidgetItem(item['name_ar']))
                self.reorder_table.setItem(row_idx, 2, QTableWidgetItem(item['category_name']))
                self.reorder_table.setItem(row_idx, 3, QTableWidgetItem(item['warehouse_name']))
                self.reorder_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['current_quantity']:.2f}"))
                self.reorder_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['reorder_level']:.2f}"))
                
                reorder_qty = item['reorder_quantity'] or 0
                self.reorder_table.setItem(row_idx, 6, QTableWidgetItem(f"{reorder_qty:.2f}"))
                
                # تلوين الصفوف حسب نسبة الكمية الحالية إلى نقطة إعادة الطلب
                ratio = item['current_quantity'] / item['reorder_level'] if item['reorder_level'] > 0 else 1
                
                if ratio <= 0.5:  # أقل من 50% من نقطة إعادة الطلب
                    for col in range(self.reorder_table.columnCount()):
                        self.reorder_table.item(row_idx, col).setBackground(QColor(255, 200, 200))  # أحمر فاتح
                elif ratio <= 0.8:  # أقل من 80% من نقطة إعادة الطلب
                    for col in range(self.reorder_table.columnCount()):
                        self.reorder_table.item(row_idx, col).setBackground(QColor(255, 255, 200))  # أصفر فاتح
        
        # تحديث ملخص التقرير
        self.reorder_total_items.setText(str(self.reorder_table.rowCount()))
    
    def run_expiry_date_report(self):
        """
        تشغيل تقرير الأصناف قريبة انتهاء الصلاحية
        """
        warehouse_id = self.expiry_warehouse_combo.currentData()
        days = self.expiry_days.value()
        
        # الحصول على بيانات التقرير
        data = self.report_logic.get_expiry_date_report(days, warehouse_id)
        
        # عرض البيانات في الجدول
        self.expiry_table.setRowCount(0)
        
        total_quantity = 0
        
        if data:
            for row_idx, item in enumerate(data):
                self.expiry_table.insertRow(row_idx)
                self.expiry_table.setItem(row_idx, 0, QTableWidgetItem(item['item_code']))
                self.expiry_table.setItem(row_idx, 1, QTableWidgetItem(item['name_ar']))
                self.expiry_table.setItem(row_idx, 2, QTableWidgetItem(item['category_name']))
                self.expiry_table.setItem(row_idx, 3, QTableWidgetItem(item['warehouse_name']))
                self.expiry_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['quantity']:.2f}"))
                self.expiry_table.setItem(row_idx, 5, QTableWidgetItem(item['expiry_date']))
                self.expiry_table.setItem(row_idx, 6, QTableWidgetItem(item['batch_number'] or ""))
                self.expiry_table.setItem(row_idx, 7, QTableWidgetItem(item['location_code'] or ""))
                
                total_quantity += item['quantity']
                
                # تلوين الصفوف حسب قرب تاريخ انتهاء الصلاحية
                expiry_date = datetime.datetime.strptime(item['expiry_date'], "%Y-%m-%d")
                today = datetime.datetime.now()
                days_until_expiry = (expiry_date - today).days
                
                if days_until_expiry <= 30:  # أقل من 30 يوم
                    for col in range(self.expiry_table.columnCount()):
                        self.expiry_table.item(row_idx, col).setBackground(QColor(255, 200, 200))  # أحمر فاتح
                elif days_until_expiry <= 60:  # أقل من 60 يوم
                    for col in range(self.expiry_table.columnCount()):
                        self.expiry_table.item(row_idx, col).setBackground(QColor(255, 255, 200))  # أصفر فاتح
        
        # تحديث ملخص التقرير
        self.expiry_total_items.setText(str(self.expiry_table.rowCount()))
        self.expiry_total_quantity.setText(f"{total_quantity:.2f}")
    
    def run_inventory_turnover_report(self):
        """
        تشغيل تقرير معدل دوران المخزون
        """
        warehouse_id = self.turnover_warehouse_combo.currentData()
        category_id = self.turnover_category_combo.currentData()
        from_date = self.turnover_from_date.date().toString("yyyy-MM-dd")
        to_date = self.turnover_to_date.date().toString("yyyy-MM-dd")
        
        # الحصول على بيانات التقرير
        data = self.report_logic.get_inventory_turnover_report(from_date, to_date, warehouse_id, category_id)
        
        # عرض البيانات في الجدول
        self.turnover_table.setRowCount(0)
        
        total_turnover = 0
        
        if data:
            for row_idx, item in enumerate(data):
                self.turnover_table.insertRow(row_idx)
                self.turnover_table.setItem(row_idx, 0, QTableWidgetItem(item['item_code']))
                self.turnover_table.setItem(row_idx, 1, QTableWidgetItem(item['name_ar']))
                self.turnover_table.setItem(row_idx, 2, QTableWidgetItem(item['category_name']))
                self.turnover_table.setItem(row_idx, 3, QTableWidgetItem(item['warehouse_name']))
                self.turnover_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['avg_quantity']:.2f}"))
                self.turnover_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['avg_value']:.2f}"))
                self.turnover_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['cogs']:.2f}"))
                self.turnover_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['turnover_ratio']:.2f}"))
                self.turnover_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['days_on_hand']:.0f}"))
                
                total_turnover += item['turnover_ratio']
                
                # تلوين الصفوف حسب معدل الدوران
                if item['turnover_ratio'] < 1:  # أقل من 1
                    for col in range(self.turnover_table.columnCount()):
                        self.turnover_table.item(row_idx, col).setBackground(QColor(255, 200, 200))  # أحمر فاتح
                elif item['turnover_ratio'] > 3:  # أكبر من 3
                    for col in range(self.turnover_table.columnCount()):
                        self.turnover_table.item(row_idx, col).setBackground(QColor(200, 255, 200))  # أخضر فاتح
        
        # تحديث ملخص التقرير
        self.turnover_total_items.setText(str(self.turnover_table.rowCount()))
        
        avg_turnover = total_turnover / self.turnover_table.rowCount() if self.turnover_table.rowCount() > 0 else 0
        self.turnover_avg_ratio.setText(f"{avg_turnover:.2f}")
    
    def run_abc_analysis_report(self):
        """
        تشغيل تقرير تحليل ABC
        """
        warehouse_id = self.abc_warehouse_combo.currentData()
        category_id = self.abc_category_combo.currentData()
        
        # الحصول على بيانات التقرير
        data = self.report_logic.get_abc_analysis_report(warehouse_id, category_id)
        
        # عرض البيانات في الجدول
        self.abc_table.setRowCount(0)
        
        if data['items']:
            for row_idx, item in enumerate(data['items']):
                self.abc_table.insertRow(row_idx)
                self.abc_table.setItem(row_idx, 0, QTableWidgetItem(item['item_code']))
                self.abc_table.setItem(row_idx, 1, QTableWidgetItem(item['name_ar']))
                self.abc_table.setItem(row_idx, 2, QTableWidgetItem(item['category_name']))
                self.abc_table.setItem(row_idx, 3, QTableWidgetItem(item['warehouse_name']))
                self.abc_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['total_value']:.2f}"))
                self.abc_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['percentage']:.2f}%"))
                self.abc_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['cumulative_percentage']:.2f}%"))
                
                # تلوين خلية فئة ABC
                abc_item = QTableWidgetItem(item['abc_class'])
                if item['abc_class'] == 'A':
                    abc_item.setBackground(QColor(200, 255, 200))  # أخضر فاتح
                elif item['abc_class'] == 'B':
                    abc_item.setBackground(QColor(255, 255, 200))  # أصفر فاتح
                else:
                    abc_item.setBackground(QColor(255, 200, 200))  # أحمر فاتح
                
                self.abc_table.setItem(row_idx, 7, abc_item)
        
        # تحديث ملخص التقرير
        summary = data['summary']
        
        self.abc_a_count.setText(str(summary['a_count']))
        self.abc_a_value.setText(f"{summary['a_value']:.2f}")
        self.abc_a_percentage.setText(f"{summary['a_percentage']:.2f}%")
        
        self.abc_b_count.setText(str(summary['b_count']))
        self.abc_b_value.setText(f"{summary['b_value']:.2f}")
        self.abc_b_percentage.setText(f"{summary['b_percentage']:.2f}%")
        
        self.abc_c_count.setText(str(summary['c_count']))
        self.abc_c_value.setText(f"{summary['c_value']:.2f}")
        self.abc_c_percentage.setText(f"{summary['c_percentage']:.2f}%")
        
        self.abc_total_count.setText(str(summary['total_count']))
        self.abc_total_value.setText(f"{summary['total_value']:.2f}")
        
        # إنشاء الرسم البياني
        self.create_abc_chart(summary)
    
    def create_abc_chart(self, summary):
        """
        إنشاء الرسم البياني لتحليل ABC
        
        المعلمات:
            summary (dict): ملخص تحليل ABC
        """
        # إنشاء مخطط دائري
        series = QPieSeries()
        
        # إضافة البيانات
        if summary['a_value'] > 0:
            a_slice = series.append(f"A ({summary['a_percentage']:.1f}%)", summary['a_value'])
            a_slice.setBrush(QColor(200, 255, 200))  # أخضر فاتح
        
        if summary['b_value'] > 0:
            b_slice = series.append(f"B ({summary['b_percentage']:.1f}%)", summary['b_value'])
            b_slice.setBrush(QColor(255, 255, 200))  # أصفر فاتح
        
        if summary['c_value'] > 0:
            c_slice = series.append(f"C ({summary['c_percentage']:.1f}%)", summary['c_value'])
            c_slice.setBrush(QColor(255, 200, 200))  # أحمر فاتح
        
        # إنشاء المخطط
        chart = QChart()
        chart.addSeries(series)
        chart.setTitle("توزيع قيمة المخزون حسب تحليل ABC")
        chart.legend().setVisible(True)
        chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
        
        # تعيين المخطط في العرض
        self.abc_chart_view.setChart(chart)
    
    def export_report_to_excel(self, report_type):
        """
        تصدير التقرير إلى ملف Excel
        
        المعلمات:
            report_type (str): نوع التقرير
        """
        # تحديد جدول التقرير المطلوب
        table = None
        title = ""
        
        if report_type == "valuation":
            table = self.valuation_table
            title = "تقرير تقييم المخزون"
        elif report_type == "movement":
            table = self.movement_table
            title = "تقرير حركة المخزون"
        elif report_type == "slow_moving":
            table = self.slow_moving_table
            title = "تقرير الأصناف بطيئة الحركة"
        elif report_type == "reorder":
            table = self.reorder_table
            title = "تقرير نقاط إعادة الطلب"
        elif report_type == "expiry":
            table = self.expiry_table
            title = "تقرير الأصناف قريبة انتهاء الصلاحية"
        elif report_type == "turnover":
            table = self.turnover_table
            title = "تقرير معدل دوران المخزون"
        elif report_type == "abc":
            table = self.abc_table
            title = "تقرير تحليل ABC"
        
        if not table or table.rowCount() == 0:
            QMessageBox.warning(self, "تنبيه", "لا توجد بيانات للتصدير")
            return
        
        # طلب مسار الملف
        file_path, _ = QFileDialog.getSaveFileName(
            self, "حفظ التقرير", f"{title}.xlsx", "Excel Files (*.xlsx)"
        )
        
        if not file_path:
            return
        
        try:
            # إنشاء DataFrame من بيانات الجدول
            data = []
            headers = []
            
            # استخراج العناوين
            for col in range(table.columnCount()):
                if not table.isColumnHidden(col):
                    headers.append(table.horizontalHeaderItem(col).text())
            
            # استخراج البيانات
            for row in range(table.rowCount()):
                row_data = []
                for col in range(table.columnCount()):
                    if not table.isColumnHidden(col):
                        item = table.item(row, col)
                        row_data.append(item.text() if item else "")
                data.append(row_data)
            
            # إنشاء DataFrame
            df = pd.DataFrame(data, columns=headers)
            
            # حفظ إلى Excel
            df.to_excel(file_path, sheet_name=title, index=False)
            
            QMessageBox.information(self, "نجاح", f"تم تصدير التقرير بنجاح إلى {file_path}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء تصدير التقرير: {str(e)}")
    
    def export_report_to_pdf(self, report_type):
        """
        تصدير التقرير إلى ملف PDF
        
        المعلمات:
            report_type (str): نوع التقرير
        """
        # تحديد جدول التقرير المطلوب
        table = None
        title = ""
        
        if report_type == "valuation":
            table = self.valuation_table
            title = "تقرير تقييم المخزون"
        elif report_type == "movement":
            table = self.movement_table
            title = "تقرير حركة المخزون"
        elif report_type == "slow_moving":
            table = self.slow_moving_table
            title = "تقرير الأصناف بطيئة الحركة"
        elif report_type == "reorder":
            table = self.reorder_table
            title = "تقرير نقاط إعادة الطلب"
        elif report_type == "expiry":
            table = self.expiry_table
            title = "تقرير الأصناف قريبة انتهاء الصلاحية"
        elif report_type == "turnover":
            table = self.turnover_table
            title = "تقرير معدل دوران المخزون"
        elif report_type == "abc":
            table = self.abc_table
            title = "تقرير تحليل ABC"
        
        if not table or table.rowCount() == 0:
            QMessageBox.warning(self, "تنبيه", "لا توجد بيانات للتصدير")
            return
        
        # طلب مسار الملف
        file_path, _ = QFileDialog.getSaveFileName(
            self, "حفظ التقرير", f"{title}.pdf", "PDF Files (*.pdf)"
        )
        
        if not file_path:
            return
        
        try:
            # إنشاء DataFrame من بيانات الجدول
            data = []
            headers = []
            
            # استخراج العناوين
            for col in range(table.columnCount()):
                if not table.isColumnHidden(col):
                    headers.append(table.horizontalHeaderItem(col).text())
            
            # استخراج البيانات
            for row in range(table.rowCount()):
                row_data = []
                for col in range(table.columnCount()):
                    if not table.isColumnHidden(col):
                        item = table.item(row, col)
                        row_data.append(item.text() if item else "")
                data.append(row_data)
            
            # إنشاء DataFrame
            df = pd.DataFrame(data, columns=headers)
            
            # إنشاء ملف HTML مؤقت
            html_content = f"""
            <!DOCTYPE html>
            <html dir="rtl">
            <head>
                <meta charset="UTF-8">
                <title>{title}</title>
                <style>
                    body {{ font-family: Arial, sans-serif; }}
                    h1 {{ text-align: center; }}
                    table {{ width: 100%; border-collapse: collapse; }}
                    th, td {{ border: 1px solid #ddd; padding: 8px; text-align: right; }}
                    th {{ background-color: #f2f2f2; }}
                    tr:nth-child(even) {{ background-color: #f9f9f9; }}
                </style>
            </head>
            <body>
                <h1>{title}</h1>
                {df.to_html(index=False)}
            </body>
            </html>
            """
            
            temp_html = os.path.join(os.path.dirname(file_path), "temp_report.html")
            with open(temp_html, "w", encoding="utf-8") as f:
                f.write(html_content)
            
            # تحويل HTML إلى PDF
            from weasyprint import HTML
            HTML(temp_html).write_pdf(file_path)
            
            # حذف الملف المؤقت
            os.remove(temp_html)
            
            QMessageBox.information(self, "نجاح", f"تم تصدير التقرير بنجاح إلى {file_path}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء تصدير التقرير: {str(e)}")
    
    def print_report(self, report_type):
        """
        طباعة التقرير
        
        المعلمات:
            report_type (str): نوع التقرير
        """
        # تحديد جدول التقرير المطلوب
        table = None
        title = ""
        
        if report_type == "valuation":
            table = self.valuation_table
            title = "تقرير تقييم المخزون"
        elif report_type == "movement":
            table = self.movement_table
            title = "تقرير حركة المخزون"
        elif report_type == "slow_moving":
            table = self.slow_moving_table
            title = "تقرير الأصناف بطيئة الحركة"
        elif report_type == "reorder":
            table = self.reorder_table
            title = "تقرير نقاط إعادة الطلب"
        elif report_type == "expiry":
            table = self.expiry_table
            title = "تقرير الأصناف قريبة انتهاء الصلاحية"
        elif report_type == "turnover":
            table = self.turnover_table
            title = "تقرير معدل دوران المخزون"
        elif report_type == "abc":
            table = self.abc_table
            title = "تقرير تحليل ABC"
        
        if not table or table.rowCount() == 0:
            QMessageBox.warning(self, "تنبيه", "لا توجد بيانات للطباعة")
            return
        
        try:
            # إنشاء طابعة
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setPageOrientation(QPageLayout.Orientation.Landscape)
            
            # فتح مربع حوار الطباعة
            dialog = QPrintDialog(printer, self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            
            # إنشاء DataFrame من بيانات الجدول
            data = []
            headers = []
            
            # استخراج العناوين
            for col in range(table.columnCount()):
                if not table.isColumnHidden(col):
                    headers.append(table.horizontalHeaderItem(col).text())
            
            # استخراج البيانات
            for row in range(table.rowCount()):
                row_data = []
                for col in range(table.columnCount()):
                    if not table.isColumnHidden(col):
                        item = table.item(row, col)
                        row_data.append(item.text() if item else "")
                data.append(row_data)
            
            # إنشاء DataFrame
            df = pd.DataFrame(data, columns=headers)
            
            # إنشاء ملف HTML مؤقت
            html_content = f"""
            <!DOCTYPE html>
            <html dir="rtl">
            <head>
                <meta charset="UTF-8">
                <title>{title}</title>
                <style>
                    body {{ font-family: Arial, sans-serif; }}
                    h1 {{ text-align: center; }}
                    table {{ width: 100%; border-collapse: collapse; }}
                    th, td {{ border: 1px solid #ddd; padding: 8px; text-align: right; }}
                    th {{ background-color: #f2f2f2; }}
                    tr:nth-child(even) {{ background-color: #f9f9f9; }}
                </style>
            </head>
            <body>
                <h1>{title}</h1>
                {df.to_html(index=False)}
            </body>
            </html>
            """
            
            temp_dir = os.path.join(os.path.expanduser("~"), "temp")
            os.makedirs(temp_dir, exist_ok=True)
            temp_html = os.path.join(temp_dir, "temp_report.html")
            with open(temp_html, "w", encoding="utf-8") as f:
                f.write(html_content)
            
            # طباعة HTML
            from PyQt6.QtWebEngineWidgets import QWebEngineView
            from PyQt6.QtCore import QUrl
            
            web_view = QWebEngineView()
            web_view.load(QUrl.fromLocalFile(temp_html))
            
            def handle_print_finished():
                # حذف الملف المؤقت
                try:
                    os.remove(temp_html)
                except:
                    pass
                web_view.deleteLater()
            
            def handle_load_finished(success):
                if success:
                    web_view.page().print(printer, handle_print_finished)
            
            web_view.loadFinished.connect(handle_load_finished)
            
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء الطباعة: {str(e)}")


def create_ui():
    """
    إنشاء واجهة المستخدم لوحدة تقارير المخزون
    
    العائد:
        QWidget: واجهة المستخدم
    """
    return InventoryReportWidget()
