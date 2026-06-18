# dashboard_widget.py (Updated with main_window_method_name)

"""
هذا الملف يحتوي على واجهة لوحة التحكم الافتراضية التي تظهر بعد تسجيل الدخول
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QGridLayout, QScrollArea, QSizePolicy
)
from PyQt6.QtGui import QIcon, QFont
from PyQt6.QtCore import Qt, QSize, pyqtSignal,QSettings
import sys
import os

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

try:
    from modules.sales.sales_manager import SalesManager
    from modules.purchases.purchase_manager import PurchaseManager
    from modules.customers_suppliers.customers_suppliers_manager import CustomerSupplierManager
    from modules.inventory.item_manager import ItemManager
    from core.session_manager import SessionManager
except ImportError as e:
    print(f"Critical Import Error in dashboard_widget.py: {e}")
    SalesManager, PurchaseManager, CustomerSupplierManager, ItemManager, SessionManager = None, None, None, None, None


# ==============================================================================
#           *** قائمة الإجراءات السريعة الكاملة والمحدثة ***
#         (تم إضافة المفتاح main_window_method_name لكل إجراء)
# ==============================================================================
ALL_POSSIBLE_QUICK_ACTIONS = [
    # --- لوحة التحكم والأساسيات ---
    {"id": "dashboard", "text": "لوحة التحكم", "icon": resource_path("assets/icons/dashboard.png"), "action_method_name": "_open_main_dashboard", "main_window_method_name": "open_dashboard_tab"},
    {"id": "pos_receipt", "text": "نقطة بيع (POS)", "icon": resource_path("assets/icons/pos.jpg"), "action_method_name": "_open_pos_receipt", "main_window_method_name": "open_pos_receipt_tab"},

    # --- البيانات الرئيسية ---
    {"id": "item_definition", "text": "تعريف الأصناف", "icon": resource_path("assets/icons/item_definition.png"), "action_method_name": "_open_item_definition", "main_window_method_name": "open_item_definition_tab"},
    {"id": "customers", "text": "إدارة العملاء", "icon": resource_path("assets/icons/customer.jpg"), "action_method_name": "_open_customers", "main_window_method_name": "open_customers_tab"},
    {"id": "vendors", "text": "إدارة الموردين", "icon": resource_path("assets/icons/vendor.png"), "action_method_name": "_open_vendors", "main_window_method_name": "open_vendors_tab"},
    {"id": "chart_of_accounts", "text": "دليل الحسابات", "icon": resource_path("assets/icons/chart_of_accounts.png"), "action_method_name": "_open_chart_of_accounts", "main_window_method_name": "open_chart_of_accounts_tab"},

    # --- دورة المبيعات ---
    {"id": "sales_quotation", "text": "عرض سعر مبيعات", "icon": resource_path("assets/icons/quotation.png"), "action_method_name": "_open_sales_quotation", "main_window_method_name": "open_sales_quotation_tab"},
    {"id": "sales_order", "text": "أمر بيع", "icon": resource_path("assets/icons/ordersales.jpg"), "action_method_name": "_open_sales_order", "main_window_method_name": "open_sales_order_tab"},
    {"id": "delivery_note", "text": "مذكرة تسليم", "icon": resource_path("assets/icons/dlivary.png"), "action_method_name": "_open_delivery_note", "main_window_method_name": "open_delivery_note_tab"},
    {"id": "sales_invoice", "text": "فاتورة مبيعات", "icon": resource_path("assets/icons/invoice.png"), "action_method_name": "_open_sales_invoice", "main_window_method_name": "open_sales_invoice_tab"},
    {"id": "sales_return", "text": "مرتجع مبيعات", "icon": resource_path("assets/icons/sales_return.png"), "action_method_name": "_open_sales_return", "main_window_method_name": "open_sales_return_tab"},

    # --- دورة المشتريات ---
    {"id": "purchase_order", "text": "أمر شراء", "icon": resource_path("assets/icons/purcges.png"), "action_method_name": "_open_purchase_order", "main_window_method_name": "show_purchase_order_tab"},
    {"id": "goods_receipt", "text": "استلام بضاعة", "icon": resource_path("assets/icons/goods_receipt.png"), "action_method_name": "_open_goods_receipt", "main_window_method_name": "show_goods_receipt_tab"},
    {"id": "vendor_bill", "text": "فاتورة مورد", "icon": resource_path("assets/icons/invoice.png"), "action_method_name": "_open_vendor_bill", "main_window_method_name": "show_vendor_bill_tab"},
    {"id": "purchase_return", "text": "مرتجع مشتريات", "icon": resource_path("assets/icons/purchase_return.png"), "action_method_name": "_open_purchase_return", "main_window_method_name": "show_purchase_return_tab"},

    # --- السندات والمحاسبة ---
    {"id": "receipt_voucher", "text": "سند قبض", "icon": resource_path("assets/icons/recoict.png"), "action_method_name": "_open_receipt_voucher", "main_window_method_name": "open_receipt_voucher_tab"},
    {"id": "payment_voucher", "text": "سند صرف", "icon": resource_path("assets/icons/payment.png"), "action_method_name": "_open_payment_voucher", "main_window_method_name": "open_payment_voucher_tab"},
    {"id": "journal_voucher", "text": "قيد يومية", "icon": resource_path("assets/icons/payment.png"), "action_method_name": "_open_journal_voucher", "main_window_method_name": "open_journal_voucher_tab"},
    {"id": "general_ledger", "text": "المحاسبة العامة", "icon": resource_path("assets/icons/genral.png"), "action_method_name": "_open_general_ledger", "main_window_method_name": "open_general_ledger_tab"},

    # --- المخزون ---
    {"id": "opening_balance", "text": "رصيد أول المدة للمخزون", "icon": resource_path("assets/icons/opening_balance.png"), "action_method_name": "_open_opening_balance", "main_window_method_name": "open_opening_balance_tab"},
    {"id": "inventory_count", "text": "جرد المخزون", "icon": resource_path("assets/icons/inventory_count.png"), "action_method_name": "_open_inventory_count", "main_window_method_name": "open_inventory_count"},
    {"id": "inventory_adjustment", "text": "تسويات المخزون", "icon": resource_path("assets/icons/inventory_adjustment.png"), "action_method_name": "_open_inventory_adjustment", "main_window_method_name": "open_inventory_adjustment"},
    {"id": "inventory_transfer", "text": "تحويلات المخزون", "icon": resource_path("assets/icons/inventory_transfer.png"), "action_method_name": "_open_inventory_transfer", "main_window_method_name": "open_inventory_transfer"},
    {"id": "barcode_manager", "text": "إدارة الباركود", "icon": resource_path("assets/icons/barcode.png"), "action_method_name": "_open_barcode_manager", "main_window_method_name": "open_barcode_manager"},
    {"id": "image_manager", "text": "إدارة صور الأصناف", "icon": resource_path("assets/icons/image1.png"), "action_method_name": "_open_image_manager", "main_window_method_name": "open_image_manager"},

    # --- النقد والبنوك ---
    {"id": "bank_accounts", "text": "إدارة الحسابات البنكية", "icon": resource_path("assets/icons/bank.png"), "action_method_name": "_open_bank_accounts", "main_window_method_name": "open_bank_accounts_tab"},
    {"id": "transfers_management", "text": "إدارة الحوالات", "icon": resource_path("assets/icons/transfers.png"), "action_method_name": "_open_transfers_management", "main_window_method_name": "open_transfers_management_tab"},
    {"id": "bank_reconciliation", "text": "تسوية بنكية", "icon": resource_path("assets/icons/reconciliation.png"), "action_method_name": "_open_bank_reconciliation", "main_window_method_name": "open_bank_reconciliation_tab"},
    {"id": "cashier_shift", "text": "جرد الصناديق النقدية", "icon": resource_path("assets/icons/casher.png"), "action_method_name": "_open_cashier_shift_closing", "main_window_method_name": "open_cashier_shift_closing_tab"},

    # --- التقارير والتحليلات ---
    {"id": "reporting_module", "text": "وحدة التقارير المتكاملة", "icon": resource_path("assets/icons/main_report.png"), "action_method_name": "_open_reporting_module", "main_window_method_name": "open_reporting_module"},
    {"id": "sales_report", "text": "تقارير المبيعات", "icon": resource_path("assets/icons/sales_report.png"), "action_method_name": "_open_sales_report", "main_window_method_name": "show_sales_report_tab"},
    {"id": "purchase_report", "text": "تقارير المشتريات", "icon": resource_path("assets/icons/reporting.png"), "action_method_name": "_open_purchase_report", "main_window_method_name": "show_purchase_report_tab"},
    {"id": "inventory_report", "text": "تقارير المخزون", "icon": resource_path("assets/icons/inventory_report.png"), "action_method_name": "_open_inventory_report", "main_window_method_name": "open_inventory_report"},
    {"id": "account_balances", "text": "أرصدة الحسابات", "icon": resource_path("assets/icons/blance.png"), "action_method_name": "_open_account_balances", "main_window_method_name": "open_account_balances_tab"},
    {"id": "audit_log", "text": "سجل الأنشطة", "icon": resource_path("assets/icons/adult.png"), "action_method_name": "_open_audit_log", "main_window_method_name": "open_audit_log_tab"},

    # --- الإعدادات ---
    {"id": "currencies", "text": "إدارة العملات", "icon": resource_path("assets/icons/currency.png"), "action_method_name": "_open_currencies", "main_window_method_name": "open_currency_tab"},
    {"id": "units_of_measure", "text": "وحدات القياس", "icon": resource_path("assets/icons/uom.png"), "action_method_name": "_open_units_of_measure", "main_window_method_name": "open_unit_of_measure_tab"},
    {"id": "payment_terms", "text": "شروط الدفع", "icon": resource_path("assets/icons/payment_term.png"), "action_method_name": "_open_payment_terms", "main_window_method_name": "open_payment_term_tab"},
    {"id": "warehouses", "text": "إدارة المخازن", "icon": resource_path("assets/icons/warehouse.png"), "action_method_name": "_open_warehouses", "main_window_method_name": "open_warehouse_tab"},
    {"id": "item_categories", "text": "فئات الأصناف", "icon": resource_path("assets/icons/item_category.png"), "action_method_name": "_open_item_categories", "main_window_method_name": "open_item_category_tab"},
    {"id": "customer_categories", "text": "فئات العملاء", "icon": resource_path("assets/icons/customer_category.png"), "action_method_name": "_open_customer_categories", "main_window_method_name": "open_customer_category_tab"},
    {"id": "vendor_categories", "text": "فئات الموردين", "icon": resource_path("assets/icons/vendor_category.png"), "action_method_name": "_open_vendor_categories", "main_window_method_name": "open_vendor_category_tab"},
    {"id": "print_settings", "text": "إعدادات الطباعة", "icon": resource_path("assets/icons/print_settings.png"), "action_method_name": "_open_print_settings", "main_window_method_name": "open_print_settings_tab"},

    # --- إدارة النظام والأمان ---
    {"id": "user_management", "text": "إدارة المستخدمين", "icon": resource_path("assets/icons/users.png"), "action_method_name": "_open_user_management", "main_window_method_name": "open_user_management_tab"},
    {"id": "roles_management", "text": "إدارة الأدوار والصلاحيات", "icon": resource_path("assets/icons/roles.png"), "action_method_name": "_open_roles_management", "main_window_method_name": "open_roles_management_tab"},
    {"id": "password_policy", "text": "سياسات كلمات المرور", "icon": resource_path("assets/icons/policy.png"), "action_method_name": "_open_password_policy", "main_window_method_name": "open_password_policy_tab"},
    {"id": "two_factor_auth", "text": "المصادقة الثنائية", "icon": resource_path("assets/icons/two.png"), "action_method_name": "_open_two_factor_auth", "main_window_method_name": "open_two_factor_auth_tab"},
    {"id": "ip_restriction", "text": "تقييد الوصول (IP)", "icon": resource_path("assets/icons/ip.png"), "action_method_name": "_open_ip_restriction", "main_window_method_name": "open_ip_restriction_tab"},
    {"id": "time_restriction", "text": "تقييد الوصول (الوقت)", "icon": resource_path("assets/icons/ip.png"), "action_method_name": "_open_time_restriction", "main_window_method_name": "open_time_restriction_tab"},
]


# قائمة IDs الإجراءات الافتراضية التي ستظهر في لوحة التحكم والشريط الجانبي
DEFAULT_QUICK_ACTION_IDS = [
    "dashboard",
    "sales_invoice",
    "pos_receipt",
    "purchase_order",
    "vendor_bill",
    "receipt_voucher",
    "payment_voucher",
    "item_definition",
    "customers",
    "vendors",
]

# اسم الشركة والتطبيق لـ QSettings (استخدم أسماء ثابتة في مشروعك)
APP_SETTINGS_ORGANIZATION = "MyCompany" #  استبدل باسم شركتك
APP_SETTINGS_APPLICATION = "AccountingSystem" # استبدل باسم تطبيقك


class StatisticWidget(QFrame):
    """
    واجهة لعرض إحصائية معينة
    """
    def __init__(self, title, value_text, icon_path, color="#4e73df", parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setFrameShadow(QFrame.Shadow.Raised) 
        self.setObjectName("StatisticWidget")
        self.setStyleSheet(f"""
            #StatisticWidget {{
                background-color: white;
                border-radius: 8px;
                border-left: 5px solid {color}; 
                padding: 10px; 
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5) 
        layout.setSpacing(10) 

        self.icon_label = QLabel()
        icon = QIcon(icon_path)
        if icon.isNull():
            print(f"Warning: Icon not found or failed to load at {icon_path}")
            self.icon_label.setText("⚠️") 
            self.icon_label.setFixedSize(QSize(40, 40)) 
        else:
            self.icon_label.setPixmap(icon.pixmap(QSize(40, 40)))
        
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.icon_label)

        info_layout = QVBoxLayout()
        info_layout.setSpacing(2) 

        self.title_label = QLabel(title)
        self.title_label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.title_label.setStyleSheet("color: #5a5c69; border: none;") 
        info_layout.addWidget(self.title_label)

        self.value_label = QLabel(str(value_text))
        self.value_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self.value_label.setStyleSheet("color: #333; border: none;")
        info_layout.addWidget(self.value_label)

        layout.addLayout(info_layout)
        layout.addStretch()

        self.setMinimumHeight(90)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)


    def set_value(self, new_value_text):
        self.value_label.setText(str(new_value_text))

