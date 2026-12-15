# The interactive globe popup. Imported lazily, since it pulls in WebEngine.

import json
import time

from PyQt6.QtCore import (  # type: ignore
    QFile,
    QIODevice,
    QObject,
    QPoint,
    Qt,
    pyqtSignal,
    pyqtSlot,
)
from PyQt6.QtGui import QColor, QHideEvent  # type: ignore
from PyQt6.QtWebChannel import QWebChannel  # type: ignore
from PyQt6.QtWebEngineCore import QWebEngineScript  # type: ignore
from PyQt6.QtWebEngineWidgets import QWebEngineView  # type: ignore
from PyQt6.QtWidgets import QVBoxLayout, QWidget  # type: ignore

from rolltv.data import data

html = """
<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">

    <style>
        body { margin: 0; padding: 0; background-color: #1A1B26; overflow: hidden; }
        #hover-tooltip { position: absolute; top: 14px; left: 16px; color: #E2E2E2; font-family: Roboto, sans-serif; font-weight: bold; pointer-events: none; z-index: 10; font-size: 18px }
        #close-btn { position: absolute; top: 10px; right: 10px; width: 30px; height: 30px; padding: 0; z-index: 10; border-radius: 15px; border: 1px solid #3B4261; background: rgba(36, 40, 59, 0.9); color: #E2E2E2; font-size: 18px; line-height: 26px; cursor: pointer }
        #close-btn:hover { background: #7AA2F7; border-color: #7AA2F7; color: #1A1B26 }
    </style>

    <script>
        console.warn = function() {};
        console.log = function() {};
        console.info = function() {};
    </script>

    <script src="https://unpkg.com/globe.gl"></script>
    <script src="https://unpkg.com/d3"></script>
</head>

<body>
    <button id="close-btn" title="Close">&times;</button>
    <div id="hover-tooltip"></div>
    <div id="globeViz"></div>

    <script>
        let activeCountryCode = __INITIAL_COUNTRY__;
        let appliedCountryCode = null;
        let countriesData = null;
        let activeCountryName = "";
        let currentHover = null;
        let isUserDragging = false;
        let hasUserDragged = false;

        // The Python side registers a "bridge" object on the web channel.
        if (typeof QWebChannel !== "undefined" && typeof qt !== "undefined") {
            new QWebChannel(qt.webChannelTransport, channel => {
                window.bridge = channel.objects.bridge;
            });
        }

        function closeGlobe() {
            if (window.bridge) {
                window.bridge.close_globe();
            }
        }

        document.getElementById("close-btn").addEventListener("click", closeGlobe);

        window.addEventListener("keydown", event => {
            if (event.key === "Escape") {
                closeGlobe();
            }
        });

        const globeEl = document.getElementById("globeViz");

        globeEl.addEventListener("pointerdown", () => {
            isUserDragging = true;
            hasUserDragged = true;
        });

        window.addEventListener("pointerup", () => {
            isUserDragging = false;
        });

        window.addEventListener("pointercancel", () => {
            isUserDragging = false;
        });

        window.setCountry = function(code, isInitial = false) {
            const nextCode = code ? code.toUpperCase() : null;

            if (window.worldInstance && countriesData && nextCode === appliedCountryCode) {
                return;
            }

            activeCountryCode = nextCode;
            activeCountryName = "";

            if (window.worldInstance && countriesData) {
                appliedCountryCode = activeCountryCode;
                window.worldInstance.polygonCapColor(d => isMatch(d) ? "lightgreen" : "#33467C");

                if (activeCountryCode) {
                    const matched = countriesData.find(isMatch);

                    if (matched) {
                        activeCountryName = matched.properties.ADMIN;
                        const allowMove = isInitial ? !hasUserDragged : !isUserDragging;

                        if (allowMove && typeof d3 !== 'undefined') {
                            const centroid = d3.geoCentroid(matched);
                            const currentPov = window.worldInstance.pointOfView();
                            window.worldInstance.pointOfView({ lat: centroid[1], lng: centroid[0], altitude: currentPov.altitude }, 1000);
                        }
                    }
                }

                if (!currentHover) {
                    const tooltip = document.getElementById("hover-tooltip");
                    tooltip.innerText = activeCountryName;
                }
            }
        };

        function isMatch(d) {
            if (!activeCountryCode) return false;
            return d.properties.ISO_A2 === activeCountryCode ||
                   d.properties.ISO_A2_EH === activeCountryCode ||
                   d.properties.WB_A2 === activeCountryCode;
        }

        fetch("https://raw.githubusercontent.com/vasturiano/globe.gl/master/example/datasets/ne_110m_admin_0_countries.geojson")
            .then(res => res.json())
            .then(countries => {
                countriesData = countries.features;
                const world = Globe()
                    (document.getElementById("globeViz"))
                    .backgroundColor("#1A1B26")
                    .showAtmosphere(true)
                    .atmosphereColor("#7AA2F7")
                    .globeImageUrl("https://unpkg.com/three-globe/example/img/earth-dark.jpg")
                    .polygonsData(countries.features)
                    .polygonAltitude(0.01)
                    .polygonCapColor(d => isMatch(d) ? "lightgreen" : "#33467C")
                    .polygonSideColor(() => "#1F2335")
                    .polygonStrokeColor(() => "#7AA2F7")

                    .onPolygonHover(hoverD => {
                        currentHover = hoverD;
                        world.polygonCapColor(d => isMatch(d) ? "lightgreen" : (d === hoverD ? "#7AA2F7" : "#33467C"));
                        const tooltip = document.getElementById("hover-tooltip");
                        tooltip.innerText = hoverD ? hoverD.properties.ADMIN : activeCountryName;
                    })

                    .onPolygonClick(clickedPoly => {
                        if (window.bridge) {
                            const props = clickedPoly.properties || {};
                            const candidates = [props.ISO_A2, props.ISO_A2_EH, props.WB_A2];
                            const code = candidates.find(c => typeof c === "string" && c.length === 2 && c !== "-99") || "";
                            const name = props.ADMIN || "";
                            const payload = code ? `${code}|${name}` : name;
                            window.bridge.select_country(payload);
                        }
                    })

                    .polygonsTransitionDuration(300);

                world.controls().autoRotate = false;
                world.controls().autoRotateSpeed = 1.0;
                window.worldInstance = world;

                if (activeCountryCode) {
                    window.setCountry(activeCountryCode, true);
                }

                world.width(window.innerWidth);
                world.height(window.innerHeight);

                window.addEventListener("resize", () => {
                    world.width(window.innerWidth);
                    world.height(window.innerHeight);
                });
            });
    </script>
</body>
</html>
"""


