"""설치본의 시작 파일. --self-test <결과 파일>은 빌드가 제대로 묶였는지 확인한다."""

import sys


def self_test(result_path):
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from gametrans.engines import Engines
    from gametrans.languages import LANGUAGES
    from gametrans.segmenter import silero_speech

    application = QApplication([])
    image = QImage(900, 90, QImage.Format_RGB888)
    image.fill(QColor("black"))
    painter = QPainter(image)
    painter.setPen(QColor("white"))
    painter.setFont(QFont("Arial", 24))
    painter.drawText(image.rect(), Qt.AlignCenter, "The bridge is broken.")
    painter.end()
    frame = np.frombuffer(image.constBits(), np.uint8).reshape(90, image.bytesPerLine())
    frame = frame[:, : 900 * 3].reshape(90, 900, 3)[:, :, ::-1].copy()

    engines = Engines()
    lines = []
    for key in ("en", "ru"):
        reader, translator = engines.prepare(LANGUAGES[key], lambda _: None, lambda: False)
        text = reader.read(frame)
        lines.append(f"{key} ocr: {text}")
        if key == "en":
            lines.append(f"translation: {translator.translate(text, LANGUAGES[key])}")
    transcriber, _ = engines.prepare_audio(LANGUAGES["en"], lambda _: None, lambda: False)
    silence = np.zeros(32000, dtype=np.float32)
    lines.append(f"vad: {silero_speech(silence)} speech: {transcriber.transcribe(silence, LANGUAGES['en'])!r}")
    lines.append("OK")
    with open(result_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    application.quit()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        try:
            self_test(sys.argv[2])
        except Exception:
            import traceback

            with open(sys.argv[2], "w", encoding="utf-8") as handle:
                handle.write(traceback.format_exc())
            sys.exit(1)
    else:
        from gametrans.app import main

        sys.exit(main())
