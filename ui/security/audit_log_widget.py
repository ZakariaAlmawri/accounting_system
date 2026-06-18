# ui/audit_log_widget.py
import json
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem,
    QLabel, QComboBox, QDateEdit, QFormLayout, QGroupBox, QHeaderView, QMessageBox
)
from PyQt6.QtCore import Qt, QDate
from core.auth_manager import AuthManager
from core.session_manager import SessionManager

# ==============================================================================
# <<< بداية التعديلات الشاملة: قواميس الترجمة الكاملة >>>
# ==============================================================================

# هذا القاموس يترجم **جميع** أسماء الجداول المتوقعة إلى اللغة العربية
TABLE_NAME_TRANSLATIONS = {
    # Security & General
    "Users": "المستخدمون",
    "Roles": "الأدوار",
    "UserRoles": "أدوار المستخدمين",
    "Permissions": "الصلاحيات",
    "RolePermissions": "صلاحيات الأدوار",
    "AuditLog": "سجل الأنشطة",
    "PrintSettings": "إعدادات الطباعة",
    "Currencies": "العملات",
    "PaymentTerms": "شروط الدفع",
    "Warehouses": "المخازن",
    # Accounting Core
    "AccountTypes": "أنواع الحسابات",
    "ChartOfAccounts": "دليل الحسابات",
    "Journals": "قيود اليومية",
    "JournalEntryLines": "بنود قيود اليومية",
    "AccountingPeriods": "الفترات المحاسبية",
    # Customers & Vendors
    "Customers": "العملاء",
    "CustomerCategories": "فئات العملاء",
    "Vendors": "الموردون",
    "VendorCategories": "فئات الموردين",
    "VendorBankAccounts": "حسابات الموردين البنكية",
    # Inventory
    "Items": "الأصناف",
    "ItemCategories": "فئات الأصناف",
    "UnitOfMeasures": "وحدات القياس",
    "InventoryTransactions": "حركات المخزون",
    "InventoryOpeningBalances": "أرصدة افتتاحية للمخزون",
    "StockCounts": "عمليات الجرد",
    "InventoryAdjustments": "تسويات المخزون",
    "InventoryTransfers": "تحويلات المخزون",
    # Purchasing
    "PurchaseOrders": "أوامر الشراء",
    "PurchaseOrderItems": "بنود أوامر الشراء",
    "GoodsReceiptNotes": "إشعارات استلام البضاعة",
    "VendorBills": "فواتير الموردين",
    "PurchaseReturns": "مرتجعات المشتريات",
    "VendorCreditNotes": "إشعارات دائنة للموردين",
    # Sales
    "SalesQuotations": "عروض الأسعار",
    "SalesOrders": "طلبات المبيعات",
    "DeliveryNotes": "مذكرات التسليم",
    "SalesInvoices": "فواتير المبيعات",
    "SalesReturns": "مرتجعات المبيعات",
    # Financial Vouchers & Banking
    "ReceiptVouchers": "سندات القبض",
    "PaymentVouchers": "سندات الصرف",
    "BankAccounts": "الحسابات البنكية والنقدية",
    "BankReconciliations": "تسويات البنوك",
    "BankTransfers": "التحويلات البنكية",
    "CashierShifts": "ورديات الكاشير",
    "BankReconciliationDetails": "تفاصيل تسوية البنك",
    "BankAccountTransactions": "حركات الحسابات البم=نكية",
    "ChecksIssued": "الشيكات المصدرة",
    "ChecksReceived" : "الشيكات المستلمة",
    "CustomerCurrencies": "عملات العملاء",
    "DeliveryNoteItems": "بنود مذكرات التسليم",
    "DiscountPromotionRules": "قواعد الخصومات والعروض الترويجية",
    "ExchangeRates": "أسعار الصرف",
    "GoodsReceiptNoteItems": "بنود أشعارات استلام البضاعة",
    "GoodsReceiptStatusLog": "سجل حالة استلام البضاعة",
    "IPRestrictions": "قيود الوصول عبر ال IP",
    "InventoryAdjustmentItems": "بنود تسويات المخزون",
    "InventoryTransferItems": "بنود تحويلات المخزون",
    "InventoryValuationMethods": "طرق تقييم المخزون ",
    "ItemBarcodes": "باركود الاصناف",
    "ItemBatches": "دفعات الاصناف",
    "ItemImages": "صور الاصناف",
    "ItemWarehouseStock": "مخزون الاصناف في المخازن",
    "PaymentMethods": "طرق الدفع",
    "PaymentVoucherBatchPayeeLines": "خطوط دفعات سندات الدفع",
    "PaymentVoucherBillLinks": "روابط سندات الدفع والفواتير",
    "PaymentVoucherInvoices": "فواتير سندات الدفع",
    "PaymentVoucherLines": "خطوط سندات الدفع",
    "PaymentVoucherTemplateLines": "خطوط قوالب سندات الدفع",
    "PaymentVoucherTemplates": "قوالب سندات الدفع",
    "PermissionLevels": "مستويات الصلاحيات",
    "PurchaseInvoicePayments": "مدفوعات فواتير المشتريات",
    "PurchaseInvoices": "فواتير المشتريات",
    "PurchaseOrderStatusLog": "سجل حالة اوامر الشراء",
    "PurchaseReturnItems": "بنود مرتجعات المشتريات",
    "QuickAccessPreferences": "تفضيلات الوصول السريع",
    "ReceiptVoucherDirectIncomeLines": "خطوط دخل مباشر في سندات القبض",
    "ReceiptVoucherInvoiceLinks": "روابط سندات القبض والفواتير ",
    "SalesInvoiceItems": "بنود فواتير المبيعات  ",
    "SalesOrderItems": "بنود طلبات المبيعات",
    "SalesQuotationItems": "بنود عروض الاسعار",
    "SalesQuotationLines": "خطوط عروض الاسعار",
    "SalesReturnItems": "بنود مرتجعات المبيعات",
    "StockCountDetails": "تفاصيل جرد المخزون",
    "TimeRestrictions": "قيود الوقت",
    "VendorCurrencies": "عملات الموردين",
    "VendorTransactions": "حركات الموردين",
    "Transfers": "التحويلات",
    "UnitOfMeasureConversions": "وحدات القياس",
    "VendorBillItems": "بنود فاتورة الباءع",
    "Alerts": "التنبيهات",
    "PasswordPolicySettings": "اعدادت سياسات كلمات المرور",
    "TwoFactorAuthSettings": "أعدادت التحقق بخطوتين",
    




}

