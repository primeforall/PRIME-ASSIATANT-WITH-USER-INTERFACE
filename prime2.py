import sys
import os
import json
import numpy as np
import webbrowser
import socket
import platform
import psutil
import subprocess
import pyperclip
import pyttsx3
import speech_recognition as sr
from datetime import datetime
import requests
from urllib.parse import quote
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLineEdit, QPushButton, QListWidget, QLabel,
    QComboBox, QSlider, QCheckBox, QProgressBar, QFrame, QSplitter,
    QSystemTrayIcon, QMenu, QMessageBox, QInputDialog, QDialog,
    QTabWidget, QGroupBox, QDialogButtonBox, QFormLayout,
    QLineEdit as QLineEditWidget
)
from PyQt6.QtCore import QTimer, Qt, QThread, pyqtSignal, QSettings
from PyQt6.QtGui import QFont, QTextCursor, QIcon, QAction

from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import hashlib
import threading
import queue
import time
from functools import lru_cache

# Try to import ollama for phi3 (with error handling)
OLLAMA_AVAILABLE = False
try:
    import ollama
    try:
        ollama.list()
        OLLAMA_AVAILABLE = True
        print("✓ Ollama is available")
    except Exception as e:
        print(f"⚠️ Ollama is installed but not running: {e}")
except ImportError:
    print("⚠️ Ollama not installed. AI features will be disabled.")

# -----------------------------
# CONSTANTS AND CONFIGURATION
# -----------------------------

BRAIN_PATH = r"C:\Users\gokul\Desktop\PRIME -OCTOPUS\brain.json"
WEATHER_API_KEY = "9ceb0dcb5738add7fc2280196e3765fe"
NEWS_API_KEY = "your_gnews_api_key"
CACHE_SIZE = 100
CACHE_EXPIRY = 3600

# User profile settings file
USER_PROFILE_PATH = "user_profile.json"

# -----------------------------
# USER PROFILE MANAGER
# -----------------------------

