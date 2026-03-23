#!/usr/bin/env python3
from __future__ import annotations

import sys
from typing import Optional

from PySide6.QtCore import QObject, QThread, Signal, Slot, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QVBoxLayout,
    QHBoxLayout,
    QMainWindow,
    QWidget,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QLabel,
    QMessageBox,
    QFileDialog,
)

from app_service import (
    APIRequestError,
    ExtractResult,
    InvalidShareUrlError,
    PasswordRequiredError,
    TraversalError,
    extract_links,
    write_result_file,
)


class ExtractWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, url: str, folder: str, password: str) -> None:
        super().__init__()
        self.url = url
        self.folder = folder
        self.password = password

    @Slot()
    def run(self) -> None:
        try:
            result = extract_links(
                url=self.url,
                folder=self.folder,
                password=self.password,
                debug=False,
            )
            self.finished.emit(result)
        except InvalidShareUrlError as exc:
            self.failed.emit(f"❌ 链接错误：{exc}")
        except PasswordRequiredError as exc:
            self.failed.emit(f"🔐 密码错误：{exc}")
        except (APIRequestError, TraversalError) as exc:
            self.failed.emit(f"⚠️ 提取失败：{exc}")
        except Exception as exc:
            self.failed.emit(f"😕 未知错误：{exc}")


