from flask import Flask, render_template, jsonify, request
import requests, time, os, threading
import pyttsx3
import RPi.GPIO as GPIO
import speech_recognition as sr
import ctypes
from gtts import gTTS
import subprocess
import uuid

# ─────────────── system / audio tweaks ──────────────────────
asound = ctypes.CDLL('libasound.so')
asound.snd_lib_error_set_handler(None)
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "hide"
os.environ['SDL_AUDIODRIVER'] = 'alsa'

# ─────────────── GPIO pin config ────────────────────────────
ULTRASONIC_TRIG = 15
ULTRASONIC_ECHO = 14
IR_SENSOR_PIN   = 24

GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)
GPIO.setup(ULTRASONIC_TRIG, GPIO.OUT)
GPIO.setup(ULTRASONIC_ECHO, GPIO.IN)
GPIO.setup(IR_SENSOR_PIN, GPIO.IN)

# ─────────────── Flask app & global state ───────────────────
app = Flask(__name__)
SERVER_URL = 'http://192.168.100.245:5002/inference'

status = {
    'step': 'Waiting to start…',
    'result': None,
    'image_path': 'static/capture.jpg',
    'paused': True,
    'ultrasonic_distance': None,
    'ir_status': 'Unknown',
    'vision_mode': False,
    'activated': False,
    'busy': False
}

lock = threading.Lock()

# ────────────────────── helpers ─────────────────────────────
def speak_text(text: str) -> None:
    with lock:
        print("\U0001F5E3️", text)
        try:
            filename = f"response_{uuid.uuid4().hex}.mp3"
            tts = gTTS(text=text, lang='en')
            tts.save(filename)
            subprocess.run(['mpg123', filename], check=True)
            os.remove(filename)
        except Exception as e:
            print("❌ TTS Error:", e)

def measure_distance() -> float:
    with lock:
        GPIO.output(ULTRASONIC_TRIG, False)
        time.sleep(0.05)
        GPIO.output(ULTRASONIC_TRIG, True)
        time.sleep(0.00001)
        GPIO.output(ULTRASONIC_TRIG, False)

        pulse_start, pulse_end = time.time(), time.time()
        while GPIO.input(ULTRASONIC_ECHO) == 0:
            pulse_start = time.time()
        while GPIO.input(ULTRASONIC_ECHO) == 1:
            pulse_end = time.time()

        pulse_duration = pulse_end - pulse_start
        return round((pulse_duration * 34300) / 2, 2)

def read_ir_sensor() -> str:
    with lock:
        return 'Obstacle' if not GPIO.input(IR_SENSOR_PIN) else 'Clear'

# ──────────────────── vision thread ─────────────────────────
def vision_loop():
    while True:
        if status['activated'] and not status['paused'] and not status['busy']:
            status['busy'] = True
            try:
                with lock:
                    print("\U0001F4F8 Capturing image…")
                    status['step'] = '📸 Capturing image…'
                    image_path = "static/capture.jpg"
                    os.system(f"libcamera-still -o {image_path} --immediate --nopreview")

                print("📤 Sending image…")
                status['step'] = '📤 Sending image…'
                with open(image_path, 'rb') as f:
                    response = requests.post(SERVER_URL, files={'image': f})
                print("✅ Response code:", response.status_code)

                if response.status_code == 200:
                    result = response.json()
                    status['result'] = result
                    status['step'] = '✅ Detection complete.'

                    description = result.get('description') or "I'm sorry, I couldn't understand the scene."
                    ir_status = status['ir_status']
                    distance = status.get('ultrasonic_distance')
                    dist_phrase = f" The obstacle is about {distance:.0f} centimetres away." if isinstance(distance, (int, float)) else ""

                    full_summary = f"{description} IR sensor shows: {ir_status}.{dist_phrase}"
                    speak_text(full_summary)
                else:
                    speak_text(f"Server error {response.status_code}.")
            except Exception as e:
                print("❌ Vision error:", e)
                speak_text("There was a problem analyzing the image.")
            finally:
                status['busy'] = False
        time.sleep(10)

# ─────────────────── sensor/utility threads ─────────────────
def capture_and_send():
    while True:
        if not status['paused']:
            status['step'] = 'Tracking sensors…'
        try:
            status['ultrasonic_distance'] = measure_distance()
        except:
            status['ultrasonic_distance'] = 'Error'
        try:
            ir_status = read_ir_sensor()
            status['ir_status'] = ir_status
            if ir_status == 'Obstacle':
                os.system('aplay beep.wav')
        except:
            status['ir_status'] = 'Error'
        time.sleep(5)

def listen_for_commands():
    r = sr.Recognizer()
    mic = sr.Microphone()
    wake_words = ["hey", "hi", "hello", "vision start"]

    while True:
        try:
            if status.get('busy'):
                print("⏳ System busy, skipping voice input.")
                time.sleep(1)
                continue

            with mic as source:
                with lock:
                    r.adjust_for_ambient_noise(source, duration=0.5)
                    print("🎤 Listening…")
                    audio = r.listen(source, phrase_time_limit=4)
            transcript = r.recognize_google(audio).lower()
            print(f"🔈 Heard: {transcript}")

            if not status['activated']:
                if any(word in transcript for word in wake_words):
                    status['activated'] = True
                    status['paused'] = False
                    speak_text("I'm ready. Vision is active.")
            else:
                if "pause" in transcript:
                    status['paused'] = True
                    speak_text("System paused.")
                elif "resume" in transcript:
                    status['paused'] = False
                    speak_text("Resuming system.")
                elif "stop" in transcript or "shutdown" in transcript:
                    status['activated'] = False
                    status['paused'] = True
                    speak_text("Vision system stopped. Say hello to start again.")
                else:
                    speak_text("Command noted. System is running.")
        except sr.UnknownValueError:
            print("❌ Could not understand.")
        except Exception as e:
            print(f"⚠️ Voice error: {e}")
        time.sleep(1)

# ───────────────────── Flask routes ────────────────────────
@app.route('/')
def index():
    return render_template(
        'index.html',
        result=status['result'],
        ir=status['ir_status'],
        distance=status['ultrasonic_distance'],
        step=status['step'],
        image_path=status['image_path'],
        paused=status['paused'],
        now=int(time.time())
    )

@app.route('/status')
def get_status():
    return jsonify(status)

@app.route('/toggle', methods=['POST'])
def toggle_capture():
    status['paused'] = not status['paused']
    return jsonify({'paused': status['paused']})

# ──────────────────────── main ─────────────────────────────
if __name__ == '__main__':
    threading.Thread(target=capture_and_send, daemon=True).start()
    threading.Thread(target=vision_loop, daemon=True).start()
    threading.Thread(target=listen_for_commands, daemon=True).start()
    app.run(host='0.0.0.0', port=8000)
