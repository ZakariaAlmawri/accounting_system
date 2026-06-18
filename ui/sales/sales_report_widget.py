# accounting_system/ui/sales/sales_report_widget.py

"""
وحدة تقارير المبيعات - تتيح عرض وتحليل بيانات المبيعات بواجهة تبويبات حديثة وتصفية تلقائية.
تم بناء الوحدة لتكون مماثلة لوحدة تقارير المشتريات، مع وظائف الطباعة والتصدير الكاملة.
واجهة الفلترة مصممة بشكل شبكي أفقي لتوفير المساحة وسهولة الاستخدام.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QDateEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QTabWidget, QGroupBox, QFileDialog, 
    QApplication, QScrollArea, QFrame, QSizePolicy # <<< إضافة QScrollArea, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal, QUrl
from PyQt6.QtGui import QFont, QPainter, QDesktopServices, QIcon
from PyQt6.QtPrintSupport import QPrinter, QPrintPreviewDialog

import traceback
import sys
import os
import csv
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import numpy as np

# استيراد مدير المبيعات
from modules.sales.sales_manager import SalesManager

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# =============================================================================
#  دوال مساعدة للطباعة والتصدير
# =============================================================================

def export_table_to_csv(table_widget, report_name):
    if table_widget.rowCount() == 0:
        QMessageBox.information(table_widget, "معلومات", "لا توجد بيانات لتصديرها.")
        return
    path, _ = QFileDialog.getSaveFileName(
        table_widget, "حفظ كـ CSV", f"{report_name}_{QDate.currentDate().toString('yyyyMMdd')}.csv", "CSV Files (*.csv)"
    )
    if path:
        try:
            with open(path, 'w', newline='', encoding='utf-8-sig') as file:
                writer = csv.writer(file)
                headers = [table_widget.horizontalHeaderItem(i).text() for i in range(table_widget.columnCount())]
                writer.writerow(headers)
                for row in range(table_widget.rowCount()):
                    row_data = [table_widget.item(row, col).text() if table_widget.item(row, col) else '' for col in range(table_widget.columnCount())]
                    writer.writerow(row_data)
            QMessageBox.information(table_widget, "نجاح", f"تم تصدير التقرير بنجاح إلى:\n{path}")
        except Exception as e:
            QMessageBox.critical(table_widget, "خطأ", f"حدث خطأ أثناء تصدير الملف: {e}")

def print_widget_preview(widget_to_print, window_title):
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    preview_dialog = QPrintPreviewDialog(printer, widget_to_print)
    preview_dialog.setWindowTitle(window_title)
    def paint_request(printer):
        painter = QPainter(printer)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        widget_to_print.render(painter)
    preview_dialog.paintRequested.connect(paint_request)
    preview_dialog.exec()

# =============================================================================
#  الفلاتر
# =============================================================================

class BaseSalesFilterWidget(QWidget):
    filterChanged = pyqtSignal()
    def __init__(self, parent=None):
        super().__init__(parent)
        self.sales_manager = SalesManager()
        self.init_ui()

    def init_ui(self):
        self.filter_layout = QGridLayout(self)
        self.filter_layout.setContentsMargins(10, 10, 10, 10)
        self.filter_layout.setSpacing(10)
        self.start_date_edit = QDateEdit(QDate.currentDate().addMonths(-1), calendarPopup=True)
        self.start_date_edit.dateChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("من تاريخ:"), 0, 0)
        self.filter_layout.addWidget(self.start_date_edit, 0, 1)
        self.end_date_edit = QDateEdit(QDate.currentDate(), calendarPopup=True)
        self.end_date_edit.dateChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("إلى تاريخ:"), 0, 2)
        self.filter_layout.addWidget(self.end_date_edit, 0, 3)

    def get_common_filter_data(self):
        return {'start_date': self.start_date_edit.date().toString("yyyy-MM-dd"), 'end_date': self.end_date_edit.date().toString("yyyy-MM-dd")}

class SalesReportFilterWidget(BaseSalesFilterWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.add_report_filters()

    def add_report_filters(self):
        self.customer_combo = QComboBox()
        self.customer_combo.currentIndexChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("العميل:"), 0, 4)
        self.filter_layout.addWidget(self.customer_combo, 0, 5)
        self.warehouse_combo = QComboBox()
        self.warehouse_combo.currentIndexChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("المخزن:"), 0, 6)
        self.filter_layout.addWidget(self.warehouse_combo, 0, 7)
        self.item_combo = QComboBox()
        self.item_combo.currentIndexChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("الصنف:"), 1, 0)
        self.filter_layout.addWidget(self.item_combo, 1, 1, 1, 3)
        self.status_combo = QComboBox()
        self.status_combo.currentIndexChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("الحالة:"), 1, 4)
        self.filter_layout.addWidget(self.status_combo, 1, 5)
        self.filter_layout.setColumnStretch(8, 1)
        self.load_combos()

    def load_combos(self):
        self.customer_combo.addItem("الكل", None)
        customers = self.sales_manager.get_active_customers_for_selection()
        if customers:
            for customer in customers:
                self.customer_combo.addItem(customer['name'], customer['id'])
        self.warehouse_combo.addItem("الكل", None)
        warehouses = self.sales_manager.get_active_warehouses_for_selection()
        if warehouses:
            for warehouse in warehouses:
                self.warehouse_combo.addItem(warehouse['name'], warehouse['id'])
        self.item_combo.addItem("الكل", None)
        items = self.sales_manager.get_active_items_for_so()
        if items:
            for item in items:
                self.item_combo.addItem(f"{item['item_code']} - {item['name_ar']}", item['id'])

    def get_filter_data(self):
        data = self.get_common_filter_data()
        data.update({'customer_id': self.customer_combo.currentData(), 'warehouse_id': self.warehouse_combo.currentData(), 'item_id': self.item_combo.currentData(), 'status': self.status_combo.currentData()})
        return data

# =============================================================================
#  التبويبات
# =============================================================================

class BaseReportTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.table_widget = None
        self.report_name = "report"
        self.report_title = "Report"
        self.sales_manager = SalesManager()

    def export_to_csv(self):
        if self.table_widget:
            export_table_to_csv(self.table_widget, self.report_name)

    def handle_pdf_generation(self, pdf_generator_func, filters):
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = pdf_generator_func(filters)
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if file_path:
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ التقرير كـ PDF", os.path.basename(file_path), "PDF Files (*.pdf)")
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    msg_box = QMessageBox(self); msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ التقرير بنجاح في:\n{save_path}"); msg_box.setWindowTitle("نجاح الطباعة")
                    open_button = msg_box.addButton("فتح الملف", QMessageBox.ButtonRole.ActionRole)
                    msg_box.addButton("موافق", QMessageBox.ButtonRole.AcceptRole)
                    msg_box.exec()
                    if msg_box.clickedButton() == open_button:
                        QDesktopServices.openUrl(QUrl.fromLocalFile(save_path))
            else:
                QMessageBox.warning(self, "لا توجد بيانات", message)
        except Exception as e:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ أثناء الطباعة: {e}\n{traceback.format_exc()}")

class SalesQuotationReportTab(BaseReportTab):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.report_name = "Sales_Quotations"; self.report_title = "تقرير عروض الأسعار"
        self.init_ui()
        self.filter_widget.filterChanged.connect(self.load_report_data)
        self.export_btn.clicked.connect(self.export_to_csv)
        self.print_btn.clicked.connect(self.print_report)
        self.load_report_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        filter_group = QGroupBox("خيارات التصفية"); self.filter_widget = SalesReportFilterWidget()
        self.filter_widget.status_combo.addItem("الكل", None); self.filter_widget.status_combo.addItems(["Draft", "Sent", "Accepted", "Rejected", "Expired", "Converted"])
        self.filter_widget.warehouse_combo.setVisible(False); self.filter_widget.layout().itemAtPosition(0, 6).widget().setVisible(False)
        filter_group.setLayout(self.filter_widget.layout()); layout.addWidget(filter_group)
        report_group = QGroupBox("النتائج"); report_layout = QVBoxLayout(report_group)
        buttons_layout = QHBoxLayout(); self.print_btn = QPushButton("طباعة"); self.export_btn = QPushButton("تصدير CSV")
        buttons_layout.addStretch(); buttons_layout.addWidget(self.export_btn); buttons_layout.addWidget(self.print_btn)
        report_layout.addLayout(buttons_layout)
        self.table_widget = QTableWidget(); self.table_widget.setColumnCount(5)
        self.table_widget.setHorizontalHeaderLabels(["رقم العرض", "تاريخ العرض", "العميل", "المبلغ الإجمالي", "الحالة"])
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        report_layout.addWidget(self.table_widget); layout.addWidget(report_group)
    
    def load_report_data(self):
        data = self.sales_manager.get_all_sales_quotations_summary(self.filter_widget.get_filter_data())
        self.table_widget.setRowCount(0)
        if not data: return
        self.table_widget.setRowCount(len(data))
        for row, r in enumerate(data):
            self.table_widget.setItem(row, 0, QTableWidgetItem(r['quotation_number']))
            self.table_widget.setItem(row, 1, QTableWidgetItem(str(r['quotation_date'])))
            self.table_widget.setItem(row, 2, QTableWidgetItem(r['customer_name']))
            self.table_widget.setItem(row, 3, QTableWidgetItem(f"{r['total_amount']:,.2f} {r['currency_code']}"))
            self.table_widget.setItem(row, 4, QTableWidgetItem(r['status']))

    def print_report(self):
        self.handle_pdf_generation(self.sales_manager.generate_sq_report_pdf, self.filter_widget.get_filter_data())

# (الكود الخاص بباقي التبويبات الجدولية يبقى كما هو)
# SalesOrderReportTab, DeliveryNoteReportTab, SalesInvoiceReportTab

class SalesOrderReportTab(BaseReportTab):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.report_name = "Sales_Orders"; self.report_title = "تقرير أوامر البيع"
        self.init_ui()
        self.filter_widget.filterChanged.connect(self.load_report_data)
        self.export_btn.clicked.connect(self.export_to_csv)
        self.print_btn.clicked.connect(self.print_report)
        self.load_report_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        filter_group = QGroupBox("خيارات التصفية"); self.filter_widget = SalesReportFilterWidget()
        self.filter_widget.status_combo.addItems(["الكل", "Draft", "Confirmed", "Partially Shipped", "Fully Shipped", "Invoiced", "Cancelled"])
        self.filter_widget.status_combo.model().item(0).setData(None); filter_group.setLayout(self.filter_widget.layout())
        layout.addWidget(filter_group); report_group = QGroupBox("النتائج"); report_layout = QVBoxLayout(report_group)
        buttons_layout = QHBoxLayout(); self.print_btn = QPushButton("طباعة"); self.export_btn = QPushButton("تصدير CSV")
        buttons_layout.addStretch(); buttons_layout.addWidget(self.export_btn); buttons_layout.addWidget(self.print_btn)
        report_layout.addLayout(buttons_layout)
        self.table_widget = QTableWidget(); self.table_widget.setColumnCount(6)
        self.table_widget.setHorizontalHeaderLabels(["رقم الأمر", "تاريخ الأمر", "العميل", "المخزن", "المبلغ الإجمالي", "الحالة"])
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        report_layout.addWidget(self.table_widget); layout.addWidget(report_group)
    
    def load_report_data(self):
        data = self.sales_manager.get_all_sales_orders_summary(self.filter_widget.get_filter_data())
        self.table_widget.setRowCount(0)
        if not data: return
        self.table_widget.setRowCount(len(data))
        for row, r in enumerate(data):
            self.table_widget.setItem(row, 0, QTableWidgetItem(r['order_number']))
            self.table_widget.setItem(row, 1, QTableWidgetItem(str(r['order_date'])))
            self.table_widget.setItem(row, 2, QTableWidgetItem(r['customer_name']))
            self.table_widget.setItem(row, 3, QTableWidgetItem(r['warehouse_name']))
            self.table_widget.setItem(row, 4, QTableWidgetItem(f"{r['total_amount']:,.2f} {r['currency_code']}"))
            self.table_widget.setItem(row, 5, QTableWidgetItem(r['status']))

    def print_report(self):
        self.handle_pdf_generation(self.sales_manager.generate_so_report_pdf, self.filter_widget.get_filter_data())

class DeliveryNoteReportTab(BaseReportTab):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.report_name = "Delivery_Notes"; self.report_title = "تقرير مذكرات التسليم"
        self.init_ui()
        self.filter_widget.filterChanged.connect(self.load_report_data)
        self.export_btn.clicked.connect(self.export_to_csv)
        self.print_btn.clicked.connect(self.print_report)
        self.load_report_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        filter_group = QGroupBox("خيارات التصفية"); self.filter_widget = SalesReportFilterWidget()
        self.filter_widget.status_combo.addItems(["الكل", "Draft", "Shipped", "Delivered", "Cancelled"])
        self.filter_widget.status_combo.model().item(0).setData(None); filter_group.setLayout(self.filter_widget.layout())
        layout.addWidget(filter_group); report_group = QGroupBox("النتائج"); report_layout = QVBoxLayout(report_group)
        buttons_layout = QHBoxLayout(); self.print_btn = QPushButton("طباعة"); self.export_btn = QPushButton("تصدير CSV")
        buttons_layout.addStretch(); buttons_layout.addWidget(self.export_btn); buttons_layout.addWidget(self.print_btn)
        report_layout.addLayout(buttons_layout)
        self.table_widget = QTableWidget(); self.table_widget.setColumnCount(6)
        self.table_widget.setHorizontalHeaderLabels(["رقم المذكرة", "تاريخ الشحن", "العميل", "المخزن", "أمر البيع", "الحالة"])
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        report_layout.addWidget(self.table_widget); layout.addWidget(report_group)

    def load_report_data(self):
        data = self.sales_manager.get_all_delivery_notes_summary(self.filter_widget.get_filter_data())
        self.table_widget.setRowCount(0)
        if not data: return
        self.table_widget.setRowCount(len(data))
        for row, r in enumerate(data):
            self.table_widget.setItem(row, 0, QTableWidgetItem(r['delivery_note_number']))
            self.table_widget.setItem(row, 1, QTableWidgetItem(str(r['ship_date'])))
            self.table_widget.setItem(row, 2, QTableWidgetItem(r['customer_name']))
            self.table_widget.setItem(row, 3, QTableWidgetItem(r['warehouse_name']))
            self.table_widget.setItem(row, 4, QTableWidgetItem(r.get('sales_order_number', '')))
            self.table_widget.setItem(row, 5, QTableWidgetItem(r['status']))
            
    def print_report(self):
        self.handle_pdf_generation(self.sales_manager.generate_dn_report_pdf, self.filter_widget.get_filter_data())

class SalesInvoiceReportTab(BaseReportTab):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.report_name = "Sales_Invoices"; self.report_title = "تقرير فواتير المبيعات"
        self.init_ui()
        self.filter_widget.filterChanged.connect(self.load_report_data)
        self.export_btn.clicked.connect(self.export_to_csv)
        self.print_btn.clicked.connect(self.print_report)
        self.load_report_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        filter_group = QGroupBox("خيارات التصفية"); self.filter_widget = SalesReportFilterWidget()
        self.filter_widget.status_combo.addItems(["الكل", "Draft", "Posted", "Paid", "Partially Paid", "Cancelled"])
        self.filter_widget.status_combo.model().item(0).setData(None); self.filter_widget.warehouse_combo.setVisible(False)
        self.filter_widget.layout().itemAtPosition(0, 6).widget().setVisible(False); filter_group.setLayout(self.filter_widget.layout())
        layout.addWidget(filter_group); report_group = QGroupBox("النتائج"); report_layout = QVBoxLayout(report_group)
        buttons_layout = QHBoxLayout(); self.print_btn = QPushButton("طباعة"); self.export_btn = QPushButton("تصدير CSV")
        buttons_layout.addStretch(); buttons_layout.addWidget(self.export_btn); buttons_layout.addWidget(self.print_btn)
        report_layout.addLayout(buttons_layout)
        self.table_widget = QTableWidget(); self.table_widget.setColumnCount(7)
        self.table_widget.setHorizontalHeaderLabels(["رقم الفاتورة", "تاريخ الفاتورة", "العميل", "الإجمالي", "المدفوع", "المتبقي", "الحالة"])
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        report_layout.addWidget(self.table_widget); layout.addWidget(report_group)

    def load_report_data(self):
        data = self.sales_manager.get_all_sales_invoices_summary(self.filter_widget.get_filter_data())
        self.table_widget.setRowCount(0)
        if not data: return
        self.table_widget.setRowCount(len(data))
        for row, r in enumerate(data):
            total = r.get('total_amount', 0.0); paid = r.get('amount_paid', 0.0); due = total - paid
            self.table_widget.setItem(row, 0, QTableWidgetItem(r['invoice_number']))
            self.table_widget.setItem(row, 1, QTableWidgetItem(str(r['invoice_date'])))
            self.table_widget.setItem(row, 2, QTableWidgetItem(r['customer_name']))
            self.table_widget.setItem(row, 3, QTableWidgetItem(f"{total:,.2f} {r['currency_code']}"))
            self.table_widget.setItem(row, 4, QTableWidgetItem(f"{paid:,.2f}"))
            self.table_widget.setItem(row, 5, QTableWidgetItem(f"{due:,.2f}"))
            self.table_widget.setItem(row, 6, QTableWidgetItem(r['status']))

    def print_report(self):
        self.handle_pdf_generation(self.sales_manager.generate_si_report_pdf, self.filter_widget.get_filter_data())

# =============================================================================
# >>>>> بداية التعديل: استبدل كلاس SalesAnalyticsTab بالكامل بهذا الكود <<<<<
# =============================================================================
class SalesAnalyticsTab(QWidget):
    """تبويب تحليلات المبيعات (النسخة النهائية مع تعديل التشخيص)."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.sales_manager = SalesManager()
        self.init_ui()
        self.filter_widget.filterChanged.connect(self.load_analytics_data)
        self.print_btn.clicked.connect(self.print_preview)
        self.export_images_btn.clicked.connect(self.export_charts_as_images)
        self.load_analytics_data()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        
        # --- مجموعة الفلاتر ---
        filter_group = QGroupBox("خيارات التصفية")
        self.filter_widget = BaseSalesFilterWidget()
        filter_group.setLayout(self.filter_widget.layout())
        main_layout.addWidget(filter_group)
        
        # --- الحاوية القابلة للتمرير ---
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        # واجهة داخلية لحمل الرسوم البيانية
        self.charts_container = QWidget()
        charts_layout = QVBoxLayout(self.charts_container)
        charts_layout.setContentsMargins(10, 10, 10, 10)
        charts_layout.setSpacing(15)

        # --- سطر التشخيص ---
        # تم وضع ارتفاع أدنى كبير جداً بشكل مؤقت لإجبار شريط التمرير على الظهور
        # إذا ظهر الشريط، فالمشكلة في حجم الرسوم. إذا لم يظهر، فالمشكلة في الواجهة الأعلى.
        self.charts_container.setMinimumHeight(1200)

        # --- إنشاء الرسوم البيانية ---
        self.customer_figure = Figure(figsize=(5, 4))
        self.customer_canvas = FigureCanvas(self.customer_figure)
        charts_layout.addWidget(self.create_chart_group("أعلى 10 عملاء", self.customer_canvas))

        self.item_figure = Figure(figsize=(5, 4))
        self.item_canvas = FigureCanvas(self.item_figure)
        charts_layout.addWidget(self.create_chart_group("أعلى 10 أصناف مبيعًا", self.item_canvas))

        self.month_figure = Figure(figsize=(5, 4))
        self.month_canvas = FigureCanvas(self.month_figure)
        charts_layout.addWidget(self.create_chart_group("المبيعات الشهرية", self.month_canvas))
        
        charts_layout.addStretch(1) # لإضافة فراغ مرن في الأسفل

        self.scroll_area.setWidget(self.charts_container)
        main_layout.addWidget(self.scroll_area)
        
        # --- أزرار الإجراءات ---
        buttons_layout = QHBoxLayout()
        self.print_btn = QPushButton("طباعة التقرير")
        self.export_images_btn = QPushButton("تصدير كصور")
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.export_images_btn)
        buttons_layout.addWidget(self.print_btn)
        main_layout.addLayout(buttons_layout)

    def create_chart_group(self, title, canvas):
        group = QGroupBox(title)
        layout = QVBoxLayout(group)
        layout.addWidget(canvas)
        return group
        
    def load_analytics_data(self):
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            filter_data = self.filter_widget.get_common_filter_data()
            data = self.sales_manager.get_sales_analytics(filter_data)
            self.update_customer_chart(data.get('by_customer', []))
            self.update_item_chart(data.get('by_item', []))
            self.update_month_chart(data.get('by_month', []))
        finally:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def update_customer_chart(self, data):
        self.customer_figure.clear()
        if not data: self.customer_canvas.draw(); return
        ax = self.customer_figure.add_subplot(111)
        customers = [r['customer_name'] for r in reversed(data)]
        amounts = [r['total_amount'] for r in reversed(data)]
        ax.barh(customers, amounts, color='mediumseagreen')
        ax.set_xlabel('إجمالي المبيعات')
        self.customer_figure.tight_layout()
        self.customer_canvas.draw()

    def update_item_chart(self, data):
        self.item_figure.clear()
        if not data: self.item_canvas.draw(); return
        ax = self.item_figure.add_subplot(111)
        items = [r['item_name'] for r in data]
        amounts = [r['total_amount'] for r in data]
        ax.pie(amounts, labels=items, autopct='%1.1f%%', startangle=90, counterclock=False)
        ax.axis('equal')
        self.item_figure.tight_layout()
        self.item_canvas.draw()

    def update_month_chart(self, data):
        self.month_figure.clear()
        if not data: self.month_canvas.draw(); return
        ax = self.month_figure.add_subplot(111)
        months = [r['month'] for r in data]
        amounts = [r['total_amount'] for r in data]
        ax.plot(months, amounts, marker='o', linestyle='-', color='teal')
        ax.set_ylabel('إجمالي المبيعات')
        ax.grid(True, linestyle='--', alpha=0.6)
        ax.tick_params(axis='x', rotation=45)
        self.month_figure.tight_layout()
        self.month_canvas.draw()
    
    def print_preview(self):
        print_widget_preview(self.charts_container, "معاينة طباعة تقرير التحليلات")
        
    def export_charts_as_images(self):
        dir_path = QFileDialog.getExistingDirectory(self, "اختر مجلد لحفظ الصور")
        if not dir_path: return
        try:
            self.customer_figure.savefig(os.path.join(dir_path, "sales_by_customer.png"), dpi=300)
            self.item_figure.savefig(os.path.join(dir_path, "sales_by_item.png"), dpi=300)
            self.month_figure.savefig(os.path.join(dir_path, "sales_by_month.png"), dpi=300)
            QMessageBox.information(self, "نجاح", f"تم حفظ الرسوم البيانية بنجاح في:\n{dir_path}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء حفظ الصور: {e}")
