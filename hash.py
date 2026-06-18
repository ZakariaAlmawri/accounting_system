import bcrypt
import sys

# تحقق مما إذا كان تم تمرير كلمة المرور كوسيط سطر أوامر
if len(sys.argv) > 1:
    password_to_hash = sys.argv[1]
else:
    # إذا لم يتم تمريرها، استخدم قيمة افتراضية (غير آمن في سكريبت دائم)
    # أو اطلب من المستخدم إدخالها بشكل آمن (باستخدام getpass)
    print("Usage: python generate_bcrypt_hash.py <your_admin_password>")
    print("Generating hash for a default password (adminP@sswOrd) for demonstration.")
    password_to_hash = "Z2020Zezo" # <<< غيّر هذا إلى كلمة المرور التي تريدها إذا لم تمررها كوسيط


# تحويل كلمة المرور إلى بايت (bcrypt يعمل مع البايت)
password_bytes = password_to_hash.encode('utf-8')

# توليد "ملح" (salt) وتجزئة كلمة المرور باستخدام bcrypt
# gensalt() تولد ملح جديد تلقائياً بعامل تكلفة افتراضي (غالباً 12)
# عامل التكلفة يؤثر على مدى صعوبة عملية التجزئة والتحقق، وبالتالي على الأمان والسرعة.
hashed_bytes = bcrypt.hashpw(password_bytes, bcrypt.gensalt())

# فك ترميز البايت المجزأة إلى سلسلة نصية لتخزينها في قاعدة البيانات
hashed_password_str = hashed_bytes.decode('utf-8')

print("\n--- bcrypt Hash Generated ---")
print(f"Your plain password: {password_to_hash}")
print(f"Use this bcrypt hash for 'admin':")
print(hashed_password_str)
print("-----------------------------\n")

# يمكنك الآن نسخ السلسلة النصية hashed_password_str