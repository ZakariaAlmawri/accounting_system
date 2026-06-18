# main_window.py (نسخة محدثة بتنسيق كود نظيف وزر مميز)

import sys
from PyQt6.QtWidgets import (
    QMainWindow, QLabel, QVBoxLayout, QWidget, QApplication, QToolBar,
    QStatusBar, QTabWidget, QPushButton, QMessageBox, QTabBar, 
    QDockWidget, QListWidget, QListWidgetItem, QToolButton
)
from PyQt6.QtGui import QAction, QIcon, QKeySequence
from PyQt6.QtCore import Qt, QSize, pyqtSignal, QDate
from typing import Optional

# --- استيراد الواجهات والتوابع ---
from ui.inventory.item_definition_widget import ItemDefinitionWidget
from ui.inventory.opening_balance_widget import OpeningBalanceWidget
from ui.purchases.purchase_order_widget import PurchaseOrderWidget
from ui.sales.sales_order_widget import SalesOrderWidget
from ui.common.currency_widget import CurrencyWidget
from ui.common.unit_of_measure_widget import UnitOfMeasureWidget
from ui.common.payment_term_widget import PaymentTermWidget
from ui.common.warehouse_widget import WarehouseWidget
from ui.customers_suppliers.customer_category_widget import CustomerCategoryWidget
from ui.customers_suppliers.vendor_category_widget import VendorCategoryWidget
# from ui.customers_suppliers.customers_suppliers_widget import CustomerSupplierWidget
from ui.sales.customers_widget import CustomersWidget
from ui.purchases.vendors_widget import VendorsWidget
from ui.inventory.item_category_widget import ItemCategoryWidget
from ui.sales.sales_invoice_widget import SalesInvoiceWidget
from ui.financial_vouchers.receipt_voucher_widget import ReceiptVoucherWidget
from ui.financial_vouchers.payment_voucher_widget import PaymentVoucherWidget
from ui.financial_vouchers.journal_voucher_widget import JournalVoucherWidget
from ui.cash_bank.bank_account_widget import BankAccountWidget
from ui.sales.sales_quotation_widget import SalesQuotationWidget
from ui.sales.delivery_note_widget import DeliveryNoteWidget
from ui.sales.pos_receipt_widget import POSReceiptWidget
from ui.user_management_widget import UserManagementWidget
from ui.roles_management_widget import RolesManagementWidget
from ui.general_ledger.ui_gl_manager import UIGeneralLedgerManager
from ui.purchases.goods_receipt_widget import GoodsReceiptWidget
from ui.purchases.vendor_bill_widget import VendorBillWidget
from ui.purchases.purchase_return_widget import PurchaseReturnWidget
from ui.purchases.purchase_report_widget import PurchaseReportWidget
from ui.cash_bank.bank_account_transactions_widget import BankAccountTransactionsWidget
from ui.cash_bank.bank_reconciliation_widget import BankReconciliationWidget
from ui.cash_bank.cashier_shift_closing_widget import CashierShiftClosingWidget
from ui.cash_bank.account_balances_widget import AccountBalancesWidget
from ui.cash_bank.transfers_management_widget import TransfersManagementWidget
from modules.dialogs.quick_access_manager import QuickAccessManager
from ui.dashboard.dashboard_widget import DashboardWidget
from ui.dialogs.customize_quick_access_dialog import CustomizeQuickAccessDialog
from ui.dashboard.dashboard_widget import ALL_POSSIBLE_QUICK_ACTIONS, DEFAULT_QUICK_ACTION_IDS, APP_SETTINGS_ORGANIZATION, APP_SETTINGS_APPLICATION
from ui.security.audit_log_widget import AuditLogWidget
from ui.security.password_policy_widget import PasswordPolicyWidget
from ui.security.two_factor_auth_widget import TwoFactorAuthWidget
from ui.security.ip_restriction_widget import IPRestrictionWidget
from ui.security.time_restriction_widget import TimeRestrictionWidget
from core.activity_logger import ActivityLogger
from core.auth_manager import AuthManager
from core.session_manager import SessionManager
from modules.financial_vouchers.financial_voucher_manager import FinancialVoucherManager
from ui.accounting.chart_of_accounts_widget import ChartOfAccountsWidget
from modules.inventory.barcode_manager import BarcodeManagerWidget
from modules.inventory.image_manager import ItemImageManagerWidget
from modules.inventory.inventory_count_manager import InventoryCountManagerWidget
from modules.inventory.inventory_adjustment_manager import InventoryAdjustmentManagerWidget
from modules.inventory.inventory_transfer_manager import InventoryTransferManagerWidget
from modules.inventory.inventory_report_manager import InventoryReportWidget
from ui.settings.print_settings_widget import PrintSettingsWidget
from ui.sales.sales_report_widget import SalesReportWidget
from ui.reporting_integration import ReportingModuleIntegration
from ui.reporting.reporting_module_ui import ReportingModuleUI
from ui.sales.sales_return_widget import SalesReturnWidget
from ui.accounting.gl_opening_balance_widget import GLOpeningBalanceWidget

import os
import sys

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

sys.path.append(os.path.dirname(os.path.abspath(__file__)))


