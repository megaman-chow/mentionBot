require('dotenv').config();
const TelegramBot = require('node-telegram-bot-api');
const { escape } = require('html-escaper');

// Load bot token
const token = process.env.BOT_TOKEN;
if (!token) {
    console.error('BOT_TOKEN not set!');
    process.exit(1);
}

const bot = new TelegramBot(token, { polling: true });
const cooldowns = new Map();
const COOLDOWN_TIME = 30000; // 30 seconds

// Get bot ID at startup
let BOT_ID;
bot.getMe().then(me => {
    BOT_ID = me.id;
    console.log(`Bot started. ID: ${BOT_ID}`);
});

// Handle /all command
bot.onText(/\/all/, async (msg) => {
    const chatId = msg.chat.id;
    const user = msg.from;
    
    // Only work in groups
    if (msg.chat.type !== 'group' && msg.chat.type !== 'supergroup') {
        bot.sendMessage(chatId, '❌ This command only works in groups!');
        return;
    }

    // Check cooldown
    const now = Date.now();
    if (cooldowns.has(chatId) && now - cooldowns.get(chatId) < COOLDOWN_TIME) {
        const remaining = Math.ceil((COOLDOWN_TIME - (now - cooldowns.get(chatId))) / 1000);
        bot.sendMessage(chatId, `⏳ Please wait ${remaining} seconds before using again.`);
        return;
    }
    cooldowns.set(chatId, now);

    try {
        // Check if bot is admin
        const botMember = await bot.getChatMember(chatId, BOT_ID);
        if (botMember.status !== 'administrator' && botMember.status !== 'creator') {
            bot.sendMessage(chatId, '⚠️ I need admin permissions!');
            return;
        }

        // Send processing message
        const processingMsg = await bot.sendMessage(chatId, '⏳ Gathering admins...');
        
        // Get all administrators (only reliable available method)
        const admins = await bot.getChatAdministrators(chatId);
        
        // Create mentions
        const mentions = [];
        for (const admin of admins) {
            const user = admin.user;
            if (user.is_bot) continue; // Skip bots
            
            if (user.username) {
                mentions.push(`@${user.username}`);
            } else {
                const name = escape(`${user.first_name}${user.last_name ? ` ${user.last_name}` : ''}`);
                mentions.push(`<a href="tg://user?id=${user.id}">${name}</a>`);
            }
        }

        // Delete processing message
        await bot.deleteMessage(chatId, processingMsg.message_id);

        if (mentions.length === 0) {
            bot.sendMessage(chatId, '❌ No admins found!');
            return;
        }

        // Create message
        const username = user.username ? `@${user.username}` : 'a user';
        const header = `👋 Admins mentioned by ${username}:\n\n`;
        const message = header + mentions.join(' ');

        // Send mentions
        await bot.sendMessage(chatId, message, {
            parse_mode: 'HTML',
            disable_web_page_preview: true
        });

    } catch (error) {
        console.error('Error:', error);
        bot.sendMessage(chatId, '❌ Failed to process command');
    }
});

// Handle errors
bot.on('polling_error', (error) => {
    console.error('Polling error:', error);
});