from machine import Pin, I2C
import network, time, ujson, dht
from umqtt.simple import MQTTClient
from bmp280 import BMP280
from i2c_lcd import I2cLcd

# ================= WIFI =================
SSID = "QWERTY"
PASSWORD = "WifiQWERTY12345@Home#67890"

wifi = network.WLAN(network.STA_IF)
wifi.active(True)
wifi.connect(SSID, PASSWORD)
while not wifi.isconnected():
    time.sleep(1)

# ================= MQTT =================
BROKER = "broker.mqttdashboard.com"
CLIENT_ID = "ESP32_WEATHER"

TOPIC_DATA = b"weather/data"
TOPIC_FAN = b"weather/fan"
TOPIC_BUZZER = b"weather/buzzer"
TOPIC_FORCE_FORECAST = b"weather/forecast/force"

client = MQTTClient(CLIENT_ID, BROKER)
client.connect()

# ================= OUTPUT =================
fan = Pin(25, Pin.OUT)      # RELAY (ACTIVE LOW)
buzzer = Pin(15, Pin.OUT)

RELAY_ON  = 0
RELAY_OFF = 1

fan.value(RELAY_OFF)
buzzer.value(0)

# ================= SENSORS =================
i2c = I2C(0, scl=Pin(22), sda=Pin(21))
bmp = BMP280(i2c,0x76)
lcd = I2cLcd(i2c, 0x27, 2, 16)
dht_sensor = dht.DHT22(Pin(4))

# ================= STATES =================
fan_manual = False
buzzer_manual = False

fan_manual_state = False
buzzer_manual_state = False

fan_manual_time = 0
buzzer_manual_time = 0

AUTO_TIMEOUT = 20  # seconds

force_forecast = False
force_time = 0
last_auto_forecast = time.time()

# ================= FORECAST =================
def get_forecast(temp, hum, pressure):
    if hum > 80:
        return "Rain Expected"
    elif pressure < 1000:
        return "Storm Alert"
    elif temp > 35:
        return "Very Hot"
    else:
        return "Clear Weather"

# ================= MQTT CALLBACK =================
def mqtt_callback(topic, msg):
    global fan_manual, buzzer_manual
    global fan_manual_state, buzzer_manual_state
    global fan_manual_time, buzzer_manual_time
    global force_forecast, force_time

    if topic == TOPIC_FAN:
        fan_manual = True
        fan_manual_time = time.time()
        fan_manual_state = (msg == b"ON")
        fan.value(RELAY_ON if fan_manual_state else RELAY_OFF)

    elif topic == TOPIC_BUZZER:
        buzzer_manual = True
        buzzer_manual_time = time.time()
        buzzer_manual_state = (msg == b"ON")
        buzzer.value(1 if buzzer_manual_state else 0)

    elif topic == TOPIC_FORCE_FORECAST:
        force_forecast = True
        force_time = time.time()

client.set_callback(mqtt_callback)
client.subscribe(TOPIC_FAN)
client.subscribe(TOPIC_BUZZER)
client.subscribe(TOPIC_FORCE_FORECAST)

# ================= LCD INIT =================
lcd.putstr("Weather System")
time.sleep(2)
lcd.clear()

# ================= MAIN LOOP =================
while True:
    try:
        client.check_msg()

        dht_sensor.measure()
        temp = dht_sensor.temperature()
        hum = dht_sensor.humidity()
        pressure = bmp.pressure() / 100
        t = bmp.temperature()
    

        forecast = get_forecast(temp, hum, pressure)

        now = time.time()

        # ---------- AUTO RESTORE ----------
        if fan_manual and (now - fan_manual_time > AUTO_TIMEOUT):
            fan_manual = False

        if buzzer_manual and (now - buzzer_manual_time > AUTO_TIMEOUT):
            buzzer_manual = False

        # ---------- AUTO CONTROL ----------
        if not fan_manual:
            fan.value(RELAY_ON if temp > 35 else RELAY_OFF)

        if not buzzer_manual:
            buzzer.value(1 if temp > 38 else 0)

        # ---- LCD FORECAST (AUTO EVERY 1 MIN FOR 3 SEC) ----
        if time.time() - last_auto_forecast > 60:
            lcd.clear() lcd.putstr("Forecast")
            lcd.move_to(0, 1)
            lcd.putstr(forecast[:16])
            time.sleep(3)
            last_auto_forecast = time.time()
        # ---- LCD FORCED FORECAST (ADMIN) ----
        elif force_forecast and time.time() - force_time < 3:
            lcd.clear()
            lcd.putstr("Forecast")
            lcd.move_to(0, 1)
            lcd.putstr(forecast[:16])
        else:
            force_forecast = False
            lcd.clear()
            lcd.putstr("T:{:.1f}C H:{:.0f}%".format(temp, hum))
            lcd.move_to(0, 1)
            lcd.putstr("P:{:.0f}hPa".format(pressure))

        # ---------- MQTT DATA ----------
        payload = {
            "temperature": temp,
            "humidity": hum,
            "pressure": pressure,
            "forecast": forecast,
            "fan": fan.value() == RELAY_ON,
            "buzzer": buzzer.value() == 1,
            "autoFan": not fan_manual,
            "autoBuzzer": not buzzer_manual,
            "timestamp": time.time()
        }

        client.publish(TOPIC_DATA, ujson.dumps(payload))

    except Exception as e:
        print("Error:", e)

    time.sleep(3)

