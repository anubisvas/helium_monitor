from pymodbus.client import ModbusTcpClient


class CompressorMonitor:

    def __init__(self, ip, port, unit):
        self.ip = ip
        self.port = port
        self.unit = unit

        self.client = ModbusTcpClient(
            ip,
            port=port,
            timeout=5
        )

        self.client.connect()

    def _read_registers(self, address, count):

        # Проверяем соединение и при необходимости подключаемся заново.
        if not self.client.is_socket_open():

            if not self.client.connect():
                raise ConnectionError(
                    f"Cannot connect to compressor "
                    f"{self.ip}:{self.port}"
                )

        try:
            result = self.client.read_input_registers(
                address,
                count,
                slave=self.unit
            )

            # Проверяем Modbus-ответ.
            if result.isError():
                raise IOError(
                    f"Modbus error at address {address}: {result}"
                )

            if not hasattr(result, "registers"):
                raise IOError(
                    f"Invalid Modbus response at address {address}"
                )

            if len(result.registers) < count:
                raise IOError(
                    f"Not enough registers received: "
                    f"expected {count}, got {len(result.registers)}"
                )

            return result.registers

        except Exception:
            # Закрываем соединение, чтобы следующий цикл
            # попытался установить его заново.
            self.client.close()
            raise

    def read_all(self):

        # 30040 -> адрес 36
        r = self._read_registers(36, 15)

        return {
            "inverter_frequency": r[0] / 10,
            "coolant_in": r[4] / 10,
            "coolant_out": r[5] / 10,
            "oil_temp": r[6] / 10,
            "helium_temp": r[7] / 10,
            "low_pressure": r[8] / 10,
            "low_pressure_avg": r[9] / 10,
            "high_pressure": r[10] / 10,
            "high_pressure_avg": r[11] / 10,
            "delta_pressure": r[12] / 10,
            "motor_current": r[13] / 10,
        }

    def read_warnings_errors(self):

        # 30052 -> адрес 52
        rr = self._read_registers(52, 4)

        warnings = rr[0] | rr[1]
        errors = rr[2] | rr[3]

        return warnings, errors

    def read_status(self):

        # 30001 и 30002
        r = self._read_registers(1, 2)

        return {
            "operating_state": r[0],
            "running": r[1]
        }

    def close(self):
        self.client.close()