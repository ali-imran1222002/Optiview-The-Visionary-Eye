import pyaudio
import wave

# Settings
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 44100  # Sample rate
CHUNK = 1024  # Frames per buffer
RECORD_SECONDS = 5
OUTPUT_FILENAME = "mic_test_output.wav"

# Initialize
audio = pyaudio.PyAudio()

print("Starting microphone test. Speak now...")

stream = audio.open(format=FORMAT,
                    channels=CHANNELS,
                    rate=RATE,
                    input=True,
                    frames_per_buffer=CHUNK)

frames = []

# Recording
for _ in range(0, int(RATE / CHUNK * RECORD_SECONDS)):
    data = stream.read(CHUNK)
    frames.append(data)

# Stop Recording
stream.stop_stream()
stream.close()
audio.terminate()

# Save the file
with wave.open(OUTPUT_FILENAME, 'wb') as wf:
    wf.setnchannels(CHANNELS)
    wf.setsampwidth(audio.get_sample_size(FORMAT))
    wf.setframerate(RATE)
    wf.writeframes(b''.join(frames))

print(f"✅ Recording saved as '{OUTPUT_FILENAME}'. Play it using: aplay {OUTPUT_FILENAME}")
