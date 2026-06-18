# core/db_manager.py

import os

import sqlite3
import decimal # <--- (1) قم باستيراد مكتبة decimal
from core import database_setup_updated

# (2) قم بتعريف دالة التحويل (Adapter)
def adapt_decimal(d):
    """تحويل كائن Decimal إلى نص string للحفظ في SQLite."""
    return str(d)

# (3) قم بتسجيل الدالة كمحول رسمي لنوع Decimal
sqlite3.register_adapter(decimal.Decimal, adapt_decimal)



# --- تحديد مسار قاعدة البيانات بشكل مركزي ---

class DBManager:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(DBManager, cls).__new__(cls)
           # cls._instance.db_name = kwargs.get('db_name', persistent_db_path)
            cls._instance.conn = None
            cls._instance.transaction_level = 0 # <<< عداد لتتبع المعاملات المتداخلة
        return cls._instance

    def _connect(self):
        try:
            # تحقق دائمًا من أن المسار تم تعيينه
            if not database_setup_updated.DB_PATH:
                raise ValueError("Database path has not been set. Call set_database_path() first.")

            if self.conn is None or self.conn.total_changes == -1:
                # استخدم المسار الصحيح من الوحدة المركزية
                self.conn = sqlite3.connect(database_setup_updated.DB_PATH, timeout=10)
                self.conn.execute("PRAGMA foreign_keys = ON;")
                self.conn.row_factory = sqlite3.Row
        except sqlite3.Error as e:
            print(f"Database connection error: {e}")
            self.conn = None
            raise

    def begin_transaction(self):
        self._connect()
        if self.transaction_level == 0:
            try:
                self.conn.execute("BEGIN TRANSACTION")
                print("DBManager: Real transaction started (level 0).")
            except sqlite3.Error as e:
                print(f"DBManager Error: Failed to begin transaction: {e}")
                raise
        self.transaction_level += 1
        print(f"DBManager: Transaction level incremented to {self.transaction_level}.")

    def commit_transaction(self):
        if self.transaction_level > 0:
            self.transaction_level -= 1
            print(f"DBManager: Transaction level decremented to {self.transaction_level}.")
            if self.transaction_level == 0:
                if self.conn:
                    try:
                        self.conn.commit()
                        print("DBManager: Real transaction committed (level 0).")
                    except sqlite3.Error as e:
                        print(f"DBManager Error: Failed to commit transaction: {e}")
                        raise
                else:
                    print("DBManager Warning: Commit called but connection is None.")
        else:
            print("DBManager Warning: Commit called but no active transaction.")


    def rollback_transaction(self):
        # التراجع يجب أن ينهي كل شيء بغض النظر عن المستوى
        if self.transaction_level > 0:
            if self.conn:
                try:
                    self.conn.rollback()
                    print(f"DBManager: Transaction rolled back from level {self.transaction_level}.")
                except sqlite3.Error as e:
                    print(f"DBManager Error: Failed to rollback transaction: {e}")
                    raise
                finally:
                    self.transaction_level = 0 # إعادة العداد إلى الصفر
            else:
                print("DBManager Warning: Rollback called but connection is None.")
                self.transaction_level = 0
        else:
            print("DBManager Warning: Rollback called but no active transaction.")


    def execute_query(self, query, params=(), fetch_one=False, fetch_all=False, is_transaction_part=False):
        if not is_transaction_part:
            self._connect()
        
        if self.conn is None:
            raise sqlite3.Error("Database connection is not available.")
            
        cursor = self.conn.cursor()
        last_id = None
        try:
            cursor.execute(query, params)
            if "INSERT" in query.upper():
                last_id = cursor.lastrowid

            if not is_transaction_part:
                self.conn.commit()

            if fetch_one:
                return cursor.fetchone()
            if fetch_all:
                return cursor.fetchall()
            if "INSERT" in query.upper():
                return last_id
            return True
        except sqlite3.Error as e:
            print(f"Database error in DBManager: {e}")
            print(f"Query: {query}")
            print(f"Params: {params}")
            if not is_transaction_part:
                self.conn.rollback()
            raise # أعد رفع الخطأ ليتم التعامل معه في الطبقات الأعلى