import RPi.GPIO as GPIO
import time

# === GPIO Setup ===
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

# Ultrasonic Sensor Pins
TRIG = 14
ECHO = 15

# IR Sensor Pins
IR1 = 23
IR2 = 24

# Setup Pins
GPIO.setup(TRIG, GPIO.OUT)
GPIO.setup(ECHO, GPIO.IN)
GPIO.setup(IR1, GPIO.IN)
GPIO.setup(IR2, GPIO.IN)

def measure_distance():
    # Send 10us pulse to trigger
    GPIO.output(TRIG, True)
    time.sleep(0.00001)
    GPIO.output(TRIG, False)

    # Wait for echo to go high
    while GPIO.input(ECHO) == 0:
        pulse_start = time.time()
    
    # Wait for echo to go low
    while GPIO.input(ECHO) == 1:
        pulse_end = time.time()

    pulse_duration = pulse_end - pulse_start
    distance = pulse_duration * 17150  # Sound speed = 34300 cm/s
    distance = round(distance, 2)
    return distance

try:
    print("Testing sensors. Press Ctrl+C to stop.")
    while True:
        ir1_state = GPIO.input(IR1)
        ir2_state = GPIO.input(IR2)
        distance = measure_distance()

        print("\n--- Sensor Readings ---")
        print(f"IR Sensor 1: {'Object Detected' if ir1_state == 0 else 'Clear'}")
        print(f"IR Sensor 2: {'Object Detected' if ir2_state == 0 else 'Clear'}")
        print(f"Ultrasonic Distance: {distance} cm")

        time.sleep(1)

except KeyboardInterrupt:
    print("Exiting gracefully.")
    GPIO.cleanup()