# =============================================================================
# >>>>> نهاية التعديل <<<<<
# =============================================================================


# =============================================================================
#  الواجهة الرئيسية للتطبيق
# =============================================================================

class SalesReportWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تقارير المبيعات")
        try:
            self.setWindowIcon(QIcon(resource_path("assets/icons/sales_report.png")))
        except: pass
        self.init_ui()
    
    def init_ui(self):
        main_layout = QVBoxLayout(self)
        self.tab_widget = QTabWidget()
        
        self.tab_widget.addTab(SalesQuotationReportTab(), "عروض الأسعار")
        self.tab_widget.addTab(SalesOrderReportTab(), "أوامر البيع")
        self.tab_widget.addTab(DeliveryNoteReportTab(), "مذكرات التسليم")
        self.tab_widget.addTab(SalesInvoiceReportTab(), "فواتير المبيعات")
        self.tab_widget.addTab(SalesAnalyticsTab(), "تحليلات المبيعات")
        
        main_layout.addWidget(self.tab_widget)
        self.setLayout(main_layout)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    try:
        font = QFont("Arial", 10) 
        app.setFont(font)
    except: pass
    window = SalesReportWidget()
    window.resize(800, 700) # تم زيادة الحجم الافتراضي
    window.show()
    sys.exit(app.exec())