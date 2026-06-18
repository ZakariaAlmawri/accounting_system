"""
وحدة تقارير المشتريات - تتيح عرض وتحليل بيانات المشتريات بواجهة تبويبات حديثة وتصفية تلقائية.
تم تحديث الوحدة لتشمل وظائف الطباعة والتصدير الكاملة لكل تبويب.
تم تعديل واجهة الفلترة لتصبح بشكل شبكي أفقي لتوفير المساحة.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,  # تم استبدال QFormLayout بـ QGridLayout
    QPushButton, QDateEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QTabWidget, QTextEdit, QGroupBox, QSplitter,
    QFileDialog, QApplication
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal
from PyQt6.QtGui import QFont, QPainter
from PyQt6.QtPrintSupport import QPrinter, QPrintPreviewDialog
from PyQt6.QtGui import QFont, QIcon,QDesktopServices
from PyQt6.QtCore import QUrl

import traceback
import sys
import os
import csv
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import numpy as np

# استيراد مدير المشتريات
from modules.purchases.purchase_manager import PurchaseManager

# =============================================================================
#  دوال مساعدة للطباعة والتصدير
# =============================================================================

def export_table_to_csv(table_widget, report_name):
    """
    دالة عامة لتصدير بيانات جدول إلى ملف CSV.
    :param table_widget: الجدول المراد تصديره.
    :param report_name: اسم التقرير لاستخدامه في اسم الملف.
    """
    if table_widget.rowCount() == 0:
        QMessageBox.information(table_widget, "معلومات", "لا توجد بيانات لتصديرها.")
        return

    path, _ = QFileDialog.getSaveFileName(
        table_widget, 
        "حفظ كـ CSV", 
        f"{report_name}_{QDate.currentDate().toString('yyyyMMdd')}.csv", 
        "CSV Files (*.csv)"
    )

    if path:
        try:
            with open(path, 'w', newline='', encoding='utf-8-sig') as file:
                writer = csv.writer(file)
                
                # كتابة رؤوس الأعمدة
                headers = [table_widget.horizontalHeaderItem(i).text() for i in range(table_widget.columnCount())]
                writer.writerow(headers)
                
                # كتابة البيانات
                for row in range(table_widget.rowCount()):
                    row_data = [table_widget.item(row, col).text() if table_widget.item(row, col) else '' for col in range(table_widget.columnCount())]
                    writer.writerow(row_data)
            QMessageBox.information(table_widget, "نجاح", f"تم تصدير التقرير بنجاح إلى:\n{path}")
        except Exception as e:
            QMessageBox.critical(table_widget, "خطأ", f"حدث خطأ أثناء تصدير الملف: {e}")

def print_widget_preview(widget_to_print, window_title):
    """
    دالة عامة لطباعة أي واجهة (جدول أو مخطط).
    :param widget_to_print: الواجهة المراد طباعتها.
    :param window_title: عنوان نافذة المعاينة.
    """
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
#  الفلاتر الأساسية والمتخصصة
# =============================================================================

class BaseFilterWidget(QWidget):
    """واجهة التصفية الأساسية التي تستخدم الآن QGridLayout."""
    filterChanged = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.purchase_manager = PurchaseManager()
        self.init_ui()

    def init_ui(self):
        # استخدام QGridLayout بدلاً من QFormLayout
        self.filter_layout = QGridLayout(self)
        self.filter_layout.setContentsMargins(10, 10, 10, 10)
        self.filter_layout.setSpacing(10)

        # إضافة حقول التاريخ في الصف الأول
        self.start_date_edit = QDateEdit(QDate.currentDate().addMonths(-1), calendarPopup=True)
        self.start_date_edit.dateChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("من تاريخ:"), 0, 0)
        self.filter_layout.addWidget(self.start_date_edit, 0, 1)

        self.end_date_edit = QDateEdit(QDate.currentDate(), calendarPopup=True)
        self.end_date_edit.dateChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("إلى تاريخ:"), 0, 2)
        self.filter_layout.addWidget(self.end_date_edit, 0, 3)

    def get_common_filter_data(self):
        return {
            'start_date': self.start_date_edit.date().toString("yyyy-MM-dd"),
            'end_date': self.end_date_edit.date().toString("yyyy-MM-dd"),
        }

class ReportFilterWidget(BaseFilterWidget):
    """واجهة تصفية مخصصة للتقارير تضيف حقولها إلى QGridLayout."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.add_report_filters()

    def add_report_filters(self):
        # استكمال إضافة الحقول في نفس الصف الأول
        self.vendor_combo = QComboBox()
        self.vendor_combo.currentIndexChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("المورد:"), 0, 4)
        self.filter_layout.addWidget(self.vendor_combo, 0, 5)

        self.warehouse_combo = QComboBox()
        self.warehouse_combo.currentIndexChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("المخزن:"), 0, 6)
        self.filter_layout.addWidget(self.warehouse_combo, 0, 7)
        
        # إضافة الحقول المتبقية في صف جديد (الصف الثاني)
        self.item_combo = QComboBox()
        self.item_combo.currentIndexChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("الصنف:"), 1, 0)
        self.filter_layout.addWidget(self.item_combo, 1, 1, 1, 3) # يمتد على 3 أعمدة

        self.status_combo = QComboBox()
        self.status_combo.currentIndexChanged.connect(self.filterChanged.emit)
        self.filter_layout.addWidget(QLabel("الحالة:"), 1, 4)
        self.filter_layout.addWidget(self.status_combo, 1, 5)

        # إضافة عنصر تمدد لدفع كل الفلاتر إلى اليسار
        self.filter_layout.setColumnStretch(8, 1)

        self.load_combos()

    def load_combos(self):
        self.vendor_combo.addItem("الكل", None)
        vendors = self.purchase_manager.get_active_vendors_for_selection()
        if vendors:
            for vendor in vendors:
                self.vendor_combo.addItem(vendor['full_name_company'], vendor['id'])

        self.warehouse_combo.addItem("الكل", None)
        warehouses = self.purchase_manager.get_active_warehouses_for_selection()
        if warehouses:
            for warehouse in warehouses:
                self.warehouse_combo.addItem(warehouse['name'], warehouse['id'])

        self.item_combo.addItem("الكل", None)
        items = self.purchase_manager.get_active_items_for_po()
        if items:
            for item in items:
                self.item_combo.addItem(f"{item['item_code']} - {item['name_ar']}", item['id'])

        self.status_combo.addItem("الكل", None)
        self.status_combo.addItem("مسودة", "Draft")
        self.status_combo.addItem("معتمد", "Approved")
        self.status_combo.addItem("ملغي", "Cancelled")

    def get_filter_data(self):
        data = self.get_common_filter_data()
        data.update({
            'vendor_id': self.vendor_combo.currentData(),
            'warehouse_id': self.warehouse_combo.currentData(),
            'item_id': self.item_combo.currentData(),
            'status': self.status_combo.currentData()
        })
        return data

