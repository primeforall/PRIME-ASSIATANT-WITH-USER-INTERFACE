import sys
import json
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QTextEdit,
    QPushButton, QVBoxLayout, QHBoxLayout, QMessageBox
)

FILE_NAME = "brain.json"

# Load JSON data
def load_data():
    try:
        with open(FILE_NAME, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"intents": []}

# Save JSON data
def save_data(data):
    with open(FILE_NAME, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

class CommandManager(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Command Manager - brain.json")
        self.setGeometry(300, 200, 500, 350)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Command Tag
        tag_layout = QHBoxLayout()
        tag_label = QLabel("Command Tag:")
        self.tag_input = QLineEdit()
        tag_layout.addWidget(tag_label)
        tag_layout.addWidget(self.tag_input)
        layout.addLayout(tag_layout)

        # Patterns
        pattern_layout = QHBoxLayout()
        pattern_label = QLabel("Patterns (comma separated):")
        self.pattern_input = QLineEdit()
        pattern_layout.addWidget(pattern_label)
        pattern_layout.addWidget(self.pattern_input)
        layout.addLayout(pattern_layout)

        # Code
        code_label = QLabel("Python Code (single line):")
        self.code_input = QTextEdit()
        self.code_input.setFixedHeight(80)
        layout.addWidget(code_label)
        layout.addWidget(self.code_input)

        # Buttons
        button_layout = QHBoxLayout()
        add_button = QPushButton("Add Command")
        add_button.clicked.connect(self.add_command)
        button_layout.addStretch()
        button_layout.addWidget(add_button)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def add_command(self):
        tag = self.tag_input.text().strip()
        patterns = [p.strip() for p in self.pattern_input.text().split(",") if p.strip()]
        code = self.code_input.toPlainText().strip()

        if not tag or not patterns or not code:
            QMessageBox.warning(self, "Error", "All fields must be filled!")
            return

        data = load_data()

        # Add new intent
        new_intent = {
            "tag": tag,
            "patterns": patterns,
            "code": code
        }
        data["intents"].append(new_intent)
        save_data(data)

        QMessageBox.information(self, "Success", "✅ Command added successfully!")

        # Clear inputs
        self.tag_input.clear()
        self.pattern_input.clear()
        self.code_input.clear()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CommandManager()
    window.show()
    sys.exit(app.exec())