# هذا القاموس يترجم **جميع** أنواع الأنشطة المقترحة والمحتملة
ACTIVITY_TYPE_TRANSLATIONS = {
    # Security
    "LOGIN_SUCCESS": "نجاح تسجيل الدخول",
    "LOGIN_FAILURE": "فشل تسجيل الدخول",
    "LOGOUT": "تسجيل الخروج",
    "USER_CREATED": "إنشاء مستخدم",
    "USER_UPDATED": "تحديث مستخدم",
    "USER_DELETED": "حذف مستخدم",
    "USER_ACTIVATED": "تفعيل مستخدم",
    "USER_DEACTIVATED": "إلغاء تفعيل مستخدم",
    "ROLE_CREATED": "إنشاء دور",
    "ROLE_UPDATED": "تحديث دور",
    "ROLE_DELETED": "حذف دور",
    "USER_ROLE_ASSIGNED": "ربط مستخدم بدور",
    "USER_ROLE_REMOVED": "فك ربط مستخدم من دور",
    "ROLE_PERMISSION_ASSIGNED": "تعيين صلاحية لدور",
    "ROLE_PERMISSION_REVOKED": "إلغاء صلاحية من دور",
    "PASSWORD_CHANGED": "تغيير كلمة المرور",
    # Financials & Accounting
    "JOURNAL_CREATED": "إنشاء قيد يومية",
    "JOURNAL_POSTED": "ترحيل قيد يومية",
    "JOURNAL_CANCELLED": "إلغاء ترحيل قيد",
    "VOUCHER_CREATED": "إنشاء سند",
    "VOUCHER_POSTED": "ترحيل سند",
    "VOUCHER_CANCELLED": "إلغاء سند",
    "PERIOD_CLOSED": "إغلاق فترة محاسبية",
    "PERIOD_OPENED": "فتح فترة محاسبية",
    "BANK_RECONCILIATION_COMPLETED": "إتمام تسوية بنكية",
    "JOURNAL_ENTRY_CANCELLED": "الغاء قيد يومية",
    "JOURNAL_ENTRY_DRAFT_SAVED": "حفظ مسودة قيد يومية",
    "JOURNAL_ENTRY_POSTED": "ترحيل قيد يومية",
    "Journal Entry Posted": "ترحيل قيد يومية",
    "Payment Voucher Created": "انشاء سند دفع",
    "Payment Voucher Deleted": "حذف سند دفع",
    "RECEIPT_VOUCHER_CANCELLED": "الغاء سند قبض",
    "RECEIPT_VOUCHER_CONFIRMED": "تاكيد سند القبض",
    "RECEIPT_VOUCHER_CREATED": "انشاء سند قبض",
    "SALES_RETURN_CREATED": "انشاء مرتجع مبيعات ",
    "SO_CONFIRMED" : "امر بيع",
    "SO_CREATED": "أنشاء امر بيع",
    "INVENTORY_OPENING_BALANCE_ADDED": "إضافة رصيد افتتاحي للمخزون",
    "INVENTORY_OPENING_BALANCE_DELETED":"حذف رصيد افتتاحي للمخزون",
    "ITEM_DELETED":"حذف صنف ",
    "PO_UPDATED":"تعديل امر شراء ",
    "STOCK_ADJUSTMENT_CREATED":"أنشاء تسوية مخزن",
    "STOCK_ADJUSTMENT_DELETED":"حذف تسوية مخزن",






    # Sales & Customers
    "CUSTOMER_CREATED": "إنشاء عميل جديد",
    "CUSTOMER_UPDATED": "تحديث بيانات عميل",
    "QUOTATION_CREATED": "إنشاء عرض سعر",
    "QUOTATION_SENT": "إرسال عرض سعر",
    "INVOICE_CREATED": "إنشاء فاتورة مبيعات",
    "INVOICE_POSTED": "ترحيل فاتورة مبيعات",
    "INVOICE_CANCELLED": "إلغاء فاتورة مبيعات",
    "SALES_RETURN_APPROVED": "اعتماد مرتجع مبيعات",
    "PAYMENT_RECEIVED": "استلام دفعة من عميل",
    # Purchasing & Vendors
    "VENDOR_CREATED": "إنشاء مورد جديد",
    "VENDOR_UPDATED": "تحديث بيانات مورد",
    "PO_CREATED": "إنشاء أمر شراء",
    "PO_APPROVED": "اعتماد أمر شراء",
    "GRN_CREATED": "استلام بضاعة",
    "BILL_CREATED": "إنشاء فاتورة مورد",
    "BILL_PAID": "دفع فاتورة مورد",
    "BILL_APPROVED": "أعتماد فاتورة مورد",
    "GRN_APPROVED": " اعتماد سند استلام بضاعة",
    "PURCHASE_RETURN_APPROVED": "اعتماد مرتجع مشتريات",
    "APPROVED_BILL_EDITED": "تعديل فاتورة معتمدة",
    "GRN_CANCELLED":"ألغاء مستند استلام بضاعة",
    "GRN_UPDATED":"تعديل مستند استلام بضاعة",



    # Inventory
    "ITEM_CREATED": "إنشاء صنف جديد",
    "ITEM_UPDATED": "تحديث بيانات صنف",
    "STOCK_ADJUSTED": "تسوية كمية مخزون",
    "STOCK_COUNT_COMPLETED": "إتمام جرد مخزون",
    "STOCK_COUNT_CREATED":"أنشاء جرد مخزون",
    "STOCK_COUNT_DELETED":"حذف تسوية مخزون",
    
    "STOCK_TRANSFER_SHIPPED": "شحن تحويل مخزني",
    "STOCK_TRANSFER_RECEIVED": "استلام تحويل مخزني",
    # Settings
    "SETTINGS_UPDATED": "تحديث الإعدادات العامة",
    "CURRENCY_RATE_UPDATED": "تحديث سعر صرف عملة",

}