# =============================================================================
#  التقارير كـ تبويبات منفصلة (لا تغييرات هنا)
# =============================================================================

class BaseReportTab(QWidget):
    """فئة أساسية للتبويبات الجدولية لتجنب تكرار كود الطباعة والتصدير."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.table_widget = None
        self.report_name = "report"
        self.report_title = "Report"

    def export_to_csv(self):
        if self.table_widget:
            export_table_to_csv(self.table_widget, self.report_name)

    def print_preview(self):
        if self.table_widget:
            print_widget_preview(self.table_widget, self.report_title)

class PurchaseOrderReportTab(BaseReportTab):
    """تبويب تقرير أوامر الشراء"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.purchase_manager = PurchaseManager()
        self.report_name = "Purchase_Orders"
        self.report_title = "تقرير أوامر الشراء"
        self.init_ui()
        self.filter_widget.filterChanged.connect(self.load_report_data)
        self.export_btn.clicked.connect(self.export_to_csv)
        self.print_btn.clicked.connect(self.print_preview)
        self.load_report_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        filter_group = QGroupBox("خيارات التصفية")
        self.filter_widget = ReportFilterWidget()
        # هنا يتم استخدام التخطيط الشبكي الجديد تلقائياً
        filter_group.setLayout(self.filter_widget.layout())
        layout.addWidget(filter_group)
        
        report_group = QGroupBox("النتائج")
        report_layout = QVBoxLayout()
        
        buttons_layout = QHBoxLayout()
        self.print_btn = QPushButton("طباعة")
        self.export_btn = QPushButton("تصدير CSV")
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.export_btn)
        buttons_layout.addWidget(self.print_btn)
        report_layout.addLayout(buttons_layout)
        
        self.table_widget = QTableWidget() 
        self.table_widget.setColumnCount(6)
        self.table_widget.setHorizontalHeaderLabels(["رقم الأمر", "تاريخ الأمر", "المورد", "المخزن", "المبلغ الإجمالي", "الحالة"])
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        report_layout.addWidget(self.table_widget)
        
        report_group.setLayout(report_layout)
        layout.addWidget(report_group)
    
    def load_report_data(self):
        filter_data = self.filter_widget.get_filter_data()
        purchase_orders = self.purchase_manager.get_all_purchase_orders_summary(filter_data)
        
        self.table_widget.setRowCount(0)
        if not purchase_orders: return
            
        self.table_widget.setRowCount(len(purchase_orders))
        for row, po in enumerate(purchase_orders):
            self.table_widget.setItem(row, 0, QTableWidgetItem(po['po_number']))
            self.table_widget.setItem(row, 1, QTableWidgetItem(str(po['order_date'])))
            self.table_widget.setItem(row, 2, QTableWidgetItem(po['payee_name']))
            self.table_widget.setItem(row, 3, QTableWidgetItem(po['warehouse_name']))
            self.table_widget.setItem(row, 4, QTableWidgetItem(f"{po['total_amount']:,.2f} {po['currency_code']}"))
            self.table_widget.setItem(row, 5, QTableWidgetItem(po['status']))



    def print_preview(self):
        filters = self.filter_widget.get_filter_data()
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.purchase_manager.generate_po_report_pdf(filters)
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path:
                # استخدام نفس منطق الحفظ والعرض الذي استخدمناه سابقًا
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ التقرير كـ PDF", os.path.basename(file_path), "PDF Files (*.pdf)")
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ التقرير بنجاح في:\n{save_path}")
                    msg_box.setWindowTitle("نجاح الطباعة")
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
            
