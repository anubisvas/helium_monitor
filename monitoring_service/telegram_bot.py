from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from dotenv import load_dotenv

import config
import platform
import datetime
import json
import os

TG_PROXY = config.TG_PROXY

class TelegramService:

    def __init__(self, token, admin_id, state):
        self.app = ApplicationBuilder().token(token).proxy(TG_PROXY).get_updates_proxy(TG_PROXY).build()
        self.admin_id = admin_id
        self.state = state
        self.subscribers = self.load_subscribers()
        self.start_time = datetime.datetime.now()
        print("your TG proxy is", TG_PROXY, flush=True)
        self.app.add_handler(CommandHandler("help", self.help))
        self.app.add_handler(CommandHandler("about", self.about))
        self.app.add_handler(CommandHandler("status", self.status))
        self.app.add_handler(CommandHandler("announce", self.announce))
        self.app.add_handler(CommandHandler("testalert", self.testalert))
        self.app.add_handler(CommandHandler("subscribe", self.subscribe))
        self.app.add_handler(CommandHandler("unsubscribe", self.unsubscribe))
        self.app.add_handler(CommandHandler("subscribers", self.subscribers_list))
        self.app.add_handler(CommandHandler("myid", self.myid))

    async def help(self, update, context):
        msg = (
            "Helium Recondenser Monitor\n\n"
            "/status - current state\n"
            "/about - program version and information\n"
            "/announce - message to subscribers (only for admin)\n"
            "/testalert - test message\n"
            "/subscribe(/unsubscribe) - (un)subscribe to alerts and warnings\n"
            "/subscribers - print out the number of subs\n"
            "/myid - let you know your chat_id"
            )
        await update.message.reply_text(msg)

    async def about(self, update, context):

        msg = (
            f"Helium Recondensation Monitor\n\n"
            f"Version: {config.VERSION}\n\n"
            f"Build: {config.BUILD}\n\n"
            f"{self.uptime()}\n\n"
            f"Python: {platform.python_version()}\n\n"
            f"Devices:\n"
            f"🟢 Compressor\n"
            f"🟢 HRC-110\n"
            f"🟢 SCM-10\n"
            f"🟢 UPS Ippon Innova RT33\n\n"
            f"Web Dashboard: https://helium-monitor.tail0827cc.ts.net/\n"
            f"Subscribers: {len(self.subscribers)}\n\n"
            f"Polling interval: {config.POLL_INTERVAL} s"                        
            )
        await update.message.reply_text(msg)

    async def myid(self, update:Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            f"Your user ID: {update.effective_user.id}\n"
            f"Chat ID:{update.effective_chat.id}"
            )
        
    def uptime(self):
        delta = datetime.datetime.now() - self.start_time
        days = delta.days
        hours, rem = divmod(delta.seconds, 3600)
        minutes, seconds = divmod(rem, 60)

        msg = (
            "⏱ Uptime\n"
            f"{days} d {hours} h {minutes} min"
            )
        return msg
    
    def is_admin(self, update):
        print(f"Your user ID: {update.effective_user.id}", flush=True)
        print(f"Chat ID:{update.effective_chat.id}", flush=True)
        print(f"Admin_ID: {self.admin_id}", flush=True)
        return update.effective_user.id == self.admin_id

    def load_subscribers(self):
        if not os.path.exists("subscribers.json"):
            return []
        with open("subscribers.json", "r", encoding="utf-8") as f:
            return json.load(f)
        
    def save_subscribers(self):
        with open("subscribers.json", "w", encoding="utf-8") as f:
            json.dump(self.subscribers, f, indent=4)

    async def subscribe(self, update: Update, context):
        chat_id = update.effective_chat.id
        if chat_id not in self.subscribers:
            self.subscribers.append(chat_id)
            self.save_subscribers()
        await update.message.reply_text("✅ You are subscribed for monitoring alerts.")

    async def unsubscribe(self, update: Update, context):
        chat_id = update.effective_chat.id
        if chat_id in self.subscribers:
            self.subscribers.remove(chat_id)
            self.save_subscribers()
        await update.message.reply_text("❌ Subscription deactived")

    async def subscribers_list(self, update: Update, context):
        print(self.is_admin(update), flush=True)
        if not self.is_admin(update):
            await update.message.reply_text("This command is only for admin")
            return
        if not self.subscribers:
            await update.message.reply_text("Subscribers is absent")
        text = "📫 Subscribers: \n\n"
        for chat in self.subscribers:
            text +=f"{chat}\n"
        await update.message.reply_text(text)
            
    async def announce(self, update: Update, context:ContextTypes.DEFAULT_TYPE):
        if not self.is_admin(update):
            await update.message.reply_text("This command is only for admin")
            return
        if not context.args:
            msg = (
                "🟢 Monitoring of the helium reliquifier is started.\n\n"
                f"Time started:\n"
                f"{datetime.datetime.now():%d.%m:%Y %H:%M:%S}\n\n"
                "Alerts are activated."
                )
        else:
            text = " ".join(context.args)

            msg = (
                "📢 Announcement\n\n"
                f"{text}"
            )
        
        print("announce sending", flush=True)
        
        await self.send(msg)

        await update.message.reply_text("Announcement sent.")

    async def testalert(self, update: Update, context):
        #if not self.is_admin(update):
            #await update.message.reply_text("This command is only for admin.")
            #return
        msg = (
            "Test alert\n\n"
            "If you received that message,"
            "that means Telegram-alerts are working properly.\n\n"
            )
        await self.send(msg)

        await update.message.reply_text("Test alert sent.")
        
    async def status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self.state:
            await update.message.reply_text("No data yet...")
            return
        
        msg = (
            f"HRC Pressure: {self.state.get('hrc_pressure')} psi\n"
            f"SCM Temp: {self.state.get('scm_temp')} K\n"
            f"Compressor HP: {self.state.get('compressor_hp')} psi\n"
            f"Delta Pressure: {self.state.get('delta_pressure')} psi\n"
            f"Helium Temp: {self.state.get('helium_temp')} C\n"
            f"UPS Load: {self.state.get('ups_load')} %\n"

        )
        await update.message.reply_text(msg)

    async def send(self, text):
        for chat_id in self.subscribers:
            print(f"going to send some data to {chat_id}.", flush=True)
            try:
                if chat_id > 0:
                    await self.app.bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    connect_timeout=10,
                    read_timeout=20,
                    write_timeout=10,
                    pool_timeout=10
                )
                else:
                    await self.app.bot.send_message(
                    chat_id=chat_id,
                    message_thread_id=config.THREAD_ID,
                    text=text,
                    connect_timeout=10,
                    read_timeout=20,
                    write_timeout=10,
                    pool_timeout=10
                )
            except Exception as e:
                print(f"Cannot send to {chat_id}: {e}.", flush=True)
                # Ошибка доставки не должна останавливать
            # отправку остальным подписчикам.
                if chat_id != self.admin_id:
                    try:
                        await self.app.bot.send_message(
                            chat_id=self.admin_id,
                            text=f"Cannot send to {chat_id}: {e}",
                            connect_timeout=10,
                            read_timeout=20,
                            write_timeout=10,
                            pool_timeout=10
                        )
                    except Exception as admin_error:
                        print(
                            f"Cannot notify admin: {admin_error}",
                            flush=True
                        )

   
