import sys
from functools import partial

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from . import keystore
from . import settings as settings_store
from .engines import Engines
from .languages import LANGUAGES
from .overlay import RegionSelector, SoundSubtitleWindow, SubtitleWindow
from .pipeline import AudioWorker, Worker
from .winapi import Hotkeys

_NOTICE = (
    "번역: Meta NLLB-200 (CC-BY-NC 4.0, 비상업용) · 글자 인식: PaddleOCR 모델 · "
    "음성 인식: OpenAI Whisper (MIT) · 화면: Qt (LGPL)"
)


class _WorkerSignals(QObject):
    status = Signal(int, str)
    subtitle = Signal(int, str)
    error = Signal(int, str)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("게임 화면 번역")
        self._settings = settings_store.load()
        self._engines = Engines()
        self._worker = None
        # 멈춘 작업의 늦은 결과를 버리기 위한 번호.
        self._generation = 0
        self._selectors = []
        self._resume_after_selection = False
        self._overlay = SubtitleWindow()
        self._sound_worker = None
        self._sound_generation = 0
        self._sound_overlay = SoundSubtitleWindow()

        self._signals = _WorkerSignals()
        self._signals.status.connect(self._show_status)
        self._signals.subtitle.connect(self._show_subtitle)
        self._signals.error.connect(self._show_error)
        self._sound_signals = _WorkerSignals()
        self._sound_signals.status.connect(self._show_sound_status)
        self._sound_signals.subtitle.connect(self._show_sound_subtitle)
        self._sound_signals.error.connect(self._show_sound_error)

        self._language_box = QComboBox()
        for language in LANGUAGES.values():
            self._language_box.addItem(language.label, language.key)
        self._language_box.setCurrentIndex(self._language_box.findData(self._settings.language))
        self._language_box.currentIndexChanged.connect(self._change_language)

        self._engine_box = QComboBox()
        self._engine_box.addItem("NLLB-200 (무료, 내 PC에서 번역)", "nllb")
        self._engine_box.addItem("파파고 (유료, 내 API 키)", "papago")
        self._engine_box.setCurrentIndex(self._engine_box.findData(self._settings.engine))
        self._engine_box.currentIndexChanged.connect(self._change_engine)

        self._client_id = QLineEdit()
        self._client_secret = QLineEdit()
        self._client_secret.setEchoMode(QLineEdit.Password)
        save_button = QPushButton("키 저장")
        save_button.clicked.connect(self._save_keys)
        delete_button = QPushButton("키 삭제")
        delete_button.clicked.connect(self._delete_keys)
        key_buttons = QHBoxLayout()
        key_buttons.addWidget(save_button)
        key_buttons.addWidget(delete_button)
        self._key_status = QLabel()
        self._key_status.setWordWrap(True)
        self._key_panel = QWidget()
        key_form = QFormLayout(self._key_panel)
        key_form.setContentsMargins(0, 0, 0, 0)
        key_form.addRow("Client ID", self._client_id)
        key_form.addRow("Client Secret", self._client_secret)
        key_form.addRow(key_buttons)
        key_form.addRow(self._key_status)
        self._refresh_key_panel()

        region_button = QPushButton("번역 영역 선택  (Ctrl+Alt+R)")
        region_button.clicked.connect(self.select_region)
        self._toggle_button = QPushButton()
        self._toggle_button.clicked.connect(self.toggle)
        self._status = QLabel("영역을 선택한 뒤 시작을 누르세요.")
        self._status.setTextFormat(Qt.PlainText)
        self._status.setWordWrap(True)
        self._sound_button = QPushButton()
        self._sound_button.clicked.connect(self.toggle_sound)
        self._sound_status = QLabel("게임 소리(스피커로 나가는 모든 소리)를 번역합니다.")
        self._sound_status.setTextFormat(Qt.PlainText)
        self._sound_status.setWordWrap(True)
        notice = QLabel(_NOTICE + "\n게임은 '창 모드' 또는 '테두리 없는 창 모드'로 실행하세요.")
        notice.setWordWrap(True)
        notice.setStyleSheet("color: gray; font-size: 8pt;")

        form = QFormLayout()
        form.addRow("게임 언어", self._language_box)
        form.addRow("번역 방식", self._engine_box)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._key_panel)
        for widget in (region_button, self._toggle_button, self._status,
                       self._sound_button, self._sound_status, notice):
            layout.addWidget(widget)
        self.setMinimumWidth(360)
        self._refresh_toggle()
        self._refresh_sound_toggle()

        self._hotkeys = Hotkeys(QApplication.instance())
        registered = [
            self._hotkeys.register("P", self.toggle),
            self._hotkeys.register("R", self.select_region),
            self._hotkeys.register("S", self.toggle_sound),
        ]
        if not all(registered):
            self._status.setText("일부 단축키를 다른 프로그램이 쓰고 있어 버튼을 사용해 주세요.")

    def _refresh_toggle(self):
        self._toggle_button.setText(
            ("정지" if self._worker else "시작") + "  (Ctrl+Alt+P)"
        )

    def toggle(self):
        if self._selectors:
            return
        if self._worker:
            self.stop()
            self._status.setText("정지했습니다.")
        else:
            self.start()

    def start(self):
        self.stop()
        if self._settings.region is None:
            self._status.setText("먼저 번역 영역을 선택해 주세요.")
            return
        generation = self._generation
        self._worker = Worker(
            self._settings.region,
            LANGUAGES[self._settings.language],
            partial(self._engines.prepare, engine=self._settings.engine),
            lambda message: self._signals.status.emit(generation, message),
            lambda text: self._signals.subtitle.emit(generation, text),
            lambda message: self._signals.error.emit(generation, message),
            # 타자 효과의 미완성 문장까지 과금되지 않게 유료 엔진은 잠시 기다린다.
            hold=2.2 if self._settings.engine == "papago" else 0.0,
        )
        self._worker.start()
        self._refresh_toggle()

    def stop(self):
        self._generation += 1
        if self._worker:
            self._worker.stop()
            self._worker = None
        self._overlay.hide()
        self._refresh_toggle()

    def _show_status(self, generation, message):
        if generation == self._generation:
            self._status.setText(message)

    def _show_subtitle(self, generation, text):
        if generation != self._generation:
            return
        if not self._overlay.show_text(text, self._settings.region):
            self._status.setText("자막을 둘 자리가 없습니다. 영역을 더 작게 선택해 주세요.")

    def _show_error(self, generation, message):
        if generation == self._generation:
            self.stop()
            self._status.setText("오류: " + message)

    def _refresh_sound_toggle(self):
        self._sound_button.setText(
            ("소리 번역 정지" if self._sound_worker else "소리 번역 시작") + "  (Ctrl+Alt+S)"
        )

    def toggle_sound(self):
        if self._sound_worker:
            self.stop_sound()
            self._sound_status.setText("소리 번역을 정지했습니다.")
        else:
            self.start_sound()

    def start_sound(self):
        self.stop_sound()
        generation = self._sound_generation
        signals = self._sound_signals
        self._sound_worker = AudioWorker(
            LANGUAGES[self._settings.language],
            partial(self._engines.prepare_audio, engine=self._settings.engine),
            lambda message: signals.status.emit(generation, message),
            lambda text: signals.subtitle.emit(generation, text),
            lambda message: signals.error.emit(generation, message),
        )
        self._sound_worker.start()
        self._refresh_sound_toggle()

    def stop_sound(self):
        self._sound_generation += 1
        if self._sound_worker:
            self._sound_worker.stop()
            self._sound_worker = None
        self._sound_overlay.hide()
        self._refresh_sound_toggle()

    def _show_sound_status(self, generation, message):
        if generation != self._sound_generation:
            return
        if self._settings.engine == "papago" and message.startswith("듣는 중"):
            message += "\n인식한 말(음성 채팅 포함)이 네이버로 전송됩니다."
        self._sound_status.setText(message)

    def _show_sound_subtitle(self, generation, text):
        if generation != self._sound_generation:
            return
        avoid = self._overlay.geometry() if self._overlay.isVisible() else None
        region = self._settings.region if self._worker else None
        if not self._sound_overlay.show_text(text, region, avoid):
            self._sound_status.setText("이 PC에서는 화면 번역과 함께 쓸 수 없습니다.")

    def _show_sound_error(self, generation, message):
        if generation == self._sound_generation:
            self.stop_sound()
            self._sound_status.setText("오류: " + message)

    def _refresh_key_panel(self, message=None):
        self._key_panel.setVisible(self._settings.engine == "papago")
        self._key_status.setText(message or (
            ("저장된 키가 있습니다." if keystore.load() else "네이버 클라우드의 Papago Translation 키를 입력하세요.")
            + " 읽은 글자와 소리에서 인식한 말(음성 채팅 포함)이 네이버로 전송되며, 글자 수에 따라 요금이 나옵니다."
        ))

    def _save_keys(self):
        client_id = self._client_id.text().strip()
        client_secret = self._client_secret.text().strip()
        if not (client_id + client_secret).isascii() or not client_id or not client_secret:
            self._refresh_key_panel("Client ID와 Client Secret을 모두 정확히 입력해 주세요.")
            return
        try:
            keystore.save(client_id, client_secret)
        except OSError:
            self._refresh_key_panel("키를 저장하지 못했습니다.")
            return
        self._client_id.clear()
        self._client_secret.clear()
        self._refresh_key_panel()
        self._restart_running()

    def _delete_keys(self):
        keystore.delete()
        self._refresh_key_panel()
        self._restart_running()

    def _change_engine(self):
        self._settings.engine = self._engine_box.currentData()
        settings_store.save(self._settings)
        self._refresh_key_panel()
        self.adjustSize()
        self._restart_running()

    def _change_language(self):
        self._settings.language = self._language_box.currentData()
        settings_store.save(self._settings)
        self._restart_running()

    def _restart_running(self):
        if self._worker:
            self.start()
        if self._sound_worker:
            self.start_sound()

    def select_region(self):
        if self._selectors:
            return
        self._resume_after_selection = self._worker is not None
        self.stop()
        for screen in QGuiApplication.screens():
            selector = RegionSelector(screen)
            selector.selected.connect(self._accept_region)
            selector.cancelled.connect(self._cancel_selection)
            selector.show()
            selector.activateWindow()
            self._selectors.append(selector)

    def _accept_region(self, region):
        self._close_selectors()
        self._settings.region = region
        settings_store.save(self._settings)
        self.start()

    def _cancel_selection(self):
        if not self._selectors:
            return
        self._close_selectors()
        if self._resume_after_selection:
            self.start()
        else:
            self._status.setText("영역 선택을 취소했습니다.")

    def _close_selectors(self):
        # close()가 다시 cancelled를 보내므로 목록을 먼저 비운다.
        selectors, self._selectors = self._selectors, []
        for selector in selectors:
            selector.close()
            selector.deleteLater()

    def closeEvent(self, event):
        workers = [worker for worker in (self._worker, self._sound_worker) if worker]
        self.stop()
        self.stop_sound()
        for worker in workers:
            worker.join(timeout=3)
        self._close_selectors()
        self._hotkeys.unregister_all()
        QApplication.quit()
        event.accept()


def main():
    application = QApplication(sys.argv)
    application.setQuitOnLastWindowClosed(False)
    window = MainWindow()
    window.show()
    return application.exec()