class GoodsReceiptReportTab(BaseReportTab):
    """تبويب تقرير استلام البضاعة"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.purchase_manager = PurchaseManager()
        self.report_name = "Goods_Receipts"
        self.report_title = "تقرير استلام البضاعة"
        self.init_ui()
        self.filter_widget.filterChanged.connect(self.load_report_data)
        self.export_btn.clicked.connect(self.export_to_csv)
        self.print_btn.clicked.connect(self.print_preview)
        self.load_report_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        
        filter_group = QGroupBox("خيارات التصفية")
        self.filter_widget = ReportFilterWidget()
        # هنا يتم استخدام التخطيط الشبكي الجديد تلقائياً
        self.filter_widget.status_combo.clear()
        self.filter_widget.status_combo.addItems(["الكل", "مسودة", "مكتمل", "ملغي"])
        self.filter_widget.status_combo.model().item(0).setData(None)
        self.filter_widget.status_combo.model().item(1).setData("Draft")
        self.filter_widget.status_combo.model().item(2).setData("Completed")
        self.filter_widget.status_combo.model().item(3).setData("Cancelled")
        filter_group.setLayout(self.filter_widget.layout())
        layout.addWidget(filter_group)
        
        report_group = QGroupBox("النتائج")
        report_layout = QVBoxLayout()
        
        buttons_layout = QHBoxLayout()
        self.print_btn = QPushButton("طباعة")
        self.export_btn = QPushButton("تصدير CSV")
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.export_btn)
        buttons_layout.addWidget(self.print_btn)
        report_layout.addLayout(buttons_layout)
        
        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(7)
        self.table_widget.setHorizontalHeaderLabels(["رقم الاستلام", "تاريخ الاستلام", "المورد", "المخزن", "أمر الشراء", "المبلغ", "الحالة"])
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        report_layout.addWidget(self.table_widget)
        
        report_group.setLayout(report_layout)
        layout.addWidget(report_group)

    def load_report_data(self):
        filter_data = self.filter_widget.get_filter_data()
        goods_receipts = self.purchase_manager.get_goods_receipts_for_report(filter_data)
        
        self.table_widget.setRowCount(0)
        if not goods_receipts: return

        self.table_widget.setRowCount(len(goods_receipts))
        for row, grn in enumerate(goods_receipts):
            self.table_widget.setItem(row, 0, QTableWidgetItem(grn['grn_number']))
            self.table_widget.setItem(row, 1, QTableWidgetItem(str(grn['receipt_date'])))
            self.table_widget.setItem(row, 2, QTableWidgetItem(grn['payee_name']))
            self.table_widget.setItem(row, 3, QTableWidgetItem(grn['warehouse_name']))
            self.table_widget.setItem(row, 4, QTableWidgetItem(grn['po_number'] ))
            total_amount = grn.get('total_amount') or 0.0
            self.table_widget.setItem(row, 5, QTableWidgetItem(f"{total_amount:,.2f}"))
            self.table_widget.setItem(row, 6, QTableWidgetItem(grn['status']))

  

    def print_preview(self):
        filters = self.filter_widget.get_filter_data()
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.purchase_manager.generate_grn_report_pdf(filters)
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path:
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ التقرير كـ PDF", os.path.basename(file_path), "PDF Files (*.pdf)")
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ التقرير بنجاح في:\n{save_path}")
                    msg_box.setWindowTitle("نجاح الطباعة")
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
            
class VendorBillReportTab(BaseReportTab):
    """تبويب تقرير فواتير الموردين"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.purchase_manager = PurchaseManager()
        self.report_name = "Vendor_Bills"
        self.report_title = "تقرير فواتير الموردين"
        self.init_ui()
        self.filter_widget.filterChanged.connect(self.load_report_data)
        self.export_btn.clicked.connect(self.export_to_csv)
        self.print_btn.clicked.connect(self.print_preview)
        self.load_report_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        
        filter_group = QGroupBox("خيارات التصفية")
        self.filter_widget = ReportFilterWidget()
        # هنا يتم استخدام التخطيط الشبكي الجديد تلقائياً
        self.filter_widget.status_combo.clear()
        self.filter_widget.status_combo.addItems(["الكل", "مسودة", "معتمدة", "مدفوعة", "مدفوعة جزئياً", "ملغاة"])
        self.filter_widget.status_combo.model().item(0).setData(None)
        self.filter_widget.status_combo.model().item(1).setData("Draft")
        self.filter_widget.status_combo.model().item(2).setData("Approved")
        self.filter_widget.status_combo.model().item(3).setData("Paid")
        self.filter_widget.status_combo.model().item(4).setData("Partially Paid")
        self.filter_widget.status_combo.model().item(5).setData("Cancelled")
        filter_group.setLayout(self.filter_widget.layout())
        layout.addWidget(filter_group)
        
        report_group = QGroupBox("النتائج")
        report_layout = QVBoxLayout()
        
        buttons_layout = QHBoxLayout()
        self.print_btn = QPushButton("طباعة")
        self.export_btn = QPushButton("تصدير CSV")
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.export_btn)
        buttons_layout.addWidget(self.print_btn)
        report_layout.addLayout(buttons_layout)
        
        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(7)
        self.table_widget.setHorizontalHeaderLabels(["رقم الفاتورة", "فاتورة المورد", "تاريخ الفاتورة", "المورد", "المبلغ", "تاريخ الاستحقاق", "الحالة"])
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        report_layout.addWidget(self.table_widget)
        
        report_group.setLayout(report_layout)
        layout.addWidget(report_group)

    def load_report_data(self):
        filter_data = self.filter_widget.get_filter_data()
        vendor_bills = self.purchase_manager.get_all_vendor_bills_summary(filters=filter_data)
        
        self.table_widget.setRowCount(0)
        if not vendor_bills: return

        self.table_widget.setRowCount(len(vendor_bills))
        for row, bill in enumerate(vendor_bills):
            self.table_widget.setItem(row, 0, QTableWidgetItem(bill['bill_number']))
            self.table_widget.setItem(row, 1, QTableWidgetItem(bill['vendor_bill_number']))
            self.table_widget.setItem(row, 2, QTableWidgetItem(str(bill['bill_date'])))
            self.table_widget.setItem(row, 3, QTableWidgetItem(bill['payee_name']))
            self.table_widget.setItem(row, 4, QTableWidgetItem(f"{bill['total_amount']:,.2f} {bill['currency_code']}"))
            self.table_widget.setItem(row, 5, QTableWidgetItem(str(bill['due_date'])))
            self.table_widget.setItem(row, 6, QTableWidgetItem(bill['status']))



    def print_preview(self):
        filters = self.filter_widget.get_filter_data()
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.purchase_manager.generate_vendor_bill_report_pdf(filters)
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path:
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ التقرير كـ PDF", os.path.basename(file_path), "PDF Files (*.pdf)")
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ التقرير بنجاح في:\n{save_path}")
                    msg_box.setWindowTitle("نجاح الطباعة")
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
            
