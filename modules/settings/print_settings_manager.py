# modules/settings/print_settings_manager.py

from core.db_manager import DBManager

class PrintSettingsManager:
    def __init__(self):
        self.db_manager = DBManager()

    def load_all_settings(self):
        """
        تحميل جميع إعدادات الطباعة من قاعدة البيانات وإرجاعها كقاموس.
        """
        query = "SELECT setting_key, setting_value FROM PrintSettings"
        rows = self.db_manager.execute_query(query, fetch_all=True)
        
        settings_dict = {}
        for row in rows:
            settings_dict[row['setting_key']] = row['setting_value']
            
        return settings_dict

    def save_settings(self, settings_data: dict):
        """
        حفظ مجموعة من الإعدادات في قاعدة البيانات.
        :param settings_data: قاموس يحتوي على الإعدادات (key: value).
        """
        try:
            self.db_manager.begin_transaction()
            
            for key, value in settings_data.items():
                query = "UPDATE PrintSettings SET setting_value = ? WHERE setting_key = ?"
                self.db_manager.execute_query(query, (value, key), is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            print("تم حفظ إعدادات الطباعة بنجاح في قاعدة البيانات.")

        except Exception as e:
            print(f"حدث خطأ أثناء حفظ الإعدادات: {e}")
            self.db_manager.rollback_transaction()
            raise  # إعادة رفع الخطأ ليتم التعامل معه في الواجهة