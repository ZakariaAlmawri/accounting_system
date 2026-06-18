import sys
import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QLabel,
    QTableWidget, QTableWidgetItem, QMessageBox, QGroupBox, QHeaderView,
    QApplication, QTabWidget, QDateEdit, QLineEdit, QSplitter
)
from PyQt6.QtCore import Qt, pyqtSignal, QDate, QTimer, QDateTime
from PyQt6.QtGui import QFont, QColor, QPainter, QPen, QBrush, QIcon

# استيراد Managers و SessionManager و AuthManager الحقيقيين
from modules.cash_bank.cash_bank_manager import CashBankManager
from core.session_manager import SessionManager
from core.auth_manager import AuthManager

# --- عنصر واجهة رسومي جديد لعرض بطاقات الأرصدة ---
class BalanceCard(QGroupBox):
    """بطاقة عرض مخصصة لرقم مهم (مثل رصيد) مع عنوان."""
    def __init__(self, title, parent=None):
        super().__init__(title, parent)
        self.value_label = QLabel("0.00")
        self.value_label.setFont(QFont("Arial", 18, QFont.Weight.Bold))
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        layout = QVBoxLayout(self)
        layout.addWidget(self.value_label)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("""
            QGroupBox {
                border: 1px solid #d3d3d3;
                border-radius: 8px;
                margin-top: 10px;
                padding: 10px;
                background-color: #f8f9fa;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 0 3px;
            }
        """)

    def set_value(self, value):
        self.value_label.setText(f"{value:,.2f}")

    def set_color(self, color: QColor):
        self.value_label.setStyleSheet(f"color: {color.name()};")

