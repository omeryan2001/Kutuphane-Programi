"""Uygulamanin ortak Qt stil tanimlari."""

UYGULAMA_STILI = """
QWidget {
    background-color: #F3F5F7;
    color: #172033;
    font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
    font-size: 14px;
}

QLabel#okulBasligi {
    color: #132A4F;
    font-size: 34px;
    font-weight: 800;
}

QLabel#kulupBasligi {
    color: #315986;
    font-size: 24px;
    font-weight: 600;
}

QLabel#girisAltBilgi {
    color: #64748b;
    font-size: 12px;
    padding-top: 4px;
}

QLabel#bilgiMetni {
    color: #526173;
    font-size: 16px;
}

QLabel#formBasligi {
    color: #132A4F;
    font-size: 22px;
    font-weight: 700;
}

QLabel#oturumBilgisi {
    color: #315986;
    font-size: 15px;
    font-weight: 600;
}

QLabel#yardimMetni {
    color: #6B7280;
    font-size: 12px;
}

QLineEdit {
    min-height: 38px;
    padding: 5px 10px;
    border: 1px solid #C8D0DA;
    border-radius: 7px;
    background-color: #FFFFFF;
    selection-background-color: #315986;
}

QLineEdit:focus {
    border: 2px solid #315986;
}

QPushButton {
    min-height: 44px;
    padding: 8px 18px;
    border: none;
    border-radius: 8px;
    background-color: #173B67;
    color: #FFFFFF;
    font-size: 15px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #24558D;
}

QPushButton:pressed {
    background-color: #102B4C;
}

QPushButton#ikincilDugme {
    background-color: #E5E9EE;
    color: #26364B;
    border: 1px solid #C8D0DA;
}

QLabel#dashboardSchool {
    color: #132A4F;
    font-size: 28px;
    font-weight: 800;
}

QLabel#dashboardClub {
    color: #315986;
    font-size: 18px;
    font-weight: 600;
}

QFrame#userBox {
    background-color: #FFFFFF;
    border: 1px solid #D8DEE6;
    border-radius: 9px;
}

QLabel#userName {
    color: #172033;
    font-size: 15px;
    font-weight: 700;
}

QLabel#userRole {
    color: #66768A;
    font-size: 12px;
}

QLineEdit#quickSearch {
    min-height: 45px;
    padding-left: 15px;
    font-size: 15px;
}

QPushButton#searchButton {
    min-height: 45px;
}

QFrame#statCard {
    background-color: #FFFFFF;
    border: 1px solid #DCE2E9;
    border-radius: 8px;
}

QLabel#statValue {
    color: #152944;
    font-size: 25px;
    font-weight: 800;
}

QLabel#statTitle {
    color: #66768A;
    font-size: 12px;
}

QLabel#sectionTitle {
    color: #172033;
    font-size: 19px;
    font-weight: 700;
}

QLabel#pageTitle {
    color: #132A4F;
    font-size: 24px;
    font-weight: 800;
}

QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F5F7FA;
    border: 1px solid #D8DEE6;
    border-radius: 7px;
    gridline-color: #E5E9EE;
    selection-background-color: #DCE9F7;
    selection-color: #172033;
}

QHeaderView::section {
    background-color: #173B67;
    color: #FFFFFF;
    padding: 8px;
    border: none;
    font-weight: 700;
}

QComboBox, QSpinBox, QDateEdit, QTextEdit {
    min-height: 34px;
    padding: 4px 8px;
    border: 1px solid #C8D0DA;
    border-radius: 7px;
    background-color: #FFFFFF;
}

QPushButton#menuButton {
    background-color: #FFFFFF;
    border: 1px solid #D8DEE6;
    border-radius: 11px;
    text-align: left;
}

QPushButton#menuButton:hover {
    background-color: #F7FAFD;
    border: 2px solid #315986;
}

QPushButton#menuButton:disabled {
    background-color: #E9EDF1;
    border: 1px solid #D5DAE0;
}

QLabel#menuSymbol {
    background-color: #173B67;
    color: #FFFFFF;
    border-radius: 19px;
    font-size: 17px;
    font-weight: 800;
}

QLabel#menuTitle {
    color: #172033;
    font-size: 16px;
    font-weight: 700;
}

QLabel#menuDescription {
    color: #66768A;
    font-size: 12px;
}

QStatusBar {
    background-color: #132A4F;
    color: #FFFFFF;
}

QLabel#aiPrivacy {
    background-color: #E8F5EE;
    color: #17603A;
    border: 1px solid #A7D7BD;
    border-radius: 8px;
    padding: 10px;
    font-weight: 600;
}
"""
UYGULAMA_STILI += """QLabel#menuTitle, QLabel#menuDescription, QLabel#statValue, QLabel#statTitle {background:transparent;}"""
