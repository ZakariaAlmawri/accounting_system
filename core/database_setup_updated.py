import sqlite3
import os
import sys
from datetime import datetime # تأكد من استيراد datetime
from .auth_manager import AuthManager # <-- استخدم هذا الاستيراد

# متغير عام لتخزين المسار الصحيح لقاعدة البيانات
DB_PATH = None

def set_database_path(path):
    """
    تقوم هذه الدالة بتعيين المسار العالمي لقاعدة البيانات الذي ستستخدمه جميع الدوال.
    """
    global DB_PATH
    DB_PATH = path
    print(f"DB_SETUP: Database path has been set to: {DB_PATH}")
#CURRENT_FILE_PATH = os.path.abspath(__file__) # المسار الكامل لـ database_setup_updated.py
#CORE_DIR = os.path.dirname(CURRENT_FILE_PATH) # مسار مجلد core
#PROJECT_ROOT_DIR = os.path.dirname(CORE_DIR) # مسار المجلد الجذر (accounting_system)
#if PROJECT_ROOT_DIR not in sys.path:
 #   sys.path.insert(0, PROJECT_ROOT_DIR)
  #  print(f"DB_SETUP: Added to sys.path: {PROJECT_ROOT_DIR}")
# --- نهاية تعديل مسار بايثون ---

# الآن يجب أن يعمل الاستيراد القياسي من core

# تحديد مسار قاعدة البيانات بشكل مركزي
#DATABASE_FOLDER = os.path.join(PROJECT_ROOT_DIR, 'database')

#if not os.path.exists(DATABASE_FOLDER):
    #os.makedirs(DATABASE_FOLDER)
    #print(f"DB_SETUP: Created database folder: {DATABASE_FOLDER}")

#persistent_db_path = os.path.join(DATABASE_FOLDER, 'accounting_system.db')

# ... (باقي تعريفات الدوال execute_query, execute_script, create_tables) ...

# هذه الأسماء والأكواد يمكن تعديلها حسب نظام الترميز الخاص بك
COA_TYPE_NAME_ASSET = "Assets" # يجب أن يكون هذا النوع موجودًا بالفعل من create_accounting_core_tables
COA_TYPE_NAME_BANK_OPERATIONAL = "Bank Operational Account"
COA_TYPE_NAME_CASH_OPERATIONAL = "Cash Operational Account"

# أكواد الحسابات الأب في شجرة الحسابات
PARENT_COA_CASH_AND_BANK_GROUP_CODE = "110000" # النقدية والبنوك (مجموعة رئيسية)
PARENT_COA_CASH_AND_BANK_GROUP_NAME = "النقدية وما في حكمها"

PARENT_COA_BANK_ACCOUNTS_GROUP_CODE = "111000" # حسابات البنوك (المجموعة الفرعية للبنوك)
PARENT_COA_BANK_ACCOUNTS_GROUP_NAME = "حسابات البنوك (مجموعة)"

PARENT_COA_CASH_ACCOUNTS_GROUP_CODE = "112000" # حسابات الصناديق (المجموعة الفرعية للصناديق)
PARENT_COA_CASH_ACCOUNTS_GROUP_NAME = "حسابات الصناديق (مجموعة)"
# ---------------------------------------------------------------------------------