class MainWindow(QMainWindow):
    """
    النافذة الرئيسية للتطبيق التي تحتوي على جميع الوحدات والواجهات.
    """
    logout_signal = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None, user_details=None, auth_manager=None, flags: Qt.WindowType = Qt.WindowType.Widget):
        super().__init__(parent, flags)

        self.user_details = user_details
        self.username = user_details.get("full_name", user_details.get("username", "User"))
        self.auth_manager = auth_manager
        self.user_id = user_details["id"]

        
        self.setWindowTitle("نظام المحاسبة المتكامل")
        self.setWindowIcon(QIcon(resource_path('assets/icons/main_icon.png')))
        self.setGeometry(100, 100, 1200, 700)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        # تهيئة المكونات الرئيسية
        self.open_tabs = {}
        self.central_tabs = QTabWidget()
        self.setCentralWidget(self.central_tabs)
        self.central_tabs.setTabsClosable(True)

        # --- بناء الواجهة ---
        self._create_quick_access_sidebar()
        self._create_custom_navigation_bar()
        self._create_status_bar()
        

        # --- ربط الأحداث ---
        self.central_tabs.tabCloseRequested.connect(self.close_tab)
        self.central_tabs.currentChanged.connect(self.on_tab_changed)

       

        # --- إعداد الحالة الأولية ---
        self.open_dashboard_tab()
        self.showMaximized()
        self.status_bar.showMessage(f"تم تسجيل الدخول بنجاح للمستخدم: {self.username}", 5000)

    # ---------------------------------------------------
    # دوال بناء الواجهة (UI Creation Methods)
    # ---------------------------------------------------

    def _create_custom_navigation_bar(self):
        """
        إنشاء شريط التصفح المخصص المكون من شريطين: شريط للوحدات الرئيسية والآخر لعناصرها.
        """
        self.modules_toolbar = QToolBar("المجموعات الرئيسية")
        self.actions_toolbar = QToolBar("العناصر")
        self.actions_toolbar.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.modules_toolbar.setStyleSheet("""
            QToolButton { padding: 8px; font-size: 14px; font-weight: bold; border: 1px solid #ccc; border-radius: 4px; margin-left: 5px; }
            QToolButton:checked, QToolButton:hover { background-color: #e0eafc; border-color: #a0bafc; }
        """)
        self.actions_toolbar.setIconSize(QSize(24, 24))
        self.actions_toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.modules_toolbar)
        self.addToolBarBreak(Qt.ToolBarArea.TopToolBarArea)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.actions_toolbar)

        # --- 1. إنشاء كل الإجراءات (QActions) ---
        
        # ***** التعديل: إنشاء زر القائمة الجانبية كـ QToolButton منفصل لتطبيق تنسيق خاص به *****
        self.sidebar_toggle_button = QToolButton(self)
        self.sidebar_toggle_button.setIcon(QIcon(resource_path("assets/icons/hamburger_menu.png")))
        self.sidebar_toggle_button.setToolTip("إظهار/إخفاء قائمة الوصول السريع")
        self.sidebar_toggle_button.setText("القائمة") # إضافة نص للزر
        self.sidebar_toggle_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon) # لإظهار النص بجانب الأيقونة
        self.sidebar_toggle_button.setStyleSheet("""
            QToolButton {
                background-color: #e0f0ff; /* لون سماوي فاتح لتمييز الزر */
                border: 1px solid #a0bafc;
                padding: 6px;
                font-size: 14px;
                font-weight: bold;
                border-radius: 4px;
                margin-left: 10px; /* لإضافة مسافة بينه وبين زر "ملف" */
            }
            QToolButton:hover {
                background-color: #d0e0ff;
            }
        """)
        # ================== الحل ينتهي هنا (توضيح الزر) ==================
        self.sidebar_toggle_button.clicked.connect(self.toggle_quick_access_sidebar)

        # إعادة تنسيق استدعاءات الدوال لتكون عمودية وأكثر وضوحاً
        self.dashboard_action = self._create_action(
            text="لوحة التحكم",
            icon_path=resource_path("assets/icons/dashboard.png"),
            callback=self.open_dashboard_tab,
            shortcut="Ctrl+D"
        )
        self.logout_action = self._create_action(
            text="تسجيل الخروج",
            icon_theme="system-log-out",
            callback=self._prompt_logout
        )
        self.exit_action = self._create_action(
            text="خروج",
            icon_theme="application-exit",
            callback=self.close
        )
       # self.customers_suppliers_action = self._create_action(
       #     text="العملاء والموردين",
        #    icon_path="assets/icons/customer.jpg",
         #   callback=self.open_customer_supplier_tab,
          #  permission_key="customers.view"
      #  )
        # ... (تطبيق نفس التنسيق على جميع الإجراءات)
        self.customers_action = self._create_action(
            text="العملاء",
            icon_path=resource_path("assets/icons/customer.jpg"),
            callback=self.open_customers_tab, # <-- دالة جديدة سننشئها
            permission_key="customers.view"
        )
        self.vendors_action = self._create_action(
            text="الموردين",
            icon_path=resource_path("assets/icons/vendor.png"),
            callback=self.open_vendors_tab, # <-- دالة جديدة سننشئها
            permission_key="vendors.view"
        )
        self.customer_cat_action = self._create_action("فئات العملاء", icon_path=resource_path("assets/icons/customer_category.png"), callback=self.open_customer_category_tab, permission_key="settings.customercategories.view")
        self.vendor_cat_action = self._create_action("فئات الموردين", icon_path=resource_path("assets/icons/vendor_category.png"), callback=self.open_vendor_category_tab, permission_key="settings.vendorcategories.view")
        self.item_definition_action = self._create_action("تعريف الأصناف", icon_path=resource_path("assets/icons/item_definition.png"), callback=self.open_item_definition_tab, permission_key="items.view")
        self.item_cat_action = self._create_action("فئات الأصناف", icon_path=resource_path("assets/icons/item_category.png"), callback=self.open_item_category_tab, permission_key="settings.itemcategories.view")
        self.opening_balance_action = self._create_action("رصيد أول المدة", icon_path=resource_path("assets/icons/opening_balance.png"), callback=self.open_opening_balance_tab, permission_key="inventory.openingbalance.manage")
        self.barcode_action = self._create_action("إدارة الباركود", icon_path=resource_path("assets/icons/barcode.png"), callback=self.open_barcode_manager)
        self.image_action = self._create_action("إدارة صور الأصناف", icon_path=resource_path("assets/icons/image1.png"), callback=self.open_image_manager)
        self.inventory_count_action = self._create_action("عمليات الجرد", icon_path=resource_path("assets/icons/inventory_count.png"), callback=self.open_inventory_count)
        self.inventory_adjustment_action = self._create_action("تسويات المخزون", icon_path=resource_path("assets/icons/inventory_adjustment.png"), callback=self.open_inventory_adjustment)
        self.inventory_transfer_action = self._create_action("تحويلات المخزون", icon_path=resource_path("assets/icons/inventory_transfer.png"), callback=self.open_inventory_transfer)
        self.purchase_order_action = self._create_action("أوامر الشراء", icon_path=resource_path("assets/icons/purcges.png"), callback=self.show_purchase_order_tab, permission_key="purchases.po.view")
        self.goods_receipt_action = self._create_action("استلام البضاعة", icon_path=resource_path("assets/icons/goods_receipt.png"), callback=self.show_goods_receipt_tab, permission_key="purchases.grn.view")
        self.vendor_bill_action = self._create_action("فواتير الموردين", icon_path=resource_path("assets/icons/invoice.png"), callback=self.show_vendor_bill_tab, permission_key="purchases.bill.view")
        self.purchase_return_action = self._create_action("مرتجعات المشتريات", icon_path=resource_path("assets/icons/purchase_return.png"), callback=self.show_purchase_return_tab, permission_key="purchases.return.view")
        self.sales_quotation_action = self._create_action("عروض الأسعار", icon_path=resource_path("assets/icons/quotation.png"), callback=self.open_sales_quotation_tab, permission_key="sales.quotations.view")
        self.sales_order_action = self._create_action("أوامر البيع", icon_path=resource_path("assets/icons/ordersales.jpg"), callback=self.open_sales_order_tab, permission_key="sales.orders.view")
        self.delivery_note_action = self._create_action("مذكرات التسليم", icon_path=resource_path("assets/icons/dlivary.png"), callback=self.open_delivery_note_tab, permission_key="sales.deliverynotes.view")
        self.sales_invoice_action = self._create_action("فواتير المبيعات", icon_path=resource_path("assets/icons/invoice.png"), callback=self.open_sales_invoice_tab, permission_key="sales.invoices.view")
        self.sales_return_action = self._create_action("مرتجعات المبيعات", icon_path=resource_path("assets/icons/sales_return.png"), callback=self.open_sales_return_tab, permission_key="sales.returns.view")
        self.pos_receipt_action = self._create_action("نقاط البيع (POS)", icon_path=resource_path("assets/icons/pos.jpg"), callback=self.open_pos_receipt_tab, permission_key="sales.pos.use")
        self.receipt_voucher_action = self._create_action("سندات القبض", icon_path=resource_path("assets/icons/recoict.png"), callback=self.open_receipt_voucher_tab, permission_key="financial.receiptvouchers.view")
        self.payment_voucher_action = self._create_action("سندات الصرف", icon_path=resource_path("assets/icons/payment.png"), callback=self.open_payment_voucher_tab, permission_key="financial.paymentvouchers.view")
        self.journal_voucher_action = self._create_action("سندات قيد اليومية", icon_path=resource_path("assets/icons/payment.png"), callback=self.open_journal_voucher_tab, permission_key="financial.journalvouchers.view")
        self.general_ledger_action = self._create_action("وحدة المحاسبة العامة", icon_path=resource_path("assets/icons/genral.png"), callback=self.open_general_ledger_tab, shortcut="Ctrl+G")
        self.bank_account_action = self._create_action("إدارة الحسابات البنكية", icon_path=resource_path("assets/icons/bank.png"), callback=self.open_bank_accounts_tab, permission_key="cashbank.accounts.manage")
        self.transfers_management_action = self._create_action("إدارة الحوالات", icon_path=resource_path("assets/icons/transfers.png"), callback=self.open_transfers_management_tab, permission_key="cashbank.transfers.view")
        self.bank_reconciliation_action = self._create_action("التسوية البنكية", icon_path=resource_path("assets/icons/reconciliation.png"), callback=self.open_bank_reconciliation_tab, permission_key="cashbank.reconciliation.manage")
        self.cashier_shift_closing_action = self._create_action("جرد الصناديق النقدية", icon_path=resource_path("assets/icons/casher.png"), callback=self.open_cashier_shift_closing_tab, permission_key="cashbank.cashier_shift.view")
        self.purchase_report_action = self._create_action("تقارير المشتريات", icon_path=resource_path("assets/icons/reporting.png"), callback=self.show_purchase_report_tab, permission_key="purchases.reports.view")
        self.sales_report_action = self._create_action(
            text="تقارير المبيعات",
            icon_path=resource_path("assets/icons/sales_report.png"), # يمكنك استخدام أيقونة مناسبة
            callback=self.show_sales_report_tab,
            permission_key="reports.sales.view" # صلاحية جديدة لعرض تقارير المبيعات
        )
        self.account_balances_action = self._create_action("أرصدة الحسابات", icon_path=resource_path("assets/icons/blance.png"), callback=self.open_account_balances_tab, permission_key="cashbank.balances.view")
        self.audit_log_action = self._create_action("سجل الأنشطة", icon_path=resource_path("assets/icons/adult.png"), callback=self.open_audit_log_tab, permission_key="security.auditlog.view")
        self.inventory_report_action = self._create_action("تقارير المخزون", icon_path=resource_path("assets/icons/inventory_report.png"), callback=self.open_inventory_report)
        self.currency_action = self._create_action("العملات", icon_path=resource_path("assets/icons/currency.png"), callback=self.open_currency_tab, permission_key="settings.currencies.view")
        self.open_reporting_module_action = self._create_action(
            text="وحدة التقارير المتكاملة",
            icon_path=resource_path("assets/icons/main_report.png"), # أيقونة جديدة ومميزة
            callback=lambda: self.open_reporting_module("وحدة التقارير والتحليلات")
        )
        self.uom_action = self._create_action("وحدات القياس", icon_path=resource_path("assets/icons/uom.png"), callback=self.open_unit_of_measure_tab, permission_key="settings.uom.view")
        self.payment_term_action = self._create_action("شروط الدفع", icon_path=resource_path("assets/icons/payment_term.png"), callback=self.open_payment_term_tab, permission_key="settings.paymentterms.view")
        self.warehouse_action = self._create_action("المخازن", icon_path=resource_path("assets/icons/warehouse.png"), callback=self.open_warehouse_tab, permission_key="settings.warehouses.view")
        self.chart_of_accounts_action = self._create_action("دليل الحسابات", icon_path=resource_path("assets/icons/chart_of_accounts.png"), callback=self.open_chart_of_accounts_tab, permission_key="accounting.coa.view")
        self.gl_opening_balance_action = self._create_action(
            text="الأرصدة الافتتاحية للحسابات",
            icon_path=resource_path("assets/icons/opening_balance.png"), # يمكنك استخدام نفس أيقونة المخزون أو أيقونة جديدة
            callback=self.open_gl_opening_balance_tab,
            permission_key="gl.openingbalance.view" # صلاحية العرض
        )
        self.user_management_action = self._create_action("إدارة المستخدمين", icon_path=resource_path("assets/icons/users.png"), callback=self.open_user_management_tab, permission_key="users.manage")
        self.roles_management_action = self._create_action("إدارة الأدوار والصلاحيات", icon_path=resource_path("assets/icons/roles.png"), callback=self.open_roles_management_tab, permission_key="roles.manage")
        self.password_policy_action = self._create_action("سياسات كلمات المرور", icon_path=resource_path("assets/icons/policy.png"), callback=self.open_password_policy_tab, permission_key="system.settings.view")
        self.two_factor_auth_action = self._create_action("المصادقة الثنائية", icon_path=resource_path("assets/icons/two.png"), callback=self.open_two_factor_auth_tab, permission_key="system.settings.view")
        self.ip_restriction_action = self._create_action("تقييد الوصول (IP)", icon_path=resource_path("assets/icons/ip.png"), callback=self.open_ip_restriction_tab, permission_key="system.settings.view")
        self.time_restriction_action = self._create_action("تقييد الوصول (الوقت)", icon_path=resource_path("assets/icons/ip.png"), callback=self.open_time_restriction_tab, permission_key="system.settings.view")

        self.print_settings_action = self._create_action(
        text="إعدادات الطباعة",
        icon_path=resource_path("assets/icons/print_settings.png"),  # يمكنك وضع أيقونة مناسبة هنا
        callback=self.open_print_settings_tab,
        permission_key="system.settings.view" # صلاحية عامة لعرض الإعدادات
    )

        # --- 2. تجميع الإجراءات في قاموس حسب المجموعة ---
        self.module_actions = {
            "ملف": [self.dashboard_action, self.logout_action, self.exit_action],
            "البيانات الرئيسية": [
                # تم نقل الإجراءات من هنا. يمكنك حذف هذا القسم إذا أصبح فارغاً
            ],
            "الأصناف والمخزون": [self.item_definition_action,self.warehouse_action, self.uom_action,self.item_cat_action, self.opening_balance_action, self.barcode_action, self.image_action, self.inventory_count_action, self.inventory_adjustment_action, self.inventory_transfer_action],
            "المشتريات": [
                self.vendors_action,          # <-- إضافة جديدة
                self.vendor_cat_action,       # <-- نقل إلى هنا
                self.purchase_order_action, 
                self.goods_receipt_action, 
                self.vendor_bill_action, 
                self.purchase_return_action
            ],
            "المبيعات": [
                self.customers_action,        # <-- إضافة جديدة
                self.customer_cat_action,     # <-- نقل إلى هنا
                self.sales_quotation_action, 
                self.sales_order_action, 
                self.delivery_note_action, 
                self.sales_invoice_action, 
                self.sales_return_action, 
                self.pos_receipt_action
            ],
            "المحاسبة والسندات": [self.receipt_voucher_action, self.payment_voucher_action, self.journal_voucher_action, self.general_ledger_action,self.chart_of_accounts_action,self.gl_opening_balance_action ],
            "النقد والبنوك": [self.bank_account_action, self.transfers_management_action, self.bank_reconciliation_action, self.cashier_shift_closing_action],
            "التقارير والتحليلات": [
                self.open_reporting_module_action,
                self.inventory_report_action,
                self.purchase_report_action,
                self.sales_report_action,
                self.account_balances_action,
                self.audit_log_action,
            ],
            "الإعدادات": [
                self.currency_action,  self.payment_term_action, 
               
                self.print_settings_action,
                self.user_management_action, self.roles_management_action, self.password_policy_action,
                self.two_factor_auth_action, self.ip_restriction_action, self.time_restriction_action
            ]
        }

        # --- 3. بناء أزرار الوحدات الرئيسية بناءً على القاموس ---
       # self.modules_toolbar.addWidget(self.sidebar_toggle_button)
        self.modules_toolbar.addWidget(self.sidebar_toggle_button)

        for module_name in self.module_actions.keys():
            if any(action.isEnabled() for action in self.module_actions[module_name]):
                button = QToolButton()
                button.setText(module_name)
                button.setCheckable(True)
                button.setAutoExclusive(True)
                button.clicked.connect(lambda checked, name=module_name: self.populate_actions_toolbar(name))
                self.modules_toolbar.addWidget(button)

   
        
        if self.modules_toolbar.actions():
            first_button = self.modules_toolbar.widgetForAction(self.modules_toolbar.actions()[0])
            if first_button: first_button.click()

    def _create_status_bar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.addPermanentWidget(QLabel(f"المستخدم: {self.username}"))
        self.status_bar.addPermanentWidget(QLabel(f"التاريخ: {QDate.currentDate().toString('dd/MM/yyyy')}"))

    def _create_quick_access_sidebar(self):
        self.quick_access_dock = QDockWidget("الوصول السريع", self)
        self.quick_access_dock.setAllowedAreas(Qt.DockWidgetArea.RightDockWidgetArea)
        container_widget = QWidget()
        layout = QVBoxLayout(container_widget)
        self.quick_access_list = QListWidget()
        self.quick_access_list.itemClicked.connect(self._handle_quick_access_click)
        layout.addWidget(self.quick_access_list)
        customize_button = QPushButton("تخصيص القائمة")
        customize_button.clicked.connect(self._show_customize_quick_access_dialog)
        layout.addWidget(customize_button)
        self.quick_access_dock.setWidget(container_widget)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.quick_access_dock)
        self.refresh_quick_access_sidebar()

    # ... (باقي الكود منظم وموجود في الأسفل)

    def open_print_settings_tab(self):
        """يفتح تبويب خاص بواجهة إعدادات الطباعة."""
        self._open_tab_generic(
            PrintSettingsWidget, 
            "print_settings_widget_instance", 
            "إعدادات الطباعة", 
            icon_path=resource_path("assets/icons/print_settings.png")
        )

    def populate_actions_toolbar(self, module_name):
        """تملأ شريط أدوات العناصر بناءً على الوحدة الرئيسية المحددة."""
        self.actions_toolbar.clear()
        
        # ***** التعديل: إضافة الزر المخصص بدلاً من الإجراء العادي *****
        #self.actions_toolbar.addWidget(self.sidebar_toggle_button)
        #self.actions_toolbar.addSeparator()

        actions = self.module_actions.get(module_name, [])
        for action in actions:
            if action.isEnabled():
                self.actions_toolbar.addAction(action)

    # ... (بقية الدوال تبقى كما هي، مع التأكد من وجودها جميعاً)
    def on_tab_changed(self, index):
        if index != -1: self.update_window_title(self.central_tabs.tabText(index))
        else: self.update_window_title()

    def closeEvent(self, event):
        reply = QMessageBox.question(self, "تأكيد الخروج", "هل أنت متأكد أنك تريد الخروج من النظام بالكامل؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes: event.accept()
        else: event.ignore()

    def _handle_quick_access_click(self, item):
        callback = item.data(Qt.ItemDataRole.UserRole)
        if callback: callback()

    def handle_quick_access_preferences_saved(self, selected_ids: list):
        QuickAccessManager.save_preferences(self.user_id, selected_ids)
        self.refresh_quick_access_sidebar()
        if isinstance(getattr(self, 'dashboard_widget_instance', None), DashboardWidget):
            self.dashboard_widget_instance.refresh_quick_actions()
    
    def _prompt_logout(self):
        reply = QMessageBox.question(self, "تأكيد تسجيل الخروج", "هل أنت متأكد أنك تريد تسجيل الخروج؟", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes: self.logout_signal.emit()

    def toggle_quick_access_sidebar(self):
        if self.quick_access_dock: self.quick_access_dock.setVisible(not self.quick_access_dock.isVisible())
            
    def close_tab(self, index):
        widget_to_close = self.central_tabs.widget(index)
        if isinstance(widget_to_close, DashboardWidget): return
        self.central_tabs.removeTab(index)
        for attr in dir(self):
            if getattr(self, attr, None) == widget_to_close and attr.endswith('_instance'):
                setattr(self, attr, None)
                break
    
    

    def refresh_quick_access_sidebar(self):
        """
        Refreshes the quick access sidebar based on user preferences.
        This version reads the exact callback method name from the action definition,
        making it more robust and removing dependency on naming conventions.
        """
        self.current_quick_action_ids = QuickAccessManager.get_preferences(self.user_id, DEFAULT_QUICK_ACTION_IDS)
        self.quick_access_list.clear()
        
        for action_id in self.current_quick_action_ids:
            # Find the full definition for the action ID
            action_def = next((action for action in ALL_POSSIBLE_QUICK_ACTIONS if action["id"] == action_id), None)
            
            # Check if the definition and the specific method name key exist
            if action_def and 'main_window_method_name' in action_def:
                callback_name = action_def['main_window_method_name']
                # Get the actual callable method from self (MainWindow instance)
                callback = getattr(self, callback_name, None)
                
                if callback and callable(callback):
                    # If the callback is found, create and add the list item
                    item = QListWidgetItem(QIcon(action_def["icon"]), action_def["text"])
                    item.setData(Qt.ItemDataRole.UserRole, callback)
                    self.quick_access_list.addItem(item)
                else:
                    # This log helps in debugging if a method name is misspelled in the dictionary
                    print(f"Sidebar Warning: Method '{callback_name}' for action ID '{action_id}' not found or not callable in MainWindow.")
            elif action_def:
                # This log helps if an action is missing the new key
                print(f"Sidebar Warning: 'main_window_method_name' key is missing for action ID '{action_id}' in ALL_POSSIBLE_QUICK_ACTIONS.")

    def _show_customize_quick_access_dialog(self):
        self.current_quick_action_ids = QuickAccessManager.get_preferences(self.user_id, DEFAULT_QUICK_ACTION_IDS)
        dialog = CustomizeQuickAccessDialog(ALL_POSSIBLE_QUICK_ACTIONS, self.current_quick_action_ids, self.user_id, self)
        dialog.preferences_saved.connect(self.handle_quick_access_preferences_saved)
        dialog.exec()
    
    # ... (جميع دوال open_*_tab و show_*_tab موجودة هنا)
    def open_dashboard_tab(self): self._open_tab_generic(DashboardWidget, "dashboard_widget_instance", "لوحة التحكم", icon_path=resource_path("assets/icons/dashboard.png"), requires_auth_manager=True)
    def open_barcode_manager(self): self._open_tab_generic(BarcodeManagerWidget, "barcode_manager_instance", "إدارة الباركود", icon_path=resource_path("assets/icons/barcode.png"))
    def open_image_manager(self): self._open_tab_generic(ItemImageManagerWidget, "image_manager_instance", "إدارة صور الأصناف", icon_path=resource_path("assets/icons/image1.png"))
    def open_inventory_count(self): self._open_widget_in_tab(InventoryCountManagerWidget, "inventory_count_instance", "عمليات الجرد", icon_path=resource_path("assets/icons/inventory_count.png"))
    def open_inventory_adjustment(self): self._open_widget_in_tab(InventoryAdjustmentManagerWidget, "inventory_adjustment_instance", "تسويات المخزون", icon_path=resource_path("assets/icons/inventory_adjustment.png"))
    def open_inventory_transfer(self): self._open_widget_in_tab(InventoryTransferManagerWidget, "inventory_transfer_instance", "تحويلات المخزون", icon_path=resource_path("assets/icons/inventory_transfer.png"))
    def open_inventory_report(self): self._open_widget_in_tab(InventoryReportWidget, "inventory_report_instance", "تقارير المخزون")
    def open_general_ledger_tab(self): self._open_tab_generic(UIGeneralLedgerManager, "general_ledger_module_instance", "وحدة المحاسبة العامة", icon_path=resource_path("assets/icons/genral.png"))
    def open_bank_accounts_tab(self): self._open_tab_generic(BankAccountWidget, "bank_account_widget_instance", "إدارة الحسابات البنكية", icon_path=resource_path("assets/icons/bank.png"), requires_auth_manager=True, permission_key="cashbank.accounts.manage")
    def open_bank_reconciliation_tab(self): self._open_tab_generic(BankReconciliationWidget, "bank_reconciliation_widget_instance", "التسوية البنكية", icon_path=resource_path("assets/icons/bank.png"), requires_auth_manager=True, permission_key="cashbank.reconciliation.manage")
    def open_cashier_shift_closing_tab(self): self._open_tab_generic(CashierShiftClosingWidget, "cashier_shift_closing_widget_instance", "جرد الصناديق النقدية", icon_path=resource_path("assets/icons/casher.png"), requires_auth_manager=True, permission_key="cashbank.cashier_shift.view")
    def open_account_balances_tab(self): self._open_tab_generic(AccountBalancesWidget, "account_balances_widget_instance", "أرصدة الحسابات", icon_path=resource_path("assets/icons/blance.png"), requires_auth_manager=True, permission_key="cashbank.balances.view")
    def open_transfers_management_tab(self): self._open_tab_generic(TransfersManagementWidget, "transfers_management_widget_instance", "إدارة الحوالات", icon_path=resource_path("assets/icons/transfers.png"), requires_auth_manager=True, permission_key="cashbank.transfers.view")
    def open_sales_quotation_tab(self): self._open_tab_generic(SalesQuotationWidget, "sales_quotation_widget_instance", "عروض الأسعار", permission_key="sales.quotations.view")
    def open_sales_order_tab(self): self._open_tab_generic(SalesOrderWidget, "sales_order_widget_instance", "أوامر البيع", permission_key="sales.orders.view")
    def open_delivery_note_tab(self): self._open_tab_generic(DeliveryNoteWidget, "delivery_note_widget_instance", "مذكرات التسليم", permission_key="sales.deliverynotes.view")
    def open_sales_invoice_tab(self): self._open_tab_generic(SalesInvoiceWidget, "sales_invoice_widget_instance", "فواتير المبيعات", permission_key="sales.invoices.view")
    def open_sales_return_tab(self): self._open_tab_generic(SalesReturnWidget, "sales_return_widget_instance", "مرتجعات المبيعات", permission_key="sales.returns.view")
    def open_pos_receipt_tab(self): self._open_tab_generic(POSReceiptWidget, "pos_receipt_widget_instance", "نقاط البيع", permission_key="sales.pos.use")
    def open_receipt_voucher_tab(self): self._open_tab_generic(ReceiptVoucherWidget, "receipt_voucher_widget_instance", "سندات القبض", requires_auth_manager=True, permission_key="financial.receiptvouchers.view")
    def open_payment_voucher_tab(self): self._open_tab_generic(PaymentVoucherWidget, "payment_voucher_widget_instance", "سندات الصرف", permission_key="financial.paymentvouchers.view")
    def open_journal_voucher_tab(self): self._open_tab_generic(JournalVoucherWidget, "journal_voucher_widget_instance", "سندات قيد اليومية", requires_financial_manager=True, permission_key="financial.journalvouchers.view")
    def open_audit_log_tab(self): self._open_tab_generic(AuditLogWidget, "audit_log_widget_instance", "سجل الأنشطة", requires_auth_manager=True, permission_key="security.auditlog.view")
    def open_password_policy_tab(self): self._open_tab_generic(PasswordPolicyWidget, "password_policy_widget_instance", "سياسات كلمات المرور", requires_auth_manager=True, permission_key="security.passwordpolicy.manage")
    def open_two_factor_auth_tab(self): self._open_tab_generic(TwoFactorAuthWidget, "two_factor_auth_widget_instance", "المصادقة الثنائية", requires_auth_manager=True, permission_key="security.2fa.manage")
    def open_ip_restriction_tab(self): self._open_tab_generic(IPRestrictionWidget, "ip_restriction_widget_instance", "تقييد الوصول (IP)", requires_auth_manager=True, permission_key="security.iprestriction.manage")
    def open_time_restriction_tab(self): self._open_tab_generic(TimeRestrictionWidget, "time_restriction_widget_instance", "تقييد الوصول (الوقت)", requires_auth_manager=True, permission_key="security.time_restriction.manage")
    def show_purchase_order_tab(self): self._open_tab_generic(PurchaseOrderWidget, "purchase_order_widget_instance", "أوامر الشراء", permission_key="purchases.po.view")
    def show_goods_receipt_tab(self): self._open_tab_generic(GoodsReceiptWidget, "goods_receipt_widget_instance", "استلام البضاعة", permission_key="purchases.grn.view")
    def show_vendor_bill_tab(self): self._open_tab_generic(VendorBillWidget, "vendor_bill_widget_instance", "فواتير الموردين", permission_key="purchases.bill.view")
    def show_purchase_return_tab(self): self._open_tab_generic(PurchaseReturnWidget, "purchase_return_widget_instance", "مرتجعات المشتريات", permission_key="purchases.return.view")
    def show_purchase_report_tab(self): self._open_tab_generic(PurchaseReportWidget, "purchase_report_widget_instance", "تقارير المشتريات", permission_key="purchases.reports.view")
    def show_sales_report_tab(self):
        """يفتح تبويب واجهة تقارير المبيعات."""
        self._open_tab_generic(
            widget_class=SalesReportWidget, 
            instance_attr_name="sales_report_widget_instance", 
            tab_title="تقارير المبيعات", 
            permission_key="reports.sales.view" # استخدم نفس الصلاحية من الإجراء
        )
    def open_currency_tab(self): self._open_tab_generic(CurrencyWidget, "currency_widget_instance", "العملات", permission_key="settings.currencies.view")
    def open_unit_of_measure_tab(self): self._open_tab_generic(UnitOfMeasureWidget, "uom_widget_instance", "وحدات القياس", permission_key="settings.uom.view")
    def open_payment_term_tab(self): self._open_tab_generic(PaymentTermWidget, "payment_term_widget_instance", "شروط الدفع", permission_key="settings.paymentterms.view")
    def open_warehouse_tab(self): self._open_tab_generic(WarehouseWidget, "warehouse_widget_instance", "المخازن", permission_key="settings.warehouses.view")
    def open_customer_category_tab(self): self._open_tab_generic(CustomerCategoryWidget, "customer_category_widget_instance", "فئات العملاء", permission_key="settings.customercategories.view")
    def open_vendor_category_tab(self): self._open_tab_generic(VendorCategoryWidget, "vendor_category_widget_instance", "فئات الموردين", permission_key="settings.vendorcategories.view")
    def open_item_category_tab(self): self._open_tab_generic(ItemCategoryWidget, "item_category_widget_instance", "فئات الأصناف", permission_key="settings.itemcategories.view")
    #def open_customer_supplier_tab(self): self._open_tab_generic(CustomerSupplierWidget, "customers_suppliers_widget_instance", "العملاء والموردين", permission_key="customers.view")
    def open_item_definition_tab(self): self._open_tab_generic(ItemDefinitionWidget, "item_definition_widget_instance", "تعريف الأصناف", permission_key="items.view")
    def open_opening_balance_tab(self): self._open_tab_generic(OpeningBalanceWidget, "opening_balance_widget_instance", "رصيد أول المدة", permission_key="inventory.openingbalance.manage")
    def open_customers_tab(self):
        self._open_tab_generic(CustomersWidget, "customers_widget_instance", "إدارة العملاء", permission_key="customers.view")

    def open_vendors_tab(self):
        self._open_tab_generic(VendorsWidget, "vendors_widget_instance", "إدارة الموردين", permission_key="vendors.view")
    
    def open_chart_of_accounts_tab(self): self._open_tab_generic(ChartOfAccountsWidget, "chart_of_accounts_widget_instance", "دليل الحسابات", permission_key="accounting.coa.view")
    def open_gl_opening_balance_tab(self):
        """يفتح تبويب واجهة الأرصدة الافتتاحية للحسابات."""
        self._open_tab_generic(
            widget_class=GLOpeningBalanceWidget,
            instance_attr_name="gl_opening_balance_widget_instance",
            tab_title="الأرصدة الافتتاحية للحسابات",
            icon_path=resource_path("assets/icons/opening_balance.png"),
            permission_key="gl.openingbalance.view"
        )
    def open_user_management_tab(self): self._open_tab_generic(UserManagementWidget, "user_management_widget_instance", "إدارة المستخدمين", requires_auth_manager=True, permission_key="users.view")
    def open_roles_management_tab(self): self._open_tab_generic(RolesManagementWidget, "roles_management_widget_instance", "إدارة الأدوار والصلاحيات", requires_auth_manager=True, permission_key="roles.view")

    def open_reporting_module(self, tab_title="وحدة التقارير والتحليلات"):
        """
        يفتح وحدة التقارير والتحليلات المتكاملة في تبويب جديد.
        """
        # البحث عن تبويب مفتوح بنفس الاسم لتجنب التكرار
        for i in range(self.central_tabs.count()):
            if self.central_tabs.tabText(i) == tab_title:
                self.central_tabs.setCurrentIndex(i)
                return

        # في حال عدم وجوده، يتم إنشاء الواجهة الجديدة وإضافتها
        try:
            # إنشاء نسخة من واجهتنا الموحدة والحديثة
            reporting_widget = ReportingModuleUI(self)
            
            # إضافة الواجهة كـ تبويب جديد
            index = self.central_tabs.addTab(reporting_widget, tab_title)
            self.central_tabs.setCurrentIndex(index)

        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع عند فتح وحدة التقارير: {e}")

   # main_window.py

    def open_specific_bank_account_transactions_tab(self, account_id, account_name):
        """
        هذه الدالة (Slot) تستقبل إشارة لفتح حركات حساب بنكي محدد.
        تبحث أولاً إذا كان التبويب مفتوحاً، وإذا لم يكن، تقوم بفتحه.
        """
        # إنشاء عنوان فريد للتبويب للبحث عنه لاحقاً
        tab_unique_title = f"حركات: {account_name}"
        
        # تحقق مما إذا كان تبويب بنفس العنوان مفتوحًا بالفعل
        for i in range(self.central_tabs.count()):
            if self.central_tabs.tabText(i) == tab_unique_title:
                self.central_tabs.setCurrentIndex(i)  # إذا كان مفتوحًا، قم بتنشيطه فقط
                return

        # إذا لم يكن التبويب مفتوحًا، قم بإنشاء واجهة جديدة
        try:
            transactions_widget = BankAccountTransactionsWidget(
                parent=self, 
                account_id=account_id, 
                auth_manager=self.auth_manager
            )
            
            # إضافة الواجهة الجديدة كـ تبويب في QTabWidget
            icon = QIcon(resource_path("assets/icons/reporting.png")) # يمكنك استخدام أيقونة مناسبة
            index = self.central_tabs.addTab(transactions_widget, icon, tab_unique_title)
            
            # جعل التبويب الجديد هو النشط
            self.central_tabs.setCurrentIndex(index)

        except Exception as e:
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع عند محاولة عرض الحركات: {e}")
            
    def update_window_title(self, current_tab_title=None):
        base_title = "نظام المحاسبة المتكامل"
        if current_tab_title and current_tab_title != "لوحة التحكم": self.setWindowTitle(f"{current_tab_title} - {base_title}")
        else: self.setWindowTitle(base_title)
            
    def _open_tab_generic(self, widget_class, instance_attr_name, tab_title, icon_path=None, requires_auth_manager=False, requires_financial_manager=False, permission_key=None):
        if permission_key and not SessionManager.has_permission(permission_key):
            QMessageBox.warning(self, "صلاحية مرفوضة", f"ليس لديك الصلاحية للوصول إلى {tab_title}."); return
        instance = getattr(self, instance_attr_name, None)
        if instance:
            for i in range(self.central_tabs.count()):
                if self.central_tabs.widget(i) == instance: self.central_tabs.setCurrentIndex(i); return
        constructor_args = {"parent": self}
        if requires_auth_manager: constructor_args["auth_manager"] = self.auth_manager
        if requires_financial_manager:
            if not hasattr(self, 'financial_manager'): self.financial_manager = FinancialVoucherManager()
            constructor_args["financial_manager"] = self.financial_manager
        try:
            new_instance = widget_class(**constructor_args)
            setattr(self, instance_attr_name, new_instance)
            tab_index = self.central_tabs.addTab(new_instance, QIcon(icon_path), tab_title)
            self.central_tabs.setCurrentIndex(tab_index)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في فتح الواجهة '{tab_title}': {e}"); print(f"Error opening tab {tab_title}: {e}")
    
    def _open_widget_in_tab(self, widget_creator, instance_attr, tab_title,icon_path=None):
        instance = getattr(self, instance_attr, None)
        if instance:
            for i in range(self.central_tabs.count()):
                if self.central_tabs.widget(i) == instance: self.central_tabs.setCurrentIndex(i); return
        try:
            new_widget = widget_creator()
            setattr(self, instance_attr, new_widget)
            tab_index = self.central_tabs.addTab(new_widget,QIcon(icon_path), tab_title)
            self.central_tabs.setCurrentIndex(tab_index)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء فتح الواجهة '{tab_title}': {e}")

    # تعديل دالة _create_action لتستخدم resource_path تلقائياً
    def _create_action(self, text, icon_theme=None, icon_path=None, callback=None, shortcut=None, status_tip=None, permission_key=None):
        # هنا التعديل الرئيسي
        final_icon_path = resource_path(icon_path) if icon_path else None

        icon = QIcon.fromTheme(icon_theme, QIcon(final_icon_path)) if icon_theme else QIcon(final_icon_path)
        action = QAction(icon, text, self)
        if callback: action.triggered.connect(callback)
        if shortcut: action.setShortcut(QKeySequence(shortcut))
        if status_tip: action.setStatusTip(status_tip)
        if permission_key and not SessionManager.has_permission(permission_key):
            action.setEnabled(False)
            action.setToolTip(f"ليس لديك صلاحية: {permission_key}")
        return action