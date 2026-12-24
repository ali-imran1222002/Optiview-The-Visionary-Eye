import RPi.GPIO as gp
from time import sleep
gp.setmode(gp.BCM)
gp.setup(24,gp.IN)
while True:
    try:
        if (not gp.input(24)) == True:
            print("Obstacle")
        elif (not gp.input(24)) == False:
            print("Clear")
    except KeyboardInterrupt:
        gp.cleanup()
        break