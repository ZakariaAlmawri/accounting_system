# ui/dialogs/customize_quick_access_dialog.py

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QListWidget, QListWidgetItem, 
    QPushButton, QHBoxLayout, QApplication, QLabel
)
from PyQt6.QtCore import Qt, pyqtSignal
import sys
import os

# إضافة المسار للوصول إلى مدير تخصيصات القائمة السريعة
CURRENT_FILE_PATH = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT_DIR = os.path.dirname(os.path.dirname(CURRENT_FILE_PATH))
sys.path.insert(0, PROJECT_ROOT_DIR)

# استيراد مدير تخصيصات القائمة السريعة
from modules.dialogs.quick_access_manager import QuickAccessManager

class CustomizeQuickAccessDialog(QDialog):
    # إشارة تصدر عند حفظ التغييرات، تحمل قائمة IDs الإجراءات المختارة
    preferences_saved = pyqtSignal(list)

    def __init__(self, all_actions_definitions, current_selected_ids, user_id=None, parent=None):
        super().__init__(parent)
        self.all_actions = all_actions_definitions
        self.current_selected_ids = list(current_selected_ids) # نضمن أنها قائمة
        self.user_id = user_id  # إضافة معرّف المستخدم

        self.setWindowTitle("تخصيص أزرار الوصول السريع")
        self.setMinimumWidth(450) # زيادة العرض قليلاً
        self.setMinimumHeight(300)
        self.setModal(True)

        main_layout = QVBoxLayout(self)

        info_label = QLabel("اختر الإجراءات التي ترغب في ظهورها في لوحة التحكم:")
        main_layout.addWidget(info_label)

        self.list_widget = QListWidget()
        for action_def in self.all_actions:
            item_text = f"{action_def['text']}" # يمكن إضافة (action_def['id']) إذا أردت تمييزاً إضافياً
            item = QListWidgetItem(item_text, self.list_widget)
            item.setData(Qt.ItemDataRole.UserRole, action_def["id"]) # تخزين ID الإجراء
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            if action_def["id"] in self.current_selected_ids:
                item.setCheckState(Qt.CheckState.Checked)
            else:
                item.setCheckState(Qt.CheckState.Unchecked)
        main_layout.addWidget(self.list_widget)

        # أزرار الحفظ والإلغاء
        button_layout = QHBoxLayout()
        self.save_button = QPushButton("حفظ التغييرات")
        self.cancel_button = QPushButton("إلغاء")

        button_layout.addStretch() # لدفع الأزرار إلى اليمين (أو اليسار في LTR)
        button_layout.addWidget(self.save_button)
        button_layout.addWidget(self.cancel_button)
        main_layout.addLayout(button_layout)

        self.save_button.clicked.connect(self._save_and_accept)
        self.cancel_button.clicked.connect(self.reject)

    def _save_and_accept(self):
        selected_ids = self.get_selected_action_ids()
        
        # حفظ التخصيصات في قاعدة البيانات إذا كان معرّف المستخدم متوفراً
        if self.user_id is not None:
            QuickAccessManager.save_preferences(self.user_id, selected_ids)
        
        self.preferences_saved.emit(selected_ids) # إصدار الإشارة مع البيانات
        self.accept() # إغلاق الحوار بنجاح

    def get_selected_action_ids(self):
        """
        تُرجع قائمة بالـ IDs الخاصة بالعناصر المُختارة (المُعلّم عليها).
        """
        selected_ids = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                selected_ids.append(item.data(Qt.ItemDataRole.UserRole))
        return selected_ids

# للاختبار المباشر للنافذة (اختياري)
if __name__ == '__main__':
    import sys
    # بيانات وهمية للاختبار
    sample_all_actions = [
        {"id": "action1", "text": "الإجراء الأول"},
        {"id": "action2", "text": "الإجراء الثاني"},
        {"id": "action3", "text": "الإجراء الثالث"},
    ]
    sample_selected = ["action1", "action3"]
    sample_user_id = 1  # معرّف مستخدم وهمي للاختبار

    app = QApplication(sys.argv)
    dialog = CustomizeQuickAccessDialog(sample_all_actions, sample_selected, sample_user_id)
    
    def on_saved(selected):
        print("تم الحفظ:", selected)

    dialog.preferences_saved.connect(on_saved)

    if dialog.exec(): # exec() بدلاً من show() للحوارات المشروطة
        print("تم إغلاق الحوار بحفظ.")
    else:
        print("تم إلغاء الحوار.")
    # لا حاجة لـ sys.exit(app.exec()) هنا لأن الحوار هو المشروط
