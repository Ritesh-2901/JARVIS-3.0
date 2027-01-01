"""Dark & Electric-Blue accessible JARVIS HUD color palette and Qt stylesheet."""

PALETTE = {
    "bg_deep": "#040812",
    "bg_panel": "#071021",
    "bg_card": "#0b1830",
    "bg_input": "#060e1c",
    "border": "#12426b",
    "border_glow": "#2ea8ff",
    "cyan": "#2ea8ff",      # Electric blue primary accent
    "blue": "#0077ff",
    "ice": "#eaf4ff",
    "muted": "#82a6c4",
    "amber": "#ffc107",
    "emerald": "#22e58b",
    "red": "#ff4560",
    "purple": "#7c9dff",
}

STATE_COLORS = {
    "idle": "#2ea8ff",
    "listening": "#22e58b",
    "thinking": "#ffc107",
    "speaking": "#4cc3ff",
    "confirming": "#ff9f1c",
    "error": "#ff4560",
    "stopped": "#ff1744",
}

STATE_LABELS = {
    "idle": "STANDBY",
    "listening": "LISTENING",
    "thinking": "PLANNING / THINKING",
    "speaking": "SPEAKING",
    "confirming": "WAITING FOR APPROVAL",
    "error": "FAILED / ALERT",
    "stopped": "STOPPED",
}

STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: {PALETTE['bg_deep']};
    color: {PALETTE['ice']};
    font-family: 'Segoe UI', 'Inter', sans-serif;
    font-size: 13px;
}}

QFrame#HudPanel {{
    background-color: {PALETTE['bg_panel']};
    border: 1px solid {PALETTE['border']};
    border-radius: 14px;
}}

QFrame#HudHeader {{
    background-color: #050c1a;
    border-bottom: 1px solid #2ea8ff66;
}}

QLabel#TitleLabel {{
    color: {PALETTE['cyan']};
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 4px;
}}

QLabel#SectionTitle {{
    color: {PALETTE['cyan']};
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2px;
    padding-bottom: 2px;
}}

QLabel#MutedLabel {{
    color: {PALETTE['muted']};
    font-size: 11px;
}}

QLineEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background-color: {PALETTE['bg_input']};
    color: {PALETTE['ice']};
    border: 1px solid {PALETTE['border']};
    border-radius: 10px;
    padding: 8px 12px;
    selection-background-color: #0077ff;
}}

QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QPushButton:focus {{
    border: 2px solid {PALETTE['cyan']};
}}

QPushButton {{
    background-color: #0d2240;
    color: {PALETTE['ice']};
    border: 1px solid #2ea8ff66;
    border-radius: 9px;
    padding: 7px 12px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: #143666;
    border: 1px solid {PALETTE['cyan']};
    color: #ffffff;
}}

QPushButton:pressed {{
    background-color: #0077ff55;
}}

QPushButton#PrimaryBtn {{
    background-color: #0077dd;
    border: 1px solid {PALETTE['cyan']};
    color: #ffffff;
    font-weight: 700;
}}

QPushButton#PrimaryBtn:hover {{
    background-color: #1a94ff;
}}

QPushButton#QuickPill {{
    background-color: #0a1b33;
    border: 1px solid #2ea8ff44;
    border-radius: 12px;
    padding: 4px 10px;
    font-size: 11px;
    color: #a7d9ff;
}}

QPushButton#QuickPill:hover {{
    background-color: #12315a;
    border: 1px solid {PALETTE['cyan']};
    color: #ffffff;
}}

QPushButton#EmergencyBtn {{
    background-color: #4a0a18;
    border: 2px solid {PALETTE['red']};
    border-radius: 10px;
    color: #ffd6de;
    font-weight: 800;
    letter-spacing: 1px;
    padding: 7px 14px;
}}

QPushButton#EmergencyBtn:hover {{
    background-color: #8f112c;
    color: #ffffff;
}}

QPushButton#ActiveToggle {{
    background-color: #0a3b2a;
    border: 1px solid {PALETTE['emerald']};
    color: #c2ffe0;
}}

QListWidget, QTableWidget {{
    background-color: transparent;
    border: none;
    outline: none;
}}

QListWidget::item {{
    background-color: {PALETTE['bg_card']};
    border: 1px solid #12426b88;
    border-radius: 8px;
    padding: 7px 9px;
    margin-bottom: 5px;
    color: {PALETTE['ice']};
}}

QListWidget::item:hover {{
    border: 1px solid {PALETTE['cyan']};
    background-color: #12294d;
}}

QTabWidget::pane {{
    border: 1px solid {PALETTE['border']};
    border-radius: 8px;
    background-color: {PALETTE['bg_panel']};
}}

QTabBar::tab {{
    background-color: #071326;
    color: {PALETTE['muted']};
    padding: 8px 16px;
    border: 1px solid #12426b;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 4px;
}}

QTabBar::tab:selected {{
    background-color: #0f2c54;
    color: {PALETTE['cyan']};
    border-color: {PALETTE['cyan']};
    font-weight: 700;
}}

QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollBar:vertical {{
    background: #060f1e;
    width: 8px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical {{
    background: #14507a;
    border-radius: 4px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background: {PALETTE['cyan']};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QCheckBox {{
    spacing: 8px;
    color: {PALETTE['ice']};
}}
"""
