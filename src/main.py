import sys
import datetime
import json
import os
import requests
import threading
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QLineEdit, QPushButton, QListWidget, QListWidgetItem,
                             QLabel, QTextBrowser, QFrame)
from PySide6.QtCore import Qt, QPoint, QTimer, QSize, QUrl, Signal, QObject
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QDesktopServices

# 기계공학 및 재료공학 분야 주요 Top-tier 저널 리스트 및 Impact Factor (2024 JCR 기준)
JOURNAL_IF = {
    "Nature": "50.5", "Science": "44.7", "Nature Materials": "38.5", "Nature Communications": "14.7", "Scientific Reports": "3.8",
    "Progress in Materials Science": "40.0", "Advanced Materials": "27.4", "Materials Today": "21.1", "Advanced Functional Materials": "19.0",
    "Matter": "17.3", "ACS Nano": "15.8", "Nano Letters": "9.1", "Acta Materialia": "8.3", "Composite Structures": "7.1",
    "Applied Energy": "11.0", "Energy Conversion and Management": "10.9", "Soft Robotics": "6.1",
    "Journal of the Mechanics and Physics of Solids": "5.0", "Journal of Fluid Mechanics": "3.9",
    "International Journal of Solids and Structures": "3.8", "Mechatronics": "3.1", "Journal of Mechanical Design": "3.0",
    "ASME": "3.0", "Bioinspiration & Biomimetics": "3.0", "IEEE/ASME Transactions on Mechatronics": "3.1"
}

TOP_JOURNALS = list(JOURNAL_IF.keys())
DATA_FILE = "data.json"

class SearchWorker(QObject):
    finished = Signal(list, str)

class AcornWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(100, 100)
        self.is_new_paper = False
        self.old_pos = None
        self.bubble = None
        self.detail_window = None
        self.load_data()
        self.check_timer = QTimer(self)
        self.check_timer.timeout.connect(self.check_schedule)
        self.check_timer.start(60000)
        QTimer.singleShot(1000, self.check_papers_for_alert)

    def load_data(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
            except:
                self.data = {"keywords": "Soft Robotics", "seen_ids": []}
        else:
            self.data = {"keywords": "Soft Robotics", "seen_ids": []}
            self.save_data()

    def save_data(self):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=4)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QBrush(QColor("#D2B48C")))
        painter.setPen(QPen(Qt.black, 1))
        painter.drawEllipse(25, 40, 50, 50)
        hat_color = QColor("#FF0000") if self.is_new_paper else QColor("#8B4513")
        painter.setBrush(QBrush(hat_color))
        painter.drawChord(20, 30, 60, 40, 0 * 16, 180 * 16)
        painter.setBrush(QBrush(QColor("#5D2906")))
        painter.drawRect(47, 25, 6, 10)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton: self.old_pos = event.globalPosition().toPoint()

    def mouseMoveEvent(self, event):
        if self.old_pos:
            delta = event.globalPosition().toPoint() - self.old_pos
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self.old_pos = event.globalPosition().toPoint()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self.old_pos: self.toggle_bubble()
            self.old_pos = None

    def toggle_bubble(self):
        if self.is_new_paper:
            self.is_new_paper = False
            self.update()
        if not self.bubble: self.bubble = BubbleWindow(self)
        if self.bubble.isVisible(): self.bubble.hide()
        else:
            self.update_bubble_position()
            self.bubble.show()
            self.bubble.manual_search()

    def update_bubble_position(self):
        if self.bubble: self.bubble.move(self.x() + 80, self.y() - 380)

    def moveEvent(self, event):
        super().moveEvent(event)
        self.update_bubble_position()

    def check_schedule(self):
        now = datetime.datetime.now()
        if now.hour == 9 and now.minute == 0: self.check_papers_for_alert()

    def check_papers_for_alert(self):
        keywords = self.data.get("keywords", "")
        if not keywords: return
        url = f"https://api.semanticscholar.org/graph/v1/paper/search?query={keywords}&limit=5&fields=paperId"
        try:
            response = requests.get(url, timeout=5)
            data = response.json()
            if "data" in data:
                current_ids = [p['paperId'] for p in data['data']]
                seen_ids = self.data.get("seen_ids", [])
                if any(pid not in seen_ids for pid in current_ids):
                    self.is_new_paper = True
                    self.update()
        except: pass

