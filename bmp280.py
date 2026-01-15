from micropython import const
import struct
import time

# BMP280 registers
BMP280_I2CADDR = const(0x76)
BMP280_CHIPID = const(0xD0)
BMP280_RESET = const(0xE0)
BMP280_CTRL_MEAS = const(0xF4)
BMP280_CONFIG = const(0xF5)
BMP280_PRESS_MSB = const(0xF7)
BMP280_TEMP_MSB = const(0xFA)

class BMP280:
    def __init__(self, i2c, addr=BMP280_I2CADDR):
        self.i2c = i2c
        self.addr = addr

        # Read calibration data
        self.cal = self._read_calibration()

        # Configure sensor
        self.i2c.writeto_mem(self.addr, BMP280_CTRL_MEAS, b'\x27')  # temp & pressure, normal mode
        self.i2c.writeto_mem(self.addr, BMP280_CONFIG, b'\xA0')     # standby 1000ms

    def _read_calibration(self):
        calib = self.i2c.readfrom_mem(self.addr, 0x88, 24)
        return struct.unpack('<HhhHhhhhhhhh', calib)

    def read_raw(self):
        data = self.i2c.readfrom_mem(self.addr, BMP280_PRESS_MSB, 6)
        pres_raw = (data[0] << 12) | (data[1] << 4) | (data[2] >> 4)
        temp_raw = (data[3] << 12) | (data[4] << 4) | (data[5] >> 4)
        return temp_raw, pres_raw

    def temperature(self):
        temp_raw, _ = self.read_raw()
        dig_T1, dig_T2, dig_T3 = self.cal[:3]

        var1 = (((temp_raw >> 3) - (dig_T1 << 1)) * dig_T2) >> 11
        var2 = (((((temp_raw >> 4) - dig_T1) * ((temp_raw >> 4) - dig_T1)) >> 12) * dig_T3) >> 14
        self.t_fine = var1 + var2

        return ((self.t_fine * 5 + 128) >> 8) / 100


    def pressure(self):
        _, pres_raw = self.read_raw()
        dig_P = self.cal[3:]

        var1 = self.t_fine - 128000
        var2 = var1 * var1 * dig_P[5]
        var2 += ((var1 * dig_P[4]) << 17)
        var2 += (dig_P[3] << 35)
        var1 = ((var1 * var1 * dig_P[2]) >> 8) + ((var1 * dig_P[1]) << 12)
        var1 = (((1 << 47) + var1) * dig_P[0]) >> 33

        if var1 == 0:
            return 0

        p = 1048576 - pres_raw
        p = (((p << 31) - var2) * 3125) // var1
        var1 = (dig_P[8] * (p >> 13) * (p >> 13)) >> 25
        var2 = (dig_P[7] * p) >> 19

        return ((p + var1 + var2) >> 8) / 256
