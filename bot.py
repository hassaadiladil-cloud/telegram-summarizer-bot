import io, zipfile, re, requests, os
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from pypdf import PdfReader

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"

def extract_pdf(b):
    r = PdfReader(io.BytesIO(b))
    return "\n".join(p.extract_text() or "" for p in r.pages)

def extract_docx(b):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    return re.sub(r"<[^>]+>", "", xml)

def summarize(text):
    prompt = "Summarize the following text in Arabic in 3-7 short bullet points (core ideas only, no intro):\n\n" + text[:15000]
    r = requests.post(
        f"{GEMINI_URL}?key={GEMINI_API_KEY}",
        json={"contents": [{"parts": [{"text": prompt}]}]},
        timeout=60,
    )
    data = r.json()
    if "candidates" in data:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    return "Gemini error: " + str(data)

async def start(update, context):
    await update.message.reply_text("أرسل PDF أو DOCX أو TXT أو نص وسألخصه.")

async def on_doc(update, context):
    doc = update.message.document
    name = doc.file_name.lower()
    await update.message.reply_text("جاري التلخيص...")
    try:
        f = await doc.get_file()
        b = bytes(await f.download_as_bytearray())
        if name.endswith(".pdf"):
            t = extract_pdf(b)
        elif name.endswith(".docx"):
            t = extract_docx(b)
        elif name.endswith(".txt"):
            t = b.decode("utf-8", errors="ignore")
        else:
            await update.message.reply_text("صيغة غير مدعومة")
            return
        if not t.strip():
            await update.message.reply_text("لم أستخرج نصاً")
            return
        await update.message.reply_text("الملخص:\n\n" + summarize(t))
    except Exception as e:
        await update.message.reply_text("خطأ: " + str(e))

async def on_text(update, context):
    await update.message.reply_text("جاري التلخيص...")
    try:
        await update.message.reply_text("الملخص:\n\n" + summarize(update.message.text))
    except Exception as e:
        await update.message.reply_text("خطأ: " + str(e))

def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Document.ALL, on_doc))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    print("BOT RUNNING...")
    app.run_polling()

if __name__ == "__main__":
    main()
