from time import sleep_ms, sleep_us

class I2cLcd:
    def __init__(self, i2c, addr, rows, cols):
        self.i2c = i2c
        self.addr = addr
        self.rows = rows
        self.cols = cols

        self.BL = 0x08    # backlight
        self.EN = 0x04    # enable
        self.RS = 0x01    # register select

        sleep_ms(50)
        self._write4(0x03)
        sleep_ms(5)
        self._write4(0x03)
        sleep_ms(5)
        self._write4(0x03)
        self._write4(0x02)

        self.cmd(0x28)
        self.cmd(0x0C)
        self.cmd(0x06)
        self.clear()

    def _write4(self, data, rs=0):
        byte = (data << 4) | self.BL | rs
        self.i2c.writeto(self.addr, bytes([byte | self.EN]))
        sleep_us(1)
        self.i2c.writeto(self.addr, bytes([byte]))

    def cmd(self, cmd):
        self._write4(cmd >> 4)
        self._write4(cmd & 0x0F)

    def write_char(self, char):
        self._write4(char >> 4, self.RS)
        self._write4(char & 0x0F, self.RS)

    def clear(self):
        self.cmd(0x01)
        sleep_ms(2)

    def move_to(self, col, row):
        self.cmd(0x80 + col + (0x40 * row))

    def putstr(self, s):
        for c in s:
            self.write_char(ord(c))

