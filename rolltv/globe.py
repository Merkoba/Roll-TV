# Standalone pywebview process launched by the player; it talks back over IPC.

import sys
import json
import webview
import os
import threading
import logging
from typing import Any

from rolltv.ipc import send_ipc_message


class Api:
    """Methods exposed to the page's JavaScript as window.pywebview.api."""

    def __init__(self, app_name: str) -> None:
        self.app_name = app_name

    def select_country(self, name: str) -> None:
        send_ipc_message(self.app_name, f"COUNTRY:{name}")


def stdin_listener(window: Any) -> None:
    """Apply COUNTRY:<code> lines from the player; close when stdin closes."""

    try:
        for line in sys.stdin:
            line = line.strip()

            if not line.startswith("COUNTRY:"):
                continue

            code = json.dumps(line.split(":", 1)[1])

            try:
                window.evaluate_js(f"if (window.setCountry) window.setCountry({code});")
            except Exception:
                pass
    except Exception:
        pass

    try:
        window.destroy()
    except Exception:
        pass


html = """
<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">

    <style>
        body { margin: 0; padding: 0; background-color: #1A1B26; overflow: hidden; }
        #hover-tooltip { position: absolute; top: 10px; right: 15px; color: white; font-family: sans-serif; pointer-events: none; z-index: 10; font-size: 20px }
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
                        if (window.pywebview) {
                            const props = clickedPoly.properties || {};
                            const candidates = [props.ISO_A2, props.ISO_A2_EH, props.WB_A2];
                            const code = candidates.find(c => typeof c === "string" && c.length === 2 && c !== "-99") || "";
                            const name = props.ADMIN || "";
                            const payload = code ? `${code}|${name}` : name;
                            window.pywebview.api.select_country(payload);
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

if __name__ == "__main__":
    # Silence pywebview logger and GTK import warnings
    logging.getLogger("pywebview").setLevel(logging.CRITICAL)

    if sys.platform.startswith("linux") and os.environ.get("WAYLAND_DISPLAY"):
        os.environ.setdefault("QT_QPA_PLATFORM", "wayland;xcb")

    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-logging"
    os.environ["WEBKIT_DISABLE_DMABUF_RENDERER"] = "1"
    os.environ["WEBKIT_DISABLE_COMPOSITING_MODE"] = "1"
    # Usage: globe.py <app_name> [initial_country_code]
    app_name = sys.argv[1] if len(sys.argv) >= 2 else "rolltv"
    initial_country = sys.argv[2] if len(sys.argv) >= 3 else ""

    initial_country_js = (
        json.dumps(initial_country.upper()) if initial_country else "null"
    )

    rendered_html = html.replace("__INITIAL_COUNTRY__", initial_country_js)
    api = Api(app_name)

    window = webview.create_window(
        "World",
        html=rendered_html,
        js_api=api,
        width=800,
        height=600,
        frameless=True,
        easy_drag=False,
        on_top=True,
        background_color="#1A1B26",
    )

    script_dir = os.path.dirname(os.path.abspath(__file__))
    icon_path = os.path.join(script_dir, "icon.png")
    threading.Thread(target=stdin_listener, args=(window,), daemon=True).start()

    if os.path.exists(icon_path):
        webview.start(icon=icon_path)
    else:
        webview.start()

    os._exit(0)
