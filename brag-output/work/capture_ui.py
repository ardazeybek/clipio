"""Records the real Clipio setup window and panel (headless) as 30fps PNG clips for the brag video.

Run from the repository root:  .venv/bin/python brag-output/work/capture_ui.py
Nothing is installed: the setup steps are replaced by short pauses. Panel uses docs/capture.py sample data.
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "clips"
os.environ["QT_SCALE_FACTOR"] = os.environ.get("SF", "1")
sys.path.insert(0, str(ROOT / "docs"))
import capture  # noqa: E402  (sets offscreen env, temp data dirs, sample seed)

from PySide6.QtCore import QObject, Qt, QTimer   # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter   # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterSingletonInstance   # noqa: E402

BG = QColor("#EDE4D3")
FPS = 30


class Clip:
    """Grabs a window often, then writes frames resampled to an even 30fps."""

    def __init__(self, win, name):
        self.win, self.name, self.frames = win, name, []
        self.timer = QTimer()
        self.timer.timeout.connect(self.grab)

    # Grab one frame with its time
    def grab(self):
        self.frames.append((time.monotonic(), self.win.grabWindow()))

    # Start grabbing
    def start(self):
        self.timer.start(15)

    # Stop and save frames at even times
    def save(self):
        self.timer.stop()
        folder = OUT / self.name
        folder.mkdir(parents=True, exist_ok=True)
        t0, t1 = self.frames[0][0], self.frames[-1][0]
        n, j = int((t1 - t0) * FPS), 0
        for i in range(n):
            t = t0 + i / FPS
            while j + 1 < len(self.frames) and self.frames[j + 1][0] <= t:
                j += 1
            img = self.frames[j][1]
            img.setDevicePixelRatio(1)
            out = QImage(img.size(), QImage.Format.Format_RGB32)
            out.fill(BG)
            p = QPainter(out)
            p.drawImage(0, 0, img)
            p.end()
            out.save(str(folder / f"{i:04d}.png"))
        print(self.name, n, "frames", img.width(), "x", img.height())


# Record the setup window going from "Install" to done, without installing anything
def record_setup(app, done):
    from clipio.setup import window
    window.INSTALL_STEPS = [(label, lambda: None) for label, _ in window.INSTALL_STEPS]
    window.install.missing_helpers = lambda: []
    window.install.launch = lambda: None
    window.install.installed_version = lambda: ""
    from clipio.core import config
    _load = config.load
    config.load = lambda *a, **k: {**_load(*a, **k), "hotkey": "ctrl+shift+v"}
    ctl = window.SetupController()
    qmlRegisterSingletonInstance(QObject, "Clipio", 1, 0, "Backend", QObject())
    eng = QQmlApplicationEngine()
    eng.setInitialProperties({"setup": ctl})
    eng.load(str(window.UI))
    win = eng.rootObjects()[0]
    win.show()
    clip = Clip(win, "setup")
    QTimer.singleShot(300, clip.start)
    QTimer.singleShot(1700, ctl.start)
    QTimer.singleShot(6200, lambda: (clip.save(), win.hide(), done()))
    app._keep = (eng, ctl, clip)


# Record the panel: open, move down, search "git", pick it
def record_panel(app):
    from clipio.panel import PanelController
    panel = PanelController(app, service=lambda c: "ok" if c.startswith(("panel", "activate")) else "")
    capture.seed(panel.con)
    panel.load_ui()
    panel._center_window = lambda: None
    win = panel.engine.rootObjects()[0]
    rec = capture.Recorder(app, panel)
    clip = Clip(win, "panel")
    steps = [(100, clip.start), (200, panel.show), (1100, lambda: rec.key(Qt.Key.Key_Down)),
             (420, lambda: rec.key(Qt.Key.Key_Down)), (420, lambda: rec.key(Qt.Key.Key_Up)), (420, lambda: rec.key(Qt.Key.Key_Up)),
             *[(200, (lambda c=c: rec.type(c))) for c in "git"], (1500, lambda: None)]
    t = 0
    for d, a in steps:
        t += d
        QTimer.singleShot(t, a)
    QTimer.singleShot(t + 100, lambda: (clip.save(), app.quit()))
    app._keep2 = (panel, clip)


def main():
    app = QGuiApplication(sys.argv[:1])
    if sys.argv[1:] == ["setup"]:
        record_setup(app, app.quit)
    else:
        record_panel(app)
    app.exec()


if __name__ == "__main__":
    main()
