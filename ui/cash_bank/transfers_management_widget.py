# transfers_management_widget.py

import sys
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel,
                             QLineEdit, QComboBox, QDateEdit, QPushButton, QTableWidget,
                             QTableWidgetItem, QFormLayout, QGroupBox, QMessageBox,
                             QAbstractItemView, QHeaderView, QSpinBox, QDoubleSpinBox, QTextEdit, QGridLayout,
                             QDialog, QDialogButtonBox, QToolBar, QApplication, QAbstractSpinBox,
                             QScrollArea, QSplitter) # <<< تم استيراد QSplitter
from PyQt6.QtCore import Qt, QDate, QSize, pyqtSignal
from PyQt6.QtGui import QIcon, QFont, QColor

# استيراد Managers و SessionManager و AuthManager الحقيقيين
from modules.cash_bank.cash_bank_manager import CashBankManager
from core.session_manager import SessionManager
from core.auth_manager import AuthManager
from core.accounting_data import AccountingData # لملء الـ ComboBoxes للحسابات

# تعريف الصلاحيات
PERMISSION_VIEW_TRANSFERS = "cashbank.transfers.view"
PERMISSION_MANAGE_TRANSFERS = "cashbank.transfers.manage"

class BaseTransferDialog(QDialog):
    """
    فئة أساسية لنوافذ حوار الحوالات لتجنب تكرار الكود.
    """
    transfer_saved = pyqtSignal()

    def __init__(self, manager: CashBankManager, user_id, auth_manager: AuthManager, transfer_data=None, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.user_id = user_id
        self.auth_manager = auth_manager
        self.accounting_data = AccountingData()

        self.transfer_data = transfer_data
        self.is_edit_mode = transfer_data is not None

        self.setWindowTitle("إضافة تحويل جديد" if not self.is_edit_mode else "تعديل تحويل")
        self.setMinimumSize(600, 450)
        self._init_ui()
        self._load_combos()
        self._populate_fields()
        self._connect_signals()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.transfer_date_edit = QDateEdit(QDate.currentDate())
        self.transfer_date_edit.setCalendarPopup(True)
        self.transfer_date_edit.setDisplayFormat("yyyy-MM-dd")
        form_layout.addRow("تاريخ التحويل:", self.transfer_date_edit)

        self.transfer_number_input = QLineEdit()
        self.transfer_number_input.setPlaceholderText("الرقم المرجعي للتحويل (اختياري)")
        form_layout.addRow("رقم التحويل:", self.transfer_number_input)

        self.from_account_combo = QComboBox()
        form_layout.addRow("من حساب:", self.from_account_combo)

        self.to_account_combo = QComboBox()
        form_layout.addRow("إلى حساب:", self.to_account_combo)

        self.exchange_rate_label = QLabel("سعر الصرف:")
        self.exchange_rate_input = QDoubleSpinBox()
        self.exchange_rate_input.setDecimals(6)
        self.exchange_rate_input.setMinimum(0.000001)
        self.exchange_rate_input.setMaximum(999999.99)
        self.exchange_rate_input.setValue(1.0)
        form_layout.addRow(self.exchange_rate_label, self.exchange_rate_input)

        self.exchange_rate_label.hide()
        self.exchange_rate_input.hide()
        
        self.amount_input = QDoubleSpinBox()
        self.amount_input.setSingleStep(0.01)
        self.amount_input.setDecimals(2)
        self.amount_input.setMinimum(0.01)
        self.amount_input.setMaximum(999999999.99)
        form_layout.addRow("المبلغ:", self.amount_input)

        self.currency_combo = QComboBox()
        form_layout.addRow("العملة:", self.currency_combo)

        self.transfer_fee_input = QDoubleSpinBox()
        self.transfer_fee_input.setSingleStep(0.01)
        self.transfer_fee_input.setDecimals(2)
        self.transfer_fee_input.setMinimum(0.00)
        self.transfer_fee_input.setMaximum(999999.99)
        form_layout.addRow("رسوم التحويل:", self.transfer_fee_input)

        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText("وصف التحويل (اختياري)")
        self.description_input.setMinimumHeight(60)
        form_layout.addRow("الوصف:", self.description_input)

        self.status_combo = QComboBox()
        self.status_combo.addItems(["معلق", "معتمد", "ملغي"])
        form_layout.addRow("الحالة:", self.status_combo)

        main_layout.addLayout(form_layout)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.save_button = button_box.button(QDialogButtonBox.StandardButton.Save)
        self.save_button.setIcon(QIcon(":/icons/save.png"))
        self.cancel_button = button_box.button(QDialogButtonBox.StandardButton.Cancel)
        self.cancel_button.setIcon(QIcon(":/icons/cancel.png"))
        main_layout.addWidget(button_box)

        self.save_button.clicked.connect(self._save_transfer)
        self.cancel_button.clicked.connect(self.reject)

    def _load_combos(self):
        accounts = self.manager.get_bank_and_cash_accounts()
        self.from_account_combo.clear()
        self.to_account_combo.clear()
        self.from_account_combo.addItem("اختر حساب...", -1)
        self.to_account_combo.addItem("اختر حساب...", -1)
        for account in accounts:
            display_text = f"{account['account_name']} ({account['account_code']})"
            self.from_account_combo.addItem(display_text, account['id'])
            self.to_account_combo.addItem(display_text, account['id'])
        
        currencies = self.manager.get_currencies()
        self.currency_combo.clear()
        for currency in currencies:
            self.currency_combo.addItem(currency['currency_name'], currency['id'])
          
    def _populate_fields(self):
        if self.is_edit_mode and self.transfer_data:
            # CORRECTED: Use dictionary-style access ['key'] instead of .get()
            self.transfer_date_edit.setDate(QDate.fromString(self.transfer_data['transfer_date'], "yyyy-MM-dd"))
            self.transfer_number_input.setText(self.transfer_data['transfer_number'] or '')
            
            from_account_id = self.transfer_data['from_account_id']
            to_account_id = self.transfer_data['to_account_id']
            self._set_combo_selected_value(self.from_account_combo, from_account_id)
            self._set_combo_selected_value(self.to_account_combo, to_account_id)

            self.amount_input.setValue(float(self.transfer_data['amount'] or 0.0))
            
            currency_id = self.transfer_data['currency_id']
            self._set_combo_selected_value(self.currency_combo, currency_id)

            self.transfer_fee_input.setValue(float(self.transfer_data['transfer_fee'] or 0.0))
            self.description_input.setText(self.transfer_data['description'] or '')
            
            status_map = {'Pending': 'معلق', 'Approved': 'معتمد', 'Cancelled': 'ملغي'}
            self.status_combo.setCurrentText(status_map.get(self.transfer_data['status'], 'معلق'))

            self.exchange_rate_input.setValue(float(self.transfer_data['exchange_rate'] or 1.0))
            
            self._check_currencies_for_exchange_rate()
            self._apply_dialog_permissions()

    def _set_combo_selected_value(self, combo_box: QComboBox, value):
        if value is None:
            combo_box.setCurrentIndex(0)
            return
        for i in range(combo_box.count()):
            if combo_box.itemData(i) == value:
                combo_box.setCurrentIndex(i)
                return

    def _connect_signals(self):
        self.from_account_combo.currentIndexChanged.connect(self._check_currencies_for_exchange_rate)
        self.to_account_combo.currentIndexChanged.connect(self._check_currencies_for_exchange_rate)

    def _check_currencies_for_exchange_rate(self):
        from_account_id = self.from_account_combo.currentData()
        to_account_id = self.to_account_combo.currentData()

        if from_account_id == -1 or to_account_id == -1:
            self.exchange_rate_label.hide()
            self.exchange_rate_input.hide()
            return

        try:
            from_account_details = self.manager.get_cash_bank_account(from_account_id)
            to_account_details = self.manager.get_cash_bank_account(to_account_id)

            if from_account_details and to_account_details:
                from_currency = from_account_details['currency_id']
                to_currency = to_account_details['currency_id']

                if from_currency != to_currency:
                    self.exchange_rate_label.show()
                    self.exchange_rate_input.show()
                else:
                    self.exchange_rate_label.hide()
                    self.exchange_rate_input.hide()
                    self.exchange_rate_input.setValue(1.0)
        except Exception as e:
            print(f"Error checking currencies: {e}")
            self.exchange_rate_label.hide()
            self.exchange_rate_input.hide()

    def _apply_dialog_permissions(self):
        can_manage = self.auth_manager.user_has_permission(self.user_id, PERMISSION_MANAGE_TRANSFERS)
        self.save_button.setEnabled(can_manage)

        self.transfer_date_edit.setEnabled(can_manage)
        self.transfer_number_input.setEnabled(can_manage)
        self.from_account_combo.setEnabled(can_manage)
        self.to_account_combo.setEnabled(can_manage)
        self.amount_input.setEnabled(can_manage)
        self.currency_combo.setEnabled(can_manage)
        self.transfer_fee_input.setEnabled(can_manage)
        self.description_input.setEnabled(can_manage)
        self.status_combo.setEnabled(can_manage)
        
        # CORRECTED: Use dictionary-style access
        if self.is_edit_mode and self.transfer_data['status'] == 'Approved':
            self.save_button.setEnabled(False)
            self.transfer_date_edit.setEnabled(False)
            self.transfer_number_input.setEnabled(False)
            self.from_account_combo.setEnabled(False)
            self.to_account_combo.setEnabled(False)
            self.amount_input.setEnabled(False)
            self.currency_combo.setEnabled(False)
            self.transfer_fee_input.setEnabled(False)
            self.description_input.setEnabled(False)
            self.status_combo.setEnabled(False)

    def _save_transfer(self):
        transfer_date = self.transfer_date_edit.date().toString("yyyy-MM-dd")
        transfer_number = self.transfer_number_input.text().strip()
        from_account_id = self.from_account_combo.currentData()
        to_account_id = self.to_account_combo.currentData()
        amount = self.amount_input.value()
        currency_id = self.currency_combo.currentData()
        transfer_fee = self.transfer_fee_input.value()
        description = self.description_input.toPlainText().strip()
        
        status_map = {'معلق': 'Pending', 'معتمد': 'Approved', 'ملغي': 'Cancelled'}
        status = status_map.get(self.status_combo.currentText(), 'Pending')
        exchange_rate = self.exchange_rate_input.value()

        if from_account_id == -1 or to_account_id == -1:
            QMessageBox.warning(self, "إدخال غير صالح", "الرجاء اختيار الحسابات من وإلى.")
            return
        if from_account_id == to_account_id:
            QMessageBox.warning(self, "إدخال غير صالح", "يجب أن يكون حساب 'من' مختلفًا عن حساب 'إلى'.")
            return
        if amount <= 0:
            QMessageBox.warning(self, "إدخال غير صالح", "يجب أن يكون المبلغ أكبر من صفر.")
            return
        if not transfer_number:
             QMessageBox.warning(self, "إدخال غير صالح", "رقم التحويل مطلوب.")
             return

        success = False
        message = ""

        try:
            if self.is_edit_mode:
                transfer_id = self.transfer_data['id']
                # Note: The manager's update_transfer might not create journal entries. This logic is simplified.
                success, message = self.manager.update_transfer(
                    transfer_id=transfer_id,
                    transfer_number=transfer_number,
                    from_account_id=from_account_id,
                    to_account_id=to_account_id,
                    transfer_date=transfer_date,
                    amount=amount,
                    currency_id=currency_id,
                    status=status,
                    transfer_fee=transfer_fee,
                    notes=description,
                    user_id=self.user_id,
                    exchange_rate=exchange_rate,
                )
            else:
                # Note: The manager's add_transfer might not create journal entries. This logic is simplified.
                success, message = self.manager.add_transfer(
                    transfer_number=transfer_number,
                    from_account_id=from_account_id,
                    to_account_id=to_account_id,
                    transfer_date=transfer_date,
                    amount=amount,
                    currency_id=currency_id,
                    status=status,
                    transfer_fee=transfer_fee,
                    notes=description,
                    user_id=self.user_id,
                    exchange_rate=exchange_rate
                )
                
            if success:
                QMessageBox.information(self, "نجاح", message)
                self.transfer_saved.emit()
                self.accept()
            else:
                error_message = self.manager.get_last_error()
                QMessageBox.critical(self, "خطأ", f"فشل حفظ التحويل: {error_message or message}")

        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ فادح", f"حدث خطأ غير متوقع أثناء الحفظ: {str(e)}")


class TransfersManagementWidget(QWidget):
    """
    واجهة إدارة التحويلات النقدية والبنكية.
    """
    def __init__(self, auth_manager: AuthManager, parent=None):
        super().__init__(parent)
        self.auth_manager = auth_manager
        self.user_id = SessionManager.get_current_user_id()
        self.manager = CashBankManager()
        self.accounting_data = AccountingData()

        if self.user_id is None:
            QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
            self.is_usable = False
            return
        else:
            self.is_usable = True

        self.setWindowTitle("إدارة التحويلات النقدية والبنكية")
        self.setMinimumSize(800, 600)
        self._is_clearing_filters = False

        self._init_ui()
        self._connect_signals()
        self._apply_permissions()
        self._load_data()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)

        # --- شريط الإجراءات (بديل شريط الأدوات) ---
        actions_layout = QHBoxLayout()
        actions_layout.setContentsMargins(0, 0, 0, 5) # هوامش
        
        # إنشاء الأزرار
        self.add_button = QPushButton("إضافة تحويل")
        self.edit_button = QPushButton("تعديل تحويل")
        self.delete_button = QPushButton("حذف تحويل")
        self.approve_button = QPushButton("اعتماد")
        self.view_button = QPushButton("عرض التفاصيل")
        
        # قائمة الأزرار لتطبيق الأنماط بسهولة
        self.action_buttons = [self.add_button, self.edit_button, self.delete_button, self.approve_button, self.view_button]
        
        for button in self.action_buttons:
            button.setFixedHeight(35) # ارتفاع موحد
            button.setStyleSheet("""
                QPushButton {
                    background-color: #f0f0f0;
                    border: 1px solid #c0c0c0;
                    padding: 5px 10px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #e0e0e0;
                    border-color: #a0a0a0;
                }
                QPushButton:pressed {
                    background-color: #d0d0d0;
                }
                QPushButton:disabled {
                    background-color: #fafafa;
                    color: #a0a0a0;
                    border-color: #e0e0e0;
                }
            """)
            actions_layout.addWidget(button)
        
        actions_layout.addStretch() # لدفع الأزرار إلى جهة البداية (اليسار)
        main_layout.addLayout(actions_layout)


        # --- منطقة البحث والتصفية ---
        self.filters_group = QGroupBox("خيارات البحث والتصفية (تلقائي)")
        filters_layout = QGridLayout()

        filters_layout.addWidget(QLabel("من حساب:"), 0, 0)
        self.from_account_filter_combo = QComboBox()
        filters_layout.addWidget(self.from_account_filter_combo, 0, 1)

        filters_layout.addWidget(QLabel("إلى حساب:"), 0, 2)
        self.to_account_filter_combo = QComboBox()
        filters_layout.addWidget(self.to_account_filter_combo, 0, 3)

        filters_layout.addWidget(QLabel("نوع الحوالة:"), 1, 0)
        self.transfer_type_filter_combo = QComboBox()
        self.transfer_type_filter_combo.addItems(["الكل", "داخلي", "خارجي"]) #
        filters_layout.addWidget(self.transfer_type_filter_combo, 1, 1)

        filters_layout.addWidget(QLabel("الحالة:"), 1, 2)
        self.status_filter_combo = QComboBox()
        self.status_filter_combo.addItems(["الكل", "معلق", "معتمد", "ملغي"]) #
        filters_layout.addWidget(self.status_filter_combo, 1, 3)

        filters_layout.addWidget(QLabel("تاريخ البدء:"), 2, 0)
        self.start_date_filter_edit = QDateEdit(QDate.currentDate().addYears(-1)) #
        self.start_date_filter_edit.setCalendarPopup(True) #
        self.start_date_filter_edit.setDisplayFormat("yyyy-MM-dd") #
        filters_layout.addWidget(self.start_date_filter_edit, 2, 1)

        filters_layout.addWidget(QLabel("تاريخ الانتهاء:"), 2, 2)
        self.end_date_filter_edit = QDateEdit(QDate.currentDate()) #
        self.end_date_filter_edit.setCalendarPopup(True) #
        self.end_date_filter_edit.setDisplayFormat("yyyy-MM-dd") #
        filters_layout.addWidget(self.end_date_filter_edit, 2, 3)

        self.clear_filters_button = QPushButton("مسح الفلاتر")
        self.clear_filters_button.setIcon(QIcon(":/icons/clear.png"))
        filters_layout.addWidget(self.clear_filters_button, 3, 0, 1, 4)

        self.filters_group.setLayout(filters_layout)
        
        # --- واجهة التبويبات ---
        tab_widget = QTabWidget()
        main_layout.addWidget(tab_widget)

        # --- التبويب الأول: جدول التحويلات مع الفاصل (Splitter) ---
        transfers_tab_content_widget = QWidget()
        transfers_tab_layout = QVBoxLayout(transfers_tab_content_widget)
        transfers_tab_layout.setContentsMargins(0,0,0,0)

        splitter = QSplitter(Qt.Orientation.Vertical)

        self.transfers_table = QTableWidget()
        self.transfers_table.setColumnCount(11) #
        self.transfers_table.setHorizontalHeaderLabels([ #
            "ID", "تاريخ التحويل", "رقم التحويل", "من حساب", "إلى حساب", "المبلغ", #
            "العملة", "رسوم", "الحالة", "الوصف", "تاريخ الإنشاء" #
        ])
        self.transfers_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows) #
        self.transfers_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers) #
        self.transfers_table.setColumnHidden(0, True) #

        splitter.addWidget(self.filters_group)
        splitter.addWidget(self.transfers_table)
        splitter.setSizes([150, 450]) # تحديد حجم أولي للفلتر والجدول

        transfers_tab_layout.addWidget(splitter)
        tab_widget.addTab(transfers_tab_content_widget, "جدول التحويلات")

        # --- التبويب الثاني: الملخص (جدول) ---
        summary_tab_content_widget = QWidget()
        summary_tab_layout = QVBoxLayout(summary_tab_content_widget)
        
        self.summary_table = QTableWidget()
        self.summary_table.setColumnCount(2)
        self.summary_table.setHorizontalHeaderLabels(["البيان", "الإجمالي"])
        self.summary_table.verticalHeader().setVisible(False)
        self.summary_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.summary_table.horizontalHeader().setStretchLastSection(True)
        
        summary_tab_layout.addWidget(self.summary_table)
        tab_widget.addTab(summary_tab_content_widget, "ملخص التحويلات")

        self._populate_filter_combos()

    def _populate_filter_combos(self):
        self.from_account_filter_combo.blockSignals(True)
        self.to_account_filter_combo.blockSignals(True)
        
        accounts = self.manager.get_bank_and_cash_accounts()
        self.from_account_filter_combo.clear()
        self.to_account_filter_combo.clear()
        self.from_account_filter_combo.addItem("الكل", -1)
        self.to_account_filter_combo.addItem("الكل", -1)
        for account in accounts:
            display_text = f"{account['account_name']} ({account['account_code']})"
            self.from_account_filter_combo.addItem(display_text, account['id'])
            self.to_account_filter_combo.addItem(display_text, account['id'])
            
        self.from_account_filter_combo.blockSignals(False)
        self.to_account_filter_combo.blockSignals(False)

    def _connect_signals(self):
        # أزرار الإجراءات
        self.add_button.clicked.connect(self._add_transfer)
        self.edit_button.clicked.connect(self._edit_transfer)
        self.delete_button.clicked.connect(self._delete_transfer)
        self.approve_button.clicked.connect(self._approve_transfer)
        self.view_button.clicked.connect(self._view_transfer_details)
        
        # الفلاتر التفاعلية
        self.from_account_filter_combo.currentIndexChanged.connect(self._load_data)
        self.to_account_filter_combo.currentIndexChanged.connect(self._load_data)
        self.transfer_type_filter_combo.currentIndexChanged.connect(self._load_data)
        self.status_filter_combo.currentIndexChanged.connect(self._load_data)
        self.start_date_filter_edit.dateChanged.connect(self._load_data)
        self.end_date_filter_edit.dateChanged.connect(self._load_data)

        self.clear_filters_button.clicked.connect(self._clear_filters)
        self.transfers_table.doubleClicked.connect(self._on_table_double_clicked)
        self.transfers_table.itemSelectionChanged.connect(self._update_actions_state)

    def _update_actions_state(self):
        selected_rows = self.transfers_table.selectionModel().selectedRows()
        is_single_selection = len(selected_rows) == 1

        can_manage = self.auth_manager.user_has_permission(self.user_id, PERMISSION_MANAGE_TRANSFERS)
        can_view = self.auth_manager.user_has_permission(self.user_id, PERMISSION_VIEW_TRANSFERS)

        self.edit_button.setEnabled(is_single_selection and can_manage)
        self.delete_button.setEnabled(is_single_selection and can_manage)
        self.approve_button.setEnabled(is_single_selection and can_manage)
        self.view_button.setEnabled(is_single_selection and can_view)

        if is_single_selection:
            row = selected_rows[0].row()
            status_item = self.transfers_table.item(row, 8)
            # The status in the table is in Arabic, but the database stores it in English.
            # We check the Arabic text set in _load_data
            if status_item and status_item.text() == "معتمد":
                self.approve_button.setEnabled(False)
                self.edit_button.setEnabled(False)
                self.delete_button.setEnabled(False)

    def _apply_permissions(self):
        can_view = self.auth_manager.user_has_permission(self.user_id, PERMISSION_VIEW_TRANSFERS)
        can_manage = self.auth_manager.user_has_permission(self.user_id, PERMISSION_MANAGE_TRANSFERS)

        self.filters_group.setEnabled(can_view)
        self.transfers_table.setEnabled(can_view)
        self.clear_filters_button.setEnabled(can_view)

        self.add_button.setEnabled(can_manage)
        self._update_actions_state()

        if not can_manage:
            try:
                self.transfers_table.doubleClicked.disconnect(self._on_table_double_clicked)
                self.transfers_table.doubleClicked.connect(self._view_transfer_details)
            except TypeError:
                pass

    def _get_filters(self):
        filters = {}
        from_account_id = self.from_account_filter_combo.currentData()
        if from_account_id != -1:
            filters['from_account_id'] = from_account_id
        
        to_account_id = self.to_account_filter_combo.currentData()
        if to_account_id != -1:
            filters['to_account_id'] = to_account_id

        transfer_type = self.transfer_type_filter_combo.currentText()
        if transfer_type != "الكل":
            filters['transfer_type'] = transfer_type
        
        status = self.status_filter_combo.currentText()
        if status != "الكل":
            filters['status'] = status
        
        filters['start_date'] = self.start_date_filter_edit.date().toString("yyyy-MM-dd")
        filters['end_date'] = self.end_date_filter_edit.date().toString("yyyy-MM-dd")
        
        return filters

    def _load_data(self):
        if self._is_clearing_filters:
            return

        if not self.is_usable:
            return

        filters = self._get_filters()
        transfers = self.manager.get_transfers(filters)

        self.transfers_table.setRowCount(len(transfers))
        
        status_map = {'Pending': 'معلق', 'Approved': 'معتمد', 'Cancelled': 'ملغي'}
        
        for row_idx, transfer in enumerate(transfers):
            # CORRECTED: Use dictionary-style access ['key'] instead of .get()
            # and use pre-fetched names from the query result.
            self.transfers_table.setItem(row_idx, 0, QTableWidgetItem(str(transfer['id'])))
            self.transfers_table.setItem(row_idx, 1, QTableWidgetItem(str(transfer['transfer_date'])))
            self.transfers_table.setItem(row_idx, 2, QTableWidgetItem(str(transfer['transfer_number'] or 'N/A')))
            
            # Use pre-fetched account names
            from_account_name = transfer['from_account_name']
            to_account_name = transfer['to_account_name']
            
            self.transfers_table.setItem(row_idx, 3, QTableWidgetItem(from_account_name or "غير معروف"))
            self.transfers_table.setItem(row_idx, 4, QTableWidgetItem(to_account_name or "غير معروف"))
            
            amount = transfer['amount'] or 0.0
            amount_item = QTableWidgetItem(f"{amount:,.2f}")
            amount_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.transfers_table.setItem(row_idx, 5, amount_item)
            
            # Use pre-fetched currency name
            currency_name = transfer['currency_name']
            self.transfers_table.setItem(row_idx, 6, QTableWidgetItem(currency_name or "غير معروف"))

            fee = transfer['transfer_fee'] or 0.0
            fee_item = QTableWidgetItem(f"{fee:,.2f}")
            fee_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.transfers_table.setItem(row_idx, 7, fee_item)
            
            db_status = transfer['status'] or ''
            display_status = status_map.get(db_status, db_status) # Translate to Arabic
            status_item = QTableWidgetItem(display_status)
            if db_status == 'Approved':
                status_item.setForeground(QColor("green"))
            elif db_status == 'Cancelled':
                status_item.setForeground(QColor("red"))
            else:
                status_item.setForeground(QColor("blue"))
            self.transfers_table.setItem(row_idx, 8, status_item)

            self.transfers_table.setItem(row_idx, 9, QTableWidgetItem(str(transfer['description'] or '')))
            self.transfers_table.setItem(row_idx, 10, QTableWidgetItem(str(transfer['created_at'] or '')))
        
        self.transfers_table.resizeColumnsToContents()
        self._update_summary(transfers)
        self._update_actions_state()

    def _update_summary(self, transfers):
        # The summary function can take the filters directly
        summary = self.manager.get_transfers_summary(self._get_filters())
        
        self.summary_table.clearContents()
        self.summary_table.setRowCount(4)
        
        items = [
            ("إجمالي التحويلات الداخلية", summary.get('internal_transfers_total', 0)),
            ("إجمالي التحويلات الخارجية", summary.get('external_transfers_total', 0)),
            ("إجمالي كل التحويلات", summary.get('total_transfers', 0)),
            ("إجمالي الرسوم", summary.get('total_fees', 0))
        ]
        
        for row, (label, value) in enumerate(items):
            label_item = QTableWidgetItem(label)
            value_item = QTableWidgetItem(f"{value:,.2f}")
            value_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            
            self.summary_table.setItem(row, 0, label_item)
            self.summary_table.setItem(row, 1, value_item)

    def _clear_filters(self):
        self._is_clearing_filters = True
        
        self.from_account_filter_combo.setCurrentIndex(0)
        self.to_account_filter_combo.setCurrentIndex(0)
        self.transfer_type_filter_combo.setCurrentIndex(0)
        self.status_filter_combo.setCurrentIndex(0)
        self.start_date_filter_edit.setDate(QDate.currentDate().addYears(-1))
        self.end_date_filter_edit.setDate(QDate.currentDate())
        
        self._is_clearing_filters = False
        self._load_data()

    def _add_transfer(self):
        if not self.auth_manager.user_has_permission(self.user_id, PERMISSION_MANAGE_TRANSFERS):
            QMessageBox.warning(self, "غير مصرح", "ليس لديك صلاحية لإضافة تحويلات.")
            return
        
        dialog = BaseTransferDialog(self.manager, self.user_id, self.auth_manager, parent=self)
        dialog.transfer_saved.connect(self._load_data)
        dialog.exec()

    def _get_selected_transfer_data(self):
        selected_rows = self.transfers_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "لا يوجد تحديد", "الرجاء تحديد تحويل واحد من الجدول.")
            return None

        row = selected_rows[0].row()
        transfer_id_text = self.transfers_table.item(row, 0).text()
        if not transfer_id_text.isdigit():
             QMessageBox.critical(self, "خطأ", "معرف التحويل المحدد غير صالح.")
             return None
        transfer_id = int(transfer_id_text)
        
        transfer_data = self.manager.get_transfer(transfer_id)
        if not transfer_data:
            QMessageBox.critical(self, "خطأ", f"لم يتم العثور على بيانات التحويل بالمعرف {transfer_id}.")
            return None
        return transfer_data

    def _edit_transfer(self):
        transfer_data = self._get_selected_transfer_data()
        if transfer_data:
            if not self.auth_manager.user_has_permission(self.user_id, PERMISSION_MANAGE_TRANSFERS):
                QMessageBox.warning(self, "غير مصرح", "ليس لديك صلاحية لتعديل التحويلات.")
                return

            # CORRECTED: Use dictionary-style access
            if transfer_data['status'] == 'Approved':
                QMessageBox.warning(self, "تحويل معتمد", "لا يمكن تعديل التحويلات التي تم اعتمادها.")
                return

            dialog = BaseTransferDialog(self.manager, self.user_id, self.auth_manager, transfer_data, parent=self)
            dialog.transfer_saved.connect(self._load_data)
            dialog.exec()

    def _delete_transfer(self):
        transfer_data = self._get_selected_transfer_data()
        if transfer_data:
            if not self.auth_manager.user_has_permission(self.user_id, PERMISSION_MANAGE_TRANSFERS):
                QMessageBox.warning(self, "غير مصرح", "ليس لديك صلاحية لحذف التحويلات.")
                return

            # CORRECTED: Use dictionary-style access
            if transfer_data['status'] == 'Approved':
                QMessageBox.warning(self, "تحويل معتمد", "لا يمكن حذف التحويلات التي تم اعتمادها.")
                return

            confirm = QMessageBox.question(
                self,
                "تأكيد الحذف",
                f"هل أنت متأكد من حذف التحويل رقم {transfer_data['transfer_number'] or transfer_data['id']}؟",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if confirm == QMessageBox.StandardButton.Yes:
                success, message = self.manager.delete_transfer(transfer_data['id'])
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self._load_data()
                else:
                    error_message = self.manager.get_last_error()
                    QMessageBox.critical(self, "خطأ", f"فشل حذف التحويل: {error_message or message}")

    def _approve_transfer(self):
        transfer_data = self._get_selected_transfer_data()
        if transfer_data:
            if not self.auth_manager.user_has_permission(self.user_id, PERMISSION_MANAGE_TRANSFERS):
                QMessageBox.warning(self, "غير مصرح", "ليس لديك صلاحية لاعتماد التحويلات.")
                return
            
            # CORRECTED: Use dictionary-style access
            if transfer_data['status'] == 'Approved':
                QMessageBox.information(self, "معلومة", "هذا التحويل معتمد بالفعل.")
                return

            confirm = QMessageBox.question(
                self,
                "تأكيد الاعتماد",
                f"هل أنت متأكد من اعتماد التحويل رقم {transfer_data['transfer_number'] or transfer_data['id']}؟ سيؤدي هذا إلى إنشاء قيود محاسبية.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if confirm == QMessageBox.StandardButton.Yes:
                # استدعاء الدالة الصحيحة التي تحتوي على منطق إنشاء القيد المحاسبي
                success, message = self.manager.approve_transfer(
                    transfer_id=transfer_data['id'],
                    user_id=self.user_id
                )
                
                if success:
                    QMessageBox.information(self, "نجاح", message) # الرسالة الآن ستأتي من الدالة الصحيحة
                    self._load_data()
                else:
                    error_message = self.manager.get_last_error()
                    QMessageBox.critical(self, "خطأ", f"فشل اعتماد التحويل: {error_message or message}")

    def _view_transfer_details(self):
        transfer_data = self._get_selected_transfer_data()
        if transfer_data:
            if not self.auth_manager.user_has_permission(self.user_id, PERMISSION_VIEW_TRANSFERS):
                QMessageBox.warning(self, "غير مصرح", "ليس لديك صلاحية لعرض تفاصيل التحويلات.")
                return
            
            # CORRECTED: Use dictionary-style access and pre-fetched data
            status_map = {'Pending': 'معلق', 'Approved': 'معتمد', 'Cancelled': 'ملغي'}
            display_status = status_map.get(transfer_data['status'], transfer_data['status'])
            
            created_by_name = self.accounting_data.get_user_full_name(transfer_data['created_by_user_id'])
            updated_by_name = self.accounting_data.get_user_full_name(transfer_data['last_modified_by']) if transfer_data['last_modified_by'] else 'N/A'
            currency_symbol = self.manager.get_currency_symbol_by_id(transfer_data['currency_id']) or ''
            
            details_text = f"""
            <b>تفاصيل التحويل:</b><br><br>
            <b>ID:</b> {transfer_data['id']}<br>
            <b>تاريخ التحويل:</b> {transfer_data['transfer_date']}<br>
            <b>رقم التحويل:</b> {transfer_data['transfer_number'] or 'N/A'}<br>
            <b>من حساب:</b> {transfer_data['from_account_name']}<br>
            <b>إلى حساب:</b> {transfer_data['to_account_name']}<br>
            <b>المبلغ:</b> {transfer_data['amount']:,.2f} {currency_symbol}<br>
            <b>رسوم التحويل:</b> {transfer_data['transfer_fee']:,.2f}<br>
            <b>الحالة:</b> {display_status}<br>
            <b>الوصف:</b> {transfer_data['description'] or 'N/A'}<br>
            <b>تم الإنشاء بواسطة:</b> {created_by_name}<br>
            <b>تاريخ الإنشاء:</b> {transfer_data['created_at']}<br>
            <b>تم التحديث بواسطة:</b> {updated_by_name}<br>
            <b>تاريخ التحديث:</b> {transfer_data['last_modified_at'] or 'N/A'}
            """
            QMessageBox.information(self, "تفاصيل التحويل", details_text)


    def _on_table_double_clicked(self, index):
        if index.isValid():
            if self.auth_manager.user_has_permission(self.user_id, PERMISSION_MANAGE_TRANSFERS):
                self._edit_transfer()
            elif self.auth_manager.user_has_permission(self.user_id, PERMISSION_VIEW_TRANSFERS):
                self._view_transfer_details()

# --- كود الاختبار المباشر ---
if __name__ == "__main__":
    import os
    # ... (Test code remains unchanged)
    current_file_dir = os.path.dirname(os.path.abspath(__file__))
    project_root_dir = os.path.abspath(os.path.join(current_file_dir, '..', '..'))
    if project_root_dir not in sys.path:
        sys.path.insert(0, project_root_dir)
        print(f"Added to sys.path: {project_root_dir}")

    # This part is simplified, assuming the DB exists.
    # from core.database_setup_updated import DATABASE_NAME, setup_database
    # if not os.path.exists(DATABASE_NAME):
    #     print(f"Database not found at {DATABASE_NAME}. Running setup...")
    #     setup_database()
    # else:
    #     print(f"Database found at {DATABASE_NAME}.")
    
    app = QApplication(sys.argv)

    auth_manager_instance = AuthManager()
    test_user_id = 1 
    # Mock login for testing purposes
    SessionManager.login(user_id=test_user_id, username="admin_test", full_name="Test Administrator", 
                         roles_details=[{"role_name": "Admin", "permissions": [
                             PERMISSION_VIEW_TRANSFERS, 
                             PERMISSION_MANAGE_TRANSFERS
                         ]}])

    cash_manager_for_test = CashBankManager()
    accounts = cash_manager_for_test.get_bank_and_cash_accounts()
    currencies = cash_manager_for_test.get_currencies()

    if not accounts:
        QMessageBox.critical(None, "لا توجد حسابات", "الرجاء التأكد من وجود حسابات بنكية/نقدية في قاعدة البيانات.")
        sys.exit(1)
    if not currencies:
        QMessageBox.critical(None, "لا توجد عملات", "الرجاء التأكد من وجود عملات في قاعدة البيانات.")
        sys.exit(1)

    main_widget = TransfersManagementWidget(auth_manager=auth_manager_instance)
    main_widget.show()

    sys.exit(app.exec())