class DashboardWidget(QWidget):
    open_sales_invoice = pyqtSignal()
    open_purchase_order = pyqtSignal()
    open_receipt_voucher = pyqtSignal()
    open_payment_voucher = pyqtSignal()
    open_journal_voucher = pyqtSignal()
    open_pos = pyqtSignal()

    def __init__(self, auth_manager, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager 
        self.parent_window = parent 

        try:
            self.sales_mgr = SalesManager() if SalesManager else None
            self.purchase_mgr = PurchaseManager() if PurchaseManager else None
            self.customer_mgr = CustomerSupplierManager() if CustomerSupplierManager else None
            self.item_mgr = ItemManager() if ItemManager else None
        except Exception as e:
            print(f"Error initializing managers: {e}")
            self.sales_mgr, self.purchase_mgr, self.customer_mgr, self.item_mgr = None, None, None, None

        self._quick_actions_buttons_list = [] 
        self.quick_actions_grid = None 
        
        self.setup_ui()
        self.load_dashboard_data() 
        self.apply_permissions() 

    def _get_settings_key_for_quick_actions(self) -> str:
        user_id = "default_user"
        if SessionManager and hasattr(SessionManager, 'get_current_user_id'):
            current_user_id = SessionManager.get_current_user_id()
            if current_user_id is not None:
                user_id = str(current_user_id)
        
        return f"user_preferences/{user_id}/dashboard_quick_actions"

    def _load_quick_action_preferences(self) -> list:
        settings = QSettings(APP_SETTINGS_ORGANIZATION, APP_SETTINGS_APPLICATION)
        key = self._get_settings_key_for_quick_actions()
        preferred_ids = settings.value(key, DEFAULT_QUICK_ACTION_IDS)
        return preferred_ids if isinstance(preferred_ids, list) else [preferred_ids]


    def _build_quick_actions_grid(self):
        if self.quick_actions_grid is None:
            print("Error: quick_actions_grid is not initialized in DashboardWidget.")
            return

        for button in self._quick_actions_buttons_list:
            self.quick_actions_grid.removeWidget(button)
            button.deleteLater()
        self._quick_actions_buttons_list.clear()

        preferred_action_ids = self._load_quick_action_preferences()
        
        row, col = 0, 0
        max_cols = 4 # Increased columns for better layout

        for action_id in preferred_action_ids:
            action_def = next((a for a in ALL_POSSIBLE_QUICK_ACTIONS if a["id"] == action_id), None)
            if action_def:
                action_slot = getattr(self, action_def["action_method_name"], None)
                if action_slot and callable(action_slot):
                    button = self._create_quick_action_button(
                        action_def["text"],
                        action_def["icon"],
                        action_slot 
                    )
                    self.quick_actions_grid.addWidget(button, row, col)
                    self._quick_actions_buttons_list.append(button)
                    
                    col += 1
                    if col >= max_cols:
                        col = 0
                        row += 1
                else:
                    print(f"Warning: Method '{action_def['action_method_name']}' not found or not callable in DashboardWidget for action ID '{action_id}'.")
            else:
                print(f"Warning: Quick action definition not found for ID '{action_id}'.")


    def refresh_quick_actions(self):
        self._build_quick_actions_grid()


    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(20)

        stats_frame = QFrame()
        stats_frame.setObjectName("statsFrame")
        stats_layout = QGridLayout(stats_frame)
        stats_layout.setSpacing(15)

        loading_text = "جاري التحميل..."
        self.sales_today_widget = StatisticWidget("إجمالي المبيعات اليوم", loading_text, resource_path("assets/icons/sales_today.png"), "#4e73df")
        self.purchases_today_widget = StatisticWidget("إجمالي المشتريات اليوم", loading_text, resource_path("assets/icons/purchases_today.png"), "#1cc88a")
        self.active_customers_widget = StatisticWidget("عدد العملاء النشطين", loading_text, resource_path("assets/icons/active_customers.png"), "#36b9cc")
        self.low_stock_widget = StatisticWidget("أصناف تحتاج إعادة طلب", loading_text, resource_path("assets/icons/low_stock.jpg"), "#f6c23e")

        stats_layout.addWidget(self.sales_today_widget, 0, 0)
        stats_layout.addWidget(self.purchases_today_widget, 0, 1)
        stats_layout.addWidget(self.active_customers_widget, 1, 0)
        stats_layout.addWidget(self.low_stock_widget, 1, 1)

        quick_actions_section_frame = QFrame()
        quick_actions_section_layout = QVBoxLayout(quick_actions_section_frame)
        quick_actions_section_layout.setContentsMargins(0,0,0,0)
        quick_actions_section_layout.setSpacing(10)

        quick_actions_title = QLabel("الإجراءات السريعة")
        quick_actions_title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        quick_actions_title.setStyleSheet("color: #4e73df; margin-bottom: 5px;")
        quick_actions_section_layout.addWidget(quick_actions_title, alignment=Qt.AlignmentFlag.AlignRight if self.is_rtl() else Qt.AlignmentFlag.AlignLeft)

        quick_actions_buttons_frame = QFrame()
        quick_actions_buttons_frame.setObjectName("quickActionsButtonsFrame")
        quick_actions_buttons_frame.setStyleSheet("""
            #quickActionsButtonsFrame {
                background-color: white;
                border-radius: 8px;
                padding: 15px;
            }
        """)

        self.quick_actions_grid = QGridLayout(quick_actions_buttons_frame)
        self.quick_actions_grid.setSpacing(10)
        
        self._build_quick_actions_grid() 
        
        quick_actions_section_layout.addWidget(quick_actions_buttons_frame)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setStyleSheet("QScrollArea { background-color: transparent; }")

        scroll_content_widget = QWidget()
        scroll_main_layout = QVBoxLayout(scroll_content_widget)
        scroll_main_layout.setContentsMargins(0, 0, 0, 0)
        scroll_main_layout.setSpacing(20)

        scroll_main_layout.addWidget(stats_frame)
        scroll_main_layout.addWidget(quick_actions_section_frame)
        scroll_main_layout.addStretch(1)

        scroll_area.setWidget(scroll_content_widget)
        main_layout.addWidget(scroll_area)

        self.setLayout(main_layout)
        self.setStyleSheet("background-color: #f0f2f5;")

    def _create_quick_action_button(self, text, icon_path, on_click_slot):
        button = QPushButton(text)
        icon = QIcon(icon_path)
        if icon.isNull():
            print(f"Warning: Quick action icon not found at {icon_path}")
        button.setIcon(icon)
        button.setIconSize(QSize(28, 28))
        button.setToolTip(text)
        button.setMinimumHeight(70)
        button.setFont(QFont("Arial", 9))
        button.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                border: 1px solid #dfe2e5;
                border-radius: 6px;
                padding: 8px; 
                text-align: center;
                color: #333;
            }
            QPushButton:hover {
                background-color: #f8f9fa;
                border-color: #ced4da;
            }
            QPushButton:pressed {
                background-color: #e9ecef;
            }
        """)
        button.clicked.connect(on_click_slot)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return button

    def load_dashboard_data(self):
        currency_symbol = self.get_currency_symbol()

        if self.sales_mgr:
            try:
                total_sales = self.sales_mgr.get_total_sales_today()
                self.sales_today_widget.set_value(f"{total_sales:,.2f} {currency_symbol}")
            except Exception as e:
                self.sales_today_widget.set_value("خطأ")
        else:
            self.sales_today_widget.set_value("N/A")

        if self.purchase_mgr:
            try:
                total_purchases = self.purchase_mgr.get_total_purchases_today()
                self.purchases_today_widget.set_value(f"{total_purchases:,.2f} {currency_symbol}")
            except Exception as e:
                self.purchases_today_widget.set_value("خطأ")
        else:
            self.purchases_today_widget.set_value("N/A")

        if self.customer_mgr:
            try:
                active_customers = self.customer_mgr.get_active_customers_count()
                self.active_customers_widget.set_value(str(active_customers))
            except Exception as e:
                self.active_customers_widget.set_value("خطأ")
        else:
            self.active_customers_widget.set_value("N/A")

        if self.item_mgr:
            try:
                low_stock_count = self.item_mgr.get_low_stock_items_count()
                self.low_stock_widget.set_value(str(low_stock_count))
            except Exception as e:
                self.low_stock_widget.set_value("خطأ")
        else:
            self.low_stock_widget.set_value("N/A")

    def get_currency_symbol(self):
        return "ر.ي" 

    def is_rtl(self):
        return True 

    # ==============================================================================
    #           *** دوال الربط الكاملة لفتح الواجهات ***
    # ==============================================================================
    
    def _call_main_window_method(self, method_name):
        """Helper function to call a method on the parent window."""
        if hasattr(self.parent_window, method_name):
            getattr(self.parent_window, method_name)()
        else:
            print(f"Warning: MainWindow does not have '{method_name}' method.")

    # --- Basic Actions ---
    def _open_sales_invoice(self): self._call_main_window_method('open_sales_invoice_tab')
    def _open_purchase_order(self): self._call_main_window_method('show_purchase_order_tab')
    def _open_receipt_voucher(self): self._call_main_window_method('open_receipt_voucher_tab')
    def _open_payment_voucher(self): self._call_main_window_method('open_payment_voucher_tab')
    def _open_journal_voucher(self): self._call_main_window_method('open_journal_voucher_tab')
    def _open_pos_receipt(self): self._call_main_window_method('open_pos_receipt_tab')

    # --- Master Data ---
    def _open_item_definition(self): self._call_main_window_method('open_item_definition_tab')
    def _open_customers(self): self._call_main_window_method('open_customers_tab')
    def _open_vendors(self): self._call_main_window_method('open_vendors_tab')
    def _open_chart_of_accounts(self): self._call_main_window_method('open_chart_of_accounts_tab')

    # --- Sales Cycle ---
    def _open_sales_quotation(self): self._call_main_window_method('open_sales_quotation_tab')
    def _open_sales_order(self): self._call_main_window_method('open_sales_order_tab')
    def _open_delivery_note(self): self._call_main_window_method('open_delivery_note_tab')
    def _open_sales_return(self): self._call_main_window_method('open_sales_return_tab')

    # --- Purchase Cycle ---
    def _open_goods_receipt(self): self._call_main_window_method('show_goods_receipt_tab')
    def _open_vendor_bill(self): self._call_main_window_method('show_vendor_bill_tab')
    def _open_purchase_return(self): self._call_main_window_method('show_purchase_return_tab')
    # def _open_direct_purchase(self): self._call_main_window_method('show_direct_purchase_tab')

    # --- Accounting & GL ---
    def _open_general_ledger(self): self._call_main_window_method('open_general_ledger_tab')
    
    # --- Inventory ---
    def _open_opening_balance(self): self._call_main_window_method('open_opening_balance_tab')
    def _open_inventory_count(self): self._call_main_window_method('open_inventory_count')
    def _open_inventory_adjustment(self): self._call_main_window_method('open_inventory_adjustment')
    def _open_inventory_transfer(self): self._call_main_window_method('open_inventory_transfer')
    def _open_barcode_manager(self): self._call_main_window_method('open_barcode_manager')
    def _open_image_manager(self): self._call_main_window_method('open_image_manager')
    
    # --- Cash & Bank ---
    def _open_bank_accounts(self): self._call_main_window_method('open_bank_accounts_tab')
    def _open_transfers_management(self): self._call_main_window_method('open_transfers_management_tab')
    def _open_bank_reconciliation(self): self._call_main_window_method('open_bank_reconciliation_tab')
    def _open_cashier_shift_closing(self): self._call_main_window_method('open_cashier_shift_closing_tab')

    # --- Reporting ---
    def _open_reporting_module(self): self._call_main_window_method('open_reporting_module')
    def _open_sales_report(self): self._call_main_window_method('show_sales_report_tab')
    def _open_purchase_report(self): self._call_main_window_method('show_purchase_report_tab')
    def _open_inventory_report(self): self._call_main_window_method('open_inventory_report')
    def _open_account_balances(self): self._call_main_window_method('open_account_balances_tab')

    # --- Settings ---
    def _open_currencies(self): self._call_main_window_method('open_currency_tab')
    def _open_units_of_measure(self): self._call_main_window_method('open_unit_of_measure_tab')
    def _open_payment_terms(self): self._call_main_window_method('open_payment_term_tab')
    def _open_warehouses(self): self._call_main_window_method('open_warehouse_tab')
    def _open_item_categories(self): self._call_main_window_method('open_item_category_tab')
    def _open_customer_categories(self): self._call_main_window_method('open_customer_category_tab')
    def _open_vendor_categories(self): self._call_main_window_method('open_vendor_category_tab')
    def _open_print_settings(self): self._call_main_window_method('open_print_settings_tab')
    
    # --- System & Security ---
    def _open_user_management(self): self._call_main_window_method('open_user_management_tab')
    def _open_roles_management(self): self._call_main_window_method('open_roles_management_tab')
    def _open_audit_log(self): self._call_main_window_method('open_audit_log_tab')
    def _open_password_policy(self): self._call_main_window_method('open_password_policy_tab')
    def _open_two_factor_auth(self): self._call_main_window_method('open_two_factor_auth_tab')
    def _open_ip_restriction(self): self._call_main_window_method('open_ip_restriction_tab')
    def _open_time_restriction(self): self._call_main_window_method('open_time_restriction_tab')

    def _open_main_dashboard(self): self._call_main_window_method('open_dashboard_tab')
    
    def apply_permissions(self):
        pass

if __name__ == '__main__':
    import sys
    from PyQt6.QtWidgets import QApplication

    class MockAuthManager:
        def get_user_info(self): 
            return {"username": "test_user", "role": "admin"}
        def has_permission(self, permission_key): 
            return True 

    app = QApplication(sys.argv)
    
    mock_auth = MockAuthManager()
    main_window_dummy = QWidget() 

    def create_dummy_method(name):
        def dummy_method():
            print(f"Dummy Method Called: {name}")
        return dummy_method

    for action_def in ALL_POSSIBLE_QUICK_ACTIONS:
        handler_name = action_def['action_method_name']
        if hasattr(DashboardWidget, handler_name):
            # Infer main window method from handler
            main_window_method_name = ""
            if "_open_" in handler_name:
                # Example: _open_sales_invoice -> open_sales_invoice_tab
                if handler_name == "_open_pos_receipt":
                    main_window_method_name = "open_pos_receipt_tab"
                elif handler_name == "_open_main_dashboard":
                     main_window_method_name = "open_dashboard_tab"
                else:
                    main_window_method_name = handler_name.replace("_open_", "open_") + "_tab"
                    if "open_purchase_order_tab" in main_window_method_name: # Special case
                        main_window_method_name = 'show_purchase_order_tab'

            # Add more specific mappings if needed
            if "show_" in handler_name:
                main_window_method_name = handler_name.replace("_", "") + "_tab"


            # Create dummy methods on the dummy window
            if main_window_method_name:
                 setattr(main_window_dummy, main_window_method_name, create_dummy_method(main_window_method_name))
            else: # For methods that don't follow the pattern
                # Manually map them or create a generic one
                 setattr(main_window_dummy, handler_name, create_dummy_method(handler_name))


    dashboard = DashboardWidget(auth_manager=mock_auth, parent=main_window_dummy)
    dashboard.show()
    sys.exit(app.exec())