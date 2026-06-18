"""
وحدة التصدير والتنبيهات لنظام التقارير والتحليلات
## إصدار مطوّر: تم تطوير وحدة التنبيهات لتصبح تفاعلية بالكامل.
## تم دمج منطق العمل (AlertLogic) مع واجهة المستخدم (AlertManagerUI) في هذا الملف.
"""

import json
from datetime import datetime
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QComboBox, QPushButton, 
                             QGroupBox, QFormLayout, QTableWidget, QTableWidgetItem,
                             QHeaderView, QMessageBox, QHBoxLayout, QLineEdit, QCheckBox,
                             QDoubleSpinBox, QTextEdit)
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtCore import Qt

# استيراد الأدوات والوحدات التحليلية اللازمة
from core.db_manager import DBManager
from modules.reporting.financial_analyzer import FinancialAnalyzer
from modules.reporting.operational_analyzer import OperationalAnalyzer
from modules.reporting.report_generator import ReportGenerator

# --- فئة منطق العمل (الخلفية) ---
class AlertLogic:
    """
    فئة المنطق الخلفي لإدارة التنبيهات، تتفاعل مع قاعدة البيانات ووحدات التحليل.
    """
    def __init__(self):
        self.db_manager = DBManager()
        self.financial_analyzer = FinancialAnalyzer()
        self.operational_analyzer = OperationalAnalyzer()
        # قائمة بالمقاييس المتاحة وكيفية جلبها
        self.available_metrics = {
            "إجمالي المبيعات": lambda: self.operational_analyzer.generate_sales_report().get('total_sales', 0),
            "إجمالي الذمم المدينة": lambda: self.operational_analyzer.generate_accounts_receivable_report().get('total_receivables', 0),
            "الذمم المدينة المتأخرة": lambda: self.operational_analyzer.generate_accounts_receivable_report().get('total_overdue', 0),
            "إجمالي الذمم الدائنة": lambda: self.operational_analyzer.generate_accounts_payable_report().get('total_payables', 0),
            "قيمة المخزون الإجمالية": lambda: self.operational_analyzer.generate_inventory_report().get('total_value', 0),
            "صافي الدخل": lambda: self.financial_analyzer.generate_income_statement().get('net_income', 0),
        }

    def get_all_alerts(self):
        """جلب جميع التنبيهات من قاعدة البيانات."""
        query = "SELECT id, alert_name, description, metric_to_check, operator, value_threshold, is_active, last_triggered_at FROM Alerts ORDER BY created_at DESC"
        return self.db_manager.execute_query(query, fetch_all=True)

    def save_alert(self, alert_data):
        """حفظ تنبيه جديد أو تحديث تنبيه موجود."""
        alert_id = alert_data.get('id')
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        if alert_id: # تحديث
            query = """
                UPDATE Alerts SET 
                    alert_name = ?, description = ?, metric_to_check = ?, operator = ?, 
                    value_threshold = ?, is_active = ?, updated_at = ?
                WHERE id = ?
            """
            params = (
                alert_data['alert_name'], alert_data['description'], alert_data['metric_to_check'],
                alert_data['operator'], alert_data['value_threshold'], alert_data['is_active'], now, alert_id
            )
        else: # إضافة
            query = """
                INSERT INTO Alerts (alert_name, description, metric_to_check, operator, value_threshold, is_active, action_to_take, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            params = (
                alert_data['alert_name'], alert_data['description'], alert_data['metric_to_check'],
                alert_data['operator'], alert_data['value_threshold'], alert_data['is_active'], 'show_notification', now, now
            )
        
        self.db_manager.execute_query(query, params)

    def delete_alert(self, alert_id):
        """حذف تنبيه من قاعدة البيانات."""
        query = "DELETE FROM Alerts WHERE id = ?"
        self.db_manager.execute_query(query, (alert_id,))

    def check_alerts(self):
        """
        فحص جميع التنبيهات النشطة وتحديد ما إذا كان يجب تفعيلها.
        ترجع قائمة بالتنبيهات التي تم تفعيلها.
        """
        active_alerts = self.db_manager.execute_query("SELECT * FROM Alerts WHERE is_active = 1", fetch_all=True)
        triggered_alerts = []

        for alert in active_alerts:
            metric_key = alert['metric_to_check']
            if metric_key not in self.available_metrics:
                continue

            try:
                current_value = float(self.available_metrics[metric_key]())
                threshold = float(alert['value_threshold'])
                operator = alert['operator']
                
                condition_met = False
                if operator == '>' and current_value > threshold: condition_met = True
                elif operator == '<' and current_value < threshold: condition_met = True
                elif operator == '=' and current_value == threshold: condition_met = True
                elif operator == '!=' and current_value != threshold: condition_met = True

                if condition_met:
                    message = f"تنبيه '{alert['alert_name']}': القيمة الحالية لـ'{metric_key}' هي {current_value:,.2f}، وهذا يخالف الشرط ({operator} {threshold:,.2f})."
                    triggered_alerts.append({'title': 'تفعيل تنبيه', 'message': message})
                    
                    self.db_manager.execute_query(
                        "UPDATE Alerts SET last_triggered_at = ? WHERE id = ?",
                        (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), alert['id'])
                    )
            except Exception as e:
                print(f"Error checking alert '{alert['alert_name']}': {e}")
                
        return triggered_alerts


# --- فئة واجهة المستخدم ---
class AlertManagerUI(QWidget):
    """
    واجهة المستخدم لإدارة التنبيهات. تتفاعل مع AlertLogic لجلب البيانات وحفظها.
    هذه الفئة تحل محل فئة AlertManager القديمة.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.alert_logic = AlertLogic()
        self.current_alert_id = None
        self._init_ui()
        self._load_alerts_to_table()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        title = QLabel("إدارة التنبيهات")
        title.setFont(QFont("Arial", 18, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(title)

        current_alerts_group = QGroupBox("التنبيهات الحالية")
        current_alerts_layout = QVBoxLayout(current_alerts_group)
        self.alerts_table = QTableWidget(0, 5)
        self.alerts_table.setHorizontalHeaderLabels(["الاسم", "الشرط", "الحالة", "آخر تفعيل", "الوصف"])
        self.alerts_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.alerts_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.alerts_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.alerts_table.selectionModel().selectionChanged.connect(self._load_selected_alert_to_form)
        current_alerts_layout.addWidget(self.alerts_table)
        main_layout.addWidget(current_alerts_group)

        new_alert_group = QGroupBox("إضافة أو تعديل تنبيه")
        form_layout = QFormLayout(new_alert_group)

        self.alert_name_edit = QLineEdit()
        self.alert_desc_edit = QTextEdit()
        self.alert_desc_edit.setMaximumHeight(60)
        
        condition_layout = QHBoxLayout()
        self.metric_combo = QComboBox()
        self.metric_combo.addItems(self.alert_logic.available_metrics.keys())
        self.operator_combo = QComboBox()
        self.operator_combo.addItems(['<', '>', '=', '!='])
        self.value_spinbox = QDoubleSpinBox()
        self.value_spinbox.setRange(0, 1e12)
        self.value_spinbox.setDecimals(2)
        self.value_spinbox.setGroupSeparatorShown(True)
        condition_layout.addWidget(QLabel("إذا كانت قيمة"))
        condition_layout.addWidget(self.metric_combo)
        condition_layout.addWidget(self.operator_combo)
        condition_layout.addWidget(self.value_spinbox)
        
        self.is_active_check = QCheckBox("تنبيه نشط")
        self.is_active_check.setChecked(True)

        form_layout.addRow("اسم التنبيه:", self.alert_name_edit)
        form_layout.addRow("الوصف:", self.alert_desc_edit)
        form_layout.addRow("الشرط:", condition_layout)
        form_layout.addRow(self.is_active_check)

        buttons_layout = QHBoxLayout()
        self.save_button = QPushButton("حفظ")
        self.new_button = QPushButton("جديد")
        self.delete_button = QPushButton("حذف")
        self.save_button.setIcon(QIcon.fromTheme("document-save"))
        self.new_button.setIcon(QIcon.fromTheme("document-new"))
        self.delete_button.setIcon(QIcon.fromTheme("edit-delete"))
        self.delete_button.setEnabled(False) # تعطيل مبدئي
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.new_button)
        buttons_layout.addWidget(self.delete_button)
        buttons_layout.addWidget(self.save_button)
        
        form_layout.addRow(buttons_layout)
        
        self.save_button.clicked.connect(self._save_alert)
        self.new_button.clicked.connect(self._clear_form)
        self.delete_button.clicked.connect(self._delete_alert)

        main_layout.addWidget(new_alert_group)

    def _load_alerts_to_table(self):
        """تحميل قائمة التنبيهات من قاعدة البيانات إلى الجدول."""
        self.alerts_table.setRowCount(0)
        try:
            alerts = self.alert_logic.get_all_alerts()
            for alert in alerts:
                row_position = self.alerts_table.rowCount()
                self.alerts_table.insertRow(row_position)
                
                condition_str = f"{alert['metric_to_check']} {alert['operator']} {alert['value_threshold']}"
                status_str = "نشط" if alert['is_active'] else "غير نشط"
                
                self.alerts_table.setItem(row_position, 0, QTableWidgetItem(alert['alert_name']))
                self.alerts_table.setItem(row_position, 1, QTableWidgetItem(condition_str))
                self.alerts_table.setItem(row_position, 2, QTableWidgetItem(status_str))
                self.alerts_table.setItem(row_position, 3, QTableWidgetItem(str(alert['last_triggered_at'] or 'لم يتم')))
                self.alerts_table.setItem(row_position, 4, QTableWidgetItem(alert['description']))
                
                self.alerts_table.item(row_position, 0).setData(Qt.ItemDataRole.UserRole, alert['id'])
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل التنبيهات: {e}")

    def _load_selected_alert_to_form(self):
        """تحميل بيانات التنبيه المحدد في الجدول إلى حقول الإدخال."""
        selected_rows = self.alerts_table.selectionModel().selectedRows()
        if not selected_rows:
            self.delete_button.setEnabled(False)
            return
            
        selected_row = selected_rows[0].row()
        alert_id = self.alerts_table.item(selected_row, 0).data(Qt.ItemDataRole.UserRole)
        
        all_alerts = self.alert_logic.get_all_alerts()
        alert_details = next((item for item in all_alerts if item['id'] == alert_id), None)

        if not alert_details:
            return

        self.current_alert_id = alert_id
        self.alert_name_edit.setText(alert_details['alert_name'])
        self.alert_desc_edit.setText(alert_details['description'])
        self.metric_combo.setCurrentText(alert_details['metric_to_check'])
        self.operator_combo.setCurrentText(alert_details['operator'])
        self.value_spinbox.setValue(float(alert_details['value_threshold']))
        self.is_active_check.setChecked(bool(alert_details['is_active']))
        
        self.delete_button.setEnabled(True)

    def _save_alert(self):
        """جمع البيانات من النموذج وحفظها باستخدام AlertLogic."""
        alert_name = self.alert_name_edit.text().strip()
        if not alert_name:
            QMessageBox.warning(self, "بيانات ناقصة", "يجب إدخال اسم للتنبيه.")
            return

        alert_data = {
            'id': self.current_alert_id,
            'alert_name': alert_name,
            'description': self.alert_desc_edit.toPlainText().strip(),
            'metric_to_check': self.metric_combo.currentText(),
            'operator': self.operator_combo.currentText(),
            'value_threshold': self.value_spinbox.value(),
            'is_active': 1 if self.is_active_check.isChecked() else 0,
        }

        try:
            self.alert_logic.save_alert(alert_data)
            QMessageBox.information(self, "نجاح", "تم حفظ التنبيه بنجاح.")
            self._clear_form()
            self._load_alerts_to_table()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل حفظ التنبيه: {e}")
            
    def _delete_alert(self):
        """حذف التنبيه المحدد حالياً."""
        if self.current_alert_id is None:
            return

        reply = QMessageBox.question(self, "تأكيد الحذف", 
                                     "هل أنت متأكد من رغبتك في حذف هذا التنبيه؟",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.alert_logic.delete_alert(self.current_alert_id)
                QMessageBox.information(self, "نجاح", "تم حذف التنبيه بنجاح.")
                self._clear_form()
                self._load_alerts_to_table()
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"فشل حذف التنبيه: {e}")

    def _clear_form(self):
        """إعادة تعيين حقول الإدخال إلى حالتها الافتراضية."""
        self.current_alert_id = None
        self.alert_name_edit.clear()
        self.alert_desc_edit.clear()
        self.metric_combo.setCurrentIndex(0)
        self.operator_combo.setCurrentIndex(0)
        self.value_spinbox.setValue(0)
        self.is_active_check.setChecked(True)
        self.alerts_table.clearSelection()
        self.delete_button.setEnabled(False)

# فئة إدارة التصدير تبقى كما هي
class ExportManager:
    """
    فئة لإدارة تصدير التقارير.
    """
    def __init__(self):
        self.report_generator = ReportGenerator()
    
    def export_report(self, report_type, export_format, **kwargs):
        """
        تصدير تقرير إلى ملف بالصيغة المحددة.
        """
        try:
            report_path = self.report_generator.generate_report(
                report_type=report_type,
                report_format=export_format,
                **kwargs
            )
            return report_path
        except Exception as e:
            print(f"Error exporting report: {e}")
            raise