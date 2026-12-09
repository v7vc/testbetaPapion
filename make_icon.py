import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QGuiApplication
from PIL import Image
from papion.logo import icon_image, LOGO_SVG

app = QGuiApplication([])
os.makedirs("assets", exist_ok=True)
icon_image(256).save("assets/icon.png")
Image.open("assets/icon.png").save("assets/icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
open("assets/logo.svg", "w", encoding="utf-8").write(LOGO_SVG)
print("icon ok")
