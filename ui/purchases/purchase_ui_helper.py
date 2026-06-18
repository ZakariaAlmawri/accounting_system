"""
وحدة تحسين واجهة المستخدم لوحدة المشتريات - تحسينات لتجربة المستخدم
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QDateEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QTabWidget, QTextEdit, QSpinBox, QDoubleSpinBox,
    QCheckBox, QDialog, QDialogButtonBox, QGroupBox, QSplitter, QFrame, QRadioButton,
    QFileDialog, QMainWindow, QApplication, QMenu, QToolBar, QStatusBar, QProgressBar
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal, pyqtSlot, QTimer, QSize
from PyQt6.QtGui import QFont, QIcon, QAction, QKeySequence, QColor, QPalette

import sys
import os
import datetime

class PurchaseUIHelper:
    """مساعد واجهة المستخدم لوحدة المشتريات - يوفر وظائف مساعدة لتحسين واجهة المستخدم"""
    
    @staticmethod
    def setup_table_widget(table_widget, headers, stretch_columns=None, fixed_columns=None):
        """إعداد جدول البيانات مع تحسينات لتجربة المستخدم"""
        # تعيين عدد الأعمدة وعناوينها
        table_widget.setColumnCount(len(headers))
        table_widget.setHorizontalHeaderLabels(headers)
        
        # ضبط خصائص الجدول
        table_widget.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table_widget.setAlternatingRowColors(True)
        
        # ضبط عرض الأعمدة
        header = table_widget.horizontalHeader()
        
        # تمديد الأعمدة المحددة
        if stretch_columns:
            for col in stretch_columns:
                header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        
        # تثبيت عرض الأعمدة المحددة
        if fixed_columns:
            for col, width in fixed_columns.items():
                header.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
                table_widget.setColumnWidth(col, width)
        
        # ضبط خصائص إضافية
        header.setStretchLastSection(True)
        table_widget.verticalHeader().setVisible(False)
        
        return table_widget
    
    @staticmethod
    def setup_form_layout(form_layout, label_width=None):
        """إعداد تخطيط النموذج مع تحسينات لتجربة المستخدم"""
        # ضبط محاذاة التسميات
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        
        # ضبط عرض التسميات
        if label_width:
            for i in range(form_layout.rowCount()):
                label_item = form_layout.itemAt(i, QFormLayout.ItemRole.LabelRole)
                if label_item:
                    label_widget = label_item.widget()
                    if label_widget:
                        label_widget.setMinimumWidth(label_width)
                        label_widget.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        
        return form_layout
    
    @staticmethod
    def setup_date_edit(date_edit, default_date=None):
        """إعداد حقل التاريخ مع تحسينات لتجربة المستخدم"""
        # تمكين منبثق التقويم
        date_edit.setCalendarPopup(True)
        
        # تعيين التاريخ الافتراضي
        if default_date:
            date_edit.setDate(default_date)
        else:
            date_edit.setDate(QDate.currentDate())
        
        # ضبط تنسيق التاريخ
        date_edit.setDisplayFormat("yyyy-MM-dd")
        
        return date_edit
    
    @staticmethod
    def setup_combo_box(combo_box, items=None, default_index=0):
        """إعداد القائمة المنسدلة مع تحسينات لتجربة المستخدم"""
        # إضافة العناصر
        if items:
            for item_text, item_data in items:
                combo_box.addItem(item_text, item_data)
        
        # تعيين العنصر الافتراضي
        if combo_box.count() > default_index:
            combo_box.setCurrentIndex(default_index)
        
        return combo_box
    
    @staticmethod
    def setup_number_input(spin_box, min_value=0, max_value=999999, default_value=0, decimals=2, step=1):
        """إعداد حقل الإدخال الرقمي مع تحسينات لتجربة المستخدم"""
        # ضبط النطاق
        spin_box.setMinimum(min_value)
        spin_box.setMaximum(max_value)
        
        # تعيين القيمة الافتراضية
        spin_box.setValue(default_value)
        
        # ضبط خطوة التغيير
        spin_box.setSingleStep(step)
        
        # ضبط عدد المنازل العشرية (للأرقام العشرية فقط)
        if isinstance(spin_box, QDoubleSpinBox):
            spin_box.setDecimals(decimals)
        
        return spin_box
    
    @staticmethod
    def create_action(parent, text, slot=None, shortcut=None, icon=None, tip=None, checkable=False):
        """إنشاء إجراء مع تحسينات لتجربة المستخدم"""
        action = QAction(text, parent)
        
        if icon:
            action.setIcon(QIcon(icon))
        
        if shortcut:
            action.setShortcut(shortcut)
        
        if tip:
            action.setToolTip(tip)
            action.setStatusTip(tip)
        
        if slot:
            action.triggered.connect(slot)
        
        if checkable:
            action.setCheckable(True)
        
        return action
    
    @staticmethod
    def create_toolbar(parent, name, actions=None):
        """إنشاء شريط أدوات مع تحسينات لتجربة المستخدم"""
        toolbar = QToolBar(name, parent)
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(16, 16))
        
        if actions:
            for action in actions:
                if action is None:
                    toolbar.addSeparator()
                else:
                    toolbar.addAction(action)
        
        return toolbar
    
    @staticmethod
    def create_status_bar(parent, message=None):
        """إنشاء شريط الحالة مع تحسينات لتجربة المستخدم"""
        status_bar = QStatusBar(parent)
        
        if message:
            status_bar.showMessage(message)
        
        return status_bar
    
    @staticmethod
    def show_info_message(parent, title, message):
        """عرض رسالة معلومات مع تحسينات لتجربة المستخدم"""
        QMessageBox.information(parent, title, message)
    
    @staticmethod
    def show_warning_message(parent, title, message):
        """عرض رسالة تحذير مع تحسينات لتجربة المستخدم"""
        QMessageBox.warning(parent, title, message)
    
    @staticmethod
    def show_error_message(parent, title, message):
        """عرض رسالة خطأ مع تحسينات لتجربة المستخدم"""
        QMessageBox.critical(parent, title, message)
    
    @staticmethod
    def show_confirmation_message(parent, title, message):
        """عرض رسالة تأكيد مع تحسينات لتجربة المستخدم"""
        return QMessageBox.question(parent, title, message, 
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, 
                                   QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes
    
    @staticmethod
    def apply_stylesheet(widget):
        """تطبيق ورقة أنماط على الواجهة لتحسين المظهر"""
        stylesheet = """
        QMainWindow, QDialog {
            background-color: #f5f5f5;
        }
        
        QTabWidget::pane {
            border: 1px solid #cccccc;
            background-color: #ffffff;
        }
        
        QTabBar::tab {
            background-color: #e0e0e0;
            border: 1px solid #cccccc;
            padding: 6px 12px;
            margin-right: 2px;
        }
        
        QTabBar::tab:selected {
            background-color: #ffffff;
            border-bottom-color: #ffffff;
        }
        
        QTableWidget {
            gridline-color: #d0d0d0;
            selection-background-color: #e0f0ff;
        }
        
        QTableWidget::item:alternate {
            background-color: #f9f9f9;
        }
        
        QHeaderView::section {
            background-color: #e0e0e0;
            padding: 4px;
            border: 1px solid #cccccc;
            font-weight: bold;
        }
        
        QPushButton {
            background-color: #f0f0f0;
            border: 1px solid #cccccc;
            padding: 5px 10px;
            border-radius: 3px;
        }
        
        QPushButton:hover {
            background-color: #e0e0e0;
        }
        
        QPushButton:pressed {
            background-color: #d0d0d0;
        }
        
        QLineEdit, QDateEdit, QComboBox, QSpinBox, QDoubleSpinBox {
            border: 1px solid #cccccc;
            padding: 4px;
            border-radius: 3px;
            background-color: #ffffff;
        }
        
        QGroupBox {
            border: 1px solid #cccccc;
            border-radius: 3px;
            margin-top: 10px;
            font-weight: bold;
        }
        
        QGroupBox::title {
            subcontrol-origin: margin;
            subcontrol-position: top center;
            padding: 0 5px;
        }
        """
        
        widget.setStyleSheet(stylesheet)
        
        return widget


class PurchaseShortcutsDialog(QDialog):
    """حوار اختصارات لوحة المفاتيح لوحدة المشتريات"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("اختصارات لوحة المفاتيح")
        self.setMinimumWidth(500)
        self.init_ui()
        
        # تطبيق ورقة الأنماط
        PurchaseUIHelper.apply_stylesheet(self)
    
    def init_ui(self):
        """تهيئة واجهة المستخدم"""
        layout = QVBoxLayout(self)
        
        # عنوان الحوار
        title_label = QLabel("اختصارات لوحة المفاتيح لوحدة المشتريات")
        title_font = title_label.font()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        
        # جدول الاختصارات
        shortcuts_table = QTableWidget()
        shortcuts_table.setColumnCount(2)
        shortcuts_table.setHorizontalHeaderLabels(["الاختصار", "الوظيفة"])
        
        # إضافة الاختصارات
        shortcuts = [
            ("Ctrl+N", "إنشاء جديد"),
            ("Ctrl+O", "فتح"),
            ("Ctrl+S", "حفظ"),
            ("Ctrl+P", "طباعة"),
            ("Ctrl+F", "بحث"),
            ("F5", "تحديث"),
            ("Ctrl+Z", "تراجع"),
            ("Ctrl+Y", "إعادة"),
            ("Ctrl+X", "قص"),
            ("Ctrl+C", "نسخ"),
            ("Ctrl+V", "لصق"),
            ("Delete", "حذف"),
            ("Ctrl+A", "تحديد الكل"),
            ("Ctrl+1", "أوامر الشراء"),
            ("Ctrl+2", "استلام البضاعة"),
            ("Ctrl+3", "فواتير الموردين"),
            ("Ctrl+4", "مرتجعات المشتريات"),
            ("Ctrl+5", "الفواتير المباشرة"),
            ("Ctrl+6", "التقارير والتحليلات"),
            ("F1", "المساعدة"),
            ("Esc", "إغلاق/إلغاء")
        ]
        
        shortcuts_table.setRowCount(len(shortcuts))
        
        for row, (shortcut, function) in enumerate(shortcuts):
            shortcuts_table.setItem(row, 0, QTableWidgetItem(shortcut))
            shortcuts_table.setItem(row, 1, QTableWidgetItem(function))
        
        # ضبط خصائص الجدول
        shortcuts_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        shortcuts_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        shortcuts_table.setColumnWidth(0, 100)
        shortcuts_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        shortcuts_table.setAlternatingRowColors(True)
        
        layout.addWidget(shortcuts_table)
        
        # أزرار الحوار
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class PurchaseHelpDialog(QDialog):
    """حوار المساعدة لوحدة المشتريات"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("المساعدة")
        self.setMinimumSize(700, 500)
        self.init_ui()
        
        # تطبيق ورقة الأنماط
        PurchaseUIHelper.apply_stylesheet(self)
    
    def init_ui(self):
        """تهيئة واجهة المستخدم"""
        layout = QVBoxLayout(self)
        
        # عنوان الحوار
        title_label = QLabel("دليل استخدام وحدة المشتريات")
        title_font = title_label.font()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        
        # تبويبات المساعدة
        tab_widget = QTabWidget()
        
        # تبويب نظرة عامة
        overview_tab = QWidget()
        overview_layout = QVBoxLayout(overview_tab)
        
        overview_text = QTextEdit()
        overview_text.setReadOnly(True)
        overview_text.setHtml("""
        <h2>نظرة عامة على وحدة المشتريات</h2>
        <p>وحدة المشتريات هي جزء أساسي من النظام المحاسبي، وتتيح إدارة عمليات الشراء بالكامل، بدءاً من إنشاء أوامر الشراء وحتى استلام البضاعة وتسجيل فواتير الموردين ومرتجعات المشتريات.</p>
        
        <h3>المكونات الرئيسية لوحدة المشتريات:</h3>
        <ul>
            <li><b>أوامر الشراء:</b> إنشاء وإدارة طلبات الشراء للموردين.</li>
            <li><b>استلام البضاعة:</b> تسجيل استلام البضائع من الموردين وربطها بأوامر الشراء.</li>
            <li><b>فواتير الموردين:</b> تسجيل فواتير الموردين وربطها بمستندات الاستلام أو أوامر الشراء.</li>
            <li><b>مرتجعات المشتريات:</b> إدارة إرجاع البضائع للموردين وإنشاء إشعارات الخصم.</li>
            <li><b>الفواتير المباشرة:</b> تسجيل فواتير الشراء المباشرة دون الحاجة إلى أوامر شراء مسبقة.</li>
            <li><b>التقارير والتحليلات:</b> عرض وتحليل بيانات المشتريات بطرق مختلفة.</li>
        </ul>
        
        <h3>تكامل وحدة المشتريات مع الوحدات الأخرى:</h3>
        <ul>
            <li><b>المخزون:</b> تحديث أرصدة المخزون تلقائياً عند استلام البضاعة أو إرجاعها.</li>
            <li><b>المحاسبة:</b> إنشاء القيود المحاسبية تلقائياً عند اعتماد فواتير الموردين أو إشعارات الخصم.</li>
            <li><b>الموردين:</b> تحديث أرصدة الموردين تلقائياً عند اعتماد الفواتير أو إشعارات الخصم.</li>
        </ul>
        """)
        
        overview_layout.addWidget(overview_text)
        tab_widget.addTab(overview_tab, "نظرة عامة")
        
        # تبويب أوامر الشراء
        po_tab = QWidget()
        po_layout = QVBoxLayout(po_tab)
        
        po_text = QTextEdit()
        po_text.setReadOnly(True)
        po_text.setHtml("""
        <h2>أوامر الشراء</h2>
        <p>أوامر الشراء هي مستندات تستخدم لطلب البضائع من الموردين، وتحدد الأصناف والكميات والأسعار المتفق عليها.</p>
        
        <h3>خطوات إنشاء أمر شراء:</h3>
        <ol>
            <li>انتقل إلى قائمة "المشتريات" واختر "أوامر الشراء".</li>
            <li>انقر على زر "جديد" لإنشاء أمر شراء جديد.</li>
            <li>أدخل بيانات رأس أمر الشراء (التاريخ، المورد، المخزن، إلخ).</li>
            <li>أضف بنود أمر الشراء (الأصناف، الكميات، الأسعار).</li>
            <li>احفظ أمر الشراء كمسودة أو اعتمده مباشرة.</li>
        </ol>
        
        <h3>حالات أمر الشراء:</h3>
        <ul>
            <li><b>مسودة:</b> أمر شراء قيد الإعداد، يمكن تعديله أو حذفه.</li>
            <li><b>معتمد:</b> أمر شراء تم اعتماده وإرساله للمورد، لا يمكن تعديله.</li>
            <li><b>ملغي:</b> أمر شراء تم إلغاؤه، لا يمكن استخدامه.</li>
        </ul>
        
        <h3>حالات استلام أمر الشراء:</h3>
        <ul>
            <li><b>غير مستلم:</b> لم يتم استلام أي بضاعة من أمر الشراء.</li>
            <li><b>مستلم جزئياً:</b> تم استلام جزء من البضاعة المطلوبة.</li>
            <li><b>مستلم بالكامل:</b> تم استلام جميع البضاعة المطلوبة.</li>
        </ul>
        
        <h3>حالات فوترة أمر الشراء:</h3>
        <ul>
            <li><b>غير مفوتر:</b> لم يتم إنشاء فواتير للبضاعة المستلمة.</li>
            <li><b>مفوتر جزئياً:</b> تم إنشاء فواتير لجزء من البضاعة المستلمة.</li>
            <li><b>مفوتر بالكامل:</b> تم إنشاء فواتير لجميع البضاعة المستلمة.</li>
        </ul>
        """)
        
        po_layout.addWidget(po_text)
        tab_widget.addTab(po_tab, "أوامر الشراء")
        
        # تبويب استلام البضاعة
        grn_tab = QWidget()
        grn_layout = QVBoxLayout(grn_tab)
        
        grn_text = QTextEdit()
        grn_text.setReadOnly(True)
        grn_text.setHtml("""
        <h2>استلام البضاعة</h2>
        <p>مستندات استلام البضاعة تستخدم لتسجيل استلام البضائع من الموردين، ويمكن ربطها بأوامر الشراء.</p>
        
        <h3>خطوات إنشاء مستند استلام:</h3>
        <ol>
            <li>انتقل إلى قائمة "المشتريات" واختر "استلام البضاعة".</li>
            <li>انقر على زر "جديد" لإنشاء مستند استلام جديد.</li>
            <li>اختر المورد والمخزن وأدخل بيانات رأس المستند.</li>
            <li>اختر أمر الشراء المرتبط (اختياري) لاستيراد بنوده تلقائياً.</li>
            <li>أدخل الكميات المستلمة لكل صنف.</li>
            <li>احفظ المستند كمسودة أو اعتمده مباشرة.</li>
        </ol>
        
        <h3>حالات مستند الاستلام:</h3>
        <ul>
            <li><b>مسودة:</b> مستند قيد الإعداد، يمكن تعديله أو حذفه.</li>
            <li><b>معتمد:</b> مستند تم اعتماده، لا يمكن تعديله، ويتم تحديث أرصدة المخزون.</li>
            <li><b>ملغي:</b> مستند تم إلغاؤه، لا يمكن استخدامه.</li>
        </ul>
        
        <h3>تأثير اعتماد مستند الاستلام:</h3>
        <ul>
            <li>زيادة أرصدة المخزون للأصناف المستلمة.</li>
            <li>تحديث حالة استلام أمر الشراء المرتبط.</li>
            <li>إتاحة إنشاء فواتير موردين مرتبطة بمستند الاستلام.</li>
        </ul>
        """)
        
        grn_layout.addWidget(grn_text)
        tab_widget.addTab(grn_tab, "استلام البضاعة")
        
        # تبويب فواتير الموردين
        bill_tab = QWidget()
        bill_layout = QVBoxLayout(bill_tab)
        
        bill_text = QTextEdit()
        bill_text.setReadOnly(True)
        bill_text.setHtml("""
        <h2>فواتير الموردين</h2>
        <p>فواتير الموردين تستخدم لتسجيل المبالغ المستحقة للموردين مقابل البضائع المستلمة، ويمكن ربطها بمستندات الاستلام أو أوامر الشراء.</p>
        
        <h3>خطوات إنشاء فاتورة مورد:</h3>
        <ol>
            <li>انتقل إلى قائمة "المشتريات" واختر "فواتير الموردين".</li>
            <li>انقر على زر "جديد" لإنشاء فاتورة جديدة.</li>
            <li>اختر المورد وأدخل بيانات رأس الفاتورة.</li>
            <li>اختر مستند الاستلام أو أمر الشراء المرتبط (اختياري) لاستيراد بنوده تلقائياً.</li>
            <li>أدخل الكميات والأسعار لكل صنف.</li>
            <li>احفظ الفاتورة كمسودة أو اعتمدها مباشرة.</li>
        </ol>
        
        <h3>حالات فاتورة المورد:</h3>
        <ul>
            <li><b>مسودة:</b> فاتورة قيد الإعداد، يمكن تعديلها أو حذفها.</li>
            <li><b>معتمدة:</b> فاتورة تم اعتمادها، لا يمكن تعديلها، ويتم إنشاء القيود المحاسبية وتحديث رصيد المورد.</li>
            <li><b>ملغاة:</b> فاتورة تم إلغاؤها، لا يمكن استخدامها.</li>
        </ul>
        
        <h3>تأثير اعتماد فاتورة المورد:</h3>
        <ul>
            <li>إنشاء قيد محاسبي لتسجيل المبلغ المستحق للمورد.</li>
            <li>زيادة رصيد المورد بقيمة الفاتورة.</li>
            <li>تحديث حالة فوترة أمر الشراء أو مستند الاستلام المرتبط.</li>
        </ul>
        """)
        
        bill_layout.addWidget(bill_text)
        tab_widget.addTab(bill_tab, "فواتير الموردين")
        
        # تبويب مرتجعات المشتريات
        return_tab = QWidget()
        return_layout = QVBoxLayout(return_tab)
        
        return_text = QTextEdit()
        return_text.setReadOnly(True)
        return_text.setHtml("""
        <h2>مرتجعات المشتريات</h2>
        <p>مرتجعات المشتريات تستخدم لتسجيل إرجاع البضائع للموردين، وإنشاء إشعارات الخصم المرتبطة بها.</p>
        
        <h3>خطوات إنشاء مرتجع مشتريات:</h3>
        <ol>
            <li>انتقل إلى قائمة "المشتريات" واختر "مرتجعات المشتريات".</li>
            <li>انقر على زر "جديد" لإنشاء مرتجع جديد.</li>
            <li>اختر المورد والمخزن وأدخل بيانات رأس المرتجع.</li>
            <li>اختر مستند الاستلام أو فاتورة المورد المرتبطة (اختياري) لاستيراد بنودها تلقائياً.</li>
            <li>أدخل الكميات المرتجعة والأسعار لكل صنف.</li>
            <li>احفظ المرتجع كمسودة أو اعتمده مباشرة.</li>
        </ol>
        
        <h3>حالات مرتجع المشتريات:</h3>
        <ul>
            <li><b>مسودة:</b> مرتجع قيد الإعداد، يمكن تعديله أو حذفه.</li>
            <li><b>معتمد:</b> مرتجع تم اعتماده، لا يمكن تعديله، ويتم تحديث أرصدة المخزون والمورد.</li>
            <li><b>ملغي:</b> مرتجع تم إلغاؤه، لا يمكن استخدامه.</li>
        </ul>
        
        <h3>تأثير اعتماد مرتجع المشتريات:</h3>
        <ul>
            <li>تخفيض أرصدة المخزون للأصناف المرتجعة.</li>
            <li>إنشاء إشعار خصم للمورد.</li>
            <li>إنشاء قيد محاسبي لتسجيل تخفيض المبلغ المستحق للمورد.</li>
            <li>تخفيض رصيد المورد بقيمة المرتجع.</li>
        </ul>
        """)
        
        return_layout.addWidget(return_text)
        tab_widget.addTab(return_tab, "مرتجعات المشتريات")
        
        # تبويب الفواتير المباشرة
        direct_tab = QWidget()
        direct_layout = QVBoxLayout(direct_tab)
        
        direct_text = QTextEdit()
        direct_text.setReadOnly(True)
        direct_text.setHtml("""
        <h2>الفواتير المباشرة</h2>
        <p>الفواتير المباشرة تستخدم لتسجيل عمليات الشراء المباشرة دون الحاجة إلى أوامر شراء أو مستندات استلام مسبقة.</p>
        
        <h3>خطوات إنشاء فاتورة مباشرة:</h3>
        <ol>
            <li>انتقل إلى قائمة "المشتريات" واختر "الفواتير المباشرة".</li>
            <li>انقر على زر "جديد" لإنشاء فاتورة مباشرة جديدة.</li>
            <li>اختر المورد والمخزن وأدخل بيانات رأس الفاتورة.</li>
            <li>أضف بنود الفاتورة (الأصناف، الكميات، الأسعار).</li>
            <li>احفظ الفاتورة كمسودة أو اعتمدها مباشرة.</li>
        </ol>
        
        <h3>حالات الفاتورة المباشرة:</h3>
        <ul>
            <li><b>مسودة:</b> فاتورة قيد الإعداد، يمكن تعديلها أو حذفها.</li>
            <li><b>معتمدة:</b> فاتورة تم اعتمادها، لا يمكن تعديلها، ويتم تحديث أرصدة المخزون والمورد.</li>
            <li><b>ملغاة:</b> فاتورة تم إلغاؤها، لا يمكن استخدامها.</li>
        </ul>
        
        <h3>تأثير اعتماد الفاتورة المباشرة:</h3>
        <ul>
            <li>زيادة أرصدة المخزون للأصناف المشتراة.</li>
            <li>إنشاء قيد محاسبي لتسجيل المبلغ المستحق للمورد.</li>
            <li>زيادة رصيد المورد بقيمة الفاتورة.</li>
        </ul>
        """)
        
        direct_layout.addWidget(direct_text)
        tab_widget.addTab(direct_tab, "الفواتير المباشرة")
        
        # تبويب التقارير والتحليلات
        reports_tab = QWidget()
        reports_layout = QVBoxLayout(reports_tab)
        
        reports_text = QTextEdit()
        reports_text.setReadOnly(True)
        reports_text.setHtml("""
        <h2>التقارير والتحليلات</h2>
        <p>تقارير وتحليلات المشتريات تتيح عرض وتحليل بيانات المشتريات بطرق مختلفة، وتوفر معلومات قيمة لاتخاذ القرارات.</p>
        
        <h3>أنواع التقارير المتاحة:</h3>
        <ul>
            <li><b>تقرير أوامر الشراء:</b> عرض أوامر الشراء وحالاتها وإجمالياتها.</li>
            <li><b>تقرير استلام البضاعة:</b> عرض مستندات الاستلام وحالاتها وإجمالياتها.</li>
            <li><b>تقرير فواتير الموردين:</b> عرض فواتير الموردين وحالاتها وإجمالياتها.</li>
            <li><b>تقرير مرتجعات المشتريات:</b> عرض مرتجعات المشتريات وحالاتها وإجمالياتها.</li>
        </ul>
        
        <h3>أنواع التحليلات المتاحة:</h3>
        <ul>
            <li><b>تحليل المشتريات حسب المورد:</b> عرض إجمالي المشتريات من كل مورد.</li>
            <li><b>تحليل المشتريات حسب الصنف:</b> عرض إجمالي المشتريات من كل صنف.</li>
            <li><b>تحليل المشتريات حسب الشهر:</b> عرض إجمالي المشتريات في كل شهر.</li>
        </ul>
        
        <h3>خيارات التصفية المتاحة:</h3>
        <ul>
            <li><b>الفترة الزمنية:</b> تحديد فترة زمنية محددة للتقارير والتحليلات.</li>
            <li><b>المورد:</b> تصفية البيانات حسب مورد محدد.</li>
            <li><b>المخزن:</b> تصفية البيانات حسب مخزن محدد.</li>
            <li><b>الصنف:</b> تصفية البيانات حسب صنف محدد.</li>
            <li><b>الحالة:</b> تصفية البيانات حسب حالة محددة.</li>
        </ul>
        
        <h3>خيارات التصدير المتاحة:</h3>
        <ul>
            <li><b>تصدير إلى CSV:</b> تصدير بيانات التقارير إلى ملف CSV.</li>
            <li><b>تصدير إلى PNG:</b> تصدير الرسوم البيانية إلى ملف PNG.</li>
            <li><b>طباعة:</b> طباعة التقارير والتحليلات.</li>
        </ul>
        """)
        
        reports_layout.addWidget(reports_text)
        tab_widget.addTab(reports_tab, "التقارير والتحليلات")
        
        layout.addWidget(tab_widget)
        
        # أزرار الحوار
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class PurchaseAboutDialog(QDialog):
    """حوار حول وحدة المشتريات"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("حول وحدة المشتريات")
        self.setFixedSize(500, 300)
        self.init_ui()
        
        # تطبيق ورقة الأنماط
        PurchaseUIHelper.apply_stylesheet(self)
    
    def init_ui(self):
        """تهيئة واجهة المستخدم"""
        layout = QVBoxLayout(self)
        
        # عنوان الحوار
        title_label = QLabel("وحدة المشتريات")
        title_font = title_label.font()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        
        # وصف الوحدة
        description_label = QLabel("وحدة متكاملة لإدارة عمليات المشتريات في النظام المحاسبي")
        description_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(description_label)
        
        # معلومات الإصدار
        version_layout = QHBoxLayout()
        version_label = QLabel("الإصدار:")
        version_value = QLabel("1.0.0")
        version_value.setStyleSheet("font-weight: bold;")
        version_layout.addWidget(version_label)
        version_layout.addWidget(version_value)
        version_layout.addStretch()
        layout.addLayout(version_layout)
        
        # تاريخ الإصدار
        release_layout = QHBoxLayout()
        release_label = QLabel("تاريخ الإصدار:")
        release_value = QLabel(datetime.datetime.now().strftime("%Y-%m-%d"))
        release_value.setStyleSheet("font-weight: bold;")
        release_layout.addWidget(release_label)
        release_layout.addWidget(release_value)
        release_layout.addStretch()
        layout.addLayout(release_layout)
        
        # المطور
        developer_layout = QHBoxLayout()
        developer_label = QLabel("المطور:")
        developer_value = QLabel("فريق تطوير النظام المحاسبي")
        developer_value.setStyleSheet("font-weight: bold;")
        developer_layout.addWidget(developer_label)
        developer_layout.addWidget(developer_value)
        developer_layout.addStretch()
        layout.addLayout(developer_layout)
        
        # وصف مفصل
        details_text = QTextEdit()
        details_text.setReadOnly(True)
        details_text.setHtml("""
        <p>وحدة المشتريات هي جزء أساسي من النظام المحاسبي، وتتيح إدارة عمليات الشراء بالكامل، بدءاً من إنشاء أوامر الشراء وحتى استلام البضاعة وتسجيل فواتير الموردين ومرتجعات المشتريات.</p>
        
        <p>تتكامل وحدة المشتريات مع وحدات النظام الأخرى، مثل المخزون والمحاسبة والموردين، لتوفير حل شامل لإدارة عمليات المشتريات.</p>
        
        <p>تتميز وحدة المشتريات بواجهة مستخدم سهلة الاستخدام، وتقارير وتحليلات متقدمة، وإمكانيات تصدير وطباعة متنوعة.</p>
        """)
        layout.addWidget(details_text)
        
        # أزرار الحوار
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class PurchaseMainWindow(QMainWindow):
    """النافذة الرئيسية لوحدة المشتريات"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("وحدة المشتريات")
        self.setMinimumSize(800, 650)
        self.init_ui()
        
        # تطبيق ورقة الأنماط
        PurchaseUIHelper.apply_stylesheet(self)
    
    def init_ui(self):
        """تهيئة واجهة المستخدم"""
        # إنشاء الإجراءات
        self.create_actions()
        
        # إنشاء القوائم
        self.create_menus()
        
        # إنشاء شريط الأدوات
        self.create_toolbars()
        
        # إنشاء شريط الحالة
        self.status_bar = PurchaseUIHelper.create_status_bar(self, "جاهز")
        self.setStatusBar(self.status_bar)
        
        # إنشاء التبويبات الرئيسية
        self.tab_widget = QTabWidget()
        self.setCentralWidget(self.tab_widget)
        
        # إضافة التبويبات
        self.add_tabs()
    
    def create_actions(self):
        """إنشاء الإجراءات"""
        # إجراءات القائمة الرئيسية
        self.new_action = PurchaseUIHelper.create_action(
            self, "جديد", self.on_new, QKeySequence.StandardKey.New, None, "إنشاء مستند جديد"
        )
        
        self.open_action = PurchaseUIHelper.create_action(
            self, "فتح", self.on_open, QKeySequence.StandardKey.Open, None, "فتح مستند موجود"
        )
        
        self.save_action = PurchaseUIHelper.create_action(
            self, "حفظ", self.on_save, QKeySequence.StandardKey.Save, None, "حفظ المستند الحالي"
        )
        
        self.print_action = PurchaseUIHelper.create_action(
            self, "طباعة", self.on_print, QKeySequence.StandardKey.Print, None, "طباعة المستند الحالي"
        )
        
        self.exit_action = PurchaseUIHelper.create_action(
            self, "خروج", self.close, QKeySequence("Alt+F4"), None, "الخروج من البرنامج"
        )
        
        # إجراءات قائمة التحرير
        self.undo_action = PurchaseUIHelper.create_action(
            self, "تراجع", self.on_undo, QKeySequence.StandardKey.Undo, None, "التراجع عن آخر عملية"
        )
        
        self.redo_action = PurchaseUIHelper.create_action(
            self, "إعادة", self.on_redo, QKeySequence.StandardKey.Redo, None, "إعادة آخر عملية تم التراجع عنها"
        )
        
        self.cut_action = PurchaseUIHelper.create_action(
            self, "قص", self.on_cut, QKeySequence.StandardKey.Cut, None, "قص النص المحدد"
        )
        
        self.copy_action = PurchaseUIHelper.create_action(
            self, "نسخ", self.on_copy, QKeySequence.StandardKey.Copy, None, "نسخ النص المحدد"
        )
        
        self.paste_action = PurchaseUIHelper.create_action(
            self, "لصق", self.on_paste, QKeySequence.StandardKey.Paste, None, "لصق النص من الحافظة"
        )
        
        self.delete_action = PurchaseUIHelper.create_action(
            self, "حذف", self.on_delete, QKeySequence.StandardKey.Delete, None, "حذف العنصر المحدد"
        )
        
        self.select_all_action = PurchaseUIHelper.create_action(
            self, "تحديد الكل", self.on_select_all, QKeySequence.StandardKey.SelectAll, None, "تحديد كل العناصر"
        )
        
        # إجراءات قائمة العرض
        self.refresh_action = PurchaseUIHelper.create_action(
            self, "تحديث", self.on_refresh, QKeySequence("F5"), None, "تحديث البيانات"
        )
        
        # إجراءات قائمة المشتريات
        self.purchase_order_action = PurchaseUIHelper.create_action(
            self, "أوامر الشراء", self.on_purchase_order, QKeySequence("Ctrl+1"), None, "إدارة أوامر الشراء"
        )
        
        self.goods_receipt_action = PurchaseUIHelper.create_action(
            self, "استلام البضاعة", self.on_goods_receipt, QKeySequence("Ctrl+2"), None, "إدارة استلام البضاعة"
        )
        
        self.vendor_bill_action = PurchaseUIHelper.create_action(
            self, "فواتير الموردين", self.on_vendor_bill, QKeySequence("Ctrl+3"), None, "إدارة فواتير الموردين"
        )
        
        self.purchase_return_action = PurchaseUIHelper.create_action(
            self, "مرتجعات المشتريات", self.on_purchase_return, QKeySequence("Ctrl+4"), None, "إدارة مرتجعات المشتريات"
        )
        
        self.direct_purchase_action = PurchaseUIHelper.create_action(
            self, "الفواتير المباشرة", self.on_direct_purchase, QKeySequence("Ctrl+5"), None, "إدارة الفواتير المباشرة"
        )
        
        self.purchase_report_action = PurchaseUIHelper.create_action(
            self, "التقارير والتحليلات", self.on_purchase_report, QKeySequence("Ctrl+6"), None, "عرض تقارير وتحليلات المشتريات"
        )
        
        # إجراءات قائمة المساعدة
        self.help_action = PurchaseUIHelper.create_action(
            self, "المساعدة", self.on_help, QKeySequence("F1"), None, "عرض المساعدة"
        )
        
        self.shortcuts_action = PurchaseUIHelper.create_action(
            self, "اختصارات لوحة المفاتيح", self.on_shortcuts, None, None, "عرض اختصارات لوحة المفاتيح"
        )
        
        self.about_action = PurchaseUIHelper.create_action(
            self, "حول", self.on_about, None, None, "معلومات عن البرنامج"
        )
    
    def create_menus(self):
        """إنشاء القوائم"""
        # القائمة الرئيسية
        self.file_menu = self.menuBar().addMenu("ملف")
        self.file_menu.addAction(self.new_action)
        self.file_menu.addAction(self.open_action)
        self.file_menu.addAction(self.save_action)
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.print_action)
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.exit_action)
        
        # قائمة التحرير
        self.edit_menu = self.menuBar().addMenu("تحرير")
        self.edit_menu.addAction(self.undo_action)
        self.edit_menu.addAction(self.redo_action)
        self.edit_menu.addSeparator()
        self.edit_menu.addAction(self.cut_action)
        self.edit_menu.addAction(self.copy_action)
        self.edit_menu.addAction(self.paste_action)
        self.edit_menu.addAction(self.delete_action)
        self.edit_menu.addSeparator()
        self.edit_menu.addAction(self.select_all_action)
        
        # قائمة العرض
        self.view_menu = self.menuBar().addMenu("عرض")
        self.view_menu.addAction(self.refresh_action)
        
        # قائمة المشتريات
        self.purchase_menu = self.menuBar().addMenu("المشتريات")
        self.purchase_menu.addAction(self.purchase_order_action)
        self.purchase_menu.addAction(self.goods_receipt_action)
        self.purchase_menu.addAction(self.vendor_bill_action)
        self.purchase_menu.addAction(self.purchase_return_action)
        self.purchase_menu.addAction(self.direct_purchase_action)
        self.purchase_menu.addSeparator()
        self.purchase_menu.addAction(self.purchase_report_action)
        
        # قائمة المساعدة
        self.help_menu = self.menuBar().addMenu("مساعدة")
        self.help_menu.addAction(self.help_action)
        self.help_menu.addAction(self.shortcuts_action)
        self.help_menu.addSeparator()
        self.help_menu.addAction(self.about_action)
    
    def create_toolbars(self):
        """إنشاء أشرطة الأدوات"""
        # شريط أدوات الملف
        self.file_toolbar = PurchaseUIHelper.create_toolbar(
            self, "شريط أدوات الملف", [self.new_action, self.open_action, self.save_action, None, self.print_action]
        )
        self.addToolBar(self.file_toolbar)
        
        # شريط أدوات التحرير
        self.edit_toolbar = PurchaseUIHelper.create_toolbar(
            self, "شريط أدوات التحرير", [self.undo_action, self.redo_action, None, self.cut_action, self.copy_action, self.paste_action]
        )
        self.addToolBar(self.edit_toolbar)
        
        # شريط أدوات المشتريات
        self.purchase_toolbar = PurchaseUIHelper.create_toolbar(
            self, "شريط أدوات المشتريات", [self.purchase_order_action, self.goods_receipt_action, self.vendor_bill_action, self.purchase_return_action, self.direct_purchase_action, None, self.purchase_report_action]
        )
        self.addToolBar(self.purchase_toolbar)
    
    def add_tabs(self):
        """إضافة التبويبات"""
        # تبويب أوامر الشراء
        self.purchase_order_tab = QWidget()
        self.tab_widget.addTab(self.purchase_order_tab, "أوامر الشراء")
        
        # تبويب استلام البضاعة
        self.goods_receipt_tab = QWidget()
        self.tab_widget.addTab(self.goods_receipt_tab, "استلام البضاعة")
        
        # تبويب فواتير الموردين
        self.vendor_bill_tab = QWidget()
        self.tab_widget.addTab(self.vendor_bill_tab, "فواتير الموردين")
        
        # تبويب مرتجعات المشتريات
        self.purchase_return_tab = QWidget()
        self.tab_widget.addTab(self.purchase_return_tab, "مرتجعات المشتريات")
        
        # تبويب الفواتير المباشرة
        self.direct_purchase_tab = QWidget()
        self.tab_widget.addTab(self.direct_purchase_tab, "الفواتير المباشرة")
        
        # تبويب التقارير والتحليلات
        self.purchase_report_tab = QWidget()
        self.tab_widget.addTab(self.purchase_report_tab, "التقارير والتحليلات")
    
    # معالجات الأحداث
    def on_new(self):
        """معالجة حدث إنشاء مستند جديد"""
        current_tab = self.tab_widget.currentIndex()
        tab_name = self.tab_widget.tabText(current_tab)
        
        PurchaseUIHelper.show_info_message(self, "إنشاء جديد", f"إنشاء مستند جديد في {tab_name}")
    
    def on_open(self):
        """معالجة حدث فتح مستند موجود"""
        current_tab = self.tab_widget.currentIndex()
        tab_name = self.tab_widget.tabText(current_tab)
        
        PurchaseUIHelper.show_info_message(self, "فتح", f"فتح مستند موجود في {tab_name}")
    
    def on_save(self):
        """معالجة حدث حفظ المستند الحالي"""
        current_tab = self.tab_widget.currentIndex()
        tab_name = self.tab_widget.tabText(current_tab)
        
        PurchaseUIHelper.show_info_message(self, "حفظ", f"حفظ المستند الحالي في {tab_name}")
    
    def on_print(self):
        """معالجة حدث طباعة المستند الحالي"""
        current_tab = self.tab_widget.currentIndex()
        tab_name = self.tab_widget.tabText(current_tab)
        
        PurchaseUIHelper.show_info_message(self, "طباعة", f"طباعة المستند الحالي في {tab_name}")
    
    def on_undo(self):
        """معالجة حدث التراجع"""
        PurchaseUIHelper.show_info_message(self, "تراجع", "التراجع عن آخر عملية")
    
    def on_redo(self):
        """معالجة حدث الإعادة"""
        PurchaseUIHelper.show_info_message(self, "إعادة", "إعادة آخر عملية تم التراجع عنها")
    
    def on_cut(self):
        """معالجة حدث القص"""
        PurchaseUIHelper.show_info_message(self, "قص", "قص النص المحدد")
    
    def on_copy(self):
        """معالجة حدث النسخ"""
        PurchaseUIHelper.show_info_message(self, "نسخ", "نسخ النص المحدد")
    
    def on_paste(self):
        """معالجة حدث اللصق"""
        PurchaseUIHelper.show_info_message(self, "لصق", "لصق النص من الحافظة")
    
    def on_delete(self):
        """معالجة حدث الحذف"""
        PurchaseUIHelper.show_info_message(self, "حذف", "حذف العنصر المحدد")
    
    def on_select_all(self):
        """معالجة حدث تحديد الكل"""
        PurchaseUIHelper.show_info_message(self, "تحديد الكل", "تحديد كل العناصر")
    
    def on_refresh(self):
        """معالجة حدث التحديث"""
        current_tab = self.tab_widget.currentIndex()
        tab_name = self.tab_widget.tabText(current_tab)
        
        PurchaseUIHelper.show_info_message(self, "تحديث", f"تحديث البيانات في {tab_name}")
    
    def on_purchase_order(self):
        """معالجة حدث أوامر الشراء"""
        self.tab_widget.setCurrentIndex(0)
    
    def on_goods_receipt(self):
        """معالجة حدث استلام البضاعة"""
        self.tab_widget.setCurrentIndex(1)
    
    def on_vendor_bill(self):
        """معالجة حدث فواتير الموردين"""
        self.tab_widget.setCurrentIndex(2)
    
    def on_purchase_return(self):
        """معالجة حدث مرتجعات المشتريات"""
        self.tab_widget.setCurrentIndex(3)
    
    def on_direct_purchase(self):
        """معالجة حدث الفواتير المباشرة"""
        self.tab_widget.setCurrentIndex(4)
    
    def on_purchase_report(self):
        """معالجة حدث التقارير والتحليلات"""
        self.tab_widget.setCurrentIndex(5)
    
    def on_help(self):
        """معالجة حدث المساعدة"""
        help_dialog = PurchaseHelpDialog(self)
        help_dialog.exec()
    
    def on_shortcuts(self):
        """معالجة حدث اختصارات لوحة المفاتيح"""
        shortcuts_dialog = PurchaseShortcutsDialog(self)
        shortcuts_dialog.exec()
    
    def on_about(self):
        """معالجة حدث حول"""
        about_dialog = PurchaseAboutDialog(self)
        about_dialog.exec()


if __name__ == "__main__":
    # للاختبار فقط
    app = QApplication(sys.argv)
    window = PurchaseMainWindow()
    window.show()
    sys.exit(app.exec())