class ResultBubble(QWidget):
    """结果气泡"""
    def __init__(self, records, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        
        for idx, record in enumerate(records, 1):
            # 序号 + 路径（更亮）
            line = QLabel(f"<b style='color: #7DB3D9;'>{idx}.</b> <span style='color: #5A7B99;'>{record.path}</span>")
            line.setWordWrap(True)
            line.setFont(QFont("Segoe UI", 11))
            line.setMinimumHeight(24)
            layout.addWidget(line)
            
            # URL（保留蓝色，但更亮）
            url_label = QLabel(f"<a href='{record.url}' style='color: #7DB3D9; text-decoration: none;'>{record.url}</a>")
            url_label.setWordWrap(True)
            url_label.setStyleSheet("""
                QLabel {
                    color: #7DB3D9;
                    font-size: 10px;
                    background-color: transparent;
                }
            """)
            url_label.setFont(QFont("Courier New", 9))
            url_label.setMinimumHeight(20)
            layout.addWidget(url_label)
            
            # 分隔线
            if idx < len(records):
                separator = QWidget()
                separator.setStyleSheet("background-color: #E0E8F0;")
                separator.setMinimumHeight(1)
                layout.addWidget(separator)
        
        self.setLayout(layout)
        self.setStyleSheet("""
            ResultBubble {
                background-color: #F5F9FF;
                border-radius: 12px;
                border: 1px solid #E0E8F0;
                border-left: 4px solid #7DB3D9;
            }
        """)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("thucloud-getlink")
        self.resize(900, 700)
        
        self._thread: Optional[QThread] = None
        self._worker: Optional[ExtractWorker] = None
        self._result: Optional[ExtractResult] = None
        
        self._build_ui()
        self._apply_style()
    
    def _build_ui(self) -> None:
        """构建UI布局"""
        root = QWidget()
        root_layout = QVBoxLayout()
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        
        # 顶部品牌区
        header = QWidget()
        header.setStyleSheet("background-color: #B8E0F0; border-bottom: none;")
        header_layout = QVBoxLayout()
        header_layout.setContentsMargins(32, 22, 32, 22)
        title = QLabel("🔗 thucloud-getlink")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet("color: #5A7B99;")
        header_layout.addWidget(title)
        header.setLayout(header_layout)
        root_layout.addWidget(header)
        
        # 中央内容区
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: #F8FBFF; }")  
        
        scroll_widget = QWidget()
        scroll_widget.setStyleSheet("background-color: #F8FBFF;")
        scroll_layout = QVBoxLayout()
        scroll_layout.setContentsMargins(36, 32, 36, 32)
        scroll_layout.setSpacing(24)
        
        # 输入框组
        input_group = QWidget()
        input_group.setStyleSheet("""
            QWidget {
                background-color: #FFFFFF;
                border-radius: 12px;
                border: 1px solid #E0E8F0;
            }
            QLineEdit {
                background-color: #FFFFFF;
                border: 1px solid #E8EFF5;
                border-radius: 8px;
                color: #5A7B99;
                padding: 13px 15px;
                font-size: 14px;
                font-family: 'Segoe UI';
            }
            QLineEdit::placeholder {
                color: #A8BCC8;
            }
            QLineEdit:focus {
                border: 1px solid #B8D9EC;
                background-color: #FFFFFF;
                color: #5A7B99;
            }
        """)
        input_layout = QVBoxLayout()
        input_layout.setSpacing(12)
        input_layout.setContentsMargins(20, 18, 20, 18)
        
        # 分享链接输入
        link_label = QLabel("分享链接")
        link_label.setStyleSheet("color: #5A7B99; font-weight: 600; font-size: 13px; margin-bottom: 4px;")
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("粘贴清华云盘分享链接...")
        self.url_input.setMinimumHeight(44)
        input_layout.addWidget(link_label)
        input_layout.addWidget(self.url_input)
        
        # 子目录 + 密码（横排）
        row2_layout = QHBoxLayout()
        row2_layout.setSpacing(16)
        row2_layout.setContentsMargins(0, 0, 0, 0)
        
        folder_label = QLabel("子目录（可选）")
        folder_label.setStyleSheet("color: #5A7B99; font-weight: 600; font-size: 13px; margin-bottom: 4px;")
        self.folder_input = QLineEdit()
        self.folder_input.setPlaceholderText("例如：folder1 或 /folder1")
        self.folder_input.setMinimumHeight(44)
        
        pwd_label = QLabel("密码（可选）")
        pwd_label.setStyleSheet("color: #5A7B99; font-weight: 600; font-size: 13px; margin-bottom: 4px;")
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("输入访问密码...")
        self.password_input.setMinimumHeight(44)
        
        col1 = QVBoxLayout()
        col1.setSpacing(4)
        col1.setContentsMargins(0, 0, 0, 0)
        col1.addWidget(folder_label)
        col1.addWidget(self.folder_input)
        row2_layout.addLayout(col1, 1)
        
        col2 = QVBoxLayout()
        col2.setSpacing(4)
        col2.setContentsMargins(0, 0, 0, 0)
        col2.addWidget(pwd_label)
        col2.addWidget(self.password_input)
        row2_layout.addLayout(col2, 1)
        
        input_layout.addSpacing(4)
        input_layout.addLayout(row2_layout)
        input_group.setLayout(input_layout)
        scroll_layout.addWidget(input_group)
        
        # 按钮组
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        
        self.extract_button = QPushButton("✨ 开始提取")
        self.extract_button.setMinimumHeight(44)
        self.extract_button.setMinimumWidth(140)
        self.extract_button.setFont(QFont("Segoe UI", 13, QFont.Bold))
        self.extract_button.setCursor(Qt.PointingHandCursor)
        self.extract_button.clicked.connect(self.start_extract)
        self.extract_button.setStyleSheet("""
            QPushButton {
                background-color: #3ACB7D;
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                font-weight: 600;
                padding: 10px 16px;
            }
            QPushButton:hover {
                background-color: #2DB670;
            }
            QPushButton:pressed {
                background-color: #259863;
            }
        """)
        btn_layout.addWidget(self.extract_button)
        btn_layout.addStretch()
        
        # 导出和复制按钮容器
        action_container = QWidget()
        action_container.setStyleSheet("""
            QWidget {
                background-color: #E8F3FA;
                border: 1px solid #D0E2F0;
                border-radius: 10px;
            }
        """)
        action_layout = QHBoxLayout()
        action_layout.setContentsMargins(18, 14, 18, 14)
        action_layout.setSpacing(16)
        action_layout.setAlignment(Qt.AlignCenter)
        
        self.export_button = QPushButton("💾 导出")
        self.export_button.setMinimumHeight(40)
        self.export_button.setMinimumWidth(100)
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self.export_result)
        self.export_button.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.export_button.setCursor(Qt.PointingHandCursor)
        self.export_button.setStyleSheet("""
            QPushButton {
                background-color: #7DB3D9;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 500;
            }
            QPushButton:enabled:hover {
                background-color: #6A9FC8;
            }
            QPushButton:disabled {
                background-color: #D5DFE8;
                color: #A8B8C8;
            }
        """)
        action_layout.addWidget(self.export_button)
        
        self.copy_button = QPushButton("📋 复制")
        self.copy_button.setMinimumHeight(40)
        self.copy_button.setMinimumWidth(100)
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy_links)
        self.copy_button.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.copy_button.setCursor(Qt.PointingHandCursor)
        self.copy_button.setStyleSheet("""
            QPushButton {
                background-color: #7DB3D9;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 500;
            }
            QPushButton:enabled:hover {
                background-color: #6A9FC8;
            }
            QPushButton:disabled {
                background-color: #D5DFE8;
                color: #A8B8C8;
            }
        """)
        action_layout.addWidget(self.copy_button)
        action_container.setLayout(action_layout)
        
        btn_layout.addWidget(action_container)
        
        scroll_layout.addLayout(btn_layout)
        
        # 结果区域容器
        results_section = QWidget()
        results_section_layout = QVBoxLayout()
        results_section_layout.setContentsMargins(0, 0, 0, 0)
        results_section_layout.setSpacing(14)
        
        results_label = QLabel("📋 提取结果")
        results_label.setStyleSheet("color: #5A7B99; font-weight: 600; font-size: 14px; margin-top: 20px; margin-bottom: 8px;")
        results_section_layout.addWidget(results_label)
        
        self.results_container = QWidget()
        self.results_container_layout = QVBoxLayout()
        self.results_container_layout.setContentsMargins(0, 0, 0, 0)
        self.results_container_layout.setSpacing(12)
        self.results_container.setLayout(self.results_container_layout)
        results_section_layout.addWidget(self.results_container)
        
        results_section.setLayout(results_section_layout)
        scroll_layout.addWidget(results_section)
        
        scroll_layout.addStretch()
        scroll_widget.setLayout(scroll_layout)
        scroll.setWidget(scroll_widget)
        root_layout.addWidget(scroll)
        
        # 状态栏
        self.status_label = QLabel("✓ 就绪")
        self.status_label.setStyleSheet("""
            QLabel {
                color: #5A7B99;
                background-color: #F0F7FF;
                border-top: 1px solid #E0E8F0;
                padding: 14px 32px;
                font-size: 13px;
                font-weight: 500;
            }
        """)
        root_layout.addWidget(self.status_label)
        
        root.setLayout(root_layout)
        self.setCentralWidget(root)
    
    def _apply_style(self) -> None:
        """全局样式"""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #F8FBFF;
            }
            QLabel {
                color: #5A7B99;
            }
            QMessageBox {
                background-color: #E8F3FA;
            }
            QMessageBox QLabel {
                color: #5A7B99;
            }
        """)
    
    @Slot()
    def start_extract(self) -> None:
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "提示", "请输入分享链接")
            return
        
        self._result = None
        self._clear_results()
        self.extract_button.setEnabled(False)
        self.export_button.setEnabled(False)
        self.copy_button.setEnabled(False)
        self.status_label.setText("⏳ 处理中...")
        
        self._thread = QThread(self)
        self._worker = ExtractWorker(
            url=url,
            folder=self.folder_input.text().strip() or "/",
            password=self.password_input.text().strip(),
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_extract_finished)
        self._worker.failed.connect(self._on_extract_failed)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()
    
    @Slot(object)
    def _on_extract_finished(self, result: ExtractResult) -> None:
        self._result = result
        self._display_result(result)
        self.status_label.setText(f"✅ 完成：{result.total_files} 个文件")
        self.export_button.setEnabled(True)
        self.copy_button.setEnabled(result.total_files > 0)
        self.extract_button.setEnabled(True)
    
    @Slot(str)
    def _on_extract_failed(self, message: str) -> None:
        self.status_label.setText(f"❌ 失败")
        self.extract_button.setEnabled(True)
        QMessageBox.critical(self, "错误", message)
    
    def _display_result(self, result: ExtractResult) -> None:
        """显示结果气泡"""
        self._clear_results()
        bubble = ResultBubble(result.records)
        self.results_container_layout.addWidget(bubble)
    
    def _clear_results(self) -> None:
        """清空结果"""
        while self.results_container_layout.count():
            item = self.results_container_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
    
    @Slot()
    def export_result(self) -> None:
        if not self._result:
            return
        
        path, _ = QFileDialog.getSaveFileName(
            self, "导出为", "links.txt", "Text Files (*.txt)"
        )
        if path:
            try:
                write_result_file(path, self._result)
                QMessageBox.information(self, "成功", f"已保存到：\n{path}")
            except OSError as e:
                QMessageBox.critical(self, "错误", f"保存失败：{e}")
    
    @Slot()
    def copy_links(self) -> None:
        if not self._result or not self._result.records:
            return
        
        urls = "\n".join(r.url for r in self._result.records)
        QApplication.clipboard().setText(urls)
        self.status_label.setText(f"✓ 已复制 {len(self._result.records)} 条链接")

def main() -> None:
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