def execute_query(query, params=(), fetch_one=False, fetch_all=False, return_last_row_id=False):
    """
    Helper function to execute a query with options to fetch data.
    """
    conn = None
    result = None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("PRAGMA foreign_keys = ON;")
        cursor = conn.cursor()
        cursor.execute(query, params)
        
        if fetch_one:
            result = cursor.fetchone()
        elif fetch_all:
            result = cursor.fetchall()
        
        if return_last_row_id:
            result = cursor.lastrowid

        conn.commit()
        return result
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        print(f"Query: {query}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()

def execute_script(script):
    """Helper function to execute a SQL script (multiple statements)."""
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("PRAGMA foreign_keys = ON;")
        cursor = conn.cursor()
        cursor.executescript(script)
        conn.commit()
    except sqlite3.Error as e:
        print(f"Database error during script execution: {e}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()

def create_general_tables():
    script = """
    CREATE TABLE IF NOT EXISTS Currencies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        currency_code TEXT NOT NULL UNIQUE,
        currency_name TEXT NOT NULL,
        symbol TEXT,
        exchange_rate NUMERIC NOT NULL DEFAULT 1,
        is_base_currency INTEGER NOT NULL DEFAULT 0,
        is_active INTEGER NOT NULL DEFAULT 1, -- Added based on previous task
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS PaymentTerms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        days_due INTEGER DEFAULT 0,
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    """
    execute_script(script)
    print("General tables (Currencies, PaymentTerms) created or already exist.")

def create_security_tables():
    """Creates security related tables: Users, Roles, Permissions."""
    script = """
    CREATE TABLE IF NOT EXISTS Users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        email TEXT UNIQUE,
        is_active INTEGER NOT NULL DEFAULT 1,
        -- is_admin INTEGER NOT NULL DEFAULT 0, -- Removed, admin status will be role-based
        default_role_id INTEGER, -- Optional: can be used for new users
        last_login_at TEXT,
        failed_login_attempts INTEGER DEFAULT 0,
        account_locked_until TEXT,
        password_expiry_date TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        two_factor_enabled INTEGER NOT NULL DEFAULT 0,
        two_factor_secret TEXT,
        backup_codes TEXT,
        FOREIGN KEY (default_role_id) REFERENCES Roles(id) ON DELETE SET NULL
    );

    CREATE TABLE IF NOT EXISTS Roles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE, -- Consistent with auth_manager.py
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS UserRoles (
        user_id INTEGER NOT NULL,
        role_id INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (user_id, role_id),
        FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE,
        FOREIGN KEY (role_id) REFERENCES Roles(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS Permissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        permission_key TEXT NOT NULL UNIQUE, -- e.g., 'users.create', 'sales.invoice.view'
        description TEXT,
        module_name TEXT, -- e.g., 'User Management', 'Sales'
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS RolePermissions (
        role_id INTEGER NOT NULL,
        permission_id INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        permission_level_id INTEGER,
        PRIMARY KEY (role_id, permission_id),
        FOREIGN KEY (role_id) REFERENCES Roles(id) ON DELETE CASCADE,
        FOREIGN KEY (permission_id) REFERENCES Permissions(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS AuditLog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        activity_type TEXT NOT NULL, -- e.g., 'LOGIN_SUCCESS', 'USER_CREATED', 'INVOICE_UPDATED'
        table_name TEXT,    -- Name of the table affected
        record_id INTEGER,  -- ID of the record affected
        details TEXT,       -- JSON string or descriptive text of the change
        ip_address TEXT,
        user_agent TEXT,
        timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE SET NULL -- Keep log even if user is deleted
    );
    """
    execute_script(script)
    print("Security tables (Users, Roles, UserRoles, Permissions, RolePermissions, AuditLog) created or already exist.")

def create_accounting_core_tables():
    script = """
    CREATE TABLE IF NOT EXISTS AccountTypes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            base_type TEXT NOT NULL CHECK (base_type IN ('Assets', 'Liabilities', 'Equity', 'Revenue', 'Expenses')),
            normal_balance TEXT NOT NULL CHECK (normal_balance IN ('Debit', 'Credit')),
            description TEXT
    );
     
        
        
    CREATE TABLE IF NOT EXISTS ChartOfAccounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_code TEXT NOT NULL UNIQUE,
            account_name TEXT NOT NULL,
            account_type_id INTEGER NOT NULL,
            parent_account_id INTEGER, -- يمكن أن يكون NULL للحسابات الرئيسية جدًا
            currency_id INTEGER, -- عملة الحساب (قد تكون مهمة للحسابات البنكية أو متعددة العملات)
            is_sub_account INTEGER DEFAULT 1, -- هل هو حساب فرعي تحليلي (1) أم حساب تجميعي (0)؟
            is_active INTEGER DEFAULT 1,
            is_control_account INTEGER DEFAULT 0 NOT NULL, -- ADD THIS LINE
            allow_manual_entry INTEGER DEFAULT 1, -- هل يسمح بإدخال قيود يدوية عليه؟
            description TEXT,
            created_by_user_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_by_user_id INTEGER,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (account_type_id) REFERENCES AccountTypes(id) ON DELETE RESTRICT,
            FOREIGN KEY (parent_account_id) REFERENCES ChartOfAccounts(id) ON DELETE CASCADE, -- إذا حذف الأب، تحذف الفروع
            FOREIGN KEY (currency_id) REFERENCES Currencies(id) ON DELETE SET NULL,
            FOREIGN KEY (created_by_user_id) REFERENCES Users(id) ON DELETE SET NULL,
            FOREIGN KEY (updated_by_user_id) REFERENCES Users(id) ON DELETE SET NULL,
            UNIQUE (parent_account_id, account_name) -- لمنع تكرار اسم الحساب تحت نفس الأب
        );
        CREATE INDEX IF NOT EXISTS idx_coa_parent_id ON ChartOfAccounts(parent_account_id);
        CREATE INDEX IF NOT EXISTS idx_coa_account_code ON ChartOfAccounts(account_code);
    
    

    CREATE TABLE IF NOT EXISTS AccountingPeriods (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        period_name TEXT NOT NULL,
        start_date TEXT NOT NULL ,
        end_date TEXT NOT NULL ,
        status TEXT NOT NULL, -- 'Open', 'Closed', 'Archived'
        description TEXT,
        closed_by_user_id INTEGER, 
        closed_at TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (closed_by_user_id) REFERENCES Users(id) ON DELETE SET NULL
    );
    """
    execute_script(script)
    print("Accounting core tables (AccountTypes, ChartOfAccounts, AccountingPeriods) created or already exist.")


def create_customer_vendor_tables():
    script = """
    CREATE TABLE IF NOT EXISTS CustomerCategories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS Customers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_code TEXT UNIQUE,
        full_name_company TEXT NOT NULL,
        primary_phone TEXT,
        email TEXT UNIQUE,
        address_street TEXT,
        address_city TEXT,
        address_country TEXT,
        address_postal_code TEXT,
        credit_limit NUMERIC DEFAULT 0,
        default_payment_term_id INTEGER,
        customer_category_id INTEGER,
        contact_person_name TEXT,
        contact_person_title TEXT,
        contact_person_phone TEXT,
        contact_person_email TEXT,
        notes TEXT,
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        ar_account_id INTEGER,
        FOREIGN KEY (ar_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (default_payment_term_id) REFERENCES PaymentTerms(id),
        FOREIGN KEY (customer_category_id) REFERENCES CustomerCategories(id)
    );

    CREATE TABLE IF NOT EXISTS VendorCategories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS Vendors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vendor_code TEXT UNIQUE,
        full_name_company TEXT NOT NULL,
        primary_phone TEXT,
        email TEXT UNIQUE,
        address_street TEXT,
        address_city TEXT,
        address_country TEXT,
        address_postal_code TEXT,
        default_payment_term_id INTEGER,
        vendor_category_id INTEGER,
        contact_person_name TEXT,
        contact_person_title TEXT,
        contact_person_phone TEXT,
        contact_person_email TEXT,
        notes TEXT,
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        ap_account_id INTEGER, 
        FOREIGN KEY (ap_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (default_payment_term_id) REFERENCES PaymentTerms(id),
        FOREIGN KEY (vendor_category_id) REFERENCES VendorCategories(id)
    );

    CREATE TABLE IF NOT EXISTS VendorBankAccounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vendor_id INTEGER NOT NULL,
        bank_name TEXT NOT NULL,
        account_number TEXT NOT NULL,
        iban TEXT,
        swift_code TEXT,
        is_default INTEGER NOT NULL DEFAULT 0,
        currency_id INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id) ON DELETE CASCADE
        FOREIGN KEY (currency_id) REFERENCES Currencies(id)
    );

    CREATE TABLE IF NOT EXISTS CustomerCurrencies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL,
        currency_id INTEGER NOT NULL,
        is_primary INTEGER NOT NULL DEFAULT 0, -- 1 for primary, 0 otherwise
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (customer_id, currency_id),
        FOREIGN KEY (customer_id) REFERENCES Customers(id) ON DELETE CASCADE,
        FOREIGN KEY (currency_id) REFERENCES Currencies(id)
    );

    CREATE TABLE IF NOT EXISTS VendorCurrencies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vendor_id INTEGER NOT NULL,
        currency_id INTEGER NOT NULL,
        is_primary INTEGER NOT NULL DEFAULT 0, -- 1 for primary, 0 otherwise
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (vendor_id, currency_id),
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id) ON DELETE CASCADE,
        FOREIGN KEY (currency_id) REFERENCES Currencies(id)
    );
    """
    execute_script(script)
    print("Customer and Vendor tables created or already exist.")

def create_inventory_item_tables():
    script = """
    CREATE TABLE IF NOT EXISTS ItemCategories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        category_code TEXT UNIQUE, -- <<-- حقل جديد
        description TEXT,
        parent_category_id INTEGER,
        default_revenue_account_id INTEGER, -- <<-- حقل جديد
        default_cogs_account_id INTEGER,    -- <<-- حقل جديد
        default_inventory_account_id INTEGER, -- <<-- حقل جديد
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (parent_category_id) REFERENCES ItemCategories(id),
        FOREIGN KEY (default_revenue_account_id) REFERENCES ChartOfAccounts(id), -- <<-- مفتاح خارجي
        FOREIGN KEY (default_cogs_account_id) REFERENCES ChartOfAccounts(id),    -- <<-- مفتاح خارجي
        FOREIGN KEY (default_inventory_account_id) REFERENCES ChartOfAccounts(id)  -- <<-- مفتاح خارجي
    );

    CREATE TABLE IF NOT EXISTS UnitOfMeasures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        abbreviation TEXT UNIQUE,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

   

    CREATE TABLE IF NOT EXISTS InventoryValuationMethods (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        method_name TEXT NOT NULL UNIQUE,
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS Items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_code TEXT NOT NULL UNIQUE,
        name_ar TEXT NOT NULL,
        name_en TEXT,
        description TEXT,
        item_category_id INTEGER NOT NULL,
        base_unit_of_measure_id INTEGER NOT NULL,
        item_type TEXT NOT NULL CHECK (item_type IN ('Stockable', 'Non-Stockable', 'Service')),
        valuation_method_id INTEGER, -- For Stockable items
        default_sale_price NUMERIC NOT NULL DEFAULT 0,
        default_purchase_price NUMERIC DEFAULT 0,
        preferred_vendor_id INTEGER,
        reorder_level REAL DEFAULT 0,
        reorder_quantity REAL DEFAULT 0,
        maximum_stock_level REAL,
        revenue_account_id INTEGER,
        cogs_account_id INTEGER,
        inventory_account_id INTEGER,
        expense_account_id INTEGER,
        sales_return_account_id INTEGER,
        purchase_return_account_id INTEGER,
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        created_by_user_id INTEGER, -- [إضافة جديدة] لتتبع من أنشأ الصنف
        updated_by_user_id INTEGER, -- [إضافة جديدة] لتتبع من عدل الصنف
        FOREIGN KEY (item_category_id) REFERENCES ItemCategories(id),
        FOREIGN KEY (base_unit_of_measure_id) REFERENCES UnitOfMeasures(id),
        FOREIGN KEY (valuation_method_id) REFERENCES InventoryValuationMethods(id),
        FOREIGN KEY (preferred_vendor_id) REFERENCES Vendors(id),
        FOREIGN KEY (revenue_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (cogs_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (inventory_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (expense_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (sales_return_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (purchase_return_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id), -- [إضافة جديدة]
        FOREIGN KEY (updated_by_user_id) REFERENCES Users(id) 
    );

    CREATE TABLE IF NOT EXISTS ItemImages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_id INTEGER NOT NULL,
        image_data_base64 TEXT NOT NULL,
        is_primary INTEGER NOT NULL DEFAULT 0,
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (item_id) REFERENCES Items(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS ItemBarcodes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_id INTEGER NOT NULL,
        barcode TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (item_id) REFERENCES Items(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS UnitOfMeasureConversions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_id INTEGER NOT NULL,
        from_uom_id INTEGER NOT NULL, -- معرف الوحدة المراد التحويل منها (مثلاً: كرتون)
        to_uom_id INTEGER NOT NULL,   -- معرف الوحدة المراد التحويل إليها (دائماً الوحدة الأساسية)
        conversion_factor NUMERIC NOT NULL, -- معامل التحويل (مثلاً: 24)
        purchase_price NUMERIC, -- سعر الشراء الخاص بهذه الوحدة (اختياري)
        sale_price NUMERIC,     -- سعر البيع الخاص بهذه الوحدة (اختياري)
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (item_id, from_uom_id), -- لا يمكن تعريف نفس الوحدة مرتين لنفس الصنف
        FOREIGN KEY (item_id) REFERENCES Items(id) ON DELETE CASCADE,
        FOREIGN KEY (from_uom_id) REFERENCES UnitOfMeasures(id) ON DELETE CASCADE,
        FOREIGN KEY (to_uom_id) REFERENCES UnitOfMeasures(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS Warehouses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        location TEXT,
        is_active INTEGER NOT NULL DEFAULT 1,
        chart_of_account_id INTEGER, -- <-- الحقل الجديد
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (chart_of_account_id) REFERENCES ChartOfAccounts(id) ON DELETE SET NULL -- <-- المفتاح الخارجي الجديد
    );

    CREATE TABLE IF NOT EXISTS ItemBatches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            warehouse_id INTEGER NOT NULL,
            quantity REAL NOT NULL,
            expiry_date TEXT, -- تاريخ انتهاء الصلاحية
            batch_number TEXT, -- رقم الدفعة
            production_date TEXT, -- تاريخ الإنتاج (اختياري)
            location_code TEXT, -- رمز الموقع داخل المخزن (اختياري)
            cost_price REAL, -- سعر التكلفة للوحدة في هذه الدفعة (اختياري)
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (item_id) REFERENCES Items(id),
            FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id)
        );
    """
    execute_script(script)
    print("Inventory and Item core tables created or already exist.")

def create_journal_tables():
    script = """
    CREATE TABLE IF NOT EXISTS Journals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        journal_number TEXT NOT NULL UNIQUE,
        journal_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        description TEXT NOT NULL,
        source_document_type TEXT,
        source_document_id INTEGER,
        accounting_period_id INTEGER,
        is_posted INTEGER NOT NULL DEFAULT 0,
        posted_by_user_id INTEGER,
        posted_at TEXT,
        is_reversed INTEGER NOT NULL DEFAULT 0,
        reversed_at TEXT,
        reversed_by_journal_id INTEGER,
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_by_user_id INTEGER, -- <<-- حقل مضاف
        updated_at TEXT,
        FOREIGN KEY (accounting_period_id) REFERENCES AccountingPeriods(id),
        FOREIGN KEY (posted_by_user_id) REFERENCES Users(id) ON DELETE SET NULL,
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id) ON DELETE SET NULL,
        FOREIGN KEY (updated_by_user_id) REFERENCES Users(id) ON DELETE SET NULL -- <<-- مفتاح خارجي مضاف

    );

    CREATE TABLE IF NOT EXISTS JournalEntryLines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        journal_id INTEGER NOT NULL,
        account_id INTEGER NOT NULL,
        debit_amount NUMERIC DEFAULT 0,
        credit_amount NUMERIC DEFAULT 0,
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (journal_id) REFERENCES Journals(id) ON DELETE CASCADE,
        FOREIGN KEY (account_id) REFERENCES ChartOfAccounts(id)
    );
    """
    execute_script(script)
    print("Journal tables (Journals, JournalEntryLines) created or already exist.")


def create_inventory_transaction_related_tables():
    script = """
    CREATE TABLE IF NOT EXISTS InventoryOpeningBalances (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        opening_date TEXT NOT NULL,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_in_selected_unit REAL NOT NULL,
        price_in_selected_unit NUMERIC NOT NULL,
        quantity_in_base_unit REAL NOT NULL, -- الكمية بعد التحويل للوحدة الأساسية
        -- حقول قديمة معدلة --
        unit_cost NUMERIC NOT NULL, -- سيمثل التكلفة المحسوبة للوحدة الأساسية
        total_value NUMERIC NOT NULL,
        journal_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id),
        FOREIGN KEY (journal_id) REFERENCES Journals(id)
    );
    CREATE TABLE IF NOT EXISTS InventoryTransactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        transaction_type TEXT NOT NULL,
        transaction_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        quantity_in REAL DEFAULT 0, -- يمثل الحركة بالوحدة الأساسية
        quantity_out REAL DEFAULT 0, -- يمثل الحركة بالوحدة الأساسية
        unit_cost NUMERIC, -- تكلفة الوحدة الأساسية
        total_value NUMERIC,
        reference_document_type TEXT,
        reference_document_id INTEGER,
        related_transaction_id INTEGER,
        journal_id INTEGER,
        notes TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (related_transaction_id) REFERENCES InventoryTransactions(id),
        FOREIGN KEY (journal_id) REFERENCES Journals(id)
    );

    CREATE TABLE IF NOT EXISTS ItemWarehouseStock (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        current_quantity REAL NOT NULL DEFAULT 0,
        average_cost NUMERIC,
        last_updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (item_id, warehouse_id),
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id)
    );

    CREATE TABLE IF NOT EXISTS StockCounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        warehouse_id INTEGER NOT NULL,
        count_date TEXT NOT NULL,
        status TEXT NOT NULL, -- الحالات المستخدمة: 'in_progress', 'completed', 'adjusted'
        notes TEXT,
        created_by_user_id INTEGER,
        completed_by_user_id INTEGER,           -- إضافة: لتخزين هوية من أكمل الجرد
        adjusted_by_user_id INTEGER,            -- إضافة: لتخزين هوية من قام بالتسوية
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        adjusted_at TEXT,                       -- إضافة: لتخزين تاريخ ووقت التسوية
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (completed_by_user_id) REFERENCES Users(id), -- إضافة: قيد المفتاح الأجنبي
        FOREIGN KEY (adjusted_by_user_id) REFERENCES Users(id)   -- إضافة: قيد المفتاح الأجنبي
    );

    CREATE TABLE IF NOT EXISTS StockCountDetails (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        stock_count_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        unit_of_measure_id INTEGER NOT NULL,
        counted_quantity_in_selected_unit REAL NOT NULL,
        system_quantity REAL NOT NULL,
        counted_quantity REAL NOT NULL,
        difference_quantity REAL,
        unit_cost_at_count NUMERIC,
        adjustment_transaction_id INTEGER,
        notes TEXT,
        FOREIGN KEY (stock_count_id) REFERENCES StockCounts(id) ON DELETE CASCADE,
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (adjustment_transaction_id) REFERENCES InventoryTransactions(id)
    );
    """
    execute_script(script)
    print("Inventory transaction-related tables created or already exist.")

def create_purchasing_tables():
    script = """
    CREATE TABLE IF NOT EXISTS PurchaseOrders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        po_number TEXT NOT NULL UNIQUE, 
        -- <<-- بداية التعديلات على حقول المستفيد
        payee_type TEXT, -- الأنواع: 'vendor', 'customer', 'account', 'external'
        payee_id INTEGER, -- معرف المورد أو العميل أو الحساب
        external_payee_name TEXT, -- اسم المستفيد الخارجي (إذا كان النوع 'external')
        vendor_id INTEGER, -- يبقى للربط مع الموردين بشكل خاص عند الحاجة والتوافقية
        -- <<-- نهاية التعديلات على حقول المستفيد   
        order_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        expected_delivery_date TEXT,
        currency_id INTEGER NOT NULL,
        total_amount NUMERIC NOT NULL DEFAULT 0,
        status TEXT NOT NULL, -- 'Draft', 'Approved', 'Partially Received', 'Fully Received', 'Billed', 'Cancelled', 'Closed'
        payment_term_id INTEGER,
        shipping_address TEXT,
        notes TEXT,
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        approved_by_user_id INTEGER,
        approved_at TEXT,
        updated_by_user_id INTEGER,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        cancelled_by_user_id INTEGER,
        cancelled_at TEXT,
        shipping_fees NUMERIC DEFAULT 0,
        customs_fees NUMERIC DEFAULT 0,
        insurance_fees NUMERIC DEFAULT 0,
        other_taxes_fees NUMERIC DEFAULT 0,
        shipping_account_id INTEGER,
        customs_account_id INTEGER,
        insurance_account_id INTEGER,
        other_taxes_account_id INTEGER,
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id) ON DELETE SET NULL, -- جعله يقبل NULL
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (payment_term_id) REFERENCES PaymentTerms(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (approved_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (updated_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (cancelled_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (shipping_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (customs_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (insurance_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (other_taxes_account_id) REFERENCES ChartOfAccounts(id)
    );

    CREATE TABLE IF NOT EXISTS PurchaseOrderItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        purchase_order_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        description TEXT,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_in_selected_unit REAL NOT NULL,
        price_in_selected_unit NUMERIC NOT NULL,
        quantity_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        discount_percentage NUMERIC DEFAULT 0,
        discount_amount NUMERIC DEFAULT 0,
        tax_rate NUMERIC DEFAULT 0,
        tax_amount NUMERIC DEFAULT 0,
        subtotal NUMERIC NOT NULL,
        total_line_amount NUMERIC NOT NULL,
        received_quantity REAL DEFAULT 0,
        billed_quantity REAL DEFAULT 0,
        warehouse_id INTEGER NOT NULL,
        landed_unit_cost NUMERIC,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (purchase_order_id) REFERENCES PurchaseOrders(id) ON DELETE CASCADE,
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id)
    );

    CREATE TABLE IF NOT EXISTS GoodsReceiptNotes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        grn_number TEXT NOT NULL UNIQUE,
        purchase_order_id INTEGER,
        -- <<-- بداية التعديلات على حقول المستفيد
        payee_type TEXT, -- الأنواع: 'vendor', 'customer', 'account', 'external'
        payee_id INTEGER, -- معرف المورد أو العميل أو الحساب
        external_payee_name TEXT, -- اسم المستفيد الخارجي
        vendor_id INTEGER, -- يبقى للربط مع الموردين بشكل خاص عند الحاجة
        -- <<-- نهاية التعديلات على حقول المستفيد
        receipt_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        warehouse_id INTEGER NOT NULL,
        status TEXT NOT NULL, -- 'Draft', 'Completed' (Approved), 'Billed', 'Cancelled'
        journal_id INTEGER,
        notes TEXT,
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_by_user_id INTEGER,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, 
        approved_by_user_id INTEGER,
        approved_at TEXT,
        FOREIGN KEY (purchase_order_id) REFERENCES PurchaseOrders(id),
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id) ON DELETE SET NULL, -- جعله يقبل NULL
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (journal_id) REFERENCES Journals(id) ON DELETE SET NULL,
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (updated_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (approved_by_user_id) REFERENCES Users(id)
    );


     CREATE TABLE IF NOT EXISTS GoodsReceiptNoteItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        goods_receipt_note_id INTEGER NOT NULL,
        purchase_order_item_id INTEGER,
        item_id INTEGER NOT NULL,
        description TEXT,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_received_in_selected_unit REAL NOT NULL,
        quantity_received_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        unit_cost NUMERIC NOT NULL,
        notes TEXT,
        inventory_transaction_id INTEGER,
        billed_quantity REAL DEFAULT 0,
        returned_quantity REAL DEFAULT 0,
        return_status TEXT DEFAULT 'Not Returned',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (goods_receipt_note_id) REFERENCES GoodsReceiptNotes(id) ON DELETE CASCADE,
        FOREIGN KEY (purchase_order_item_id) REFERENCES PurchaseOrderItems(id),
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id),
        FOREIGN KEY (inventory_transaction_id) REFERENCES InventoryTransactions(id)
    );

     CREATE TABLE IF NOT EXISTS VendorBills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bill_number TEXT NOT NULL UNIQUE,
        vendor_bill_number TEXT,
        -- <<-- بداية التعديلات على حقول المستفيد
        payee_type TEXT, -- الأنواع: 'vendor', 'customer', 'account', 'external'
        payee_id INTEGER, -- معرف المورد أو العميل أو الحساب
        external_payee_name TEXT, -- اسم المستفيد الخارجي
        vendor_id INTEGER, -- يبقى للربط مع الموردين بشكل خاص والتوافقية
        -- <<-- نهاية التعديلات على حقول المستفيد
        payment_account_id INTEGER,
        purchase_order_id INTEGER,
        bill_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        currency_id INTEGER NOT NULL,
        subtotal_amount NUMERIC NOT NULL DEFAULT 0,
        discount_amount NUMERIC DEFAULT 0,
        tax_amount NUMERIC DEFAULT 0,
        total_amount NUMERIC NOT NULL DEFAULT 0,
        amount_paid NUMERIC NOT NULL DEFAULT 0,
        status TEXT NOT NULL, -- 'Draft', 'Approved', 'Partially Paid', 'Paid', 'Cancelled'
        payment_term_id INTEGER,
        notes TEXT,
        bill_type TEXT DEFAULT 'Standard' CHECK (bill_type IN ('Standard', 'DirectPurchase')),
        journal_id INTEGER,
        created_by_user_id INTEGER,
        approved_by_user_id INTEGER,
        approval_date TEXT,
        updated_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (vendor_id, vendor_bill_number),
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id) ON DELETE SET NULL, -- تعديل ليقبل NULL
        FOREIGN KEY (payment_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (purchase_order_id) REFERENCES PurchaseOrders(id) ON DELETE SET NULL,
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (payment_term_id) REFERENCES PaymentTerms(id),
        FOREIGN KEY (journal_id) REFERENCES Journals(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (approved_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (updated_by_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS VendorBillItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vendor_bill_id INTEGER NOT NULL,
        goods_receipt_note_item_id INTEGER,
        item_id INTEGER NOT NULL,
        description TEXT,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_in_selected_unit REAL NOT NULL,
        price_in_selected_unit NUMERIC NOT NULL,
        quantity_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        warehouse_id INTEGER,
        purchase_order_item_id INTEGER,
        discount_percentage NUMERIC DEFAULT 0,
        discount_amount NUMERIC DEFAULT 0,
        tax_rate NUMERIC DEFAULT 0,
        tax_amount NUMERIC DEFAULT 0,
        subtotal NUMERIC NOT NULL,
        total_line_amount NUMERIC NOT NULL,
        account_id INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        returned_quantity REAL DEFAULT 0,
        return_status TEXT DEFAULT 'Not Returned',
        FOREIGN KEY (vendor_bill_id) REFERENCES VendorBills(id) ON DELETE CASCADE,
        FOREIGN KEY (goods_receipt_note_item_id) REFERENCES GoodsReceiptNoteItems(id),
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (purchase_order_item_id) REFERENCES PurchaseOrderItems(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (account_id) REFERENCES ChartOfAccounts(id)
    );
    

    CREATE TABLE IF NOT EXISTS VendorBillGRNLinks(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vendor_bill_id INTEGER NOT NULL,
        goods_receipt_note_id INTEGER NOT NULL,
        FOREIGN KEY (vendor_bill_id) REFERENCES VendorBills(id) ON DELETE CASCADE,
        FOREIGN KEY (goods_receipt_note_id) REFERENCES GoodsReceiptNotes(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS PurchaseReturns (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        return_number TEXT NOT NULL UNIQUE,
        vendor_ref_number TEXT, -- Vendor's reference for this return
        vendor_id INTEGER ,
        payee_type TEXT, 
        payee_id INTEGER, 
        external_payee_name TEXT,
        payment_account_id INTEGER, -- حساب الصندوق أو البنك لاستلام المبلغ المسترجع
        vendor_bill_id INTEGER, -- Optional: Link to the original vendor bill
        goods_receipt_note_id INTEGER, -- Optional: Link to original GRN if bill not present
        warehouse_id INTEGER NOT NULL, -- Warehouse from which items are returned
        currency_id INTEGER NOT NULL,
        return_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        subtotal_amount NUMERIC NOT NULL DEFAULT 0,
        discount_amount NUMERIC DEFAULT 0, -- Discount applied on the return total (if any)
        tax_amount NUMERIC DEFAULT 0, -- Tax amount reversed/credited
        total_amount NUMERIC NOT NULL DEFAULT 0, -- Total value of the return
        return_type TEXT NOT NULL CHECK (return_type IN ('direct', 'grn_based', 'bill_based')),
        reason TEXT,
        status TEXT NOT NULL, -- 'Draft', 'Approved', 'Refunded', 'Credited', 'Cancelled'
        restock_items INTEGER NOT NULL DEFAULT 1, -- Boolean: 1 if items are returned to stock, 0 otherwise
        journal_entry_id INTEGER, -- Link to Journal Entry for this return
        credit_note_id INTEGER, -- Link to VendorCreditNotes if generated
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_by_user_id INTEGER,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        approved_by_user_id INTEGER,
        approval_date TEXT,
        cancelled_by_user_id INTEGER,
        cancellation_date TEXT,
        cancellation_reason TEXT,
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id),
        FOREIGN KEY (vendor_bill_id) REFERENCES VendorBills(id),
        FOREIGN KEY (goods_receipt_note_id) REFERENCES GoodsReceiptNotes(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (journal_entry_id) REFERENCES Journals(id),
        FOREIGN KEY (credit_note_id) REFERENCES VendorCreditNotes(id) ON DELETE SET NULL,
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (updated_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (approved_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (cancelled_by_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS PurchaseReturnItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        purchase_return_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        vendor_bill_item_id INTEGER,
        goods_receipt_note_item_id INTEGER,
        description TEXT,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_returned_in_selected_unit REAL NOT NULL,
        price_in_selected_unit NUMERIC NOT NULL,
        quantity_returned_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        discount_percentage NUMERIC DEFAULT 0,
        discount_amount NUMERIC DEFAULT 0,
        tax_rate NUMERIC DEFAULT 0,
        total_line_amount NUMERIC NOT NULL,
        inventory_transaction_id INTEGER,
        notes TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (purchase_return_id) REFERENCES PurchaseReturns(id) ON DELETE CASCADE,
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (vendor_bill_item_id) REFERENCES VendorBillItems(id),
        FOREIGN KEY (goods_receipt_note_item_id) REFERENCES GoodsReceiptNoteItems(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id),
        FOREIGN KEY (inventory_transaction_id) REFERENCES InventoryTransactions(id)
    );

    CREATE TABLE IF NOT EXISTS PurchaseOrderStatusLog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        purchase_order_id INTEGER NOT NULL,
        old_status TEXT,
        new_status TEXT NOT NULL,
        changed_by_user_id INTEGER,
        changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        notes TEXT,
        FOREIGN KEY (purchase_order_id) REFERENCES PurchaseOrders(id) ON DELETE CASCADE,
        FOREIGN KEY (changed_by_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS GoodsReceiptStatusLog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        goods_receipt_id INTEGER NOT NULL,
        old_status TEXT,
        new_status TEXT NOT NULL,
        changed_by_user_id INTEGER,
        changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        notes TEXT,
        FOREIGN KEY (goods_receipt_id) REFERENCES GoodsReceiptNotes(id) ON DELETE CASCADE,
        FOREIGN KEY (changed_by_user_id) REFERENCES Users(id)
    );

    -- Trigger to prevent linking a GRN to more than one non-cancelled VendorBill
    -- This implies a one-to-one or one-to-many (if bills can be cancelled) relationship for GRN to Bill.
    -- If a GRN can be partially billed into multiple *active* bills, this trigger needs adjustment.

    
    CREATE INDEX IF NOT EXISTS idx_vendor_bills_grn ON VendorBills(goods_receipt_note_id);
    CREATE INDEX IF NOT EXISTS idx_purchase_returns_bill ON PurchaseReturns(vendor_bill_id);
    CREATE INDEX IF NOT EXISTS idx_purchase_returns_grn ON PurchaseReturns(goods_receipt_note_id);
    """
    execute_script(script)
    print("Purchasing tables created or updated.")


# في ملف: database_setup_updated.py

def create_print_settings_table():
    """(النسخة المحدثة) تنشئ جدول إعدادات الطباعة مع كل الخيارات المتقدمة والتصميم الجديد."""
    script = """
    CREATE TABLE IF NOT EXISTS PrintSettings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        setting_key TEXT NOT NULL UNIQUE,
        setting_value TEXT
    );

    -- إدراج القيم الافتراضية (القديمة والجديدة)
    INSERT OR IGNORE INTO PrintSettings (setting_key, setting_value) VALUES
        ('company_name', 'مؤسسة الرحيلي للمواد والبناء'),
        ('company_logo_path', ''),
        ('company_address', 'شارع تعز، صنعاء، اليمن'),
        ('company_phone', '777XXXXXX'),
        ('company_email', 'info@example.com'),
        ('company_website', 'www.example.com'), -- <<< حقل جديد
        ('company_tax_number', ''),
        ('invoice_footer', 'شكراً لتعاملكم معنا.'),
        
        -- === بداية الإعدادات المتقدمة الجديدة ===

        -- إعدادات الصفحة
        ('page_size', 'A4'),                     -- حجم الصفحة (A4, Letter, etc.)
        ('page_orientation', 'Portrait'),        -- اتجاه الصفحة (Portrait, Landscape)
        ('page_margin_top', '10'),               -- الهامش العلوي (بالملم)
        ('page_margin_bottom', '10'),            -- الهامش السفلي (بالملم)
        ('page_margin_right', '10'),             -- الهامش الأيمن (بالملم)
        ('page_margin_left', '10'),              -- الهامش الأيسر (بالملم)
        ('page_size_vouchers', 'A5'),        -- حجم طباعة السندات (صرف وقبض)
        ('page_size_invoices', 'A4'),        -- حجم طباعة الفواتير وعروض الأسعار


        -- إعدادات الترويسة
        ('header_show_logo', '1'),               -- إظهار الشعار (1=نعم, 0=لا)
        ('logo_alignment', 'right'),             -- محاذاة الشعار (right, center, left) - لم يعد يستخدم في التصميم الجديد
        ('logo_max_width', '150'),               -- أقصى عرض للشعار (بالبكسل)
        ('logo_max_height', '80'),               -- أقصى ارتفاع للشعار (بالبكسل)
        ('header_right_text', ''),               -- لم يعد يستخدم في التصميم الجديد
        ('header_center_text', ''),              -- لم يعد يستخدم في التصميم الجديد
        ('header_left_text', ''),                -- لم يعد يستخدم في التصميم الجديد
        
        -- إعدادات الخطوط والألوان (تم تحديث الألوان لتطابق الصورة)
        ('font_family', 'Cairo, sans-serif'),     -- عائلة الخطوط
        ('font_size_normal', '10'),               -- حجم الخط العادي (بالنقطة)
        ('font_size_large', '22'),                -- حجم الخط الكبير (للعناوين)
        ('primary_color', '#0d6efd'),             -- اللون الأساسي (الأزرق)
        ('secondary_color', '#343a40'),           -- اللون الثانوي (الأسود/الرمادي الداكن للنصوص)
        
        -- إعدادات التذييل
        ('footer_show_page_number', '1');         -- إظهار رقم الصفحة (1=نعم, 0=لا)
    """
    # Note: Assumes an execute_script function exists.
    execute_script(script) 
    print("PrintSettings table updated for the new design.")

def create_vendor_support_tables(): # New function for tables supporting returns/balance
    script = """
    CREATE TABLE IF NOT EXISTS VendorCreditNotes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        credit_note_number TEXT NOT NULL UNIQUE,
        vendor_id INTEGER NOT NULL,
        credit_date TEXT NOT NULL,
        purchase_return_id INTEGER UNIQUE, -- A CN is typically from one PR
        amount NUMERIC NOT NULL,
        description TEXT,
        status TEXT NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft', 'Approved', 'Applied', 'Cancelled')),
        journal_entry_id INTEGER,
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_by_user_id INTEGER,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        approved_by_user_id INTEGER,
        approval_date TEXT,
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id),
        FOREIGN KEY (purchase_return_id) REFERENCES PurchaseReturns(id) ON DELETE SET NULL,
        FOREIGN KEY (journal_entry_id) REFERENCES Journals(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (updated_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (approved_by_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS VendorTransactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vendor_id INTEGER NOT NULL,
        transaction_date TEXT NOT NULL,
        transaction_type TEXT NOT NULL CHECK (
            transaction_type IN ('bill', 'payment', 'credit_note', 'debit_note', 
                                 'bill_reversal', 'payment_reversal', 
                                 'credit_note_reversal', 'debit_note_reversal', 
                                 'opening_balance', 'adjustment')
        ),
        reference_id INTEGER, -- e.g., bill_id, payment_id, credit_note_id
        reference_type TEXT, -- e.g., 'VendorBill', 'PaymentVoucher', 'VendorCreditNote'
        amount NUMERIC NOT NULL, -- Positive for amounts increasing vendor payable, Negative for decreasing
        description TEXT,
        is_reversed INTEGER DEFAULT 0,
        reversed_transaction_id INTEGER,
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id) ON DELETE CASCADE,
        FOREIGN KEY (reversed_transaction_id) REFERENCES VendorTransactions(id) ON DELETE SET NULL,
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id)
    );
    -- Add index on VendorTransactions for performance
    CREATE INDEX IF NOT EXISTS idx_vendor_transactions_vendor_id ON VendorTransactions(vendor_id);
    """
    execute_script(script)
    print("Vendor support tables (CreditNotes, Transactions) created or updated.")



def create_sales_tables():
    script = """
    CREATE TABLE IF NOT EXISTS SalesQuotations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        quotation_number TEXT NOT NULL UNIQUE,
        customer_id INTEGER NOT NULL,
        warehouse_id INTEGER,               -- <<-- إضافة جديدة: المخزن المقترح
        quotation_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        expiry_date TEXT,
        currency_id INTEGER NOT NULL,
        total_amount NUMERIC NOT NULL DEFAULT 0,
        status TEXT NOT NULL, -- 'Draft', 'Sent', 'Accepted', 'Rejected', 'Expired'
        notes TEXT,
        payment_term_id INTEGER,
        created_by_user_id INTEGER,
        confirmed_by_user_id INTEGER,    -- <<-- عمود مضاف
        confirmed_at TEXT,               -- <<-- عمود مضاف
        cancelled_by_user_id INTEGER,    -- <<-- عمود مضاف
        cancelled_at TEXT,               -- <<-- عمود مضاف
        converted_to_so_id TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES Customers(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id), -- <<-- إضافة جديدة: المفتاح الخارجي للمخزن
        FOREIGN KEY (payment_term_id) REFERENCES PaymentTerms(id), -- <<-- مفتاح خارجي مضاف
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (confirmed_by_user_id) REFERENCES Users(id),   -- <<-- مفتاح خارجي مضاف
        FOREIGN KEY (cancelled_by_user_id) REFERENCES Users(id),   -- <<-- مفتاح خارجي مضاف
        FOREIGN KEY (converted_to_so_id) REFERENCES SalesOrders(id) -- <<-- مفتاح خارجي مضاف
  
    );

    CREATE TABLE IF NOT EXISTS SalesQuotationItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sales_quotation_id INTEGER NOT NULL,
        warehouse_id INTEGER,
        item_id INTEGER NOT NULL,
        description TEXT,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_in_selected_unit REAL NOT NULL,
        price_in_selected_unit NUMERIC NOT NULL,
        quantity_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        discount_percentage NUMERIC DEFAULT 0,
        discount_amount NUMERIC DEFAULT 0,
        tax_rate NUMERIC DEFAULT 0,
        tax_amount NUMERIC DEFAULT 0,
        total_line_amount NUMERIC NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sales_quotation_id) REFERENCES SalesQuotations(id) ON DELETE CASCADE,
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id)
    );


    CREATE TABLE IF NOT EXISTS SalesOrders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_number TEXT NOT NULL UNIQUE,
        sales_quotation_id INTEGER,
        customer_id INTEGER NOT NULL,
        order_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        expected_ship_date TEXT,
        shipping_address_street TEXT,
        shipping_address_city TEXT,
        shipping_address_country TEXT,
        currency_id INTEGER NOT NULL,
        total_amount NUMERIC NOT NULL DEFAULT 0,
        status TEXT NOT NULL, -- 'Draft', 'Confirmed', 'Partially Shipped', 'Fully Shipped', 'Invoiced', 'Cancelled'
        notes TEXT,
        warehouse_id INTEGER,
        created_by_user_id INTEGER,
        approved_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sales_quotation_id) REFERENCES SalesQuotations(id),
        FOREIGN KEY (customer_id) REFERENCES Customers(id),
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (approved_by_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS SalesOrderItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sales_order_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        description TEXT,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_ordered_in_selected_unit REAL NOT NULL,
        price_in_selected_unit NUMERIC NOT NULL,
        quantity_ordered_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        quantity_shipped_in_base_unit REAL DEFAULT 0,
        discount_percentage NUMERIC DEFAULT 0,
        discount_amount NUMERIC DEFAULT 0,
        tax_rate NUMERIC DEFAULT 0,
        tax_amount NUMERIC DEFAULT 0,
        total_line_amount NUMERIC NOT NULL,
        stock_reserved REAL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sales_order_id) REFERENCES SalesOrders(id) ON DELETE CASCADE,
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id)
    );


    CREATE TABLE IF NOT EXISTS DeliveryNotes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        delivery_note_number TEXT NOT NULL UNIQUE,
        sales_order_id INTEGER NOT NULL,
        customer_id INTEGER NOT NULL,
        ship_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        warehouse_id INTEGER NOT NULL,
        shipping_details TEXT,
        status TEXT NOT NULL, -- 'Draft', 'Shipped', 'Invoiced'
        notes TEXT,
        journal_id_cogs INTEGER REFERENCES Journals(id),
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sales_order_id) REFERENCES SalesOrders(id),
        FOREIGN KEY (customer_id) REFERENCES Customers(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS DeliveryNoteItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        delivery_note_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        sales_order_item_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_shipped_in_selected_unit REAL NOT NULL,
        quantity_shipped_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        inventory_transaction_id INTEGER, notes TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (delivery_note_id) REFERENCES DeliveryNotes(id) ON DELETE CASCADE,
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (sales_order_item_id) REFERENCES SalesOrderItems(id),
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id),
        FOREIGN KEY (inventory_transaction_id) REFERENCES InventoryTransactions(id)
    );

    CREATE TABLE IF NOT EXISTS DiscountPromotionRules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        discount_type TEXT NOT NULL, -- 'Percentage', 'Fixed Amount'
        discount_value NUMERIC NOT NULL,
        applicable_to TEXT, -- 'All Items', 'Specific Item', 'Category', 'Total Invoice'
        item_id INTEGER,
        item_category_id INTEGER,
        min_quantity REAL,
        min_amount NUMERIC,
        start_date TEXT,
        end_date TEXT,
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (item_category_id) REFERENCES ItemCategories(id)
    );

    CREATE TABLE IF NOT EXISTS SalesInvoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_number TEXT NOT NULL UNIQUE,
        sales_order_id INTEGER,
        delivery_note_id INTEGER,
        customer_id INTEGER,
        payee_type TEXT, -- سيخزن 'customer', 'vendor', 'account'
        payee_id INTEGER, -- سيخزن ID العميل أو المورد أو الحساب
        invoice_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        due_date TEXT,
        warehouse_id INTEGER,
        currency_id INTEGER NOT NULL,
        subtotal_amount NUMERIC NOT NULL DEFAULT 0,
        discount_id INTEGER,
        discount_amount NUMERIC DEFAULT 0,
        tax_amount NUMERIC DEFAULT 0,
        total_amount NUMERIC NOT NULL DEFAULT 0,
        amount_paid NUMERIC NOT NULL DEFAULT 0,
        amount_due NUMERIC NOT NULL DEFAULT 0,
        payment_method TEXT, -- 'Cash', 'Card', 'Bank Transfer', 'Wallet' (esp. for POS)
        cash_bank_account_id INTEGER, -- for POS direct payment
        status TEXT NOT NULL, -- 'Draft', 'Issued', 'Partially Paid', 'Paid', 'Cancelled', 'POS_Completed'
        invoice_type TEXT NOT NULL DEFAULT 'Standard', -- 'Standard', 'POS_Receipt'
        notes TEXT,
        journal_id_revenue INTEGER, -- Journal for Revenue & AR
        journal_id_cogs INTEGER, -- Journal for COGS & Inventory
        created_by_user_id INTEGER,
        posted_by_user_id INTEGER,    -- <<-- عمود مضاف
        posted_at TEXT,               -- <<-- عمود مضاف
        cancelled_by_user_id INTEGER, -- <<-- عمود مضاف (إذا كنت تريد تتبع من ألغى)
        cancellation_reason TEXT,     -- <<-- عمود مضاف (سبب الإلغاء)
        cancelled_at TEXT,            -- <<-- عمود مضاف (تاريخ الإلغاء)
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sales_order_id) REFERENCES SalesOrders(id),
        FOREIGN KEY (delivery_note_id) REFERENCES DeliveryNotes(id),
        FOREIGN KEY (customer_id) REFERENCES Customers(id) ON DELETE SET NULL,
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (discount_id) REFERENCES DiscountPromotionRules(id),
        FOREIGN KEY (cash_bank_account_id) REFERENCES BankAccounts(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (journal_id_revenue) REFERENCES Journals(id),
        FOREIGN KEY (journal_id_cogs) REFERENCES Journals(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (posted_by_user_id) REFERENCES Users(id),    -- <<-- مفتاح خارجي مضاف
        FOREIGN KEY (cancelled_by_user_id) REFERENCES Users(id)  -- <<-- مفتاح خارجي مضاف
  
    );

    CREATE TABLE IF NOT EXISTS SalesInvoiceItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sales_invoice_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        delivery_note_item_id INTEGER,
        sales_order_item_id INTEGER,
        item_id INTEGER NOT NULL,
        description TEXT,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_in_selected_unit REAL NOT NULL,
        price_in_selected_unit NUMERIC NOT NULL,
        quantity_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        discount_percentage NUMERIC DEFAULT 0,
        discount_amount NUMERIC DEFAULT 0,
        tax_rate NUMERIC DEFAULT 0,
        tax_amount NUMERIC DEFAULT 0,
        subtotal NUMERIC NOT NULL,
        total_line_amount NUMERIC NOT NULL,
        cogs_per_unit NUMERIC,
        inventory_transaction_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sales_invoice_id) REFERENCES SalesInvoices(id) ON DELETE CASCADE,
        FOREIGN KEY (sales_order_item_id) REFERENCES SalesOrderItems(id),
        FOREIGN KEY (delivery_note_item_id) REFERENCES DeliveryNoteItems(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id),
        FOREIGN KEY (inventory_transaction_id) REFERENCES InventoryTransactions(id)
    );

    CREATE TABLE IF NOT EXISTS SalesReturns (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        return_number TEXT NOT NULL UNIQUE,
        customer_id INTEGER NOT NULL,
        sales_invoice_id INTEGER,
        warehouse_id INTEGER, -- <<< أضف هذا السطر
        return_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        currency_id INTEGER NOT NULL,
        total_amount NUMERIC NOT NULL DEFAULT 0,
        reason TEXT,
        status TEXT NOT NULL, -- 'Draft', 'Approved', 'Refunded', 'Credited'
        restock_items INTEGER NOT NULL DEFAULT 1,
        journal_id_return INTEGER, -- Journal for Sales Return & AR/Cash
        journal_id_inventory INTEGER, -- Journal for Inventory & COGS adjustment
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        cancelled_by_user_id INTEGER,
        cancellation_date TEXT,
        cancellation_reason TEXT,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES Customers(id),
        FOREIGN KEY (sales_invoice_id) REFERENCES SalesInvoices(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id), -- <<< وأضف هذا السطر
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (journal_id_return) REFERENCES Journals(id),
        FOREIGN KEY (journal_id_inventory) REFERENCES Journals(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (cancelled_by_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS SalesReturnItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sales_return_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        sales_invoice_item_id INTEGER,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_returned_in_selected_unit REAL NOT NULL,
        price_in_selected_unit NUMERIC NOT NULL,
        quantity_returned_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        total_line_amount NUMERIC NOT NULL,
        inventory_transaction_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sales_return_id) REFERENCES SalesReturns(id) ON DELETE CASCADE,
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (sales_invoice_item_id) REFERENCES SalesInvoiceItems(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id),
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (inventory_transaction_id) REFERENCES InventoryTransactions(id)
    );
    """
    execute_script(script)
    print("Sales tables created or already exist.")


def create_financial_voucher_tables():
    # BankAccounts table must exist before these are created if cash_bank_account_id is NOT NULL
    # Assuming BankAccounts is part of Cash and Bank Management tables created before this function
    script = """
    CREATE TABLE IF NOT EXISTS ReceiptVouchers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        voucher_number TEXT NOT NULL UNIQUE,
        voucher_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        customer_id INTEGER,
        payer_name TEXT,
        amount_received NUMERIC NOT NULL,
        currency_id INTEGER NOT NULL,
        exchange_rate NUMERIC DEFAULT 1.0,
        payment_method TEXT NOT NULL, -- 'Cash', 'Check', 'Bank Transfer', 'Card', 'Wallet'
        equivalent_amount_received REAL,
        amount_received_base_currency NUMERIC,
        cash_bank_account_id INTEGER NOT NULL,
        check_number TEXT,
        total_amount_base REAL, 
        check_date TEXT,
        check_bank_name TEXT,
        description TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Draft', -- 'Draft', 'Posted', 'Cancelled'
        journal_id INTEGER,
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES Customers(id),
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (cash_bank_account_id) REFERENCES BankAccounts(id),
        FOREIGN KEY (journal_id) REFERENCES Journals(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS ReceiptVoucherDirectIncomeLines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        receipt_voucher_id INTEGER NOT NULL,
        chart_of_account_id INTEGER NOT NULL,
        amount NUMERIC NOT NULL,
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (receipt_voucher_id) REFERENCES ReceiptVouchers(id) ON DELETE CASCADE,
        FOREIGN KEY (chart_of_account_id) REFERENCES ChartOfAccounts(id)
    );

    CREATE TABLE IF NOT EXISTS ExchangeRates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        from_currency_id INTEGER NOT NULL,
        to_currency_id INTEGER NOT NULL,
        rate REAL NOT NULL,
        rate_date TEXT NOT NULL, -- تاريخ سعر الصرف
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(from_currency_id, to_currency_id, rate_date),
        FOREIGN KEY(from_currency_id) REFERENCES Currencies(id),
        FOREIGN KEY(to_currency_id) REFERENCES Currencies(id)
    );

    CREATE TABLE IF NOT EXISTS ReceiptVoucherInvoiceLinks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        receipt_voucher_id INTEGER NOT NULL,
        sales_invoice_id INTEGER NOT NULL,
        amount_applied NUMERIC NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (receipt_voucher_id) REFERENCES ReceiptVouchers(id) ON DELETE CASCADE,
        FOREIGN KEY (sales_invoice_id) REFERENCES SalesInvoices(id)
    );

    CREATE TABLE PaymentVouchers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        voucher_number TEXT NOT NULL UNIQUE,
        voucher_date DATE NOT NULL,
        payee_name TEXT NOT NULL,
        payee_type TEXT,
        vendor_id INTEGER,
        description TEXT,
        total_amount DECIMAL(15,2) NOT NULL,
        currency_id INTEGER NOT NULL,
        exchange_rate NUMERIC DEFAULT 1.0 , -- لتخزين سعر الصرف المستخدم في وقت إنشاء السند
        total_amount_base_currency NUMERIC , -- لتخزين القيمة المعادلة بالعملة الأساسية
        is_posted BOOLEAN DEFAULT 0,
        is_batch_payment BOOLEAN DEFAULT FALSE,
        posted_at DATETIME,
        posted_by_user_id INTEGER,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        created_by_user_id INTEGER,
        updated_at DATETIME,
        updated_by_user_id INTEGER,
        accounting_period_id INTEGER NOT NULL,
        is_multi_payment BOOLEAN DEFAULT 0, -- جديد: للإشارة إلى أنه سند متعدد
        parent_voucher_id INTEGER, -- جديد: للإشارة إلى السند الأصلي في حالة الاستيراد
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id) ON DELETE SET NULL,
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (posted_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (updated_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (accounting_period_id) REFERENCES AccountingPeriods(id),
        FOREIGN KEY (parent_voucher_id) REFERENCES PaymentVouchers(id)
    );

    CREATE TABLE IF NOT EXISTS PaymentVoucherTemplates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        template_name TEXT NOT NULL,
        payee_type TEXT,
        vendor_id INTEGER,
        payee_name TEXT,
        description TEXT,
        currency_id INTEGER,
        payment_method_type TEXT,
        payment_account_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE,
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id),
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (payment_account_id) REFERENCES ChartOfAccounts(id),
        UNIQUE(user_id, template_name) -- اسم القالب فريد لكل مستخدم
    );

    CREATE TABLE IF NOT EXISTS PaymentVoucherTemplateLines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        template_id INTEGER NOT NULL,
        account_id INTEGER NOT NULL,
        description TEXT,
        FOREIGN KEY (template_id) REFERENCES PaymentVoucherTemplates(id) ON DELETE CASCADE,
        FOREIGN KEY (account_id) REFERENCES ChartOfAccounts(id)
    );

    CREATE TABLE PaymentVoucherLines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_voucher_id INTEGER NOT NULL,
        account_id INTEGER NOT NULL,
        description TEXT,
        amount DECIMAL(15,2) NOT NULL,
        FOREIGN KEY (payment_voucher_id) REFERENCES PaymentVouchers(id),
        FOREIGN KEY (account_id) REFERENCES ChartOfAccounts(id)
    );


    CREATE TABLE PaymentMethods (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_voucher_id INTEGER NOT NULL,
        payment_type TEXT NOT NULL, -- 'cash', 'bank_transfer'
        account_id INTEGER NOT NULL, -- حساب الصندوق أو البنك
        amount DECIMAL(15,2) NOT NULL,
        reference_number TEXT, -- رقم الحوالة المصرفية
        reference_date DATE, -- تاريخ الحوالة
        bank_name TEXT, -- اسم البنك للحوالة
        notes TEXT,
        FOREIGN KEY (payment_voucher_id) REFERENCES PaymentVouchers(id),
        FOREIGN KEY (account_id) REFERENCES ChartOfAccounts(id)
    );

    CREATE TABLE IF NOT EXISTS PurchaseInvoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_number TEXT NOT NULL,
        invoice_date TEXT NOT NULL, -- Store as YYYY-MM-DD
        due_date TEXT NOT NULL,     -- Store as YYYY-MM-DD
        vendor_id INTEGER NOT NULL,
        currency_id INTEGER NOT NULL,
        total_amount NUMERIC NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'Draft' CHECK(status IN ('Draft', 'Submitted', 'Partially Paid', 'Paid', 'Cancelled')),
        description TEXT,
        accounts_payable_account_id INTEGER, -- Link to AP account in CoA
        accounting_period_id INTEGER NOT NULL,
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_by_user_id INTEGER,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (vendor_id) REFERENCES Vendors(id) ON DELETE RESTRICT,
        FOREIGN KEY (currency_id) REFERENCES Currencies(id) ON DELETE RESTRICT,
        FOREIGN KEY (accounts_payable_account_id) REFERENCES ChartOfAccounts(id) ON DELETE SET NULL,
        FOREIGN KEY (accounting_period_id) REFERENCES AccountingPeriods(id) ON DELETE RESTRICT,
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id) ON DELETE SET NULL,
        FOREIGN KEY (updated_by_user_id) REFERENCES Users(id) ON DELETE SET NULL,
        UNIQUE (vendor_id, invoice_number) -- Ensure unique invoice number per vendor
    );

    -- Optional: Index for faster lookups
    CREATE INDEX IF NOT EXISTS idx_purchaseinvoices_vendor_id ON PurchaseInvoices(vendor_id);
    CREATE INDEX IF NOT EXISTS idx_purchaseinvoices_status ON PurchaseInvoices(status);

    -- Table to track individual payments applied to purchase invoices
    CREATE TABLE IF NOT EXISTS PurchaseInvoicePayments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        purchase_invoice_id INTEGER NOT NULL,
        payment_voucher_id INTEGER, -- Link to the payment voucher if applicable
        journal_id INTEGER, -- Link to journal entry if paid via other means
        payment_date TEXT NOT NULL,
        amount NUMERIC NOT NULL,
        notes TEXT,
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (purchase_invoice_id) REFERENCES PurchaseInvoices(id) ON DELETE CASCADE, -- If invoice deleted, delete payments
        FOREIGN KEY (payment_voucher_id) REFERENCES PaymentVouchers(id) ON DELETE SET NULL,
        FOREIGN KEY (journal_id) REFERENCES Journals(id) ON DELETE SET NULL,
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id) ON DELETE SET NULL
    );





    CREATE TABLE PaymentVoucherInvoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_voucher_id INTEGER NOT NULL,
        invoice_id INTEGER NOT NULL, -- رقم فاتورة المورد
        paid_amount DECIMAL(15,2) NOT NULL, -- المبلغ المدفوع من الفاتورة
        FOREIGN KEY (payment_voucher_id) REFERENCES PaymentVouchers(id),
        FOREIGN KEY (invoice_id) REFERENCES PurchaseInvoices(id)
    );


    CREATE TABLE IF NOT EXISTS PaymentVoucherBillLinks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_voucher_id INTEGER NOT NULL,
        vendor_bill_id INTEGER NOT NULL,
        amount_applied NUMERIC NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (payment_voucher_id) REFERENCES PaymentVouchers(id) ON DELETE CASCADE,
        FOREIGN KEY (vendor_bill_id) REFERENCES VendorBills(id)
    );
    CREATE TABLE IF NOT EXISTS PaymentVoucherBatchPayeeLines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_voucher_id INTEGER NOT NULL,
        payee_type TEXT NOT NULL CHECK (payee_type IN ('vendor', 'customer', 'employee', 'other')),
        payee_id INTEGER,
        external_payee_name TEXT,
        amount DECIMAL(15,2) NOT NULL,
        expense_account_id INTEGER NOT NULL,
        description TEXT,
        FOREIGN KEY (payment_voucher_id) REFERENCES PaymentVouchers(id) ON DELETE CASCADE,
        FOREIGN KEY (expense_account_id) REFERENCES ChartOfAccounts(id)
    );
    """
    execute_script(script)
    print("Financial Voucher tables created or already exist.")




def create_cash_bank_tables():
    # هذا التعريف يفترض أنه الصحيح ويتضمن كل الحقول
    execute_query("""
        
        CREATE TABLE IF NOT EXISTS BankAccountTransactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            transaction_date TEXT NOT NULL,
            transaction_time TEXT, -- Added for more precision
            transaction_type TEXT NOT NULL, -- e.g., 'Deposit', 'Withdrawal', 'Transfer In/Out', 'Payment', 'Receipt', 'Shift Opening/Closing'
            amount REAL NOT NULL,
            currency_id INTEGER NOT NULL,
            description TEXT,
            journal_entry_id INTEGER, -- Link to Journals for GL impact
            shift_id INTEGER, -- NEW: Link to CashierShifts
            reference_type TEXT, -- e.g., 'Invoice', 'Bill', 'CashierShift', 'Reconciliation'
            reference_id INTEGER, -- ID of the referenced document
            user_id INTEGER, -- User who performed the transaction
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (account_id) REFERENCES ChartOfAccounts(id),
            FOREIGN KEY (currency_id) REFERENCES Currencies(id),
            FOREIGN KEY (journal_entry_id) REFERENCES Journals(id),
            FOREIGN KEY (user_id) REFERENCES Users(id),
            FOREIGN KEY (shift_id) REFERENCES CashierShifts(id)
        );
    """)
    print("BankAccounts table created or already exists with full schema.")


def create_cash_bank_management_tables():
   

    script = """
    CREATE TABLE IF NOT EXISTS BankAccounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_name TEXT NOT NULL UNIQUE, -- اسم وصفي للحساب البنكي/النقدي
            bank_name TEXT,                  -- اسم البنك (إذا كان حساب بنكي)
            account_number TEXT,             -- رقم الحساب البنكي
            account_type TEXT,
            branch_name TEXT,                -- اسم الفرع
            swift_code TEXT,                 -- رمز سويفت
            iban TEXT,                       -- رقم IBAN
            currency_id INTEGER NOT NULL,    -- عملة الحساب
            opening_balance REAL DEFAULT 0,
            opening_balance_date TEXT,       -- YYYY-MM-DD
            current_balance REAL DEFAULT 0,  -- الرصيد الحالي (يتم تحديثه بالعمليات)
            chart_of_account_id INTEGER UNIQUE NOT NULL, -- الربط بدليل الحسابات (كل حساب بنكي له سجل فريد في COA)
            is_active INTEGER DEFAULT 1,
            notes TEXT,                      -- ملاحظات إضافية
            created_by_user_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_by_user_id INTEGER,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (currency_id) REFERENCES Currencies(id) ON DELETE RESTRICT,
            FOREIGN KEY (chart_of_account_id) REFERENCES ChartOfAccounts(id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by_user_id) REFERENCES Users(id) ON DELETE SET NULL,
            FOREIGN KEY (updated_by_user_id) REFERENCES Users(id) ON DELETE SET NULL
        );

    CREATE TABLE IF NOT EXISTS ChecksReceived (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        receipt_voucher_id INTEGER,
        check_number TEXT NOT NULL,
        drawer_bank_name TEXT NOT NULL,
        check_date TEXT NOT NULL, -- Due date of check
        amount NUMERIC NOT NULL,
        currency_id INTEGER NOT NULL,
        book_balance_as_of_statement_date REAL,
        adjusted_book_balance REAL,
        payer_name TEXT,
        status TEXT NOT NULL, -- 'UnderCollection', 'Collected', 'Bounced', 'Cancelled'
        deposit_bank_account_id INTEGER, -- Our bank account where it was deposited
        collection_date TEXT,
        bounced_date TEXT,
        bounced_reason TEXT,
        notes TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (receipt_voucher_id) REFERENCES ReceiptVouchers(id),
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (deposit_bank_account_id) REFERENCES BankAccounts(id)
    );

    CREATE TABLE IF NOT EXISTS ChecksIssued (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_voucher_id INTEGER,
        check_number TEXT NOT NULL,
        issuing_bank_account_id INTEGER NOT NULL, -- Our bank account from which check is issued
        issue_date TEXT NOT NULL, -- Date check was written
        amount NUMERIC NOT NULL,
        currency_id INTEGER NOT NULL,
        payee_name TEXT NOT NULL,
        status TEXT NOT NULL, -- 'Issued', 'Cashed', 'Cancelled', 'Void'
        cashed_date TEXT,
        notes TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (payment_voucher_id) REFERENCES PaymentVouchers(id),
        FOREIGN KEY (issuing_bank_account_id) REFERENCES BankAccounts(id),
        FOREIGN KEY (currency_id) REFERENCES Currencies(id)
    );

    CREATE TABLE IF NOT EXISTS BankReconciliations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bank_account_id INTEGER NOT NULL,
        statement_date TEXT NOT NULL,
        statement_ending_balance REAL NOT NULL,
        reconciliation_date TEXT NOT NULL DEFAULT CURRENT_DATE,
        reconciled_by_user_id INTEGER NOT NULL,
        notes TEXT,
        book_balance_as_of_statement_date REAL,
        adjusted_book_balance REAL,
        status TEXT NOT NULL DEFAULT 'Pending', -- 'Pending', 'Approved', 'Rejected'
        approved_by_user_id INTEGER, -- المستخدم الذي اعتمد التسوية
        approval_date TEXT, -- تاريخ الاعتماد
        journal_entry_id INTEGER, -- قيد التسوية (إن وجد)

        FOREIGN KEY (bank_account_id) REFERENCES BankAccounts(id),
        FOREIGN KEY (reconciled_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (approved_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (journal_entry_id) REFERENCES Journals(id)
    );

    CREATE TABLE IF NOT EXISTS BankReconciliationDetails (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bank_reconciliation_id INTEGER NOT NULL,
        transaction_type TEXT NOT NULL, -- 'System Transaction', 'Bank Statement Transaction', 'Adjustment'
        transaction_date TEXT NOT NULL,
        description TEXT,
        amount NUMERIC NOT NULL,
        is_cleared INTEGER NOT NULL DEFAULT 0,
        cleared_date TEXT,
        journal_entry_line_id INTEGER, -- If it's a system transaction from GL
        adjustment_journal_id INTEGER, -- If a new journal entry was created for this reconciliation item
        notes TEXT,
        FOREIGN KEY (bank_reconciliation_id) REFERENCES BankReconciliations(id) ON DELETE CASCADE,
        FOREIGN KEY (journal_entry_line_id) REFERENCES JournalEntryLines(id),
        FOREIGN KEY (adjustment_journal_id) REFERENCES Journals(id)
    );

    CREATE TABLE IF NOT EXISTS CashierShifts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        shift_date TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT,
        cashier_id INTEGER NOT NULL,
        cash_account_id INTEGER NOT NULL,
        starting_amount REAL NOT NULL,
        expected_ending_amount REAL NOT NULL DEFAULT 0.0,
        actual_ending_amount REAL NOT NULL DEFAULT 0.0,
        discrepancy REAL NOT NULL DEFAULT 0.0,
        notes TEXT,
        status TEXT NOT NULL DEFAULT 'Open', -- 'Open', 'Closed', 'Approved'
        closing_user_id INTEGER, -- من أغلقه (قد يكون هو نفسه الكاشير أو مشرف)
        closing_timestamp TEXT,
        approved_by_user_id INTEGER, -- من اعتمد الوردية
        approval_timestamp TEXT,
        journal_entry_id INTEGER, -- قيد التسوية (إن وجد)

        FOREIGN KEY (cashier_id) REFERENCES Users(id),
        FOREIGN KEY (cash_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (closing_user_id) REFERENCES Users(id),
        FOREIGN KEY (approved_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (journal_entry_id) REFERENCES Journals(id)
    );

    CREATE TABLE IF NOT EXISTS Transfers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        transfer_number TEXT NOT NULL,
        transfer_date TEXT NOT NULL,
        amount REAL NOT NULL,
        -- bank_account_id INTEGER NOT NULL, -- تم التعليق عليه، قد لا يكون ضرورياً بوجود from/to_account_id
        from_account_id INTEGER NOT NULL, -- <<-- تم الإضافة: معرف حساب المصدر
        to_account_id INTEGER NOT NULL,   -- <<-- تم الإضافة: معرف حساب الوجهة
        currency_id INTEGER NOT NULL, -- <<-- تم الإضافة: معرف العملة (ضروري للتحويلات)
        exchange_rate NUMERIC DEFAULT 1.0, -- <<-- تم الإضافة: سعر الصرف
        transfer_type TEXT NOT NULL,
        transfer_method TEXT NOT NULL, -- قد يكون هذا هو نفسه transfer_type أو تفصيل إضافي
        status TEXT NOT NULL,
        beneficiary_name TEXT,
        beneficiary_phone TEXT,
        beneficiary_id TEXT,
        sender_name TEXT,
        sender_phone TEXT,
        sender_id TEXT,
        destination_country TEXT,
        destination_city TEXT,
        transfer_fee REAL DEFAULT 0,
        description TEXT,
        voucher_id INTEGER,
        voucher_type TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, -- استخدام CURRENT_TIMESTAMP أفضل
        created_by_user_id INTEGER, -- <<-- تم تغيير الاسم ليكون متسقاً
        updated_at TEXT,
        updated_by_user_id INTEGER, -- <<-- تم تغيير الاسم ليكون متسقاً

        -- المفاتيح الخارجية الموجودة سابقاً (مع تعديل أسماء الأعمدة)
        -- FOREIGN KEY (bank_account_id) REFERENCES BankAccounts(id), -- تم التعليق
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id) ON DELETE SET NULL,
        FOREIGN KEY (updated_by_user_id) REFERENCES Users(id) ON DELETE SET NULL,

        -- <<-- تم الإضافة: المفاتيح الخارجية للأعمدة الجديدة
        FOREIGN KEY (from_account_id) REFERENCES ChartOfAccounts(id) ON DELETE RESTRICT,
        FOREIGN KEY (to_account_id) REFERENCES ChartOfAccounts(id) ON DELETE RESTRICT,
        FOREIGN KEY (currency_id) REFERENCES Currencies(id) ON DELETE RESTRICT
    );
    CREATE TABLE IF NOT EXISTS BankTransfers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        transfer_number TEXT NOT NULL UNIQUE,
        transfer_date TEXT NOT NULL,
        transfer_type TEXT NOT NULL, -- 'Internal' (بین حسابات البنك/الصندوق), 'External-In' (وارد من الخارج), 'External-Out' (صادر للخارج)
        from_account_id INTEGER, -- يمكن أن يكون NULL لـ 'External-In'
        to_account_id INTEGER,   -- يمكن أن يكون NULL لـ 'External-Out'
        amount REAL NOT NULL,
        currency_id INTEGER NOT NULL,
        transfer_fee REAL DEFAULT 0.0,
        fee_account_id INTEGER, -- حساب الرسوم إن وجدت
        description TEXT,
        created_by_user_id INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        status TEXT NOT NULL DEFAULT 'Pending', -- 'Pending', 'Approved', 'Rejected', 'Completed'
        approved_by_user_id INTEGER,
        approval_date TEXT,
        journal_entry_id INTEGER, -- قيد اليومية الخاص بالتحويل
        
        FOREIGN KEY (from_account_id) REFERENCES BankAccounts(id),
        FOREIGN KEY (to_account_id) REFERENCES BankAccounts(id),
        FOREIGN KEY (currency_id) REFERENCES Currencies(id),
        FOREIGN KEY (fee_account_id) REFERENCES ChartOfAccounts(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (approved_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (journal_entry_id) REFERENCES Journals(id)
    );

    """
    try:
        execute_query("ALTER TABLE BankAccounts ADD COLUMN account_type TEXT CHECK(account_type IN ('Bank', 'Cash')) DEFAULT 'Bank';")
        print("Added 'account_type' column to BankAccounts.")
    except sqlite3.OperationalError as e:
        # هذا الخطأ متوقع إذا كان العمود موجودًا بالفعل
        if "duplicate column name: account_type" in str(e).lower():
            print("'account_type' column already exists in BankAccounts.")
        else:
            # إذا كان خطأ آخر، اطبعه للتحقق
            print(f"DB_SETUP OperationalError in create_cash_bank_management_tables: {e}")
            # لا تقم بإعادة رمي الاستثناء هنا إلا إذا كان حرجًا لإيقاف الإعداد
    print("Cash/Bank management specific alterations applied.")

    execute_script(script)
    print("Cash and Bank Management tables created or already exist.")



def create_sales_purchase_tables():
    script = """
   
    CREATE TABLE IF NOT EXISTS SalesQuotationLines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sales_quotation_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        description TEXT,
        quantity REAL NOT NULL,
        unit_price NUMERIC NOT NULL,
        discount_percentage NUMERIC DEFAULT 0,
        tax_rate NUMERIC DEFAULT 0,
        line_total NUMERIC NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sales_quotation_id) REFERENCES SalesQuotations(id) ON DELETE CASCADE,
        FOREIGN KEY (item_id) REFERENCES Items(id)
    );
    """
    execute_script(script)
    print("Sales and Purchase tables created or already exist.")


def create_inventory_operations_tables():
    script = """
    CREATE TABLE IF NOT EXISTS InventoryAdjustments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        adjustment_number TEXT NOT NULL UNIQUE,
        adjustment_date TEXT NOT NULL,
        warehouse_id INTEGER NOT NULL,
        adjustment_type TEXT NOT NULL, -- 'increase' or 'decrease'
        reason TEXT,
        description TEXT,
        status TEXT NOT NULL DEFAULT 'completed', -- 'draft', 'completed'
        journal_id INTEGER,
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (journal_id) REFERENCES Journals(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS InventoryAdjustmentItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        adjustment_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_in_selected_unit REAL NOT NULL,
        quantity_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        unit_cost REAL, notes TEXT,
        inventory_transaction_id INTEGER,
        FOREIGN KEY (adjustment_id) REFERENCES InventoryAdjustments(id) ON DELETE CASCADE,
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id),
        FOREIGN KEY (inventory_transaction_id) REFERENCES InventoryTransactions(id)
    );

     CREATE TABLE IF NOT EXISTS InventoryTransfers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        transfer_number TEXT NOT NULL UNIQUE,
        transfer_date TEXT NOT NULL,
        from_warehouse_id INTEGER NOT NULL,
        to_warehouse_id INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'draft', -- 'draft', 'in_transit', 'completed', 'cancelled'
        description TEXT,
        created_by_user_id INTEGER,
        shipped_by_user_id INTEGER,
        received_by_user_id INTEGER,
        cancelled_by_user_id INTEGER, -- إضافة: لتخزين هوية من قام بالإلغاء
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        shipped_at TEXT,
        received_at TEXT,
        cancelled_at TEXT, -- إضافة: لتخزين تاريخ ووقت الإلغاء
        FOREIGN KEY (from_warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (to_warehouse_id) REFERENCES Warehouses(id),
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (shipped_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (received_by_user_id) REFERENCES Users(id),
        FOREIGN KEY (cancelled_by_user_id) REFERENCES Users(id) -- إضافة: ربط مفتاح المستخدم بجدول المستخدمين

    );
    CREATE TABLE IF NOT EXISTS InventoryTransferItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        transfer_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        -- الحقول الجديدة للوحدات المتعددة --
        unit_of_measure_id INTEGER NOT NULL,
        quantity_in_selected_unit REAL NOT NULL,
        quantity_in_base_unit REAL NOT NULL,
        -- حقول قديمة --
        unit_cost REAL, notes TEXT,
        FOREIGN KEY (transfer_id) REFERENCES InventoryTransfers(id) ON DELETE CASCADE,
        FOREIGN KEY (item_id) REFERENCES Items(id),
        FOREIGN KEY (unit_of_measure_id) REFERENCES UnitOfMeasures(id)
    );
    """
    execute_script(script)
    print("Inventory operations tables (Adjustments) created or already exist.")



def create_password_policy_table():
    """تنشئ جدول إعدادات سياسة كلمة المرور مع قيم افتراضية."""
    script = """
    CREATE TABLE IF NOT EXISTS PasswordPolicySettings (
        setting_key TEXT PRIMARY KEY NOT NULL,
        setting_value TEXT NOT NULL
    );

    -- إدراج القيم الافتراضية إذا لم تكن موجودة
    INSERT OR IGNORE INTO PasswordPolicySettings (setting_key, setting_value) VALUES
        ('min_length', '8'),
        ('require_uppercase', '1'), -- 1 for True, 0 for False
        ('require_lowercase', '1'),
        ('require_digit', '1'),
        ('require_special_char', '0'),
        ('password_expiry_days', '90'); -- 0 for no expiry
    """
    execute_script(script)
    print("PasswordPolicySettings table created or already exists with default values.")

# في ملف: core/database_setup_updated.py

def create_2fa_settings_table():
    """تنشئ جدول إعدادات المصادقة الثنائية مع قيم افتراضية."""
    script = """
    CREATE TABLE IF NOT EXISTS TwoFactorAuthSettings (
        setting_key TEXT PRIMARY KEY NOT NULL,
        setting_value TEXT NOT NULL
    );

    -- إدراج القيم الافتراضية إذا لم تكن موجودة
    -- يتم تخزين القاموس المتداخل كمفاتيح منفصلة
    INSERT OR IGNORE INTO TwoFactorAuthSettings (setting_key, setting_value) VALUES
        ('enabled', '0'),                         -- 0 for False, 1 for True
        ('force_for_admins', '0'),                -- 0 for False, 1 for True
        ('method_email_enabled', '1'),            -- 1 for True
        ('method_sms_enabled', '0'),              -- 0 for False
        ('method_app_enabled', '1');              -- 1 for True
    """
    execute_script(script)
    print("TwoFactorAuthSettings table created or already exists with default values.")

def create_permission_levels_table():
    """إنشاء جدول مستويات الصلاحيات."""
    script = """
    CREATE TABLE IF NOT EXISTS PermissionLevels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        level_key TEXT NOT NULL UNIQUE,
        description TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    
    -- إدراج مستويات الصلاحيات الأساسية
    INSERT OR IGNORE INTO PermissionLevels (level_key, description) VALUES
        ('view', 'عرض البيانات فقط'),
        ('create', 'إنشاء بيانات جديدة'),
        ('edit', 'تعديل البيانات الموجودة'),
        ('delete', 'حذف البيانات'),
        ('print', 'طباعة البيانات'),
        ('approve', 'اعتماد العمليات');
    
    """
    execute_script(script)
    print("Permission levels table created or already exists.")

 

def add_ip_restriction_support():
    """إضافة دعم تقييد الوصول بناءً على العنوان IP."""
    script = """
    CREATE TABLE IF NOT EXISTS IPRestrictions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        role_id INTEGER,
        ip_address TEXT NOT NULL,
        is_allowed INTEGER NOT NULL DEFAULT 1,
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE,
        FOREIGN KEY (role_id) REFERENCES Roles(id) ON DELETE CASCADE,
        CHECK ((user_id IS NULL AND role_id IS NOT NULL) OR (user_id IS NOT NULL AND role_id IS NULL))
    );
    """
    execute_script(script)
    print("IP restriction support added.")


def add_time_restriction_support():
    """إضافة دعم تقييد الوصول بناءً على الوقت."""
    script = """
    CREATE TABLE IF NOT EXISTS TimeRestrictions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        role_id INTEGER,
        day_of_week INTEGER, -- 0 (الأحد) إلى 6 (السبت)
        start_time TEXT, -- HH:MM format
        end_time TEXT, -- HH:MM format
        description TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE,
        FOREIGN KEY (role_id) REFERENCES Roles(id) ON DELETE CASCADE,
        CHECK ((user_id IS NULL AND role_id IS NOT NULL) OR (user_id IS NOT NULL AND role_id IS NULL))
    );
    """
    execute_script(script)
    print("Time restriction support added.")

def create_account_opening_balances_table():
    """
    تنشئ جدولاً لتخزين سجلات الأرصدة الافتتاحية للحسابات العامة.
    """
    script = """
    CREATE TABLE IF NOT EXISTS AccountOpeningBalances (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        opening_date TEXT NOT NULL,
        debit_amount NUMERIC NOT NULL DEFAULT 0,
        credit_amount NUMERIC NOT NULL DEFAULT 0,
        description TEXT,
        journal_id INTEGER NOT NULL, -- الربط بالقيد المحاسبي الذي أنشأ هذا الرصيد
        created_by_user_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (account_id) REFERENCES ChartOfAccounts(id) ON DELETE RESTRICT,
        FOREIGN KEY (journal_id) REFERENCES Journals(id) ON DELETE CASCADE,
        FOREIGN KEY (created_by_user_id) REFERENCES Users(id) ON DELETE SET NULL
    );
    """
    execute_script(script)
    print("AccountOpeningBalances table created or already exists.")


def create_quick_access_preferences_table():
    """
    إنشاء جدول جديد لحفظ تخصيصات القائمة السريعة للمستخدمين
    """
    script = """
    CREATE TABLE IF NOT EXISTS QuickAccessPreferences (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        action_ids TEXT NOT NULL, -- تخزين قائمة معرفات الإجراءات كنص JSON
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
    );
    """
    execute_script(script)
    print("تم إنشاء جدول تخصيصات القائمة السريعة (QuickAccessPreferences) بنجاح.")

def create_alerts_table():
    """
    تنشئ جدول لتخزين تعريفات التنبيهات وشروطها.
    """
    script = """
    CREATE TABLE IF NOT EXISTS Alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        alert_name TEXT NOT NULL UNIQUE,
        description TEXT,
        metric_to_check TEXT NOT NULL,      -- e.g., 'total_sales', 'total_overdue_receivables'
        operator TEXT NOT NULL,             -- e.g., '>', '<', '=', '!='
        value_threshold NUMERIC NOT NULL,
        action_to_take TEXT NOT NULL,       -- e.g., 'show_notification', 'generate_report'
        action_details TEXT,                -- JSON string with details like report type
        is_active INTEGER NOT NULL DEFAULT 1,
        last_triggered_at TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    """
    execute_script(script)
    print("Alerts table created or already exists.")


def create_settings_table():
    """
    تنشئ جدول الإعدادات العامة لتخزين حالة التفعيل وغيرها.
    """
    script = """
    CREATE TABLE IF NOT EXISTS Settings (
        key TEXT PRIMARY KEY,
        value TEXT
    );

    -- إضافة قيم أولية لحالة التفعيل والبريد الإلكتروني للمطور
    INSERT OR IGNORE INTO Settings (key, value) VALUES ('is_activated', 'False');
    INSERT OR IGNORE INTO Settings (key, value) VALUES ('developer_email', 'almawryzkrya6@gmail.com'); -- !! قم بتغيير هذا البريد
    """
    execute_script(script)
    print("Settings table created or already exists with default values.")



def insert_initial_data():
    """
    Inserts essential initial data, including a full, standard Chart of Accounts,
    default roles, permissions, and an admin user.
    """
    print(f"DB_SETUP: insert_initial_data using DB: {DB_PATH}")

    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # Step 1: Insert required Account Types
        print("DB_SETUP: Checking/inserting Account Types...")
        account_types_data = [
            # The name used in the code, The base type for GL, Arabic Description, Normal Balance
            ("Assets", "Assets", "يمثل الموارد الاقتصادية المملوكة.", "Debit"),
            ("Liabilities", "Liabilities", "يمثل الالتزامات المستحقة للآخرين.", "Credit"),
            ("Equity", "Equity", "يمثل حصة الملاك في الشركة.", "Credit"),
            ("Revenue", "Revenue", "يمثل الدخل الناتج عن الأنشطة الرئيسية.", "Credit"),
            ("Expenses", "Expenses", "يمثل التكاليف والمصروفات المتكبدة.", "Debit"),
            # Additional types for a complete Chart of Accounts
            ("Contra Asset", "Assets", "حساب عكسي للأصول (يقلل من قيمة الأصول).", "Credit"),
            ("Contra Revenue", "Revenue", "حساب عكسي للإيرادات (يقلل من قيمة الإيرادات).", "Debit"),
            ("Contra Expense", "Expenses", "حساب عكسي للمصروفات (يقلل من قيمة المصروفات).", "Credit"),
            ("Cost of Goods Sold", "Expenses", "التكلفة المباشرة للسلع المباعة.", "Debit"),
            # Types from your original function
            ('Cash Operational Account', 'Assets', 'حساب تشغيلي للصندوق (يستخدم للحسابات النقدية الفرعية)', 'Debit'),
            ('E-Wallet', 'Assets', 'حساب المحفظة الإلكترونية (يستخدم لحسابات المحافظ الإلكترونية الفرعية)', 'Debit'),
            ('Bank Operational Account', 'Assets', 'حساب تشغيلي للبنك (يستخدم لربط الحسابات البنكية الفرعية)', 'Debit')
        ]
        cursor.executemany("INSERT OR IGNORE INTO AccountTypes (name, base_type, description, normal_balance) VALUES (?, ?, ?, ?)", account_types_data)

        # Fetch Account Type IDs to be used for CoA insertion
        account_type_ids = {}
        cursor.execute("SELECT id, name FROM AccountTypes")
        for row in cursor.fetchall():
            account_type_ids[row['name']] = row['id']
        print(f"DB_SETUP: Fetched Account Type IDs: {account_type_ids}")


        # Step 2: Define the Full Chart of Accounts Structure
        # Format: (account_code, account_name, account_type_name, parent_code, is_control, allow_manual_entry, description)
        full_chart_of_accounts_data = [
            # 100000 - Assets
            ('100000', 'الأصول', 'Assets', None, 0, 0, 'الحساب الرئيسي لموجودات الشركة'),
            ('110000', 'الأصول المتداولة', 'Assets', '100000', 0, 0, 'الأصول التي يتوقع تحويلها إلى نقدية خلال سنة'),
            ('111000', 'النقد وما يعادله', 'Assets', '110000', 0, 0, 'مجموعة حسابات النقدية والبنوك'),
            ('111100', 'صناديق النقدية', 'Assets', '111000', 0, 0, 'حساب تجميعي للصناديق النقدية'),
            ('111101', 'صندوق المكتب الرئيسي', 'Cash Operational Account', '111100', 0, 1, 'حساب الصندوق الفعلي للمكتب الرئيسي'),
            ('111200', 'حسابات البنوك', 'Assets', '111000', 0, 0, 'حساب تجميعي للبنوك التجارية'),
            ('111201', 'بنك اليمن الدولي - جاري', 'Bank Operational Account', '111200', 0, 1, 'حساب جاري لدى بنك اليمن الدولي'),
            ('112000', 'الذمم المدينة (العملاء)', 'Assets', '110000', 1, 0, 'حساب رقابي لإجمالي مستحقات الشركة لدى العملاء'),
            ('112001', 'ذمم مدينة - عملاء محليون', 'Assets', '112000', 0, 1, 'حساب فرعي للعملاء داخل الدولة'),
            ('112002', 'ذمم مدينة - عملاء تجزئة', 'Assets', '112000', 0, 1, 'حساب فرعي لعملاء التجزئة'),
            ('112003', 'ذمم مدينة - عملاء جملة', 'Assets', '112000', 0, 1, 'حساب فرعي لعملاء الجملة'),       
            ('112900', 'مخصص الديون المشكوك في تحصيلها', 'Contra Asset', '112000', 0, 1, 'حساب عكسي لتقدير الديون التي قد لا يتم تحصيلها'),
            ('113000', 'المخزون', 'Assets', '110000', 1, 0, 'حساب رقابي لتكلفة البضاعة المتاحة للبيع'),
            ('114000', 'المصروفات المدفوعة مقدماً', 'Assets', '110000', 0, 0, 'مجموعة المصاريف التي دفعت ولم تستهلك بعد'),
            ('114100', 'إيجار مدفوع مقدماً', 'Assets', '114000', 0, 1, 'الإيجارات المدفوعة لفترات مستقبلية'),
            ('114200', 'تأمين مدفوع مقدماً', 'Assets', '114000', 0, 1, 'أقساط التأمين المدفوعة لفترات مستقبلية'),
            ('115000', 'ضريبة القيمة المضافة على المشتريات', 'Assets', '110000', 0, 1, 'الضريبة المدفوعة على المشتريات والقابلة للاسترداد (ضريبة مدخلات)'),
            # -- NEW: Purchase VAT Return Account --
            ('115900', 'ضريبة القيمة المضافة على مردودات المشتريات', 'Contra Asset', '115000', 0, 1, 'حساب عكسي لتتبع ضريبة القيمة المضافة المستردة عند إرجاع المشتريات'),
            ('120000', 'الأصول غير المتداولة', 'Assets', '100000', 0, 0, 'الأصول طويلة الأجل التي تستخدم في التشغيل'),
            ('121000', 'العقارات والآلات والمعدات', 'Assets', '120000', 0, 0, 'مجموعة الأصول الثابتة الملموسة'),
            ('121100', 'الأراضي', 'Assets', '121000', 0, 1, 'تكلفة الأراضي المملوكة للشركة'),
            ('121200', 'المباني', 'Assets', '121000', 0, 1, 'تكلفة المباني المملوكة للشركة'),
            ('121290', 'مجمع إهلاك المباني', 'Contra Asset', '121200', 0, 1, 'حساب عكسي لإجمالي إهلاك المباني'),
            ('121300', 'السيارات', 'Assets', '121000', 0, 1, 'تكلفة السيارات المملوكة للشركة'),
            ('121390', 'مجمع إهلاك السيارات', 'Contra Asset', '121300', 0, 1, 'حساب عكسي لإجمالي إهلاك السيارات'),
            ('121400', 'الأثاث والمفروشات', 'Assets', '121000', 0, 1, 'تكلفة الأثاث والتجهيزات المكتبية'),
            ('121490', 'مجمع إهلاك الأثاث', 'Contra Asset', '121400', 0, 1, 'حساب عكسي لإجمالي إهلاك الأثاث'),

            # 200000 - Liabilities
            ('200000', 'الخصوم', 'Liabilities', None, 0, 0, 'الحساب الرئيسي لالتزامات الشركة'),
            ('210000', 'الخصوم المتداولة', 'Liabilities', '200000', 0, 0, 'الالتزامات التي يجب سدادها خلال سنة'),
            ('211000', 'الذمم الدائنة (الموردون)', 'Liabilities', '210000', 1, 0, 'حساب رقابي لإجمالي مستحقات الموردين على الشركة'),
            ('211001', 'ذمم دائنة - موردون محليون', 'Liabilities', '211000', 0, 1, 'حساب فرعي للموردين داخل الدولة'),
            ('211002', 'ذمم دائنة - موردون خارجيون', 'Liabilities', '211000', 0, 1, 'حساب فرعي للموردين خارج الدولة'),
            ('210501', 'بضاعة مستلمة غير مفوترة', 'Liabilities', '210000', 1, 0, 'حساب وسيط لإثبات استلام البضاعة قبل الفوترة'),
            ('212000', 'المصروفات المستحقة', 'Liabilities', '210000', 0, 0, 'مجموعة المصاريف التي استهلكت ولم تدفع بعد'),
            ('212100', 'رواتب وأجور مستحقة', 'Liabilities', '212000', 0, 1, 'الرواتب المستحقة للموظفين'),
            ('213000', 'إيرادات غير مكتسبة', 'Liabilities', '210000', 0, 1, 'المبالغ المحصلة من العملاء لخدمات لم تقدم بعد'),
            ('214000', 'ضريبة القيمة المضافة على المبيعات (المستحقة)', 'Liabilities', '210000', 0, 1, 'الضريبة المحصلة من المبيعات والمستحقة للحكومة (ضريبة مخرجات)'),
            ('220000', 'الخصوم غير المتداولة', 'Liabilities', '200000', 0, 0, 'الالتزامات طويلة الأجل'),
            ('221000', 'قروض طويلة الأجل', 'Liabilities', '220000', 0, 1, 'القروض التي يستحق سدادها بعد أكثر من سنة'),

            # 300000 - Equity
            ('300000', 'حقوق الملكية', 'Equity', None, 0, 0, 'الحساب الرئيسي لحقوق الملاك'),
            ('310000', 'رأس المال', 'Equity', '300000', 0, 1, 'رأس المال المدفوع من الملاك'),
            ('320000', 'الأرباح المحتجزة', 'Equity', '300000', 0, 1, 'الأرباح التي أعيد استثمارها في الشركة ولم توزع'),
            ('330000', 'المسحوبات الشخصية', 'Equity', '300000', 0, 1, 'المسحوبات النقدية أو العينية للمالك'),

            # 400000 - Revenue
            ('400000', 'الإيرادات', 'Revenue', None, 0, 0, 'الحساب الرئيسي لإيرادات الشركة'),
            ('410000', 'إيرادات النشاط الرئيسي', 'Revenue', '400000', 0, 0, 'مجموعة إيرادات المبيعات والخدمات'),
            ('411000', 'إيراد المبيعات', 'Revenue', '410000', 0, 1, 'إجمالي الإيرادات من بيع البضائع'),
            ('412000', 'إيراد الخدمات', 'Revenue', '410000', 0, 1, 'إجمالي الإيرادات من تقديم الخدمات'),
            ('420000', 'مردودات ومسموحات المبيعات', 'Contra Revenue', '410000', 0, 1, 'حساب عكسي لتكلفة البضاعة المرتجعة من العملاء'),
            ('430000', 'الخصم المسموح به', 'Contra Revenue', '410000', 0, 1, 'حساب عكسي للخصومات الممنوحة للعملاء'),
            ('490000', 'إيرادات أخرى', 'Revenue', '400000', 0, 1, 'الإيرادات من مصادر غير رئيسية'),

            # 500000 - Expenses
            ('500000', 'المصروفات', 'Expenses', None, 0, 0, 'الحساب الرئيسي لمصروفات الشركة'),
            ('510000', 'تكلفة البضاعة المباعة', 'Cost of Goods Sold', '500000', 0, 0, 'التكلفة المباشرة للبضائع التي تم بيعها'),
            # -- NEW: General Purchase Expense Account --
            ('510101', 'مصروف المشتريات العامة', 'Expenses', '510000', 0, 1, 'حساب وسيط لتسجيل تكلفة المشتريات العامة غير المخزنية'),
            ('515000', 'مردودات ومسموحات المشتريات', 'Contra Expense', '500000', 0, 1, 'حساب عكسي لتكلفة البضاعة المرتجعة للموردين'),
            ('520000', 'المصروفات التشغيلية', 'Expenses', '500000', 0, 0, 'مجموعة المصاريف المتعلقة بتشغيل الشركة'),
            ('521000', 'مصروف الرواتب والأجور', 'Expenses', '520000', 0, 1, 'إجمالي رواتب ومكافآت الموظفين'),
            ('522000', 'مصروف الإيجار', 'Expenses', '520000', 0, 1, 'مصروف إيجار المكاتب والمرافق'),
            ('523000', 'مصروف الكهرباء والماء', 'Expenses', '520000', 0, 1, 'مصاريف فواتير الخدمات العامة'),
            ('524000', 'مصروف التسويق والإعلان', 'Expenses', '520000', 0, 1, 'تكاليف الحملات الإعلانية والتسويق'),
            ('525000', 'مصروف الصيانة', 'Expenses', '520000', 0, 1, 'تكاليف صيانة وإصلاح الأصول'),
            ('526000', 'مصروف الإهلاك', 'Expenses', '520000', 0, 1, 'مصروف توزيع تكلفة الأصل على عمره الإنتاجي'),
            ('527000', 'مصروف الرسوم البنكية', 'Expenses', '520000', 0, 1, 'الرسوم والعمولات التي تفرضها البنوك'),
            ('519500', 'مصروفات رسوم التحويل', 'Expenses', '520000', 0, 1, 'مصاريف رسوم تحويل الأموال والخدمات المصرفية'),
            ('528000', 'مصروفات الشحن والتخليص', 'Expenses', '520000', 0, 0, 'حساب رئيسي لتجميع تكاليف الشحن والتخليص للمشتريات الدولية'),
            ('528001', 'مصروف رسوم جمركية', 'Expenses', '528000', 0, 1, 'تكاليف الرسوم الجمركية المدفوعة على المشتريات'),
            ('528002', 'مصروف شحن وتوصيل', 'Expenses', '528000', 0, 1, 'تكاليف شحن ونقل المشتريات'),
            ('528003', 'مصروف تأمين بضاعة مشتراة', 'Expenses', '528000', 0, 1, 'تكاليف التأمين على البضاعة أثناء الشحن'),
            ('528004', 'مصروف ضرائب ورسوم أخرى', 'Expenses', '528000', 0, 1, 'تكاليف الضرائب والرسوم الإضافية غير الجمركية'),
            # === نهاية الحسابات الجديدة ===

            ('590000', 'مصروفات أخرى', 'Expenses', '500000', 0, 1, 'المصاريف غير المتعلقة بالنشاط الرئيسي'),
            ('590001','حساب تسوية العجز والفروقات','Expenses','500000', 0, 1, 'حساب  تسوية العجز والفروقات')
        ]

        print("DB_SETUP: Checking/inserting Inventory Valuation Methods...")
        valuation_methods = [
            ('Average Cost', 'المتوسط المرجح للتكلفة'),
            ('FIFO', 'الوارد أولاً يصرف أولاً'),
            ('LIFO', 'الوارد أخيراً يصرف أولاً')
        ]
        cursor.executemany(
            "INSERT OR IGNORE INTO InventoryValuationMethods (method_name, description) VALUES (?, ?)",
            valuation_methods
        )
        print("DB_SETUP: Default valuation methods inserted.")


        # Step 3: Insert a default Item Category
        print("DB_SETUP: Checking/inserting default Item Category...")
        cursor.execute(
            """
            INSERT OR IGNORE INTO ItemCategories (name, category_code, description, parent_category_id)
            VALUES (?, ?, ?, ?)
            """,
            ("مخزون عام", "1", "فئة رئيسية للأصناف المخزنية العامة", None)
        )
        print("DB_SETUP: Default 'General Inventory' category ensured with code 113000.")



        # Step 3: Insert the Chart of Accounts into the database
        print("DB_SETUP: Inserting full Chart of Accounts...")
        coa_ids_by_code = {}
        cursor.execute("SELECT id, account_code FROM ChartOfAccounts")
        for row in cursor.fetchall():
            coa_ids_by_code[row['account_code']] = row['id']
            
        for acc_data in full_chart_of_accounts_data:
            code, name, type_name, parent_code, is_control, allow_manual, desc = acc_data

            if code in coa_ids_by_code:
                continue

            parent_id = coa_ids_by_code.get(parent_code) if parent_code else None
            type_id = account_type_ids.get(type_name)

            if type_id is None:
                print(f"DB_SETUP Warning: Account Type '{type_name}' not found for account '{code}'. Skipping.")
                continue
            
            if parent_code and not parent_id:
                print(f"DB_SETUP Warning: Parent account with code '{parent_code}' not found for account '{code}'. Skipping.")
                continue

            insert_query = """
                INSERT INTO ChartOfAccounts (
                    account_code, account_name, account_type_id, parent_account_id,
                    is_control_account, allow_manual_entry, description, is_active, is_sub_account
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
            """
            is_sub_account = 1 if allow_manual == 1 else 0
            cursor.execute(insert_query, (code, name, type_id, parent_id, is_control, allow_manual, desc, is_sub_account))
            new_id = cursor.lastrowid
            coa_ids_by_code[code] = new_id
        
        print("DB_SETUP: Finished inserting Chart of Accounts.")

        # Step 4: Default Roles, Permissions, and Admin User (Original Logic)
        print("DB_SETUP: Checking/inserting Roles, Permissions, and Admin User...")
        
        # Default Roles
        cursor.execute("SELECT COUNT(*) FROM Roles")
        if cursor.fetchone()[0] == 0:
            roles_data = [
                ("admin", "Full system access"),
                ("Accountant", "Access to accounting and financial modules"),
                ("Salesperson", "Access to sales and customer modules"),
                ("User", "Limited read-only or specific operations access")
            ]
            cursor.executemany("INSERT INTO Roles (name, description) VALUES (?, ?)", roles_data)
            print("DB_SETUP: Initial Roles inserted.")

        # Default Permissions
        cursor.execute("SELECT COUNT(*) FROM Permissions")
        if cursor.fetchone()[0] == 0:
            permissions_data = [
                # User Management
                ('users.manage', 'إدارة المستخدمين (شامل)', 'إدارة المستخدمين'),
                ('users.view', 'عرض المستخدمين', 'إدارة المستخدمين'),
                ('users.create', 'إنشاء مستخدمين', 'إدارة المستخدمين'),
                ('users.edit', 'تعديل مستخدمين', 'إدارة المستخدمين'),
                ('users.delete', 'حذف مستخدمين', 'إدارة المستخدمين'),
                ('roles.manage', 'إدارة الأدوار والصلاحيات (شامل)', 'إدارة المستخدمين'),
                ('roles.view', 'عرض الأدوار والصلاحيات', 'إدارة المستخدمين'),
                ('roles.create', 'إنشاء أدوار', 'إدارة المستخدمين'),
                ('roles.edit', 'تعديل أدوار', 'إدارة المستخدمين'),
                ('roles.delete', 'حذف أدوار', 'إدارة المستخدمين'),
                ('roles.assign', 'تعيين/إزالة أدوار للمستخدمين', 'إدارة المستخدمين'),

                # System & General Settings
                #Currencies
                ('settings.currencies.view', 'عرض العملات', 'الإعدادات العامة'),
                ('setting.currencies.add','الاعدادات العامة','اضافة العملات'),
                ('setting.currencies.delete','الاعدادات العامة','حذف العملات'),
                ('setting.currencies.edite','الاعدادات العامة','تعديل العملات'),
                ('settings.currencies.manage', 'إدارة العملات', 'الإعدادات العامة'),
                #Uom
                ('settings.uom.view', 'عرض وحدات القياس', 'الإعدادات العامة'),
                ('settings.uom.add', 'اضافة وحدات القياس', 'الإعدادات العامة'),
                ('settings.uom.delete', 'حذف وحدات القياس', 'الإعدادات العامة'),
                ('settings.uom.edite', 'تعديل وحدات القياس', 'الإعدادات العامة'),
                ('settings.uom.manage', 'إدارة وحدات القياس', 'الإعدادات العامة'),
                #Paymentterms
                ('settings.paymentterms.view', 'عرض شروط الدفع', 'الإعدادات العامة'),
                ('settings.paymentterms.add', 'اضافة شروط الدفع', 'الإعدادات العامة'),
                ('settings.paymentterms.delete', 'حذف شروط الدفع', 'الإعدادات العامة'),
                ('settings.paymentterms.edite', 'تعديل شروط الدفع', 'الإعدادات العامة'),
                ('settings.paymentterms.manage', 'إدارة شروط الدفع', 'الإعدادات العامة'),
                #Warehouse
                ('settings.warehouses.view', 'عرض المخازن', 'الإعدادات العامة'),
                ('settings.warehouses.add', 'اضافة المخازن', 'الإعدادات العامة'),
                ('settings.warehouses.delete', 'حذف المخازن', 'الإعدادات العامة'),
                ('settings.warehouses.edite', 'تعديل المخازن', 'الإعدادات العامة'),
                ('settings.warehouses.manage', 'إدارة المخازن', 'الإعدادات العامة'),
                #Customercatogries
                ('settings.customercategories.view', 'عرض فئات العملاء', 'الإعدادات العامة'),
                ('settings.customercategories.add', 'اضافة فئات العملاء', 'الإعدادات العامة'),
                ('settings.customercategories.delete', 'حذف فئات العملاء', 'الإعدادات العامة'),
                ('settings.customercategories.edite', 'تعديل فئات العملاء', 'الإعدادات العامة'),
                ('settings.customercategories.manage', 'إدارة فئات العملاء', 'الإعدادات العامة'),
      
                #Vendorcatogries
                ('settings.vendorcategories.view', 'عرض فئات الموردين', 'الإعدادات العامة'),
                ('settings.vendorcategories.add', 'اضافة فئات الموردين', 'الإعدادات العامة'),
                ('settings.vendorcategories.delete', 'حذف فئات الموردين', 'الإعدادات العامة'),
                ('settings.vendorcategories.edite', 'تعديل فئات الموردين', 'الإعدادات العامة'),
                ('settings.vendorcategories.manage', 'إدارة فئات الموردين', 'الإعدادات العامة'),
                
                ('settings.itemcategories.view', 'عرض فئات الأصناف', 'الإعدادات العامة'),
                ('settings.itemcategories.manage', 'إدارة فئات الأصناف', 'الإعدادات العامة'),
                ('settings.itemcategories.add', 'اضافة فئات الأصناف', 'الإعدادات العامة'),
                ('settings.itemcategories.delete', 'حذف فئات الأصناف', 'الإعدادات العامة'),
                ('settings.itemcategories.edite', 'تعديل فئات الأصناف', 'الإعدادات العامة'),

                # Master Data
                #Customer
                ('customers.view', 'عرض العملاء', 'البيانات الرئيسية'),
                ('customers.manage', 'إدارة العملاء (شامل)', 'البيانات الرئيسية'),
                ('customers.create', 'اضافة العملاء ', 'البيانات الرئيسية'),
                ('customers.delete', 'حذف العملاء ', 'البيانات الرئيسية'),
                ('customers.edite', 'تعديل العملاء ', 'البيانات الرئيسية'),

                #Vendor
                ('vendors.view', 'عرض الموردين', 'البيانات الرئيسية'),
                ('vendors.manage', 'إدارة الموردين (شامل)', 'البيانات الرئيسية'),
                ('vendors.create', 'اضافة الموردين', 'البيانات الرئيسية'),
                ('vendors.delete', 'حذف الموردين', 'البيانات الرئيسية'),
                ('vendors.edite', 'تعديل الموردين', 'البيانات الرئيسية'),

                 #Items
                ('items.view', 'عرض الأصناف', 'البيانات الرئيسية'),
                ('items.manage', 'إدارة الأصناف (شامل)', 'البيانات الرئيسية'),
                ('items.create', 'إنشاء الأصناف', 'البيانات الرئيسية'),
                ('items.edit', 'تعديل الأصناف', 'البيانات الرئيسية'),
                ('items.delete', 'حذف الأصناف', 'البيانات الرئيسية'),
                ('items.toggle_active', 'تفعيل/تعطيل الأصناف', 'البيانات الرئيسية'),

                # Inventory
                ('inventory.view', 'عرض المخزون', 'المخزون'),
                ('inventory.openingbalance.manage', 'إدارة أرصدة أول المدة', 'المخزون'),
                ('inventory.stockcounts.manage', 'إدارة عمليات الجرد', 'المخزون'),
                ('inventory.transactions.view', 'عرض حركات المخزون', 'المخزون'),

                # Purchases
                ('purchases.view', 'عرض بيانات المشتريات', 'المشتريات'),
                ('purchases.create', 'إنشاء مستندات المشتريات', 'المشتريات'),
                ('purchases.edit', 'تعديل مستندات المشتريات', 'المشتريات'),
                ('purchases.delete', 'حذف مستندات المشتريات', 'المشتريات'),
                ('purchases.approve', 'اعتماد مستندات المشتريات', 'المشتريات'),
                ('purchases.cancel', 'إلغاء مستندات المشتريات', 'المشتريات'),
                ('purchases.po.view', 'عرض أوامر الشراء', 'المشتريات'),
                ('purchases.po.create', 'إنشاء أوامر الشراء', 'المشتريات'),
                ('purchases.po.edit', 'تعديل أوامر الشراء', 'المشتريات'),
                ('purchases.po.delete', 'حذف أوامر الشراء', 'المشتريات'),
                ('purchases.po.approve', 'اعتماد أوامر الشراء', 'المشتريات'),
                ('purchases.po.cancel', 'إلغاء أوامر الشراء', 'المشتريات'),
                ('purchases.grn.view', 'عرض مستندات الاستلام', 'المشتريات'),
                ('purchases.grn.create', 'إنشاء مستندات الاستلام', 'المشتريات'),
                ('purchases.grn.edit', 'تعديل مستندات الاستلام', 'المشتريات'),
                ('purchases.grn.delete', 'حذف مستندات الاستلام', 'المشتريات'),
                ('purchases.grn.approve', 'اعتماد مستندات الاستلام', 'المشتريات'),
                ('purchases.grn.cancel', 'الغاء مستندات الاستلام', 'المشتريات'),
                ('purchases.bill.view', 'عرض فواتير الموردين', 'المشتريات'),
                ('purchases.bill.create', 'إنشاء فواتير الموردين', 'المشتريات'),
                ('purchases.bill.cancel', 'الغاء فواتير الموردين', 'المشتريات'),
                ('purchases.bill.edit', 'تعديل فواتير الموردين', 'المشتريات'),
                ('purchases.bill.delete', 'حذف فواتير الموردين', 'المشتريات'),
                ('purchases.bill.approve', 'اعتماد فواتير الموردين', 'المشتريات'),
                ('purchases.return.view', 'عرض مرتجعات المشتريات', 'المشتريات'),
                ('purchases.return.create', 'إنشاء مرتجعات المشتريات', 'المشتريات'),
                ('purchases.return.edit', 'تعديل مرتجعات المشتريات', 'المشتريات'),
                ('purchases.return.delete', 'حذف مرتجعات المشتريات', 'المشتريات'),
                ('purchases.return.approve', 'اعتماد مرتجعات المشتريات', 'المشتريات'),
                ('purchases.return.cancel', 'الغاء مرتجعات المشتريات', 'المشتريات'),
                ('purchases.reports.view', 'عرض تقارير المشتريات', 'المشتريات'),
                # Sales
                ('sales.view', 'عرض وحدة المبيعات', 'المبيعات'),

                # صلاحيات عروض الأسعار
                ('sales.quotations.view', 'عرض عروض الأسعار', 'المبيعات'),
                ('sales.quotations.manage', 'إدارة كاملة لعروض الأسعار', 'المبيعات'),
                ('sales.quotations.create', 'إنشاء عروض الأسعار', 'المبيعات'),
                ('sales.quotations.edit', 'تعديل عروض الأسعار (مسودة)', 'المبيعات'),
                ('sales.quotations.delete', 'حذف عروض الأسعار', 'المبيعات'),
                ('sales.quotations.confirm', 'تأكيد عروض الأسعار', 'المبيعات'),
                ('sales.quotations.cancel', 'إلغاء عروض الأسعار', 'المبيعات'),
                ('sales.quotations.convert_to_so', 'تحويل عرض السعر إلى أمر بيع', 'المبيعات'),
                ('sales.quotations.print', 'طباعة عروض الأسعار', 'المبيعات'),

                # صلاحيات أوامر البيع
                ('sales.orders.view', 'عرض أوامر البيع', 'المبيعات'),
                ('sales.orders.manage', 'إدارة كاملة لأوامر البيع', 'المبيعات'),
                ('sales.orders.create', 'إنشاء أوامر البيع', 'المبيعات'),
                ('sales.orders.edit', 'تعديل أوامر البيع (مسودة)', 'المبيعات'),
                ('sales.orders.delete', 'حذف أوامر البيع', 'المبيعات'),
                ('sales.orders.confirm', 'تأكيد أوامر البيع', 'المبيعات'),
                ('sales.orders.cancel', 'إلغاء أوامر البيع', 'المبيعات'),
                ('sales.orders.print', 'طباعة أوامر البيع', 'المبيعات'),

                # صلاحيات مذكرات التسليم
                ('sales.deliverynotes.view', 'عرض مذكرات التسليم', 'المبيعات'),
                ('sales.deliverynotes.manage', 'إدارة كاملة لمذكرات التسليم', 'المبيعات'),
                ('sales.deliverynotes.create', 'إنشاء مذكرات التسليم', 'المبيعات'),
                ('sales.deliverynotes.edit', 'تعديل مذكرات التسليم (مسودة)', 'المبيعات'),
                ('sales.deliverynotes.delete', 'حذف مذكرات التسليم', 'المبيعات'),
                ('sales.deliverynotes.ship', 'اعتماد شحن مذكرة التسليم (تؤثر على المخزون)', 'المبيعات'),
                ('sales.deliverynotes.cancel', 'إلغاء مذكرات التسليم', 'المبيعات'),
                ('sales.deliverynotes.print', 'طباعة مذكرات التسليم', 'المبيعات'),

                # صلاحيات فواتير المبيعات
                ('sales.invoices.view', 'عرض فواتير المبيعات', 'المبيعات'),
                ('sales.invoices.manage', 'إدارة كاملة لفواتير المبيعات', 'المبيعات'),
                ('sales.invoices.create_manual', 'إنشاء فاتورة يدوية', 'المبيعات'),
                ('sales.invoices.create_from_so', 'إنشاء فاتورة من أمر بيع', 'المبيعات'),
                ('sales.invoices.edit', 'تعديل الفواتير اليدوية', 'المبيعات'),
                ('sales.invoices.post', 'ترحيل الفواتير (تؤثر على الحسابات)', 'المبيعات'),
                ('sales.invoices.cancel', 'إلغاء الفواتير', 'المبيعات'),
                ('sales.invoices.print', 'طباعة الفواتير', 'المبيعات'),
                
                # صلاحيات مرتجعات المبيعات
                ('sales.returns.view', 'عرض مرتجعات المبيعات', 'المبيعات'),
                ('sales.returns.manage', 'إدارة كاملة لمرتجعات المبيعات', 'المبيعات'),
                ('sales.returns.create', 'إنشاء مرتجع مبيعات', 'المبيعات'),
                ('sales.returns.edit', 'تعديل مرتجعات المبيعات (مسودة)', 'المبيعات'),
                ('sales.returns.delete', 'حذف مرتجعات المبيعات', 'المبيعات'),
                ('sales.returns.approve', 'اعتماد المرتجعات (تؤثر على المخزون والحسابات)', 'المبيعات'),
                ('sales.returns.cancel', 'إلغاء المرتجعات', 'المبيعات'),
                ('sales.returns.print', 'طباعة إشعار دائن', 'المبيعات'),

                # صلاحيات نقاط البيع
                ('sales.pos.use', 'استخدام شاشة نقاط البيع', 'المبيعات'),
                # ===================================================
                # <<< نهاية قسم صلاحيات المبيعات >>>
                
                # Financials
                ('financial.receiptvouchers.view', 'عرض سندات القبض', 'السندات المالية'),
                ('financial.receiptvouchers.manage', 'إدارة سندات القبض', 'السندات المالية'),
                ('financial.paymentvouchers.view', 'عرض سندات الصرف', 'السندات المالية'),
                ('financial.paymentvouchers.manage', 'إدارة سندات الصرف', 'السندات المالية'),
                ('financial.journalvouchers.view', 'السندات المالية','عرض السندات اليومية'),
                ('financial.journalvouchers.manage', 'السندات المالية','ادارة السندات اليومية'),
                ('financial.journalvouchers.create', 'السندات المالية','انشاء السندات اليومية'),
                ('financial.journalvouchers.edit', 'تعديل السندات اليومية', 'السندات المالية'), # <-- صلاحية جديدة
                ('financial.journalvouchers.delete', 'حذف السندات اليومية', 'السندات المالية'), # <-- صلاحية جديدة
                ('financial.journalvouchers.post', 'ترحيل السندات اليومية', 'السندات المالية'), 
                ('financial.journalvouchers.edite', 'السندات المالية','تعديل السندات اليومية'),
                ('financial.journalvouchers.post', 'السندات المالية','نشر السندات اليومية'),
                ('financial.journalvouchers.cancel', 'السندات المالية','الغاء السندات اليومية'),
                ('gl.openingbalance.edit', 'تعديل الأرصدة الافتتاحية للحسابات', 'المحاسبة العامة'),
                ('gl.openingbalance.view', 'عرض الأرصدة الافتتاحية للحسابات', 'المحاسبة العامة'),
                ('gl.openingbalance.create', 'إضافة أرصدة افتتاحية للحسابات', 'المحاسبة العامة'),
                ('gl.openingbalance.delete', 'حذف قيد رصيد افتتاحي', 'المحاسبة العامة'),
                ('gl.openingbalance.manage', 'إدارة الأرصدة الافتتاحية للحسابات', 'المحاسبة العامة'),
                # --- نهاية الإضافة ---

                # Cash and Bank
                ('cashbank.accounts.view', 'عرض الحسابات البنكية والنقدية', 'النقدية والبنوك'),
                ('cashbank.accounts.manage', 'إدارة الحسابات البنكية والنقدية', 'النقدية والبنوك'),
                ('cashbank.transfers.view', 'عرض الحوالات', 'النقدية والبنوك'),
                ('cashbank.transfers.manage', 'إدارة الحوالات', 'النقدية والبنوك'),
                ('cashbank.reconciliation.manage', 'إدارة تسويات البنوك', 'النقدية والبنوك'),
                ('cashbank.cashier_shift.view', 'عرض نوبات الكاشير', 'النقدية والبنوك'),
                ('cashbank.cashier_shift.manage', 'إدارة نوبات الكاشير', 'النقدية والبنوك'),
                ('cashbank.cashier_shift.approve', 'اعتماد نوبات الكاشير', 'النقدية والبنوك'),
                ('cashbank.transactions.view', '  عرض حركة الحسابات البنكية', 'النقدية والبنوك'),
                ('cashbank.transactions.manage', '  ادارة حركة الحسابات البنكية', 'النقدية والبنوك'),
                ('cashbank.balances.view', '  أرصدة النقدية والبنوك', 'النقدية والبنوك'),
                ('cashbank.reconciliations.view', '  عرض تسويات الحسابات البنكية', 'النقدية والبنوك'),
                ('cashbank.reconciliations.create', '  انشاء تسويات الحسابات البنكية', 'النقدية والبنوك'),
                ('cashbank.reconciliations.approve', '  اعتماد تسويات  الحسابات البنكية', 'النقدية والبنوك'),
                ('accounting.coa.view','القيود اليومية','المحاسبة العامة'),
                ('accounting.coa.manage','القيود اليومية','المحاسبة العامة'),
                ('accounting.coa.delete','القيود اليومية','المحاسبة العامة'),
                ('gl.journal.view','القيود اليومية','المحاسبة العامة'),
                ('gl.journal.edit','القيود اليومية','المحاسبة العامة'),
                ('gl.journal.add','القيود اليومية','المحاسبة العامة'),
                ('gl.reports.view','تقارير الاستاذ العام ','المحاسبة العامة'),
                ('gl.accounting_periods.view','ميزان المراجعه ','المحاسبة العامة'),
                ('gl.accounting_periods.manage','ميزان المراجعه ','المحاسبة العامة'),
                ('gl.periods.view',' الفترة المحاسبية ','المحاسبة العامة'),
                ('gl.periods.manage',' ادارة الفترة المحاسبية ','المحاسبة العامة'),
               
                # Reports
                ('reports.view', 'عرض التقارير (شامل)', 'التقارير'),
                ('reports.financial.view', 'عرض التقارير المالية', 'التقارير'),
                ('reports.inventory.view', 'عرض تقارير المخزون', 'التقارير'),
                ('reports.sales.view', 'عرض تقارير المبيعات', 'التقارير'),
                ('reports.purchases.view', 'عرض تقارير المشتريات', 'التقارير'),
                ('security.passwordpolicy.manage', 'إدارة سياسات كلمات المرور', 'الأمان والصلاحيات'),
                ('security.2fa.manage', 'إدارة المصادقة الثنائية', 'الأمان والصلاحيات'), # <<< أضف هذا السطر



                # System Wide
                ('system.auditlog.view', 'عرض سجل التدقيق', 'النظام'),
                ('system.settings.view', 'عرض إعدادات النظام', 'النظام'),
            ]
            cursor.executemany("INSERT OR IGNORE INTO Permissions (permission_key, description, module_name) VALUES (?, ?, ?)", permissions_data)
            print(f"DB_SETUP: Initial Permissions inserted: {len(permissions_data)} permissions.")

        # Assign all permissions to Administrator role
        admin_role = cursor.execute("SELECT id FROM Roles WHERE name = ?", ("admin",)).fetchone()
        if admin_role:
            admin_role_id = admin_role['id']
            all_permissions = cursor.execute("SELECT id FROM Permissions").fetchall()
            
            assigned_perms_cursor = cursor.execute("SELECT permission_id FROM RolePermissions WHERE role_id = ?", (admin_role_id,))
            assigned_perm_ids = {row['permission_id'] for row in assigned_perms_cursor}

            permissions_to_assign = []
            for perm in all_permissions:
                if perm['id'] not in assigned_perm_ids:
                    permissions_to_assign.append((admin_role_id, perm['id']))
            
            if permissions_to_assign:
                cursor.executemany("INSERT OR IGNORE INTO RolePermissions (role_id, permission_id) VALUES (?, ?)", permissions_to_assign)
                print(f"DB_SETUP: Assigned {len(permissions_to_assign)} new permissions to 'admin' role.")

        # Create default admin user if not exists
        cursor.execute("SELECT COUNT(*) FROM Users WHERE username = ?", ("admin",))
        if cursor.fetchone()[0] == 0:
            auth = AuthManager()
            hashed_password = auth.hash_password("adminP@sswOrd123!")

            admin_role_for_user_query = cursor.execute("SELECT id FROM Roles WHERE name = ?", ("admin",)).fetchone()
            admin_role_id_for_user = admin_role_for_user_query['id'] if admin_role_for_user_query else None

            if not admin_role_id_for_user:
                print("DB_SETUP: Critical: 'admin' role ID not found for user creation.")
            elif hashed_password:
                print("DB_SETUP: Attempting to insert admin user...")
                cursor.execute("INSERT INTO Users (username, password_hash, full_name, email, is_active, default_role_id) VALUES (?, ?, ?, ?, 1, ?)",
                               ("admin", hashed_password, "Default Administrator", "admin@system.local", admin_role_id_for_user))
                admin_user_id = cursor.lastrowid
                if admin_user_id:
                    print(f"DB_SETUP: Admin user created with ID: {admin_user_id}, assigning to role ID: {admin_role_id_for_user}")
                    cursor.execute("INSERT OR IGNORE INTO UserRoles (user_id, role_id) VALUES (?,?)", (admin_user_id, admin_role_id_for_user))
                    print("DB_SETUP: Default admin user created and assigned 'admin' role.")
                else:
                    print("DB_SETUP: Failed to get lastrowid for admin user.")
            else:
                 print("DB_SETUP: Could not create default admin user: Password hashing failed.")
        else:
            print("DB_SETUP: Admin user already exists.")

        conn.commit()
        print("DB_SETUP: insert_initial_data committed successfully.")

    except sqlite3.Error as e:
        print(f"DB_SETUP: Database error during initial data insertion: {e}")
        if conn:
            conn.rollback()
        raise
    except ImportError as e_imp:
        print(f"DB_SETUP: Could not import AuthManager for password hashing: {e_imp}. Make sure 'core.auth_manager' is accessible.")
        if conn: conn.rollback()
        raise
    except Exception as ex:
        print(f"DB_SETUP: An unexpected error occurred in insert_initial_data: {ex}")
        if conn: conn.rollback()
        raise
    finally:
        if conn:
            conn.close()

def link_default_accounts_to_categories():
    """
    [جديد] يقوم بتحديث فئات الأصناف لربطها بالحسابات الافتراضية
    من شجرة الحسابات. يجب استدعاء هذه الدالة بعد insert_initial_data.
    """
    print("DB_SETUP: Linking default accounts to item categories...")
    
    # تعريف أكواد الحسابات وأكواد الفئات
    links = {
        'default_revenue_account_id': ('411000', ['113000']), # إيراد المبيعات -> فئة المخزون الرئيسية
        'default_cogs_account_id': ('510000', ['113000']),    # تكلفة البضاعة المباعة -> فئة المخزون الرئيسية
        'default_inventory_account_id': ('113000', ['113000']) # المخزون -> فئة المخزون الرئيسية
    }
    
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        for account_field, (account_code, category_codes) in links.items():
            # جلب ID الحساب
            cursor.execute("SELECT id FROM ChartOfAccounts WHERE account_code = ?", (account_code,))
            account_row = cursor.fetchone()
            if not account_row:
                print(f"DB_SETUP Warning: Account with code '{account_code}' not found. Cannot link.")
                continue
            account_id = account_row[0]
            
            # جلب IDs الفئات
            # الاستعلام يستخدم '?' كـ placeholder لمنع SQL Injection
            placeholders = ', '.join('?' for _ in category_codes)
            cursor.execute(f"SELECT id FROM ItemCategories WHERE category_code IN ({placeholders})", category_codes)
            category_rows = cursor.fetchall()
            category_ids = [row[0] for row in category_rows]

            if not category_ids:
                print(f"DB_SETUP Warning: No categories found for codes {category_codes}. Cannot link.")
                continue

            # تحديث الفئات
            update_query = f"UPDATE ItemCategories SET {account_field} = ? WHERE id IN ({', '.join('?' for _ in category_ids)})"
            params = [account_id] + category_ids
            cursor.execute(update_query, params)
            print(f"DB_SETUP: Linked {account_field} (ID: {account_id}) to {cursor.rowcount} categories.")

        conn.commit()
        print("DB_SETUP: Finished linking default accounts.")
    except sqlite3.Error as e:
        print(f"DB_SETUP: Database error during linking accounts to categories: {e}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()


def add_security_permissions():
    """إضافة صلاحيات الأمان الجديدة واسنادها للمدير."""
    permissions = [
        ("security.auditlog.view", "عرض سجل الأنشطة", "الأمان والصلاحيات"),
        ("security.passwordpolicy.manage", "إدارة سياسات كلمات المرور", "الأمان والصلاحيات"),
        ("security.twofactor.manage", "إدارة المصادقة الثنائية", "الأمان والصلاحيات"),
        ("security.iprestriction.manage", "إدارة تقييد الوصول (IP)", "الأمان والصلاحيات"),
        ("security.time_restriction.manage", "إدارة تقييد الوصول (الوقت)", "الأمان والصلاحيات"), # تأكدت من تصحيح الاسم هنا أيضاً
    ]
    
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        # 1. جلب معرف دور المدير (Admin Role ID)
        cursor.execute("SELECT id FROM Roles WHERE name = 'admin'")
        admin_role_row = cursor.fetchone()
        admin_role_id = admin_role_row[0] if admin_role_row else None

        for permission_key, description, module_name in permissions:
            # 2. إدخال الصلاحية في جدول Permissions
            cursor.execute("""
                INSERT OR IGNORE INTO Permissions (permission_key, description, module_name)
                VALUES (?, ?, ?)
            """, (permission_key, description, module_name))
            
            # 3. جلب معرف الصلاحية (سواء كانت جديدة أو موجودة مسبقاً)
            cursor.execute("SELECT id FROM Permissions WHERE permission_key = ?", (permission_key,))
            perm_row = cursor.fetchone()
            
            if perm_row and admin_role_id:
                perm_id = perm_row[0]
                # 4. ربط الصلاحية بدور المدير في جدول RolePermissions
                cursor.execute("""
                    INSERT OR IGNORE INTO RolePermissions (role_id, permission_id)
                    VALUES (?, ?)
                """, (admin_role_id, perm_id))
                print(f"Permission '{permission_key}' assigned to Admin role.")

        conn.commit()
        print("Security permissions added and assigned to Admin.")
        
    except sqlite3.Error as e:
        print(f"Database error in add_security_permissions: {e}")
        if conn: conn.rollback()
    finally:
        if conn: conn.close()

def add_initial_cash_bank_setup_data():
    print("Attempting to add initial cash/bank setup data...")
    # 1. التأكد من وجود نوع الحساب "Assets"
    asset_type_id = None
    try:
        asset_type_row = execute_query("SELECT id FROM AccountTypes WHERE LOWER(name) = LOWER(?)", (COA_TYPE_NAME_ASSET.lower(),), fetch_one=True)
        if asset_type_row:
            asset_type_id = asset_type_row[0]
        else:
            print(f"Error: Base account type '{COA_TYPE_NAME_ASSET}' not found. Please ensure it's created by create_accounting_core_tables or insert_initial_data.")
            return # لا يمكن المتابعة بدون نوع الأصول الأساسي
    except Exception as e:
        print(f"Error querying AccountTypes for '{COA_TYPE_NAME_ASSET}': {e}")
        return

    if not asset_type_id:
        print(f"Failed to retrieve ID for base account type '{COA_TYPE_NAME_ASSET}'. Aborting initial cash/bank data setup.")
        return

    # 2. إضافة أنواع الحسابات التشغيلية للبنوك والصناديق (إذا لم تكن موجودة)
    # هذه الأنواع هي لتصنيف حسابات البنك/الصندوق داخل شجرة الحسابات، وتكون طبيعتها "أصول"
    operational_account_types = [
        (COA_TYPE_NAME_BANK_OPERATIONAL, COA_TYPE_NAME_ASSET, "Debit", "Operational bank accounts linked to BankAccounts table"),
        (COA_TYPE_NAME_CASH_OPERATIONAL, COA_TYPE_NAME_ASSET, "Debit", "Operational cash accounts linked to BankAccounts table")
    ]
    for name, base_type, normal_balance, desc in operational_account_types:
        try:
            # استخدام INSERT OR IGNORE لتجنب الخطأ إذا كان النوع موجودًا بناءً على الاسم الفريد
            execute_query("""
                INSERT OR IGNORE INTO AccountTypes (name, base_type, normal_balance, description)
                VALUES (?, ?, ?, ?)
            """, (name, base_type, normal_balance, desc))
        except Exception as e:
            print(f"Error inserting AccountType '{name}': {e}")
    print("Operational account types (Bank/Cash) ensured in AccountTypes.")

    # 3. جلب IDs لأنواع الحسابات التشغيلية التي تم إنشاؤها/التأكد منها
    bank_op_type_id_row = execute_query("SELECT id FROM AccountTypes WHERE LOWER(name) = LOWER(?)", (COA_TYPE_NAME_BANK_OPERATIONAL.lower(),), fetch_one=True)
    cash_op_type_id_row = execute_query("SELECT id FROM AccountTypes WHERE LOWER(name) = LOWER(?)", (COA_TYPE_NAME_CASH_OPERATIONAL.lower(),), fetch_one=True)

    bank_operational_account_type_id = bank_op_type_id_row[0] if bank_op_type_id_row else None
    cash_operational_account_type_id = cash_op_type_id_row[0] if cash_op_type_id_row else None

    if not bank_operational_account_type_id or not cash_operational_account_type_id:
        print("Error: Could not find/create operational account type IDs for Bank/Cash. Aborting COA parent setup.")
        return

    # 4. إضافة الحسابات الأب في شجرة الحسابات (إذا لم تكن موجودة)
    # أولاً، الحساب الرئيسي "النقدية وما في حكمها"
    main_cash_bank_parent_id = None
    try:
        coa_parent_row = execute_query("SELECT id FROM ChartOfAccounts WHERE account_code = ?", (PARENT_COA_CASH_AND_BANK_GROUP_CODE,), fetch_one=True)
        if coa_parent_row:
            main_cash_bank_parent_id = coa_parent_row[0]
        else:
            main_cash_bank_parent_id = execute_query("""
                INSERT INTO ChartOfAccounts (account_code, account_name, account_type_id, parent_account_id, is_sub_account, allow_manual_entry, description)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (PARENT_COA_CASH_AND_BANK_GROUP_CODE, PARENT_COA_CASH_AND_BANK_GROUP_NAME, asset_type_id, None, 0, 0, "Main group for all cash and bank assets"), return_last_row_id=True)
        print(f"Main Cash & Bank Group COA entry ensured/created with ID: {main_cash_bank_parent_id}")
    except Exception as e:
        print(f"Error creating/finding main cash & bank parent COA '{PARENT_COA_CASH_AND_BANK_GROUP_CODE}': {e}")
        return # لا يمكن المتابعة بدون هذا الأب الرئيسي

    if not main_cash_bank_parent_id:
        print(f"Failed to create/find main cash & bank parent COA. Aborting further setup.")
        return

    # ثانيًا، الحسابات الأب الفرعية للبنوك والصناديق تحت "النقدية وما في حكمها"
    sub_parent_accounts_coa = [
        (PARENT_COA_BANK_ACCOUNTS_GROUP_CODE, PARENT_COA_BANK_ACCOUNTS_GROUP_NAME, bank_operational_account_type_id, main_cash_bank_parent_id, "Parent group for all operational bank accounts"),
        (PARENT_COA_CASH_ACCOUNTS_GROUP_CODE, PARENT_COA_CASH_ACCOUNTS_GROUP_NAME, cash_operational_account_type_id, main_cash_bank_parent_id, "Parent group for all operational cash accounts")
    ]

    for code, name, type_id, parent_id, desc in sub_parent_accounts_coa:
        try:
            # استخدام INSERT OR IGNORE لتجنب الخطأ إذا كان الحساب موجودًا بناءً على account_code الفريد
            existing_row = execute_query("SELECT id FROM ChartOfAccounts WHERE account_code = ?", (code,), fetch_one=True)
            if not existing_row:
                 execute_query("""
                    INSERT INTO ChartOfAccounts (account_code, account_name, account_type_id, parent_account_id, is_sub_account, allow_manual_entry, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (code, name, type_id, parent_id, 0, 0, desc)) # is_sub_account=0 (حساب تجميعي), allow_manual_entry=0
        except Exception as e:
            print(f"Error inserting COA parent '{code}': {e}")
    print("Sub-parent COA entries for Bank Group and Cash Group ensured.")




def setup_database():
    print(f"Starting database setup... Using database file: {DB_PATH}")
    create_general_tables()
    create_settings_table() 
    create_security_tables()
    create_accounting_core_tables()
    create_customer_vendor_tables()
    create_inventory_item_tables()
    create_journal_tables()
    create_cash_bank_tables()
    create_inventory_transaction_related_tables()
    create_sales_purchase_tables()
    add_initial_cash_bank_setup_data()
    create_financial_voucher_tables()
    create_cash_bank_management_tables()
    create_purchasing_tables()
    create_print_settings_table()
    create_vendor_support_tables()
    create_sales_tables()
    create_inventory_operations_tables()
    create_password_policy_table()
    create_2fa_settings_table()
    create_permission_levels_table()
    add_ip_restriction_support()
    add_time_restriction_support()
    create_account_opening_balances_table()
    add_initial_cash_bank_setup_data() # تعتمد على ChartOfAccounts و AccountTypes
    create_quick_access_preferences_table()
    create_alerts_table() 

    
    insert_initial_data() # Insert basic data after tables are created
    link_default_accounts_to_categories() # [جديد] استدعاء دالة الربط

    add_security_permissions()

    print("Database setup completed.")

if __name__ == "__main__":
    # 1. تحديد المسار الصحيح للمشروع (بالصعود مستوى واحد من مجلد core)
    CORE_DIR = os.path.dirname(os.path.abspath(__file__)) # هذا يعطينا مسار مجلد core
    PROJECT_ROOT = os.path.dirname(CORE_DIR) # <<< هذا السطر يصعد إلى المجلد الرئيسي accounting_system
    
    # الآن يبحث عن مجلد database في المسار الرئيسي الصحيح
    DATABASE_DIR = os.path.join(PROJECT_ROOT, 'database') 
    DEV_DB_PATH = os.path.join(DATABASE_DIR, 'accounting_system.db')

    # 2. التأكد من وجود مجلد قاعدة البيانات، وإنشائه إذا لم يكن موجودًا
    os.makedirs(DATABASE_DIR, exist_ok=True)
    
    # 3. نحذف قاعدة البيانات القديمة للتطوير (اختياري)
    if os.path.exists(DEV_DB_PATH):
       os.remove(DEV_DB_PATH)
       print(f"DB_SETUP (Dev): Deleted old database for clean setup.")

    # 4. نعيّن المسار الصحيح ونقوم بالإعداد
    print(f"DB_SETUP (Dev): Setting up new database at: {DEV_DB_PATH}")
    set_database_path(DEV_DB_PATH)
    setup_database()