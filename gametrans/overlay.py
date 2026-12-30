from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from . import geometry
from .winapi import exclude_from_capture


def _screen_origin(screen):
    return screen.geometry().x(), screen.geometry().y()


def screen_of(region):
    """영역 왼쪽 위(물리 좌표)가 속한 화면."""
    for screen in QGuiApplication.screens():
        x, y, width, height = screen.geometry().getRect()
        scale = screen.devicePixelRatio()
        if x <= region.left < x + width * scale and y <= region.top < y + height * scale:
            return screen
    return QGuiApplication.primaryScreen()


class SubtitleWindow(QWidget):
    """게임 위에 뜨는 클릭 통과 자막. 화면 캡처에는 잡히지 않는다."""

    def __init__(self):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
            | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._label = QLabel()
        # 화면에서 읽은 글자가 HTML로 해석되지 않게 한다.
        self._label.setTextFormat(Qt.PlainText)
        self._label.setWordWrap(True)
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setStyleSheet(
            "color: white; background: rgba(0,0,0,190); border-radius: 8px;"
            "padding: 8px 14px; font: 600 18pt 'Malgun Gothic';"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._label)

    def show_text(self, text, region):
        """표시했으면 True. 자막이 다시 읽힐 위험이 있으면 띄우지 않고 False."""
        if not text:
            self.hide()
            return True
        screen = screen_of(region)
        region_rect = geometry.to_logical(
            _screen_origin(screen), screen.devicePixelRatio(), region
        )
        self._label.setText(text)
        width = min(max(region_rect[2], 480), screen.geometry().width())
        height = self._label.heightForWidth(width)
        x, y, width, overlaps = geometry.place_subtitle(
            region_rect, screen.geometry().getRect(), height
        )
        self.setGeometry(x, y, width, height)
        excluded = exclude_from_capture(self)
        if overlaps and not excluded:
            self.hide()
            return False
        self.show()
        self.raise_()
        return True


class SoundSubtitleWindow(SubtitleWindow):
    """소리 번역 자막. 화면 아래에 띄우고 잠시 뒤 숨긴다."""

    def __init__(self):
        super().__init__()
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    def show_text(self, text, region=None, avoid=None):
        """region은 화면 번역 영역, avoid는 화면 번역 자막이 차지한 자리."""
        screen = screen_of(region) if region else QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        self._label.setText(text)
        width = min(900, area.width())
        height = self._label.heightForWidth(width)
        frame = QRect(area.x() + (area.width() - width) // 2, area.bottom() - height - 40,
                      width, height)
        if avoid and frame.intersects(avoid):
            frame.moveBottom(avoid.top() - 8)
        self.setGeometry(frame)
        # 화면 번역이 이 자막을 다시 읽으면 안 된다.
        if not exclude_from_capture(self) and region:
            self.hide()
            return False
        self.show()
        self.raise_()
        self._hide_timer.start(min(5000 + 80 * len(text), 15000))
        return True


class RegionSelector(QWidget):
    """모니터마다 하나씩 띄워 드래그한 영역을 물리 좌표로 알려준다."""

    selected = Signal(object)
    cancelled = Signal()

    def __init__(self, screen):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self._screen = screen
        self._start = None
        self._end = None
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setCursor(Qt.CrossCursor)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())

    def closeEvent(self, event):
        self.cancelled.emit()
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 90))
        painter.setPen(QColor("white"))
        painter.drawText(
            self.rect(), Qt.AlignHCenter | Qt.AlignTop,
            "\n번역할 글자 영역을 드래그하세요 (취소: Esc)",
        )
        if self._start is not None:
            painter.setPen(QPen(QColor("#4da3ff"), 2))
            painter.drawRect(QRect(self._start, self._end).normalized())

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._start = self._end = event.position().toPoint()
        else:
            self.cancelled.emit()

    def mouseMoveEvent(self, event):
        if self._start is not None:
            self._end = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event):
        if self._start is None or event.button() != Qt.LeftButton:
            return
        rect = QRect(self._start, event.position().toPoint()).normalized() & self.rect()
        self._start = None
        if rect.width() < 40 or rect.height() < 16:
            self.update()
            return
        self.selected.emit(
            geometry.to_physical(
                _screen_origin(self._screen), self._screen.devicePixelRatio(), rect.getRect()
            )
        )

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.cancelled.emit()
