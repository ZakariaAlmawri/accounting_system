"""
وحدة إدارة صور الأصناف في نظام المحاسبة المتكامل
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QAbstractItemView, QGroupBox, QDialog, QComboBox, QSpinBox, QCheckBox,
    QFileDialog, QTabWidget, QRadioButton, QButtonGroup, QScrollArea,
    QSplitter, QFrame, QSizePolicy, QSlider, QDialogButtonBox, QGraphicsView,
    QGraphicsScene, QGraphicsPixmapItem, QGraphicsRectItem
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QBuffer, QByteArray, QTimer, QRectF, QPointF
from PyQt6.QtGui import QIcon, QPixmap, QImage, QPalette, QColor, QTransform, QBrush, QPen
from modules.inventory.item_manager import ItemManager # افترض أنه موجود في المسار الصحيح
import os
import io
import base64
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
import zipfile # استيراد جديد

# تم استيراد ItemManager مرة واحدة في الأعلى بالفعل إذا كان موجودًا

# --- Mock ItemManager for testing if not available ---
# إذا كان لديك ItemManager حقيقي، احذف أو علّق هذا الجزء

class ItemImageManagerWidget(QWidget):
    """
    واجهة إدارة صور الأصناف
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.item_manager = ItemManager() # تعديل: استخدام المدير الحقيقي
        # ... (بقية متغيرات __init__ تبقى كما هي)
        self.init_ui()
        self.load_items()

    def init_ui(self):
        self.setWindowTitle("إدارة صور الأصناف")
        self.setGeometry(100, 100, 1000, 700) # حجم افتراضي للنافذة

        # --- التخطيط الرئيسي للويدجت ---
        outer_layout = QVBoxLayout(self) # هذا هو التخطيط الرئيسي للـ ItemImageManagerWidget

        # --- منطقة التمرير الشاملة ---
        global_scroll_area = QScrollArea()
        global_scroll_area.setWidgetResizable(True) # مهم جداً للسماح للويدجت الداخلي بالتمدد
        global_scroll_area.setFrameShape(QFrame.Shape.NoFrame) # إزالة الإطار إذا رغبت
        outer_layout.addWidget(global_scroll_area) # إضافة منطقة التمرير إلى التخطيط الخارجي

        # --- ويدجت المحتوى الرئيسي الذي سيوضع داخل منطقة التمرير ---
        main_content_widget = QWidget()
        global_scroll_area.setWidget(main_content_widget) # وضع ويدجت المحتوى داخل منطقة التمرير

        # --- تخطيط المحتوى الرئيسي (داخل منطقة التمرير) ---
        main_layout = QVBoxLayout(main_content_widget)
        # لا حاجة لـ setContentsMargins هنا لأنها ستكون على الويدجت الداخلي إذا لزم الأمر

        # --- تقسيم الواجهة إلى قسمين (داخل المحتوى الرئيسي) ---
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- القسم الأيسر: قائمة الأصناف ---
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(5, 5, 5, 5)
        left_layout.setSpacing(8)

        # مجموعة البحث
        search_group = QGroupBox("البحث عن صنف")
        # search_group.setMinimumHeight(80) # زيادة ارتفاع مجموعة البحث قليلاً
        search_layout = QHBoxLayout(search_group)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("ابحث بالكود أو الاسم")
        self.search_input.textChanged.connect(self.filter_items)
        self.search_input.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed) # السماح بالتمدد الأفقي
        self.search_input.setMinimumHeight(30) # زيادة ارتفاع حقل البحث
        search_layout.addWidget(self.search_input)

        self.search_button = QPushButton("بحث")
        self.search_button.clicked.connect(self.filter_items)
        self.search_button.setMinimumHeight(30) # زيادة ارتفاع زر البحث
        search_layout.addWidget(self.search_button)
        left_layout.addWidget(search_group)

        # جدول الأصناف
        # لا حاجة لـ QScrollArea منفصلة هنا لأن الجدول سيكون جزءًا من التمرير الشامل
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(3)
        self.items_table.setHorizontalHeaderLabels(["كود الصنف", "اسم الصنف", "لديه صورة"])
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch) # تمدد الأعمدة
        self.items_table.horizontalHeader().setStretchLastSection(True) # تمدد العمود الأخير
        self.items_table.verticalHeader().setVisible(False)
        self.items_table.setAlternatingRowColors(True) # خاصية Qt قياسية، ليست QSS
        self.items_table.clicked.connect(self.item_selected)
        self.items_table.setMinimumHeight(300) # ارتفاع أدنى للجدول لضمان ظهوره بشكل جيد
        left_layout.addWidget(self.items_table, 1) # السماح للجدول بالتمدد عمودياً

        # --- القسم الأيمن: عرض وتحرير الصورة ---
        # لا حاجة لـ QScrollArea منفصل للقسم الأيمن بسبب التمرير الشامل
        right_widget_container = QWidget()
        right_layout = QVBoxLayout(right_widget_container)
        right_layout.setContentsMargins(5, 5, 5, 5)
        right_layout.setSpacing(8)

        # مجموعة معلومات الصنف
        item_info_group = QGroupBox("معلومات الصنف")
        item_info_group.setMinimumHeight(120) # زيادة ارتفاع مجموعة معلومات الصنف
        item_info_layout = QFormLayout(item_info_group)
        item_info_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        item_info_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow) # السماح للحقول بالنمو

        self.item_code_label = QLabel("-") # قيمة افتراضية
        item_info_layout.addRow("كود الصنف:", self.item_code_label)

        self.item_name_label = QLabel("-")
        item_info_layout.addRow("اسم الصنف:", self.item_name_label)

        self.item_category_label = QLabel("-")
        item_info_layout.addRow("الفئة:", self.item_category_label)
        right_layout.addWidget(item_info_group)

        # مجموعة الصورة
        image_group = QGroupBox("صورة الصنف")
        image_layout = QVBoxLayout(image_group)
        image_layout.setSpacing(8)

        self.image_label = QLabel("اختر صنفًا لعرض صورته")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumSize(250, 250) # حجم أدنى ثابت
        # السماح بالتمدد ولكن مع الحفاظ على إمكانية عرض الصورة بشكل جيد
        self.image_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.image_label.setFrameShape(QFrame.Shape.Panel) # إطار بسيط لتمييز منطقة الصورة
        self.image_label.setFrameShadow(QFrame.Shadow.Sunken)
        image_layout.addWidget(self.image_label, 1) # السماح بالتمدد العمودي

        image_buttons_layout = QHBoxLayout()
        image_buttons_layout.setSpacing(8)
        self.upload_button = QPushButton("تحميل صورة")
        self.upload_button.clicked.connect(self.upload_image)
        image_buttons_layout.addWidget(self.upload_button)

        self.capture_button = QPushButton("التقاط صورة")
        self.capture_button.clicked.connect(self.capture_image)
        image_buttons_layout.addWidget(self.capture_button)

        self.edit_button = QPushButton("تحرير الصورة")
        self.edit_button.clicked.connect(self.edit_image)
        self.edit_button.setEnabled(False)
        image_buttons_layout.addWidget(self.edit_button)

        self.delete_button = QPushButton("حذف الصورة")
        self.delete_button.clicked.connect(self.delete_image)
        self.delete_button.setEnabled(False)
        image_buttons_layout.addWidget(self.delete_button)
        image_layout.addLayout(image_buttons_layout)
        right_layout.addWidget(image_group, 1) # السماح لمجموعة الصورة بالتمدد

        # إضافة القسمين إلى المقسم
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget_container)
        splitter.setSizes([350, 650]) # نسب تقسيم أولية، يمكن للمستخدم تغييرها
        splitter.setStretchFactor(0, 0) # القسم الأيسر لا يتمدد بشكل كبير
        splitter.setStretchFactor(1, 1) # القسم الأيمن يتمدد أكثر

        main_layout.addWidget(splitter, 1) # السماح للمقسم بالتمدد داخل المحتوى الرئيسي

        # تبويبات إضافية (داخل المحتوى الرئيسي)
        self.tabs = QTabWidget()
        self.multiple_images_tab = QWidget()
        self.init_multiple_images_tab()
        self.tabs.addTab(self.multiple_images_tab, "الصور المتعددة")

        self.import_export_tab = QWidget()
        self.init_import_export_tab()
        self.tabs.addTab(self.import_export_tab, "استيراد/تصدير الصور")
        main_layout.addWidget(self.tabs)

        self.current_image_pixmap = None
        self.current_item_id = None

    def init_multiple_images_tab(self):
        layout = QVBoxLayout(self.multiple_images_tab)
        layout.setContentsMargins(8,8,8,8)
        layout.setSpacing(10)

        images_group = QGroupBox("الصور المتعددة للصنف")
        images_layout = QVBoxLayout(images_group)

        thumbnails_scroll = QScrollArea() # تمرير أفقي للصور المصغرة
        thumbnails_scroll.setWidgetResizable(True)
        thumbnails_scroll.setFixedHeight(130)
        thumbnails_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        thumbnails_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        thumbnails_container = QWidget()
        self.thumbnails_hbox_layout = QHBoxLayout(thumbnails_container) # تخزين التخطيط
        self.thumbnails_hbox_layout.setAlignment(Qt.AlignmentFlag.AlignLeft) # محاذاة لليسار
        self.thumbnails_hbox_layout.setSpacing(5)

        self.thumbnail_labels = []
        for i in range(5): # عدد ثابت للصور المصغرة كبداية
            thumbnail_label = QLabel(f"صورة {i+1}")
            thumbnail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            thumbnail_label.setFixedSize(100, 100)
            thumbnail_label.setFrameShape(QFrame.Shape.StyledPanel)
            # استخدام دالة lambda لتمرير المؤشر الصحيح
            thumbnail_label.mousePressEvent = lambda event, idx=i: self.thumbnail_clicked(idx)
            self.thumbnails_hbox_layout.addWidget(thumbnail_label)
            self.thumbnail_labels.append(thumbnail_label)
        
        thumbnails_scroll.setWidget(thumbnails_container)
        images_layout.addWidget(thumbnails_scroll)

        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        self.add_image_button = QPushButton("إضافة صورة")
        self.add_image_button.clicked.connect(self.add_additional_image)
        buttons_layout.addWidget(self.add_image_button)

        self.remove_image_button = QPushButton("حذف المحددة")
        self.remove_image_button.clicked.connect(self.remove_additional_image)
        buttons_layout.addWidget(self.remove_image_button)

        self.set_primary_button = QPushButton("تعيين كرئيسية")
        self.set_primary_button.clicked.connect(self.set_primary_image)
        buttons_layout.addWidget(self.set_primary_button)
        buttons_layout.addStretch()
        images_layout.addLayout(buttons_layout)
        layout.addWidget(images_group)
        layout.addStretch()

        self.additional_images_pixmaps = []
        self.selected_thumbnail_index = -1

    def init_import_export_tab(self):
        # لا حاجة لـ QScrollArea هنا لأن التبويب بأكمله سيكون جزءًا من التمرير الشامل
        main_tab_layout = QVBoxLayout(self.import_export_tab)
        main_tab_layout.setContentsMargins(8,8,8,8)
        main_tab_layout.setSpacing(15)

        import_group = QGroupBox("استيراد الصور")
        import_layout = QVBoxLayout(import_group)
        import_description = QLabel("استيراد صور الأصناف من مجلد. يجب أن تكون أسماء الملفات مطابقة لأكواد الأصناف.")
        import_description.setWordWrap(True)
        import_layout.addWidget(import_description)
        import_buttons_layout = QHBoxLayout()
        self.import_folder_button = QPushButton("اختيار مجلد الاستيراد")
        self.import_folder_button.clicked.connect(self.import_images_from_folder)
        import_buttons_layout.addWidget(self.import_folder_button)
        self.import_zip_button = QPushButton("استيراد من ملف مضغوط")
        self.import_zip_button.clicked.connect(self.import_images_from_zip)
        import_buttons_layout.addWidget(self.import_zip_button)
        import_layout.addLayout(import_buttons_layout)
        main_tab_layout.addWidget(import_group)

        export_group = QGroupBox("تصدير الصور")
        export_layout = QVBoxLayout(export_group)
        export_description = QLabel("تصدير صور الأصناف إلى مجلد أو ملف مضغوط.")
        export_description.setWordWrap(True)
        export_layout.addWidget(export_description)
        export_buttons_layout = QHBoxLayout()
        self.export_folder_button = QPushButton("تصدير إلى مجلد")
        self.export_folder_button.clicked.connect(self.export_images_to_folder)
        export_buttons_layout.addWidget(self.export_folder_button)
        self.export_zip_button = QPushButton("تصدير إلى ملف مضغوط")
        self.export_zip_button.clicked.connect(self.export_images_to_zip)
        export_buttons_layout.addWidget(self.export_zip_button)
        export_layout.addLayout(export_buttons_layout)
        main_tab_layout.addWidget(export_group)

        backup_group = QGroupBox("النسخ الاحتياطي")
        backup_layout = QVBoxLayout(backup_group)
        backup_description = QLabel("إنشاء نسخة احتياطية من جميع صور الأصناف أو استعادتها.")
        backup_description.setWordWrap(True)
        backup_layout.addWidget(backup_description)
        backup_buttons_layout = QHBoxLayout()
        self.backup_button = QPushButton("إنشاء نسخة احتياطية")
        self.backup_button.clicked.connect(self.create_backup)
        backup_buttons_layout.addWidget(self.backup_button)
        self.restore_button = QPushButton("استعادة من نسخة احتياطية")
        self.restore_button.clicked.connect(self.restore_from_backup)
        backup_buttons_layout.addWidget(self.restore_button)
        backup_layout.addLayout(backup_buttons_layout)
        main_tab_layout.addWidget(backup_group)
        main_tab_layout.addStretch()


    def load_items(self):
        """ # تعديل: تحميل الأصناف من قاعدة البيانات الحقيقية. """
        self.items_table.setRowCount(0)
        try:
            items = self.item_manager.get_all_items_summary() # استدعاء الدالة الحقيقية
            if items:
                self.items_table.setRowCount(len(items))
                for row_idx, item_row in enumerate(items):
                    item = dict(item_row)
                    code_item = QTableWidgetItem(item['item_code'])
                    # تخزين ID الصنف
                    code_item.setData(Qt.ItemDataRole.UserRole, item['id'])
                    self.items_table.setItem(row_idx, 0, code_item)
                    self.items_table.setItem(row_idx, 1, QTableWidgetItem(item['name_ar']))
                    has_image_text = "نعم" if item.get('image_count', 0) > 0 else "لا"
                    has_image_item = QTableWidgetItem(has_image_text)
                    has_image_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.items_table.setItem(row_idx, 2, has_image_item)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل قائمة الأصناف: {e}")

    def filter_items(self):
        search_text = self.search_input.text().strip().lower()
        for row in range(self.items_table.rowCount()):
            item_code = self.items_table.item(row, 0).text().lower()
            item_name = self.items_table.item(row, 1).text().lower()
            self.items_table.setRowHidden(row, not (search_text in item_code or search_text in item_name))

    def item_selected(self):
        """ # تعديل: جلب الصور الحقيقية من قاعدة البيانات. """
        selected_rows = self.items_table.selectedItems()
        if not selected_rows:
            self.clear_item_info_and_image()
            return
        
        item_id = self.items_table.item(selected_rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        if item_id == self.current_item_id: return

        try:
            item_details = self.item_manager.get_item_details(item_id)
            if item_details:
                self.current_item_id = item_id
                self.item_code_label.setText(item_details['item_code'])
                self.item_name_label.setText(item_details['name_ar'])
                # ... (يمكن إضافة المزيد من التفاصيل)

                # جلب كل الصور
                self.all_item_images_data = self.item_manager.get_item_images(item_id)
                self.update_image_displays()
            else:
                self.clear_item_info_and_image()
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في جلب تفاصيل الصنف: {e}")

    def update_image_displays(self):
        """ # إضافة: دالة مركزية لتحديث عرض الصورة الرئيسية والمصغرات. """
        self.clear_image_display()
        self.additional_images_data = [] # لتخزين بيانات الصور الإضافية (id, pixmap)

        if self.all_item_images_data:
            # الصورة الرئيسية هي أول صورة (مرتبة بـ is_primary DESC)
            primary_image_data = self.all_item_images_data[0]
            try:
                pixmap = QPixmap()
                pixmap.loadFromData(base64.b64decode(primary_image_data['image_data_base64']))
                self.current_image_pixmap = pixmap
                self.primary_image_id = primary_image_data['id']
                self.display_image(pixmap)
                self.edit_button.setEnabled(True)
                self.delete_button.setEnabled(True)
            except Exception as e:
                print(f"Error loading primary image: {e}")

            # بقية الصور هي صور إضافية
            for img_data in self.all_item_images_data[1:]:
                pixmap = QPixmap()
                pixmap.loadFromData(base64.b64decode(img_data['image_data_base64']))
                self.additional_images_data.append({'id': img_data['id'], 'pixmap': pixmap})
        
        self.update_thumbnails()

    def display_image(self, pixmap):
        if pixmap and not pixmap.isNull():
            scaled_pixmap = pixmap.scaled(
                self.image_label.size(), # استخدام حجم image_label الحالي
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.image_label.setPixmap(scaled_pixmap)
        else:
            self.clear_image_display()

    def clear_image_display(self):
        self.image_label.clear()
        self.image_label.setText("لا توجد صورة")
        self.edit_button.setEnabled(False)
        self.delete_button.setEnabled(False)
        self.current_image_pixmap = None

    def clear_item_info_and_image(self):
        self.item_code_label.setText("-")
        self.item_name_label.setText("-")
        self.item_category_label.setText("-")
        self.clear_image_display()
        self.current_item_id = None
        self.additional_images_pixmaps = []
        self.update_thumbnails() # تأكد من مسح الصور المصغرة أيضاً

    def upload_image(self):
        """ # تعديل: لحفظ الصورة الجديدة في قاعدة البيانات. """
        if not self.current_item_id:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار صنف أولاً")
            return
        
        file_path, _ = QFileDialog.getOpenFileName(self, "اختيار صورة", "", "Image Files (*.png *.jpg *.jpeg)")
        if not file_path: return

        with open(file_path, "rb") as image_file:
            image_data_base64 = base64.b64encode(image_file.read()).decode('utf-8')
        
        # إذا لم يكن هناك صورة رئيسية، يتم تعيين هذه كصورة رئيسية
        is_primary = not bool(self.all_item_images_data)

        img_id, message = self.item_manager.save_item_image(self.current_item_id, image_data_base64, is_primary)
        if img_id:
            QMessageBox.information(self, "نجاح", message)
            self.item_selected() # إعادة تحميل كل الصور
            self.update_item_has_image_in_table(self.current_item_id, True)
        else:
            QMessageBox.critical(self, "فشل", message)

    def capture_image(self):
        if not self.current_item_id:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار صنف أولاً")
            return
        # محاكاة التقاط الصورة: السماح للمستخدم باختيار ملف كصورة "ملتقطة"
        file_path, _ = QFileDialog.getOpenFileName(self, "التقاط صورة (محاكاة)", "", "Image Files (*.png *.jpg *.jpeg *.bmp *.gif)")
        if not file_path:
            QMessageBox.information(self, "التقاط صورة", "لم يتم التقاط صورة.")
            return
        try:
            pixmap = QPixmap(file_path)
            if pixmap.isNull():
                QMessageBox.critical(self, "خطأ", "تعذر تحميل الملف كصورة.")
                return
            self.current_image_pixmap = pixmap
            self.display_image(pixmap)
            self.edit_button.setEnabled(True)
            self.delete_button.setEnabled(True)
            self.save_image_to_database()
            QMessageBox.information(self, "التقاط صورة", "تم تحميل الصورة بنجاح (كمحاكاة لالتقاط الكاميرا).")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء محاكاة التقاط الصورة: {str(e)}")


    def edit_image(self):
        if not self.current_image_pixmap or self.current_image_pixmap.isNull():
            QMessageBox.warning(self, "تنبيه", "لا توجد صورة للتحرير")
            return
        dialog = ImageEditorDialog(self.current_image_pixmap, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            edited_pixmap = dialog.get_edited_image()
            if edited_pixmap and not edited_pixmap.isNull():
                self.current_image_pixmap = edited_pixmap
                self.display_image(edited_pixmap)
                self.save_image_to_database()

    def delete_image(self):
        """ # تعديل: لحذف الصورة الرئيسية من قاعدة البيانات. """
        if not self.primary_image_id or not self.current_item_id:
            QMessageBox.warning(self, "تنبيه", "لا توجد صورة رئيسية للحذف.")
            return

        success, message = self.item_manager.delete_item_image(self.primary_image_id)
        if success:
            QMessageBox.information(self, "نجاح", message)
            self.item_selected() # إعادة تحميل كل شيء
            if not self.all_item_images_data or len(self.all_item_images_data) == 1:
                self.update_item_has_image_in_table(self.current_item_id, False)
        else:
            QMessageBox.critical(self, "فشل", message)

    def save_image_to_database(self):
        if not self.current_image_pixmap or self.current_image_pixmap.isNull() or not self.current_item_id:
            return
        try:
            buffer = QBuffer()
            buffer.open(QBuffer.OpenModeFlag.ReadWrite)
            # حفظ الصورة بجودة عالية (اختياري)
            self.current_image_pixmap.save(buffer, "PNG", 100) # 100% جودة للـ PNG
            image_data_bytes = buffer.data()
            image_data_base64 = base64.b64encode(image_data_bytes).decode('utf-8')
            self.item_manager.save_item_image(self.current_item_id, image_data_base64)
            self.update_item_has_image_in_table(self.current_item_id, True)
            QMessageBox.information(self, "حفظ", "تم حفظ الصورة الرئيسية بنجاح في قاعدة البيانات.")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء حفظ الصورة في قاعدة البيانات: {str(e)}")

    def update_item_has_image_in_table(self, item_id, has_image):
        for row in range(self.items_table.rowCount()):
            row_item_id = self.items_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            if row_item_id == item_id:
                self.items_table.item(row, 2).setText("نعم" if has_image else "لا")
                break

    def load_additional_images(self, item_id):
        # في بيئة Mock، لا يتم حفظ الصور الإضافية فعليًا.
        # هنا يمكنك استرجاعها من قاعدة بيانات حقيقية إذا كانت مدعومة.
        self.additional_images_pixmaps = []
        # مثال: إذا كان الصنف لديه صور إضافية وهمية
        # if item_id == 2:
        #     self.additional_images_pixmaps.append(QPixmap("path/to/extra_image1.png"))
        #     self.additional_images_pixmaps.append(QPixmap("path/to/extra_image2.png"))

        self.selected_thumbnail_index = -1
        self.update_thumbnails()

    def thumbnail_clicked(self, index):
        if 0 <= index < len(self.additional_images_pixmaps):
            # إزالة التحديد من جميع الصور المصغرة أولاً
            for lbl in self.thumbnail_labels:
                lbl.setStyleSheet("") # إزالة أي تنسيق خاص بالتحديد
                lbl.setFrameShape(QFrame.Shape.StyledPanel) # إعادة الإطار الافتراضي
                lbl.setLineWidth(1)

            # تحديد الصورة المصغرة المختارة
            self.selected_thumbnail_index = index
            selected_label = self.thumbnail_labels[index]
            selected_label.setFrameShape(QFrame.Shape.Box)
            selected_label.setLineWidth(2)
            selected_label.setStyleSheet("border: 2px solid blue;") # تمييز بصري

            # يمكنك اختيار عرض الصورة المصغرة في العارض الرئيسي إذا أردت
            # self.current_image_pixmap = self.additional_images_pixmaps[index]
            # self.display_image(self.current_image_pixmap)

    def add_additional_image(self):
        if not self.current_item_id:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار صنف أولاً")
            return
        # السماح بعدد أكبر من الصور المصغرة لتجربة إضافة المزيد
        # يمكن تعديل len(self.thumbnail_labels) أو إضافة ديناميكية لـ labels
        if len(self.additional_images_pixmaps) >= 10: # حد مؤقت
            QMessageBox.warning(self, "تنبيه", f"تم الوصول إلى الحد الأقصى لعدد الصور الإضافية (10)")
            return

        file_path, _ = QFileDialog.getOpenFileName(self, "اختيار صورة إضافية", "", "Image Files (*.png *.jpg *.jpeg *.bmp *.gif)")
        if not file_path:
            return
        try:
            pixmap = QPixmap(file_path)
            if pixmap.isNull():
                QMessageBox.critical(self, "خطأ", "تعذر تحميل الملف كصورة.")
                return
            self.additional_images_pixmaps.append(pixmap)
            self.update_thumbnails()
            QMessageBox.information(self, "نجاح", "تمت إضافة الصورة بنجاح إلى القائمة المحلية. (تحتاج لحفظ هذه الصور في قاعدة البيانات بشكل منفصل إذا كانت قاعدة البيانات تدعم صورًا متعددة).")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء إضافة الصورة الإضافية: {str(e)}")

    def remove_additional_image(self):
        if not self.current_item_id:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار صنف أولاً.")
            return
        if self.selected_thumbnail_index < 0 or self.selected_thumbnail_index >= len(self.additional_images_pixmaps):
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد صورة إضافية من القائمة لحذفها.")
            return
        reply = QMessageBox.question(self, "تأكيد الحذف", "هل أنت متأكد من حذف هذه الصورة الإضافية؟",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                del self.additional_images_pixmaps[self.selected_thumbnail_index]
                self.selected_thumbnail_index = -1 # إعادة تعيين التحديد
                self.update_thumbnails()
                QMessageBox.information(self, "نجاح", "تم حذف الصورة الإضافية من القائمة المحلية. (تحتاج للحذف من قاعدة البيانات).")
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء حذف الصورة الإضافية: {str(e)}")

    def set_primary_image(self):
        if not self.current_item_id:
            QMessageBox.warning(self, "تنبيه", "يرجى اختيار صنف أولاً.")
            return
        if self.selected_thumbnail_index < 0 or self.selected_thumbnail_index >= len(self.additional_images_pixmaps):
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد صورة إضافية من القائمة لتعيينها كرئيسية.")
            return
        reply = QMessageBox.question(self, "تأكيد التعيين", "هل أنت متأكد من تعيين هذه الصورة كصورة رئيسية للصنف؟ (الصورة الرئيسية الحالية ستصبح صورة إضافية إذا كانت موجودة ومساحة متوفرة)",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                new_primary_pixmap = self.additional_images_pixmaps.pop(self.selected_thumbnail_index)
                old_primary_pixmap = self.current_image_pixmap
                self.current_image_pixmap = new_primary_pixmap
                self.display_image(self.current_image_pixmap)
                self.save_image_to_database() # حفظ الصورة الجديدة كرئيسية

                if old_primary_pixmap and not old_primary_pixmap.isNull():
                    # أضف الصورة الرئيسية القديمة إلى قائمة الصور الإضافية إذا كان هناك مساحة
                    if len(self.additional_images_pixmaps) < 10: # حد مؤقت
                         self.additional_images_pixmaps.append(old_primary_pixmap)
                self.selected_thumbnail_index = -1 # إعادة تعيين التحديد
                self.update_thumbnails()
                self.edit_button.setEnabled(True)
                self.delete_button.setEnabled(True)
                QMessageBox.information(self, "نجاح", "تم تعيين الصورة الجديدة كرئيسية. (تأكد من تحديث قاعدة البيانات لتعكس التغييرات في الصور الإضافية أيضًا).")
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء تعيين الصورة الرئيسية: {str(e)}")

    def update_thumbnails(self):
        # مسح جميع الصور المصغرة الموجودة أولاً
        for label in self.thumbnail_labels:
            self.thumbnails_hbox_layout.removeWidget(label)
            label.deleteLater()
        self.thumbnail_labels.clear()

        # إضافة صور مصغرة بناءً على additional_images_pixmaps
        for i, pixmap in enumerate(self.additional_images_pixmaps):
            thumbnail_label = QLabel()
            thumbnail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            thumbnail_label.setFixedSize(100, 100)
            thumbnail_label.setFrameShape(QFrame.Shape.StyledPanel)
            thumbnail_label.mousePressEvent = lambda event, idx=i: self.thumbnail_clicked(idx)
            
            scaled_pixmap = pixmap.scaled(thumbnail_label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            thumbnail_label.setPixmap(scaled_pixmap)
            self.thumbnails_hbox_layout.addWidget(thumbnail_label)
            self.thumbnail_labels.append(thumbnail_label)
        
        # إضافة تسميات فارغة إذا كان عدد الصور أقل من العدد الثابت المطلوب
        for i in range(len(self.additional_images_pixmaps), 5): # افتراض 5 صور مصغرة كحد أدنى للعرض
            thumbnail_label = QLabel(f"صورة {i+1}")
            thumbnail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            thumbnail_label.setFixedSize(100, 100)
            thumbnail_label.setFrameShape(QFrame.Shape.StyledPanel)
            thumbnail_label.mousePressEvent = lambda event, idx=i: self.thumbnail_clicked(idx)
            self.thumbnails_hbox_layout.addWidget(thumbnail_label)
            self.thumbnail_labels.append(thumbnail_label)

        # التأكد من عدم وجود تحديد قديم
        for label in self.thumbnail_labels:
            label.setStyleSheet("")
            label.setFrameShape(QFrame.Shape.StyledPanel)
            label.setLineWidth(1)
        
        # إعادة تحديد الصورة المصغرة المختارة إذا كانت لا تزال موجودة
        if 0 <= self.selected_thumbnail_index < len(self.additional_images_pixmaps):
            selected_label = self.thumbnail_labels[self.selected_thumbnail_index]
            selected_label.setFrameShape(QFrame.Shape.Box)
            selected_label.setLineWidth(2)
            selected_label.setStyleSheet("border: 2px solid blue;")

    def import_images_from_folder(self):
        folder_path = QFileDialog.getExistingDirectory(self, "اختيار مجلد الاستيراد")
        if not folder_path: return
        items_dict = {item['item_code']: item['id'] for item in self.item_manager.get_all_items_summary()}
        imported_count = 0
        errors = []
        for file_name in os.listdir(folder_path):
            item_code, ext = os.path.splitext(file_name)
            # إزالة أي مسافات أو أحرف خاصة قد تكون في كود الصنف
            item_code = item_code.strip() 

            if ext.lower() in ('.png', '.jpg', '.jpeg', '.bmp', '.gif') and item_code in items_dict:
                item_id = items_dict[item_code]
                file_full_path = os.path.join(folder_path, file_name)
                try:
                    pixmap = QPixmap(file_full_path)
                    if pixmap.isNull(): errors.append(f"تعذر تحميل: {file_name}"); continue
                    buffer = QBuffer(); buffer.open(QBuffer.OpenModeFlag.ReadWrite)
                    pixmap.save(buffer, "PNG", 100) # حفظ بجودة عالية
                    self.item_manager.save_item_image(item_id, base64.b64encode(buffer.data()).decode('utf-8'))
                    self.update_item_has_image_in_table(item_id, True)
                    imported_count += 1
                except Exception as e: errors.append(f"خطأ في {file_name}: {e}")
        
        if self.current_item_id: # تحديث عرض الصنف الحالي إذا تم استيراد صورته
            current_item_info = self.item_manager.get_item_by_id(self.current_item_id)
            if current_item_info and current_item_info.get('image_data'):
                 self.item_selected() # إعادة تحميل معلومات الصنف الحالي (بما في ذلك الصورة)


        msg = f"تم استيراد {imported_count} صورة بنجاح."
        if errors: msg += "\nالأخطاء:\n" + "\n".join(errors)
        QMessageBox.information(self, "نتيجة الاستيراد", msg)
        if imported_count > 0: self.load_items()

    def import_images_from_zip(self):
        zip_file_path, _ = QFileDialog.getOpenFileName(self, "اختيار ملف مضغوط للاستيراد", "", "Zip Files (*.zip)")
        if not zip_file_path: return

        items_dict = {item['item_code']: item['id'] for item in self.item_manager.get_all_items_summary()}
        imported_count = 0
        errors = []

        try:
            with zipfile.ZipFile(zip_file_path, 'r') as zf:
                for entry_name in zf.namelist():
                    item_code, ext = os.path.splitext(os.path.basename(entry_name))
                    item_code = item_code.strip() # إزالة المسافات البيضاء

                    if ext.lower() in ('.png', '.jpg', '.jpeg', '.bmp', '.gif') and item_code in items_dict:
                        item_id = items_dict[item_code]
                        try:
                            with zf.open(entry_name) as file_in_zip:
                                image_bytes = file_in_zip.read()
                                pixmap = QPixmap()
                                if pixmap.loadFromData(image_bytes):
                                    buffer = QBuffer(); buffer.open(QBuffer.OpenModeFlag.ReadWrite)
                                    pixmap.save(buffer, "PNG", 100)
                                    self.item_manager.save_item_image(item_id, base64.b64encode(buffer.data()).decode('utf-8'))
                                    self.update_item_has_image_in_table(item_id, True)
                                    imported_count += 1
                                else:
                                    errors.append(f"تعذر تحميل الصورة من: {entry_name} داخل الملف المضغوط.")
                        except Exception as e:
                            errors.append(f"خطأ في معالجة {entry_name}: {e}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء فتح أو قراءة ملف ZIP: {str(e)}")
            return
        
        if self.current_item_id: # تحديث عرض الصنف الحالي إذا تم استيراد صورته
            current_item_info = self.item_manager.get_item_by_id(self.current_item_id)
            if current_item_info and current_item_info.get('image_data'):
                 self.item_selected()

        msg = f"تم استيراد {imported_count} صورة بنجاح من الملف المضغوط."
        if errors: msg += "\nالأخطاء:\n" + "\n".join(errors)
        QMessageBox.information(self, "نتيجة الاستيراد", msg)
        if imported_count > 0: self.load_items()

    def export_images_to_folder(self):
        folder_path = QFileDialog.getExistingDirectory(self, "اختيار مجلد التصدير")
        if not folder_path: return
        items_with_images = self.item_manager.get_all_items_with_images()
        if not items_with_images: QMessageBox.information(self, "تصدير", "لا توجد صور لتصديرها."); return
        exported_count = 0; errors = []
        for item in items_with_images:
            item_code = item['item_code']; image_data_base64 = item.get('image_data')
            if image_data_base64:
                try:
                    image_bytes = base64.b64decode(image_data_base64)
                    file_save_path = os.path.join(folder_path, f"{item_code}.png") # حفظ بصيغة PNG
                    with open(file_save_path, 'wb') as f: f.write(image_bytes)
                    exported_count += 1
                except Exception as e: errors.append(f"خطأ في تصدير {item_code}: {e}")
        msg = f"تم تصدير {exported_count} صورة."
        if errors: msg += "\nالأخطاء:\n" + "\n".join(errors)
        QMessageBox.information(self, "نتيجة التصدير", msg)

    def export_images_to_zip(self):
        zip_file_path, _ = QFileDialog.getSaveFileName(self, "حفظ ملف ZIP التصدير", "exported_images.zip", "Zip Files (*.zip)")
        if not zip_file_path: return

        items_with_images = self.item_manager.get_all_items_with_images()
        if not items_with_images:
            QMessageBox.information(self, "تصدير", "لا توجد صور لتصديرها."); return
        
        exported_count = 0
        errors = []

        try:
            with zipfile.ZipFile(zip_file_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                for item in items_with_images:
                    item_code = item['item_code']
                    image_data_base64 = item.get('image_data')
                    if image_data_base64:
                        try:
                            image_bytes = base64.b64decode(image_data_base64)
                            # كتابة الصورة داخل ملف ZIP
                            zf.writestr(f"{item_code}.png", image_bytes)
                            exported_count += 1
                        except Exception as e:
                            errors.append(f"خطأ في تصدير {item_code} إلى ZIP: {e}")
            msg = f"تم تصدير {exported_count} صورة إلى {zip_file_path}."
            if errors: msg += "\nالأخطاء:\n" + "\n".join(errors)
            QMessageBox.information(self, "نتيجة التصدير", msg)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء إنشاء ملف ZIP: {str(e)}")

    def create_backup(self):
        backup_file_path, _ = QFileDialog.getSaveFileName(self, "إنشاء نسخة احتياطية للصور", "item_images_backup.zip", "Zip Files (*.zip)")
        if not backup_file_path: return

        items_with_images = self.item_manager.get_all_items_with_images()
        if not items_with_images:
            QMessageBox.information(self, "النسخ الاحتياطي", "لا توجد صور لإنشاء نسخة احتياطية منها."); return
        
        backup_count = 0
        errors = []

        try:
            with zipfile.ZipFile(backup_file_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                for item in items_with_images:
                    item_code = item['item_code']
                    image_data_base64 = item.get('image_data')
                    if image_data_base64:
                        try:
                            image_bytes = base64.b64decode(image_data_base64)
                            zf.writestr(f"{item_code}.png", image_bytes)
                            backup_count += 1
                        except Exception as e:
                            errors.append(f"خطأ في نسخ صورة {item_code} احتياطياً: {e}")
            msg = f"تم إنشاء نسخة احتياطية لـ {backup_count} صورة في {backup_file_path}."
            if errors: msg += "\nالأخطاء:\n" + "\n".join(errors)
            QMessageBox.information(self, "النسخ الاحتياطي", msg)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء إنشاء ملف النسخ الاحتياطي: {str(e)}")

    def restore_from_backup(self):
        backup_file_path, _ = QFileDialog.getOpenFileName(self, "استعادة من نسخة احتياطية", "", "Zip Files (*.zip)")
        if not backup_file_path: return

        reply = QMessageBox.question(self, "تأكيد الاستعادة",
                                     "هل أنت متأكد من استعادة الصور من النسخة الاحتياطية؟ هذا سيقوم بتحديث الصور الموجودة في النظام. يرجى التأكد من أن النسخة الاحتياطية صالحة.",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No: return

        items_dict = {item['item_code']: item['id'] for item in self.item_manager.get_all_items_summary()}
        restored_count = 0
        errors = []

        try:
            with zipfile.ZipFile(backup_file_path, 'r') as zf:
                for entry_name in zf.namelist():
                    item_code, ext = os.path.splitext(os.path.basename(entry_name))
                    item_code = item_code.strip()

                    if ext.lower() in ('.png', '.jpg', '.jpeg', '.bmp', '.gif') and item_code in items_dict:
                        item_id = items_dict[item_code]
                        try:
                            with zf.open(entry_name) as file_in_zip:
                                image_bytes = file_in_zip.read()
                                pixmap = QPixmap()
                                if pixmap.loadFromData(image_bytes):
                                    buffer = QBuffer(); buffer.open(QBuffer.OpenModeFlag.ReadWrite)
                                    pixmap.save(buffer, "PNG", 100)
                                    self.item_manager.save_item_image(item_id, base64.b64encode(buffer.data()).decode('utf-8'))
                                    self.update_item_has_image_in_table(item_id, True)
                                    restored_count += 1
                                else:
                                    errors.append(f"تعذر تحميل الصورة من: {entry_name} داخل ملف النسخ الاحتياطي.")
                        except Exception as e:
                            errors.append(f"خطأ في معالجة {entry_name}: {e}")
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء فتح أو قراءة ملف النسخ الاحتياطي: {str(e)}")
            return
        
        if self.current_item_id: # تحديث عرض الصنف الحالي إذا تم استعادة صورته
            current_item_info = self.item_manager.get_item_by_id(self.current_item_id)
            if current_item_info and current_item_info.get('image_data'):
                 self.item_selected()

        msg = f"تم استعادة {restored_count} صورة بنجاح من النسخة الاحتياطية."
        if errors: msg += "\nالأخطاء:\n" + "\n".join(errors)
        QMessageBox.information(self, "نتيجة الاستعادة", msg)
        if restored_count > 0: self.load_items()

    def resizeEvent(self, event): # تحديث الصورة عند تغيير حجم النافذة
        super().resizeEvent(event)
        if self.current_image_pixmap and not self.current_image_pixmap.isNull():
            self.display_image(self.current_image_pixmap)
        # لا حاجة لتحديث الصور المصغرة هنا تلقائياً، يمكن أن يكون عند تغيير البيانات فقط
        # if hasattr(self, 'thumbnail_labels') and self.thumbnail_labels:
        #     self.update_thumbnails()


class ImageEditorDialog(QDialog):
    def __init__(self, image_pixmap, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تحرير الصورة")
        self.setMinimumSize(800, 600)

        self.original_pixmap = image_pixmap.copy()
        self.current_pixmap = image_pixmap.copy() # الصورة التي يتم التعديل عليها

        self.init_ui()
        
    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8,8,8,8)
        main_layout.setSpacing(8)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        tools_scroll_area = QScrollArea()
        tools_scroll_area.setWidgetResizable(True)
        tools_scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        tools_scroll_area.setFixedWidth(250) # عرض ثابت لأدوات التحرير

        tools_widget_container = QWidget()
        tools_layout = QVBoxLayout(tools_widget_container)
        tools_layout.setSpacing(8)
        tools_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.setup_rotation_group(tools_layout)
        self.setup_adjustment_group(tools_layout)
        self.setup_filters_group(tools_layout)
        self.setup_actions_group(tools_layout)
        tools_scroll_area.setWidget(tools_widget_container)

        image_display_widget = QWidget()
        image_layout = QVBoxLayout(image_display_widget)
        image_layout.setContentsMargins(0,0,0,0)
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.image_label.setFrameShape(QFrame.Shape.Panel) # إطار بسيط
        self.display_current_image()
        image_layout.addWidget(self.image_label, 1)

        splitter.addWidget(tools_scroll_area)
        splitter.addWidget(image_display_widget)
        splitter.setSizes([250, self.width() - 250 - 20])
        splitter.setStretchFactor(1,1)
        main_layout.addWidget(splitter, 1)

        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        self.cancel_button = QPushButton("إلغاء")
        self.cancel_button.clicked.connect(self.reject)
        buttons_layout.addWidget(self.cancel_button)
        self.save_button = QPushButton("تطبيق وحفظ")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self.accept)
        buttons_layout.addWidget(self.save_button)
        main_layout.addLayout(buttons_layout)

        self.adjustment_timer = QTimer(self) # تعريف المؤقت
        self.adjustment_timer.setSingleShot(True)
        self.adjustment_timer.timeout.connect(self.apply_pil_image_enhancements)
        self.adjustment_timer.setInterval(300)


    def setup_rotation_group(self, parent_layout):
        rotation_group = QGroupBox("التدوير والقلب")
        rotation_layout = QVBoxLayout(rotation_group)
        btn_rotate_left = QPushButton("تدوير لليسار 90°"); btn_rotate_left.clicked.connect(lambda: self.rotate_image(-90)); rotation_layout.addWidget(btn_rotate_left)
        btn_rotate_right = QPushButton("تدوير لليمين 90°"); btn_rotate_right.clicked.connect(lambda: self.rotate_image(90)); rotation_layout.addWidget(btn_rotate_right)
        btn_flip_h = QPushButton("قلب أفقي"); btn_flip_h.clicked.connect(lambda: self.flip_image(True, False)); rotation_layout.addWidget(btn_flip_h)
        btn_flip_v = QPushButton("قلب عمودي"); btn_flip_v.clicked.connect(lambda: self.flip_image(False, True)); rotation_layout.addWidget(btn_flip_v)
        parent_layout.addWidget(rotation_group)

    def setup_adjustment_group(self, parent_layout):
        adjustment_group = QGroupBox("التعديلات الأساسية")
        adj_layout = QFormLayout(adjustment_group)
        self.brightness_slider = QSpinBox(); self.brightness_slider.setRange(-100, 100); self.brightness_slider.setValue(0); self.brightness_slider.setSuffix("%"); self.brightness_slider.valueChanged.connect(self.schedule_apply_pil_adjustments); adj_layout.addRow("السطوع:", self.brightness_slider)
        self.contrast_slider = QSpinBox(); self.contrast_slider.setRange(-100, 100); self.contrast_slider.setValue(0); self.contrast_slider.setSuffix("%"); self.contrast_slider.valueChanged.connect(self.schedule_apply_pil_adjustments); adj_layout.addRow("التباين:", self.contrast_slider)
        self.saturation_slider = QSpinBox(); self.saturation_slider.setRange(-100, 100); self.saturation_slider.setValue(0); self.saturation_slider.setSuffix("%"); self.saturation_slider.valueChanged.connect(self.schedule_apply_pil_adjustments); adj_layout.addRow("تشبع اللون:", self.saturation_slider)
        parent_layout.addWidget(adjustment_group)


    def setup_filters_group(self, parent_layout):
        filters_group = QGroupBox("المرشحات (فلاتر)")
        filters_layout = QVBoxLayout(filters_group)
        btn_blur = QPushButton("تمويه (Blur)"); btn_blur.clicked.connect(lambda: self.apply_pil_filter(ImageFilter.BLUR)); filters_layout.addWidget(btn_blur)
        btn_sharpen = QPushButton("زيادة الحدة (Sharpen)"); btn_sharpen.clicked.connect(lambda: self.apply_pil_filter(ImageFilter.SHARPEN)); filters_layout.addWidget(btn_sharpen)
        btn_grayscale = QPushButton("تدرج رمادي"); btn_grayscale.clicked.connect(lambda: self.apply_pil_filter("grayscale")); filters_layout.addWidget(btn_grayscale)
        btn_sepia = QPushButton("سيبيا"); btn_sepia.clicked.connect(lambda: self.apply_pil_filter("sepia")); filters_layout.addWidget(btn_sepia)
        parent_layout.addWidget(filters_group)

    def setup_actions_group(self, parent_layout):
        actions_group = QGroupBox("إجراءات أخرى")
        actions_layout = QVBoxLayout(actions_group)
        btn_crop = QPushButton("اقتصاص (Crop)"); btn_crop.clicked.connect(self.crop_image); actions_layout.addWidget(btn_crop)
        btn_resize = QPushButton("تغيير الحجم (Resize)"); btn_resize.clicked.connect(self.resize_image); actions_layout.addWidget(btn_resize)
        btn_reset = QPushButton("إعادة تعيين الكل"); btn_reset.clicked.connect(self.reset_image_to_original); actions_layout.addWidget(btn_reset)
        parent_layout.addWidget(actions_group)

    def display_current_image(self):
        if self.current_pixmap and not self.current_pixmap.isNull():
            scaled_pixmap = self.current_pixmap.scaled(self.image_label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.image_label.setPixmap(scaled_pixmap)
        else:
            self.image_label.setText("لا توجد صورة للعرض")

    def qpixmap_to_pil_image(self, pixmap):
        buffer = QBuffer(); buffer.open(QBuffer.OpenModeFlag.ReadWrite); pixmap.save(buffer, "PNG")
        buffer.seek(0); return Image.open(io.BytesIO(buffer.data())).convert("RGBA")

    def pil_image_to_qpixmap(self, pil_image):
        buffer = io.BytesIO(); pil_image.save(buffer, format="PNG"); buffer.seek(0)
        pixmap = QPixmap(); pixmap.loadFromData(buffer.getvalue()); return pixmap

    def rotate_image(self, angle):
        transform = QTransform().rotate(angle)
        self.current_pixmap = self.current_pixmap.transformed(transform, Qt.TransformationMode.SmoothTransformation)
        self.display_current_image()

    def flip_image(self, horizontal, vertical):
        self.current_pixmap = self.current_pixmap.transformed(QTransform().scale(-1 if horizontal else 1, -1 if vertical else 1), Qt.TransformationMode.SmoothTransformation)
        self.display_current_image()

    def schedule_apply_pil_adjustments(self):
        # عندما يتغير أي من أشرطة التمرير، نبدأ المؤقت
        self.adjustment_timer.start()

    def apply_pil_image_enhancements(self):
        # هذه الدالة تُستدعى فقط عندما ينتهي المؤقت (أي بعد توقف المستخدم عن التعديل)
        if not self.original_pixmap or self.original_pixmap.isNull(): return
        try:
            pil_img = self.qpixmap_to_pil_image(self.original_pixmap) # دائما نبدأ من الصورة الأصلية
            
            # تطبيق السطوع
            brightness_val = self.brightness_slider.value() / 100.0
            enhancer = ImageEnhance.Brightness(pil_img)
            # 1.0 تعني السطوع الأصلي، 0.0 يعني أسود، 2.0 يعني ضعف السطوع
            pil_img = enhancer.enhance(1.0 + brightness_val) 

            # تطبيق التباين
            contrast_val = self.contrast_slider.value() / 100.0
            enhancer = ImageEnhance.Contrast(pil_img)
            pil_img = enhancer.enhance(1.0 + contrast_val)

            # تطبيق تشبع اللون
            saturation_val = self.saturation_slider.value() / 100.0
            enhancer = ImageEnhance.Color(pil_img)
            pil_img = enhancer.enhance(1.0 + saturation_val)
            
            self.current_pixmap = self.pil_image_to_qpixmap(pil_img)
            self.display_current_image()
        except Exception as e: QMessageBox.critical(self, "خطأ تعديل", f"خطأ: {str(e)}")

    def apply_pil_filter(self, filter_type):
        if not self.current_pixmap or self.current_pixmap.isNull(): return
        try:
            pil_img = self.qpixmap_to_pil_image(self.current_pixmap)
            if isinstance(filter_type, ImageFilter.Filter):
                pil_img = pil_img.filter(filter_type)
            elif filter_type == "grayscale":
                pil_img = pil_img.convert("L").convert("RGBA") # تحويل لرمادي ثم إعادة إلى RGBA للحفاظ على الشفافية
            elif filter_type == "sepia":
                if pil_img.mode != 'RGB': pil_img = pil_img.convert('RGB')
                width, height = pil_img.size; pixels = pil_img.load()
                for py in range(height):
                    for px in range(width):
                        r, g, b = pil_img.getpixel((px, py))
                        tr = int(0.393*r + 0.769*g + 0.189*b)
                        tg = int(0.349*r + 0.686*g + 0.168*b)
                        tb = int(0.272*r + 0.534*g + 0.131*b)
                        pixels[px, py] = (min(255,tr), min(255,tg), min(255,tb))
                if pil_img.mode != 'RGBA': pil_img = pil_img.convert('RGBA') # إعادة إلى RGBA للحفاظ على الشفافية
            self.current_pixmap = self.pil_image_to_qpixmap(pil_img)
            self.display_current_image()
        except Exception as e: QMessageBox.critical(self, "خطأ مرشح", f"خطأ: {str(e)}")

    def crop_image(self):
        if not self.current_pixmap or self.current_pixmap.isNull():
            QMessageBox.warning(self, "تنبيه", "لا توجد صورة لاقتصاصها.")
            return

        dialog = CropImageDialog(self.current_pixmap, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            cropped_pixmap = dialog.get_cropped_image()
            if cropped_pixmap and not cropped_pixmap.isNull():
                self.current_pixmap = cropped_pixmap
                self.display_current_image()

    def resize_image(self):
        if not self.current_pixmap or self.current_pixmap.isNull():
            QMessageBox.warning(self, "تنبيه", "لا توجد صورة لتغيير حجمها.")
            return

        dialog = ResizeImageDialog(self.current_pixmap, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            resized_pixmap = dialog.get_resized_image()
            if resized_pixmap and not resized_pixmap.isNull():
                self.current_pixmap = resized_pixmap
                self.display_current_image()

    def reset_image_to_original(self):
        self.current_pixmap = self.original_pixmap.copy()
        if hasattr(self, 'adjustment_timer') and self.adjustment_timer.isActive(): self.adjustment_timer.stop()
        if hasattr(self, 'brightness_slider'): self.brightness_slider.blockSignals(True); self.brightness_slider.setValue(0); self.brightness_slider.blockSignals(False)
        if hasattr(self, 'contrast_slider'): self.contrast_slider.blockSignals(True); self.contrast_slider.setValue(0); self.contrast_slider.blockSignals(False)
        if hasattr(self, 'saturation_slider'): self.saturation_slider.blockSignals(True); self.saturation_slider.setValue(0); self.saturation_slider.blockSignals(False)
        self.display_current_image()

    def get_edited_image(self): return self.current_pixmap
    def resizeEvent(self, event): super().resizeEvent(event); self.display_current_image()


class CropImageDialog(QDialog):
    def __init__(self, image_pixmap, parent=None):
        super().__init__(parent)
        self.setWindowTitle("اقتصاص الصورة")
        self.setMinimumSize(600, 500)

        self.original_pixmap = image_pixmap
        self.cropped_pixmap = None

        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)

        self.graphics_view = QGraphicsView()
        self.graphics_scene = QGraphicsScene()
        self.graphics_view.setScene(self.graphics_scene)
        main_layout.addWidget(self.graphics_view)

        self.image_item = QGraphicsPixmapItem(self.original_pixmap)
        self.graphics_scene.addItem(self.image_item)
        
        self.crop_rect_item = QGraphicsRectItem(0, 0, self.original_pixmap.width(), self.original_pixmap.height())
        self.crop_rect_item.setPen(QPen(Qt.GlobalColor.red, 2, Qt.PenStyle.DashLine))
        self.crop_rect_item.setBrush(QBrush(QColor(0, 0, 0, 80))) # شبه شفاف
        self.crop_rect_item.setFlags(QGraphicsRectItem.GraphicsItemFlag.ItemIsMovable | QGraphicsRectItem.GraphicsItemFlag.ItemIsSelectable | QGraphicsRectItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.graphics_scene.addItem(self.crop_rect_item)

        # ربط حدث تغيير حجم الصورة بمناسبة تغيير حجم النافذة
        self.graphics_view.fitInView(self.image_item, Qt.AspectRatioMode.KeepAspectRatio)

        # إضافة أزرار الموافقة والإلغاء
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.accept_crop)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.graphics_view.fitInView(self.image_item, Qt.AspectRatioMode.KeepAspectRatio)

    def accept_crop(self):
        rect = self.crop_rect_item.rect()
        # تحويل إحداثيات الاقتصاص من المشهد إلى إحداثيات الصورة الأصلية
        # نحتاج إلى أخذ في الاعتبار التحجيم في QGraphicsView
        view_rect = self.graphics_view.mapToScene(self.graphics_view.viewport().rect()).boundingRect()
        
        # حساب عامل التحجيم للصورة داخل الـ graphics_view
        image_w = self.original_pixmap.width()
        image_h = self.original_pixmap.height()
        view_w = view_rect.width()
        view_h = view_rect.height()

        h_scale = view_w / image_w
        v_scale = view_h / image_h
        
        # استخدام الأصغر للحفاظ على نسبة العرض إلى الارتفاع
        scale_factor = min(h_scale, v_scale)

        # حساب الإزاحة
        offset_x = (view_w - image_w * scale_factor) / 2
        offset_y = (view_h - image_h * scale_factor) / 2
        
        # تحويل إحداثيات المستطيل على المشهد إلى إحداثيات الصورة الأصلية
        # rect_in_image = QRectF(
        #     (rect.x() - offset_x) / scale_factor,
        #     (rect.y() - offset_y) / scale_factor,
        #     rect.width() / scale_factor,
        #     rect.height() / scale_factor
        # )
        
        # الطريقة الأفضل: تحويل المستطيل مباشرة باستخدام تحويل العنصر
        # احصل على التحويل من عنصر الصورة
        item_transform = self.image_item.transform()
        # معكوس التحويل لتحويل من إحداثيات المشهد إلى إحداثيات العنصر (الصورة الأصلية)
        inverse_transform, invertible = item_transform.inverted()
        if not invertible:
            QMessageBox.critical(self, "خطأ", "تعذر عكس التحويل لاجراء الاقتصاص بشكل صحيح.")
            self.reject()
            return
        
        # تحويل مستطيل الاقتصاص من إحداثيات المشهد إلى إحداثيات عنصر الصورة
        rect_in_image = inverse_transform.mapRect(rect)


        # التأكد من أن المستطيل ضمن حدود الصورة
        x = max(0, int(rect_in_image.x()))
        y = max(0, int(rect_in_image.y()))
        width = min(int(rect_in_image.width()), self.original_pixmap.width() - x)
        height = min(int(rect_in_image.height()), self.original_pixmap.height() - y)

        if width <= 0 or height <= 0:
            QMessageBox.warning(self, "خطأ اقتصاص", "منطقة الاقتصاص غير صالحة.")
            self.cropped_pixmap = self.original_pixmap.copy()
            self.reject()
            return

        self.cropped_pixmap = self.original_pixmap.copy(x, y, width, height)
        self.accept()

    def get_cropped_image(self):
        return self.cropped_pixmap


class ResizeImageDialog(QDialog):
    def __init__(self, image_pixmap, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تغيير حجم الصورة")
        self.setFixedSize(350, 250)

        self.original_pixmap = image_pixmap
        self.resized_pixmap = None

        self.init_ui()

    def init_ui(self):
        layout = QFormLayout(self)
        layout.setContentsMargins(15,15,15,15)
        layout.setSpacing(10)

        self.width_input = QSpinBox()
        self.width_input.setRange(1, 4000) # نطاق واسع للحجم
        self.width_input.setValue(self.original_pixmap.width())
        self.width_input.valueChanged.connect(self.width_changed)
        layout.addRow("العرض (بكسل):", self.width_input)

        self.height_input = QSpinBox()
        self.height_input.setRange(1, 4000)
        self.height_input.setValue(self.original_pixmap.height())
        self.height_input.valueChanged.connect(self.height_changed)
        layout.addRow("الارتفاع (بكسل):", self.height_input)

        self.aspect_ratio_checkbox = QCheckBox("الحفاظ على نسبة العرض إلى الارتفاع")
        self.aspect_ratio_checkbox.setChecked(True)
        self.aspect_ratio_checkbox.stateChanged.connect(self.toggle_aspect_ratio)
        layout.addRow(self.aspect_ratio_checkbox)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.apply_resize)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.old_width = self.original_pixmap.width()
        self.old_height = self.original_pixmap.height()

    def toggle_aspect_ratio(self, state):
        # عند تعطيل الحفاظ على نسبة العرض، يمكن للمستخدم تغيير كلا الحقلين بحرية
        if state == Qt.CheckState.Unchecked:
            self.height_input.setEnabled(True)
            self.width_input.setEnabled(True)
        else:
            # عند التفعيل، يجب أن يتم تحديث أحدهما بناءً على الآخر
            # ونقوم بإعادة تعيين القيم إلى الحجم الأصلي مؤقتاً للحفاظ على النسبة الصحيحة
            self.width_input.blockSignals(True)
            self.height_input.blockSignals(True)
            self.width_input.setValue(self.original_pixmap.width())
            self.height_input.setValue(self.original_pixmap.height())
            self.width_input.blockSignals(False)
            self.height_input.blockSignals(False)


    def width_changed(self, width):
        if self.aspect_ratio_checkbox.isChecked():
            self.height_input.blockSignals(True) # منع حلقة لا نهائية
            new_height = int(width * self.original_pixmap.height() / self.original_pixmap.width())
            self.height_input.setValue(new_height)
            self.height_input.blockSignals(False)

    def height_changed(self, height):
        if self.aspect_ratio_checkbox.isChecked():
            self.width_input.blockSignals(True) # منع حلقة لا نهائية
            new_width = int(height * self.original_pixmap.width() / self.original_pixmap.height())
            self.width_input.setValue(new_width)
            self.width_input.blockSignals(False)

    def apply_resize(self):
        new_width = self.width_input.value()
        new_height = self.height_input.value()

        if new_width <= 0 or new_height <= 0:
            QMessageBox.warning(self, "خطأ تغيير الحجم", "أبعاد الصورة يجب أن تكون أكبر من صفر.")
            return

        self.resized_pixmap = self.original_pixmap.scaled(
            new_width, new_height,
            Qt.AspectRatioMode.KeepAspectRatio if self.aspect_ratio_checkbox.isChecked() else Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.accept()

    def get_resized_image(self):
        return self.resized_pixmap


if __name__ == '__main__':
    import sys
    from PyQt6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    main_widget = ItemImageManagerWidget()
    main_widget.show()
    sys.exit(app.exec())