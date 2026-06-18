# core/auth_manager.py

import bcrypt
import json # For AuditLog details
import sqlite3 # لإضافة معالجة sqlite3.Row في بعض الدوال


class AuthManager:
    def __init__(self):
        from .db_manager import DBManager

        self.db_manager = DBManager()



    def get_password_policy(self):
        """تجلب إعدادات سياسة كلمة المرور الحالية من قاعدة البيانات."""
        query = "SELECT setting_key, setting_value FROM PasswordPolicySettings"
        rows = self.db_manager.execute_query(query, fetch_all=True)
        
        # تحويل النتائج إلى قاموس مع تحويل الأنواع
        policy = {}
        if rows:
            for row in rows:
                key = row['setting_key']
                value = row['setting_value']
                if key in ['min_length', 'password_expiry_days']:
                    policy[key] = int(value)
                else: # للحقول المنطقية
                    policy[key] = True if value == '1' else False
        
        # التأكد من وجود قيم افتراضية إذا كانت قاعدة البيانات فارغة
        defaults = {
            "min_length": 8, "require_uppercase": True, "require_lowercase": True,
            "require_digit": True, "require_special_char": False, "password_expiry_days": 90
        }
        defaults.update(policy) # دمج القيم من قاعدة البيانات فوق القيم الافتراضية
        return defaults

    def set_password_policy(self, settings):
        """تحفظ إعدادات سياسة كلمة المرور في قاعدة البيانات."""
        self.db_manager.begin_transaction()
        try:
            for key, value in settings.items():
                # تحويل القيم المنطقية إلى 1 أو 0 للحفظ
                if isinstance(value, bool):
                    db_value = '1' if value else '0'
                else:
                    db_value = str(value)
                
                query = "INSERT OR REPLACE INTO PasswordPolicySettings (setting_key, setting_value) VALUES (?, ?)"
                self.db_manager.execute_query(query, (key, db_value), is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            print("Password policy updated successfully.")
            return True
        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Failed to update password policy: {e}")
            raise # إعادة رفع الخطأ للمعالجة في الواجهة
    

    def get_2fa_settings(self):
        """تجلب إعدادات المصادقة الثنائية (2FA) من قاعدة البيانات وتعيدها كقاموس منظم."""
        query = "SELECT setting_key, setting_value FROM TwoFactorAuthSettings"
        rows = self.db_manager.execute_query(query, fetch_all=True)

        # القيم الافتراضية في حال كانت قاعدة البيانات فارغة
        settings = {
            "enabled": False,
            "force_for_admins": False,
            "available_methods": {
                "email": True,
                "sms": False,
                "app": True
            }
        }

        if not rows:
            return settings

        # تحويل البيانات من قاعدة البيانات إلى قاموس منظم
        db_settings = {row['setting_key']: row['setting_value'] for row in rows}
        
        settings["enabled"] = db_settings.get('enabled') == '1'
        settings["force_for_admins"] = db_settings.get('force_for_admins') == '1'
        settings["available_methods"]["email"] = db_settings.get('method_email_enabled') == '1'
        settings["available_methods"]["sms"] = db_settings.get('method_sms_enabled') == '1'
        settings["available_methods"]["app"] = db_settings.get('method_app_enabled') == '1'
        
        return settings

    def set_2fa_settings(self, settings):
        """تحفظ إعدادات المصادقة الثنائية (2FA) في قاعدة البيانات."""
        # تحويل القاموس المنظم إلى قائمة من الأزواج (key, value)
        settings_to_save = [
            ('enabled', '1' if settings.get('enabled') else '0'),
            ('force_for_admins', '1' if settings.get('force_for_admins') else '0'),
            ('method_email_enabled', '1' if settings.get('available_methods', {}).get('email') else '0'),
            ('method_sms_enabled', '1' if settings.get('available_methods', {}).get('sms') else '0'),
            ('method_app_enabled', '1' if settings.get('available_methods', {}).get('app') else '0')
        ]

        self.db_manager.begin_transaction()
        try:
            for key, value in settings_to_save:
                query = "INSERT OR REPLACE INTO TwoFactorAuthSettings (setting_key, setting_value) VALUES (?, ?)"
                self.db_manager.execute_query(query, (key, value), is_transaction_part=True)
            
            self.db_manager.commit_transaction()
            print("2FA settings updated successfully in the database.")
            return True
        except Exception as e:
            self.db_manager.rollback_transaction()
            print(f"Failed to update 2FA settings in the database: {e}")
            raise # إعادة رفع الخطأ للمعالجة في الواجهة
        
    def get_all_table_names(self):
        """
        تجلب قائمة بأسماء جميع الجداول في قاعدة البيانات ما عدا جداول SQLite الداخلية.
        """
        query = "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
        try:
            rows = self.db_manager.execute_query(query, fetch_all=True)
            return [row['name'] for row in rows] if rows else []
        except Exception as e:
            print(f"Error fetching all table names: {e}")
            return []
        
    def get_distinct_audit_log_values(self, column_name):
        """
        تجلب قائمة بالقيم الفريدة من عمود محدد في جدول AuditLog.
        تستخدم لجلب أنواع الأنشطة المسجلة فعلياً.
        """
        if column_name not in ["activity_type", "table_name"]:
            return [] # حماية من الحقن
        
        query = f"SELECT DISTINCT {column_name} FROM AuditLog WHERE {column_name} IS NOT NULL ORDER BY {column_name};"
        try:
            rows = self.db_manager.execute_query(query, fetch_all=True)
            return [row[column_name] for row in rows] if rows else []
        except Exception as e:
            print(f"Error fetching distinct values for {column_name}: {e}")
            return []

    def _log_activity(self, user_id, activity_type, table_name=None, record_id=None, details=None):
        """Helper function to log user activity."""
        try:
            details_json = json.dumps(details) if details is not None else None
            query = """
                INSERT INTO AuditLog (user_id, activity_type, table_name, record_id, details)
                VALUES (?, ?, ?, ?, ?)
            """
            # لا حاجة لـ get_last_rowid هنا
            self.db_manager.execute_query(query, (user_id, activity_type, table_name, record_id, details_json))
        except Exception as e:
            print(f"Error logging activity: {e}")

    def hash_password(self, plain_password):
        if not plain_password:
            return None
        password_bytes = plain_password.encode("utf-8")
        salt = bcrypt.gensalt()
        hashed_bytes = bcrypt.hashpw(password_bytes, salt)
        return hashed_bytes.decode("utf-8")

    def verify_password(self, plain_password, hashed_password_str):
        if not plain_password or not hashed_password_str:
            return False
        password_bytes = plain_password.encode("utf-8")
        hashed_password_bytes = hashed_password_str.encode("utf-8")
        return bcrypt.checkpw(password_bytes, hashed_password_bytes)

    def authenticate_user(self, username, plain_password):
        if not username or not plain_password:
            return None
        query = "SELECT id, username, password_hash, full_name, email, is_active, default_role_id FROM Users WHERE username = ? AND is_active = 1"
        user_row = self.db_manager.execute_query(query, (username,), fetch_one=True)

        if user_row:
            hashed_password_from_db = user_row["password_hash"]
            if self.verify_password(plain_password, hashed_password_from_db):
                user_id = user_row["id"] # جلب user_id هنا
                self._log_activity(user_id, "LOGIN_SUCCESS", details={"username": username})
                user_details_dict = dict(user_row)
                user_details_dict["roles_details"] = self.get_user_roles_with_permissions_structure(user_id)
                print(f"DEBUG: roles_details in authenticate_user for user {username}: {user_details_dict['roles_details']}")

                return user_details_dict
            else:
                # إذا لم يتم العثور على المستخدم، user_row ستكون None
                # لذا نحتاج للتحقق من وجودها قبل محاولة جلب user_row["id"]
                # إذا لم يتم العثور على المستخدم أصلاً، user_id لـ _log_activity يجب أن يكون None
                logged_user_id = user_row["id"] if user_row else None
                self._log_activity(logged_user_id, "LOGIN_FAILURE", details={"username": username, "reason": "Password mismatch"})
                print(f"AuthManager: Password mismatch for user {username}")
                return None
        else:
            # المستخدم غير موجود أو غير نشط
            self._log_activity(None, "LOGIN_FAILURE", details={"username": username, "reason": "User not found or inactive"})
            print(f"AuthManager: User {username} not found or not active.")
            return None


    def get_user_roles_with_permissions_structure(self, user_id):
        """
        تجلب أدوار المستخدم مع قائمة صلاحيات لكل دور بالهيكل المطلوب لـ SessionManager.
        """
        user_roles_raw = self.get_user_roles(user_id) # يفترض أن هذه تعيد قائمة من sqlite3.Row أو قواميس
        roles_details_structured = []
        if user_roles_raw:
            # تأكد من أن user_roles_raw هي قائمة من قواميس أو حولها
            user_roles_dicts = [dict(r) if isinstance(r, sqlite3.Row) or hasattr(r, 'keys') else r for r in user_roles_raw]

            for role_raw in user_roles_dicts:
                # استخدام .get() لزيادة الأمان عند الوصول لمفتاح 'id'
                role_id = role_raw.get("id")
                role_name = role_raw.get("name") # أو role_raw.get("role_name") حسب الاستعلام في get_user_roles

                if role_id is not None:
                    permissions_raw = self.get_role_permissions(role_id) # يفترض أن هذه تعيد قائمة من sqlite3.Row أو قواميس

                    permissions_for_role = []
                    if permissions_raw:
                         # تأكد من أن permissions_raw هي قائمة من قواميس أو حولها
                         permissions_dicts = [dict(p) if isinstance(p, sqlite3.Row) or hasattr(p, 'keys') else p for p in permissions_raw]

                         for p_raw in permissions_dicts:
                            # استخدام .get() لزيادة الأمان
                            permission_key = p_raw.get("permission_key")
                            if permission_key is not None:
                                permissions_for_role.append({"permission_key": permission_key}) # أضف أي تفاصيل أخرى تحتاجها

                    roles_details_structured.append({
                        "id": role_id,
                        "name": role_name,
                        "permissions": permissions_for_role
                    })
        return roles_details_structured


    # --- User Management ---
    def create_user(self, username, plain_password, full_name, email=None, default_role_id=None, created_by_user_id=None):
        if not username or not plain_password or not full_name:
            print("AuthManager: Username, password, and full name are required.")
            return None
        is_valid, message = self.validate_password_complexity(plain_password)
        if not is_valid:
            print(f"AuthManager: Password for new user '{username}' does not meet policy: {message}")
            # يمكنك إرجاع الرسالة لعرضها في الواجهة
            raise ValueError(message) 
        if self.db_manager.execute_query("SELECT id FROM Users WHERE username = ?", (username,), fetch_one=True):
            print(f"AuthManager: Username \'{username}\' already exists.")
            return None
        if email and self.db_manager.execute_query("SELECT id FROM Users WHERE email = ?", (email,), fetch_one=True):
            print(f"AuthManager: Email \'{email}\' already exists.")
            return None

        hashed_password = self.hash_password(plain_password)
        if not hashed_password:
            print("AuthManager: Failed to hash password.")
            return None

        query = """
            INSERT INTO Users (username, password_hash, full_name, email, default_role_id, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
        """
        params = (username, hashed_password, full_name, email, default_role_id)
        # لا حاجة لـ get_last_rowid هنا - DBManager ترجعه تلقائياً لعمليات INSERT
        user_id = self.db_manager.execute_query(query, params)

        if user_id:
            # استخدام .get() هنا أيضاً لتجنب خطأ إذا كان default_role_id هو 0 أو None بشكل غير متوقع
            if default_role_id is not None: # تأكد من أن default_role_id موجود قبل محاولة تعيينه
                self.assign_user_role(user_id, default_role_id, assigner_user_id=created_by_user_id)
            self._log_activity(created_by_user_id, "USER_CREATED", table_name="Users", record_id=user_id, details={"username": username, "full_name": full_name, "email": email, "default_role_id": default_role_id})
            print(f"AuthManager: User \'{username}\' created successfully with ID: {user_id}")
            return user_id
        else:
            print(f"AuthManager: Failed to create user \'{username}\'.")
            # يجب أن تقوم DBManager برمي استثناء إذا فشل الإدراج
            return None

    def get_all_users_summary(self):
        query = """
            SELECT u.id, u.username, u.full_name, u.email, u.is_active, GROUP_CONCAT(r.name) as roles
            FROM Users u
            LEFT JOIN UserRoles ur ON u.id = ur.user_id
            LEFT JOIN Roles r ON ur.role_id = r.id
            GROUP BY u.id, u.username, u.full_name, u.email, u.is_active
            ORDER BY u.full_name
        """
        # ترجع قائمة من sqlite3.Row، حيث حقل 'roles' هو نص
        return self.db_manager.execute_query(query, fetch_all=True)

    def get_user_details(self, user_id):
        query = "SELECT id, username, full_name, email, is_active, default_role_id, last_login_at FROM Users WHERE id = ?"
        user_row = self.db_manager.execute_query(query, (user_id,), fetch_one=True)
        if user_row:
            user_dict = dict(user_row)
            # هذه الدالة get_user_roles ترجع قائمة من sqlite3.Row أو قواميس للأدوار
            user_dict["roles"] = self.get_user_roles(user_id)
            return user_dict
        return None

    def update_user(self, user_id, data, updated_by_user_id=None):
        """ data is a dict with fields to update, e.g., {"full_name": "New Name", "email": "new@example.com"} """
        if not data:
            return False

        fields = []
        params = []
        update_details = {} # لتسجيل تفاصيل التحديث في AuditLog

        for key, value in data.items():
            # تأكد من أن المفتاح موجود في الجدول وقابل للتحديث
            if key in ["full_name", "email", "is_active", "default_role_id"]:
                fields.append(f"{key} = ?")
                params.append(value)
                update_details[key] = value # تسجيل التغيير
            elif key == "password" and value: # Handle password change
                is_valid, message = self.validate_password_complexity(value)
                if not is_valid:
                    print(f"AuthManager: New password for user ID {user_id} does not meet policy: {message}")
                    raise ValueError(message)
                hashed_password = self.hash_password(value)
                if hashed_password:
                    fields.append("password_hash = ?")
                    params.append(hashed_password)
                    update_details["password_changed"] = True # تسجيل أن كلمة المرور تم تغييرها
                else:
                    print("AuthManager: Failed to hash new password during update.")
                    return False # Or handle error differently

        if not fields:
            print("AuthManager: No valid fields to update for user.")
            return False

        query = f"UPDATE Users SET {', '.join(fields)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
        params.append(user_id)

        # لا حاجة لـ get_last_rowid هنا - عمليات UPDATE لا ترجع last_rowid
        success = self.db_manager.execute_query(query, tuple(params))
        # DBManager.execute_query ترجع عدد الصفوف المتأثرة أو True/False للنجاح/الفشل
        # في حالة التحديث، النجاح يعني أن عدد الصفوف المتأثرة أكبر من 0
        if success is not None and success > 0: # التأكد من أن هناك صفوف تأثرت بالتحديث
            self._log_activity(updated_by_user_id, "USER_UPDATED", table_name="Users", record_id=user_id, details=update_details)
            print(f"AuthManager: User ID {user_id} updated.")
            return True # تم التحديث بنجاح
        else:
             print(f"AuthManager: User ID {user_id} update resulted in no changes or failed.")
             return False # فشل التحديث أو لم يتم تغيير أي شيء

    def activate_deactivate_user(self, user_id, is_active, updated_by_user_id=None):
        # استخدم دالة update_user لتغيير حالة is_active
        return self.update_user(user_id, {"is_active": 1 if is_active else 0}, updated_by_user_id=updated_by_user_id)

    def delete_user(self, user_id, deleted_by_user_id=None):
        # Consider soft delete (is_active = 0) vs hard delete
        # For now, hard delete. Ensure ON DELETE CASCADE is set for UserRoles.
        query = "DELETE FROM Users WHERE id = ?"
        # لا حاجة لـ get_last_rowid هنا - عمليات DELETE لا ترجع last_rowid
        success = self.db_manager.execute_query(query, (user_id,))
        # DBManager.execute_query ترجع عدد الصفوف المتأثرة أو True/False للنجاح/الفشل
        # في حالة الحذف، النجاح يعني أن عدد الصفوف المتأثرة أكبر من 0
        if success is not None and success > 0: # التأكد من أنه تم حذف صف واحد على الأقل
            self._log_activity(deleted_by_user_id, "USER_DELETED", table_name="Users", record_id=user_id)
            print(f"AuthManager: User ID {user_id} deleted.")
            return True # تم الحذف بنجاح
        else:
             print(f"AuthManager: User ID {user_id} could not be deleted or did not exist.")
             return False # فشل الحذف

    # --- Role Management ---
    def create_role(self, role_name, description=None, created_by_user_id=None):
        if not role_name:
            print("AuthManager: Role name is required.")
            return None
        # التحقق مما إذا كان اسم الدور موجوداً بالفعل
        if self.db_manager.execute_query("SELECT id FROM Roles WHERE name = ?", (role_name,), fetch_one=True):
            print(f"AuthManager: Role \'{role_name}\' already exists.")
            return None

        query = "INSERT INTO Roles (name, description) VALUES (?, ?)"
        # --- التصحيح هنا: إزالة الوسيط get_last_rowid ---
        # DBManager.execute_query سترجع lastrowid تلقائياً لعمليات INSERT
        role_id = self.db_manager.execute_query(query, (role_name, description))
        # --- نهاية التصحيح ---

        if role_id:
            self._log_activity(created_by_user_id, "ROLE_CREATED", table_name="Roles", record_id=role_id, details={"name": role_name, "description": description})
            print(f"AuthManager: Role \'{role_name}\' created successfully with ID: {role_id}")
            return role_id
        else:
             print(f"AuthManager: Failed to create role \'{role_name}\'.")
             # يجب أن تقوم DBManager برمي استثناء إذا فشل الإدراج
             return None


    def get_all_roles(self):
        # ترجع قائمة من sqlite3.Row
        return self.db_manager.execute_query("SELECT id, name, description FROM Roles ORDER BY name", fetch_all=True)

    def get_role_details(self, role_id):
        query = "SELECT id, name, description FROM Roles WHERE id = ?"
        role_row = self.db_manager.execute_query(query, (role_id,), fetch_one=True)
        if role_row:
            role_dict = dict(role_row)
            # هذه الدالة get_role_permissions ترجع قائمة من sqlite3.Row أو قواميس للصلاحيات
            role_dict["permissions"] = self.get_role_permissions(role_id)
            return role_dict
        return None

    def update_role(self, role_id, role_name=None, description=None, updated_by_user_id=None):
        fields = []
        params = []
        update_details = {} # لتسجيل تفاصيل التحديث

        if role_name:
            fields.append("name = ?")
            params.append(role_name)
            update_details["name"] = role_name
        if description is not None: # Allow empty description to be saved
            fields.append("description = ?")
            params.append(description)
            update_details["description"] = description # تسجيل التغيير

        if not fields:
            print("AuthManager: No valid fields to update for role.")
            return False

        query = f"UPDATE Roles SET {', '.join(fields)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
        params.append(role_id)
        # لا حاجة لـ get_last_rowid هنا
        success = self.db_manager.execute_query(query, tuple(params))
        # DBManager.execute_query ترجع عدد الصفوف المتأثرة أو True/False
        if success is not None and success > 0:
            self._log_activity(updated_by_user_id, "ROLE_UPDATED", table_name="Roles", record_id=role_id, details=update_details)
            print(f"AuthManager: Role ID {role_id} updated.")
            return True
        else:
             print(f"AuthManager: Role ID {role_id} update resulted in no changes or failed.")
             return False


    def delete_role(self, role_id, deleted_by_user_id=None):
        # Ensure ON DELETE CASCADE for UserRoles and RolePermissions
        query = "DELETE FROM Roles WHERE id = ?"
        # لا حاجة لـ get_last_rowid هنا
        success = self.db_manager.execute_query(query, (role_id,))
        # DBManager.execute_query ترجع عدد الصفوف المتأثرة أو True/False
        if success is not None and success > 0:
            self._log_activity(deleted_by_user_id, "ROLE_DELETED", table_name="Roles", record_id=role_id)
            print(f"AuthManager: Role ID {role_id} deleted.")
            return True
        else:
            print(f"AuthManager: Role ID {role_id} could not be deleted or did not exist.")
            return False


    # --- User-Role Assignment ---
    def assign_user_role(self, user_id, role_id, assigner_user_id=None):
        try:
            query = "INSERT INTO UserRoles (user_id, role_id) VALUES (?, ?)"
            # لا حاجة لـ get_last_rowid هنا - DBManager ترجعه تلقائياً لعمليات INSERT (ولكن القيمة لن تُستخدم هنا)
            self.db_manager.execute_query(query, (user_id, role_id))
            self._log_activity(assigner_user_id, "USER_ROLE_ASSIGNED", table_name="UserRoles", details={"user_id": user_id, "role_id": role_id})
            return True
        except sqlite3.IntegrityError as e: # Catch potential integrity errors if already assigned
            print(f"Error assigning role {role_id} to user {user_id}: Role is already assigned.")
            return False
        except Exception as e:
            print(f"Error assigning role {role_id} to user {user_id}: {e}")
            return False

    def remove_user_role(self, user_id, role_id, remover_user_id=None):
        query = "DELETE FROM UserRoles WHERE user_id = ? AND role_id = ?"
        # لا حاجة لـ get_last_rowid هنا
        success = self.db_manager.execute_query(query, (user_id, role_id))
        # DBManager.execute_query ترجع عدد الصفوف المتأثرة أو True/False
        if success is not None and success > 0:
             self._log_activity(remover_user_id, "USER_ROLE_REMOVED", table_name="UserRoles", details={"user_id": user_id, "role_id": role_id})
             print(f"AuthManager: Role {role_id} removed from user {user_id}.")
             return True
        else:
             print(f"AuthManager: Role {role_id} was not assigned to user {user_id} or removal failed.")
             return False


    def get_user_roles(self, user_id):
        query = "SELECT r.id, r.name FROM Roles r JOIN UserRoles ur ON r.id = ur.role_id WHERE ur.user_id = ?"
         # ترجع قائمة من sqlite3.Row
        return self.db_manager.execute_query(query, (user_id,), fetch_all=True)

    # --- Permission Management (assuming Permissions table is populated) ---
    def get_all_permissions(self):
        # ترجع قائمة من sqlite3.Row
        return self.db_manager.execute_query("SELECT id, permission_key, description, module_name FROM Permissions ORDER BY module_name, permission_key", fetch_all=True)

    def get_role_permissions(self, role_id):
        query = "SELECT p.id, p.permission_key, p.description, p.module_name FROM Permissions p JOIN RolePermissions rp ON p.id = rp.permission_id WHERE rp.role_id = ?"
         # ترجع قائمة من sqlite3.Row
        return self.db_manager.execute_query(query, (role_id,), fetch_all=True)

    def assign_permission_to_role(self, role_id, permission_id, assigner_user_id=None):
        try:
            query = "INSERT INTO RolePermissions (role_id, permission_id) VALUES (?, ?)"
            # لا حاجة لـ get_last_rowid هنا
            self.db_manager.execute_query(query, (role_id, permission_id))
            self._log_activity(assigner_user_id, "ROLE_PERMISSION_ASSIGNED", table_name="RolePermissions", details={"role_id": role_id, "permission_id": permission_id})
            return True
        except sqlite3.IntegrityError as e: # Catch potential integrity errors if already assigned
            print(f"Error assigning permission {permission_id} to role {role_id}: Permission is already assigned.")
            return False
        except Exception as e:
            print(f"Error assigning permission {permission_id} to role {role_id}: {e}")
            return False


    def revoke_permission_from_role(self, role_id, permission_id, revoker_user_id=None):
        query = "DELETE FROM RolePermissions WHERE role_id = ? AND permission_id = ?"
        # لا حاجة لـ get_last_rowid هنا
        success = self.db_manager.execute_query(query, (role_id, permission_id))
         # DBManager.execute_query ترجع عدد الصفوف المتأثرة أو True/False
        if success is not None and success > 0:
             self._log_activity(revoker_user_id, "ROLE_PERMISSION_REVOKED", table_name="RolePermissions", details={"role_id": role_id, "permission_id": permission_id})
             print(f"AuthManager: Permission {permission_id} revoked from role {role_id}.")
             return True
        else:
             print(f"AuthManager: Permission {permission_id} was not assigned to role {role_id} or revocation failed.")
             return False

     


        # إضافة إلى auth_manager.py
    def validate_password_complexity(self, password):
        """(النسخة المحدثة) التحقق من تعقيد كلمة المرور وفقاً للسياسات المحفوظة في قاعدة البيانات."""
        policy = self.get_password_policy()
        
        if len(password) < policy.get("min_length", 8):
            return False, f"كلمة المرور يجب أن تكون {policy.get('min_length', 8)} أحرف على الأقل."

        errors = []
        if policy.get("require_uppercase", True) and not any(c.isupper() for c in password):
            errors.append("حروف كبيرة (A-Z)")
        
        if policy.get("require_lowercase", True) and not any(c.islower() for c in password):
            errors.append("حروف صغيرة (a-z)")
            
        if policy.get("require_digit", True) and not any(c.isdigit() for c in password):
            errors.append("أرقام (0-9)")
            
        if policy.get("require_special_char", False) and all(c.isalnum() for c in password):
            errors.append("رموز خاصة (!@#$%)")

        if errors:
            return False, "كلمة المرور يجب أن تحتوي على: " + "، ".join(errors)

        return True, "كلمة المرور مقبولة"

    def check_password_expiry(self, user_id):
        """التحقق من انتهاء صلاحية كلمة المرور."""
        query = "SELECT password_expiry_date FROM Users WHERE id = ?"
        result = self.db_manager.execute_query(query, (user_id,), fetch_one=True)
        
        if result and result["password_expiry_date"]:
            import datetime
            expiry_date = datetime.datetime.strptime(result["password_expiry_date"], "%Y-%m-%d %H:%M:%S")
            if expiry_date < datetime.datetime.now():
                return True  # كلمة المرور منتهية الصلاحية
        
        return False  # كلمة المرور سارية

    # --- Authorization Check ---
    def user_has_permission(self, user_id, permission_key):
        if not user_id or not permission_key:
            return False

        # First, check if user is active
        user_active_check_row = self.db_manager.execute_query("SELECT is_active FROM Users WHERE id = ?", (user_id,), fetch_one=True)
        # التأكد من وجود المستخدم وأن حقل is_active موجود وقيمته 1 (نشط)
        if not user_active_check_row or not user_active_check_row["is_active"]:
            return False # User not found, not active, or data structure unexpected

        query = """
            SELECT COUNT(p.id)
            FROM Permissions p
            JOIN RolePermissions rp ON p.id = rp.permission_id
            JOIN UserRoles ur ON rp.role_id = ur.role_id
            WHERE ur.user_id = ? AND p.permission_key = ?
        """
        result = self.db_manager.execute_query(query, (user_id, permission_key), fetch_one=True)
        # التأكد من أن النتيجة موجودة وأن القيمة في العمود الأول (COUNT(*)) أكبر من 0
        return result is not None and result[0] > 0
    

        # إضافة إلى auth_manager.py
    def get_audit_logs(self, filters=None, page=1, page_size=50):
        """جلب سجل الأنشطة مع إمكانية التصفية والترتيب."""
        base_query = """
            SELECT al.id, al.activity_type, al.table_name, al.record_id, 
                al.details, al.timestamp, u.username, u.full_name
            FROM AuditLog al
            LEFT JOIN Users u ON al.user_id = u.id
        """
        
        where_clauses = []
        params = []
        
        if filters:
            if filters.get("user_id"):
                where_clauses.append("al.user_id = ?")
                params.append(filters["user_id"])
            
            if filters.get("activity_type"):
                where_clauses.append("al.activity_type = ?")
                params.append(filters["activity_type"])
            
            if filters.get("table_name"):
                where_clauses.append("al.table_name = ?")
                params.append(filters["table_name"])
            
            if filters.get("date_from"):
                where_clauses.append("al.timestamp >= ?")
                params.append(filters["date_from"])
            
            if filters.get("date_to"):
                where_clauses.append("al.timestamp <= ?")
                params.append(filters["date_to"])
        
        if where_clauses:
            base_query += " WHERE " + " AND ".join(where_clauses)
        
        base_query += " ORDER BY al.timestamp DESC"
        
        # إضافة الترقيم الصفحي
        limit_query = f" LIMIT {page_size} OFFSET {(page - 1) * page_size}"
        
        # جلب إجمالي عدد السجلات للترقيم الصفحي
        count_query = f"SELECT COUNT(*) as total FROM ({base_query})"
        total_count = self.db_manager.execute_query(count_query, tuple(params), fetch_one=True)
        
        # جلب البيانات
        data_query = base_query + limit_query
        logs = self.db_manager.execute_query(data_query, tuple(params), fetch_all=True)
        
        return {
            "logs": logs,
            "total": total_count["total"] if total_count else 0,
            "page": page,
            "page_size": page_size,
            "total_pages": (total_count["total"] + page_size - 1) // page_size if total_count else 0
        }


    # Example Usage (for testing, can be removed or commented out)
    # تم نقل قسم التشغيل التجريبي المباشر إلى ملفات الواجهات أو main.py
    # لضمان الفصل بين طبقة المنطق وطبقة الواجهة.

    # if __name__ == "__main__":
    #    ... (كود الاختبار تم حذفه أو نقله) ...

    def enable_two_factor_auth(self, user_id):
        """تفعيل المصادقة الثنائية للمستخدم."""
        import pyotp
        import json
        
        # إنشاء سر جديد للمصادقة الثنائية
        secret = pyotp.random_base32()
        
        # إنشاء رموز احتياطية
        backup_codes = [pyotp.random_base32()[:8] for _ in range(10)]
        backup_codes_json = json.dumps(backup_codes)
        
        query = """
            UPDATE Users
            SET two_factor_enabled = 1, two_factor_secret = ?, backup_codes = ?
            WHERE id = ?
        """
        
        self.db_manager.execute_query(query, (secret, backup_codes_json, user_id))
        
        # إنشاء رابط QR للمستخدم
        totp = pyotp.TOTP(secret)
        user = self.db_manager.execute_query("SELECT username FROM Users WHERE id = ?", (user_id,), fetch_one=True)
        provisioning_uri = totp.provisioning_uri(user["username"], issuer_name="نظام المحاسبة")
        
        return {
            "secret": secret,
            "provisioning_uri": provisioning_uri,
            "backup_codes": backup_codes
        }

    def verify_two_factor_code(self, user_id, code):
        """التحقق من رمز المصادقة الثنائية."""
        import pyotp
        import json
        
        query = "SELECT two_factor_secret, backup_codes FROM Users WHERE id = ? AND two_factor_enabled = 1"
        result = self.db_manager.execute_query(query, (user_id,), fetch_one=True)
        
        if not result or not result["two_factor_secret"]:
            return False
        
        # التحقق من رمز TOTP
        totp = pyotp.TOTP(result["two_factor_secret"])
        if totp.verify(code):
            return True
        
        # التحقق من الرموز الاحتياطية
        if result["backup_codes"]:
            backup_codes = json.loads(result["backup_codes"])
            if code in backup_codes:
                # إزالة الرمز الاحتياطي بعد استخدامه
                backup_codes.remove(code)
                
                query = "UPDATE Users SET backup_codes = ? WHERE id = ?"
                self.db_manager.execute_query(query, (json.dumps(backup_codes), user_id))
                
                return True
        
        return False
        
    def check_ip_restriction(self, user_id, ip_address):
        """التحقق من تقييد العنوان IP للمستخدم."""
        # جلب أدوار المستخدم
        user_roles = self.get_user_roles(user_id)
        role_ids = [role["id"] for role in user_roles]
        
        # التحقق من القيود على مستوى المستخدم
        user_restrictions = self.db_manager.execute_query(
            "SELECT ip_address, is_allowed FROM IPRestrictions WHERE user_id = ?",
            (user_id,),
            fetch_all=True
        )
        
        # التحقق من القيود على مستوى الأدوار
        role_restrictions = []
        if role_ids:
            placeholders = ", ".join(["?"] * len(role_ids))
            role_restrictions = self.db_manager.execute_query(
                f"SELECT ip_address, is_allowed FROM IPRestrictions WHERE role_id IN ({placeholders})",
                tuple(role_ids),
                fetch_all=True
            )
        
        # دمج القيود
        all_restrictions = list(user_restrictions) + list(role_restrictions)
        
        if not all_restrictions:
            return True  # لا توجد قيود
        
        # التحقق من القيود
        for restriction in all_restrictions:
            # دعم أنماط IP مثل 192.168.1.*
            import re
            pattern = restriction["ip_address"].replace(".", "\\.").replace("*", ".*")
            if re.match(f"^{pattern}$", ip_address):
                return restriction["is_allowed"] == 1
        
        return True  # السماح افتراضياً إذا لم تتطابق أي قيود
    
    def check_time_restriction(self, user_id):
        """التحقق من تقييد الوقت للمستخدم."""
        import datetime
        
        now = datetime.datetime.now()
        current_day = now.weekday()  # 0 (الاثنين) إلى 6 (الأحد)
        current_time = now.strftime("%H:%M")
        
        # تحويل من تنسيق Python (0=الاثنين) إلى تنسيق قاعدة البيانات (0=الأحد)
        db_current_day = (current_day + 1) % 7
        
        # جلب أدوار المستخدم
        user_roles = self.get_user_roles(user_id)
        role_ids = [role["id"] for role in user_roles]
        
        # التحقق من القيود على مستوى المستخدم
        user_restrictions = self.db_manager.execute_query(
            "SELECT day_of_week, start_time, end_time FROM TimeRestrictions WHERE user_id = ?",
            (user_id,),
            fetch_all=True
        )
        
        # التحقق من القيود على مستوى الأدوار
        role_restrictions = []
        if role_ids:
            placeholders = ", ".join(["?"] * len(role_ids))
            role_restrictions = self.db_manager.execute_query(
                f"SELECT day_of_week, start_time, end_time FROM TimeRestrictions WHERE role_id IN ({placeholders})",
                tuple(role_ids),
                fetch_all=True
            )
        
        # دمج القيود
        all_restrictions = list(user_restrictions) + list(role_restrictions)
        
        if not all_restrictions:
            return True  # لا توجد قيود
        
        # التحقق من القيود
        for restriction in all_restrictions:
            if restriction["day_of_week"] == db_current_day:
                if restriction["start_time"] <= current_time <= restriction["end_time"]:
                    return True  # الوقت ضمن الفترة المسموح بها
        
        return False  # الوقت خارج الفترات المسموح بها
    

  