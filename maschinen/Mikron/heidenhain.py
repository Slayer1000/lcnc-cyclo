#!/usr/bin/env python3
import hal
import serial
import time

# HAL Setup
h = hal.component("heidenhain")
h.newpin("feed-override", hal.HAL_FLOAT, hal.HAL_OUT)
h.newpin("spindle-override", hal.HAL_FLOAT, hal.HAL_OUT)
h.newpin("key-start", hal.HAL_BIT, hal.HAL_OUT)
h.newpin("key-stop", hal.HAL_BIT, hal.HAL_OUT)
# ... weitere Tasten-Pins hier ergänzen
h.ready()

try:
    # Seriellen Port mit kurzem Timeout öffnen
    ser = serial.Serial('/dev/ttyACM0', 115200, timeout=0.01)
    
    while True:
        if ser.in_waiting > 0:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            
            # Poti Verarbeitung
            if line.startswith("P:"):
                try:
                    parts = line.split(':')
                    h['feed-override'] = float(parts[1]) / 100.0
                    h['spindle-override'] = float(parts[2]) / 100.0
                except: continue

            # Tasten Verarbeitung
            elif line.startswith("K:"):
                key = line.split(':')[1]
                if key == "RUN_Prog":
                    h['key-start'] = True
                    time.sleep(0.1) # Impuls für LinuxCNC halten
                    h['key-start'] = False
                elif key == "STOP":
                    h['key-stop'] = True
                    time.sleep(0.1)
                    h['key-stop'] = False
        
        time.sleep(0.01) # CPU-Last senken
except Exception as e:
    print(f"Fehler in Komponente: {e}")