class BubbleWindow(QWidget):
    def __init__(self, parent_acorn):
        super().__init__()
        self.parent_acorn = parent_acorn
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(380, 480)
        
        layout = QVBoxLayout(self)
        self.frame = QFrame()
        self.frame.setStyleSheet("QFrame { background-color: #FFFFFF; border-radius: 20px; border: 3px solid #8B4513; }")
        frame_layout = QVBoxLayout(self.frame)
        
        title_label = QLabel("Scholar Scout - 최신 논문")
        title_label.setStyleSheet("border: none; font-weight: bold; color: #8B4513; font-size: 14px;")
        frame_layout.addWidget(title_label)
        
        header = QHBoxLayout()
        self.keyword_input = QLineEdit(self.parent_acorn.data["keywords"])
        self.keyword_input.setStyleSheet("border: 1px solid gray; padding: 5px; border-radius: 5px;")
        self.search_btn = QPushButton("검색")
        self.search_btn.setStyleSheet("background-color: #8B4513; color: white; padding: 5px; border-radius: 5px;")
        self.search_btn.clicked.connect(self.manual_search)
        header.addWidget(self.keyword_input)
        header.addWidget(self.search_btn)
        frame_layout.addLayout(header)
        
        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("QListWidget { border: none; background: #FFF9F5; } QListWidget::item { padding: 10px; border-bottom: 1px solid #EEE; }")
        self.list_widget.itemClicked.connect(self.show_detail)
        frame_layout.addWidget(self.list_widget)
        
        close_btn = QPushButton("닫기")
        close_btn.clicked.connect(self.hide)
        frame_layout.addWidget(close_btn)
        layout.addWidget(self.frame)
        
        self.papers = []
        self.worker = SearchWorker()
        self.worker.finished.connect(self.on_search_finished)

    def manual_search(self):
        keyword = self.keyword_input.text()
        if not keyword: return
        self.search_btn.setEnabled(False)
        self.list_widget.clear()
        self.list_widget.addItem("🚀 최신 논문을 찾는 중입니다...")
        threading.Thread(target=self.run_search_thread, args=(keyword,), daemon=True).start()

    def run_search_thread(self, keyword):
        today = datetime.date.today()
        # 1주일 검색
        res, msg = self.fetch(keyword, f"{(today - datetime.timedelta(days=7)).isoformat()}:{today.isoformat()}")
        if not res:
            # 1개월 확장
            res, msg = self.fetch(keyword, f"{(today - datetime.timedelta(days=30)).isoformat()}:{today.isoformat()}")
            if not res: msg = "❌ 최근 1개월 내 결과가 없습니다."
        self.worker.finished.emit(res, msg)

    def fetch(self, kw, dr):
        url = f"https://api.semanticscholar.org/graph/v1/paper/search?query={kw}&limit=15&publicationDateOrYear={dr}&fields=title,authors,year,venue,openAccessPdf,abstract,paperId"
        try:
            r = requests.get(url, timeout=10)
            return r.json().get("data", []), ""
        except: return [], "❌ 연결 오류가 발생했습니다."

    def on_search_finished(self, papers, msg):
        self.search_btn.setEnabled(True)
        self.list_widget.clear()
        if msg: self.list_widget.addItem(msg)
        if papers:
            self.papers = papers
            seen = self.parent_acorn.data["seen_ids"]
            for p in self.papers:
                venue = p.get("venue") or ""
                if_val = "-"
                for tj, v in JOURNAL_IF.items():
                    if tj.lower() in venue.lower():
                        if_val = v; break
                oa = p.get("openAccessPdf") is not None
                item = QListWidgetItem(f"[IF: {if_val}] {'[🔓 OA]' if oa else '[🔒]'} [{p.get('year','-')}] {p.get('title')}")
                if if_val != "-":
                    item.setForeground(QColor("#D35400"))
                    item.setFont(QFont("Malgun Gothic", 10, QFont.Bold))
                if oa: item.setBackground(QColor("#E8F8F5"))
                self.list_widget.addItem(item)
                if p['paperId'] not in seen: seen.append(p['paperId'])
            self.parent_acorn.data["seen_ids"] = seen[-100:]
            self.parent_acorn.save_data()

    def show_detail(self, item):
        idx = self.list_widget.row(item)
        if 0 <= idx < len(self.papers):
            if self.parent_acorn.detail_window: self.parent_acorn.detail_window.close()
            self.parent_acorn.detail_window = DetailWindow(self.papers[idx])
            self.parent_acorn.detail_window.show()

class DetailWindow(QWidget):
    def __init__(self, paper):
        super().__init__()
        self.setWindowTitle("논문 상세 정보")
        self.setMinimumSize(800, 650)
        layout = QVBoxLayout(self)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(False)
        self.browser.anchorClicked.connect(lambda url: QDesktopServices.openUrl(url))
        
        oa = paper.get("openAccessPdf")
        html = f"<div style='font-family: \"Malgun Gothic\", sans-serif; padding: 15px; line-height: 1.6;'>"
        html += f"<h1 style='color: #4E342E; font-size: 24px;'>{paper.get('title')}</h1>"
        html += f"<p style='font-size: 16px;'><b>저널:</b> <span style='color: #D35400; font-weight: bold;'>{paper.get('venue','Unknown')}</span> ({paper.get('year','-')})</p>"
        html += f"<p><a href='https://www.semanticscholar.org/paper/{paper.get('paperId')}' style='color: #2980B9;'>[🔍 상세 페이지 보기]</a></p>"
        if oa: html += f"<p style='background: #E8F8F5; padding: 10px; color: #145A32; font-weight: bold;'>🔓 [PDF 확인] <a href='{oa.get('url')}' style='color: #27AE60;'>바로 읽기</a></p>"
        else: html += f"<p style='background: #FDEDEC; padding: 10px; color: #943126;'>🔒 [PDF 없음] 유료 저널이거나 링크가 없습니다.</p>"
        html += f"<hr><p style='font-size: 16px; text-align: justify;'>{paper.get('abstract','No abstract.')}</p></div>"
        self.browser.setHtml(html)
        layout.addWidget(self.browser)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(QFont("Malgun Gothic", 10))
    acorn = AcornWidget()
    acorn.show()
    acorn.move(app.primaryScreen().geometry().width() - 150, app.primaryScreen().geometry().height() - 200)
    sys.exit(app.exec())
