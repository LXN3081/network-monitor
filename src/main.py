#!/usr/bin/env python3
"""网络流量监控与分析工具 - 程序入口。

初始化应用、配置日志、启动主窗口。
"""

import sys
import os

# 确保项目根目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main() -> int:
    """应用主入口。"""
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import Qt

    # 高 DPI 支持
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName("网络流量监控与分析工具")
    app.setOrganizationName("NetworkMonitor")

    # 初始化配置
    from src.utils.config import ConfigManager
    config = ConfigManager()

    # 初始化日志
    from src.utils.logger import setup_logging
    log_level = config.get("logging.level", "INFO")
    log_dir = None
    # 可选：启用文件日志
    # log_dir = config.get("logging.log_dir")
    setup_logging(level=log_level, log_dir=log_dir)

    import logging
    logger = logging.getLogger(__name__)
    logger.info("Application starting...")

    # 初始化主窗口
    from src.ui.main_window import MainWindow
    window = MainWindow(config)
    window.show()

    logger.info("Application started successfully")

    # 运行事件循环
    exit_code = app.exec_()

    logger.info("Application exiting with code %d", exit_code)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
