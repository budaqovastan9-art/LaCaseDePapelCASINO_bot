import telebot
import sqlite3
import time
from telebot import types

# ----------------- AYARLAR -----------------
BOT_TOKEN = '8943779995:AAGwdSju7TWbmm0PpHxRv46EqVYjHwDFLiQ'
bot = telebot.TeleBot(BOT_TOKEN)

masa_dolu = False
SECILI_OYUN = "🎰"
# --------------------------------------------

def init_db():
    conn = sqlite3.connect('casino.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            balance INTEGER DEFAULT 500
        )
    ''')
    conn.commit()
    conn.close()

def get_or_create_user(user_id, username, first_name):
    conn = sqlite3.connect('casino.db')
    cursor = conn.cursor()
    cursor.execute('SELECT balance FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()
    
    uname = f"@{username}" if username else first_name
    
    if user is None:
        cursor.execute('INSERT INTO users (user_id, username, first_name, balance) VALUES (?, ?, ?, ?)', (user_id, uname, first_name, 500))
        conn.commit()
        balance = 500
    else:
        balance = user[0]
        cursor.execute('UPDATE users SET username = ?, first_name = ? WHERE user_id = ?', (uname, first_name, user_id))
        conn.commit()
    conn.close()
    return balance

def update_balance(user_id, amount):
    conn = sqlite3.connect('casino.db')
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (amount, user_id))
    conn.commit()
    cursor.execute('SELECT balance FROM users WHERE user_id = ?', (user_id,))
    new_balance = cursor.fetchone()[0]
    conn.close()
    return new_balance

def get_user_by_username(username):
    conn = sqlite3.connect('casino.db')
    cursor = conn.cursor()
    uname = username if username.startswith('@') else f"@{username}"
    cursor.execute('SELECT user_id, first_name FROM users WHERE username = ?', (uname,))
    res = cursor.fetchone()
    conn.close()
    return res

def parse_amount(text):
    text = text.lower().strip()
    text = text.replace('t', '')
    if 'k' in text:
        text = text.replace('k', '')
        try:
            return int(float(text) * 1000)
        except ValueError:
            return None
    try:
        return int(text)
    except ValueError:
        return None

def format_amount(amount):
    if amount >= 1000:
        val = amount / 1000
        if val == int(val):
            return f"{int(val)}kt"
        return f"{val}kt"
    return f"{amount}t"

def main_menu():
    markup = types.InlineKeyboardMarkup(row_width=1)
    btn_slot = types.InlineKeyboardButton("🎰 Slot Makinesi (7 Katı)", callback_data="setgame_🎰")
    btn_dice = types.InlineKeyboardButton("🎲 Zar Oyunu (5 Katı - 6-6)", callback_data="setgame_🎲")
    btn_bowling = types.InlineKeyboardButton("🎳 Bowling (5 Katı - Strike)", callback_data="setgame_🎳")
    markup.add(btn_slot, btn_dice, btn_bowling)
    return markup

# ----------------- KOMUTLAR -----------------

@bot.message_handler(commands=['start'])
def cmd_start(message):
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    
    balance = get_or_create_user(user_id, username, first_name)
    
    text = (
        f"👋 *Merhaba {first_name}!* La Casa De Papel Casino Dünyasına Hoş Geldin!\n\n"
        f"💰 *Güncel Bakiyeniz:* {format_amount(balance)}\n\n"
        f"🎰 Aşağıdaki menüden oynamak istediğiniz oyunu seçin. Seçim yaptıktan sonra bahis miktarınızla birlikte `/play` yazın.\n"
        f"💡 *Örnek kullanım:* `/play 100t` veya `/play 1.5k`"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=main_menu())

@bot.message_handler(commands=['yardım', 'yardim'])
def cmd_help(message):
    help_text = (
        "ℹ️ *LA CASA DE PAPEL CASINO - YARDIM MENÜSÜ*\n\n"
        "👤 *Oyuncu Komutları:*\n"
        "👉 `/start` - Hesabınızı açar, bakiyenizi gösterir.\n"
        "👉 `/play [miktar]` - Seçtiğiniz oyunu başlatır. (Örn: `/play 500t`)\n"
        "👉 `/yardım` - Yardım menüsünü açar.\n\n"
        "📈 *Oyun Kuralları & Kazançlar:*\n"
        "🎰 *Slot:* Yalnızca **777** geldiğinde 7 katını verir.\n"
        "🎲 *Zar:* İki zar üst üste atılır. **6-6** gelirse 5 katını verir.\n"
        "🎳 *Bowling:* Tam isabet (**Strike**) olursa 5 katını verir.\n"
        "⚠️ *Not:* Kazançlardan *%10 Eyalet Bedeli* kesilir.\n\n"
        "👮 *Yönetici Komutları:*\n"
        "👉 `/bakiyeyükle @kullanıcı 500t` - Bakiye ekler."
    )
    bot.send_message(message.chat.id, help_text, parse_mode="Markdown")

@bot.message_handler(commands=['bakiyeyükle', 'bakiyeyukle'])
def cmd_add_balance(message):
    try:
        chat_member = bot.get_chat_member(message.chat.id, message.from_user.id)
        if chat_member.status not in ['administrator', 'creator'] and message.chat.type != 'private':
            return
        
        args = message.text.split()
        if len(args) < 3:
            bot.reply_to(message, "⚠️ *Hatalı Kullanım!* Doğru format: `/bakiyeyükle @kullanıcı 1k`", parse_mode="Markdown")
            return
        
        target_username = args[1]
        amount_str = args[2]
        
        amount = parse_amount(amount_str)
        if amount is None or amount <= 0:
            bot.reply_to(message, "❌ *Geçersiz miktar!*")
            return
            
        user_data = get_user_by_username(target_username)
        if not user_data:
            bot.reply_to(message, f"❌ *Hata:* {target_username} sistemde bulunamadı!")
            return
            
        target_id, target_name = user_data
        new_balance = update_balance(target_id, amount)
        
        bot.send_message(
            message.chat.id, 
            f"✅ *Kasa İşlemi Başarılı!*\n👮 Yönetici tarafından {target_username} hesabına *+{format_amount(amount)}* eklendi.\n💰 *Yeni Bakiye:* {format_amount(new_balance)}",
            parse_mode="Markdown"
        )
    except Exception as e:
        print(f"Bakiye yükleme hatası: {e}")

@bot.callback_query_handler(func=lambda call: call.data.startswith("setgame_"))
def callback_set_game(call):
    global SECILI_OYUN
    game_icon = call.data.split("_")[1]
    game_names = {"🎰": "Slot Makinesi", "🎲": "Zar Oyunu", "🎳": "Bowling"}
    
    # Telegramın klik sorğusunu saniyəsində cavabla
    try:
        bot.answer_callback_query(call.id)
    except Exception:
        pass 
        
    try:
        bot.send_message(
            call.message.chat.id, 
            f"🎯 {call.from_user.first_name}, *{game_names[game_icon]} {game_icon}* oyununu seçti!\n"
            f"👉 Bahis girmek için yazın: `/play 100t`",
            parse_mode="Markdown"
        )
        SECILI_OYUN = game_icon
    except Exception as e:
        print(f"Mesaj gönderme hatası: {e}")

@bot.message_handler(commands=['play'])
def cmd_play(message):
    global masa_dolu, SECILI_OYUN
    
    if masa_dolu:
        bot.reply_to(message, "⚠️ *Masada şu an aktif bir oyun var! Lütfen bitmesini bekleyin.*", parse_mode="Markdown")
        return
        
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    balance = get_or_create_user(user_id, username, first_name)
    
    args = message.text.split()
    if len(args) < 2:
        bot.reply_to(message, "⚠️ *Bahis miktarını yazmadınız!* Örnek: `/play 500t`", parse_mode="Markdown")
        return
        
    bet = parse_amount(args[1])
    if bet is None or bet <= 0:
        bot.reply_to(message, "❌ *Geçersiz bahis miktarı!*")
        return
        
    if bet > balance:
        bot.reply_to(message, f"❌ *Yetersiz Bakiye!*\n💰 Mevcut Bakiyeniz: {format_amount(balance)}", parse_mode="Markdown")
        return
        
    masa_dolu = True
    current_game = SECILI_OYUN
    
    bot.send_message(message.chat.id, f"🎲 *{first_name}* masaya *{format_amount(bet)}* koydu! Çark dönüyor...", parse_mode="Markdown")
    
    is_winner = False
    multiplier = 5
    if current_game == "🎰":
        multiplier = 7
        
    try:
        if current_game == "🎰":
            msg = bot.send_dice(message.chat.id, emoji="🎰")
            time.sleep(4)
            if msg.dice.value == 64:
                is_winner = True
                
        elif current_game == "🎳":
            msg = bot.send_dice(message.chat.id, emoji="🎳")
            time.sleep(4)
            if msg.dice.value == 6:
                is_winner = True
                
        elif current_game == "🎲":
            bot.send_message(message.chat.id, "🎲 İlk zar atılıyor...")
            msg1 = bot.send_dice(message.chat.id, emoji="🎲")
            time.sleep(3)
            
            if msg1.dice.value == 6:
                bot.send_message(message.chat.id, "🔥 *İLK ZAR 6!* İkinci zar atılıyor...", parse_mode="Markdown")
                msg2 = bot.send_dice(message.chat.id, emoji="🎲")
                time.sleep(3)
                if msg2.dice.value == 6:
                    is_winner = True
            else:
                bot.send_message(message.chat.id, f"🎲 İlk zar {msg1.dice.value} geldi, 6-6 kombinasyonu başarısız.")
                time.sleep(1)

        if is_winner:
            raw_win = bet * multiplier
            tax = int(raw_win * 0.10)
            net_win = raw_win - tax
            
            new_balance = update_balance(user_id, net_win - bet)
            
            win_text = (
                f"🎉 *TEBRİKLER {first_name}!* 🎉\n"
                f"💥 Büyük Kombinasyonu Yakaladın!\n\n"
                f"💰 *Brüt Kazanç:* {format_amount(raw_win)}\n"
                f"🏛️ *Eyalet Bedeli (%10):* -{format_amount(tax)}\n"
                f"💵 *Net Kazanç:* +{format_amount(net_win)}\n"
                f"📈 *Güncel Bakiyeniz:* {format_amount(new_balance)}"
            )
            bot.send_message(message.chat.id, win_text, parse_mode="Markdown")
            
        else:
            new_balance = update_balance(user_id, -bet)
            lose_text = (
                f"💸 *Maalesef kaybettiniz {first_name}...*\n"
                f"📉 *Kaybedilen Tutar:* -{format_amount(bet)}\n"
                f"💰 *Kalan Bakiyeniz:* {format_amount(new_balance)}"
            )
            bot.send_message(message.chat.id, lose_text, parse_mode="Markdown")
    except Exception as e:
        print(f"Oyun esnasında hata: {e}")

    masa_dolu = False

# Qətiyyən donmayan və ləngimələri dərhal aşan xüsusi başladıcı dövr
if __name__ == '__main__':
    init_db()
    print("La Casa De Papel Casino Botu Aktif...")
    
    while True:
        try:
            # Gözləmə müddətlərini sıfırlayırıq, hər hansı gecikmədə proqram ilişmir
            bot.polling(none_stop=True, interval=0, timeout=60)
        except Exception as e:
            # Telegram tərəfindən gecikmə gələn kimi gözləmədən avtomatik 1 saniyə sonra sistemi təzələyir
            print(f"Sistem yenilendi...")
            time.sleep(1)