# --- عنصر واجهة رسومي جديد لعرض مخطط دائري ---
class BalancePieChartWidget(QWidget):
    """عنصر واجهة رسومي لرسم مخطط دائري للأرصدة."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.cash_balance = 0.0
        self.bank_balance = 0.0
        self.cash_color = QColor(60, 179, 113)  # أخضر بحري
        self.bank_color = QColor(70, 130, 180)  # أزرق فولاذي

    def update_balances(self, cash, bank):
        self.cash_balance = cash
        self.bank_balance = bank
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        rect = self.rect()
        side = min(rect.width(), rect.height()) - 20
        painter.translate(rect.center().x(), rect.center().y())
        
        total = self.cash_balance + self.bank_balance
        if total == 0:
            painter.setPen(Qt.GlobalColor.gray)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "لا توجد بيانات للرسم")
            return

        cash_angle = int((self.cash_balance / total) * 360 * 16)
        bank_angle = int((self.bank_balance / total) * 360 * 16)

        # رسم قطاع النقدية
        painter.setBrush(self.cash_color)
        painter.setPen(self.cash_color.darker(120))
        painter.drawPie(-side//2, -side//2, side, side, 0, cash_angle)

        # رسم قطاع البنوك
        painter.setBrush(self.bank_color)
        painter.setPen(self.bank_color.darker(120))
        painter.drawPie(-side//2, -side//2, side, side, cash_angle, bank_angle)

class AccountBalancesWidget(QWidget):
    """واجهة عرض أرصدة النقدية والبنوك بتصميم ديناميكي ومحسن."""
    
    PERMISSION_VIEW = "cashbank.balances.view"
    
    def __init__(self, parent=None, auth_manager=None):
        super().__init__(parent)
        
        self.auth_manager = auth_manager or AuthManager()
        self.user_id = SessionManager.get_current_user_id()
        self.is_usable = True

        if self.user_id is None:
            QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
            self.is_usable = False
            return
        
        self.cash_bank_manager = CashBankManager()
        self._setup_ui()
        self._apply_permissions()
        
        if self.is_usable:
            self._connect_signals()
            self._load_balances()
            self._start_auto_refresh()

    def _setup_ui(self):
        """بناء الواجهة الرسومية بالكامل."""
        main_layout = QVBoxLayout(self)
        self.setLayout(main_layout)
        self.setWindowTitle("لوحة متابعة الأرصدة")

        # --- منطقة الفلاتر ---
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("عرض الأرصدة في تاريخ:"))
        self.date_filter = QDateEdit(QDate.currentDate())
        self.date_filter.setCalendarPopup(True)
        self.date_filter.setFixedWidth(150)
        filter_layout.addWidget(self.date_filter)
        filter_layout.addStretch()
        self.last_update_label = QLabel("آخر تحديث: --")
        self.last_update_label.setStyleSheet("color: grey;")
        filter_layout.addWidget(self.last_update_label)
        main_layout.addLayout(filter_layout)

        # --- نظام التبويبات ---
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # إنشاء وإضافة التبويبات
        self.tabs.addTab(self._create_summary_tab(), "ملخص الأرصدة (Dashboard)")
        self.tabs.addTab(self._create_detailed_tab(), "تفاصيل الحسابات")
        self.tabs.addTab(self._create_currency_tab(), "ملخص حسب العملة")
        
        self.setMinimumSize(800, 600)

    def _create_summary_tab(self):
        """إنشاء تبويب الملخص الذي يحتوي على البطاقات والرسوم البيانية."""
        summary_widget = QWidget()
        layout = QVBoxLayout(summary_widget)

        # بطاقات العرض
        cards_layout = QGridLayout()
        self.total_balance_card = BalanceCard("الرصيد الإجمالي")
        self.total_balance_card.set_color(QColor("#333"))
        self.cash_balance_card = BalanceCard("إجمالي النقدية")
        self.cash_balance_card.set_color(QColor(60, 179, 113))
        self.bank_balance_card = BalanceCard("إجمالي البنوك")
        self.bank_balance_card.set_color(QColor(70, 130, 180))
        
        cards_layout.addWidget(self.cash_balance_card, 0, 0)
        cards_layout.addWidget(self.bank_balance_card, 0, 1)
        cards_layout.addWidget(self.total_balance_card, 0, 2)
        layout.addLayout(cards_layout)
        
        # الرسوم البيانية
        self.pie_chart_widget = BalancePieChartWidget()
        # reusing the bar chart from the old implementation
        self.bar_chart_widget = BalanceChartWidget() 
        
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.pie_chart_widget)
        splitter.addWidget(self.bar_chart_widget)
        splitter.setSizes([self.width() // 2, self.width() // 2])
        layout.addWidget(splitter)
        
        return summary_widget

    def _create_detailed_tab(self):
        """إنشاء تبويب عرض الحسابات التفصيلي."""
        detailed_widget = QWidget()
        layout = QVBoxLayout(detailed_widget)

        filter_hbox = QHBoxLayout()
        filter_hbox.addWidget(QLabel("بحث عن حساب:"))
        self.account_filter_input = QLineEdit()
        self.account_filter_input.setPlaceholderText("اكتب اسم الحساب للفلترة...")
        filter_hbox.addWidget(self.account_filter_input)
        layout.addLayout(filter_hbox)

        self.detailed_table = QTableWidget()
        self.detailed_table.setColumnCount(4)
        self.detailed_table.setHorizontalHeaderLabels(["اسم الحساب", "النوع", "العملة", "الرصيد الحالي"])
        self.detailed_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.detailed_table.setAlternatingRowColors(True)
        self.detailed_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.detailed_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.detailed_table)
        
        return detailed_widget

    def _create_currency_tab(self):
        """إنشاء تبويب عرض الأرصدة مجمعة حسب العملة."""
        currency_widget = QWidget()
        layout = QVBoxLayout(currency_widget)
        self.currency_table = QTableWidget()
        self.currency_table.setColumnCount(4)
        self.currency_table.setHorizontalHeaderLabels(["العملة", "إجمالي النقدية", "إجمالي البنوك", "الرصيد الإجمالي"])
        self.currency_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.currency_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.currency_table)
        return currency_widget
        
    def _connect_signals(self):
        """ربط الإشارات (Signals) بالدوال (Slots)."""
        self.date_filter.dateChanged.connect(self._load_balances)
        if hasattr(self, 'account_filter_input'):
             self.account_filter_input.textChanged.connect(self._filter_detailed_table)

    def _apply_permissions(self):
        """تطبيق الصلاحيات على الواجهة."""
        if not self.is_usable:
            self.setEnabled(False)
            return
        
        can_view = self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW)
        if not can_view:
            self.setEnabled(False)
            QMessageBox.warning(self, "صلاحيات محدودة", "ليس لديك صلاحية لعرض هذه البيانات.")
        else:
            self.setEnabled(True)

    def _load_balances(self):
        """تحميل جميع بيانات الأرصدة من المدير وتحديث الواجهة."""
        if not self.is_usable or not self.auth_manager.user_has_permission(self.user_id, self.PERMISSION_VIEW):
            return

        as_of_date = self.date_filter.date().toString("yyyy-MM-dd")
        
        try:
            # جلب البيانات
            cash_balances = self.cash_bank_manager.get_cash_account_balances(as_of_date)
            bank_balances = self.cash_bank_manager.get_bank_account_balances(as_of_date)
            currency_summary = self.cash_bank_manager.get_balances_summary_by_currency(as_of_date)
            
            # حساب الإجماليات
            total_cash = sum(acc['balance'] for acc in cash_balances)
            total_bank = sum(acc['balance'] for acc in bank_balances)
            
            # تحديث الواجهة
            self._update_summary_tab(total_cash, total_bank)
            self._update_detailed_tab(cash_balances, bank_balances)
            self._update_currency_tab(currency_summary)

            self.last_update_label.setText(f"آخر تحديث: {QDateTime.currentDateTime().toString('hh:mm:ss')}")

        except Exception as e:
            QMessageBox.critical(self, "خطأ في التحميل", f"فشل في تحميل الأرصدة: {e}")
            print(f"Error loading balances: {e}")

    def _update_summary_tab(self, total_cash, total_bank):
        """تحديث بيانات تبويب الملخص."""
        self.cash_balance_card.set_value(total_cash)
        self.bank_balance_card.set_value(total_bank)
        self.total_balance_card.set_value(total_cash + total_bank)
        
        self.pie_chart_widget.update_balances(total_cash, total_bank)
        # Assuming the old bar chart widget is named bar_chart_widget
        if hasattr(self, 'bar_chart_widget'):
            self.bar_chart_widget.update_balances(total_cash, total_bank)

    def _update_detailed_tab(self, cash_balances, bank_balances):
        """تحديث بيانات جدول الحسابات التفصيلي."""
        self.detailed_table.setRowCount(0)
        
        all_accounts = []
        for acc in cash_balances:
            acc['type'] = 'نقدية'
            all_accounts.append(acc)
        for acc in bank_balances:
            acc['type'] = 'بنك'
            all_accounts.append(acc)
            
        self.detailed_table.setRowCount(len(all_accounts))
        for row, account in enumerate(all_accounts):
            self.detailed_table.setItem(row, 0, QTableWidgetItem(account['account_name']))
            self.detailed_table.setItem(row, 1, QTableWidgetItem(account['type']))
            self.detailed_table.setItem(row, 2, QTableWidgetItem(account['currency_code']))
            balance_item = QTableWidgetItem(f"{account.get('balance', 0.0):,.2f}")
            balance_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.detailed_table.setItem(row, 3, balance_item)
        
        self.detailed_table.resizeColumnsToContents()

    def _update_currency_tab(self, currency_summary):
        """تحديث بيانات جدول الملخص حسب العملة."""
        self.currency_table.setRowCount(0)
        self.currency_table.setRowCount(len(currency_summary))

        for row, summary in enumerate(currency_summary):
            self.currency_table.setItem(row, 0, QTableWidgetItem(summary['currency_code']))
            
            cash_item = QTableWidgetItem(f"{summary['total_cash']:,.2f}")
            cash_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.currency_table.setItem(row, 1, cash_item)

            bank_item = QTableWidgetItem(f"{summary['total_bank']:,.2f}")
            bank_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.currency_table.setItem(row, 2, bank_item)
            
            total_item = QTableWidgetItem(f"{summary['total']:,.2f}")
            total_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            total_item.setFont(QFont("Arial", 10, QFont.Weight.Bold))
            self.currency_table.setItem(row, 3, total_item)
            
    def _filter_detailed_table(self):
        """فلترة الصفوف في جدول الحسابات التفصيلي بناءً على نص البحث."""
        filter_text = self.account_filter_input.text().lower()
        for row in range(self.detailed_table.rowCount()):
            account_name = self.detailed_table.item(row, 0).text().lower()
            if filter_text in account_name:
                self.detailed_table.setRowHidden(row, False)
            else:
                self.detailed_table.setRowHidden(row, True)

    def _start_auto_refresh(self):
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(60 * 1000)  # كل دقيقة
        self.refresh_timer.timeout.connect(self._load_balances)
        self.refresh_timer.start()

    def closeEvent(self, event):
        if hasattr(self, 'refresh_timer') and self.refresh_timer.isActive():
            self.refresh_timer.stop()
        super().closeEvent(event)

# إعادة استخدام كلاس الرسم البياني الشريطي كما هو مع تعديلات بسيطة للاتساق
class BalanceChartWidget(QWidget):
    """عنصر واجهة رسومي لرسم الأعمدة للأرصدة."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.cash_balance = 0.0
        self.bank_balance = 0.0
        self.cash_color = QColor(60, 179, 113)
        self.bank_color = QColor(70, 130, 180)

    def update_balances(self, cash, bank):
        self.cash_balance = cash
        self.bank_balance = bank
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        width, height = rect.width(), rect.height()
        
        max_value = max(abs(self.cash_balance), abs(self.bank_balance), 1.0)
        axis_y = height / 2
        painter.setPen(QPen(Qt.GlobalColor.black, 1))
        painter.drawLine(10, int(axis_y), width - 10, int(axis_y))

        bar_width = min(80, (width - 60) / 4)
        spacing = (width - 2 * bar_width) / 3

        self._draw_bar(painter, spacing + bar_width / 2, axis_y, bar_width, self.cash_balance, max_value, height, self.cash_color, "النقدية")
        self._draw_bar(painter, spacing * 2 + bar_width * 1.5, axis_y, bar_width, self.bank_balance, max_value, height, self.bank_color, "البنوك")
        painter.end()
    
    def _draw_bar(self, painter, x, axis_y, width, value, max_value, height, color, label):
        bar_height = (abs(value) / max_value) * (height / 2 - 40)
        bar_y = axis_y - bar_height if value >= 0 else axis_y
        
        painter.setBrush(QBrush(color.lighter(130)))
        painter.setPen(QPen(color.darker(150), 1))
        painter.drawRect(int(x - width / 2), int(bar_y), int(width), int(bar_height))
        
        painter.setPen(Qt.GlobalColor.black)
        text_y_offset = -5 if value >= 0 else bar_height + 15
        painter.drawText(int(x - width / 2), int(bar_y + text_y_offset), int(width), 20, Qt.AlignmentFlag.AlignCenter, f"{value:,.2f}")
        painter.setPen(Qt.GlobalColor.darkBlue)
        painter.drawText(int(x - width / 2), int(axis_y + 5), int(width), 20, Qt.AlignmentFlag.AlignCenter, label)

# --- للتشغيل المستقل فقط ---
if __name__ == '__main__':
    # إعداد بيئة الاختبار
    current_file_dir = os.path.dirname(os.path.abspath(__file__))
    project_root_dir = os.path.abspath(os.path.join(current_file_dir, '..', '..'))
    if project_root_dir not in sys.path:
        sys.path.insert(0, project_root_dir)
    
    from core.database_setup_updated import set_database_path, setup_database
    db_folder = os.path.join(project_root_dir, 'database')
    os.makedirs(db_folder, exist_ok=True)
    db_path = os.path.join(db_folder, 'accounting_system.db')
    
    set_database_path(db_path)
    if not os.path.exists(db_path):
        print(f"Database not found. Running setup...")
        setup_database()
    else:
        print(f"Database found.")

    app = QApplication(sys.argv)

    # محاكاة تسجيل الدخول
    auth_manager_instance = AuthManager()
    test_user_id = 1 
    SessionManager.login(user_id=test_user_id, username="admin_test", full_name="Test Admin", roles_details=[])
    
    main_widget = AccountBalancesWidget(auth_manager=auth_manager_instance)
    main_widget.show()

    sys.exit(app.exec())