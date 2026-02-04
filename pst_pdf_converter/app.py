from __future__ import annotations

import sys
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from pst_pdf_converter.converter import ConversionError, ConversionOptions, convert_pst


class ConverterWorker(QtCore.QObject):
    progress = QtCore.Signal(str, int, int)
    finished = QtCore.Signal()
    failed = QtCore.Signal(str)

    def __init__(self, options: ConversionOptions) -> None:
        super().__init__()
        self._options = options

    @QtCore.Slot()
    def run(self) -> None:
        try:
            convert_pst(self._options, progress_callback=self._handle_progress)
        except ConversionError as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:  # pragma: no cover - safety net
            self.failed.emit(f"Unexpected error: {exc}")
            return
        self.finished.emit()

    def _handle_progress(self, progress) -> None:
        self.progress.emit(
            progress.current_folder,
            progress.processed_messages,
            progress.total_messages,
        )


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PST to PDF Converter")
        self.setMinimumSize(820, 540)
        self._thread: QtCore.QThread | None = None

        self._build_ui()

    def _build_ui(self) -> None:
        container = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(container)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        header = QtWidgets.QLabel("Convert PST archives into readable PDFs")
        header_font = QtGui.QFont()
        header_font.setPointSize(16)
        header_font.setBold(True)
        header.setFont(header_font)

        subheader = QtWidgets.QLabel(
            "Select a PST file, choose the output folder, and decide how to split the PDFs."
        )
        subheader.setWordWrap(True)

        layout.addWidget(header)
        layout.addWidget(subheader)

        form_layout = QtWidgets.QFormLayout()
        form_layout.setSpacing(12)

        self.pst_path = QtWidgets.QLineEdit()
        self.pst_path.setPlaceholderText("Select a .pst file")
        pst_button = QtWidgets.QPushButton("Browse")
        pst_button.clicked.connect(self._browse_pst)

        pst_row = QtWidgets.QHBoxLayout()
        pst_row.addWidget(self.pst_path)
        pst_row.addWidget(pst_button)

        form_layout.addRow("PST file", pst_row)

        self.output_path = QtWidgets.QLineEdit()
        self.output_path.setPlaceholderText("Select an output folder")
        output_button = QtWidgets.QPushButton("Browse")
        output_button.clicked.connect(self._browse_output)

        output_row = QtWidgets.QHBoxLayout()
        output_row.addWidget(self.output_path)
        output_row.addWidget(output_button)

        form_layout.addRow("Output folder", output_row)

        self.split_by_folder = QtWidgets.QCheckBox("Create PDFs per folder")
        self.split_by_folder.setChecked(True)

        self.include_attachments = QtWidgets.QCheckBox("List attachment names")
        self.include_attachments.setChecked(True)

        self.max_per_pdf = QtWidgets.QSpinBox()
        self.max_per_pdf.setRange(10, 5000)
        self.max_per_pdf.setValue(250)
        self.max_per_pdf.setSuffix(" emails per PDF")

        options_layout = QtWidgets.QVBoxLayout()
        options_layout.addWidget(self.split_by_folder)
        options_layout.addWidget(self.include_attachments)
        options_layout.addWidget(self.max_per_pdf)

        form_layout.addRow("Options", options_layout)

        layout.addLayout(form_layout)

        self.status_label = QtWidgets.QLabel("Ready to convert")
        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setValue(0)

        layout.addWidget(self.status_label)
        layout.addWidget(self.progress_bar)

        self.convert_button = QtWidgets.QPushButton("Start conversion")
        self.convert_button.clicked.connect(self._start_conversion)
        self.convert_button.setStyleSheet("padding: 10px; font-weight: bold;")

        layout.addWidget(self.convert_button)
        layout.addStretch()

        self.setCentralWidget(container)

    def _browse_pst(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Select PST file",
            str(Path.home()),
            "Outlook Data Files (*.pst)",
        )
        if path:
            self.pst_path.setText(path)

    def _browse_output(self) -> None:
        path = QtWidgets.QFileDialog.getExistingDirectory(
            self,
            "Select output folder",
            str(Path.home()),
        )
        if path:
            self.output_path.setText(path)

    def _start_conversion(self) -> None:
        pst_value = self.pst_path.text().strip()
        output_value = self.output_path.text().strip()

        if not pst_value or not output_value:
            QtWidgets.QMessageBox.warning(self, "Missing input", "Select PST and output paths.")
            return

        options = ConversionOptions(
            pst_path=Path(pst_value),
            output_dir=Path(output_value),
            split_by_folder=self.split_by_folder.isChecked(),
            max_messages_per_pdf=self.max_per_pdf.value(),
            include_attachment_list=self.include_attachments.isChecked(),
        )

        self.convert_button.setEnabled(False)
        self.progress_bar.setValue(0)
        self.status_label.setText("Starting conversion...")

        self._thread = QtCore.QThread()
        worker = ConverterWorker(options)
        worker.moveToThread(self._thread)
        self._thread.started.connect(worker.run)
        worker.progress.connect(self._update_progress)
        worker.failed.connect(self._conversion_failed)
        worker.finished.connect(self._conversion_finished)
        worker.finished.connect(worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()

    def _update_progress(self, folder: str, processed: int, total: int) -> None:
        self.status_label.setText(f"Processing {folder} ({processed}/{total})")
        if total:
            self.progress_bar.setValue(int((processed / total) * 100))

    def _conversion_failed(self, message: str) -> None:
        self._cleanup_thread()
        QtWidgets.QMessageBox.critical(self, "Conversion failed", message)
        self.status_label.setText("Conversion failed")
        self.convert_button.setEnabled(True)

    def _conversion_finished(self) -> None:
        self._cleanup_thread()
        self.status_label.setText("Conversion complete")
        self.progress_bar.setValue(100)
        self.convert_button.setEnabled(True)
        QtWidgets.QMessageBox.information(self, "Done", "PDF export completed.")

    def _cleanup_thread(self) -> None:
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
            self._thread = None


def run() -> None:
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run()
