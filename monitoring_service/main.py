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
        except asyncio.CancelledError:
            raise

        except Exception:
            docklogger.exception(
                "Monitoring loop error"
            )
        await asyncio.sleep(config.POLL_INTERVAL)
    print("Monitoring loop stopped")

def telegram_error_callback(error):
    docklogger.error(
        "Telegram polling error: %s",
        error,
        exc_info=True
    )

async def telegram_loop():
    """
    Независимый цикл Telegram.

    Если Telegram/API/прокси недоступен:
    - мониторинг продолжает работать;
    - Telegram пытается подключиться снова через 10 секунд.
    """

    initialized = False

    try:
        docklogger.info("Initializing Telegram application...")

        await bot.app.initialize()
        initialized = True

        await bot.app.start()

        docklogger.info("Telegram application started")

        while not shutdown_event.is_set():

            try:
                docklogger.info(
                    "Starting Telegram polling..."
                )

                await bot.app.updater.start_polling(
                    error_callback=telegram_error_callback
                )

                docklogger.info(
                    "Telegram polling started"
                )

                # Telegram работает.
                # Просто следим, что polling ещё запущен.
                while (
                    not shutdown_event.is_set()
                    and bot.app.updater.running
                ):
                    await asyncio.sleep(5)

                if not shutdown_event.is_set():
                    docklogger.warning(
                        "Telegram polling stopped unexpectedly"
                    )

            except asyncio.CancelledError:
                raise

            except Exception:
                docklogger.exception(
                    "Telegram polling crashed"
                )

            # Если shutdown не запрошен — пробуем снова.
            if not shutdown_event.is_set():

                docklogger.info(
                    "Telegram will restart in 10 seconds..."
                )

                await asyncio.sleep(10)

    except asyncio.CancelledError:
        docklogger.info(
            "Telegram loop cancelled"
        )
        raise

    except Exception:
        docklogger.exception(
            "Telegram initialization failed"
        )

    finally:

        docklogger.info(
            "Stopping Telegram..."
        )

        try:
            if bot.app.updater.running:
                await bot.app.updater.stop()

        except Exception:
            docklogger.exception(
                "Failed to stop Telegram updater"
            )

        try:
            if bot.app.running:
                await bot.app.stop()

        except Exception:
            docklogger.exception(
                "Failed to stop Telegram application"
            )

        try:
            if initialized:
                await bot.app.shutdown()

        except Exception:
            docklogger.exception(
                "Failed to shutdown Telegram application"
            )

        docklogger.info(
            "Telegram loop stopped"
        )


async def main():

    docklogger.info("=" * 60)
    docklogger.info("Monitoring service starting...")
    docklogger.info("=" * 60)

    # Мониторинг и Telegram работают независимо.
    monitoring_task = asyncio.create_task(
        monitoring_loop(),
        name="monitoring_loop"
    )

    telegram_task = asyncio.create_task(
        telegram_loop(),
        name="telegram_loop"
    )

    try:
        await shutdown_event.wait()

    except asyncio.CancelledError:
        docklogger.info(
            "Main task cancelled"
        )
        raise

    finally:

        docklogger.info(
            "Shutting down..."
        )

        shutdown_event.set()

        monitoring_task.cancel()
        telegram_task.cancel()

        await asyncio.gather(
            monitoring_task,
            telegram_task,
            return_exceptions=True
        )

        docklogger.info(
            "Monitoring service stopped"
        )


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        docklogger.info(
            "Keyboard interrupt received"
        )

    except Exception:
        docklogger.exception(
            "Fatal error in main"
        )
