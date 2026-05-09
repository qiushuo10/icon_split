from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings, QThread, Qt, QUrl, QSize
from PySide6.QtGui import QAction, QDesktopServices, QDragEnterEvent, QDropEvent, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QSpinBox,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from app.processor import ExtractOptions, ExtractResult
from app.worker import ExtractWorker


SUPPORTED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


class ImagePreviewLabel(QLabel):
    def __init__(self, empty_text: str) -> None:
        super().__init__(empty_text)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(320, 240)
        self.setWordWrap(True)
        self.setStyleSheet(
            "QLabel {"
            "border: 1px dashed #999;"
            "background: #202020;"
            "color: #d0d0d0;"
            "padding: 12px;"
            "}"
        )
        self._source_pixmap: QPixmap | None = None
        self._empty_text = empty_text

    def set_preview_image(self, image_path: str | None) -> None:
        if not image_path:
            self._source_pixmap = None
            self.setText(self._empty_text)
            self.setPixmap(QPixmap())
            return

        pixmap = QPixmap(image_path)
        if pixmap.isNull():
            self._source_pixmap = None
            self.setText("无法预览该图片。")
            self.setPixmap(QPixmap())
            return

        self._source_pixmap = pixmap
        self._refresh_pixmap()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh_pixmap()

    def _refresh_pixmap(self) -> None:
        if not self._source_pixmap:
            return

        scaled = self._source_pixmap.scaled(
            self.size() - QSize(24, 24),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setPixmap(scaled)
        self.setText("")


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("图片素材小工具")
        self.resize(1400, 900)
        self.setAcceptDrops(True)
        self.settings = QSettings("image_find", "image_find")

        self._thread: QThread | None = None
        self._worker: ExtractWorker | None = None

        self.input_edit = QLineEdit()
        self.output_edit = QLineEdit()
        self.padding_spin = QSpinBox()
        self.min_size_spin = QSpinBox()
        self.use_local_compression_check = QCheckBox("启用本地 PNG 压缩")
        self.summary_label = QLabel("等待选择图片。")
        self.preview_label = ImagePreviewLabel("选择或拖拽一张图片到这里。")
        self.preview_info_label = QLabel("未选择图片。")
        self.results_list = QListWidget()
        self.log_edit = QPlainTextEdit()
        self.start_button = QPushButton("开始处理")
        self.open_output_button = QPushButton("打开输出目录")
        self.clear_button = QPushButton("清空结果")

        self._build_ui()
        self._create_menu()
        self._load_settings()

    def _build_ui(self) -> None:
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(12, 12, 12, 12)
        root_layout.setSpacing(12)

        path_group = QGroupBox("输入与输出")
        path_layout = QFormLayout(path_group)
        path_layout.addRow("输入图片", self._build_path_row(self.input_edit, self._choose_input))
        path_layout.addRow("输出目录", self._build_path_row(self.output_edit, self._choose_output_dir))

        self.padding_spin.setRange(0, 500)
        self.padding_spin.setValue(10)
        self.min_size_spin.setRange(1, 2000)
        self.min_size_spin.setValue(50)
        param_group = QGroupBox("参数")
        param_layout = QFormLayout(param_group)
        param_layout.addRow("Padding", self.padding_spin)
        param_layout.addRow("最小尺寸", self.min_size_spin)
        param_layout.addRow("", self.use_local_compression_check)

        top_layout = QHBoxLayout()
        top_layout.addWidget(path_group, 3)
        top_layout.addWidget(param_group, 1)
        root_layout.addLayout(top_layout)

        preview_group = QGroupBox("原图预览")
        preview_layout = QVBoxLayout(preview_group)
        preview_scroll = QScrollArea()
        preview_scroll.setWidgetResizable(True)
        preview_scroll.setWidget(self.preview_label)
        preview_layout.addWidget(preview_scroll)
        preview_layout.addWidget(self.preview_info_label)

        result_group = QGroupBox("结果缩略图")
        result_layout = QVBoxLayout(result_group)
        self.results_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.results_list.setIconSize(QSize(120, 120))
        self.results_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.results_list.setMovement(QListWidget.Movement.Static)
        self.results_list.setSpacing(12)
        self.results_list.itemDoubleClicked.connect(self._open_result_item)
        result_layout.addWidget(self.results_list)

        upper_splitter = QSplitter(Qt.Orientation.Horizontal)
        upper_splitter.addWidget(preview_group)
        upper_splitter.addWidget(result_group)
        upper_splitter.setStretchFactor(0, 3)
        upper_splitter.setStretchFactor(1, 2)

        log_group = QGroupBox("处理日志")
        log_layout = QVBoxLayout(log_group)
        self.log_edit.setReadOnly(True)
        log_layout.addWidget(self.log_edit)

        main_splitter = QSplitter(Qt.Orientation.Vertical)
        main_splitter.addWidget(upper_splitter)
        main_splitter.addWidget(log_group)
        main_splitter.setStretchFactor(0, 3)
        main_splitter.setStretchFactor(1, 1)

        root_layout.addWidget(main_splitter, 1)

        action_layout = QHBoxLayout()
        action_layout.addWidget(self.summary_label, 1)
        action_layout.addWidget(self.clear_button)
        action_layout.addWidget(self.open_output_button)
        action_layout.addWidget(self.start_button)
        root_layout.addLayout(action_layout)

        self.start_button.clicked.connect(self._start_processing)
        self.open_output_button.clicked.connect(self._open_output_dir)
        self.clear_button.clicked.connect(self._clear_results)
        self.input_edit.textChanged.connect(self._sync_preview_and_output)
        self.input_edit.textChanged.connect(self._save_settings)
        self.output_edit.textChanged.connect(self._save_settings)
        self.use_local_compression_check.toggled.connect(self._save_settings)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("准备就绪")

    def _create_menu(self) -> None:
        file_menu = self.menuBar().addMenu("文件")

        choose_image_action = QAction("选择图片", self)
        choose_image_action.triggered.connect(self._choose_input)
        file_menu.addAction(choose_image_action)

        open_output_action = QAction("打开输出目录", self)
        open_output_action.triggered.connect(self._open_output_dir)
        file_menu.addAction(open_output_action)

    def _build_path_row(self, line_edit: QLineEdit, browse_slot) -> QWidget:
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        browse_button = QPushButton("浏览")
        browse_button.clicked.connect(browse_slot)
        layout.addWidget(line_edit, 1)
        layout.addWidget(browse_button)
        return container

    def _choose_input(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择输入图片",
            str(Path.home()),
            "Image Files (*.png *.jpg *.jpeg *.bmp *.webp)",
        )
        if file_path:
            self.input_edit.setText(file_path)

    def _choose_output_dir(self) -> None:
        directory = QFileDialog.getExistingDirectory(
            self,
            "选择输出目录",
            self.output_edit.text() or str(Path.home()),
        )
        if directory:
            self.output_edit.setText(directory)

    def _sync_preview_and_output(self) -> None:
        input_path = self.input_edit.text().strip()
        self.preview_label.set_preview_image(input_path or None)

        if not input_path:
            self.summary_label.setText("等待选择图片。")
            self.preview_info_label.setText("未选择图片。")
            return

        path = Path(input_path)
        if not self.output_edit.text().strip() and path.exists():
            default_output = path.parent / f"{path.stem}_extracted"
            self.output_edit.setText(os.fspath(default_output))

        pixmap = QPixmap(input_path)
        if pixmap.isNull():
            self.preview_info_label.setText(f"{path.name} | 无法读取尺寸")
            self.summary_label.setText(f"当前图片: {path.name}")
            return

        self.preview_info_label.setText(
            f"{path.name} | {pixmap.width()} x {pixmap.height()} px"
        )
        self.summary_label.setText(
            f"当前图片: {path.name} ({pixmap.width()} x {pixmap.height()} px)"
        )

    def _load_settings(self) -> None:
        saved_output_dir = self.settings.value("paths/output_dir", "", type=str)
        saved_input_path = self.settings.value("paths/input_path", "", type=str)
        use_local_compression = self.settings.value(
            "options/use_local_compression",
            False,
            type=bool,
        )

        if saved_output_dir:
            self.output_edit.setText(saved_output_dir)
        self.use_local_compression_check.setChecked(use_local_compression)
        if saved_input_path:
            self.input_edit.setText(saved_input_path)

    def _save_settings(self) -> None:
        self.settings.setValue("paths/input_path", self.input_edit.text().strip())
        self.settings.setValue("paths/output_dir", self.output_edit.text().strip())
        self.settings.setValue(
            "options/use_local_compression",
            self.use_local_compression_check.isChecked(),
        )
        self.settings.sync()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if any(self._is_supported_url(url) for url in event.mimeData().urls()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        for url in event.mimeData().urls():
            if not self._is_supported_url(url):
                continue
            local_path = url.toLocalFile()
            self.input_edit.setText(local_path)
            event.acceptProposedAction()
            return
        event.ignore()

    def _is_supported_url(self, url: QUrl) -> bool:
        local_path = url.toLocalFile()
        if not local_path:
            return False
        return Path(local_path).suffix.lower() in SUPPORTED_IMAGE_SUFFIXES

    def _start_processing(self) -> None:
        input_path = self.input_edit.text().strip()
        output_dir = self.output_edit.text().strip()

        if not input_path:
            QMessageBox.warning(self, "缺少输入", "请先选择一张输入图片。")
            return
        if not Path(input_path).exists():
            QMessageBox.warning(self, "图片不存在", "输入图片路径无效，请重新选择。")
            return
        if not output_dir:
            QMessageBox.warning(self, "缺少输出", "请先选择输出目录。")
            return

        self.log_edit.clear()
        self.results_list.clear()
        self.summary_label.setText("正在处理中...")
        self._append_log("任务已开始。")

        options = ExtractOptions(
            input_path=input_path,
            output_folder=output_dir,
            padding=self.padding_spin.value(),
            min_size=self.min_size_spin.value(),
            use_local_compression=self.use_local_compression_check.isChecked(),
        )

        self._start_worker(
            ExtractWorker(options),
            success_slot=self._handle_success,
            started_message="任务已开始。",
        )

    def _handle_success(self, result: ExtractResult) -> None:
        self._populate_results(result)
        self.summary_label.setText(
            f"处理完成: 提取 {result.saved_count} 个按钮，过滤 {result.filtered_count} 个区域。"
        )
        self.statusBar().showMessage("处理成功", 5000)

    def _handle_failure(self, details: str) -> None:
        self._append_log("处理失败。")
        self._append_log(details)
        self.summary_label.setText("处理失败，请查看日志。")
        self.statusBar().showMessage("处理失败", 5000)
        QMessageBox.critical(
            self,
            "处理失败",
            "图片处理过程中出现错误，请查看日志中的详细信息。",
        )

    def _cleanup_thread(self) -> None:
        self._thread = None
        self._worker = None
        self._set_busy(False)

    def _start_worker(self, worker, *, success_slot, started_message: str) -> None:
        self._thread = QThread(self)
        self._worker = worker
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.log_message.connect(self._append_log)
        self._worker.succeeded.connect(success_slot)
        self._worker.failed.connect(self._handle_failure)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._cleanup_thread)

        self._set_busy(True)
        self._append_log(started_message)
        self._thread.start()

    def _populate_results(self, result: ExtractResult) -> None:
        for image_path in result.output_files:
            pixmap = QPixmap(image_path)
            item = QListWidgetItem(Path(image_path).name)
            item.setData(Qt.ItemDataRole.UserRole, image_path)
            item.setToolTip(image_path)
            if not pixmap.isNull():
                item.setIcon(QIcon(pixmap))
            self.results_list.addItem(item)

        if not result.output_files:
            self._append_log("没有提取到符合尺寸要求的按钮。")

        self._append_log(f"输出目录: {result.output_folder}")

    def _open_result_item(self, item: QListWidgetItem) -> None:
        file_path = item.data(Qt.ItemDataRole.UserRole)
        if file_path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))

    def _open_output_dir(self) -> None:
        output_dir = self.output_edit.text().strip()
        if not output_dir:
            QMessageBox.information(self, "没有输出目录", "请先选择输出目录。")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(output_dir))

    def _clear_results(self) -> None:
        self.results_list.clear()
        self.log_edit.clear()
        self.summary_label.setText("结果已清空。")
        self.statusBar().showMessage("已清空结果", 3000)

    def _append_log(self, message: str) -> None:
        self.log_edit.appendPlainText(message)
        self.statusBar().showMessage(message, 5000)

    def _set_busy(self, busy: bool) -> None:
        self.start_button.setDisabled(busy)
        self.clear_button.setDisabled(busy)
        self.open_output_button.setDisabled(busy)
        self.padding_spin.setDisabled(busy)
        self.min_size_spin.setDisabled(busy)
        self.use_local_compression_check.setDisabled(busy)
        if busy:
            self.statusBar().showMessage("正在处理图片，请稍候...")
        else:
            self.statusBar().showMessage("准备就绪", 3000)


__all__ = ["MainWindow"]
