import sqlite3
import os
# Assuming db_manager.py and auth_manager.py are in the same directory or accessible in PYTHONPATH
from core.db_manager import DBManager
from core.auth_manager import AuthManager # Corrected import path


# Ensure the database path is set correctly
def ensure_admin_role_and_user():
    auth = AuthManager()
    db = DBManager()

    print("Ensuring Permissions table is populated...")
    # Simplified: Assuming permissions are already in database_setup_updated.py
    # If not, they should be added here or by running the relevant part of database_setup_updated.py
    # For this step, we focus on role and user creation/assignment.

    # 1. Ensure 'admin' role exists
    admin_role_name = "admin"
    admin_role_description = "Administrator with full access"
    admin_role = db.execute_query("SELECT id FROM Roles WHERE name = ?", (admin_role_name,), fetch_one=True)
    admin_role_id = None

    if admin_role:
        admin_role_id = admin_role["id"]
        print(f"Role \'{admin_role_name}\' already exists with ID: {admin_role_id}")
    else:
        print(f"Role \'{admin_role_name}\' not found, creating it...")
        # Use direct SQL as auth.create_role might have print statements we don't want during setup script
        try:
            admin_role_id = db.execute_query("INSERT INTO Roles (name, description) VALUES (?, ?)", (admin_role_name, admin_role_description))
            if admin_role_id:
                print(f"Role \'{admin_role_name}\' created successfully with ID: {admin_role_id}")
            else:
                print(f"Failed to create role \'{admin_role_name}\'. Attempting to fetch again in case of race condition or other issue.")
                admin_role_check = db.execute_query("SELECT id FROM Roles WHERE name = ?", (admin_role_name,), fetch_one=True)
                if admin_role_check:
                    admin_role_id = admin_role_check["id"]
                    print(f"Role \'{admin_role_name}\' found after re-check with ID: {admin_role_id}")
                else:
                    print(f"Critical error: Could not create or find role \'{admin_role_name}\'.")
                    return
        except Exception as e:
            print(f"Error creating role \'{admin_role_name}\': {e}")
            # Check if it was created despite error (e.g. UNIQUE constraint if run twice)
            admin_role_check = db.execute_query("SELECT id FROM Roles WHERE name = ?", (admin_role_name,), fetch_one=True)
            if admin_role_check:
                admin_role_id = admin_role_check["id"]
                print(f"Role \'{admin_role_name}\' found after error with ID: {admin_role_id}")
            else:
                print(f"Critical error: Role \'{admin_role_name}\' not created and not found after error.")
                return

    # 2. Ensure 'admin' user exists and is assigned to the admin role
    admin_username = "admin"
    admin_password = "adminP@sswOrd123!" # Default password, ensure this is secure or changed
    admin_full_name = "Administrator"
    admin_email = "admin@system.local"

    admin_user = db.execute_query("SELECT id FROM Users WHERE username = ?", (admin_username,), fetch_one=True)
    admin_user_id = None

    if admin_user:
        admin_user_id = admin_user["id"]
        print(f"User \'{admin_username}\' already exists with ID: {admin_user_id}")
    else:
        print(f"User \'{admin_username}\' not found, creating it...")
        hashed_password = auth.hash_password(admin_password)
        if not hashed_password:
            print(f"Failed to hash password for \'{admin_username}\'.")
            return
        try:
            admin_user_id = db.execute_query(
                "INSERT INTO Users (username, password_hash, full_name, email, is_active, default_role_id) VALUES (?, ?, ?, ?, 1, ?)",
                (admin_username, hashed_password, admin_full_name, admin_email, admin_role_id)
            )
            if admin_user_id:
                print(f"User \'{admin_username}\' created successfully with ID: {admin_user_id}")
            else:
                # Re-check if user was created, as lastrowid might not be reliable with all sqlite versions/drivers for default_role_id setup
                admin_user_check = db.execute_query("SELECT id FROM Users WHERE username = ?", (admin_username,), fetch_one=True)
                if admin_user_check:
                    admin_user_id = admin_user_check["id"]
                    print(f"User \'{admin_username}\' found after re-check with ID: {admin_user_id}")
                else:
                    print(f"Critical error: Could not create or find user \'{admin_username}\'.")
                    return
        except Exception as e:
            print(f"Error creating user \'{admin_username}\': {e}")
            admin_user_check = db.execute_query("SELECT id FROM Users WHERE username = ?", (admin_username,), fetch_one=True)
            if admin_user_check:
                admin_user_id = admin_user_check["id"]
                print(f"User \'{admin_username}\' found after error with ID: {admin_user_id}")
            else:
                print(f"Critical error: User \'{admin_username}\' not created and not found after error.")
                return

    # 3. Assign admin role to admin user if not already assigned
    if admin_user_id and admin_role_id:
        user_role_exists = db.execute_query("SELECT user_id FROM UserRoles WHERE user_id = ? AND role_id = ?", (admin_user_id, admin_role_id), fetch_one=True)
        if user_role_exists:
            print(f"User \'{admin_username}\' already assigned to role \'{admin_role_name}\'.")
        else:
            print(f"Assigning role \'{admin_role_name}\' to user \'{admin_username}\'...")
            try:
                db.execute_query("INSERT INTO UserRoles (user_id, role_id) VALUES (?, ?)", (admin_user_id, admin_role_id))
                print(f"Role \'{admin_role_name}\' assigned to user \'{admin_username}\' successfully.")
            except Exception as e:
                print(f"Error assigning role \'{admin_role_name}\' to user \'{admin_username}\': {e}")
    else:
        print("Cannot assign role to user due to missing admin_user_id or admin_role_id.")

    # 4. Ensure all permissions exist and are assigned to the admin role
    # This part is complex and relies on the Permissions table being populated correctly.
    # The original database_setup_updated.py has a populate_initial_security_data which does this.
    # We will call a simplified version or assume it's done by database_setup_updated.py's main execution.
    print("\nPermissions setup for admin role:")
    all_permissions = db.execute_query("SELECT id FROM Permissions", fetch_all=True)
    if not all_permissions:
        print("Permissions table is empty. Please run the permission population part of database_setup_updated.py first.")
        # Here you might call a function from database_setup_updated.py to populate permissions if it's modularized
        # For now, we'll assume permissions are populated by the main setup script.
        # populate_permissions_if_empty() # Placeholder for a more robust solution
        # Re-fetch permissions after attempting to populate
        # all_permissions = db.execute_query("SELECT id FROM Permissions", fetch_all=True)
        # if not all_permissions:
        #     print("Critical: Permissions table still empty after attempting population.")
        #     return

    if admin_role_id and all_permissions:
        print(f"Assigning all available permissions to role ID {admin_role_id} (\'{admin_role_name}\')...")
        assigned_count = 0
        skipped_count = 0
        for perm in all_permissions:
            permission_id = perm["id"]
            # Check if already assigned
            existing_assignment = db.execute_query(
                "SELECT role_id FROM RolePermissions WHERE role_id = ? AND permission_id = ?", 
                (admin_role_id, permission_id), 
                fetch_one=True
            )
            if not existing_assignment:
                try:
                    db.execute_query("INSERT INTO RolePermissions (role_id, permission_id) VALUES (?, ?)", (admin_role_id, permission_id))
                    assigned_count += 1
                except Exception as e:
                    print(f"Error assigning permission ID {permission_id} to role ID {admin_role_id}: {e}")
            else:
                skipped_count +=1
        print(f"Assigned {assigned_count} new permissions to role \'{admin_role_name}\'. Skipped {skipped_count} already assigned permissions.")
    elif not all_permissions:
        print("No permissions found in the database to assign.")
    else:
        print("Admin role ID not found, cannot assign permissions.")

