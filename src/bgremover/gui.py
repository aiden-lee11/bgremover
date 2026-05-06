from __future__ import annotations

import signal
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QRect, QRunnable, QSize, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QDragEnterEvent, QDropEvent, QFont
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from bgremover.core import SUPPORTED_INPUT_SUFFIXES, default_output_path, remove_background


class WorkerSignals(QObject):
    finished = Signal(str)
    failed = Signal(str)


class RemoveWorker(QRunnable):
    def __init__(self, input_path: Path, output_path: Path) -> None:
        super().__init__()
        self.input_path = input_path
        self.output_path = output_path
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            written_path = remove_background(self.input_path, self.output_path)
        except Exception as exc:
            self.signals.failed.emit(str(exc))
            return
        self.signals.finished.emit(str(written_path))


class DropZone(QFrame):
    file_dropped = Signal(Path)

    def __init__(self) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.setObjectName("dropZone")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(8)

        icon = QLabel("Drop image here")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setObjectName("dropTitle")

        subtitle = QLabel("Supports JPG, JPEG, and PNG")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setObjectName("dropSubtitle")

        layout.addStretch()
        layout.addWidget(icon)
        layout.addWidget(subtitle)
        layout.addStretch()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        urls = event.mimeData().urls()
        if self._first_supported_path(urls) is not None:
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        path = self._first_supported_path(event.mimeData().urls())
        if path is None:
            event.ignore()
            return
        event.acceptProposedAction()
        self.file_dropped.emit(path)

    def mousePressEvent(self, event) -> None:
        event.accept()

    @staticmethod
    def _first_supported_path(urls: list[QUrl]) -> Path | None:
        for url in urls:
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.suffix.lower() in SUPPORTED_INPUT_SUFFIXES:
                return path
        return None


