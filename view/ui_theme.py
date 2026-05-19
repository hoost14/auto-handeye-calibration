TOKENS = {
    "page_bg": "#EAF0F6",
    "page_bg_deep": "#DDE7F0",
    "page_bg_glow": "#F7FAFC",
    "header_bg": "#FFFFFF",
    "dark_panel_bg": "#0D1726",
    "dark_panel_bg_solid": "#0D1726",
    "dark_card_bg": "#FFFFFF",
    "dark_card_bg_2": "#F8FAFC",
    "dark_tile_bg": "#F3F6FA",
    "dark_input_bg": "#F8FAFC",
    "dark_border": "#D7DEE8",
    "dark_border_strong": "#9BCBD2",
    "light_border": "#D7DEE8",
    "input_border": "#CBD5E1",
    "accent": "#19C8D2",
    "accent_hover": "#22DDE8",
    "accent_pressed": "#0EA5B2",
    "accent_soft": "rgba(25, 200, 210, 0.16)",
    "accent_border": "rgba(25, 200, 210, 0.44)",
    "status_live": "#22C55E",
    "status_pending": "#F59E0B",
    "text_primary": "#0F172A",
    "text_secondary": "#334155",
    "text_muted": "#64748B",
    "text_dim": "#94A3B8",
    "setup_bg": "#F8FAFC",
    "setup_bg_soft": "#F1F5F9",
    "setup_card_bg": "rgba(248, 250, 252, 0.97)",
    "setup_text_primary": "#0F172A",
    "setup_text_secondary": "#334155",
    "setup_text_muted": "#64748B",
    "setup_input_bg": "#FFFFFF",
}

