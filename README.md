# NIGAH: AI Anti-Theft Security System (Beta Version)

A 100% offline, local AI-powered anti-theft security system named **Nigah** (Sight/Vision) that runs on your laptop using your webcam, voice controls, and an advanced cyberpunk-inspired HUD overlay. It requires zero paid API keys.

---

## 🚀 Key Features

*   **👤 Admin Face Recognition**: Detects and logs the admin (using custom `admin_config.json` + `admin.jpg` face signature). Highlights the admin with a green scanner frame and silences alerts.
*   **⚠️ Intruder Detection**: Highlights unknown faces with red scanner frames, sounds warnings, and automatically saves security snapshots to `/snapshots`.
*   **🧠 Age Estimation**: Dynamically estimates the age of any person in view using DeepFace.
*   **🔍 Object Detection**: Utilizes local `YOLOv8n` to identify objects in real-time (e.g., cell phones, bags, bottles, laptops) and lists them in the sidebar.
*   **🚶 Motion Detection**: Employs real-time frame differencing to split the feed into 3 zones (Left, Center, Right) and logs activities with timestamp records.
*   **🗣️ Voice Commands (Local AI)**: Responds to the wake word **"Hey Nigah"**, transcribes speech, compiles the current environment state (objects, faces, motion), and prompts a local **Ollama LLM (Llama 3.2)** to answer voice queries in real-time.
*   **⌨️ Terminal Fallback Input**: Type questions directly into the terminal where the script is running to chat with the AI Brain at any time.

---

## 🛠️ Tech Stack & Requirements

*   **Python 3.10+**
*   **OpenCV (`opencv-python`)** — Video capture, frame manipulation, motion tracking, and GUI drawing.
*   **`face_recognition`** — Admin face verification (utilizes `dlib`).
*   **`deepface`** — Neural-net age estimation.
*   **`ultralytics`** — YOLOv8n nano object detector.
*   **`SpeechRecognition` & `pyaudio`** — Audio wake-word monitoring and transcription.
*   **`ollama`** — Local language model coordinator.

---

## 📦 Setup & Installation

### Step 1: Install & Set Up Ollama (AI Brain)
1. Download Ollama from [ollama.com](https://ollama.com).
2. Install and launch the Ollama app.
3. Open a terminal (Linux/macOS) or Command Prompt (Windows) and pull the Llama 3.2 model:
   ```bash
   ollama pull llama3.2
   ```

### Step 2: Install Python Libraries
Navigate to the project folder `/home/muhammad-founder/Security System ` and run the installer:

#### **Linux / macOS:**
1. Make sure you have CMake, Python dev, and PortAudio packages installed (needed for `dlib` and `pyaudio` compiling):
   ```bash
   sudo apt-get update
   sudo apt-get install build-essential cmake libx11-dev libatlas-base-dev python3-dev portaudio19-dev python3-venv
   ```
2. Set up a virtual environment (required in modern Ubuntu/Debian to avoid PEP 668 externally-managed environment blocks):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
3. Upgrade pip and install libraries:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

#### **Windows:**
Double-click `install.bat` to run the installer, or run manually:
```cmd
pip install cmake
pip install -r requirements.txt
```
> **Note:** If compiling `dlib` fails on Windows, install the [Visual Studio C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) and select "Desktop development with C++" during installation.

---

## 🖥️ How to Run

1. Open your terminal in this directory.
2. Activate the virtual environment (if on Linux/macOS):
   ```bash
   source .venv/bin/activate
   ```
3. Launch the application:
   ```bash
   python security_system.py
   ```
3. **First-Launch Admin Registration**:
   * The app will check for `admin_config.json`. If not found, it will ask for your name in the terminal.
   * A camera view will open. Look directly at your webcam and press **`S`** to register your face.
   * The system will save `admin.jpg` and `admin_config.json` and start monitoring automatically.

---

## 🎮 Controls & Hotkeys

*   **`Q`** — Quit the security system.
*   **`P`** — Pause / Resume monitoring (freezes scanner tracking while keeping the video active).
*   **`R`** — Re-register Admin Face (opens registration window again).
*   **`S`** — Take a manual security snapshot (saved to `/snapshots`).

---

## 🎙️ Interacting with the AI Brain

1. Say **"Hey Nigah"** (or just **"Nigah"**) out loud.
2. The HUD's mic status will change to `LISTENING...`.
3. Ask a question, for example:
   * *"Is anyone there?"*
   * *"What objects are on my desk?"*
   * *"Who is in front of the camera?"*
4. The system status changes to `THINKING...` and the local Llama 3.2 model will evaluate the environment and render a 1-2 sentence response directly on the bottom HUD screen!

#### **⌨️ Fallback (Terminal Input):**
If you do not have a microphone or PyAudio fails to load, simply type your question in the terminal where the script is running and press **`Enter`**. The system will process it exactly like a voice command.

---

## 📂 Directories & File Structure

*   `security_system.py` — Core application code.
*   `admin_config.json` — Admin profile configurations and face vector coordinates.
*   `admin.jpg` — The registered face image of the system owner.
*   `events.log` — Security and activity log file showing motion alerts, speech transcription, and status updates.
*   `snapshots/` — Directory holding snapshots of intruder alerts or manual screenshots.
