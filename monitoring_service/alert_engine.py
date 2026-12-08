import datetime
WARNING_MAP = {
    1: "Coolant IN running High",
    2: "Coolant IN running Low",
    4: "Coolant OUT running High",
    8: "Coolant OUT running Low",
    16: "Oil running High",
    32: "Oil running Low",
    64: "Helium running High",
    128: "Helium running Low",
    256: "Low Pressure running High",
    512: "Low Pressure running Low",
    1024: "High Pressure running High",
    2048: "High Pressure running Low",
    4096: "Delta Pressure running High",
    8192: "Delta Pressure running Low",
    131072: "Static Pressure running High",
    262144: "Static Pressure running Low",
    524288: "Cold head motor Stall"
}

ERROR_MAP = {
    1: "Coolant IN High",
    2: "Coolant IN Low",
    4: "Coolant OUT High",
    8: "Coolant OUT Low",
    16: "Oil High",
    32: "Oil Low",
    64: "Helium High",
    128: "Helium Low",
    256: "Low Pressure High",
    512: "Low Pressure Low",
    1024: "High Pressure High",
    2048: "High Pressure Low",
    4096: "Delta Pressure High",
    8192: "Delta Pressure Low",
    16384: "Motor Current Low",
    32768: "Three Phase Error",
    65536: "Power Supply Error",
    131072: "Static Pressure High",
    262144: "Static Pressure Low"
}

def decode_bits(value, mapping):

    if value == 0:
        return []

    messages = []

    for bitmask, text in mapping.items():
        if value & bitmask:
            messages.append(text)

    return messages

class AlertEngine:

    def __init__(self, bot, config):
        self.bot = bot
        self.config = config
        self.last_daily_report = None
        self.last_pressure_state = None
        self.last_temp_state = None
        self.last_warnings = 0
        self.last_errors = 0
        self.last_comp_running = None
        
    async def check_hrc_pressure(self, pressure):
        if pressure is None:
            return
        state = "normal"

        if pressure >= 5:
            state = "critical"
        elif pressure >=3:
            state = "warning"
        # если состояние не менялось - ничего не делаем
        if state == self.last_pressure_state:
            return
        self.last_pressure_state = state
        
        if state == "critical":
            await self.bot.send(
                f"🔴 HRC CRITICAL pressure: {pressure} psi"
            )
        elif state == "warning":
            await self.bot.send(
                f"⚠ HRC high pressure: {pressure} psi"
            )

    async def check_he_temp(self, he_temp):
        if he_temp is None:
            return
        state = "normal"

        if he_temp >= 87:
            state = "critical"
        elif he_temp >=85:
            state = "warning"
        # если состояние не менялось - ничего не делаем
        if state == self.last_temp_state:
            return
        self.last_temp_state = state
        
        if state == "critical":
            await self.bot.send(
                f"🔴 He temp is CRITICAL (Compressor overheat): {he_temp} °C"
            )
        elif state == "warning":
            await self.bot.send(
                f"⚠ He temp is running HIGH: {he_temp} °C"
            )

    
    async def check_compressor(self, warnings, errors, he_temp=None):
        # нет данных от контроллера - пропускаем проверку.
        # Последнее известное состояние сохраняем.
        if warnings is None or errors is None:
            return
                
        temp_text = (
            f"\nHelium temperature: {he_temp:.1f} °C"
            if he_temp is not None else ""
        )
        if warnings != self.last_warnings:
            warn_list = decode_bits(warnings, WARNING_MAP)
            if warn_list:
                await self.bot.send("⚠ WARNINGS:\n" + "\n".join(warn_list) + "\n" + temp_text)

            self.last_warnings = warnings

        if errors != self.last_errors:
            err_list = decode_bits(errors, ERROR_MAP)

            if err_list:
                await self.bot.send("🔴 ERRORS:\n" + "\n".join(err_list) + "\n" + temp_text)

            self.last_errors = errors
    async def check_compressor_running(self, running):
        """
        Отслеживает переход компрессора из работающего состояния
        в остановленное.
        """

        # Если данные не получены, состояние не меняем
        if running is None:
            return

        # Первое полученное состояние просто запоминаем.
        # Не отправляем ложное сообщение при запуске сервиса.
        if self.last_comp_running is None:
            self.last_comp_running = running
            return

        # Состояние не изменилось
        if running == self.last_comp_running:
            return

        previous_state = self.last_comp_running
        self.last_comp_running = running

        # Компрессор остановился
        if previous_state == 1 and running == 0:
            await self.bot.send(
                "🔴 CRYOMECH COMPRESSOR STOPPED!\n\n"
                "The compressor has stopped operating.\n"
                "Running state: OFF"
            )

        # Компрессор снова запустился
        elif previous_state == 0 and running == 1:
            await self.bot.send(
                "🟢 CRYOMECH COMPRESSOR STARTED!\n\n"
                "The compressor has resumed operation.\n"
                "Running state: ON"
            )
            
    async def check_daily_report(self, data):
        now = datetime.datetime.now()
        
        if (
            now.hour in self.config.DAILY_REPORT_HOUR
            and now.minute == self.config.DAILY_REPORT_MINUTE
        ):
            report_id = (now.date(), now.hour)

            if self.last_daily_report == report_id:
                return
            msg = (
            "📊 DAILY STATUS REPORT\n\n"
            f"HRC Pressure: {data['hrc_pressure']} psi\n"
            f"SCM Temp: {data['scm_temp']} K\n"
            f"Compressor HP: {data['compressor_hp']} psi\n"
            f"Helium Temp: {data['helium_temp']} °C\n"
            f"UPS Load: {data['ups_load']} %"
        )
            await self.bot.send(msg)
            print("daily report sent", flush=True)
            self.last_daily_report = report_id
        
