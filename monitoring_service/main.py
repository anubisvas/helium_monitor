import asyncio
import config
import signal
import datetime
import logging

from monitors.compressor import CompressorMonitor
from monitors.ups import UPSMonitor
from monitors.hrc110 import HRC110Monitor
from monitors.scm10 import SCM10Monitor

from logger import DataLogger
from influx_logger import InfluxLogger
from alert_engine import AlertEngine
from telegram_bot import TelegramService

logging.basicConfig(
    level=logging.INFO, 
    format="%(asctime)s %(levelname)s %(message)s",
    )
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
docklogger = logging.getLogger(__name__)
docklogger.info("=" * 60)
docklogger.info("Monitoring service started")
docklogger.info("=" * 60)
shutdown_event = asyncio.Event()

compressor = CompressorMonitor(
    config.COMPRESSOR_IP,
    config.MODBUS_PORT,
    config.UNIT_ID
)

ups = UPSMonitor(config.UPS_IP, config.SNMP_COMMUNITY)

hrc = HRC110Monitor(
    config.HRC_COM_PORT,
    config.HRC_BAUDRATE
)

scm = SCM10Monitor(config.SCM_IP)

logger = DataLogger()
influx_logger = InfluxLogger(
    config.INFLUX_URL,
    config.INFLUX_TOKEN,
    config.INFLUX_ORG,
    config.INFLUX_BUCKET
    )

def get_full_status():

    comp = compressor.read_all()
    comp_status = compressor.read_status()
    comp_warnings_errors = compressor.read_warnings_errors()
    ups_data = ups.read()
    hrc_pressure = hrc.read_pressure()
    scm_temp = scm.read_temperature()
    return {
        "hrc_pressure": hrc_pressure,
        "scm_temp": scm_temp,
        "compressor_hp": comp["high_pressure"],
        "compressor_lp": comp["low_pressure"],
        "delta_pressure": comp["delta_pressure"],
        "coolant_in": comp["coolant_in"],
        "coolant_out": comp["coolant_out"],
        "oil_temp": comp["oil_temp"],
        "helium_temp": comp["helium_temp"],
        "motor_current": comp["motor_current"],
        "ups_load": ups_data["load"],
        "comp_status": comp_status["operating_state"],
        "comp_running": comp_status["running"],
        "warnings":  comp_warnings_errors[0],
        "errors": comp_warnings_errors[1],
        "inverter_frequency": comp["inverter_frequency"]
    }

CURRENT_STATE = {}

bot = TelegramService(
    config.TELEGRAM_TOKEN,
    config.ADMIN_ID,
    CURRENT_STATE
)

alerts = AlertEngine(bot,config)



async def monitoring_loop():
    global CURRENT_STATE
    
    while not shutdown_event.is_set():
        try:
            print ("loop start", datetime.datetime.now(), flush=True)
            data = await asyncio.wait_for(asyncio.to_thread(get_full_status),
                                          timeout = 20
                                          )
            docklogger.info (data)
            print("loop_end", datetime.datetime.now(), flush=True)

            CURRENT_STATE.clear()
            CURRENT_STATE.update(data)
        
            logger.log(data)
            try:
                docklogger.info(
                "Writing pressure=%s temperature=%s",
                data["hrc_pressure"],
                data["scm_temp"],
                )
                influx_logger.log(data)
                docklogger.info("Influx write successful")
                
            except Exception:
                docklogger.exception("Influx write failed")

            await alerts.check_hrc_pressure(
                data["hrc_pressure"]
            )
            # ----check compressor helium temperature------
            #await alerts.check_he_temp(
             #   data["helium_temp"]
            #)
            # --- Читаем warnings/errors Cryomech ---
            warnings, errors = await asyncio.wait_for(
                asyncio.to_thread(compressor.read_warnings_errors),
                timeout = 10
                )
            #print('RAW WARNINGS:', warnings, 'RAW ERRORS:',errors)
            # --- Алерты Cryomech ---
            await alerts.check_compressor(
                warnings,
                errors
            )
            await alerts.check_daily_report(data)
        except Exception as e:
            print("🔥 Error:", e)
        await asyncio.sleep(config.POLL_INTERVAL)
    print("Monitoring loop stopped")
async def main():

    # запускаем monitoring_loop параллельно
    task = asyncio.create_task(monitoring_loop())
    telegram_enabled = False
    # запускаем telegram
    try:
        await bot.app.initialize()
        await bot.app.start()
        await bot.app.updater.start_polling()
        telegram_enabled = True
        print ('Telegram initialized')
    except Exception as e:
        print(f"Telegram disabled: {e}")

    try:
        await shutdown_event.wait() # ждем сигнал остановки
    finally:
        print("Shutting down...")

        shutdown_event.set()
        task.cancel()

        await bot.app.updater.stop()
        await bot.app.stop()
        await bot.app.shutdown()
        docklogger.info("Monitoring service stopped")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Keyboard interrupt received")
