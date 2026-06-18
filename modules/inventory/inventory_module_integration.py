# المسار الصحيح: ui/inventory_module_integration.py (أو حسب هيكلية مشروعك)

from PyQt6.QtWidgets import QMenu, QMessageBox
from PyQt6.QtGui import QAction, QIcon

# --- تعديل: استيراد جميع فئات الواجهات مباشرة من مساراتها الصحيحة ---
# تم استخدام المسار modules/inventory/ بناءً على ملاحظاتك
from ui.inventory.item_definition_widget import ItemDefinitionWidget
from ui.inventory.item_category_widget import ItemCategoryWidget
from ui.inventory.opening_balance_widget import OpeningBalanceWidget
from modules.inventory.barcode_manager import BarcodeManagerWidget
from modules.inventory.image_manager import ItemImageManagerWidget
from modules.inventory.inventory_adjustment_manager import InventoryAdjustmentManagerWidget
from modules.inventory.inventory_transfer_manager import InventoryTransferManagerWidget
from modules.inventory.inventory_count_manager import InventoryCountManagerWidget
from modules.inventory.inventory_report_manager import InventoryReportWidget

class InventoryModuleIntegration:
    """
    فئة تكامل وحدة الأصناف والمخزون مع النظام الرئيسي.
    """
    
    def __init__(self, main_window, central_tabs):
        """
        تهيئة تكامل وحدة الأصناف والمخزون.
        """
        self.main_window = main_window
        self.central_tabs = central_tabs 
        self.open_tabs = {}
        
        # --- إضافة: تفعيل إمكانية إغلاق التبويبات ---
        if not self.central_tabs.tabsClosable():
            self.central_tabs.setTabsClosable(True)
            self.central_tabs.tabCloseRequested.connect(self.close_tab)
        
        self.create_inventory_menu()
    
    def _open_tab(self, widget_class, tab_name):
        """ # إضافة: دالة مركزية لفتح التبويبات أو تنشيطها لتقليل التكرار. """
        if tab_name in self.open_tabs:
            self.central_tabs.setCurrentWidget(self.open_tabs[tab_name])
            return
        
        try:
            # إنشاء نسخة جديدة من الواجهة
            widget = widget_class()
            
            # إضافة التبويب الجديد
            tab_index = self.central_tabs.addTab(widget, tab_name)
            self.central_tabs.setCurrentIndex(tab_index)
            
            # تخزين مرجع للتبويب المفتوح
            self.open_tabs[tab_name] = widget
            
        except Exception as e:
            QMessageBox.critical(self.main_window, "خطأ في فتح الواجهة", f"حدث خطأ أثناء فتح '{tab_name}':\n{e}")

    def close_tab(self, index):
        """ # إضافة: دالة لإغلاق التبويب وإزالته من القاموس. """
        widget = self.central_tabs.widget(index)
        if widget is not None:
            # البحث عن اسم التبويب في القاموس لإزالته
            tab_name_to_remove = None
            for name, open_widget in self.open_tabs.items():
                if open_widget == widget:
                    tab_name_to_remove = name
                    break
            
            if tab_name_to_remove:
                del self.open_tabs[tab_name_to_remove]
            
            # حذف الويدجت وإزالة التبويب
            widget.deleteLater()
            self.central_tabs.removeTab(index)

    def create_inventory_menu(self):
        """ # تعديل: إنشاء قائمة الأصناف والمخزون بالكامل وبشكل منظم. """
        self.inventory_menu = QMenu("الأصناف والمخزون", self.main_window)
        
        # تعريف جميع عناصر القائمة والواجهات المرتبطة بها في قاموس لسهولة الإدارة
        menu_actions = {
            "تعريف الأصناف": ItemDefinitionWidget,
            "فئات الأصناف": ItemCategoryWidget,
            "separator1": None,
            "الأرصدة الافتتاحية": OpeningBalanceWidget,
            "separator2": None,
            "تسويات المخزون": InventoryAdjustmentManagerWidget,
            "تحويلات المخزون": InventoryTransferManagerWidget,
            "عمليات الجرد": InventoryCountManagerWidget,
            "separator3": None,
            "إدارة الباركود": BarcodeManagerWidget,
            "إدارة صور الأصناف": ItemImageManagerWidget,
            "separator4": None,
            "تقارير المخزون": InventoryReportWidget
        }

        for text, widget_class in menu_actions.items():
            if "separator" in text:
                self.inventory_menu.addSeparator()
            else:
                action = QAction(text, self.main_window)
                # استخدام lambda لربط كل إجراء بالواجهة الصحيحة وتمرير اسمها
                action.triggered.connect(
                    lambda checked=False, wc=widget_class, t=text: self._open_tab(wc, t)
                )
                self.inventory_menu.addAction(action)
                
        self.main_window.menuBar().addMenu(self.inventory_menu)