class PurchaseReturnReportTab(BaseReportTab):
    """تبويب تقرير مرتجعات المشتريات"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.purchase_manager = PurchaseManager()
        self.report_name = "Purchase_Returns"
        self.report_title = "تقرير مرتجعات المشتريات"
        self.init_ui()
        self.filter_widget.filterChanged.connect(self.load_report_data)
        self.export_btn.clicked.connect(self.export_to_csv)
        self.print_btn.clicked.connect(self.print_preview)
        self.load_report_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        
        filter_group = QGroupBox("خيارات التصفية")
        self.filter_widget = ReportFilterWidget()
        # هنا يتم استخدام التخطيط الشبكي الجديد تلقائياً
        self.filter_widget.status_combo.clear()
        self.filter_widget.status_combo.addItems(["الكل", "مسودة", "معتمدة", "ملغاة"])
        self.filter_widget.status_combo.model().item(0).setData("All")
        self.filter_widget.status_combo.model().item(1).setData("Draft")
        self.filter_widget.status_combo.model().item(2).setData("Approved")
        self.filter_widget.status_combo.model().item(3).setData("Cancelled")
        filter_group.setLayout(self.filter_widget.layout())
        layout.addWidget(filter_group)
        
        report_group = QGroupBox("النتائج")
        report_layout = QVBoxLayout()
        
        buttons_layout = QHBoxLayout()
        self.print_btn = QPushButton("طباعة")
        self.export_btn = QPushButton("تصدير CSV")
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.export_btn)
        buttons_layout.addWidget(self.print_btn)
        report_layout.addLayout(buttons_layout)
        
        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(6)
        self.table_widget.setHorizontalHeaderLabels(["رقم المرتجع", "تاريخ المرتجع", "المورد", "المخزن", "المبلغ", "الحالة"])
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        report_layout.addWidget(self.table_widget)
        
        report_group.setLayout(report_layout)
        layout.addWidget(report_group)

    def load_report_data(self):
        filter_data = self.filter_widget.get_filter_data()
        purchase_returns = self.purchase_manager.get_purchase_returns_for_report(filter_data)
        
        self.table_widget.setRowCount(0)
        if not purchase_returns: return
            
        self.table_widget.setRowCount(len(purchase_returns))
        for row, return_item in enumerate(purchase_returns):
            self.table_widget.setItem(row, 0, QTableWidgetItem(return_item['return_number']))
            self.table_widget.setItem(row, 1, QTableWidgetItem(str(return_item['return_date'])))
            self.table_widget.setItem(row, 2, QTableWidgetItem(return_item['payee_name']))
            self.table_widget.setItem(row, 3, QTableWidgetItem(return_item['warehouse_name']))
            self.table_widget.setItem(row, 4, QTableWidgetItem(f"{return_item['total_amount']:,.2f} {return_item['currency_code']}"))
            self.table_widget.setItem(row, 5, QTableWidgetItem(return_item['status']))


    def print_preview(self):
        filters = self.filter_widget.get_filter_data()
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            file_path, message = self.purchase_manager.generate_purchase_return_report_pdf(filters)
            self.setCursor(Qt.CursorShape.ArrowCursor)

            if file_path:
                save_path, _ = QFileDialog.getSaveFileName(self, "حفظ التقرير كـ PDF", os.path.basename(file_path), "PDF Files (*.pdf)")
                if save_path:
                    import shutil
                    shutil.copy(file_path, save_path)
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Icon.Information)
                    msg_box.setText(f"تم حفظ التقرير بنجاح في:\n{save_path}")
                    msg_box.setWindowTitle("نجاح الطباعة")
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
            

class PurchaseAnalyticsTab(QWidget):
    """تبويب تحليلات المشتريات"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.purchase_manager = PurchaseManager()
        self.init_ui()
        self.filter_widget.filterChanged.connect(self.load_analytics_data)
        self.print_btn.clicked.connect(self.print_preview)
        self.export_images_btn.clicked.connect(self.export_charts_as_images)
        self.load_analytics_data()

    def init_ui(self):
        main_layout = QVBoxLayout(self)

        filter_group = QGroupBox("خيارات التصفية")
        self.filter_widget = BaseFilterWidget() 
        # الفلاتر الأساسية هنا ستظهر أيضاً بالشكل الأفقي الجديد
        self.filter_layout = self.filter_widget.layout()
        self.filter_layout.setColumnStretch(4, 1) # تمدد لدفع الحقلين لليسار
        filter_group.setLayout(self.filter_layout)
        
        main_layout.addWidget(filter_group)
        
        self.charts_container = QWidget() 
        charts_layout = QVBoxLayout(self.charts_container)
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        charts_layout.addWidget(self.splitter)
        
        self.vendor_figure = Figure(figsize=(5, 3))
        self.vendor_canvas = FigureCanvas(self.vendor_figure)
        self.splitter.addWidget(self.create_chart_group("المشتريات حسب المورد", self.vendor_canvas))

        self.item_figure = Figure(figsize=(5, 3))
        self.item_canvas = FigureCanvas(self.item_figure)
        self.splitter.addWidget(self.create_chart_group("أعلى 10 أصناف مشتراة", self.item_canvas))

        self.month_figure = Figure(figsize=(5, 3))
        self.month_canvas = FigureCanvas(self.month_figure)
        self.splitter.addWidget(self.create_chart_group("المشتريات الشهرية", self.month_canvas))
        
        main_layout.addWidget(self.charts_container)
        
        buttons_layout = QHBoxLayout()
        self.print_btn = QPushButton("طباعة التقرير")
        self.export_images_btn = QPushButton("تصدير كصور")
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.export_images_btn)
        buttons_layout.addWidget(self.print_btn)
        main_layout.addLayout(buttons_layout)

    def create_chart_group(self, title, canvas):
        group = QGroupBox(title)
        layout = QVBoxLayout()
        layout.addWidget(canvas)
        group.setLayout(layout)
        return group
        
    def load_analytics_data(self):
        filter_data = self.filter_widget.get_common_filter_data()
        analytics_data = self.purchase_manager.get_purchase_analytics(filter_data)
        
        self.update_vendor_chart(analytics_data.get('by_vendor', []))
        self.update_item_chart(analytics_data.get('by_item', []))
        self.update_month_chart(analytics_data.get('by_month', []))

    def update_vendor_chart(self, data):
        self.vendor_figure.clear()
        if not data:
            self.vendor_canvas.draw()
            return
        ax = self.vendor_figure.add_subplot(111)
        vendors = [item['payee_name'] for item in reversed(data)]
        amounts = [item['total_amount'] for item in reversed(data)]
        ax.barh(vendors, amounts, color='skyblue')
        ax.set_xlabel('إجمالي المشتريات')
        self.vendor_figure.tight_layout()
        self.vendor_canvas.draw()

    def update_item_chart(self, data):
        self.item_figure.clear()
        if not data:
            self.item_canvas.draw()
            return
        ax = self.item_figure.add_subplot(111)
        items = [item['item_name'] for item in data]
        amounts = [item['total_amount'] for item in data]
        ax.pie(amounts, labels=items, autopct='%1.1f%%', startangle=140)
        ax.axis('equal')
        self.item_figure.tight_layout()
        self.item_canvas.draw()

    def update_month_chart(self, data):
        self.month_figure.clear()
        if not data:
            self.month_canvas.draw()
            return
        ax = self.month_figure.add_subplot(111)
        months = [item['month'] for item in data]
        amounts = [item['total_amount'] for item in data]
        ax.plot(months, amounts, marker='o', linestyle='-')
        ax.set_ylabel('إجمالي المشتريات')
        ax.grid(True)
        ax.tick_params(axis='x', rotation=45)
        self.month_figure.tight_layout()
        self.month_canvas.draw()
    
    def print_preview(self):
        print_widget_preview(self.charts_container, " معاينة طباعة تقرير التحليلات")
        
    def export_charts_as_images(self):
        dir_path = QFileDialog.getExistingDirectory(self, "اختر مجلد لحفظ الصور")
        if not dir_path:
            return
            
        try:
            self.vendor_figure.savefig(os.path.join(dir_path, "analytics_by_vendor.png"))
            self.item_figure.savefig(os.path.join(dir_path, "analytics_by_item.png"))
            self.month_figure.savefig(os.path.join(dir_path, "analytics_by_month.png"))
            QMessageBox.information(self, "نجاح", f"تم حفظ الرسوم البيانية بنجاح في:\n{dir_path}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء حفظ الصور: {e}")

# =============================================================================
#  الواجهة الرئيسية للتطبيق
# =============================================================================

class PurchaseReportWidget(QWidget):
    """الواجهة الرئيسية لتقارير المشتريات التي تحتوي على التبويبات."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تقارير المشتريات")
        self.init_ui()
    
    def init_ui(self):
        main_layout = QVBoxLayout(self)
        self.tab_widget = QTabWidget()
        
        self.tab_widget.addTab(PurchaseOrderReportTab(), "أوامر الشراء")
        self.tab_widget.addTab(GoodsReceiptReportTab(), "استلام البضاعة")
        self.tab_widget.addTab(VendorBillReportTab(), "فواتير الموردين")
        self.tab_widget.addTab(PurchaseReturnReportTab(), "مرتجعات المشتريات")
        self.tab_widget.addTab(PurchaseAnalyticsTab(), "تحليلات المشتريات")
        
        main_layout.addWidget(self.tab_widget)
        self.setLayout(main_layout)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    font = QFont("Arial", 10) 
    app.setFont(font)
    window = PurchaseReportWidget()
    window.resize(800, 700)
    window.show()
    sys.exit(app.exec())