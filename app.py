import sys
from PySide6.QtWidgets import QApplication
from captionbridge.gui import Window

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("CaptionBridge")
    window = Window()
    window.show()
    sys.exit(app.exec())
