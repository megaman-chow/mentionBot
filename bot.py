import logging
import os
import asyncio
from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.helpers import escape_markdown
from telegram.error import BadRequest

# Load environment variables
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

async def all_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles the /all command to mention all group members"""
    chat = update.effective_chat
    user = update.effective_user
    
    # Check if in group chat
    if chat.type not in ["group", "supergroup"]:
        await update.message.reply_text("❌ This command only works in groups!")
        return

    # Check if bot is admin
    bot_member = await chat.get_member(context.bot.id)
    if bot_member.status not in ["administrator", "creator"]:
        await update.message.reply_text("⚠️ I need admin permissions to mention everyone!")
        return

    # Acknowledge command
    processing_msg = await update.message.reply_text("⏳ Gathering members...")

    # Get total member count
    try:
        member_count = await context.bot.get_chat_member_count(chat.id)
    except BadRequest as e:
        logger.error(f"Error getting member count: {e}")
        await processing_msg.edit_text("❌ Failed to get member information")
        return

    # Collect members in batches :cite[2]:cite[3]
    all_members = []
    limit = 200  # Process in batches
    for offset in range(0, member_count, limit):
        try:
            # Get current batch of members
            members = await context.bot.get_chat_members(
                chat.id,
                offset=offset,
                limit=limit
            )
            all_members.extend(members)
            await asyncio.sleep(0.5)  # Rate limiting
        except BadRequest as e:
            logger.warning(f"Partial member retrieval failed: {e}")
            continue

    # Filter out bots and create mentions :cite[6]
    mentions = []
    for member in all_members:
        user_obj = member.user
        if user_obj.is_bot:
            continue
        try:
            if user_obj.username:
                mentions.append(f"@{user_obj.username}")
            else:
                safe_name = escape_markdown(user_obj.full_name, version=1)
                mentions.append(f"[{safe_name}](tg://user?id={user_obj.id})")
        except Exception as e:
            logger.warning(f"Skipping member {user_obj.id}: {e}")

    # Delete processing message
    await processing_msg.delete()

    if not mentions:
        await update.message.reply_text("❌ No members found to mention!")
        return

    # Split mentions into chunks :cite[2]
    MAX_MESSAGE_LENGTH = 4000
    messages = []
    current_chunk = ""
    
    for mention in mentions:
        new_text = f"{mention} "
        if len(current_chunk) + len(new_text) > MAX_MESSAGE_LENGTH:
            messages.append(current_chunk.strip())
            current_chunk = new_text
        else:
            current_chunk += new_text
    
    if current_chunk:
        messages.append(current_chunk.strip())

    # Send mentions with rate limiting
    header = f"👋 All members mentioned by @{user.username}:\n\n" if user.username else "👋 All members mentioned:\n\n"
    first_message = True

    for message_chunk in messages:
        try:
            if first_message:
                text = header + message_chunk
                first_message = False
            else:
                text = message_chunk
                
            await context.bot.send_message(
                chat_id=chat.id,
                text=text,
                parse_mode=ParseMode.MARKDOWN,
                disable_web_page_preview=True
            )
            await asyncio.sleep(1.5)  # Avoid flooding :cite[2]
        except Exception as e:
            logger.error(f"Error sending message: {e}")

def main() -> None:
    """Start the bot."""
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable not set!")
    
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("all", all_command))
    application.run_polling()

if __name__ == "__main__":
    main()