# هذا القاموس يترجم مفاتيح حقل التفاصيل لتكون شاملة قدر الإمكان
DETAILS_KEY_TRANSLATIONS = {
    # General
    "id": "المعرف",
    "name": "الاسم",
    "description": "الوصف",
    "reason": "السبب",
    "status": "الحالة",
    "notes": "ملاحظات",
    "amount": "المبلغ",
    "total_amount": "المبلغ الإجمالي",
    "quantity": "الكمية",
    "changed_fields": "الحقول المتغيرة",
    # User/Role
    "username": "اسم المستخدم",
    "deleted_username": "اسم المستخدم المحذوف",
    "full_name": "الاسم الكامل",
    "email": "البريد الإلكتروني",
    "user_id": "معرف المستخدم",
    "role_id": "معرف الدور",
    "permission_id": "معرف الصلاحية",
    "is_active": "حالة التفعيل",
    "password_changed": "تم تغيير كلمة المرور",
    # Modules
    "customer": "العميل",
    "customer_id": "معرف العميل",
    "vendor": "المورد",
    "vendor_id": "معرف المورد",
    "item_name": "اسم الصنف",
    "item_id": "معرف الصنف",
    "item_code": "كود الصنف",
    "invoice_number": "رقم الفاتورة",
    "invoice_id": "معرف الفاتورة",
    "po_number": "رقم أمر الشراء",
    "po_id": "معرف أمر الشراء",
    "grn_id": "معرف سند الاستلام",
    "bill_id": "معرف فاتورة المورد",
    "payment_id": "معرف الدفعة",
    "journal_id": "معرف القيد",
    "voucher_type": "نوع السند",
    "voucher_id": "معرف السند",
    "period_name": "اسم الفترة",
    "from_warehouse": "من مخزن",
    "to_warehouse": "إلى مخزن",
    "quantity_change": "تغير الكمية",
    
}

