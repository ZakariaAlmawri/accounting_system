# ui/security/ip_restriction_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QGroupBox, QMessageBox,
    QComboBox, QAbstractItemView,QFormLayout
)
from PyQt6.QtCore import Qt
from core.auth_manager import AuthManager

class IPRestrictionWidget(QWidget):
    """واجهة لإدارة تقييد الوصول بناءً على عنوان IP."""
    
    def __init__(self, auth_manager=None, parent=None):
        super().__init__(parent)
        # self.auth_manager = auth_manager or AuthManager()
        self.auth_manager = auth_manager # مؤقتًا

        self.setWindowTitle("تقييد الوصول (IP)")
        self.layout = QVBoxLayout(self)
        
        self._setup_ui()
        self._load_ip_rules()

    def _setup_ui(self):
        # قسم إضافة قاعدة جديدة
        add_rule_group = QGroupBox("إضافة قاعدة IP جديدة")
        add_rule_layout = QFormLayout(add_rule_group)
        
        self.ip_address_input = QLineEdit()
        self.ip_address_input.setPlaceholderText("مثال: 192.168.1.100 أو 10.0.0.0/24")
        add_rule_layout.addRow("عنوان IP أو نطاق (CIDR):", self.ip_address_input)
        
        self.rule_type_combo = QComboBox()
        self.rule_type_combo.addItems(["السماح (Allow)", "الرفض (Deny)"])
        add_rule_layout.addRow("نوع القاعدة:", self.rule_type_combo)

        self.description_input = QLineEdit()
        self.description_input.setPlaceholderText("وصف اختياري للقاعدة")
        add_rule_layout.addRow("الوصف:", self.description_input)
        
        self.add_rule_button = QPushButton("إضافة القاعدة")
        self.add_rule_button.clicked.connect(self._add_ip_rule)
        add_rule_layout.addRow(self.add_rule_button)
        
        self.layout.addWidget(add_rule_group)

        # قسم القواعد الحالية
        rules_group = QGroupBox("قواعد IP الحالية")
        rules_layout = QVBoxLayout(rules_group)
        
        self.rules_table = QTableWidget()
        self.rules_table.setColumnCount(4) # IP/Range, Type, Description, Actions
        self.rules_table.setHorizontalHeaderLabels(["عنوان IP/النطاق", "النوع", "الوصف", "إجراءات"])
        self.rules_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.rules_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.rules_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.rules_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # Actions column
        
        rules_layout.addWidget(self.rules_table)
        self.layout.addWidget(rules_group)
        
        self.setLayout(self.layout)

    def _load_ip_rules(self):
        """تحميل قواعد IP الحالية."""
        self.rules_table.setRowCount(0) # مسح الجدول قبل التحميل
        try:
            # rules = self.auth_manager.get_ip_rules()
            # مثال على البيانات إذا لم يكن هناك auth_manager
            rules = [
                {"id": 1, "ip_address": "192.168.1.100", "rule_type": "Allow", "description": "مكتب المدير"},
                {"id": 2, "ip_address": "10.0.0.0/8", "rule_type": "Deny", "description": "شبكة الضيوف"},
            ]
            if self.auth_manager:
                 # rules = self.auth_manager.get_ip_rules() # يجب تعريفها
                 pass

            for row_idx, rule in enumerate(rules):
                self.rules_table.insertRow(row_idx)
                self.rules_table.setItem(row_idx, 0, QTableWidgetItem(rule["ip_address"]))
                self.rules_table.setItem(row_idx, 1, QTableWidgetItem(rule["rule_type"]))
                self.rules_table.setItem(row_idx, 2, QTableWidgetItem(rule.get("description", "")))
                
                delete_button = QPushButton("حذف")
                delete_button.clicked.connect(lambda checked, r_id=rule["id"]: self._delete_ip_rule(r_id))
                self.rules_table.setCellWidget(row_idx, 3, delete_button)
            print("تم تحميل قواعد IP.")
        except Exception as e:
            QMessageBox.warning(self, "خطأ", f"فشل في تحميل قواعد IP: {e}")
            print(f"Error loading IP rules: {e}")

    def _add_ip_rule(self):
        """إضافة قاعدة IP جديدة."""
        ip_address = self.ip_address_input.text().strip()
        rule_type = self.rule_type_combo.currentText().split(" ")[0] # Allow or Deny
        description = self.description_input.text().strip()

        if not ip_address:
            QMessageBox.warning(self, "إدخال ناقص", "يرجى إدخال عنوان IP أو نطاق.")
            return

        new_rule = {
            "ip_address": ip_address,
            "rule_type": rule_type,
            "description": description
        }

        try:
            # self.auth_manager.add_ip_rule(new_rule)
            if self.auth_manager:
                # self.auth_manager.add_ip_rule(new_rule) # يجب تعريفها
                pass
            QMessageBox.information(self, "نجاح", f"تمت إضافة قاعدة IP بنجاح: {ip_address} ({rule_type})")
            self._load_ip_rules() # إعادة تحميل القواعد
            self.ip_address_input.clear()
            self.description_input.clear()
            print(f"IP rule added: {new_rule}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في إضافة قاعدة IP: {e}")
            print(f"Error adding IP rule: {e}")
            
    def _delete_ip_rule(self, rule_id):
        """حذف قاعدة IP."""
        reply = QMessageBox.question(self, "تأكيد الحذف", 
                                     f"هل أنت متأكد من رغبتك في حذف القاعدة رقم {rule_id}؟",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                # self.auth_manager.delete_ip_rule(rule_id)
                if self.auth_manager:
                    # self.auth_manager.delete_ip_rule(rule_id) # يجب تعريفها
                    pass
                QMessageBox.information(self, "نجاح", f"تم حذف القاعدة رقم {rule_id} بنجاح.")
                self._load_ip_rules() # إعادة تحميل القواعد
                print(f"IP rule deleted: {rule_id}")
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"فشل في حذف القاعدة: {e}")
                print(f"Error deleting IP rule {rule_id}: {e}")

if __name__ == '__main__':
    from PyQt6.QtWidgets import QApplication
    import sys
    app = QApplication(sys.argv)
    widget = IPRestrictionWidget()
    widget.show()
    sys.exit(app.exec())