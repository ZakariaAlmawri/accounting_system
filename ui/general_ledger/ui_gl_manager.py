# ui/general_ledger/ui_gl_manager.py

import sys
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, 
                             QPushButton, QMessageBox, QDialog, QHeaderView, 
                             QTableView, QLabel, QComboBox, QTableWidget, QTableWidgetItem)
from PyQt6.QtGui import QStandardItemModel, QStandardItem, QColor, QIcon, QFont
from PyQt6.QtCore import Qt, pyqtSignal

# --- استيراد المدراء والواجهات المطلوبة ---
from modules.general_ledger.gl_manager import GeneralLedgerManager
from modules.general_ledger.journal_manager import JournalManager
from core.auth_manager import AuthManager
from core.session_manager import SessionManager

# --- بداية الإضافة: استيراد نافذة عرض التفاصيل والأدوات اللازمة ---
from ui.general_ledger.journal_entry_widget import ViewJournalEntryDialog
# --- نهاية الإضافة ---

from ui.general_ledger.general_ledger_report_widget import GeneralLedgerReportWidget
from ui.general_ledger.trial_balance_report_widget import TrialBalanceReportWidget
from ui.general_ledger.accounting_periods_widget import AccountingPeriodsWidget


class UIGeneralLedgerManager(QWidget):
    """
    [مُرقَّى] الواجهة الرئيسية لإدارة المحاسبة العامة،
    تحتوي الآن على مستكشف قيود موحد في الشكل والوظائف.
    """
    def __init__(self, parent=None, auth_manager=None, **kwargs):
        super().__init__(parent)
        
        self.auth_manager = auth_manager or AuthManager()
        self.gl_manager = GeneralLedgerManager()
        self.journal_manager = JournalManager(gl_manager=self.gl_manager)
        self.user_id = SessionManager.get_current_user_id()
        
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        self.notebook = QTabWidget()
        main_layout.addWidget(self.notebook)
        
        self.setup_journal_explorer_tab()
        self.setup_ledger_tab()
        self.setup_trial_balance_tab()
        self.setup_periods_tab()
        
        self.setLayout(main_layout)

    def setup_journal_explorer_tab(self):
        explorer_widget = QWidget()
        explorer_layout = QVBoxLayout(explorer_widget)
        self.source_tabs = QTabWidget()
        explorer_layout.addWidget(self.source_tabs)
        
        self._create_source_tab("السندات المالية", ['PaymentVoucher', 'ReceiptVoucher'], 
                                {"الكل": None, "سندات صرف": "PaymentVoucher", "سندات قبض": "ReceiptVoucher"})
        opening_balance_filters = {
            "الكل": None,
            "أرصدة المخزون": "InventoryOpeningBalance",
            " أرصدة الصناديق والبنوك": "BankAccountOpening",
            "الأرصدة الافتتاحية للحسابات":"GLOpeningBalance",
            "قيد عكسي ": "JournalReversal"
              # افتراض وجود هذا النوع
        }
        # القائمة يجب أن تحتوي على كل الأنواع لعرضها عند اختيار "الكل"
        opening_balance_source_types = [
            'InventoryOpeningBalance',
            'BankAccountOpening',
            'GLOpeningBalance',
            'JournalReversal'
            
        ]
        self._create_source_tab("الأرصدة الافتتاحية", opening_balance_source_types, opening_balance_filters)
        # --- نهاية التعديل ---
        cash_bank_filters = {
            "الكل": None,
            "تسويات بنكية": "BankReconciliation",
            "إغلاق وردية كاشير": "CashierShift",
            "حوالات مالية": "Transfer"
        }
        cash_bank_source_types = [
            'BankReconciliation',
            'CashierShift',
            'Transfer'
        ]
        self._create_source_tab("النقدية والبنوك", cash_bank_source_types, cash_bank_filters)
        # --- نهاية التعديل ---
        sales_filters = {
            "الكل": None,
            "فواتير المبيعات (الإيرادات)": "SalesInvoice",
            "قيود تكلفة المبيعات (COGS)": "SalesInvoice_COGS",
            "مرتجعات المبيعات": "SalesReturn",
            "قيود تكلفة المردودات": "SalesReturn_COGS",
            "قيد عكسي (مخصص)": "JournalReversalsales", # الناتج عن الإلغاء
            "قيد عكسي (عام)": "JournalReversal",       # الناتج عن التعديل
            "قيد تكلفة مذكرة تسليم": "DeliveryNote_COGS"
        }
        # إضافة 'JournalReversal' إلى القائمة
        sales_source_types = [
            'SalesInvoice', 
            'SalesInvoice_COGS', 
            'SalesReturn', 
            'SalesReturn_COGS',
            'JournalReversalsales',
            'JournalReversal', # <--- تمت الإضافة هنا
            'DeliveryNote_COGS'
        ]
        self._create_source_tab("المبيعات", sales_source_types, sales_filters)
        # --- نهاية التعديل ---

        purchase_filters = {
                    "الكل": None,
                    "فواتير الموردين": "VendorBill",
                    "مرتجعات المشتريات": "PurchaseReturn",
                    "قيد استلام بضاعة ": "GRN",
                    "قيد عكسي لتعديل مستند استلام":"JournalReversal"
                   
                    
                }
                # القائمة الآن تحتوي على كل الأنواع الممكنة لعرضها عند اختيار "الكل"
        self._create_source_tab("المشتريات", ['VendorBill', 'PurchaseReturn', 'PurchaseInvoice','GRN','JournalReversal'], purchase_filters)
                # --- نهاية التعديل ---        
        self.notebook.addTab(explorer_widget, "مستكشف القيود المحاسبية")

    def _create_source_tab(self, tab_name: str, source_types: list, filters: dict = None):
        tab_content = QWidget()
        layout = QVBoxLayout(tab_content)
        
        filters_layout = QHBoxLayout()
        filters_layout.addWidget(QLabel(f"فلترة قيود {tab_name}:"))
        
        combo = QComboBox() # سيتم استخدامه للفلترة
        if filters:
            for display_text, filter_value in filters.items():
                combo.addItem(display_text, filter_value)
        else:
            combo.setVisible(False) # إخفاء الفلتر إذا لم يكن مطلوباً
            
        filters_layout.addWidget(combo)
        filters_layout.addStretch()
        
        refresh_btn = QPushButton("تحديث")
        # refresh_btn.setIcon(QIcon("assets/icons/refresh.png")) # قم بتوفير أيقونة إذا أردت
        filters_layout.addWidget(refresh_btn)
        layout.addLayout(filters_layout)
        
        # --- بداية التعديل: استخدام QTableWidget بدلاً من QTableView ---
        table_widget = QTableWidget()
        table_widget.setColumnCount(7)
        table_widget.setHorizontalHeaderLabels(['ID', 'رقم القيد', 'التاريخ', 'الإجمالي', 'الوصف', 'المصدر', 'مرحّل؟'])
        table_widget.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table_widget.setAlternatingRowColors(True)
        table_widget.hideColumn(0) # إخفاء عمود ID
        table_widget.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch) # Description column
        # --- نهاية التعديل ---
        layout.addWidget(table_widget)

        # --- ربط الإشارات ---
        refresh_btn.clicked.connect(
             lambda: self._load_data_for_tab(table_widget, source_types, combo.currentData())
        )
        if filters:
            combo.currentIndexChanged.connect(
                lambda: self._load_data_for_tab(table_widget, source_types, combo.currentData())
            )
        
        # --- بداية الإضافة: ربط حدث النقر المزدوج ---
        table_widget.itemDoubleClicked.connect(self._show_journal_details)
        # --- نهاية الإضافة ---

        self._load_data_for_tab(table_widget, source_types, combo.currentData() if filters else None)
        self.source_tabs.addTab(tab_content, tab_name)

    def _load_data_for_tab(self, table_widget: QTableWidget, base_source_types: list, specific_filter: str = None):
        table_widget.setRowCount(0)
        
        filters = {'source_document_types': [specific_filter] if specific_filter else base_source_types}
        vouchers = self.journal_manager.get_journal_entries(filters)
        
        if vouchers:
            for row_index, voucher in enumerate(vouchers):
                table_widget.insertRow(row_index)
                
                voucher_keys = voucher.keys()
                # جلب البيانات بشكل آمن
                voucher_id = voucher['id'] if 'id' in voucher_keys else ''
                journal_number = voucher['journal_number'] if 'journal_number' in voucher_keys else ''
                journal_date = voucher['journal_date'] if 'journal_date' in voucher_keys else ''
                description = voucher['description'] if 'description' in voucher_keys else ''
                is_posted = voucher['is_posted'] if 'is_posted' in voucher_keys else 0
                total = self.journal_manager.get_journal_total(voucher_id) # جلب الإجمالي

                # بناء نص المصدر
                source_type = voucher['source_document_type'] if 'source_document_type' in voucher_keys else 'N/A'
                source_id = voucher['source_document_id'] if 'source_document_id' in voucher_keys else ''
                source_text = f"{source_type} - {source_id}" if source_id else source_type

                # إنشاء خلايا الجدول
                id_item = QTableWidgetItem(str(voucher_id))
                id_item.setData(Qt.ItemDataRole.UserRole, voucher) # تخزين بيانات القيد كاملة
                
                # تعبئة الصف
                table_widget.setItem(row_index, 0, id_item)
                table_widget.setItem(row_index, 1, QTableWidgetItem(journal_number))
                table_widget.setItem(row_index, 2, QTableWidgetItem(journal_date))
                table_widget.setItem(row_index, 3, QTableWidgetItem(f"{total:,.2f}"))
                table_widget.setItem(row_index, 4, QTableWidgetItem(description))
                table_widget.setItem(row_index, 5, QTableWidgetItem(source_text))
                table_widget.setItem(row_index, 6, QTableWidgetItem("نعم" if is_posted else "مسودة"))

                # --- بداية الإضافة: تلوين الصفوف المرحلة ---
                if is_posted:
                    font = QFont()
                    font.setBold(True)
                    for col_index in range(table_widget.columnCount()):
                        item = table_widget.item(row_index, col_index)
                        if item:
                            item.setBackground(QColor("#E6F2FF")) # لون أزرق فاتح
                            item.setFont(font)
                # --- نهاية الإضافة ---
                
        table_widget.resizeColumnsToContents()

    # --- بداية الإضافة: دالة عرض تفاصيل القيد ---
    def _show_journal_details(self, item: QTableWidgetItem):
        """
        يتم استدعاؤها عند النقر المزدوج على أي قيد لعرض تفاصيله.
        """
        if not item:
            return
            
        # استرجاع بيانات القيد المخزنة في الخلية الأولى من الصف
        row = item.row()
        id_item = item.tableWidget().item(row, 0)
        voucher_data = id_item.data(Qt.ItemDataRole.UserRole)
        
        if not voucher_data:
            return

        journal_id = voucher_data['id']
        is_posted = voucher_data['is_posted']
        
        # نفتح نافذة عرض التفاصيل فقط إذا كان القيد مرحّلاً
        if is_posted:
            dialog = ViewJournalEntryDialog(journal_id=journal_id, journal_manager=self.journal_manager, parent=self)
            dialog.exec()
        else:
            QMessageBox.information(self, "قيد مسودة", "هذا القيد لا يزال مسودة. لا يمكن عرض تفاصيله من هنا.")
    # --- نهاية الإضافة ---

    def setup_ledger_tab(self):
        ledger_report_widget = GeneralLedgerReportWidget(auth_manager=self.auth_manager)
        self.notebook.addTab(ledger_report_widget, "دفتر الأستاذ")

    def setup_trial_balance_tab(self):
        trial_balance_widget = TrialBalanceReportWidget(auth_manager=self.auth_manager)
        self.notebook.addTab(trial_balance_widget, "ميزان المراجعة")

    def setup_periods_tab(self):
        periods_widget = AccountingPeriodsWidget(auth_manager=self.auth_manager)
        self.notebook.addTab(periods_widget, "الفترات المحاسبية")