# Exposed to the page's JavaScript as window.bridge.
class GlobeBridge(QObject):  # type: ignore
    country_selected = pyqtSignal(str)
    close_requested = pyqtSignal()

    @pyqtSlot(str)  # type: ignore
    def select_country(self, payload: str) -> None:
        self.country_selected.emit(payload)

    @pyqtSlot()  # type: ignore
    def close_globe(self) -> None:
        self.close_requested.emit()


def channel_script() -> QWebEngineScript:
    """User script that defines QWebChannel in the page before its own scripts run."""
    source = ""
    js_file = QFile(":/qtwebchannel/qwebchannel.js")

    if js_file.open(QIODevice.OpenModeFlag.ReadOnly):
        source = bytes(js_file.readAll()).decode("utf-8")
        js_file.close()

    script = QWebEngineScript()
    script.setName("qwebchannel")
    script.setSourceCode(source)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    return script


# Popup showing the globe. Clicking anywhere outside of it dismisses it.
class Globe(QWidget):  # type: ignore
    def __init__(self, initial_country: str) -> None:
        super().__init__(None, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.hidden_at = 0.0
        self.resize(720, 540)
        self.setStyleSheet(f"background-color: {data.border_hover};")
        layout = QVBoxLayout(self)

        # The 1px margin shows the widget's own background as a border.
        layout.setContentsMargins(1, 1, 1, 1)

        self.view = QWebEngineView(self)
        layout.addWidget(self.view)
        self.bridge = GlobeBridge(self)
        self.channel = QWebChannel(self)
        self.channel.registerObject("bridge", self.bridge)
        self.page = self.view.page()

        if self.page is None:
            return

        self.page.setBackgroundColor(QColor(data.bg_color))
        self.page.setWebChannel(self.channel)
        scripts = self.page.scripts()

        if scripts is not None:
            scripts.insert(channel_script())

        initial_country_js = (
            json.dumps(initial_country.upper()) if initial_country else "null"
        )

        self.view.setHtml(html.replace("__INITIAL_COUNTRY__", initial_country_js))

    def set_country(self, code: str) -> None:
        """Highlight a country and rotate the globe to it."""

        if self.page is not None:
            self.page.runJavaScript(
                f"if (window.setCountry) window.setCountry({json.dumps(code)});"
            )

    def popup_at(self, anchor: QWidget) -> None:
        """Open just below a widget, right edges aligned, kept inside its screen."""
        corner = anchor.mapToGlobal(QPoint(anchor.width(), anchor.height() + 8))
        x = corner.x() - self.width()
        y = corner.y()
        screen = anchor.screen()

        if screen is not None:
            area = screen.availableGeometry()
            x = max(area.left(), min(x, area.right() - self.width()))
            y = max(area.top(), min(y, area.bottom() - self.height()))

        self.move(x, y)
        self.show()

    def just_closed(self) -> bool:
        """True right after the popup was dismissed."""
        return time.monotonic() - self.hidden_at < 0.3

    def hideEvent(self, a0: QHideEvent | None) -> None:
        self.hidden_at = time.monotonic()
        super().hideEvent(a0)
