# core/session_manager.py

class SessionManager:
    _current_user = None
    _auth_manager = None # يمكن الاحتفاظ به إذا كانت هناك وظائف أخرى في AuthManager قد تحتاجها الجلسة

    @staticmethod
    def initialize(auth_manager_instance):
        if SessionManager._auth_manager is None: # لا يزال من الجيد تهيئة AuthManager إذا كانت هناك استخدامات أخرى له
            SessionManager._auth_manager = auth_manager_instance
            print("SessionManager: Initialized with AuthManager.")

    @staticmethod
    def login(user_id, username, full_name, roles_details): # تأكد من أنك تمرر roles_details هنا
        SessionManager._current_user = {
            "id": user_id,
            "username": username,
            "full_name": full_name,
            "roles_details": roles_details # تخزين تفاصيل الأدوار والصلاحيات
        }
        # أضف طباعة للتأكد من محتوى roles_details عند التخزين
        print(f"SessionManager: User logged in: {username} (ID: {user_id}). Stored roles_details: {roles_details}")

    @staticmethod
    def logout():
        if SessionManager._current_user:
            print(f"SessionManager: User logged out: {SessionManager._current_user.get('username', 'N/A')}")
        SessionManager._current_user = None

    @staticmethod
    def get_current_user_id():
        return SessionManager._current_user["id"] if SessionManager._current_user else None

    @staticmethod
    def get_current_user_details():
        return SessionManager._current_user

    @staticmethod
    def has_permission(permission_key: str) -> bool:
        """
        يتحقق مما إذا كان المستخدم الحالي لديه الصلاحية المطلوبة
        بناءً على roles_details المخزنة في الجلسة.
        """
        if not SessionManager._current_user:
            print(f"SessionManager (has_permission): No user logged in. Check for '{permission_key}' failed.")
            return False

        roles_details = SessionManager._current_user.get("roles_details", [])
        if not roles_details:
            print(f"SessionManager (has_permission): No roles_details found for user '{SessionManager._current_user.get('username')}'. Check for '{permission_key}' failed.")
            return False

        # للطباعة والتنقيح، يمكنك عرض الصلاحيات التي يتم البحث فيها
        # print(f"SessionManager (has_permission): Checking for '{permission_key}' in roles: {roles_details}")

        for role in roles_details:
            permissions_in_role = role.get("permissions", [])
            for perm_dict in permissions_in_role:
                if isinstance(perm_dict, dict) and perm_dict.get("permission_key") == permission_key:
                    # print(f"SessionManager (has_permission): Permission '{permission_key}' FOUND in role '{role.get('name')}'.")
                    return True
        
        print(f"SessionManager (has_permission): Permission '{permission_key}' NOT FOUND for user '{SessionManager._current_user.get('username')}'.")
        return False

# ... (باقي الكود للاختبار إذا أردت تحديثه ليعكس هذا التغيير) ...
# قسم للتشغيل التجريبي البسيط لـ SessionManager نفسه (اختياري)
if __name__ == '__main__':
    print("Simple test for core/session_manager.py with direct permission checking")
    
    # لا نحتاج لـ AuthManager وهمي هنا إذا كانت has_permission لا تعتمد عليه مباشرة
    # SessionManager.initialize(None) # أو يمكنك تمرير AuthManager إذا كنت لا تزال تستخدمه لأغراض أخرى

    # محاكاة تسجيل الدخول
    # هذه هي البيانات التي أظهرتها مخرجات التنقيح لديك، بما في ذلك الصلاحية المطلوبة
    admin_roles_details_from_log = [{'id': 1, 'name': 'admin', 'permissions': [
        {'permission_key': 'users.manage'}, {'permission_key': 'users.view'}, 
        # ... (صلاحيات أخرى) ...
        {'permission_key': 'cashbank.accounts.view'}, 
        {'permission_key': 'cashbank.accounts.manage'}, # الصلاحية المطلوبة
        # ... (باقي الصلاحيات) ...
        {'permission_key': 'system.settings.view'}
    ]}]

    SessionManager.login(user_id=1, username="admin", full_name="Admin User", roles_details=admin_roles_details_from_log)

    print("\nCurrent User ID:", SessionManager.get_current_user_id())
    # print("Current User Details:", SessionManager.get_current_user_details()) # قد يكون المخرج طويلاً

    print("\nChecking 'cashbank.accounts.manage' permission:", SessionManager.has_permission('cashbank.accounts.manage')) # يجب أن يكون True
    print("Checking 'users.manage' permission:", SessionManager.has_permission('users.manage')) # يجب أن يكون True
    print("Checking 'nonexistent.permission' permission:", SessionManager.has_permission('nonexistent.permission')) # يجب أن يكون False

    SessionManager.logout()
    print("\nCurrent User ID after logout:", SessionManager.get_current_user_id())
    print("Has 'cashbank.accounts.manage' permission after logout?", SessionManager.has_permission('cashbank.accounts.manage')) # يجب أن يكون False