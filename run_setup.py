# run_setup.py (النسخة النهائية)

import sys
import os

# هذا يضمن أن بايثون يمكنه العثور على مجلداتك مثل 'core'
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# استيراد الدوال اللازمة
from core.database_setup_updated import setup_database, set_database_path
from ensure_admin_setup import ensure_admin_role_and_user # <<< أضف هذا الاستيراد

print("--- Starting Full Database Setup from root ---")

# تحديد المسار الصحيح لقاعدة البيانات من المجلد الرئيسي
DATABASE_DIR = os.path.join(current_dir, 'database')
DB_PATH = os.path.join(DATABASE_DIR, 'accounting_system.db')

# التأكد من وجود المجلد
os.makedirs(DATABASE_DIR, exist_ok=True)

# حذف قاعدة البيانات القديمة لبداية نظيفة (اختياري)
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)
    print(f"Removed old database at: {DB_PATH}")

# 1. تعيين المسار الصحيح الذي ستستخدمه كل الوحدات
set_database_path(DB_PATH)

# 2. إنشاء جميع الجداول والبيانات الأولية
setup_database()

# 3. التأكد من وجود المستخدم المسؤول وصلاحياته
print("\n--- Ensuring admin user and roles are set up ---")
ensure_admin_role_and_user() # <<< أضف هذا الاستدعاء في النهاية

print("\n--- Database setup process finished successfully. ---")