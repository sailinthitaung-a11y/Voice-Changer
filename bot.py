import os
import subprocess
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
WORK_DIR = "bot/data_files"

if not os.path.exists(WORK_DIR):
    os.makedirs(WORK_DIR)

EFFECTS = {
    "girl":  "asetrate=44100*1.3,atempo=1/1.3,aresample=44100",
    "small": "asetrate=44100*1.5,atempo=1/1.5,aresample=44100",
    "big":   "asetrate=44100*0.7,atempo=1/0.7,aresample=44100",
    "robot": "aecho=0.8:0.88:6:0.4,vibrato=f=10:d=0.5",
    "echo":  "aecho=0.8:0.9:1000:0.3",
}

# Custom emoji IDs
CE = {
    "girl":  "5386756881815454571",
    "small": "5233608776220681373",
    "big":   "5372951839018850336",
    "robot": "5931415565955503486",
    "echo":  "5771695636411847302",
    "mic":   "5897554554894946515",
    "down":  "5470177992950946662",
    "wait":  "5451732530048802485",
}

def tg_emoji(emoji_id: str, fallback: str) -> str:
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'

BUTTONS = [
    {"label": "မိန်းကလေးသံ", "data": "girl",  "style": "primary", "emoji_id": CE["girl"]},
    {"label": "အသံသေး",       "data": "small", "style": "success", "emoji_id": CE["small"]},
    {"label": "အသံကြီး",       "data": "big",   "style": "danger",  "emoji_id": CE["big"]},
    {"label": "စက်ရုပ်သံ",     "data": "robot", "style": "primary", "emoji_id": CE["robot"]},
    {"label": "ပဲ့တင်သံ",       "data": "echo",  "style": "success", "emoji_id": CE["echo"]},
]

EFFECT_LABELS = {b["data"]: b["label"] for b in BUTTONS}


def make_button(cfg: dict) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=cfg["label"],
        callback_data=cfg["data"],
        style=cfg["style"],
        icon_custom_emoji_id=cfg["emoji_id"],
    )


def build_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [make_button(BUTTONS[0])],
        [make_button(BUTTONS[1]), make_button(BUTTONS[2])],
        [make_button(BUTTONS[3]), make_button(BUTTONS[4])],
    ])


def run_ffmpeg(input_file: str, output_file: str, effect: str) -> bool:
    af = EFFECTS.get(effect, "atempo=1.0")
    cmd = [
        "ffmpeg", "-y", "-i", input_file,
        "-af", af,
        output_file,
    ]
    result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if result.returncode != 0:
        print(f"[ffmpeg error] effect={effect}\n{result.stderr.decode()}")
    return result.returncode == 0


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    mic = tg_emoji(CE["mic"], "🎤")
    girl  = tg_emoji(CE["girl"],  "👩")
    small = tg_emoji(CE["small"], "🐿")
    big   = tg_emoji(CE["big"],   "👹")
    robot = tg_emoji(CE["robot"], "🤖")
    echo  = tg_emoji(CE["echo"],  "📢")

    await update.message.reply_text(
        f"မင်္ဂလာပါ! {mic}\n\n"
        "Voice Note (သို့မဟုတ်) Audio ဖိုင်တစ်ခုကို ပို့ပေးပါ။\n"
        "ပြီးရင် အသံ Effect ရွေးချယ်နိုင်ပါတယ်။\n\n"
        "Available effects:\n"
        f"{girl} မိန်းကလေးသံ  •  {small} အသံသေး  •  {big} အသံကြီး\n"
        f"{robot} စက်ရုပ်သံ  •  {echo} ပဲ့တင်သံ",
        parse_mode="HTML",
    )


async def on_audio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.message
    audio = msg.voice or msg.audio

    if not audio:
        return

    context.user_data["last_file_id"] = audio.file_id

    await msg.reply_text(
        f'အသံ Effect ရွေးချယ်ပါ {tg_emoji(CE["down"], "👇")}',
        reply_markup=build_keyboard(),
        parse_mode="HTML",
    )


async def on_click(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    mode = query.data
    await query.answer()

    fid = context.user_data.get("last_file_id")
    if not fid:
        await query.edit_message_text("Audio ဖိုင်မတွေ့ပါ။ ထပ်မံ ပို့ပေးပါ။")
        return

    label = EFFECT_LABELS.get(mode, mode)
    await query.edit_message_text(
        f'{label} အသံပြောင်းနေသည်... {tg_emoji(CE["wait"], "⏳")}',
        parse_mode="HTML",
    )

    src = os.path.join(WORK_DIR, f"raw_{fid}")
    out = os.path.join(WORK_DIR, f"mod_{fid}.mp3")

    try:
        f = await context.bot.get_file(fid)
        await f.download_to_drive(src)

        success = run_ffmpeg(src, out, mode)

        if success and os.path.exists(out):
            with open(out, "rb") as v:
                await context.bot.send_voice(
                    chat_id=query.message.chat_id,
                    voice=v,
                    caption=f"{label} effect ဖြင့် ပြောင်းလဲထားသည်။",
                    parse_mode="HTML",
                )
        else:
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text="အသံပြောင်းရာတွင် Error ဖြစ်သွားသည်။ ထပ်မံကြိုးစားပါ။",
            )
    except Exception as e:
        print(f"Error processing audio: {e}")
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text="Error ဖြစ်သွားသည်။ ထပ်မံကြိုးစားပါ။",
        )
    finally:
        if os.path.exists(src):
            os.remove(src)
        if os.path.exists(out):
            os.remove(out)


def main() -> None:
    print("Starting Voice Changer Bot...")
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, on_audio))
    app.add_handler(CallbackQueryHandler(on_click))

    print("Bot is online and polling...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
