from pymodbus.client import ModbusTcpClient

class CompressorMonitor:

    def __init__(self, ip, port, unit):
        self.client = ModbusTcpClient(ip, port=port, timeout=5)
        self.unit = unit
        self.client.connect()

    def read_all(self):
        # 30040 → адрес 40
        result = self.client.read_input_registers(36, 15, slave=self.unit)
        r = result.registers
        #print(r, flush=True)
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
        # 30052 -> адрес 52 (если offset = 0)
        rr = self.client.read_input_registers(52, 4, slave=self.unit)
    

        if rr.isError():
            return None, None
        print(rr.registers)
        warnings = rr.registers[0] | rr.registers[1]
        errors = rr.registers[2] | rr.registers[3]
        return warnings, errors

    def read_status(self):
        result = self.client.read_input_registers(1, 2, slave=self.unit)
        return {
            "operating_state": result.registers[0],
            "running": result.registers[1]
        }
