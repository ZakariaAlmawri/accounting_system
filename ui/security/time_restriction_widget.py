# ui/security/time_restriction_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLabel, QTimeEdit, QCheckBox,
    QPushButton, QGroupBox, QMessageBox, QScrollArea, QFrame
)
from PyQt6.QtCore import Qt, QTime
from core.auth_manager import AuthManager

class TimeRestrictionWidget(QWidget):
    """واجهة لإدارة تقييد الوصول بناءً على الوقت."""
    
    def __init__(self, auth_manager=None, parent=None):
        super().__init__(parent)
        # self.auth_manager = auth_manager or AuthManager()
        self.auth_manager = auth_manager # مؤقتًا

        self.setWindowTitle("تقييد الوصول (الوقت)")
        self.overall_layout = QVBoxLayout(self) # Changed from self.layout to self.overall_layout
        
        self._setup_ui()
        self._load_time_restrictions()

    def _setup_ui(self):
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        main_widget = QWidget()
        self.layout = QVBoxLayout(main_widget) # Main layout for content inside scroll area

        # قسم إعدادات التقييد العام
        general_group = QGroupBox("إعدادات التقييد العام")
        general_form_layout = QFormLayout(general_group)
        self.enable_time_restriction_checkbox = QCheckBox("تمكين تقييد الوصول بناءً على الوقت")
        general_form_layout.addRow(self.enable_time_restriction_checkbox)
        self.layout.addWidget(general_group)

        # قسم تقييد الأيام والساعات
        self.days_group = QGroupBox("تحديد أوقات الوصول للأيام")
        self.days_layout = QVBoxLayout(self.days_group)

        self.day_widgets = {}
        days_of_week = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]

        for day_name in days_of_week:
            day_frame = QFrame()
            day_layout = QFormLayout(day_frame)
            
            enabled_checkbox = QCheckBox(f"تمكين التقييد ليوم {day_name}")
            from_time_edit = QTimeEdit(QTime(9, 0)) # 9:00 AM
            to_time_edit = QTimeEdit(QTime(17, 0)) # 5:00 PM
            
            day_layout.addRow(enabled_checkbox)
            day_layout.addRow(f"من الساعة ({day_name}):", from_time_edit)
            day_layout.addRow(f"إلى الساعة ({day_name}):", to_time_edit)
            
            self.days_layout.addWidget(day_frame)
            self.day_widgets[day_name] = {
                "enabled": enabled_checkbox,
                "from": from_time_edit,
                "to": to_time_edit
            }
        
        self.layout.addWidget(self.days_group)
        
        scroll_area.setWidget(main_widget)
        self.overall_layout.addWidget(scroll_area) # Add scroll area to the main widget layout

        self.save_button = QPushButton("حفظ الإعدادات")
        self.save_button.clicked.connect(self._save_time_restrictions)
        self.overall_layout.addWidget(self.save_button, alignment=Qt.AlignmentFlag.AlignRight)

        self.setLayout(self.overall_layout)


    def _load_time_restrictions(self):
        """تحميل إعدادات تقييد الوقت الحالية."""
        try:
            # settings = self.auth_manager.get_time_restrictions()
            # مثال على البيانات إذا لم يكن هناك auth_manager
            settings = {
                "enabled": False,
                "days": {
                    "الإثنين": {"enabled": True, "from": "09:00", "to": "17:00"},
                    "الثلاثاء": {"enabled": True, "from": "09:00", "to": "17:00"},
                    "الأربعاء": {"enabled": True, "from": "09:00", "to": "17:00"},
                    "الخميس": {"enabled": True, "from": "09:00", "to": "17:00"},
                    "الجمعة": {"enabled": True, "from": "09:00", "to": "14:00"},
                    "السبت": {"enabled": False, "from": "00:00", "to": "00:00"},
                    "الأحد": {"enabled": False, "from": "00:00", "to": "00:00"},
                }
            }
            if self.auth_manager:
                # settings = self.auth_manager.get_time_restrictions() # يجب تعريفها
                pass
                
            self.enable_time_restriction_checkbox.setChecked(settings.get("enabled", False))
            
            days_settings = settings.get("days", {})
            for day_name, day_config in self.day_widgets.items():
                day_data = days_settings.get(day_name, {"enabled": False, "from": "09:00", "to": "17:00"})
                day_config["enabled"].setChecked(day_data.get("enabled", False))
                day_config["from"].setTime(QTime.fromString(day_data.get("from", "09:00"), "HH:mm"))
                day_config["to"].setTime(QTime.fromString(day_data.get("to", "17:00"), "HH:mm"))
            
            print("تم تحميل إعدادات تقييد الوقت.")
        except Exception as e:
            QMessageBox.warning(self, "خطأ", f"فشل في تحميل إعدادات تقييد الوقت: {e}")
            print(f"Error loading time restrictions: {e}")

    def _save_time_restrictions(self):
        """حفظ إعدادات تقييد الوقت الجديدة."""
        settings = {
            "enabled": self.enable_time_restriction_checkbox.isChecked(),
            "days": {}
        }
        for day_name, day_config in self.day_widgets.items():
            settings["days"][day_name] = {
                "enabled": day_config["enabled"].isChecked(),
                "from": day_config["from"].time().toString("HH:mm"),
                "to": day_config["to"].time().toString("HH:mm"),
            }
        
        try:
            # self.auth_manager.set_time_restrictions(settings)
            if self.auth_manager:
                # self.auth_manager.set_time_restrictions(settings) # يجب تعريفها
                pass
            QMessageBox.information(self, "نجاح", "تم حفظ إعدادات تقييد الوقت بنجاح.")
            print(f"Time restriction settings saved: {settings}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في حفظ إعدادات تقييد الوقت: {e}")
            print(f"Error saving time restrictions: {e}")

if __name__ == '__main__':
    from PyQt6.QtWidgets import QApplication
    import sys
    app = QApplication(sys.argv)
    widget = TimeRestrictionWidget()
    widget.show()
    sys.exit(app.exec())