# ==============================================================================
# <<< نهاية التعديلات الشاملة >>>
# ==============================================================================


class AuditLogWidget(QWidget):
    """واجهة لعرض وتصفية سجل الأنشطة."""
    
    def __init__(self, auth_manager=None, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager or AuthManager()
        self.setWindowTitle("سجل الأنشطة (Audit Log)")
        self.layout = QVBoxLayout(self)
        self._setup_ui()
        self._apply_permissions_to_ui()
        if SessionManager.has_permission("security.auditlog.view"):
            self.load_audit_logs()

    def _setup_ui(self):
        self.filter_group = QGroupBox("تصفية السجل")
        self.filter_layout = QFormLayout(self.filter_group)
        
        self.user_filter = QComboBox()
        self.activity_type_filter = QComboBox()
        self.table_name_filter = QComboBox()
        
        self._load_users_for_filter()
        self._load_activity_types_for_filter()
        self._load_tables_for_filter()
        
        self.date_from_filter = QDateEdit(calendarPopup=True)
        self.date_from_filter.setDate(QDate.currentDate().addMonths(-1))
        
        self.date_to_filter = QDateEdit(calendarPopup=True)
        self.date_to_filter.setDate(QDate.currentDate())
        
        self.filter_layout.addRow("المستخدم:", self.user_filter)
        self.filter_layout.addRow("نوع النشاط:", self.activity_type_filter)
        self.filter_layout.addRow("الجدول:", self.table_name_filter)
        self.filter_layout.addRow("من تاريخ:", self.date_from_filter)
        self.filter_layout.addRow("إلى تاريخ:", self.date_to_filter)
        
        self.apply_filter_button = QPushButton("🔍 تطبيق التصفية")
        self.apply_filter_button.clicked.connect(self.load_audit_logs)
        self.filter_layout.addRow(self.apply_filter_button)
        
        self.layout.addWidget(self.filter_group)
        
        self.logs_table = QTableWidget()
        self.logs_table.setColumnCount(7)
        self.logs_table.setHorizontalHeaderLabels(["المعرف", "المستخدم", "نوع النشاط", "الجدول", "معرف السجل", "التفاصيل", "التاريخ والوقت"])
        self.logs_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.logs_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        
        header = self.logs_table.horizontalHeader()
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        
        self.layout.addWidget(self.logs_table)
        
        self.pagination_layout = QHBoxLayout()
        self.prev_page_button = QPushButton("السابق")
        self.prev_page_button.clicked.connect(self.load_prev_page)
        self.page_info_label = QLabel("الصفحة 1 / 1")
        self.next_page_button = QPushButton("التالي")
        self.next_page_button.clicked.connect(self.load_next_page)
        
        self.pagination_layout.addWidget(self.prev_page_button)
        self.pagination_layout.addWidget(self.page_info_label)
        self.pagination_layout.addWidget(self.next_page_button)
        
        self.layout.addLayout(self.pagination_layout)
        
        self.current_page = 1
        self.total_pages = 1

    def _apply_permissions_to_ui(self):
        can_view = SessionManager.has_permission("security.auditlog.view")
        self.setEnabled(can_view)
        if not can_view:
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض سجل الأنشطة.")

    def _load_users_for_filter(self):
        self.user_filter.clear()
        self.user_filter.addItem("جميع المستخدمين", None)
        try:
            users = self.auth_manager.get_all_users_summary()
            if users:
                for user in users:
                    self.user_filter.addItem(f"{user['username']} ({user['full_name']})", user['id'])
        except Exception as e:
            print(f"Error loading users for filter: {e}")

    def _load_activity_types_for_filter(self):
        self.activity_type_filter.clear()
        self.activity_type_filter.addItem("جميع الأنشطة", None)
        try:
            activity_types = self.auth_manager.get_distinct_audit_log_values('activity_type')
            if activity_types:
                for activity in sorted(activity_types):
                    translated_name = ACTIVITY_TYPE_TRANSLATIONS.get(activity, activity)
                    self.activity_type_filter.addItem(translated_name, activity)
        except Exception as e:
            print(f"Error loading activity types for filter: {e}")

    def _load_tables_for_filter(self):
        self.table_name_filter.clear()
        self.table_name_filter.addItem("جميع الجداول", None)
        try:
            tables = self.auth_manager.get_all_table_names()
            if tables:
                for table in sorted(tables):
                    translated_name = TABLE_NAME_TRANSLATIONS.get(table, table)
                    self.table_name_filter.addItem(translated_name, table)
        except Exception as e:
            print(f"Error loading tables for filter: {e}")

    def load_audit_logs(self):
        if not SessionManager.has_permission("security.auditlog.view"):
            return

        filters = {
            "user_id": self.user_filter.currentData(),
            "activity_type": self.activity_type_filter.currentData(),
            "table_name": self.table_name_filter.currentData(),
            "date_from": self.date_from_filter.date().toString("yyyy-MM-dd 00:00:00"),
            "date_to": self.date_to_filter.date().toString("yyyy-MM-dd 23:59:59"),
        }
        filters = {k: v for k, v in filters.items() if v is not None}
        
        try:
            result = self.auth_manager.get_audit_logs(filters, page=self.current_page)
            
            self.logs_table.setRowCount(0)
            
            # --- بداية التعديل ---
            if result and result["logs"]: # تم التعديل من .get("logs")
                logs = result["logs"]
                self.logs_table.setRowCount(len(logs))
                for row_idx, log in enumerate(logs):
                    # استخدام الأقواس المربعة [] بدلاً من .get()
                    activity_type_ar = ACTIVITY_TYPE_TRANSLATIONS.get(log["activity_type"], log["activity_type"])
                    table_name_ar = TABLE_NAME_TRANSLATIONS.get(log["table_name"], log["table_name"] or "")
                    details_str = self._format_details(log["details"])

                    self.logs_table.setItem(row_idx, 0, QTableWidgetItem(str(log["id"])))
                    self.logs_table.setItem(row_idx, 1, QTableWidgetItem(log["username"] or "غير معروف"))
                    self.logs_table.setItem(row_idx, 2, QTableWidgetItem(activity_type_ar))
                    self.logs_table.setItem(row_idx, 3, QTableWidgetItem(table_name_ar))
                    self.logs_table.setItem(row_idx, 4, QTableWidgetItem(str(log["record_id"] or "")))
                    self.logs_table.setItem(row_idx, 5, QTableWidgetItem(details_str))
                    self.logs_table.setItem(row_idx, 6, QTableWidgetItem(log["timestamp"]))

                self.total_pages = result["total_pages"]
                self.page_info_label.setText(f"الصفحة {self.current_page} / {self.total_pages}")
                self.prev_page_button.setEnabled(self.current_page > 1)
                self.next_page_button.setEnabled(self.current_page < self.total_pages)
            # --- نهاية التعديل ---
            else:
                self.total_pages = 1
                self.page_info_label.setText("الصفحة 1 / 1 (لا توجد نتائج)")
                self.prev_page_button.setEnabled(False)
                self.next_page_button.setEnabled(False)

        except Exception as e:
            print(f"Error loading audit logs: {e}")
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء تحميل السجل: {e}")

    def _format_details(self, details_json_str):
        if not details_json_str: return ""
        try:
            details_dict = json.loads(details_json_str)
            if not isinstance(details_dict, dict): return details_json_str
            
            formatted_parts = []
            for key, value in details_dict.items():
                key_ar = DETAILS_KEY_TRANSLATIONS.get(key, key)
                formatted_parts.append(f"{key_ar}: {value}")
            return "، ".join(formatted_parts)
        except json.JSONDecodeError:
            return details_json_str

    def load_prev_page(self):
        if self.current_page > 1:
            self.current_page -= 1
            self.load_audit_logs()
    
    def load_next_page(self):
        if self.current_page < self.total_pages:
            self.current_page += 1
            self.load_audit_logs()