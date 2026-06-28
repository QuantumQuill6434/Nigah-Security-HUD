import cv2
import numpy as np
import os
import json
import time
import datetime
import threading
import queue
import collections
from http.server import HTTPServer, BaseHTTPRequestHandler

# Import libraries with error protection
try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    print("Warning: 'ultralytics' not installed. Object detection will be disabled.")

try:
    import face_recognition
    FACE_REC_AVAILABLE = True
except ImportError:
    FACE_REC_AVAILABLE = False
    print("Warning: 'face_recognition' not installed. Face recognition will be disabled.")

try:
    from deepface import DeepFace
    DEEPFACE_AVAILABLE = True
except ImportError:
    DEEPFACE_AVAILABLE = False
    print("Warning: 'deepface' not installed. Age estimation will be disabled.")

try:
    import speech_recognition as sr
    SPEECH_REC_AVAILABLE = True
except ImportError:
    SPEECH_REC_AVAILABLE = False
    print("Warning: 'speech_recognition' not installed. Voice commands will be disabled.")

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False
    print("Warning: 'ollama' Python client not installed. AI Brain will be offline.")

# -----------------------------------------------------------------------------
# SYSTEM STATE MANAGEMENT
# -----------------------------------------------------------------------------
class SystemState:
    def __init__(self):
        self.lock = threading.Lock()
        self.running = True
        self.paused = False
        
        # Admin Profile
        self.admin_name = "Admin"
        self.admin_encoding = None
        self.admin_registered = False
        
        # Camera Share
        self.current_frame = None
        
        # Detection results
        self.detected_faces = []      # list of dicts: {'box': (t, r, b, l), 'name': str, 'age': str}
        self.detected_objects = []    # list of dicts: {'box': (x1, y1, x2, y2), 'label': str, 'conf': float}
        self.motion_detected = False
        self.motion_zone = None       # "Left", "Center", "Right"
        
        # Voice & AI Chat
        self.voice_status = "Idle"    # "Idle", "Listening...", "Thinking...", "No Mic", "Error"
        self.chat_history = []        # list of tuples: (query, answer)
        
        # Language settings
        self.language = "en"          # "en" (English) or "ur" (Urdu)
        
        # Alerts and Timing
        self.alert_level = "safe"     # "safe" (green), "warning" (yellow), "alert" (red)
        self.last_snapshot_time = 0
        self.last_motion_log_time = 0
        self.static_motion_history = {} # key: (gx, gy), value: count

# Initialize Global State
state = SystemState()

# Create directories
os.makedirs("snapshots", exist_ok=True)

# -----------------------------------------------------------------------------
# HELPER FUNCTIONS
# -----------------------------------------------------------------------------
def log_event(message):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{timestamp}] {message}\n"
    with open("events.log", "a") as f:
        f.write(log_line)
    print(log_line.strip())

def save_snapshot(frame, reason):
    file_timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"snapshots/{reason.lower()}_{file_timestamp}.jpg"
    cv2.imwrite(filename, frame)
    log_event(f"{reason} DETECTED — snapshot saved to {filename}")

def draw_corners(img, rect, color, thickness=2, corner_len=15):
    """Draws high-tech bracket corners instead of a full rectangle."""
    x, y, w, h = rect
    # Top-Left corner
    cv2.line(img, (x, y), (x + corner_len, y), color, thickness)
    cv2.line(img, (x, y), (x, y + corner_len), color, thickness)
    # Top-Right corner
    cv2.line(img, (x + w, y), (x + w - corner_len, y), color, thickness)
    cv2.line(img, (x + w, y), (x + w, y + corner_len), color, thickness)
    # Bottom-Left corner
    cv2.line(img, (x, y + h), (x + corner_len, y + h), color, thickness)
    cv2.line(img, (x, y + h), (x, y + h - corner_len), color, thickness)
    # Bottom-Right corner
    cv2.line(img, (x + w, y + h), (x + w - corner_len, y + h), color, thickness)
    cv2.line(img, (x + w, y + h), (x + w, y + h - corner_len), color, thickness)

def draw_translucent_panel(img, pt1, pt2, color, alpha):
    """Draws a translucent panel on the frame (hud style)."""
    overlay = img.copy()
    cv2.rectangle(overlay, pt1, pt2, color, -1)
    cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)

def draw_wrapped_text(img, text, position, max_width, font_face, font_scale, color, line_spacing=18, thickness=1):
    """Draws text with automatic word wrapping to fit inside custom panels."""
    words = text.split(' ')
    lines = []
    current_line = []
    
    for word in words:
        current_line.append(word)
        line_str = ' '.join(current_line)
        (w, h), _ = cv2.getTextSize(line_str, font_face, font_scale, thickness)
        if w > max_width:
            current_line.pop()
            lines.append(' '.join(current_line))
            current_line = [word]
            
    if current_line:
        lines.append(' '.join(current_line))
        
    x, y = position
    for line in lines:
        cv2.putText(img, line, (x, y), font_face, font_scale, color, thickness, cv2.LINE_AA)
        y += line_spacing
    return y

# -----------------------------------------------------------------------------
# ADMIN CONFIGURATION
# -----------------------------------------------------------------------------
def load_admin_config():
    if os.path.exists("admin_config.json") and os.path.exists("admin.jpg"):
        try:
            with open("admin_config.json", "r") as f:
                data = json.load(f)
            state.admin_name = data.get("admin_name", "Muhammad")
            encoding_list = data.get("admin_encoding", None)
            if encoding_list:
                state.admin_encoding = np.array(encoding_list)
                state.admin_registered = True
                log_event(f"System armed automatically. Admin '{state.admin_name}' loaded successfully.")
                return True
        except Exception as e:
            print(f"Error loading admin config: {e}")
    return False

