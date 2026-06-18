"""
ملف التكامل لوحدة التقارير والتحليلات مع النظام الرئيسي
"""

from PyQt6.QtWidgets import QMenu, QMessageBox
from PyQt6.QtGui import QAction

# استيراد الواجهة الموحدة التي تحتوي الآن على كل شيء
from ui.reporting.reporting_module_ui import ReportingModuleUI

class ReportingModuleIntegration:
    """
    فئة لتكامل وحدة التقارير والتحليلات مع النظام الرئيسي.
    """
    
    def __init__(self, main_window):
        self.main_window = main_window
        if not hasattr(self.main_window, 'central_tabs'):
            raise AttributeError("النافذة الرئيسية يجب أن تحتوي على 'central_tabs' من نوع QTabWidget.")
            
        self.setup_menu()
    
    def setup_menu(self):
        """
        إعداد قائمة واحدة لفتح وحدة التقارير بأكملها.
        """
        menu_bar = self.main_window.menuBar()
        reports_menu = menu_bar.addMenu("التقارير والتحليلات")
        
        open_module_action = QAction("فتح وحدة التقارير والتحليلات", self.main_window)
        open_module_action.triggered.connect(self.open_main_reporting_tab)
        reports_menu.addAction(open_module_action)
    
    def open_main_reporting_tab(self):
        """
        دالة لفتح الوحدة الرئيسية للتقارير كتبويب واحد.
        """
        tab_title = "وحدة التقارير والتحليلات"
        
        for i in range(self.main_window.central_tabs.count()):
            if self.main_window.central_tabs.tabText(i) == tab_title:
                self.main_window.central_tabs.setCurrentIndex(i)
                return

        try:
            # الآن هذه الواجهة تحتوي على كل التبويبات (تقارير، لوحات تحكم، تنبيهات)
            reporting_widget = ReportingModuleUI(self.main_window)
            
            tab_index = self.main_window.central_tabs.addTab(reporting_widget, tab_title)
            self.main_window.central_tabs.setCurrentIndex(tab_index)
        except Exception as e:
            QMessageBox.critical(self.main_window, "خطأ في التشغيل", f"فشل في فتح وحدة التقارير:\n{e}")