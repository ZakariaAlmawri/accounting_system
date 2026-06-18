"""
مدير تخصيصات القائمة السريعة - يتعامل مع حفظ واسترجاع تخصيصات المستخدمين من قاعدة البيانات
"""

import sqlite3
import json
import os
import sys

# استيراد المسار من ملف إعداد قاعدة البيانات


# استيراد مسار قاعدة البيانات
from core import database_setup_updated

class QuickAccessManager:
    """
    فئة لإدارة تخصيصات القائمة السريعة للمستخدمين
    """
    
    @staticmethod
    def save_preferences(user_id, action_ids):
        """
        حفظ تخصيصات المستخدم في قاعدة البيانات
        
        المعلمات:
            user_id (int): معرّف المستخدم
            action_ids (list): قائمة معرّفات الإجراءات المختارة
        
        العائد:
            bool: نجاح أو فشل عملية الحفظ
        """
        conn = None
        try:
            # تحويل قائمة معرّفات الإجراءات إلى نص JSON
            action_ids_json = json.dumps(action_ids)
            
            conn = sqlite3.connect(database_setup_updated.DB_PATH)
            cursor = conn.cursor()
            
            # التحقق من وجود تخصيصات سابقة للمستخدم
            cursor.execute("SELECT id FROM QuickAccessPreferences WHERE user_id = ?", (user_id,))
            existing_record = cursor.fetchone()
            
            if existing_record:
                # تحديث التخصيصات الموجودة
                cursor.execute(
                    "UPDATE QuickAccessPreferences SET action_ids = ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                    (action_ids_json, user_id)
                )
            else:
                # إنشاء تخصيصات جديدة
                cursor.execute(
                    "INSERT INTO QuickAccessPreferences (user_id, action_ids) VALUES (?, ?)",
                    (user_id, action_ids_json)
                )
            
            conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"خطأ في قاعدة البيانات أثناء حفظ تخصيصات القائمة السريعة: {e}")
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()
    
    @staticmethod
    def get_preferences(user_id, default_action_ids=None):
        """
        استرجاع تخصيصات المستخدم من قاعدة البيانات
        
        المعلمات:
            user_id (int): معرّف المستخدم
            default_action_ids (list): قائمة معرّفات الإجراءات الافتراضية إذا لم يتم العثور على تخصيصات
        
        العائد:
            list: قائمة معرّفات الإجراءات المختارة
        """
        conn = None
        try:
            conn = sqlite3.connect(database_setup_updated.DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("SELECT action_ids FROM QuickAccessPreferences WHERE user_id = ?", (user_id,))
            result = cursor.fetchone()
            
            if result:
                # تحويل نص JSON إلى قائمة
                return json.loads(result[0])
            else:
                # إرجاع القائمة الافتراضية إذا لم يتم العثور على تخصيصات
                return default_action_ids if default_action_ids is not None else []
        except sqlite3.Error as e:
            print(f"خطأ في قاعدة البيانات أثناء استرجاع تخصيصات القائمة السريعة: {e}")
            return default_action_ids if default_action_ids is not None else []
        finally:
            if conn:
                conn.close()