def run_admin_setup(cap=None):
    print("\n" + "=" * 55)
    print("      AI ANTI-THEFT SECURITY SYSTEM - ADMIN SETUP")
    print("=" * 55)
    
    name = input("Enter Admin Name: ").strip()
    if not name:
        name = "Muhammad"
        
    print(f"\nSetting up webcam for face registration for: {name}")
    print("Position your face clearly in the camera feed.")
    print("Press 'S' to Save/Capture Face, or 'Q' to Cancel Setup.")
    
    own_cap = False
    if cap is None:
        cap = cv2.VideoCapture(0)
        own_cap = True
        
    if not cap.isOpened():
        print("Error: Could not open camera.")
        return False
        
    cv2.namedWindow("Admin Registration", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("Admin Registration", 800, 600)
    
    registered = False
    encoding = None
    
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Failed to capture frame.")
            break
            
        display_frame = frame.copy()
        h, w, _ = display_frame.shape
        
        # Scan for faces
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        face_locations = []
        if FACE_REC_AVAILABLE:
            face_locations = face_recognition.face_locations(rgb)
            
        # Draw Setup HUD
        # Top banner
        cv2.rectangle(display_frame, (0, 0), (w, 55), (15, 15, 15), -1)
        cv2.putText(display_frame, "ADMIN FACE REGISTRATION", (20, 35), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2, cv2.LINE_AA)
        
        # Bottom banner
        cv2.rectangle(display_frame, (0, h - 60), (w, h), (15, 15, 15), -1)
        cv2.putText(display_frame, "Press 'S' to Register & Save  |  'Q' to Exit Setup", 
                    (20, h - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1, cv2.LINE_AA)
        
        # Draw face indicators
        for (top, right, bottom, left) in face_locations:
            rect = (left, top, right - left, bottom - top)
            draw_corners(display_frame, rect, (0, 255, 0), 2, 20)
            cv2.putText(display_frame, "Ready to Register", (left, top - 10), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1, cv2.LINE_AA)
            
        cv2.imshow("Admin Registration", display_frame)
        
        key = cv2.waitKey(1) & 0xFF
        if key == ord('s') or key == ord('S'):
            if not FACE_REC_AVAILABLE:
                # Capture frame as admin directly if face_recognition library is missing
                cv2.imwrite("admin.jpg", frame)
                config_data = {"admin_name": name, "admin_encoding": None}
                with open("admin_config.json", "w") as f:
                    json.dump(config_data, f)
                registered = True
                log_event(f"Admin '{name}' registered (Face recognition bypass mode).")
                break
            
            if len(face_locations) == 0:
                print("No face detected! Please adjust your lighting/angle and try again.")
            elif len(face_locations) > 1:
                print("Multiple faces detected! Make sure only you are in the camera view.")
            else:
                # Grab encoding
                encodings = face_recognition.face_encodings(rgb, face_locations)
                if encodings:
                    encoding = encodings[0]
                    # Save image and configuration
                    cv2.imwrite("admin.jpg", frame)
                    config_data = {
                        "admin_name": name,
                        "admin_encoding": encoding.tolist()
                    }
                    with open("admin_config.json", "w") as f:
                        json.dump(config_data, f)
                    registered = True
                    log_event(f"Admin '{name}' registered successfully.")
                    break
        elif key == ord('q') or key == ord('Q'):
            print("Setup cancelled.")
            break
            
    if own_cap:
        cap.release()
    cv2.destroyWindow("Admin Registration")
    
    if registered:
        state.admin_name = name
        state.admin_encoding = encoding
        state.admin_registered = True
        return True
    return False

# -----------------------------------------------------------------------------
# FACE RECOGNITION AND DEEPFACE AGE THREAD
# -----------------------------------------------------------------------------
def face_analysis_worker():
    if not FACE_REC_AVAILABLE:
        return
        
    print("Face Analysis Worker started.")
    while state.running:
        if state.paused or not state.admin_registered:
            time.sleep(0.5)
            continue
            
        # Get frame copy safely
        with state.lock:
            if state.current_frame is None:
                frame_to_process = None
            else:
                frame_to_process = state.current_frame.copy()
                
        if frame_to_process is None:
            time.sleep(0.1)
            continue
            
        try:
            # Downscale frame for speed
            small_frame = cv2.resize(frame_to_process, (0, 0), fx=0.25, fy=0.25)
            rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
            
            # Find face locations and encodings
            locations = face_recognition.face_locations(rgb_small)
            encodings = face_recognition.face_encodings(rgb_small, locations)
            
            analyzed_faces = []
            has_unknown = False
            has_admin = False
            
            for (top, right, bottom, left), encoding in zip(locations, encodings):
                # Scale back coordinates
                top *= 4
                right *= 4
                bottom *= 4
                left *= 4
                
                name = "Unknown Person"
                if state.admin_encoding is not None:
                    # Lenient matching distance of 0.62 for sub-optimal lighting/cams
                    distances = face_recognition.face_distance([state.admin_encoding], encoding)
                    if len(distances) > 0 and distances[0] < 0.62:
                        name = state.admin_name
                        has_admin = True
                
                if name == "Unknown Person":
                    has_unknown = True
                    
                # Age and Gender estimation using DeepFace
                age_str = "Age: N/A"
                gender_str = "Gender: N/A"
                if DEEPFACE_AVAILABLE:
                    h, w, _ = frame_to_process.shape
                    # Add a padding margin to crop
                    pad_y = int((bottom - top) * 0.2)
                    pad_x = int((right - left) * 0.2)
                    y1 = max(0, top - pad_y)
                    y2 = min(h, bottom + pad_y)
                    x1 = max(0, left - pad_x)
                    x2 = min(w, right + pad_x)
                    
                    face_crop = frame_to_process[y1:y2, x1:x2]
                    if face_crop.size > 0:
                        try:
                            analysis = DeepFace.analyze(
                                img_path=face_crop,
                                actions=['age', 'gender'],
                                enforce_detection=False,
                                silent=True
                            )
                            if isinstance(analysis, list):
                                analysis = analysis[0]
                            age = int(analysis.get('age', 30))
                            # Display range for realism & error margins
                            age_str = f"Age: {age-2}-{age+2}"
                            
                            # Gender extraction
                            gender = analysis.get('dominant_gender')
                            if not gender:
                                gender = analysis.get('gender')
                            if gender:
                                if isinstance(gender, str):
                                    gender_str = gender
                                elif isinstance(gender, dict):
                                    gender_str = max(gender, key=gender.get)
                                else:
                                    gender_str = str(gender)
                            else:
                                gender_str = "N/A"
                        except Exception as e:
                            print(f"DeepFace analysis warning: {e}")
                            
                analyzed_faces.append({
                    'box': (top, right, bottom, left),
                    'name': name,
                    'age': age_str,
                    'gender': gender_str
                })
                
            # Update state variables
            with state.lock:
                state.detected_faces = analyzed_faces
                
                # Determine alert level
                if len(analyzed_faces) == 0:
                    # Keep previous non-alert state or go green
                    state.alert_level = "safe"
                elif has_admin:
                    state.alert_level = "safe"
                elif has_unknown:
                    state.alert_level = "alert"
                    # Capture snapshot of intruder (cooldown 10s)
                    now = time.time()
                    if now - state.last_snapshot_time > 10:
                        state.last_snapshot_time = now
                        save_snapshot(frame_to_process, "INTRUDER")
                else:
                    state.alert_level = "warning"
                    
        except Exception as e:
            print(f"Face Analysis Thread Error: {e}")
            
        time.sleep(1.5) # Throttled frame rate (from 0.4s to 1.5s) to dramatically cool down the CPU

# -----------------------------------------------------------------------------
# YOLO OBJECT DETECTION THREAD
# -----------------------------------------------------------------------------
def object_detection_worker():
    if not YOLO_AVAILABLE:
        return
        
    print("Object Detection Worker loading YOLOv8n...")
    try:
        model = YOLO("yolov8n.pt")
        print("YOLOv8n loaded successfully.")
    except Exception as e:
        print(f"Error loading YOLOv8n: {e}")
        return
        
    while state.running:
        if state.paused:
            time.sleep(0.5)
            continue
            
        with state.lock:
            if state.current_frame is None:
                frame_to_process = None
            else:
                frame_to_process = state.current_frame.copy()
                
        if frame_to_process is None:
            time.sleep(0.1)
            continue
            
        try:
            results = model(frame_to_process, verbose=False)
            found_objects = []
            
            if len(results) > 0:
                result = results[0]
                for box in result.boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    conf = float(box.conf[0])
                    cls = int(box.cls[0])
                    label = model.names[cls]
                    
                    if conf > 0.45: # Filter confidence
                        found_objects.append({
                            'box': (x1, y1, x2, y2),
                            'label': label,
                            'conf': conf
                        })
                        
            with state.lock:
                state.detected_objects = found_objects
                
        except Exception as e:
            print(f"Object Detection Thread Error: {e}")
            
        time.sleep(0.6) # Throttled to 0.6s to keep the laptop cool

# -----------------------------------------------------------------------------
# OLLAMA LOCAL AI BRAIN HANDLER
# -----------------------------------------------------------------------------
def process_ollama_query(query):
    # Assemble current environment context
    with state.lock:
        faces = [f"{f['name']} ({f.get('gender', 'Gender: N/A')}, {f['age']})" for f in state.detected_faces]
        objects = [o['label'] for o in state.detected_objects]
        motion = f"Active in {state.motion_zone} zone" if state.motion_detected else "Inactive"
        admin_active = "Yes" if any(f['name'] == state.admin_name for f in state.detected_faces) else "No"
        
    # Check if the query contains Urdu script characters
    import re
    is_urdu_script = bool(re.search(r'[\u0600-\u06FF]', query))
    is_roman_urdu = False
    
    # Simple heuristic for Roman Urdu (words commonly spoken in security/general query context)
    roman_urdu_keywords = ['hai', 'khatra', 'darwaze', 'kaun', 'kon', 'sab', 'theek', 'thik', 'kia', 'kya', 'aur', 'banda', 'larki', 'larka', 'koi', 'wahan', 'yahan']
    query_words = query.lower().split()
    match_count = sum(1 for w in query_words if w in roman_urdu_keywords)
    if match_count >= 2:
        is_roman_urdu = True
        
    # Auto-toggle system language to Urdu if Urdu query is detected
    if is_urdu_script or is_roman_urdu:
        with state.lock:
            state.language = "ur"
            
    # Compile prompt based on determined language
    with state.lock:
        current_lang = state.language

    if current_lang == "ur":
        context = (
            f"Anti-Theft System HUD Context:\n"
            f"- Admin '{state.admin_name}' Present: {admin_active}\n"
            f"- Visible Faces: {', '.join(faces) if faces else 'None'}\n"
            f"- Objects in View: {', '.join(set(objects)) if objects else 'None'}\n"
            f"- Motion status: {motion}\n"
        )
        prompt = (
            f"You are the local AI brain of a smart anti-theft security system named Nigah. "
            f"The user has asked a question in Urdu. Since the HUD screen overlay can only render Latin/English characters, "
            f"you MUST reply in natural Roman Urdu (Urdu written with English/Latin letters, e.g. 'Sab safe hai, koi khatra nahi hai' or 'Ek unknown banda center zone mein hai'). "
            f"Keep your response strictly under 2 sentences, alert, and highly professional.\n\n"
            f"{context}\n"
            f"User query (Urdu/Roman Urdu): \"{query}\"\n"
            f"System Response in Roman Urdu:"
        )
    else:
        context = (
            f"Anti-Theft System HUD Context:\n"
            f"- Admin '{state.admin_name}' Present: {admin_active}\n"
            f"- Visible Faces: {', '.join(faces) if faces else 'None'}\n"
            f"- Objects in View: {', '.join(set(objects)) if objects else 'None'}\n"
            f"- Motion status: {motion}\n"
        )
        prompt = (
            f"You are the local AI brain of a smart anti-theft security system named Nigah. "
            f"Use the system context below to answer the user's voice command/question. "
            f"Keep your response strictly under 2 sentences, alert, and highly professional.\n\n"
            f"{context}\n"
            f"User query: \"{query}\"\n"
            f"System Response:"
        )
    
    response_text = ""
    
    # Check for Groq API Key (Env variable or local txt file)
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not groq_key and os.path.exists("groq_api_key.txt"):
        try:
            with open("groq_api_key.txt", "r") as f:
                groq_key = f.read().strip()
        except Exception:
            pass

    if groq_key:
        try:
            import requests
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {groq_key}",
                "Content-Type": "application/json"
            }
            # llama-3.2-3b-preview is extremely fast and runs entirely in the cloud
            payload = {
                "model": "llama-3.2-3b-preview",
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 150
            }
            response = requests.post(url, json=payload, headers=headers, timeout=5)
            if response.status_code == 200:
                res_data = response.json()
                response_text = res_data['choices'][0]['message']['content'].strip()
            else:
                response_text = f"Groq API Error: {response.status_code} status code."
        except Exception as e:
            response_text = f"Groq Connection failed: {e}"
    else:
        # Fall back to local Ollama if Groq is not configured
        if OLLAMA_AVAILABLE:
            try:
                client = ollama.Client()
                response = client.chat(
                    model='llama3.2',
                    messages=[{'role': 'user', 'content': prompt}]
                )
                response_text = response['message']['content'].strip()
            except Exception as e:
                print(f"Ollama local model failed: {e}")
                response_text = f"Ollama connection issue. (Model offline)"
        else:
            response_text = "Ollama client library not available. Connect offline."
        
    with state.lock:
        state.chat_history.append((query, response_text))
        if len(state.chat_history) > 3:
            state.chat_history.pop(0)
        state.voice_status = "Idle"
        
    log_event(f"VOICE CMD: \"{query}\" -> AI BRAIN: \"{response_text}\"")

# -----------------------------------------------------------------------------
# VOICE COMMANDS WORKER
# ----------------------------------------------------------------------------def voice_commands_worker():
    if not SPEECH_REC_AVAILABLE:
        state.voice_status = "No Library"
        return
        
    r = sr.Recognizer()
    r.dynamic_energy_threshold = True
    mic = None
    
    try:
        mic = sr.Microphone()
        with mic as source:
            r.adjust_for_ambient_noise(source, duration=1.0)
    except Exception as e:
        print(f"Voice Warning: No microphone found ({e}). Voice system disabled.")
        print("FALLBACK: You can type your commands/queries directly in the terminal where this script is running!")
        state.voice_status = "No Mic"
        return

    print("Voice Recognition Thread started. Listening for 'Hey Nigah' / 'Nigah' (Bilingual: English & Urdu)")
    
    while state.running:
        if state.paused:
            time.sleep(0.5)
            continue
            
        try:
            with mic as source:
                with state.lock:
                    state.voice_status = "Idle"
                # Listen for any phrase (generous limit to capture wake word + query in one sentence)
                audio = r.listen(source, timeout=3.0, phrase_time_limit=8.0)
                
            try:
                # 1. Try to transcribe as English first
                transcription_en = ""
                try:
                    transcription_en = r.recognize_google(audio, language="en-US")
                except Exception:
                    pass
                
                transcription_en_lower = transcription_en.lower()
                detected_lang = None
                wake_word_used = None
                
                wake_words_en = ["hey nigah", "nigah", "niga", "negar", "negha", "nika", "he nigah"]
                for w in wake_words_en:
                     if w in transcription_en_lower:
                         detected_lang = "en"
                         wake_word_used = w
                         break
                         
                if detected_lang is None:
                     # 2. Try to transcribe as Urdu PK
                     transcription_ur = ""
                     try:
                         transcription_ur = r.recognize_google(audio, language="ur-PK")
                     except Exception:
                         pass
                         
                     wake_words_ur = ["نگاہ", "نگہ", "ہی نگاہ", "ہی نگہ"]
                     for w in wake_words_ur:
                         if w in transcription_ur:
                             detected_lang = "ur"
                             wake_word_used = w
                             break
                             
                if detected_lang is not None:
                     print(f"[Wake Word Detected in {detected_lang.upper()} using '{wake_word_used}']")
                     with state.lock:
                         state.language = detected_lang
                         
                     # Extract the query from the same audio transcription
                     query = ""
                     if detected_lang == "en":
                         pos = transcription_en_lower.find(wake_word_used)
                         query = transcription_en[pos + len(wake_word_used):].strip()
                         query = query.lstrip(",.?! ")
                     else:
                         pos = transcription_ur.find(wake_word_used)
                         query = transcription_ur[pos + len(wake_word_used):].strip()
                         query = query.lstrip(",.?! ")
                         
                     if query:
                         print(f"Direct Voice Query ({detected_lang.upper()}): '{query}'")
                         with state.lock:
                             state.voice_status = "Thinking..."
                         threading.Thread(target=process_ollama_query, args=(query,), daemon=True).start()
                     else:
                         # If query is empty, listen to follow-up query
                         print("Wake word only detected. Listening for follow-up query...")
                         with state.lock:
                             state.voice_status = "Listening..."
                             
                         lang_code = "ur-PK" if detected_lang == "ur" else "en-US"
                         with mic as source:
                             audio_query = r.listen(source, timeout=4.0, phrase_time_limit=6.0)
                             
                         with state.lock:
                             state.voice_status = "Thinking..."
                             
                         query = r.recognize_google(audio_query, language=lang_code)
                         print(f"Follow-up Voice Query ({detected_lang.upper()}): '{query}'")
                         threading.Thread(target=process_ollama_query, args=(query,), daemon=True).start()
                         
            except sr.UnknownValueError:
                pass
            except sr.RequestError as e:
                print(f"Speech Recognition Request Error: {e}")
                with state.lock:
                    state.voice_status = "Network Err"
                time.sleep(2)
            except sr.WaitTimeoutError:
                pass
                
        except Exception as e:
            print(f"Voice loop error: {e}")
            time.sleep(0.5)

# -----------------------------------------------------------------------------
# TERMINAL INPUT WORKER (FALLBACK / KEYBOARD INPUT FOR OLLAMA)
# -----------------------------------------------------------------------------
def terminal_input_worker():
    print("Terminal input listener ready. You can type queries directly here.")
    while state.running:
        try:
            user_input = input().strip()
            if not user_input:
                continue
                
            if user_input.lower() in ['q', 'quit', 'exit']:
                with state.lock:
                    state.running = False
                break
                
            with state.lock:
                state.voice_status = "Thinking..."
            print(f"Processing Terminal Prompt: '{user_input}'")
            
            # Run query handler in thread
            threading.Thread(target=process_ollama_query, args=(user_input,), daemon=True).start()
            
        except Exception:
            time.sleep(1)

# -----------------------------------------------------------------------------
# MAIN APPLICATION ENGINE
# -----------------------------------------------------------------------------
def main():
    # Load config or trigger setup
    config_loaded = load_admin_config()
    
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Fatal Error: Could not access the webcam.")
        return
        
    if not config_loaded:
        setup_success = run_admin_setup(cap)
        if not setup_success:
            print("Setup skipped or failed. Launching monitoring with default/anonymous profile.")
            # Set basic defaults
            state.admin_name = "Admin"
            state.admin_registered = False
            
    # Set video resolution (Webcam) to HD (1280x720)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    # Verify what actual resolution was set by the camera driver
    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"Webcam resolution configured to actual: {actual_w}x{actual_h}")
    
    # Start Background threads
    threads = []
    
    t_face = threading.Thread(target=face_analysis_worker, daemon=True)
    t_object = threading.Thread(target=object_detection_worker, daemon=True)
    t_voice = threading.Thread(target=voice_commands_worker, daemon=True)
    t_term = threading.Thread(target=terminal_input_worker, daemon=True)
    t_dash = threading.Thread(target=dashboard_server_worker, daemon=True)
    
    t_face.start()
    t_object.start()
    t_voice.start()
    t_term.start()
    t_dash.start()
    
    threads.extend([t_face, t_object, t_voice, t_term, t_dash])
    
    # Motion Detection initial states
    prev_gray = None
    frame_counter = 0
    current_motion_rects = []
    
    cv2.namedWindow("AI Security HUD", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("AI Security HUD", actual_w, actual_h)
    
    log_event("AI Security System active. Press 'P' to pause, 'R' to register admin, 'S' to snapshot, 'Q' to quit.")
    
    while state.running:
        ret, frame = cap.read()
        if not ret:
            print("Frame drop occurred.")
            time.sleep(0.03)
            continue
            
        # Yield CPU slightly to cool down the laptop (10ms)
        time.sleep(0.01)
        
        # Flip frame for mirror view (makes interaction feel natural)
        frame = cv2.flip(frame, 1)
        h, w, _ = frame.shape
        zone_width = w // 3
        
        # Share frame with analysis workers and fetch latest detections
        with state.lock:
            state.current_frame = frame.copy()
            current_faces = list(state.detected_faces)
            current_objects = list(state.detected_objects)
            current_chat = list(state.chat_history)
            current_voice_status = state.voice_status
            alert_lvl = state.alert_level
            paused_state = state.paused
            current_lang = state.language

        # Force alert mode if any weapon is detected
        has_weapon = any(o['label'] in ['knife', 'scissors', 'baseball bat'] for o in current_objects)
        if has_weapon:
            alert_lvl = "alert"
            with state.lock:
                state.alert_level = "alert"
            
        frame_counter += 1
        
        # 1. MOTION DETECTION (Runs on every 3rd frame to reduce CPU utilization)
        if frame_counter % 3 == 0:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (21, 21), 0)
            
            if prev_gray is None:
                prev_gray = gray
                
            frame_delta = cv2.absdiff(prev_gray, gray)
            thresh = cv2.threshold(frame_delta, 25, 255, cv2.THRESH_BINARY)[1]
            thresh = cv2.dilate(thresh, None, iterations=2)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            motion_active = False
            motion_zone = None
            current_motion_rects = []
            
            # Grid settings for continuous stationary motion (e.g. background fans)
            grid_w = max(1, w // 8)
            grid_h = max(1, h // 8)
            current_motion_grids = set()
            
            # Identify weapon-person associations to mark armed suspects
            armed_person_boxes = []
            for obj in current_objects:
                if obj['label'] in ['knife', 'scissors', 'baseball bat']:
                    ox1, oy1, ox2, oy2 = obj['box']
                    for p_obj in current_objects:
                        if p_obj['label'] == 'person':
                            px1, py1, px2, py2 = p_obj['box']
                            # Check overlap
                            if not (ox2 < px1 or ox1 > px2 or oy2 < py1 or oy1 > py2):
                                armed_person_boxes.append(p_obj['box'])
            
            # Keep motion contours drawn on the HUD
            for contour in contours:
                if cv2.contourArea(contour) < 2000: # Threshold size
                    continue
                motion_active = True
                (mx, my, mw, mh) = cv2.boundingRect(contour)
                cx = mx + mw // 2
                cy = my + mh // 2
                
                # Determine Zone
                if cx < zone_width:
                    motion_zone = "Left"
                elif cx < 2 * zone_width:
                    motion_zone = "Center"
                else:
                    motion_zone = "Right"
                    
                motion_desc = "Motion"
                matched_person = False
                
                # Check if this motion overlaps with a detected person
                for p_obj in current_objects:
                    if p_obj['label'] == 'person':
                        px1, py1, px2, py2 = p_obj['box']
                        if px1 <= cx <= px2 and py1 <= cy <= py2:
                            matched_person = True
                            rx = (cx - px1) / max(1, px2 - px1)
                            ry = (cy - py1) / max(1, py2 - py1)
                            if ry < 0.45:
                                # Upper half: arms/head
                                if rx < 0.35:
                                    motion_desc = "Right Hand Movement"
                                elif rx > 0.65:
                                    motion_desc = "Left Hand Movement"
                                else:
                                    motion_desc = "Upper Body/Head Movement"
                            else:
                                motion_desc = "Lower Body/Leg Movement"
                            break
                
                # If not a person, check if it is continuous background motion (like a fan)
                if not matched_person:
                    gx = cx // grid_w
                    gy = cy // grid_h
                    current_motion_grids.add((gx, gy))
                    
                    with state.lock:
                        count = state.static_motion_history.get((gx, gy), 0) + 1
                        state.static_motion_history[(gx, gy)] = count
                    
                    if count > 20: # Over ~1 second of continuous motion in the exact same spot
                        motion_desc = "Fan/Appliance Spin"
                    else:
                        motion_desc = "Environment Motion"
                        
                current_motion_rects.append((mx, my, mw, mh, motion_desc))
                
            prev_gray = gray # Update background tracking
            
            # Decay motion grids that did not have motion in this frame
            with state.lock:
                all_grids = list(state.static_motion_history.keys())
                for g in all_grids:
                    if g not in current_motion_grids:
                        state.static_motion_history[g] = max(0, state.static_motion_history[g] - 2)
                        if state.static_motion_history[g] == 0:
                            state.static_motion_history.pop(g)
            
            # Write motion status to global state
            with state.lock:
                state.motion_detected = motion_active
                state.motion_zone = motion_zone
                
            if motion_active:
                now = time.time()
                if now - state.last_motion_log_time > 8: # Throttle motion logs (8 seconds)
                    state.last_motion_log_time = now
                    log_event(f"Motion detected in [{motion_zone}] zone.")
                    
        # Draw motion bounding boxes on every frame
        for (mx, my, mw, mh, motion_desc) in current_motion_rects:
            cv2.rectangle(frame, (mx, my), (mx + mw, my + mh), (80, 220, 255), 1)
            cv2.putText(frame, motion_desc, (mx, my - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (80, 220, 255), 1, cv2.LINE_AA)
                    
        # 2. SCREEN OVERLAYS AND INTERFACES (HUD DRAWING)
        # Draw zones separator lines (Subtle HUD style dotted look)
        cv2.line(frame, (zone_width, 45), (zone_width, h - 130), (80, 80, 80), 1)
        cv2.line(frame, (2 * zone_width, 45), (2 * zone_width, h - 130), (80, 80, 80), 1)
        
        # Highlight motion zone if active
        if state.motion_detected and state.motion_zone:
            zx1 = 0 if state.motion_zone == "Left" else (zone_width if state.motion_zone == "Center" else 2 * zone_width)
            zx2 = zone_width if state.motion_zone == "Left" else (2 * zone_width if state.motion_zone == "Center" else w)
            # Tint motion zone red/yellow
            draw_translucent_panel(frame, (zx1, 45), (zx2, h - 130), (80, 220, 255), 0.1)
            cv2.putText(frame, f"MOTION: {state.motion_zone.upper()}", (zx1 + 10, h - 145),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (80, 220, 255), 1, cv2.LINE_AA)
            
        # Draw Object Bounding Boxes (Weapons are high alert Red, and armed suspects are flagged)
        for obj in current_objects:
            ox1, oy1, ox2, oy2 = obj['box']
            label = obj['label']
            conf = obj['conf']
            
            box_color = (255, 220, 100)
            label_text = f"{label} {int(conf*100)}%"
            
            # Weapon coloring rules
            if label in ['knife', 'scissors', 'baseball bat']:
                box_color = (80, 80, 255) # Red alert box
                label_text = f"⚠️ WEAPON: {label.upper()}"
            elif label == 'person':
                is_armed = False
                for abox in armed_person_boxes:
                    if abox == obj['box']:
                        is_armed = True
                        break
                if is_armed:
                    box_color = (80, 80, 255) # Red alert box
                    label_text = "⚠️ ARMED SUSPECT"
            
            # Draw cybernetic corner brackets
            draw_corners(frame, (ox1, oy1, ox2 - ox1, oy2 - oy1), box_color, 1, 12)
            cv2.putText(frame, label_text, (ox1, oy1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, box_color, 1, cv2.LINE_AA)
            
        # Draw Face Bounding Boxes
        for face in current_faces:
            top, right, bottom, left = face['box']
            name = face['name']
            age = face['age']
            
            box_color = (100, 255, 100) if name == state.admin_name else (80, 80, 255)
            
            # Corner brackets
            draw_corners(frame, (left, top, right - left, bottom - top), box_color, 2, 18)
            
            # Label background banner
            cv2.rectangle(frame, (left, top - 22), (right, top), box_color, -1)
            text_color = (0, 0, 0)
            cv2.putText(frame, f"{name} ({age})", (left + 5, top - 7),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, text_color, 1, cv2.LINE_AA)
            
        # Build HUD Panels
        # A. Top Bar
        top_bar_color = (15, 15, 15)
        draw_translucent_panel(frame, (0, 0), (w, 45), top_bar_color, 0.8)
        
        # System status LED dot & Title
        status_text = "MONITORING ACTIVE"
        led_color = (80, 220, 255)
        if alert_lvl == "alert":
            status_text = "INTRUDER WARNING"
            led_color = (80, 80, 255)
        elif alert_lvl == "safe" and any(f['name'] == state.admin_name for f in current_faces):
            status_text = "ADMIN PRESENT"
            led_color = (100, 255, 100)
            
        cv2.circle(frame, (20, 22), 6, led_color, -1)
        cv2.putText(frame, f"AI-SECURE // {status_text}", (35, 27),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, led_color, 2, cv2.LINE_AA)
        
        # Current Date & Time (Top Right)
        time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(frame, time_str, (w - 200, 27),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1, cv2.LINE_AA)
        
        # B. Left Sidebar Panel (System Data)
        left_panel_w = 230
        draw_translucent_panel(frame, (0, 45), (left_panel_w, h - 130), (10, 10, 10), 0.7)
        
        # Section Header
        sy = 70
        cv2.putText(frame, "» RADAR DATA", (15, sy), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 220, 100), 1, cv2.LINE_AA)
        cv2.line(frame, (15, sy + 6), (left_panel_w - 15, sy + 6), (80, 80, 80), 1)
        
        # Details list
        sy += 25
        status_txt = "ARMED" if not paused_state else "PAUSED"
        status_col = (100, 255, 100) if not paused_state else (80, 220, 255)
        cv2.putText(frame, f"System Mode: {status_txt}", (15, sy), cv2.FONT_HERSHEY_SIMPLEX, 0.4, status_col, 1, cv2.LINE_AA)
        
        sy += 18
        admin_online = "ONLINE" if any(f['name'] == state.admin_name for f in current_faces) else "STANDBY"
        admin_col = (100, 255, 100) if admin_online == "ONLINE" else (160, 160, 160)
        cv2.putText(frame, f"Admin Match: {admin_online}", (15, sy), cv2.FONT_HERSHEY_SIMPLEX, 0.4, admin_col, 1, cv2.LINE_AA)
        
        sy += 18
        mot_txt = f"YES ({motion_zone})" if motion_active else "NO"
        mot_col = (80, 220, 255) if motion_active else (160, 160, 160)
        cv2.putText(frame, f"Motion Event: {mot_txt}", (15, sy), cv2.FONT_HERSHEY_SIMPLEX, 0.4, mot_col, 1, cv2.LINE_AA)
        
        sy += 18
        lang_txt = "ENGLISH" if current_lang == "en" else "URDU"
        cv2.putText(frame, f"System Lang: {lang_txt} (L)", (15, sy), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (80, 220, 255), 1, cv2.LINE_AA)
        
        # Section Header 2: Object Detections
        sy += 35
        cv2.putText(frame, "» DETECTED OBJECTS", (15, sy), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 220, 100), 1, cv2.LINE_AA)
        cv2.line(frame, (15, sy + 6), (left_panel_w - 15, sy + 6), (80, 80, 80), 1)
        
        # Count objects
        sy += 22
        if current_objects:
            obj_counts = collections.Counter([o['label'] for o in current_objects])
            for item, count in obj_counts.items():
                cv2.putText(frame, f"• {item.capitalize()} (x{count})", (15, sy),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4, (240, 240, 240), 1, cv2.LINE_AA)
                sy += 18
        else:
            cv2.putText(frame, "[No items in scan]", (15, sy),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (120, 120, 120), 1, cv2.LINE_AA)
            
        # C. Bottom Panel (Voice Chat & AI Brain)
        bottom_bar_h = 130
        draw_translucent_panel(frame, (0, h - bottom_bar_h), (w, h), (15, 15, 15), 0.85)
        
        # Header bottom panel
        by = h - bottom_bar_h + 20
        cv2.putText(frame, "» LOCAL AI BRAIN (llama3.2)", (20, by), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 220, 100), 1, cv2.LINE_AA)
        
        # Mic status tracker
        mic_color = (120, 120, 120)
        if current_voice_status == "Listening...":
            mic_color = (80, 220, 255) # yellow-cyan
        elif current_voice_status == "Thinking...":
            mic_color = (180, 100, 255) # purple
        elif current_voice_status == "Idle":
            mic_color = (100, 255, 100) # green
            
        cv2.putText(frame, f"Mic Status: {current_voice_status.upper()}", (w - 240, by),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, mic_color, 1, cv2.LINE_AA)
        
        # Divider line
        cv2.line(frame, (20, by + 6), (w - 20, by + 6), (80, 80, 80), 1)
        
        # Chat History feed
        by += 20
        if current_chat:
            # Show the most recent question-answer exchange
            last_q, last_a = current_chat[-1]
            cv2.putText(frame, f"YOU: \"{last_q}\"", (20, by),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
            
            # Wrap system answer to prevent clipping
            draw_wrapped_text(frame, f"SYSTEM: {last_a}", (20, by + 18), w - 40,
                              cv2.FONT_HERSHEY_SIMPLEX, 0.4, (100, 255, 100), line_spacing=15)
        else:
            cv2.putText(frame, "System idle. Say 'Hey Nigah' to trigger voice AI or press Enter in terminal.",
                        (20, by + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (140, 140, 140), 1, cv2.LINE_AA)
            
        # D. Outer HUD Frame Border (Color Coded Alert Status)
        border_col = (100, 255, 100) # Green default safe
        if alert_lvl == "alert":
            border_col = (80, 80, 255) # Red alert
        elif alert_lvl == "warning":
            border_col = (80, 220, 255) # Yellow warning
            
        cv2.rectangle(frame, (0, 0), (w, h), border_col, 3)
        
        # E. Paused Mode Warning Overlay
        if paused_state:
            # Dim the video feed
            draw_translucent_panel(frame, (0, 0), (w, h), (0, 0, 0), 0.6)
            cv2.putText(frame, "MONITORING SUSPENDED", (w // 2 - 130, h // 2),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (80, 220, 255), 2, cv2.LINE_AA)
            cv2.putText(frame, "Press 'P' to resume monitoring", (w // 2 - 120, h // 2 + 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1, cv2.LINE_AA)
            
        # Display HUD Frame
        cv2.imshow("AI Security HUD", frame)
        
        # Handle Hotkeys
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or key == ord('Q'):
            log_event("System shutdown triggered by Admin.")
            break
            
        elif key == ord('p') or key == ord('P'):
            with state.lock:
                state.paused = not state.paused
            status_word = "paused" if state.paused else "resumed"
            log_event(f"System monitoring {status_word} by Admin.")
            
        elif key == ord('r') or key == ord('R'):
            log_event("Admin face re-registration triggered.")
            # Stop capture temporarily to release window
            cap.release()
            cv2.destroyWindow("AI Security HUD")
            # Run setup
            run_admin_setup(None)
            # Re-init capture
            cap = cv2.VideoCapture(0)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            cv2.namedWindow("AI Security HUD", cv2.WINDOW_NORMAL)
            cv2.resizeWindow("AI Security HUD", actual_w, actual_h)
            prev_gray = None
            
        elif key == ord('s') or key == ord('S'):
            # Save manual snapshot
            save_snapshot(frame, "MANUAL")
            
        elif key == ord('l') or key == ord('L'):
            with state.lock:
                state.language = "ur" if state.language == "en" else "en"
            log_event(f"System language switched to: {state.language.upper()}")
            
    # Cleanup
    with state.lock:
        state.running = False
        
    cap.release()
    cv2.destroyAllWindows()
    print("AI Security System shutdown complete.")

# -----------------------------------------------------------------------------
# CLOUD DASHBOARD WEB SERVER
# -----------------------------------------------------------------------------
class SecuritySystemDashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return # Disable HTTP request spam in console

    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            try:
                with open('dashboard.html', 'rb') as f:
                    self.wfile.write(f.read())
            except Exception as e:
                self.wfile.write(f"<h3>Dashboard Error: {e}</h3>".encode())
                
        elif self.path == '/api/status':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            
            with state.lock:
                admin_present = any(f['name'] == state.admin_name for f in state.detected_faces)
                status_data = {
                    'alert_level': state.alert_level,
                    'paused': state.paused,
                    'admin_present': admin_present,
                    'motion_detected': state.motion_detected,
                    'motion_zone': state.motion_zone or 'Inactive',
                    'objects_count': len(state.detected_objects),
                    'language': state.language,
                    'camera_active': state.running and (state.current_frame is not None)
                }
                
            logs = []
            if os.path.exists('events.log'):
                try:
                    with open('events.log', 'r') as f:
                        lines = f.readlines()[-15:]
                        for line in reversed(lines):
                            if ']' in line:
                                parts = line.split(']', 1)
                                time_str = parts[0].replace('[', '').strip()
                                msg = parts[1].strip()
                                
                                log_type = 'safe'
                                if 'INTRUDER' in msg or 'ALERT' in msg:
                                    log_type = 'alert'
                                elif 'Motion' in msg or 'Warning' in msg:
                                    log_type = 'warning'
                                    
                                logs.append({
                                    'time': time_str.split()[-1] if len(time_str.split()) > 1 else time_str,
                                    'message': msg,
                                    'type': log_type
                                })
                except Exception:
                    pass
            status_data['logs'] = logs
            
            snapshots = []
            if os.path.exists('snapshots'):
                try:
                    files = sorted(os.listdir('snapshots'), reverse=True)[:12]
                    for file in files:
                        if file.endswith('.jpg'):
                            parts = file.replace('.jpg', '').split('_')
                            type_str = parts[1] if len(parts) > 1 else 'Snapshot'
                            # Construct timestamp representation
                            time_str = ""
                            if len(parts) > 3:
                                yyyymmdd = parts[2]
                                hhmmss = parts[3]
                                if len(yyyymmdd) == 8 and len(hhmmss) == 6:
                                    time_str = f"{yyyymmdd[0:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:8]} {hhmmss[0:2]}:{hhmmss[2:4]}:{hhmmss[4:6]}"
                            if not time_str:
                                time_str = file
                            snapshots.append({
                                'url': f'/snapshots/{file}',
                                'time': time_str,
                                'type': type_str
                            })
                except Exception:
                    pass
            status_data['snapshots'] = snapshots
            
            self.wfile.write(json.dumps(status_data).encode())
            
        elif self.path.startswith('/snapshots/'):
            filename = self.path.replace('/snapshots/', '')
            filepath = os.path.join('snapshots', filename)
            if os.path.exists(filepath) and not '..' in filename:
                self.send_response(200)
                self.send_header('Content-Type', 'image/jpeg')
                self.end_headers()
                try:
                    with open(filepath, 'rb') as f:
                        self.wfile.write(f.read())
                except Exception:
                    pass
            else:
                self.send_error(404, 'File not found')
                
        elif self.path == '/api/feed':
            self.send_response(200)
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
            self.end_headers()
            
            while state.running:
                if state.paused:
                    time.sleep(0.5)
                    continue
                    
                with state.lock:
                    frame = state.current_frame.copy() if state.current_frame is not None else None
                    
                if frame is not None:
                    ret, jpeg = cv2.imencode('.jpg', frame)
                    if ret:
                        try:
                            self.wfile.write(b'--frame\r\n')
                            self.send_header('Content-Type', 'image/jpeg')
                            self.send_header('Content-Length', str(len(jpeg)))
                            self.end_headers()
                            self.wfile.write(jpeg.tobytes())
                            self.wfile.write(b'\r\n')
                        except Exception:
                            break
                time.sleep(0.06) # Stream limit ~16 FPS to optimize cpu/network bandwidth
                
        else:
            self.send_error(404, 'Page not found')

    def do_POST(self):
        if self.path == '/api/control':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            
            try:
                data = json.loads(post_data.decode())
                action = data.get('action')
                if action == 'pause':
                    with state.lock:
                        state.paused = not state.paused
                    log_event(f"System monitoring {'paused' if state.paused else 'resumed'} from Cloud App.")
                elif action == 'snapshot':
                    with state.lock:
                        frame = state.current_frame.copy() if state.current_frame is not None else None
                    if frame is not None:
                        save_snapshot(frame, "CLOUD")
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'status': 'ok'}).encode())
            except Exception as e:
                self.send_error(400, f'Bad Request: {e}')

def dashboard_server_worker():
    server_address = ('', 5000)
    try:
        httpd = HTTPServer(server_address, SecuritySystemDashboardHandler)
        print("Cloud Dashboard App running at: http://localhost:5000")
        httpd.serve_forever()
    except Exception as e:
        print(f"Web server failed to start: {e}")

if __name__ == "__main__":
    main()
