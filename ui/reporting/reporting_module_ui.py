"""
وحدة واجهة المستخدم لنظام التقارير والتحليلات
## تعديل: تم تحديث هذه الوحدة للتكامل مع الطبقات الخلفية الديناميكية
"""

import os
import sys
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel, 
                            QPushButton, QComboBox, QDateEdit, QLineEdit, QCheckBox, 
                            QGroupBox, QFormLayout, QFileDialog, QMessageBox, QSplitter)
from PyQt6.QtCore import Qt, QDate, QUrl

# ## ملاحظة: QWebEngineView هو الأنسب لعرض محتوى الويب الحديث (HTML/CSS/JS) والـ PDF
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEngineSettings

# إضافة المسار الجذر للمشروع إلى مسار البحث
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

# استيراد المكونات اللازمة
from modules.reporting.report_generator import ReportGenerator
from modules.reporting.dashboard_generator import DashboardGenerator
from modules.reporting.export_alert_manager import AlertManagerUI

class ReportingModuleUI(QWidget):
    """
    الفئة الرئيسية لواجهة المستخدم لوحدة التقارير والتحليلات
    """
    
    def __init__(self, parent=None):
        """تهيئة واجهة المستخدم"""
        super().__init__(parent)
        
        # تهيئة المكونات
        self.report_generator = ReportGenerator()
        self.dashboard_generator = DashboardGenerator()
        self.alerts_widget  = AlertManagerUI()
        
        self.setup_ui()
    
    def setup_ui(self):
        """إعداد واجهة المستخدم"""
        self.setWindowTitle("وحدة التقارير والتحليلات")
        self.setMinimumSize(800, 600)
        main_layout = QVBoxLayout(self)
        
        self.tab_widget = QTabWidget()
        
        # ## تعديل: تبسيط عملية إنشاء التبويبات
        self.dashboards_tab = self.create_dashboards_tab()
        self.reports_tab = self.create_reports_tab()
        #self.alerts_tab = self.alert_manager.create_ui() # واجهة التنبيهات جاهزة كـ Widget

        self.tab_widget.addTab(self.dashboards_tab, "لوحات التحكم")
        self.tab_widget.addTab(self.reports_tab, "التقارير")
        self.tab_widget.addTab(self.alerts_widget , "التنبيهات والإعدادات")
        
        main_layout.addWidget(self.tab_widget)

    def create_dashboards_tab(self):
        """
        ## تعديل: إنشاء علامة تبويب لوحات التحكم بشكل صحيح
        تقوم هذه الدالة الآن بإنشاء وعرض الويدجت الديناميكي مباشرة.
        """
        # يتم إنشاء واجهة لوحة التحكم بالكامل من DashboardGenerator
        dashboard_widget = self.dashboard_generator.create_ui()
        return dashboard_widget

    def create_reports_tab(self):
        """
        ## تعديل: إنشاء علامة تبويب موحدة للتقارير المالية والتشغيلية
        """
        reports_tab = QWidget()
        layout = QVBoxLayout(reports_tab)
        splitter = QSplitter(Qt.Orientation.Vertical)

        # --- الجزء العلوي: معايير التقرير ---
        options_group = QGroupBox("خيارات التقرير")
        options_layout = QFormLayout()
        
        self.report_type_combo = QComboBox()
        # إضافة التقارير المالية والتشغيلية في قائمة واحدة
        reports = {
            "--- التقارير المالية ---": None,
            "قائمة الدخل": "income_statement",
            "قائمة المركز المالي": "balance_sheet",
            "--- التقارير التشغيلية ---": None,
            "تقرير المبيعات": "sales_report",
            "تقرير المشتريات": "purchase_report",
            "تقرير المخزون": "inventory_report",
            "تقرير الذمم المدينة": "accounts_receivable",
            "تقرير الذمم الدائنة": "accounts_payable",
        }
        for name, key in reports.items():
            self.report_type_combo.addItem(name, key)
            if key is None: # جعل الفواصل غير قابلة للاختيار
                self.report_type_combo.model().item(self.report_type_combo.count() - 1).setEnabled(False)

        self.start_date_edit = QDateEdit(calendarPopup=True)
        self.start_date_edit.setDate(QDate(QDate.currentDate().year(), 1, 1))
        self.end_date_edit = QDateEdit(calendarPopup=True)
        self.end_date_edit.setDate(QDate.currentDate())
        
        self.report_format_combo = QComboBox()
        self.report_format_combo.addItems(["HTML", "PDF", "Excel"])

        generate_button = QPushButton("توليد وعرض التقرير")
        generate_button.clicked.connect(self.generate_report)
        
        options_layout.addRow("نوع التقرير:", self.report_type_combo)
        options_layout.addRow("من تاريخ:", self.start_date_edit)
        options_layout.addRow("إلى تاريخ:", self.end_date_edit)
        options_layout.addRow("تنسيق الملف:", self.report_format_combo)
        options_layout.addRow(generate_button)
        options_group.setLayout(options_layout)

        # --- الجزء السفلي: عارض التقارير ---
        viewer_group = QGroupBox("عرض التقرير")
        viewer_layout = QVBoxLayout()
        self.report_viewer = QWebEngineView()
        self.report_viewer.settings().setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, True)
        self.report_viewer.settings().setAttribute(QWebEngineSettings.WebAttribute.PdfViewerEnabled, True)
        viewer_layout.addWidget(self.report_viewer)
        viewer_group.setLayout(viewer_layout)

        splitter.addWidget(options_group)
        splitter.addWidget(viewer_group)
        splitter.setSizes([150, 550]) # تحديد الحجم الأولي للجزأين
        layout.addWidget(splitter)
        reports_tab.setLayout(layout)
        return reports_tab

    def generate_report(self):
        """
        ## تعديل: دالة موحدة لتوليد جميع أنواع التقارير وعرضها
        """
        report_key = self.report_type_combo.currentData()
        if not report_key:
            QMessageBox.warning(self, "خطأ", "الرجاء اختيار نوع تقرير صحيح.")
            return

        start_date = self.start_date_edit.date().toString("yyyy-MM-dd")
        end_date = self.end_date_edit.date().toString("yyyy-MM-dd")
        report_format = self.report_format_combo.currentText().lower()
        
        # بناء قاموس المعلمات للتقرير
        params = {}
        if report_key in ["income_statement", "sales_report", "purchase_report"]:
            params = {'start_date': start_date, 'end_date': end_date}
        elif report_key in ["balance_sheet", "inventory_report", "accounts_receivable", "accounts_payable"]:
            params = {'as_of_date': end_date}
        
        try:
            # استدعاء مولد التقارير الرئيسي
            report_path = self.report_generator.generate_report(
                report_type=report_key,
                report_format=report_format,
                **params
            )
            
            if report_format in ["html", "pdf"]:
                self.report_viewer.setUrl(QUrl.fromLocalFile(os.path.abspath(report_path)))
                QMessageBox.information(self, "نجاح", f"تم توليد التقرير بنجاح.\nالمسار: {report_path}")
            else: # Excel
                self.report_viewer.setHtml("<h1>تم تصدير ملف Excel بنجاح</h1>")
                QMessageBox.information(self, "نجاح", f"تم تصدير ملف Excel بنجاح إلى:\n{report_path}")

        except Exception as e:
            QMessageBox.critical(self, "خطأ في توليد التقرير", str(e))
            self.report_viewer.setHtml(f"<h1>فشل توليد التقرير</h1><p>{e}</p>")