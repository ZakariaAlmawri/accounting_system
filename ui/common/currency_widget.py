# accounting_system/ui/common/currency_widget.py
import sys
import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QMessageBox, QGroupBox, QFormLayout,
    QCheckBox, QDoubleSpinBox, QDialog, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QApplication, QToolBar
)
from PyQt6.QtCore import Qt, QModelIndex, QSize
from PyQt6.QtGui import QIcon, QAction
from modules.common.currency_manager import CurrencyManager
from core.session_manager import SessionManager
# from .currency_dialog import CurrencyDialog # استيراد النافذة المنبثقة (موجودة في نفس الملف أدناه)

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller. """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class CurrencyDialog(QDialog):
    """نافذة منبثقة لإضافة أو تعديل العملات."""

    def __init__(self, currency_manager, user_id, parent_widget, currency_id=None, parent=None):
        super().__init__(parent)
        self.currency_manager = currency_manager
        self.user_id = user_id
        self.parent_widget = parent_widget # CurrencyWidget instance
        self.current_currency_id = currency_id
        self.is_new_currency = (currency_id is None)

        self.setModal(True)
        self._init_ui()

        if self.is_new_currency:
            self.setWindowTitle("إضافة عملة جديدة")
            self.save_button.setText("حفظ العملة")
            self.exchange_rate_input.setValue(1.0)
            self.is_base_checkbox.setChecked(False)
            self._set_form_fields_enabled(True) # تمكين الحقول للعملة الجديدة
        else:
            self.setWindowTitle("تعديل العملة")
            self.save_button.setText("تحديث العملة")
            self._load_data_for_editing()

    def _init_ui(self):
        dialog_layout = QVBoxLayout(self)
        dialog_layout.setContentsMargins(15, 15, 15, 15)
        dialog_layout.setSpacing(10)

        self.form_group = QGroupBox("بيانات العملة")
        self.form_group.setObjectName("currencyFormGroup")
        form_content_layout = QFormLayout(self.form_group)
        form_content_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form_content_layout.setFormAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        form_content_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form_content_layout.setHorizontalSpacing(15)
        form_content_layout.setVerticalSpacing(10)

        self.code_input = QLineEdit(); self.code_input.setMaxLength(3)
        self.code_input.setObjectName("currencyCodeInput")
        form_content_layout.addRow("كود العملة*:", self.code_input)

        self.name_input = QLineEdit()
        self.name_input.setObjectName("currencyNameInput")
        form_content_layout.addRow("اسم العملة*:", self.name_input)

        self.symbol_input = QLineEdit(); self.symbol_input.setMaxLength(5)
        self.symbol_input.setObjectName("currencySymbolInput")
        form_content_layout.addRow("الرمز:", self.symbol_input)

        self.exchange_rate_input = QDoubleSpinBox()
        self.exchange_rate_input.setRange(0.000001, 999999.999999)
        self.exchange_rate_input.setDecimals(6)
        self.exchange_rate_input.setObjectName("currencyExchangeRateInput")
        form_content_layout.addRow("سعر الصرف (مقابل الأساسية)*:", self.exchange_rate_input)

        self.is_base_checkbox = QCheckBox("العملة الأساسية؟")
        self.is_base_checkbox.setObjectName("currencyIsBaseCheckbox")
        form_content_layout.addRow("", self.is_base_checkbox)
        
        self.is_base_checkbox.stateChanged.connect(self._on_is_base_changed)

        dialog_layout.addWidget(self.form_group)

        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(10)
        
        self.save_button = QPushButton()
        self.save_button.setObjectName("saveCurrencyButtonDialog")
        self.save_button.clicked.connect(self._save_currency_triggered)

        self.cancel_button = QPushButton("إلغاء")
        self.cancel_button.setObjectName("cancelCurrencyButtonDialog")
        self.cancel_button.clicked.connect(self.reject)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.save_button)
        buttons_layout.addWidget(self.cancel_button)
        
        dialog_layout.addLayout(buttons_layout)
        self.setMinimumWidth(450)

    def _on_is_base_changed(self, state):
        if self.is_base_checkbox.isChecked():
            self.exchange_rate_input.setValue(1.0)
            self.exchange_rate_input.setEnabled(False)
        else:
            can_manage = SessionManager.has_permission(CurrencyWidget.PERMISSION_MANAGE)
            self.exchange_rate_input.setEnabled(can_manage)

    def _set_form_fields_enabled(self, enabled: bool, is_editing_base_currency: bool = False):
        can_manage = SessionManager.has_permission(CurrencyWidget.PERMISSION_MANAGE)
        is_editable_general = enabled and can_manage

        self.code_input.setEnabled(is_editable_general and not is_editing_base_currency)
        self.name_input.setEnabled(is_editable_general and not is_editing_base_currency)
        self.symbol_input.setEnabled(is_editable_general and not is_editing_base_currency)
        
        if is_editing_base_currency:
            self.exchange_rate_input.setValue(1.0)
            self.exchange_rate_input.setEnabled(False)
            self.is_base_checkbox.setEnabled(False)
        else:
            self.exchange_rate_input.setEnabled(is_editable_general and not self.is_base_checkbox.isChecked())
            self.is_base_checkbox.setEnabled(is_editable_general)
        
        if self.is_base_checkbox.isChecked():
            self.exchange_rate_input.setValue(1.0)
            self.exchange_rate_input.setEnabled(False)

    def _load_data_for_editing(self):
        try:
            currency_details = self.currency_manager.get_currency_by_id(self.current_currency_id)
            if not currency_details:
                QMessageBox.critical(self, "خطأ", f"لم يتم العثور على تفاصيل العملة بالمعرّف {self.current_currency_id}.")
                self.reject()
                return

            self.code_input.setText(currency_details['currency_code'])
            self.name_input.setText(currency_details['currency_name'])
            self.symbol_input.setText(currency_details['symbol'])
            self.exchange_rate_input.setValue(currency_details['exchange_rate'])
            is_base = bool(currency_details['is_base_currency'])
            self.is_base_checkbox.setChecked(is_base)

            self._set_form_fields_enabled(True, is_editing_base_currency=is_base)
        except Exception as e:
            print(f"Error loading currency details into dialog: {e}")
            QMessageBox.critical(self, "خطأ تحميل", f"حدث خطأ أثناء تحميل تفاصيل العملة للتعديل: {e}")
            self.reject()

    def _save_currency_triggered(self):
        if not SessionManager.has_permission(CurrencyWidget.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحفظ بيانات العملات.")
            return

        code = self.code_input.text().strip().upper()
        name = self.name_input.text().strip()
        symbol = self.symbol_input.text().strip()
        exchange_rate = self.exchange_rate_input.value()
        is_base = self.is_base_checkbox.isChecked()

        if not code or not name:
            QMessageBox.warning(self, "بيانات ناقصة", "كود العملة واسم العملة مطلوبان.")
            return
        
        if exchange_rate <= 0:
            QMessageBox.warning(self, "بيانات غير صالحة", "سعر الصرف يجب أن يكون أكبر من صفر.")
            self.exchange_rate_input.setFocus()
            return
            
        if is_base and exchange_rate != 1.0:
            QMessageBox.warning(self, "تناقض البيانات", "سعر صرف العملة الأساسية يجب أن يكون 1.")
            self.exchange_rate_input.setValue(1.0)
            return

        try:
            if self.is_new_currency:
                currency_id, message = self.currency_manager.add_currency(
                    code, name, symbol if symbol else None, exchange_rate, 1 if is_base else 0
                )
                if currency_id:
                    QMessageBox.information(self, "نجاح", message)
                    self.accept()
                else:
                    QMessageBox.critical(self, "فشل الحفظ", message)
            else:
                success, message = self.currency_manager.update_currency(
                    self.current_currency_id, code, name, symbol if symbol else None, exchange_rate, 1 if is_base else 0
                )
                if success:
                    QMessageBox.information(self, "نجاح", message)
                    self.accept()
                else:
                    QMessageBox.critical(self, "فشل التحديث", message)
        except Exception as e:
            print(f"Error saving currency from dialog: {e}")
            QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حفظ بيانات العملة: {e}")

class CurrencyWidget(QWidget):
    PERMISSION_VIEW = "settings.currencies.view"
    PERMISSION_MANAGE = "settings.currencies.manage"
   
    def __init__(self, parent=None):
        super().__init__(parent)
     
        self.user_id = SessionManager.get_current_user_id()
        if self.user_id is None:
             QMessageBox.critical(self, "خطأ المستخدم", "لا يوجد مستخدم مسجل. الرجاء تسجيل الدخول أولاً.")
             return

        self.currency_manager = CurrencyManager()
        self.init_ui()
        self._apply_permissions()
        if SessionManager.has_permission(self.PERMISSION_VIEW):
            self.load_currencies_data()

        self.setMinimumSize(800, 400)
        self.setWindowTitle("إدارة العملات")

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)

        # --- شريط الأدوات ---
        self.toolbar = QToolBar("إجراءات العملات")
        self.toolbar.setIconSize(QSize(24, 24))
        main_layout.addWidget(self.toolbar)

        self.add_action = QAction(QIcon.fromTheme("list-add", QIcon(resource_path("assets/icons/add.png"))), "إضافة عملة جديدة", self)
        self.add_action.triggered.connect(self.open_add_currency_dialog)
        self.toolbar.addAction(self.add_action)

        self.edit_action = QAction(QIcon.fromTheme("document-edit", QIcon(resource_path("assets/icons/edit.png"))), "تعديل العملة المحددة", self)
        self.edit_action.triggered.connect(self.open_edit_currency_dialog)
        self.edit_action.setEnabled(False)
        self.toolbar.addAction(self.edit_action)

        self.delete_action = QAction(QIcon.fromTheme("edit-delete", QIcon(resource_path("assets/icons/delete.png"))), "حذف العملة المحددة", self)
        self.delete_action.triggered.connect(self.delete_selected_currency)
        self.delete_action.setEnabled(False)
        self.toolbar.addAction(self.delete_action)

        self.toolbar.addSeparator()

        self.refresh_action = QAction(QIcon.fromTheme("view-refresh", QIcon(resource_path("assets/icons/refresh.png"))), "تحديث القائمة", self)
        self.refresh_action.triggered.connect(self.load_currencies_data)
        self.toolbar.addAction(self.refresh_action)
        
        # --- Table View ---
        self.currencies_table = QTableWidget()
        self.currencies_table.setObjectName("currenciesTable")
        self.currencies_table.setColumnCount(6)
        self.currencies_table.setHorizontalHeaderLabels(["ID", "الكود", "اسم العملة", "الرمز", "سعر الصرف", "أساسية؟"])
        self.currencies_table.setColumnHidden(0, True)
        self.currencies_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.currencies_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.currencies_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.currencies_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.currencies_table.setAlternatingRowColors(True)

        self.currencies_table.doubleClicked.connect(self.handle_table_double_click)
        self.currencies_table.itemSelectionChanged.connect(self._update_toolbar_buttons_state)
        
        main_layout.addWidget(self.currencies_table, 1)

    def _apply_permissions(self):
        can_view = SessionManager.has_permission(self.PERMISSION_VIEW)
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        
        self.add_action.setEnabled(can_manage)
        self.edit_action.setVisible(can_manage)
        self.delete_action.setVisible(can_manage)
        
        self.currencies_table.setEnabled(can_view)
        self.refresh_action.setEnabled(can_view)

        if not can_view:
            self.currencies_table.setRowCount(0)
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لعرض العملات.")
        
        self._update_toolbar_buttons_state()

    def _update_toolbar_buttons_state(self):
        can_manage = SessionManager.has_permission(self.PERMISSION_MANAGE)
        has_selection = len(self.currencies_table.selectedItems()) > 0

        self.edit_action.setEnabled(can_manage and has_selection)
        self.delete_action.setEnabled(can_manage and has_selection)

    def load_currencies_data(self):
        if not SessionManager.has_permission(self.PERMISSION_VIEW):
            self.currencies_table.setRowCount(0)
            return

        self.currencies_table.setRowCount(0)
        self.currencies_table.setSortingEnabled(False)
        try:
            currencies_data = self.currency_manager.get_all_currencies()
            if currencies_data:
                for row_idx, currency in enumerate(currencies_data):
                    self.currencies_table.insertRow(row_idx)
                    self.currencies_table.setItem(row_idx, 0, QTableWidgetItem(str(currency['id'])))
                    self.currencies_table.setItem(row_idx, 1, QTableWidgetItem(currency['currency_code']))
                    self.currencies_table.setItem(row_idx, 2, QTableWidgetItem(currency['currency_name']))
                    self.currencies_table.setItem(row_idx, 3, QTableWidgetItem(currency['symbol']))
                    exchange_rate_item = QTableWidgetItem(f"{currency['exchange_rate']:.6f}")
                    exchange_rate_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.currencies_table.setItem(row_idx, 4, exchange_rate_item)
                    is_base_item = QTableWidgetItem("نعم" if currency['is_base_currency'] else "لا")
                    is_base_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.currencies_table.setItem(row_idx, 5, is_base_item)
        except Exception as e:
            print(f"Error loading currencies table: {e}")
            QMessageBox.critical(self, "خطأ", f"فشل في تحميل قائمة العملات: {e}")
        finally:
            self.currencies_table.setSortingEnabled(True)
            self._update_toolbar_buttons_state()

    def open_add_currency_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لإضافة عملة جديدة.")
            return
        if self.user_id is None: return

        dialog = CurrencyDialog(currency_manager=self.currency_manager,
                                user_id=self.user_id,
                                parent_widget=self,
                                currency_id=None,
                                parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_currencies_data()

    def handle_table_double_click(self, model_index: QModelIndex):
        if not model_index.isValid():
            return
        if SessionManager.has_permission(self.PERMISSION_MANAGE):
            self.open_edit_currency_dialog()
        elif SessionManager.has_permission(self.PERMISSION_VIEW):
            QMessageBox.information(self, "معلومات", "ليس لديك صلاحية لتعديل هذه العملة. يمكنك فقط عرضها.")

    def open_edit_currency_dialog(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لتعديل العملات.")
            return

        selected_items = self.currencies_table.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "لم يتم التحديد", "الرجاء تحديد عملة من القائمة لتعديلها.")
            return
        
        selected_row = selected_items[0].row()
        currency_id_item = self.currencies_table.item(selected_row, 0)
        if not currency_id_item or not currency_id_item.text():
            QMessageBox.critical(self, "خطأ", "لا يمكن الحصول على معرّف العملة المحددة.")
            return
            
        try:
            currency_id_to_edit = int(currency_id_item.text())
        except ValueError:
            QMessageBox.critical(self, "خطأ", "معرّف العملة المحدد غير صالح.")
            return
            
        if self.user_id is None: return

        dialog = CurrencyDialog(currency_manager=self.currency_manager,
                                user_id=self.user_id,
                                parent_widget=self,
                                currency_id=currency_id_to_edit,
                                parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_currencies_data()

    def delete_selected_currency(self):
        if not SessionManager.has_permission(self.PERMISSION_MANAGE):
            QMessageBox.warning(self, "صلاحية مرفوضة", "ليس لديك الصلاحية لحذف العملات.")
            return

        selected_items = self.currencies_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "لم يتم اختيار عملة", "الرجاء اختيار عملة من القائمة لحذفها.")
            return

        selected_row = selected_items[0].row()
        currency_id_item = self.currencies_table.item(selected_row, 0)
        currency_name_item = self.currencies_table.item(selected_row, 2)
        is_base_item = self.currencies_table.item(selected_row, 5)

        if not currency_id_item or not currency_id_item.text():
             QMessageBox.warning(self, "خطأ", "لا يمكن قراءة معرّف العملة المحدد.")
             return
        
        try:
            currency_id = int(currency_id_item.text())
        except ValueError:
            QMessageBox.critical(self, "خطأ", "معرّف العملة المحدد غير صالح.")
            return

        currency_name = currency_name_item.text() if currency_name_item else "N/A"
        is_base_currency = (is_base_item.text() == "نعم") if is_base_item else False

        if is_base_currency:
            QMessageBox.warning(self, "لا يمكن الحذف", "لا يمكن حذف العملة الأساسية للنظام.")
            return

        confirm_message = f"هل أنت متأكد من رغبتك في حذف العملة '{currency_name}' (ID: {currency_id})؟\n" \
                          "ملاحظة: لا يمكن حذف العملة إذا كانت مستخدمة في سجلات أخرى."
        reply = QMessageBox.question(self, "تأكيد حذف العملة", confirm_message,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)

        if reply == QMessageBox.StandardButton.Yes:
            try:
                 success, message = self.currency_manager.delete_currency(currency_id)
                 if success:
                     QMessageBox.information(self, "نجاح", message)
                     self.load_currencies_data()
                 else:
                     QMessageBox.critical(self, "فشل في الحذف", message)
            except Exception as e:
                 print(f"Error deleting currency: {e}")
                 QMessageBox.critical(self, "خطأ", f"حدث خطأ غير متوقع أثناء حذف العملة: {e}")
        
        self._update_toolbar_buttons_state()