class FlowLayout(QLayout):
    def __init__(self, parent: QWidget | None = None, spacing: int = 12) -> None:
        super().__init__(parent)
        self._items = []
        self.setSpacing(spacing)

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientations:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        x = rect.x()
        y = rect.y()
        line_height = 0
        spacing = self.spacing()

        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + spacing
            if line_height > 0 and next_x - spacing > rect.right() and x > rect.x():
                x = rect.x()
                y += line_height + spacing
                next_x = x + hint.width() + spacing
                line_height = 0

            if not test_only:
                item.setGeometry(QRect(x, y, hint.width(), hint.height()))

            x = next_x
            line_height = max(line_height, hint.height())

        return y - rect.y() + line_height


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.thread_pool = QThreadPool()
        self.selected_path: Path | None = None
        self.output_directory: Path | None = None
        self.output_path: Path | None = None
        self.is_processing = False

        self.setWindowTitle("Background Remover")
        self.resize(760, 460)
        self.setMinimumSize(680, 420)

        container = QWidget()
        self.setCentralWidget(container)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(18)

        title = QLabel("Background Remover")
        title_font = QFont()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)

        subtitle = QLabel("Drop a JPG, JPEG, or PNG into the window, or browse for a file. Output stays PNG.")
        subtitle.setWordWrap(True)
        subtitle.setObjectName("subtitle")

        self.drop_zone = DropZone()
        self.drop_zone.file_dropped.connect(self.set_selected_path)

        self.path_label = QLabel("No file selected")
        self.path_label.setWordWrap(True)
        self.path_label.setObjectName("pathLabel")

        self.status_label = QLabel("Ready.")
        self.status_label.setObjectName("statusLabel")

        actions = FlowLayout(spacing=12)

        self.choose_button = QPushButton("Choose Image")
        self.choose_button.clicked.connect(self.choose_file)

        self.choose_output_button = QPushButton("Choose Output Folder")
        self.choose_output_button.clicked.connect(self.choose_output_directory)

        self.convert_button = QPushButton("Remove Background")
        self.convert_button.clicked.connect(self.start_processing)
        self.convert_button.setDefault(True)

        self.open_output_button = QPushButton("Open Output Folder")
        self.open_output_button.clicked.connect(self.open_output_folder)
        self.open_output_button.setEnabled(False)

        self.action_buttons = [
            self.choose_button,
            self.choose_output_button,
            self.convert_button,
            self.open_output_button,
        ]
        for button in self.action_buttons:
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            button.setMinimumWidth(190)
            button.setMaximumWidth(240)
            actions.addWidget(button)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.drop_zone)
        layout.addWidget(self.path_label)
        layout.addLayout(actions)
        layout.addWidget(self.status_label)
        layout.addStretch()

        self.setStyleSheet(
            """
            QWidget {
                background: #1f2430;
                color: #e6e9ef;
                font-size: 14px;
            }
            QLabel#subtitle {
                color: #b8c0cc;
            }
            QLabel#pathLabel {
                background: #2b3242;
                border: 1px solid #424a5d;
                border-radius: 10px;
                padding: 14px;
                color: #eef2f7;
            }
            QLabel#statusLabel {
                color: #8bd5ca;
                font-weight: 600;
            }
            QFrame#dropZone {
                border: 2px dashed #5b8cff;
                border-radius: 16px;
                background: #242b38;
                min-height: 180px;
            }
            QLabel#dropTitle {
                font-size: 24px;
                font-weight: 700;
                color: #f4f7fb;
            }
            QLabel#dropSubtitle {
                color: #b8c0cc;
                font-size: 13px;
            }
            QPushButton {
                background: #5b8cff;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 8px 14px;
                font-weight: 700;
                min-height: 22px;
                max-height: 38px;
            }
            QPushButton:hover {
                background: #75a0ff;
            }
            QPushButton:pressed {
                background: #4878e0;
            }
            QPushButton:disabled {
                background: #4f5666;
                color: #c6ccd8;
            }
            """
        )

    def choose_file(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select an image",
            "",
            "Supported image (*.jpg *.jpeg *.png)",
        )
        if file_path:
            self.set_selected_path(Path(file_path))

    def choose_output_directory(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Select output folder")
        if not directory:
            return
        self.output_directory = Path(directory)
        self.refresh_paths()

    def set_selected_path(self, path: Path) -> None:
        if path.suffix.lower() not in SUPPORTED_INPUT_SUFFIXES:
            self.show_error("Unsupported file", "Please choose a .jpg, .jpeg, or .png image.")
            return
        self.selected_path = path
        self.open_output_button.setEnabled(False)
        self.refresh_paths()

    def refresh_paths(self) -> None:
        if self.selected_path is None:
            self.path_label.setText("No file selected")
            self.status_label.setText("Ready.")
            return

        if self.output_directory is None:
            self.output_path = default_output_path(self.selected_path)
            output_folder_text = "Same folder as input"
        else:
            self.output_path = self.output_directory / f"{self.selected_path.stem}-nobg.png"
            output_folder_text = str(self.output_directory)

        self.path_label.setText(
            f"Input: {self.selected_path}\n"
            f"Output folder: {output_folder_text}\n"
            f"Output file: {self.output_path}"
        )
        self.status_label.setText("Ready.")

    def start_processing(self) -> None:
        if self.is_processing:
            return
        if self.selected_path is None or self.output_path is None:
            self.show_error("No file selected", "Choose or drop an image first.")
            return

        self.is_processing = True
        self.choose_button.setEnabled(False)
        self.choose_output_button.setEnabled(False)
        self.convert_button.setEnabled(False)
        self.open_output_button.setEnabled(False)
        self.status_label.setText("Removing background...")

        worker = RemoveWorker(self.selected_path, self.output_path)
        worker.signals.finished.connect(self.finish_processing)
        worker.signals.failed.connect(self.fail_processing)
        self.thread_pool.start(worker)

    def finish_processing(self, output_path: str) -> None:
        self.is_processing = False
        self.choose_button.setEnabled(True)
        self.choose_output_button.setEnabled(True)
        self.convert_button.setEnabled(True)
        self.open_output_button.setEnabled(True)
        self.output_path = Path(output_path)
        self.status_label.setText(f"Saved PNG to {output_path}")
        QMessageBox.information(self, "Done", f"Saved background-removed image to:\n{output_path}")

    def fail_processing(self, error: str) -> None:
        self.is_processing = False
        self.choose_button.setEnabled(True)
        self.choose_output_button.setEnabled(True)
        self.convert_button.setEnabled(True)
        self.status_label.setText("Background removal failed.")
        self.show_error("Background removal failed", error)

    def open_output_folder(self) -> None:
        if self.output_path is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.output_path.parent)))

    def show_error(self, title: str, message: str) -> None:
        QMessageBox.critical(self, title, message)


def main() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    interrupt_timer = QTimer()
    interrupt_timer.start(200)
    interrupt_timer.timeout.connect(lambda: None)
    window = MainWindow()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