APP_STYLE_SHEET = f"""
QWidget#HandeyeCalib {{
    background-color: transparent;
    color: {TOKENS["text_primary"]};
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 14px;
}}

QFrame#pageBackdrop {{
    background-color: {TOKENS["page_bg"]};
    border: 1px solid #D4DEE9;
    border-radius: 24px;
}}

QFrame#headerFrame {{
    background-color: {TOKENS["header_bg"]};
    border: 1px solid {TOKENS["dark_border"]};
    border-radius: 18px;
    color: {TOKENS["text_primary"]};
}}

QFrame#leftSidebar {{
    background-color: #FFFFFF;
    border: 1px solid {TOKENS["dark_border"]};
    border-radius: 18px;
    color: {TOKENS["text_primary"]};
}}

QFrame#rightSidebar {{
    background-color: transparent;
    border: none;
}}

QFrame#cameraPanel {{
    background-color: {TOKENS["dark_panel_bg"]};
    border: 1px solid #243247;
    border-radius: 18px;
    color: #F8FAFC;
}}

QFrame#poseCard {{
    background-color: {TOKENS["dark_card_bg"]};
    border: 1px solid {TOKENS["dark_border"]};
    border-radius: 14px;
    color: {TOKENS["text_primary"]};
}}

QWidget#poseValueBlock {{
    background-color: {TOKENS["dark_tile_bg"]};
    border: 1px solid {TOKENS["dark_border"]};
    border-radius: 8px;
    color: {TOKENS["text_primary"]};
}}

QLabel#appTitle {{
    color: {TOKENS["text_primary"]};
    font-size: 20px;
    font-weight: 800;
}}

QLabel#cameraTitle,
QLabel#poseTitle {{
    color: {TOKENS["text_primary"]};
    font-size: 15px;
    font-weight: 800;
}}

QLabel#cameraTitle {{
    color: #F8FAFC;
}}

QLabel#poseAxis,
QLabel#poseUnit {{
    color: {TOKENS["text_muted"]};
    font-size: 10px;
    font-weight: 700;
}}

QLabel#poseValue {{
    color: {TOKENS["text_primary"]};
    font-size: 13px;
    font-weight: 800;
    font-family: "Consolas", "Menlo", "Monaco", monospace;
}}

QFrame#setupPanel {{
    background-color: #FFFFFF;
    border: 1px solid {TOKENS["dark_border"]};
    border-radius: 18px;
    color: {TOKENS["setup_text_primary"]};
}}

QFrame#infoPanel,
QFrame#resultPanel {{
    background-color: #FFFFFF;
    border: 1px solid {TOKENS["dark_border"]};
    border-radius: 14px;
    color: {TOKENS["text_primary"]};
}}

QFrame#resultMetricCard {{
    background-color: {TOKENS["dark_tile_bg"]};
    border: 1px solid {TOKENS["dark_border"]};
    border-radius: 8px;
    color: {TOKENS["text_primary"]};
}}

QLabel#setupTitle {{
    color: {TOKENS["setup_text_primary"]};
    font-size: 14px;
    font-weight: 800;
}}

QLabel#panelTitle {{
    color: {TOKENS["text_primary"]};
    font-size: 14px;
    font-weight: 800;
}}

QLabel#calibrationMessageContent,
QLabel#resultSummary {{
    color: {TOKENS["text_secondary"]};
    font-size: 11px;
    font-weight: 600;
}}

QLabel#calibrationStatusContent {{
    color: {TOKENS["accent_pressed"]};
    font-size: 15px;
    font-weight: 800;
}}

QLabel#resultQuality {{
    color: {TOKENS["accent_pressed"]};
    font-size: 12px;
    font-weight: 800;
}}

QLabel#resultQuality[empty="true"] {{
    color: {TOKENS["text_primary"]};
    font-size: 8px;
    font-weight: 700;
    font-family: "Consolas", "Menlo", "Monaco", monospace;
}}

QLabel#resultColumnTitle {{
    color: {TOKENS["text_muted"]};
    font-size: 10px;
    font-weight: 800;
}}

QLabel#resultMatrix {{
    color: {TOKENS["text_primary"]};
    font-size: 9px;
    font-weight: 800;
    font-family: "Consolas", "Menlo", "Monaco", monospace;
}}

QLabel#setupFieldLabel {{
    color: {TOKENS["setup_text_secondary"]};
    font-size: 11px;
    font-weight: 700;
}}

QMenu#cleanSelectMenu {{
    color: {TOKENS["setup_text_primary"]};
    background-color: #FFFFFF;
    border: 1px solid {TOKENS["input_border"]};
    border-radius: 9px;
    padding: 4px 0;
}}

QMenu#cleanSelectMenu::item {{
    min-height: 28px;
    padding: 4px 12px;
}}

QMenu#cleanSelectMenu::item:selected {{
    background-color: {TOKENS["accent_soft"]};
    color: {TOKENS["setup_text_primary"]};
}}

QMenu#cleanSelectMenu::indicator {{
    width: 0;
    height: 0;
}}

QPushButton#settings {{
    height: 32px;
    color: {TOKENS["setup_text_primary"]};
    background-color: #FFFFFF;
    border: 1px solid {TOKENS["input_border"]};
    border-radius: 8px;
    padding: 0 12px;
    font-size: 11px;
    font-weight: 700;
}}

QPushButton#settings:hover {{
    border-color: {TOKENS["accent_border"]};
    background-color: {TOKENS["setup_bg_soft"]};
}}

QPushButton#settings:disabled {{
    color: #CBD5E1;
    background-color: #FBFCFE;
    border-color: #E2E8F0;
}}

QPushButton#start {{
    height: 32px;
    color: #FFFFFF;
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {TOKENS["accent"]}, stop:1 {TOKENS["accent_pressed"]});
    border: 1px solid {TOKENS["accent_border"]};
    border-radius: 8px;
    padding: 0 12px;
    font-size: 11px;
    font-weight: 800;
}}

QPushButton#start:hover {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {TOKENS["accent_hover"]}, stop:1 {TOKENS["accent"]});
}}

QPushButton#start:pressed {{
    background-color: {TOKENS["accent_pressed"]};
}}

QPushButton#start:disabled {{
    color: rgba(255, 255, 255, 170);
    background-color: {TOKENS["accent_pressed"]};
}}

PillToolButton#minimize,
PillToolButton#exit {{
    color: {TOKENS["text_secondary"]};
    background-color: #F1F5F9;
    border: 1px solid {TOKENS["input_border"]};
    border-radius: 15px;
}}

PillToolButton#minimize:hover,
PillToolButton#exit:hover {{
    background-color: {TOKENS["accent_soft"]};
    border-color: {TOKENS["accent_border"]};
}}

QLabel#PixmapLabel {{
    background-color: #050B14;
    border: 1px solid #243247;
}}
"""

START_RUNNING_STYLE = f"""
#start {{
    height: 32px;
    color: #FFFFFF;
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #DC2626, stop:1 #B91C1C);
    border: 1px solid rgba(185, 28, 28, 0.55);
    border-radius: 8px;
    padding: 0 12px;
    font-size: 11px;
    font-weight: 800;
}}
#start:hover {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #EF4444, stop:1 #DC2626);
}}
#start:pressed {{
    background-color: #991B1B;
}}
#start:disabled {{
    color: rgba(255, 255, 255, 170);
    background-color: #991B1B;
}}
"""
