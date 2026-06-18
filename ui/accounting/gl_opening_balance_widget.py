# /ui/accounting/gl_opening_balance_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QDateEdit,
    QDoubleSpinBox, QHeaderView, QDialog, QDialogButtonBox, QAbstractItemView,
    QGroupBox, QToolButton
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal
from PyQt6.QtGui import QIcon, QColor
from PyQt6.QtWidgets import QMenu
from PyQt6.QtGui import QAction
# استيراد الكلاسات الجديدة والقديمة المطلوبة
from core.session_manager import SessionManager
from core.accounting_manager import AccountingManager
# استيراد الواجهة المساعدة لاختيار الحسابات من واجهة الأرصدة الافتتاحية للمخزون
from ui.inventory.opening_balance_widget import SelectAccountDialog

class BulkGLOpeningBalanceDialog(QDialog):
    """
    نافذة لإدخال الأرصدة الافتتاحية لمجموعة من الحسابات دفعة واحدة.
    """
    def __init__(self, accounting_manager, user_id, parent_widget, parent=None, 
                 edit_mode=False, journal_id_to_edit=None, existing_data=None):
        super().__init__(parent)
        self.setMinimumSize(900, 700)
        self.accounting_manager = accounting_manager
        self.user_id = user_id
        self.parent_widget = parent_widget
        
        # متغيرات جديدة لوضع التعديل
        self.edit_mode = edit_mode
        self.journal_id_to_edit = journal_id_to_edit
        
        self._init_ui() # بناء الواجهة أولاً

        if self.edit_mode:
            self.setWindowTitle("تعديل قيد رصيد افتتاحي")
            self.button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ التعديلات")
            if existing_data:
                self._populate_for_editing(existing_data)
        else:
            self.setWindowTitle("إضافة أرصدة افتتاحية للحسابات ")
            self.button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ وإنشاء القيد")

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        
        header_group = QGroupBox("البيانات الأساسية")
        form_layout = QFormLayout(header_group)
        self.opening_date_edit = QDateEdit(QDate.currentDate())
        self.opening_date_edit.setCalendarPopup(True)
        self.opening_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.description_input = QLineEdit("إثبات الأرصدة الافتتاحية للحسابات")
        
        form_layout.addRow("تاريخ الأرصدة*:", self.opening_date_edit)
        form_layout.addRow("الوصف/البيان*:", self.description_input)
        main_layout.addWidget(header_group)

        grid_group = QGroupBox("الحسابات وأرصدتها")
        grid_layout = QVBoxLayout(grid_group)
        
        table_actions_layout = QHBoxLayout()
        self.add_accounts_button = QPushButton("إضافة حسابات...")
        self.add_accounts_button.setIcon(QIcon.fromTheme("list-add"))
        self.add_accounts_button.clicked.connect(self._open_select_accounts_dialog)
        self.remove_row_button = QPushButton("حذف السطر المحدد")
        self.remove_row_button.setIcon(QIcon.fromTheme("edit-delete"))
        self.remove_row_button.clicked.connect(self._remove_selected_row)
        table_actions_layout.addWidget(self.add_accounts_button)
        table_actions_layout.addWidget(self.remove_row_button)
        table_actions_layout.addStretch()
        grid_layout.addLayout(table_actions_layout)

        self.accounts_grid = QTableWidget()
        self.accounts_grid.setColumnCount(6)
        self.accounts_grid.setHorizontalHeaderLabels(["", "ID", "رقم الحساب", "اسم الحساب", "مدين", "دائن"])
        self.accounts_grid.setColumnHidden(1, True) # إخفاء عمود الـ ID
        self.accounts_grid.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        grid_layout.addWidget(self.accounts_grid)
        
        # --- منطقة الإجماليات ---
        totals_layout = QHBoxLayout()
        totals_layout.addStretch()
        totals_layout.addWidget(QLabel("إجمالي المدين:"))
        self.total_debit_label = QLabel("0.00")
        self.total_debit_label.setStyleSheet("font-weight: bold; color: green;")
        totals_layout.addWidget(self.total_debit_label)
        totals_layout.addSpacing(20)
        totals_layout.addWidget(QLabel("إجمالي الدائن:"))
        self.total_credit_label = QLabel("0.00")
        self.total_credit_label.setStyleSheet("font-weight: bold; color: red;")
        totals_layout.addWidget(self.total_credit_label)
        totals_layout.addSpacing(20)
        totals_layout.addWidget(QLabel("الفرق:"))
        self.difference_label = QLabel("0.00")
        self.difference_label.setStyleSheet("font-weight: bold;")
        totals_layout.addWidget(self.difference_label)
        grid_layout.addLayout(totals_layout)
        
        main_layout.addWidget(grid_group)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.button(QDialogButtonBox.StandardButton.Save).setText("حفظ وإنشاء القيد")
        self.button_box.accepted.connect(self.save_bulk_data)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)

    def _populate_for_editing(self, data):
        """تعبئة الحقول والجدول ببيانات القيد الحالي للتعديل."""
        header = data.get('header', {})
        lines = data.get('lines', [])

        # تعبئة الحقول الأساسية
        self.opening_date_edit.setDate(QDate.fromString(header.get('journal_date', ''), "yyyy-MM-dd"))
        self.description_input.setText(header.get('description', ''))
        
        # تعبئة الجدول بالبنود الحالية
        self.accounts_grid.setSortingEnabled(False)
        for line in lines:
            row_pos = self.accounts_grid.rowCount()
            self.accounts_grid.insertRow(row_pos)
            
            delete_button = QToolButton(); delete_button.setIcon(QIcon.fromTheme("edit-delete"))
            delete_button.clicked.connect(self._remove_this_row)
            self.accounts_grid.setCellWidget(row_pos, 0, delete_button)

            self.accounts_grid.setItem(row_pos, 1, QTableWidgetItem(str(line['account_id'])))
            self.accounts_grid.setItem(row_pos, 2, QTableWidgetItem(line['account_code']))
            self.accounts_grid.setItem(row_pos, 3, QTableWidgetItem(line['account_name']))
            
            debit_spin = QDoubleSpinBox(); debit_spin.setRange(0, 999999999.99)
            credit_spin = QDoubleSpinBox(); credit_spin.setRange(0, 999999999.99)
            
            debit_spin.setValue(float(line.get('debit_amount', 0.0)))
            credit_spin.setValue(float(line.get('credit_amount', 0.0)))
            
            debit_spin.valueChanged.connect(self._on_value_changed)
            credit_spin.valueChanged.connect(self._on_value_changed)
            
            self.accounts_grid.setCellWidget(row_pos, 4, debit_spin)
            self.accounts_grid.setCellWidget(row_pos, 5, credit_spin)

        self.accounts_grid.setSortingEnabled(True)
        self._update_totals() # تحديث الإجماليات بعد تعبئة البيانات


    def _open_select_accounts_dialog(self):
        # هنا نستخدم نسخة من SelectAccountDialog ولكن معدلة لتسمح بالاختيار المتعدد
        # للتبسيط، سنقوم بإنشاء نسخة معدلة منها هنا
        dialog = SelectMultipleAccountsDialog(self.accounting_manager, self)
        dialog.accounts_selected_signal.connect(self._add_accounts_to_grid)
        dialog.exec()

    def _add_accounts_to_grid(self, accounts_list):
        existing_account_ids = {int(self.accounts_grid.item(row, 1).text()) for row in range(self.accounts_grid.rowCount())}
        
        self.accounts_grid.setSortingEnabled(False)
        for acc_data in accounts_list:
            if acc_data['id'] in existing_account_ids:
                continue

            row_pos = self.accounts_grid.rowCount()
            self.accounts_grid.insertRow(row_pos)
            
            # زر الحذف
            delete_button = QToolButton()
            delete_button.setIcon(QIcon.fromTheme("edit-delete"))
            delete_button.clicked.connect(self._remove_this_row)
            self.accounts_grid.setCellWidget(row_pos, 0, delete_button)

            # البيانات
            self.accounts_grid.setItem(row_pos, 1, QTableWidgetItem(str(acc_data['id'])))
            self.accounts_grid.setItem(row_pos, 2, QTableWidgetItem(acc_data['account_code']))
            self.accounts_grid.setItem(row_pos, 3, QTableWidgetItem(acc_data['account_name']))
            
            # حقول الإدخال للمدين والدائن
            debit_spin = QDoubleSpinBox(); debit_spin.setRange(0, 999999999.99); debit_spin.setDecimals(2)
            credit_spin = QDoubleSpinBox(); credit_spin.setRange(0, 999999999.99); credit_spin.setDecimals(2)
            
            debit_spin.valueChanged.connect(self._on_value_changed)
            credit_spin.valueChanged.connect(self._on_value_changed)
            
            self.accounts_grid.setCellWidget(row_pos, 4, debit_spin)
            self.accounts_grid.setCellWidget(row_pos, 5, credit_spin)

        self.accounts_grid.setSortingEnabled(True)
        self._update_totals()

    def _on_value_changed(self, value):
        sender_spinbox = self.sender()
        pos = sender_spinbox.pos()
        row = self.accounts_grid.indexAt(pos).row()
        col = self.accounts_grid.indexAt(pos).column()

        # منع الإدخال في الحقلين معاً
        if value > 0:
            other_spinbox_col = 5 if col == 4 else 4
            other_spinbox = self.accounts_grid.cellWidget(row, other_spinbox_col)
            other_spinbox.blockSignals(True)
            other_spinbox.setValue(0.0)
            other_spinbox.blockSignals(False)
        
        self._update_totals()

    def _update_totals(self):
        total_debit = 0.0
        total_credit = 0.0
        for row in range(self.accounts_grid.rowCount()):
            total_debit += self.accounts_grid.cellWidget(row, 4).value()
            total_credit += self.accounts_grid.cellWidget(row, 5).value()
        
        self.total_debit_label.setText(f"{total_debit:,.2f}")
        self.total_credit_label.setText(f"{total_credit:,.2f}")
        
        difference = total_debit - total_credit
        self.difference_label.setText(f"{difference:,.2f}")
        
        is_balanced = abs(difference) < 0.01
        self.difference_label.setStyleSheet("font-weight: bold; color: green;" if is_balanced else "font-weight: bold; color: red;")
        self.button_box.button(QDialogButtonBox.StandardButton.Save).setEnabled(is_balanced and (total_debit > 0))

    def _remove_this_row(self):
        button = self.sender()
        if button:
            row = self.accounts_grid.indexAt(button.pos()).row()
            self.accounts_grid.removeRow(row)
            self._update_totals()
            
    def _remove_selected_row(self):
        selected_rows = self.accounts_grid.selectionModel().selectedRows()
        if not selected_rows: return
        for index in sorted(selected_rows, reverse=True):
            self.accounts_grid.removeRow(index.row())
        self._update_totals()

    def save_bulk_data(self):
        # ... (كود تجميع accounts_to_save من الجدول يبقى كما هو)
        accounts_to_save = []
        for r in range(self.accounts_grid.rowCount()):
            debit = self.accounts_grid.cellWidget(r, 4).value()
            credit = self.accounts_grid.cellWidget(r, 5).value()
            if debit > 0 or credit > 0:
                accounts_to_save.append({
                    'account_id': int(self.accounts_grid.item(r, 1).text()),
                    'debit': debit,
                    'credit': credit
                })
        
        if not accounts_to_save:
            QMessageBox.warning(self, "لا توجد بيانات", "لم يتم إدخال أي أرصدة. لا يمكن الحفظ."); return

        # === بداية التعديل هنا ===
        # تجميع البيانات المشتركة خارج الشرط
        common_data = {
            'opening_date': self.opening_date_edit.date().toString("yyyy-MM-dd"),
            'description': self.description_input.text(),
            'user_id': self.user_id,
            'equity_account_id': -1 # <<< تم نقل هذا السطر ليتم تنفيذه دائماً
        }
        # === نهاية التعديل ===
        
        if self.edit_mode:
            # في وضع التعديل، نستدعي دالة التعديل
            reply = QMessageBox.question(self, "تأكيد التعديل", 
                "سيتم عكس القيد القديم وإنشاء قيد جديد بالبيانات الحالية. هل تريد المتابعة؟", 
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No: return
                
            success, message = self.accounting_manager.edit_gl_opening_balance(
                original_journal_id=self.journal_id_to_edit,
                new_accounts_data=accounts_to_save,
                common_data=common_data # استخدام البيانات المجمعة
            )
        else:
            # في وضع الإضافة، نستدعي دالة الإضافة كالسابق
            reply = QMessageBox.question(self, "تأكيد الحفظ", 
                "سيتم إنشاء قيد يومية مجمع بهذه الأرصدة. هل تريد المتابعة؟",
                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No: return
            
            # common_data['equity_account_id'] = -1  # <<< لم نعد بحاجة إليه هنا
            success, message = self.accounting_manager.add_bulk_gl_opening_balances(accounts_to_save, common_data)
        
        # عرض النتيجة
        if success:
            QMessageBox.information(self, "نجاح", message)
            self.accept()
        else:
            QMessageBox.critical(self, "فشل", f"فشلت العملية: {message}")


class SelectMultipleAccountsDialog(SelectAccountDialog):
    """
    نسخة معدلة من نافذة اختيار الحسابات تسمح بتحديد صفوف متعددة.
    """
    # Signal to emit list of selected accounts
    accounts_selected_signal = pyqtSignal(list)

    def __init__(self, accounting_manager, parent=None):
        # We call QDialog's init directly, not SelectAccountDialog's
        QDialog.__init__(self, parent) 
        
        self.item_manager = None # Not needed
        self.accounting_manager = accounting_manager # Use the new manager
        self.setWindowTitle("اختيار حسابات متعددة")
        self.setModal(True)
        self.setMinimumSize(600, 500)
        self._init_ui() # This will call our overridden _init_ui
        self._load_accounts()

    def _init_ui(self):
        # This UI setup is similar, but with multi-selection enabled
        super()._init_ui() # Call the original UI setup from the parent class
        self.accounts_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("اختيار الحسابات المحددة")

    def _load_accounts(self):
        # Override to use accounting_manager
        try:
            accounts = self.accounting_manager.get_accounts_for_opening_balance()
            self._populate_accounts_table(accounts)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل الحسابات: {e}")

    def _accept_selection(self):
        # Override to handle multiple selections
        selected_rows = self.accounts_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "تنبيه", "الرجاء تحديد حساب واحد على الأقل.")
            return
        
        selected_accounts_list = []
        for row_model_index in selected_rows:
            account_data = self.accounts_table.item(row_model_index.row(), 0).data(Qt.ItemDataRole.UserRole)
            selected_accounts_list.append(dict(account_data))
            
        if selected_accounts_list:
            self.accounts_selected_signal.emit(selected_accounts_list)
            self.accept()

class GLOpeningBalanceWidget(QWidget):
    """
    الواجهة الرئيسية لعرض وإدارة الأرصدة الافتتاحية للحسابات.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.accounting_manager = AccountingManager()
        self.user_id = SessionManager.get_current_user_id()
        
        self.setWindowTitle("إدارة الأرصدة الافتتاحية للحسابات")
        self._init_ui()
        self.load_gl_opening_balances()
        self._apply_permissions()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        
        actions_layout = QHBoxLayout()
        self.new_gl_ob_button = QPushButton("إضافة أرصدة افتتاحية للحسابات")
        self.new_gl_ob_button.setIcon(QIcon.fromTheme("document-new"))
        self.new_gl_ob_button.clicked.connect(self.open_bulk_gl_dialog)
        
        self.delete_button = QPushButton("حذف القيد المحدد") # زر الحذف
        self.delete_button.setIcon(QIcon.fromTheme("edit-delete"))
        self.delete_button.clicked.connect(self._delete_selected_journal)
        self.delete_button.setEnabled(False) # تعطيل مبدئي

        self.edit_button = QPushButton("تعديل القيد المحدد")
        self.edit_button.setIcon(QIcon.fromTheme("document-edit"))
        self.edit_button.clicked.connect(self._edit_selected_journal)
        self.edit_button.setEnabled(False)

        actions_layout.addWidget(self.new_gl_ob_button)
        actions_layout.addWidget(self.edit_button)
        actions_layout.addWidget(self.delete_button)
        actions_layout.addStretch()
        main_layout.addLayout(actions_layout)

        self.summary_table = QTableWidget()
        self.summary_table.setColumnCount(7) # زيادة عدد الأعمدة
        self.summary_table.setHorizontalHeaderLabels(["ID", "رقم القيد", "الحالة", "التاريخ", "البيان", "عدد الحسابات", "الإجمالي"])
        self.summary_table.setColumnHidden(0, True)
        self.summary_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.summary_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.summary_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch) # تعديل العمود الممتد
        self.summary_table.itemSelectionChanged.connect(self._update_action_buttons_state)
        self.summary_table.doubleClicked.connect(self.open_view_details_dialog) # <<< ربط حدث النقر المزدوج
        main_layout.addWidget(self.summary_table)

    def _apply_permissions(self):
        """تطبيق الصلاحيات على الأزرار."""
        can_create = SessionManager.has_permission("gl.openingbalance.create") or SessionManager.has_permission("gl.openingbalance.manage")
        self.new_gl_ob_button.setEnabled(can_create)
        self._update_action_buttons_state()

    def _update_action_buttons_state(self):
        """
        
        تحديث حالة الأزرار بناءً على التحديد والصلاحيات وحالة القيد.
        """
        has_selection = bool(self.summary_table.selectedItems())
        is_reversed = False

        if has_selection:
            # الحصول على حالة القيد من العمود المخصص (العمود رقم 2)
            row = self.summary_table.currentRow()
            status_item = self.summary_table.item(row, 2)
            if status_item and status_item.text() == "معكوس":
                is_reversed = True

        # التحقق من الصلاحيات
        can_edit = SessionManager.has_permission("gl.openingbalance.edit") or SessionManager.has_permission("gl.openingbalance.manage")
        can_delete = SessionManager.has_permission("gl.openingbalance.delete") or SessionManager.has_permission("gl.openingbalance.manage")

        # تفعيل الأزرار فقط إذا كان هناك تحديد، والقيد ليس معكوساً، والمستخدم لديه صلاحية
        self.edit_button.setEnabled(has_selection and not is_reversed and can_edit)
        self.delete_button.setEnabled(has_selection and not is_reversed and can_delete)

    def _edit_selected_journal(self):
        """
       
        تفتح نافذة التعديل مع تعبئة بيانات القيد المحدد.
        """
        selected_rows = self.summary_table.selectedItems()
        if not selected_rows:
            return

        try:
            row = selected_rows[0].row()
            journal_id = int(self.summary_table.item(row, 0).text())
        except (ValueError, TypeError):
            QMessageBox.critical(self, "خطأ", "لم يتم العثور على معرف القيد.")
            return

        # جلب التفاصيل الكاملة للقيد من مدير الحسابات
        journal_details = self.accounting_manager.get_journal_details(journal_id)
        if not journal_details:
            QMessageBox.warning(self, "خطأ", "فشل في جلب تفاصيل القيد المحدد.")
            return

        # فتح نافذة الإدخال مع تمرير البيانات اللازمة لوضع التعديل
        dialog = BulkGLOpeningBalanceDialog(
            accounting_manager=self.accounting_manager,
            user_id=self.user_id,
            parent_widget=self,
            parent=self,
            edit_mode=True,  # <<< تحديد أننا في وضع التعديل
            journal_id_to_edit=journal_id,
            existing_data=journal_details # <<< تمرير بيانات القيد للنافذة
        )

        if dialog.exec() == QDialog.DialogCode.Accepted:
            # تحديث الجدول في حال نجاح عملية التعديل
            self.load_gl_opening_balances()
        
    def load_gl_opening_balances(self):
        self.summary_table.setRowCount(0)
        try:
            summaries = self.accounting_manager.get_all_gl_opening_balances_summary()
            if summaries:
                self.summary_table.setSortingEnabled(False)
                for r, summary in enumerate(summaries):
                    self.summary_table.insertRow(r)

                    # --- البيانات الأساسية ---
                    self.summary_table.setItem(r, 0, QTableWidgetItem(str(summary['journal_id'])))
                    self.summary_table.setItem(r, 1, QTableWidgetItem(str(summary['journal_number'])))
                    
                    # --- عمود الحالة (مرحّل/معكوس) ---
                    status = "معكوس" if summary.get('is_reversed') else "مرحّل"
                    status_item = QTableWidgetItem(status)
                    if summary.get('is_reversed'):
                        status_item.setForeground(QColor("red"))
                    else:
                        status_item.setForeground(QColor("green"))
                    self.summary_table.setItem(r, 2, status_item)

                    # --- بقية الأعمدة بالترتيب الصحيح ---
                    self.summary_table.setItem(r, 3, QTableWidgetItem(summary['journal_date']))
                    self.summary_table.setItem(r, 4, QTableWidgetItem(summary['description']))
                    self.summary_table.setItem(r, 5, QTableWidgetItem(str(summary['lines_count'])))                   
                    # وضع الإجمالي في العمود الصحيح
                    total_val = float(summary.get('total_value', 0.0))
                    total_item = QTableWidgetItem(f"{total_val:,.2f}")
                    total_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.summary_table.setItem(r, 6, total_item)
                    # === نهاية الإصلاح الرئيسي ===

                self.summary_table.setSortingEnabled(True)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", f"فشل تحميل ملخص الأرصدة: {e}")
        
        self.summary_table.resizeColumnsToContents()
        self.summary_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)


    def open_view_details_dialog(self, model_index):
        """تفتح نافذة تفاصيل القيد عند النقر المزدوج."""
        row = model_index.row()
        journal_id_text = self.summary_table.item(row, 0).text()
        try:
            journal_id = int(journal_id_text)
            details = self.accounting_manager.get_journal_details(journal_id)
            if details:
                dialog = ViewJournalDetailsDialog(details, self)
                dialog.exec()
            else:
                QMessageBox.warning(self, "خطأ", "لم يتم العثور على تفاصيل هذا القيد.")
        except (ValueError, TypeError):
            QMessageBox.critical(self, "خطأ", "معرف القيد غير صالح.")

    def open_bulk_gl_dialog(self):
        if self.user_id is None:
            QMessageBox.critical(self, "خطأ المستخدم", "لا يمكن تحديد المستخدم الحالي.")
            return
            
        dialog = BulkGLOpeningBalanceDialog(
            accounting_manager=self.accounting_manager,
            user_id=self.user_id,
            parent_widget=self,
            parent=self
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_gl_opening_balances()


    def _delete_selected_journal(self):
        """
        (النسخة المكتملة)
        حذف القيد المحدد وعكس آثاره عبر استدعاء مدير الحسابات.
        """
        selected_rows = self.summary_table.selectedItems()
        if not selected_rows:
            return

        try:
            row = selected_rows[0].row()
            journal_id = int(self.summary_table.item(row, 0).text())
            journal_number = self.summary_table.item(row, 1).text()
        except (ValueError, TypeError):
            QMessageBox.critical(self, "خطأ", "لا يمكن قراءة معرّف القيد المحدد.")
            return

        reply = QMessageBox.question(self, "تأكيد الحذف", 
            f"هل أنت متأكد من رغبتك في حذف القيد رقم {journal_number}؟\n"
            "سيؤدي هذا إلى إنشاء قيد عكسي لكامل العملية ولن يمكن التراجع عنه.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                # استدعاء الدالة الجديدة في مدير الحسابات
                success, message = self.accounting_manager.delete_gl_opening_balance_journal(journal_id, self.user_id)
                
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.load_gl_opening_balances() # تحديث الجدول بعد الحذف
                else:
                    QMessageBox.critical(self, "فشل", message)
            except Exception as e:
                QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع أثناء عملية الحذف: {e}")



class ViewJournalDetailsDialog(QDialog):
    """نافذة لعرض تفاصيل قيد يومية."""
    def __init__(self, journal_details, parent=None):
        super().__init__(parent)
        self.details = journal_details
        self.setWindowTitle(f"تفاصيل القيد رقم: {self.details['header']['journal_number']}")
        self.setMinimumSize(700, 500)
        self.setModal(True)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        header_data = self.details['header']

        # عرض بيانات الرأس
        header_group = QGroupBox("بيانات القيد الأساسية")
        form_layout = QFormLayout(header_group)
        form_layout.addRow("رقم القيد:", QLabel(f"<b>{header_data['journal_number']}</b>"))
        form_layout.addRow("التاريخ:", QLabel(header_data['journal_date']))
        form_layout.addRow("البيان:", QLabel(header_data['description']))
        form_layout.addRow("أنشئ بواسطة:", QLabel(header_data.get('created_by', 'N/A')))
        status = "معكوس" if header_data['is_reversed'] else "مرحّل"
        color = "red" if header_data['is_reversed'] else "green"
        form_layout.addRow("الحالة:", QLabel(f"<b style='color:{color};'>{status}</b>"))
        layout.addWidget(header_group)

        # جدول لعرض البنود
        lines_table = QTableWidget()
        lines_table.setColumnCount(5)
        lines_table.setHorizontalHeaderLabels(["رقم الحساب", "اسم الحساب", "البيان", "مدين", "دائن"])
        lines_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        lines_table.setAlternatingRowColors(True)
        
        total_debit = 0
        total_credit = 0
        for line in self.details['lines']:
            row = lines_table.rowCount()
            lines_table.insertRow(row)
            lines_table.setItem(row, 0, QTableWidgetItem(line['account_code']))
            lines_table.setItem(row, 1, QTableWidgetItem(line['account_name']))
            lines_table.setItem(row, 2, QTableWidgetItem(line.get('description', '')))
            
            debit = float(line.get('debit_amount', 0.0))
            credit = float(line.get('credit_amount', 0.0))
            total_debit += debit
            total_credit += credit
            
            debit_item = QTableWidgetItem(f"{debit:,.2f}")
            debit_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lines_table.setItem(row, 3, debit_item)
            
            credit_item = QTableWidgetItem(f"{credit:,.2f}")
            credit_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lines_table.setItem(row, 4, credit_item)
            
        lines_table.resizeColumnsToContents()
        lines_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(lines_table)

        # إجماليات
        totals_layout = QHBoxLayout()
        totals_layout.addStretch()
        totals_layout.addWidget(QLabel(f"<b>الإجمالي:</b>"))
        totals_layout.addWidget(QLabel(f"<b style='color:green;'>{total_debit:,.2f}</b>"))
        totals_layout.addWidget(QLabel(f"<b style='color:red;'>{total_credit:,.2f}</b>"))
        layout.addLayout(totals_layout)

        # زر الإغلاق
        close_button = QPushButton("إغلاق")
        close_button.clicked.connect(self.accept)
        layout.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignCenter)