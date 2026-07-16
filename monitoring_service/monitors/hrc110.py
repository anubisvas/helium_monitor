import serial
import time


class HRC110Monitor:

    def __init__(self, port, baudrate):
        self.port = port
        self.baudrate = baudrate

    def read_pressure(self):

        with serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            timeout=2,
            #write_timeout=2
        ) as ser:

            ser.reset_input_buffer()
            ser.write(b"MEAS? 2\r\n")

            start = time.time()
            timeout_total = 10  # максимум 5 секунд на весь ответ

            while time.time() - start < timeout_total:

                line = ser.readline().decode()

                if not line:
                    continue

                if "psi" in line:
                    pressure_raw, *_ = line.strip().split()

                    try:
                        return  float(pressure_raw)
                    except:
                        raise ValueError(f"Cannot parse pressure: {line}")

            # если за 5 секунд не получили ответ
            raise TimeoutError("HRC110 no valid response")
        #return pressure