if __name__ == "__main__":
    # First, ensure tables are created by running the main setup script if they don't exist.
    # This script assumes tables (Users, Roles, Permissions, UserRoles, RolePermissions) exist.
    # from database_setup_updated import create_security_tables # This should be run once.
    # create_security_tables() # Make sure this uses the correct 'name' for Roles table.
    
    # Then, ensure admin role, user, and permissions are set up.
    ensure_admin_role_and_user()
    print("\nAdmin role and user setup process completed.")

    # Verify by fetching admin details again
    print("\nVerifying admin user details and permissions after setup:")
    db_manager = DBManager()
    admin_user_details = db_manager.execute_query("SELECT * FROM Users WHERE username = 'admin'", fetch_one=True)
    if admin_user_details:
        print(f"Admin User: {dict(admin_user_details)}")
        auth_manager = AuthManager()
        permissions = auth_manager.user_has_permission(admin_user_details['id'], 'users.manage') # Example permission
        print(f"Admin has 'users.manage' permission: {permissions}")
        
        admin_role_id_query = db_manager.execute_query("SELECT id FROM Roles WHERE name = 'admin'", fetch_one=True)
        if admin_role_id_query:
            admin_role_id_val = admin_role_id_query['id']
            role_perms = auth_manager.get_role_permissions(admin_role_id_val)
            print(f"Permissions for admin role (ID {admin_role_id_val}): {len(role_perms)} permissions found.")
            # for p in role_perms:
            #     print(dict(p))
    else:
        print("Admin user not found after setup.")