class UserProfile:
    def __init__(self):
        self.profile_file = USER_PROFILE_PATH
        self.data = self.load_profile()
        
    def load_profile(self):
        """Load user profile from file"""
        default_profile = {
            "name": "User",
            "preferences": {
                "greeting": True,
                "remember_context": True,
                "temperature_unit": "celsius",
                "default_city": "London"
            },
            "memories": []
        }
        
        try:
            if os.path.exists(self.profile_file):
                with open(self.profile_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data
            else:
                return default_profile
        except:
            return default_profile
            
    def save_profile(self):
        """Save user profile to file"""
        try:
            with open(self.profile_file, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=4, ensure_ascii=False)
            return True
        except:
            return False
            
    def get_name(self):
        return self.data.get("name", "User")
        
    def set_name(self, name):
        self.data["name"] = name
        self.save_profile()
        
    def add_memory(self, memory):
        """Add a memory to user's profile"""
        self.data["memories"].append({
            "memory": memory,
            "timestamp": datetime.now().isoformat()
        })
        # Keep only last 50 memories
        if len(self.data["memories"]) > 50:
            self.data["memories"] = self.data["memories"][-50:]
        self.save_profile()
        
    def get_memories(self):
        return self.data.get("memories", [])
        
    def get_preference(self, key, default=None):
        return self.data.get("preferences", {}).get(key, default)
        
    def set_preference(self, key, value):
        if "preferences" not in self.data:
            self.data["preferences"] = {}
        self.data["preferences"][key] = value
        self.save_profile()
        
    def get_default_city(self):
        return self.get_preference("default_city", "London")
        
    def get_temperature_unit(self):
        return self.get_preference("temperature_unit", "celsius")

# -----------------------------
# PERSONALIZED AI MANAGER
# -----------------------------

class PersonalizedAIManager:
    def __init__(self, user_profile):
        self.user_profile = user_profile
        self.conversation_history = []
        self.user_name = user_profile.get_name()
        self.system_prompt = self.create_system_prompt()
        self.add_message("system", self.system_prompt)
        
    def create_system_prompt(self):
        """Create personalized system prompt"""
        name = self.user_name
        return f"""You are Octopus AI Assistant, a helpful, friendly virtual assistant for {name}.

Your personality:
- Friendly and enthusiastic
- Use the user's name ({name}) occasionally in conversations
- Be helpful and concise
- Remember context from previous messages

About {name}:
- You know their name is {name}
- Be respectful and professional
- Offer help with tasks like weather, news, system commands, etc.

Keep responses natural and engaging. Use emojis occasionally to make conversations friendly."""
        
    def add_message(self, role, content):
        self.conversation_history.append({"role": role, "content": content})
        if len(self.conversation_history) > 20:
            self.conversation_history = [self.conversation_history[0]] + self.conversation_history[-19:]
            
    def update_user_name(self, new_name):
        """Update system prompt when user name changes"""
        self.user_name = new_name
        self.system_prompt = self.create_system_prompt()
        # Replace system message
        for i, msg in enumerate(self.conversation_history):
            if msg["role"] == "system":
                self.conversation_history[i] = {"role": "system", "content": self.system_prompt}
                break
                
    def get_response(self, user_input, context=None):
        if not OLLAMA_AVAILABLE:
            return None
            
        try:
            self.add_message("user", user_input)
            
            messages = self.conversation_history.copy()
            if context:
                messages.insert(1, {"role": "system", "content": f"Context: {context}"})
            
            response = ollama.chat(
                model="phi3",
                messages=messages,
                options={
                    "temperature": 0.7,
                    "num_predict": 300
                }
            )
            
            ai_response = response["message"]["content"]
            self.add_message("assistant", ai_response)
            return ai_response
            
        except Exception as e:
            print(f"AI Error: {e}")
            return None
            
    def clear_history(self):
        self.conversation_history = [{"role": "system", "content": self.system_prompt}]

# -----------------------------
# PERSONALIZATION DIALOG
# -----------------------------

class PersonalizationDialog(QDialog):
    def __init__(self, parent=None, user_profile=None):
        super().__init__(parent)
        self.user_profile = user_profile
        self.setWindowTitle("Personalize Your Assistant")
        self.setModal(True)
        self.setMinimumWidth(500)
        
        self.setup_ui()
        self.load_current_settings()
        
    def setup_ui(self):
        layout = QVBoxLayout()
        
        # Title
        title = QLabel("🎨 Personalize Your Assistant")
        title.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        layout.addWidget(title)
        
        # Form layout
        form_layout = QFormLayout()
        
        # Name
        self.name_input = QLineEditWidget()
        self.name_input.setPlaceholderText("Enter your name")
        form_layout.addRow("Your Name:", self.name_input)
        
        # Default city
        self.city_input = QLineEditWidget()
        self.city_input.setPlaceholderText("e.g., London, New Delhi, Tokyo")
        form_layout.addRow("Default City:", self.city_input)
        
        # Temperature unit
        self.temp_unit_combo = QComboBox()
        self.temp_unit_combo.addItems(["Celsius (°C)", "Fahrenheit (°F)"])
        form_layout.addRow("Temperature Unit:", self.temp_unit_combo)
        
        # Greeting preference
        self.greeting_checkbox = QCheckBox("Show personalized greeting on startup")
        form_layout.addRow("", self.greeting_checkbox)
        
        # Remember context
        self.context_checkbox = QCheckBox("Remember conversation context")
        form_layout.addRow("", self.context_checkbox)
        
        layout.addLayout(form_layout)
        
        # Memories section
        memories_group = QGroupBox("Memories")
        memories_layout = QVBoxLayout()
        
        self.memories_list = QListWidget()
        memories_layout.addWidget(self.memories_list)
        
        add_memory_btn = QPushButton("➕ Add Memory")
        add_memory_btn.clicked.connect(self.add_memory)
        memories_layout.addWidget(add_memory_btn)
        
        clear_memories_btn = QPushButton("🗑️ Clear All Memories")
        clear_memories_btn.clicked.connect(self.clear_memories)
        memories_layout.addWidget(clear_memories_btn)
        
        memories_group.setLayout(memories_layout)
        layout.addWidget(memories_group)
        
        # Buttons
        button_box = QDialogButtonBox()
        save_btn = QPushButton("Save Settings")
        cancel_btn = QPushButton("Cancel")
        
        save_btn.clicked.connect(self.save_settings)
        cancel_btn.clicked.connect(self.reject)
        
        button_box.addButton(save_btn, QDialogButtonBox.ButtonRole.AcceptRole)
        button_box.addButton(cancel_btn, QDialogButtonBox.ButtonRole.RejectRole)
        
        layout.addWidget(button_box)
        self.setLayout(layout)
        
    def load_current_settings(self):
        """Load current user settings"""
        self.name_input.setText(self.user_profile.get_name())
        self.city_input.setText(self.user_profile.get_default_city())
        
        temp_unit = self.user_profile.get_temperature_unit()
        self.temp_unit_combo.setCurrentIndex(0 if temp_unit == "celsius" else 1)
        
        self.greeting_checkbox.setChecked(self.user_profile.get_preference("greeting", True))
        self.context_checkbox.setChecked(self.user_profile.get_preference("remember_context", True))
        
        # Load memories
        for memory in self.user_profile.get_memories():
            self.memories_list.addItem(f"📝 {memory['memory']} ({memory['timestamp'][:10]})")
            
    def add_memory(self):
        """Add a new memory"""
        memory, ok = QInputDialog.getText(self, "Add Memory", "What would you like me to remember?")
        if ok and memory:
            self.user_profile.add_memory(memory)
            self.memories_list.addItem(f"📝 {memory} ({datetime.now().strftime('%Y-%m-%d')})")
            QMessageBox.information(self, "Memory Added", f"I'll remember: {memory}")
            
    def clear_memories(self):
        """Clear all memories"""
        reply = QMessageBox.question(self, "Clear Memories", "Are you sure you want to clear all memories?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.user_profile.data["memories"] = []
            self.user_profile.save_profile()
            self.memories_list.clear()
            QMessageBox.information(self, "Memories Cleared", "All memories have been cleared!")
            
    def save_settings(self):
        """Save all settings"""
        name = self.name_input.text().strip()
        if name:
            self.user_profile.set_name(name)
            
        default_city = self.city_input.text().strip()
        if default_city:
            self.user_profile.set_preference("default_city", default_city)
            
        temp_unit = "celsius" if self.temp_unit_combo.currentIndex() == 0 else "fahrenheit"
        self.user_profile.set_preference("temperature_unit", temp_unit)
        
        self.user_profile.set_preference("greeting", self.greeting_checkbox.isChecked())
        self.user_profile.set_preference("remember_context", self.context_checkbox.isChecked())
        
        QMessageBox.information(self, "Settings Saved", "Your personalization settings have been saved!")
        self.accept()

# -----------------------------
# CACHE MANAGER
# -----------------------------

class CacheManager:
    def __init__(self, max_size=CACHE_SIZE, expiry=CACHE_EXPIRY):
        self.cache = {}
        self.max_size = max_size
        self.expiry = expiry
        
    def get(self, key):
        if key in self.cache:
            value, timestamp = self.cache[key]
            if time.time() - timestamp < self.expiry:
                return value
            else:
                del self.cache[key]
        return None
        
    def set(self, key, value):
        if len(self.cache) >= self.max_size:
            oldest = min(self.cache.keys(), key=lambda k: self.cache[k][1])
            del self.cache[oldest]
        self.cache[key] = (value, time.time())
        
    def clear(self):
        self.cache.clear()

# -----------------------------
# BRAIN MANAGER
# -----------------------------

class BrainManager:
    def __init__(self, brain_path):
        self.brain_path = brain_path
        self.brain_data = None
        self.load_brain()
        
    def load_brain(self):
        try:
            with open(self.brain_path, "r", encoding="utf-8") as f:
                self.brain_data = json.load(f)
            return True
        except Exception as e:
            print(f"Error loading brain.json: {e}")
            return False
            
    def save_brain(self):
        try:
            backup_path = self.brain_path.replace(".json", "_backup.json")
            with open(backup_path, "w", encoding="utf-8") as f:
                json.dump(self.brain_data, f, indent=4, ensure_ascii=False)
            
            with open(self.brain_path, "w", encoding="utf-8") as f:
                json.dump(self.brain_data, f, indent=4, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"Error saving brain.json: {e}")
            return False
            
    def get_all_intents(self):
        return self.brain_data.get("intents", [])
        
    def add_intent(self, tag, patterns, code, responses=None):
        if responses is None:
            responses = ["Command executed successfully."]
            
        new_intent = {
            "tag": tag,
            "patterns": patterns if isinstance(patterns, list) else [patterns],
            "code": code
        }
        
        if responses:
            new_intent["responses"] = responses if isinstance(responses, list) else [responses]
            
        self.brain_data["intents"].append(new_intent)
        return self.save_brain()
        
    def update_intent(self, tag, patterns=None, code=None, responses=None):
        for intent in self.brain_data["intents"]:
            if intent["tag"] == tag:
                if patterns is not None:
                    intent["patterns"] = patterns if isinstance(patterns, list) else [patterns]
                if code is not None:
                    intent["code"] = code
                if responses is not None:
                    intent["responses"] = responses if isinstance(responses, list) else [responses]
                return self.save_brain()
        return False
        
    def delete_intent(self, tag):
        for i, intent in enumerate(self.brain_data["intents"]):
            if intent["tag"] == tag:
                del self.brain_data["intents"][i]
                return self.save_brain()
        return False
        
    def get_intent_by_tag(self, tag):
        for intent in self.brain_data["intents"]:
            if intent["tag"] == tag:
                return intent
        return None
        
    def get_total_commands(self):
        return len(self.brain_data.get("intents", []))

# -----------------------------
# UTILITY FUNCTIONS
# -----------------------------

@lru_cache(maxsize=100)
def get_city_coordinates(city_name):
    try:
        encoded_city = quote(city_name)
        url = f"http://api.openweathermap.org/geo/1.0/direct?q={encoded_city}&limit=1&appid={WEATHER_API_KEY}"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data and len(data) > 0:
                return data[0]['lat'], data[0]['lon'], data[0]['name'], data[0].get('country', '')
        return None, None, None, None
    except:
        return None, None, None, None

@lru_cache(maxsize=50)
def get_weather(city="London", units="metric"):
    try:
        lat, lon, city_name, country = get_city_coordinates(city)
        if lat is None:
            return f"❌ Could not find city: '{city}'"
        
        url = f"https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&appid={WEATHER_API_KEY}&units={units}"
        response = requests.get(url, timeout=10)
        data = response.json()
        
        if response.status_code == 200:
            temp = data['main']['temp']
            feels_like = data['main']['feels_like']
            condition = data['weather'][0]['description']
            humidity = data['main']['humidity']
            wind_speed = data['wind']['speed']
            
            unit_symbol = "°C" if units == "metric" else "°F"
            city_display = f"{city_name}, {country}" if country else city_name
            return (f"🌍 **Weather in {city_display}**\n"
                   f"🌡️ Temperature: {temp}{unit_symbol} (feels like {feels_like}{unit_symbol})\n"
                   f"☁️ {condition.title()}\n"
                   f"💧 Humidity: {humidity}%\n"
                   f"💨 Wind: {wind_speed} m/s")
        else:
            return f"❌ Weather data not available for {city}"
    except Exception as e:
        return f"❌ Error: {str(e)}"

def get_weather_forecast(city="London", units="metric"):
    try:
        lat, lon, city_name, country = get_city_coordinates(city)
        if lat is None:
            return f"❌ Could not find city: '{city}'"
        
        url = f"https://api.openweathermap.org/data/2.5/forecast?lat={lat}&lon={lon}&appid={WEATHER_API_KEY}&units={units}"
        response = requests.get(url, timeout=10)
        data = response.json()
        
        if response.status_code == 200:
            unit_symbol = "°C" if units == "metric" else "°F"
            city_display = f"{city_name}, {country}" if country else city_name
            forecast_list = [f"📅 **5-Day Forecast for {city_display}**\n"]
            
            daily_data = {}
            for item in data['list']:
                date = item['dt_txt'].split(' ')[0]
                if date not in daily_data:
                    daily_data[date] = []
                daily_data[date].append(item)
            
            for i, (date, items) in enumerate(list(daily_data.items())[:5]):
                avg_temp = sum(item['main']['temp'] for item in items) / len(items)
                condition = items[0]['weather'][0]['description']
                date_obj = datetime.strptime(date, "%Y-%m-%d")
                date_str = date_obj.strftime("%A, %B %d")
                forecast_list.append(f"**{date_str}**: {avg_temp:.1f}{unit_symbol}, {condition.title()}")
            
            return "\n".join(forecast_list)
        return f"Forecast not available"
    except Exception as e:
        return f"❌ Error: {str(e)}"

def get_news():
    if NEWS_API_KEY == "your_gnews_api_key":
        return "⚠️ Add GNews API key for news updates (free at https://gnews.io/)"
    try:
        url = f"https://gnews.io/api/v4/top-headlines?lang=en&country=us&max=5&apikey={NEWS_API_KEY}"
        response = requests.get(url, timeout=5)
        data = response.json()
        
        if response.status_code == 200 and 'articles' in data:
            news_list = ["📰 **Top Headlines:**\n"]
            for i, article in enumerate(data['articles'][:5], 1):
                news_list.append(f"{i}. {article.get('title', 'No title')}")
            return "\n".join(news_list)
        return "📰 News unavailable"
    except:
        return "📰 News service unavailable"

def search_web(query):
    webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
    return f"🔍 Searching for '{query}'..."

def take_screenshot():
    try:
        import pyautogui
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"screenshot_{timestamp}.png"
        pyautogui.screenshot().save(filename)
        return f"📸 Screenshot saved as {filename}"
    except:
        return "❌ Screenshot failed. Install pyautogui: pip install pyautogui"

def get_battery_info():
    battery = psutil.sensors_battery()
    if battery:
        percent = battery.percent
        plugged = battery.power_plugged
        status = "🔌 Charging" if plugged else "🔋 Discharging"
        return f"🔋 Battery: {percent}% ({status})"
    return "🔋 Battery info not available"

def get_ip_address():
    try:
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        return f"🌐 Local IP: {local_ip}"
    except:
        return "🌐 IP address unavailable"

def get_system_info():
    return (f"💻 **System Info**\n"
           f"• OS: {platform.system()} {platform.release()}\n"
           f"• CPU: {platform.processor()}\n"
           f"• RAM: {round(psutil.virtual_memory().total / (1024**3), 2)} GB\n"
           f"• Disk: {round(psutil.disk_usage('/').free / (1024**3), 2)} GB free")

def get_time():
    now = datetime.now()
    return f"🕐 {now.strftime('%A, %B %d, %Y %I:%M:%S %p')}"

# -----------------------------
# VOICE THREAD
# -----------------------------

class VoiceThread(QThread):
    text_recognized = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.running = True
        self.recognizer = sr.Recognizer()
        self.microphone = None
        
    def run(self):
        while self.running:
            try:
                if self.microphone is None:
                    self.microphone = sr.Microphone()
                    
                with self.microphone as source:
                    self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                    print("Listening...")
                    audio = self.recognizer.listen(source, timeout=3, phrase_time_limit=5)
                    text = self.recognizer.recognize_google(audio)
                    if text.strip():
                        print(f"Heard: {text}")
                        self.text_recognized.emit(text)
            except sr.WaitTimeoutError:
                pass
            except sr.UnknownValueError:
                pass
            except Exception as e:
                print(f"Voice error: {e}")
                time.sleep(0.5)
                
    def stop(self):
        self.running = False

# -----------------------------
# TTS THREAD
# -----------------------------

class TTSThread(QThread):
    def __init__(self, text, rate=150):
        super().__init__()
        self.text = text
        self.rate = rate
        
    def run(self):
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', self.rate)
            engine.say(self.text)
            engine.runAndWait()
        except:
            pass

# -----------------------------
# ADD COMMAND DIALOG
# -----------------------------

class AddCommandDialog(QDialog):
    def __init__(self, parent=None, brain_manager=None, edit_mode=False, existing_tag=None):
        super().__init__(parent)
        self.brain_manager = brain_manager
        self.edit_mode = edit_mode
        self.existing_tag = existing_tag
        self.setWindowTitle("Edit Command" if edit_mode else "Add New Command")
        self.setModal(True)
        self.setMinimumWidth(600)
        
        self.setup_ui()
        if edit_mode and existing_tag:
            self.load_existing_command()
            
    def setup_ui(self):
        layout = QVBoxLayout()
        form_layout = QFormLayout()
        
        self.tag_input = QLineEditWidget()
        self.tag_input.setPlaceholderText("e.g., open_youtube")
        form_layout.addRow("Command Tag:", self.tag_input)
        
        self.patterns_input = QTextEdit()
        self.patterns_input.setPlaceholderText("Enter patterns (one per line)\ne.g.:\nopen youtube\nstart youtube")
        self.patterns_input.setMaximumHeight(100)
        form_layout.addRow("Patterns:", self.patterns_input)
        
        self.code_input = QTextEdit()
        self.code_input.setPlaceholderText("Enter Python code\ne.g.:\nimport webbrowser\nwebbrowser.open('https://youtube.com')")
        self.code_input.setMaximumHeight(150)
        form_layout.addRow("Python Code:", self.code_input)
        
        layout.addLayout(form_layout)
        
        button_box = QDialogButtonBox()
        save_btn = QPushButton("Save")
        cancel_btn = QPushButton("Cancel")
        
        if self.edit_mode:
            delete_btn = QPushButton("Delete")
            delete_btn.setStyleSheet("background-color: #e74c3c;")
            delete_btn.clicked.connect(self.delete_command)
            button_box.addButton(delete_btn, QDialogButtonBox.ButtonRole.DestructiveRole)
        
        save_btn.clicked.connect(self.save_command)
        cancel_btn.clicked.connect(self.reject)
        button_box.addButton(save_btn, QDialogButtonBox.ButtonRole.AcceptRole)
        button_box.addButton(cancel_btn, QDialogButtonBox.ButtonRole.RejectRole)
        
        layout.addWidget(button_box)
        self.setLayout(layout)
        
    def load_existing_command(self):
        intent = self.brain_manager.get_intent_by_tag(self.existing_tag)
        if intent:
            self.tag_input.setText(intent.get("tag", ""))
            self.tag_input.setEnabled(False)
            self.patterns_input.setPlainText("\n".join(intent.get("patterns", [])))
            self.code_input.setPlainText(intent.get("code", ""))
            
    def save_command(self):
        tag = self.tag_input.text().strip()
        patterns = [p.strip() for p in self.patterns_input.toPlainText().strip().split("\n") if p.strip()]
        code = self.code_input.toPlainText().strip()
        
        if not tag or not patterns or not code:
            QMessageBox.warning(self, "Error", "All fields are required!")
            return
            
        if self.edit_mode:
            if self.brain_manager.update_intent(self.existing_tag, patterns, code):
                QMessageBox.information(self, "Success", "Command updated!")
                self.accept()
        else:
            if self.brain_manager.add_intent(tag, patterns, code):
                QMessageBox.information(self, "Success", "Command added!")
                self.accept()
                
    def delete_command(self):
        reply = QMessageBox.question(self, "Confirm", "Delete this command?", 
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            if self.brain_manager.delete_intent(self.existing_tag):
                QMessageBox.information(self, "Success", "Command deleted!")
                self.accept()

# -----------------------------
# COMMANDS TAB
# -----------------------------

class CommandsTab(QWidget):
    command_updated = pyqtSignal()
    
    def __init__(self, brain_manager):
        super().__init__()
        self.brain_manager = brain_manager
        self.setup_ui()
        self.load_commands()
        
    def setup_ui(self):
        layout = QVBoxLayout()
        
        header = QHBoxLayout()
        title = QLabel("📝 Command Manager")
        title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        header.addWidget(title)
        header.addStretch()
        
        add_btn = QPushButton("➕ Add Command")
        add_btn.clicked.connect(self.add_command)
        header.addWidget(add_btn)
        
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.load_commands)
        header.addWidget(refresh_btn)
        
        layout.addLayout(header)
        
        self.search_input = QLineEditWidget()
        self.search_input.setPlaceholderText("🔍 Search commands...")
        self.search_input.textChanged.connect(self.filter_commands)
        layout.addWidget(self.search_input)
        
        self.commands_list = QListWidget()
        self.commands_list.itemDoubleClicked.connect(self.edit_command)
        layout.addWidget(self.commands_list)
        
        self.setLayout(layout)
        
    def load_commands(self):
        self.commands_list.clear()
        for intent in self.brain_manager.get_all_intents():
            tag = intent.get("tag", "Unknown")
            patterns = intent.get("patterns", [])
            preview = patterns[0] if patterns else "No patterns"
            self.commands_list.addItem(f"🏷️ {tag} | 📝 {preview}")
            
    def filter_commands(self):
        search = self.search_input.text().lower()
        for i in range(self.commands_list.count()):
            item = self.commands_list.item(i)
            item.setHidden(search not in item.text().lower())
            
    def add_command(self):
        dialog = AddCommandDialog(self, self.brain_manager)
        if dialog.exec():
            self.load_commands()
            self.command_updated.emit()
            
    def edit_command(self, item):
        tag = item.text().split(" | ")[0].replace("🏷️ ", "")
        dialog = AddCommandDialog(self, self.brain_manager, True, tag)
        if dialog.exec():
            self.load_commands()
            self.command_updated.emit()

# -----------------------------
# MAIN GUI
# -----------------------------

class ChatBotUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Octopus AI Assistant Pro - Personalized")
        self.setGeometry(100, 100, 1400, 800)
        
        # Initialize user profile
        self.user_profile = UserProfile()
        self.user_name = self.user_profile.get_name()
        
        # Initialize managers
        self.brain_manager = BrainManager(BRAIN_PATH)
        self.ai_manager = PersonalizedAIManager(self.user_profile)
        self.cache_manager = CacheManager()
        
        # Settings
        self.settings = QSettings("OctopusAI", "AssistantPro")
        self.load_settings()
        
        # Flags
        self.voice_input = False
        self.tts_enabled = True
        self.voice_thread = None
        self.conversation_history = []
        self.command_queue = queue.Queue()
        
        # Load embedding model
        self.load_embedding_model()
        
        # Setup UI
        self.setup_ui()
        self.setup_timers()
        self.apply_styles()
        self.add_initial_messages()
        self.start_command_processor()
        
    def load_embedding_model(self):
        global embed_model, pattern_embeddings, patterns, tags, tag_to_code, EMBEDDING_READY
        
        patterns = []
        tags = []
        tag_to_code = {}
        
        for intent in self.brain_manager.get_all_intents():
            tag = intent["tag"]
            tag_to_code[tag] = intent.get("code", "")
            for p in intent["patterns"]:
                patterns.append(p)
                tags.append(tag)
        
        EMBEDDING_READY = False
        try:
            embed_model = SentenceTransformer("all-MiniLM-L6-v2")
            pattern_embeddings = embed_model.encode(patterns, convert_to_numpy=True)
            EMBEDDING_READY = True
            print(f"✓ Embedding model loaded: {len(patterns)} patterns")
        except Exception as e:
            print(f"Embedding load failed: {e}")
            
    def load_settings(self):
        self.tts_speed_value = self.settings.value("tts_speed", 150, type=int)
        self.theme_mode = self.settings.value("theme_mode", "dark", type=str)
        self.use_ai = self.settings.value("use_ai", True, type=bool)
        
    def save_settings(self):
        self.settings.setValue("tts_speed", self.tts_speed_value)
        self.settings.setValue("theme_mode", self.theme_mode)
        self.settings.setValue("use_ai", self.use_ai)
        
    def setup_ui(self):
        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Left panel - Memory & Profile
        left_widget = self.create_left_panel()
        main_splitter.addWidget(left_widget)
        
        # Center panel - Chat
        chat_widget = self.create_chat_panel()
        main_splitter.addWidget(chat_widget)
        
        # Right panel - Dashboard
        dashboard_widget = self.create_dashboard_panel()
        main_splitter.addWidget(dashboard_widget)
        
        main_splitter.setSizes([300, 700, 400])
        
        layout = QVBoxLayout()
        layout.addWidget(main_splitter)
        self.setLayout(layout)
        
    def create_left_panel(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Profile Section
        profile_group = QGroupBox("👤 My Profile")
        profile_layout = QVBoxLayout()
        
        self.profile_name_label = QLabel(f"Name: {self.user_name}")
        self.profile_name_label.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        profile_layout.addWidget(self.profile_name_label)
        
        personalize_btn = QPushButton("🎨 Personalize Assistant")
        personalize_btn.clicked.connect(self.open_personalization)
        profile_layout.addWidget(personalize_btn)
        
        profile_group.setLayout(profile_layout)
        layout.addWidget(profile_group)
        
        # Memories Section
        memories_group = QGroupBox("💭 Memories")
        memories_layout = QVBoxLayout()
        
        self.memories_list = QListWidget()
        self.load_memories()
        memories_layout.addWidget(self.memories_list)
        
        memories_group.setLayout(memories_layout)
        layout.addWidget(memories_group)
        
        # Memory Log Section
        log_group = QGroupBox("📝 Activity Log")
        log_layout = QVBoxLayout()
        
        self.memory_list = QListWidget()
        self.memory_list.addItem("🚀 Assistant Started")
        log_layout.addWidget(self.memory_list)
        
        clear_log_btn = QPushButton("🗑️ Clear Log")
        clear_log_btn.clicked.connect(self.clear_memory)
        log_layout.addWidget(clear_log_btn)
        
        log_group.setLayout(log_layout)
        layout.addWidget(log_group)
        
        widget.setLayout(layout)
        return widget
        
    def load_memories(self):
        """Load user memories"""
        self.memories_list.clear()
        for memory in self.user_profile.get_memories():
            self.memories_list.addItem(f"📝 {memory['memory']}")
            
    def create_chat_panel(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Header
        header = QHBoxLayout()
        title = QLabel("💬 Conversation")
        title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        header.addWidget(title)
        header.addStretch()
        
        # Modified: Voice button that toggles listening
        self.voice_btn = QPushButton("🎤 Start Voice")
        self.voice_btn.setCheckable(True)
        self.voice_btn.clicked.connect(self.toggle_voice)
        header.addWidget(self.voice_btn)
        
        # Stop listening button
        self.stop_voice_btn = QPushButton("⏹️ Stop Voice")
        self.stop_voice_btn.clicked.connect(self.stop_voice_listening)
        self.stop_voice_btn.setEnabled(False)
        header.addWidget(self.stop_voice_btn)
        
        self.tts_btn = QPushButton("🔊 TTS")
        self.tts_btn.setCheckable(True)
        self.tts_btn.setChecked(self.tts_enabled)
        self.tts_btn.clicked.connect(self.toggle_tts)
        header.addWidget(self.tts_btn)
        
        clear_btn = QPushButton("🗑️ Clear")
        clear_btn.clicked.connect(self.clear_chat)
        header.addWidget(clear_btn)
        
        layout.addLayout(header)
        
        # Chat area
        self.chat_area = QTextEdit()
        self.chat_area.setReadOnly(True)
        self.chat_area.setFont(QFont("Segoe UI", 11))
        layout.addWidget(self.chat_area)
        
        # Input area
        input_layout = QHBoxLayout()
        self.input_box = QLineEditWidget()
        self.input_box.setPlaceholderText(f"Type your message, {self.user_name}...")
        self.input_box.returnPressed.connect(self.send_message)
        input_layout.addWidget(self.input_box)
        
        self.send_btn = QPushButton("📤 Send")
        self.send_btn.clicked.connect(self.send_message)
        input_layout.addWidget(self.send_btn)
        
        layout.addLayout(input_layout)
        
        # Quick buttons
        quick_buttons = QHBoxLayout()
        for text in ["🌤️ Weather", "📅 Forecast", "📰 News", "🕐 Time", "📸 Screenshot", "💻 System", "🤖 Chat", "👤 About Me"]:
            btn = QPushButton(text)
            btn.clicked.connect(lambda checked, t=text: self.quick_command(t))
            quick_buttons.addWidget(btn)
        
        layout.addLayout(quick_buttons)
        
        widget.setLayout(layout)
        return widget
        
    def create_dashboard_panel(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        tabs = QTabWidget()
        
        # System tab
        system_tab = self.create_system_tab()
        tabs.addTab(system_tab, "📊 System")
        
        # Commands tab
        self.commands_tab = CommandsTab(self.brain_manager)
        self.commands_tab.command_updated.connect(self.reload_brain)
        tabs.addTab(self.commands_tab, "⚙️ Commands")
        
        # Settings tab
        settings_tab = self.create_settings_tab()
        tabs.addTab(settings_tab, "⚙️ Settings")
        
        layout.addWidget(tabs)
        widget.setLayout(layout)
        return widget
        
    def create_system_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        self.time_label = QLabel()
        self.date_label = QLabel()
        self.time_label.setStyleSheet("font-size: 28px; font-weight: bold;")
        layout.addWidget(self.time_label)
        layout.addWidget(self.date_label)
        
        layout.addSpacing(20)
        
        # System info
        info_frame = QFrame()
        info_layout = QVBoxLayout()
        
        self.pc_label = QLabel(f"💻 PC: {socket.gethostname()}")
        self.cpu_label = QLabel(f"⚙️ CPU: {platform.processor()[:50]}")
        self.ram_label = QLabel(f"💾 RAM: {round(psutil.virtual_memory().total / (1024**3), 2)} GB")
        self.cmd_label = QLabel(f"📚 Commands: {self.brain_manager.get_total_commands()}")
        
        info_layout.addWidget(self.pc_label)
        info_layout.addWidget(self.cpu_label)
        info_layout.addWidget(self.ram_label)
        info_layout.addWidget(self.cmd_label)
        info_frame.setLayout(info_layout)
        layout.addWidget(info_frame)
        
        layout.addSpacing(20)
        
        # Live stats
        stats_frame = QFrame()
        stats_layout = QVBoxLayout()
        
        stats_title = QLabel("📈 Live Usage")
        stats_title.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        stats_layout.addWidget(stats_title)
        
        self.cpu_progress = QProgressBar()
        self.ram_progress = QProgressBar()
        self.disk_progress = QProgressBar()
        
        stats_layout.addWidget(QLabel("CPU:"))
        stats_layout.addWidget(self.cpu_progress)
        stats_layout.addWidget(QLabel("RAM:"))
        stats_layout.addWidget(self.ram_progress)
        stats_layout.addWidget(QLabel("Disk:"))
        stats_layout.addWidget(self.disk_progress)
        
        stats_frame.setLayout(stats_layout)
        layout.addWidget(stats_frame)
        
        layout.addStretch()
        widget.setLayout(layout)
        return widget
        
    def create_settings_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        # TTS Settings
        tts_group = QGroupBox("Text-to-Speech")
        tts_layout = QVBoxLayout()
        
        speed_layout = QHBoxLayout()
        speed_layout.addWidget(QLabel("Speed:"))
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setMinimum(50)
        self.speed_slider.setMaximum(300)
        self.speed_slider.setValue(self.tts_speed_value)
        self.speed_slider.valueChanged.connect(self.change_speed)
        speed_layout.addWidget(self.speed_slider)
        tts_layout.addLayout(speed_layout)
        
        tts_group.setLayout(tts_layout)
        layout.addWidget(tts_group)
        
        # AI Settings
        ai_group = QGroupBox("AI Settings")
        ai_layout = QVBoxLayout()
        
        self.ai_checkbox = QCheckBox("Enable AI for conversations")
        self.ai_checkbox.setChecked(self.use_ai)
        self.ai_checkbox.stateChanged.connect(self.toggle_ai)
        ai_layout.addWidget(self.ai_checkbox)
        
        if OLLAMA_AVAILABLE:
            ai_status = QLabel("✅ Phi3 model ready")
            ai_status.setStyleSheet("color: #2ecc71;")
        else:
            ai_status = QLabel("⚠️ Phi3 not available. Install: ollama pull phi3")
            ai_status.setStyleSheet("color: #e74c3c;")
        ai_layout.addWidget(ai_status)
        
        clear_ai_btn = QPushButton("Clear AI History")
        clear_ai_btn.clicked.connect(self.clear_ai_history)
        ai_layout.addWidget(clear_ai_btn)
        
        ai_group.setLayout(ai_layout)
        layout.addWidget(ai_group)
        
        # Theme Settings
        theme_group = QGroupBox("Theme")
        theme_layout = QVBoxLayout()
        
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light"])
        self.theme_combo.currentTextChanged.connect(self.change_theme)
        theme_layout.addWidget(self.theme_combo)
        
        theme_group.setLayout(theme_layout)
        layout.addWidget(theme_group)
        
        layout.addStretch()
        widget.setLayout(layout)
        return widget
        
    def setup_timers(self):
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(1000)
        
    def update_stats(self):
        now = datetime.now()
        self.time_label.setText(now.strftime("%H:%M:%S"))
        self.date_label.setText(now.strftime("%A, %d %B %Y"))
        
        self.cpu_progress.setValue(int(psutil.cpu_percent()))
        self.ram_progress.setValue(int(psutil.virtual_memory().percent))
        self.disk_progress.setValue(int(psutil.disk_usage('/').percent))
        
    def apply_styles(self):
        if self.theme_mode == "dark":
            self.setStyleSheet("""
                QWidget { background: #1E1E2E; color: #CDD6F4; font-family: 'Segoe UI'; }
                QFrame, QGroupBox { background: #313244; border-radius: 10px; padding: 10px; }
                QTextEdit, QLineEdit, QListWidget { background: #1E1E2E; border: 1px solid #45475A; border-radius: 10px; padding: 8px; }
                QPushButton { background: #89B4FA; border: none; border-radius: 8px; padding: 8px; color: #1E1E2E; font-weight: bold; }
                QPushButton:hover { background: #B4BEFE; }
                QProgressBar { border: 1px solid #45475A; border-radius: 5px; text-align: center; background: #313244; }
                QProgressBar::chunk { background: #89B4FA; border-radius: 3px; }
                QTabWidget::pane { background: #313244; border-radius: 10px; }
                QTabBar::tab { background: #45475A; padding: 8px; border-radius: 5px; }
                QTabBar::tab:selected { background: #89B4FA; color: #1E1E2E; }
            """)
        else:
            self.setStyleSheet("""
                QWidget { background: #F5F5F5; color: #2C2C2C; font-family: 'Segoe UI'; }
                QFrame, QGroupBox { background: #FFFFFF; border: 1px solid #E0E0E0; border-radius: 10px; padding: 10px; }
                QTextEdit, QLineEdit, QListWidget { background: #FFFFFF; border: 1px solid #E0E0E0; border-radius: 10px; padding: 8px; }
                QPushButton { background: #4A90E2; border: none; border-radius: 8px; padding: 8px; color: white; font-weight: bold; }
                QPushButton:hover { background: #357ABD; }
                QProgressBar { border: 1px solid #E0E0E0; border-radius: 5px; text-align: center; background: #F5F5F5; }
                QProgressBar::chunk { background: #4A90E2; border-radius: 3px; }
                QTabWidget::pane { background: #FFFFFF; border: 1px solid #E0E0E0; border-radius: 10px; }
                QTabBar::tab { background: #E0E0E0; padding: 8px; border-radius: 5px; }
                QTabBar::tab:selected { background: #4A90E2; color: white; }
            """)
        
    def add_initial_messages(self):
        """Add personalized welcome message"""
        name = self.user_name
        ai_status = "✅ Active" if OLLAMA_AVAILABLE and self.use_ai else "⚠️ Disabled"
        
        welcome_msg = f"""Hello {name}! Welcome to prime Artificial intelligence with llm model based Assistant! 🐙

✨ **Personalized Features:**

• I remember our conversations
• You can teach me new commands
• I can remember things you tell me

**What I can do:**
• 🌤️ Weather for any city
• 📰 Latest news
• 💻 System commands
• 🎤 Voice input (click Start Voice and speak)
• ⏹️ Click Stop Voice to stop listening
• 🔊 Text-to-speech
• 📸 Screenshots
• 🔍 Web search



**Your AI Status:** {ai_status}

How can I help you today, {name}?"""
        
        self.add_message("bot", welcome_msg)
        
    def add_message(self, sender, text):
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        if sender == "user":
            self.chat_area.append(f"""
                <div style='margin: 10px;'>
                    <b style='color: #89B4FA;'>👤 {self.user_name} [{timestamp}]:</b>
                    <div style='background: #313244; padding: 10px; border-radius: 10px; margin-top: 5px;'>{text}</div>
                </div>
            """)
        else:
            self.chat_area.append(f"""
                <div style='margin: 10px;'>
                    <b style='color: #F9E2AF;'>🐙 Octopus [{timestamp}]:</b>
                    <div style='background: #45475A; padding: 10px; border-radius: 10px; margin-top: 5px;'>{text}</div>
                </div>
            """)
        
        self.chat_area.moveCursor(QTextCursor.MoveOperation.End)
        self.conversation_history.append({"sender": sender, "text": text})
        self.memory_list.addItem(f"[{timestamp}] {sender}: {text[:50]}...")
        
        if sender == "bot" and self.tts_enabled:
            self.speak(text)
            
    def speak(self, text):
        self.tts_thread = TTSThread(text, self.tts_speed_value)
        self.tts_thread.start()
        
    def open_personalization(self):
        """Open personalization dialog"""
        dialog = PersonalizationDialog(self, self.user_profile)
        if dialog.exec():
            # Update UI with new settings
            self.user_name = self.user_profile.get_name()
            self.profile_name_label.setText(f"Name: {self.user_name}")
            self.input_box.setPlaceholderText(f"Type your message, {self.user_name}...")
            self.ai_manager.update_user_name(self.user_name)
            self.load_memories()
            self.add_message("bot", f"Thanks {self.user_name}! I've updated your profile. How can I help you?")
            
    def toggle_voice(self):
        """Toggle voice input on/off"""
        self.voice_input = self.voice_btn.isChecked()
        if self.voice_input:
            # Start voice listening
            self.voice_thread = VoiceThread()
            self.voice_thread.text_recognized.connect(self.handle_voice)
            self.voice_thread.start()
            self.voice_btn.setText("🎤 Listening...")
            self.stop_voice_btn.setEnabled(True)
            self.add_message("bot", "🎤 Voice input activated. I'm listening... Click 'Stop Voice' when done.")
        else:
            self.stop_voice_listening()
            
    def stop_voice_listening(self):
        """Stop voice listening"""
        if self.voice_thread:
            self.voice_thread.stop()
            self.voice_thread = None
        self.voice_input = False
        self.voice_btn.setChecked(False)
        self.voice_btn.setText("🎤 Start Voice")
        self.stop_voice_btn.setEnabled(False)
        self.add_message("bot", "⏹️ Voice input stopped.")
            
    def handle_voice(self, text):
        """Handle recognized voice text"""
        self.input_box.setText(text)
        self.send_message()
            
    def toggle_tts(self):
        self.tts_enabled = self.tts_btn.isChecked()
        
    def toggle_ai(self, state):
        self.use_ai = state == Qt.CheckState.Checked.value
        self.save_settings()
        
    def clear_ai_history(self):
        self.ai_manager.clear_history()
        self.add_message("bot", "🧹 AI conversation history cleared!")
        
    def change_speed(self, value):
        self.tts_speed_value = value
        self.save_settings()
        
    def change_theme(self, theme):
        self.theme_mode = theme.lower()
        self.apply_styles()
        self.save_settings()
        
    def clear_chat(self):
        self.chat_area.clear()
        self.conversation_history = []
        
    def clear_memory(self):
        self.memory_list.clear()
        self.memory_list.addItem("🗑️ Memory cleared")
        
    def quick_command(self, command):
        if "Weather" in command:
            city, ok = QInputDialog.getText(self, "Weather", "Enter city:")
            if ok and city:
                self.input_box.setText(f"Weather in {city}")
        elif "Forecast" in command:
            city, ok = QInputDialog.getText(self, "Forecast", "Enter city:")
            if ok and city:
                self.input_box.setText(f"Forecast for {city}")
        elif "News" in command:
            self.input_box.setText("Show news")
        elif "Time" in command:
            self.input_box.setText("What time is it?")
        elif "Screenshot" in command:
            self.input_box.setText("Take screenshot")
        elif "System" in command:
            self.input_box.setText("System info")
        elif "About Me" in command:
            self.input_box.setText("What do you know about me?")
        else:
            self.input_box.setText("Tell me about yourself")
        self.send_message()
        
    def send_message(self):
        user_input = self.input_box.text().strip()
        if not user_input:
            return
            
        self.add_message("user", user_input)
        self.input_box.clear()
        self.command_queue.put(user_input)
        
    def start_command_processor(self):
        def process():
            while True:
                try:
                    user_input = self.command_queue.get(timeout=1)
                    response = self.process_input(user_input)
                    self.add_message("bot", response)
                except queue.Empty:
                    time.sleep(0.1)
                except Exception as e:
                    self.add_message("bot", f"❌ Error: {str(e)}")
                    
        thread = threading.Thread(target=process, daemon=True)
        thread.start()
        
    def process_input(self, user_input):
        lower_input = user_input.lower()
        
        # Check for memory commands
        if "remember" in lower_input:
            memory = user_input.replace("remember", "").strip()
            if memory:
                self.user_profile.add_memory(memory)
                self.load_memories()
                return f"✅ I'll remember that, {self.user_name}: {memory}"
        
        # Check for recall commands
        if "what do you remember" in lower_input or "what do you know about me" in lower_input:
            memories = self.user_profile.get_memories()
            if memories:
                memory_list = "\n".join([f"• {m['memory']}" for m in memories[-5:]])
                return f"📝 Here's what I remember about you, {self.user_name}:\n{memory_list}\n\nYou can tell me more things to remember!"
            else:
                return f"I don't have any memories saved yet, {self.user_name}. You can tell me things like 'Remember my favorite color is blue'"
        
        # Check for name change
        if "my name is" in lower_input:
            name = user_input.split("my name is")[-1].strip()
            if name:
                self.user_profile.set_name(name)
                self.user_name = name
                self.profile_name_label.setText(f"Name: {name}")
                self.input_box.setPlaceholderText(f"Type your message, {name}...")
                self.ai_manager.update_user_name(name)
                return f"Nice to meet you, {name}! I'll call you by your name from now on."
        
        # Check for greeting
        if any(greet in lower_input for greet in ["hi", "hello", "hey", "greetings"]):
            return f"Hello {self.user_name}! How can I help you today? 😊"
        
        # Help command
        if "help" in lower_input:
            return self.get_help()
        
        # Weather commands
        if "weather" in lower_input:
            city = user_input.split("weather in")[-1].strip() if "weather in" in lower_input else self.user_profile.get_default_city()
            units = self.user_profile.get_temperature_unit()
            return get_weather(city, units)
            
        # Forecast commands
        if "forecast" in lower_input:
            city = user_input.split("forecast for")[-1].strip() if "forecast for" in lower_input else self.user_profile.get_default_city()
            units = self.user_profile.get_temperature_unit()
            return get_weather_forecast(city, units)
            
        # News commands
        if "news" in lower_input:
            return get_news()
            
        # Screenshot
        if "screenshot" in lower_input:
            return take_screenshot()
            
        # Search
        if "search" in lower_input:
            query = user_input.replace("search", "").replace("for", "").strip()
            return search_web(query)
            
        # Battery
        if "battery" in lower_input:
            return get_battery_info()
            
        # IP
        if "ip" in lower_input:
            return get_ip_address()
            
        # System info
        if "system" in lower_input or "info" in lower_input:
            return get_system_info()
            
        # Time
        if "time" in lower_input or "date" in lower_input:
            return get_time()
            
        # Check custom commands
        matched_tag = self.match_intent(user_input)
        if matched_tag and matched_tag in tag_to_code:
            return self.execute_code(tag_to_code[matched_tag])
            
        # Use AI if enabled
        if self.use_ai and OLLAMA_AVAILABLE:
            ai_response = self.ai_manager.get_response(user_input)
            if ai_response:
                return ai_response
                
        # Default response
        return self.get_default_response()
        
    def match_intent(self, user_input):
        if not EMBEDDING_READY or not patterns:
            return None
            
        try:
            user_emb = embed_model.encode([user_input], convert_to_numpy=True)
            sims = cosine_similarity(user_emb, pattern_embeddings)[0]
            best_idx = np.argmax(sims)
            if sims[best_idx] > 0.6:
                return tags[best_idx]
        except:
            pass
        return None
        
    def execute_code(self, code_str):
        try:
            safe_globals = {
                "__builtins__": __builtins__,
                "datetime": datetime,
                "os": os,
                "sys": sys,
                "webbrowser": webbrowser,
                "psutil": psutil,
                "platform": platform,
                "subprocess": subprocess,
                "pyperclip": pyperclip
            }
            exec(code_str, safe_globals)
            return "✅ Command executed!"
        except Exception as e:
            return f"❌ Error: {str(e)}"
            
    def get_help(self):
        return f"""**Available Commands, {self.user_name}:** 🌟

👤 **Personal Commands:**
• "My name is [name]" - Set your name
• "Remember [something]" - I'll remember it
• "What do you remember about me?" - Recall memories

🌤️ **Weather & Forecast**
• "Weather in [city]" - Current weather
• "Forecast for [city]" - 5-day forecast

📰 **News & Information**
• "News" - Latest headlines

💻 **System Commands**
• "System info" - System information
• "Battery" - Battery status
• "IP" - IP address
• "Screenshot" - Take screenshot
• "Search [query]" - Web search

🎤 **Voice & Sound**
• Click "Start Voice" button and speak
• Click "Stop Voice" to stop listening
• TTS button for speech output

🤖 **AI Conversations**
• Ask anything! (if AI enabled)
• "Tell me a joke"
• "Explain [topic]"

📝 **Custom Commands**
• Add your own in Commands tab

What would you like to do today?"""
        
    def get_default_response(self):
        return f"I'm not sure how to help with that, {self.user_name}. Try:\n• 'Help' for all commands\n• 'Remember [something]' to teach me\n• Enable AI in Settings for conversations\n• Add custom commands in Commands tab"
        
    def reload_brain(self):
        self.brain_manager.load_brain()
        self.load_embedding_model()
        self.cmd_label.setText(f"📚 Commands: {self.brain_manager.get_total_commands()}")
        self.add_message("bot", "✅ Commands reloaded!")

# -----------------------------
# RUN APPLICATION
# -----------------------------

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = ChatBotUI()
    window.show()
    
    sys.exit(app.exec())