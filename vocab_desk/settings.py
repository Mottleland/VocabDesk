from copy import deepcopy
from time import monotonic

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import QLineEdit, QSpinBox, QWidget

from . import styles as ui
from . import translation as tr
from .styles import button, label, layout
from .translator import TranslationError


class ConnectionTest(QThread):
    result = Signal(str)

    def __init__(self, service, key):
        super().__init__()
        self.service = service
        self.key = key

    def run(self):
        start = monotonic()
        try:
            self.service.translate("hello", "en", self.key)
            name = self.service.name
            if self.service.engine == "llm":
                name += " / " + self.service.profiles[self.service.provider].model
            message = f"连接成功 · {name}"
        except TranslationError as exc:
            message = str(exc)
        except Exception:
            message = "连接失败，请检查翻译设置"
        finally:
            self.key = None
        self.result.emit(f"{message} · {monotonic() - start:.2f} 秒")


class SettingsDialog(ui.Dialog):
    def __init__(self, owner):
        super().__init__(owner, "全局设置")
        self.owner = owner
        self.draft = deepcopy(owner.detail.service)
        self.active = None
        self.pending = {}
        self.saved_accounts = set()
        self.setFixedWidth(392)
        self.box.setSpacing(8)
        self.box.addWidget(label("翻译服务", "brand"))
        self.box.addWidget(label("对全部语言和单词本生效", "muted"))
        self.inputs = QWidget()
        self.inputs.setObjectName("page")
        form = layout(self.inputs, gap=8)
        self.box.addWidget(self.inputs)

        def row(box, title, field):
            line = layout(horizontal=True, gap=6)
            caption = label(title, "muted")
            caption.setFixedWidth(80)
            line.addWidget(caption)
            line.addWidget(field, 1)
            box.addLayout(line)
            return line

        self.engine = ui.Selector()
        self.engine.addItem("MyMemory", "mymemory")
        self.engine.addItem("大模型 API", "llm")
        row(form, "翻译引擎", self.engine)
        self.memory = label("无需密钥。查询时仅发送当前词条和语言对。", "muted")
        self.memory.setWordWrap(True)
        form.addWidget(self.memory)
        self.ai = QWidget()
        self.ai.setObjectName("page")
        form.addWidget(self.ai)
        ai = layout(self.ai, gap=6)
        self.provider = ui.Selector()
        for name, preset in tr.PRESETS.items():
            if name != "qwen-bj":
                self.provider.addItem("阿里云百炼 Qwen" if name == "qwen-sg" else preset.name, name)
        row(ai, "服务商", self.provider)
        self.region_box = QWidget()
        self.region_box.setObjectName("page")
        ai.addWidget(self.region_box)
        region = layout(self.region_box, gap=4)
        self.region = ui.Selector()
        self.region.addItem("新加坡", "qwen-sg")
        self.region.addItem("北京", "qwen-bj")
        row(region, "地域", self.region)
        region.addWidget(label("请使用对应地域的 API Key。", "muted"))
        self.key = QLineEdit(placeholderText="输入 API Key")
        self.key.setEchoMode(QLineEdit.Password)
        keys = row(ai, "API Key", self.key)
        self.show_key = button("显示", self.toggle_key, "quiet")
        self.remove = button("删除", self.delete_key, "danger")
        keys.addWidget(self.show_key)
        keys.addWidget(self.remove)
        self.advanced = button("高级设置", role="quiet", symbol="down")
        self.advanced.setCheckable(True)
        ai.addWidget(self.advanced)
        self.more = QWidget()
        self.more.setObjectName("page")
        details = layout(self.more, gap=6)
        ai.addWidget(self.more)
        self.base = QLineEdit(placeholderText="https://…/v1")
        self.model = QLineEdit(placeholderText="服务商提供的模型 ID")
        row(details, "Base URL", self.base)
        row(details, "Model ID", self.model)
        self.timeout = QSpinBox()
        self.timeout.setRange(1, 180)
        self.timeout.setSuffix(" 秒")
        self.tokens = QSpinBox()
        self.tokens.setRange(1, 8192)
        limits = layout(horizontal=True, gap=6)
        for title, field in (("超时", self.timeout), ("每词 Token", self.tokens)):
            field.setButtonSymbols(QSpinBox.NoButtons)
            limits.addWidget(label(title, "muted"))
            limits.addWidget(field, 1)
        details.addLayout(limits)
        self.more.hide()
        self.status = label("", "muted")
        self.status.setWordWrap(True)
        self.box.addWidget(self.status)
        self.box.addWidget(label("测试连接会消耗一次所选服务的请求额度。", "muted"))
        actions = layout(horizontal=True)
        self.test = button("测试连接", self.test_connection, "soft")
        self.save = button("保存设置", self.save_settings, "primary")
        actions.addWidget(self.test)
        actions.addStretch()
        actions.addWidget(self.save)
        self.box.addLayout(actions)

        pid = self.draft.provider
        if pid not in tr.PRESETS:
            pid = "qwen-sg"
        self.provider.setCurrentIndex(self.provider.findData("qwen-sg" if pid.startswith("qwen-") else pid))
        self.region.setCurrentIndex(int(pid == "qwen-bj"))
        self.engine.setCurrentIndex(int(self.draft.engine == "llm"))
        self.engine.currentIndexChanged.connect(self.switch)
        self.provider.currentIndexChanged.connect(self.switch)
        self.region.currentIndexChanged.connect(self.switch)
        self.advanced.toggled.connect(self.expand)
        self.base.textChanged.connect(self.change_endpoint)
        self.switch()

    def fit(self):
        self.box.activate()
        self.resize(self.width(), self.minimumSizeHint().height())

    def expand(self, checked):
        self.more.setVisible(checked)
        self.advanced.setIcon(ui.icon("up" if checked else "down"))
        self.fit()

    def toggle_key(self):
        self.mask(self.key.echoMode() != QLineEdit.Password)

    def mask(self, hidden=True):
        self.key.setEchoMode(QLineEdit.Password if hidden else QLineEdit.Normal)
        self.show_key.setText("显示" if hidden else "隐藏")

    def remember(self):
        if self.active:
            values = {"base": self.base.text(), "model": self.model.text(),
                      "timeout": self.timeout.value(), "tokens": self.tokens.value()}
            self.draft.profiles[self.active] = tr.options_for({"profiles": {self.active: values}}, self.active)
            self.pending[self.account] = self.key.text().strip()

    def switch(self):
        self.remember()
        self.status.clear()
        self.draft.engine = self.engine.currentData()
        enabled = self.draft.engine == "llm"
        self.memory.setVisible(not enabled)
        self.ai.setVisible(enabled)
        self.active = None
        if enabled:
            qwen = self.provider.currentData() == "qwen-sg"
            self.region_box.setVisible(qwen)
            pid = self.region.currentData() if qwen else self.provider.currentData()
            self.draft.provider = pid
            options = self.draft.profiles[pid]
            self.base.setText(options.base)
            self.base.setCursorPosition(0)
            self.model.setText(options.model)
            self.timeout.setValue(options.timeout)
            self.tokens.setValue(options.tokens)
            self.active = pid
            self.account = tr.credential_id(pid, options.base)
            if pid == "custom":
                self.status.setText("请展开高级设置，填写兼容服务地址和模型。")
            self.read_key()
        self.fit()

    def read_key(self):
        self.mask()
        self.key.clear()
        try:
            saved = tr.credential("get", self.account)
            if saved:
                self.saved_accounts.add(self.account)
            self.key.setText(self.pending.get(self.account, saved))
            self.remove.setEnabled(bool(saved))
        except TranslationError as exc:
            self.remove.setEnabled(False)
            self.status.setText(str(exc))

    def change_endpoint(self):
        if not self.active:
            return
        previous = self.account
        self.remember()
        self.account = tr.credential_id(self.active, self.draft.profiles[self.active].base)
        if previous != self.account and previous in self.saved_accounts:
            self.mask()
            self.key.clear()
            self.remove.setEnabled(False)
            self.status.setText("接口地址已变化，请为新地址填写密钥。")
        if previous != self.account and self.account in self.pending:
            self.key.setText(self.pending[self.account])
        self.remove.setEnabled(self.account in self.saved_accounts)

    def delete_key(self):
        if not ui.prompt(self, "删除 API Key", "立即删除当前服务的已保存密钥？", "删除", danger=True):
            return
        try:
            tr.credential("delete", self.account)
        except TranslationError as exc:
            self.status.setText(str(exc))
            return
        self.pending.pop(self.account, None)
        self.saved_accounts.discard(self.account)
        self.key.clear()
        self.remove.setEnabled(False)
        self.status.setText("已删除密钥。重新填写前该服务不可用。")

    def validate(self):
        self.remember()
        if self.active:
            options = self.draft.profiles[self.active]
            options.validate()
            key = self.pending[self.account]
            tr.validate_key(key, options)
            return key
        return None

    def save_settings(self):
        try:
            key = self.validate()
            service = deepcopy(self.owner.detail.service)
            service.engine = self.draft.engine
            service.provider = self.draft.provider
            if self.active:
                service.profiles[self.active] = self.draft.profiles[self.active]
                service.public_config()
                if tr.credential("get", self.account) != key:
                    tr.credential("set", self.account, key)
            self.owner.apply_translation(service)
        except TranslationError as exc:
            self.status.setText(str(exc))
            return
        except OSError:
            self.status.setText("设置写入失败，请检查用户目录权限")
            return
        self.accept()

    def test_connection(self):
        try:
            key = self.validate()
        except TranslationError as exc:
            self.status.setText(str(exc))
            return
        self.inputs.setEnabled(False)
        self.test.setEnabled(False)
        self.save.setEnabled(False)
        self.status.setText("正在测试连接……")
        worker = ConnectionTest(deepcopy(self.draft), key)
        self.owner.detail.workers.add(worker)
        worker.finished.connect(self.owner.detail.cleanup, Qt.QueuedConnection)
        worker.result.connect(self.test_finished, Qt.QueuedConnection)
        worker.start()

    def test_finished(self, message):
        self.inputs.setEnabled(True)
        self.save.setEnabled(True)
        self.test.setEnabled(True)
        self.status.setText(message)
        self.fit()
