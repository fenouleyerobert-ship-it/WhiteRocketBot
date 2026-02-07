import telebot
from telebot import types
import json
import os
import logging
from datetime import datetime

# ========== ЗАГРУЗКА ПЕРЕМЕННЫХ ==========
# Только из переменных окружения Render
TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID = os.getenv('ADMIN_ID', '1695027726')
ILIA_USERNAME = os.getenv('ILIA_USERNAME', '@ilia_raketa')

# ========== НАСТРОЙКА ЛОГИРОВАНИЯ ==========
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ========== ПРОВЕРКА ТОКЕНА ==========
print("=" * 50)
print("🤖 ЗАПУСК БОТА 'БЕЛАЯ РАКЕТА'")
print("=" * 50)

# Проверяем наличие токена
if not TOKEN:
    print("❌ ОШИБКА: BOT_TOKEN не установлен в переменных окружения!")
    print("\n📋 КАК ИСПРАВИТЬ НА RENDER:")
    print("1. Зайдите в панель Render Dashboard")
    print("2. Выберите свой проект 'WhiteRocketBot'")
    print("3. Нажмите на вкладку 'Environment'")
    print("4. Добавьте новую переменную:")
    print("   - Key: BOT_TOKEN")
    print("   - Value: ваш_токен_от_BotFather")
    print("5. Также добавьте переменные ADMIN_ID и ILIA_USERNAME при необходимости")
    print("6. Нажмите 'Save Changes' и перезапустите сервис")
    exit(1)

# Проверяем формат токена
if ':' not in TOKEN:
    print("❌ ОШИБКА: Неверный формат токена!")
    print("Токен должен быть в формате: 1234567890:ABCdefGHIjklMNOpqrsTUVwxyz")
    print("Получите новый токен у @BotFather в Telegram")
    exit(1)

print(f"✅ Токен загружен из переменных окружения")
print(f"✅ Админ ID: {ADMIN_ID}")
print(f"✅ Менеджер: {ILIA_USERNAME}")

try:
    bot = telebot.TeleBot(TOKEN)
    print("✅ Бот создан успешно")
except Exception as e:
    print(f"❌ Ошибка при создании бота: {e}")
    print("Проверьте правильность токена в настройках Render")
    exit(1)


# ========== БАЗА ДАННЫХ ==========
class UserDatabase:
    def __init__(self):
        self.file_path = 'users_data.json'
        self.data = self._load_data()

    def _load_data(self):
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _save_data(self):
        try:
            with open(self.file_path, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Ошибка сохранения: {e}")

    def get_user(self, user_id):
        user_id = str(user_id)
        if user_id not in self.data:
            self.data[user_id] = {
                'created_at': datetime.now().isoformat(),
                'state': 'start',
                'last_active': datetime.now().isoformat()
            }
        return self.data[user_id]

    def update_user(self, user_id, updates):
        user_id = str(user_id)
        user = self.get_user(user_id)
        user.update(updates)
        user['last_active'] = datetime.now().isoformat()
        self._save_data()

    def get_all_users(self):
        return self.data


db = UserDatabase()


# ========== ОСНОВНЫЕ ФУНКЦИИ ==========
def create_keyboard(buttons, row_width=2):
    """Создает клавиатуру с кнопками"""
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=row_width)
    markup.add(*[types.KeyboardButton(btn) for btn in buttons])
    return markup


# ========== ОБРАБОТЧИКИ КОМАНД ==========
@bot.message_handler(commands=['start', 'restart'])
def start_bot(message):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name

    logger.info(f"Старт: {user_id} (@{username})")

    db.update_user(user_id, {
        'state': 'start',
        'username': username,
        'first_name': message.from_user.first_name
    })

    welcome_text = (
        "Привет.\n"
        "Я — бот агентства «Белая ракета».\n"
        "За 2–3 минуты помогу понять, какой сайт или айдентика тебе реально нужны, "
        "и стоит ли вообще этим заниматься сейчас.\n\n"
        "Поехали?"
    )

    markup = create_keyboard(['🚀 Поехали', '❌ Пока нет'])
    bot.send_message(message.chat.id, welcome_text, reply_markup=markup)


@bot.message_handler(func=lambda message: True)
def handle_all_messages(message):
    """Обработчик всех сообщений"""
    user_id = message.from_user.id
    text = message.text
    user = db.get_user(user_id)

    if not user or 'state' not in user:
        start_bot(message)
        return

    state = user.get('state')

    # Система состояний
    if state == 'start':
        if text == '🚀 Поехали':
            ask_question_1(message, user_id)
        elif text == '❌ Пока нет':
            bot.send_message(message.chat.id, "Хорошо. Если передумаешь — просто напиши /start 😉")
        else:
            bot.send_message(message.chat.id, "Пожалуйста, выбери вариант кнопками ниже 👇")

    elif state == 'question1':
        if text == 'Просто смотрю':
            bot.send_message(message.chat.id,
                             "Понял. Хороший сайт решает вопрос «как понятно показать выгоду». Когда захочешь разобраться — жми /start 😉")
        else:
            db.update_user(user_id, {'who': text, 'state': 'question2'})
            ask_question_2(message, user_id)

    elif state == 'question2':
        db.update_user(user_id, {'need': text, 'state': 'question3'})
        ask_question_3(message, user_id)

    elif state == 'question3':
        db.update_user(user_id, {'audience': text, 'state': 'question4'})
        ask_question_4(message, user_id)

    elif state == 'question4':
        db.update_user(user_id, {'stage': text, 'state': 'question5'})
        ask_question_5(message, user_id)

    elif state == 'question5':
        handle_budget_response(message, user_id, text)

    elif state == 'result':
        handle_final_response(message, user_id, text)


def ask_question_1(message, user_id):
    """Вопрос 1: Кто ты?"""
    db.update_user(user_id, {'state': 'question1'})
    markup = create_keyboard([
        'Предприниматель / владелец бизнеса',
        'Эксперт / самозанятый',
        'Стартап',
        'Маркетолог / продюсер',
        'Просто смотрю'
    ], row_width=2)
    bot.send_message(message.chat.id, "Вопрос 1: Кто ты сейчас?", reply_markup=markup)


def ask_question_2(message, user_id):
    """Вопрос 2: Что нужно?"""
    markup = create_keyboard([
        '🌐 Сайт под продажи',
        '🎨 Логотип / фирменный стиль',
        '🔄 Редизайн существующего сайта',
        '🧠 Хочу понять, что мне нужно',
        '❌ Пока не знаю'
    ], row_width=2)
    bot.send_message(message.chat.id, "Вопрос 2: Что тебе нужно сейчас?", reply_markup=markup)


def ask_question_3(message, user_id):
    """Вопрос 3: Для кого продаешь?"""
    markup = create_keyboard([
        'B2B (компании)',
        'B2C (частные клиенты)',
        'Премиум / высокий чек',
        'Массовый рынок',
        'Смешанная аудитория'
    ], row_width=2)
    bot.send_message(message.chat.id, "Вопрос 3: Для кого ты продаёшь?", reply_markup=markup)


def ask_question_4(message, user_id):
    """Вопрос 4: Стадия бизнеса"""
    markup = create_keyboard([
        'Есть продажи, хочу масштаб',
        'Есть продукт, продаж мало',
        'Запуск / старт',
        'Хочу проверить гипотезу',
        'Пока идея'
    ], row_width=2)
    bot.send_message(message.chat.id, "Вопрос 4: На какой стадии ты сейчас?", reply_markup=markup)


def ask_question_5(message, user_id):
    """Вопрос 5: Бюджет"""
    markup = create_keyboard([
        'до 50 тыс',
        '50–150 тыс',
        '150–300 тыс',
        '300+',
        'Хочу сначала понять ценность'
    ], row_width=2)

    question_text = (
        "💰 Чтобы не тратить твоё и моё время, подскажи ориентир 👇\n\n"
        "В каком диапазоне ты готов инвестировать в сайт / брендинг?"
    )
    bot.send_message(message.chat.id, question_text, reply_markup=markup)


def handle_budget_response(message, user_id, text):
    """Обработка ответа на вопрос о бюджете"""
    db.update_user(user_id, {'budget': text})

    if text == 'до 50 тыс':
        response = (
            "Ясно. За эти деньги сложно сделать что-то системное под ключ.\n\n"
            "Что можно сделать:\n"
            "1. Самостоятельно: изучи гайды по UX, попробуй Tilda/Canva\n"
            "2. С экспертом: консультация по структуре, аудит сайта\n\n"
            f"Если хочешь проконсультироваться — напиши {ILIA_USERNAME}"
        )
        bot.send_message(message.chat.id, response)
    else:
        show_personal_result(message, user_id)


def show_personal_result(message, user_id):
    """Показывает персонализированный результат"""
    db.update_user(user_id, {'state': 'result'})
    user = db.get_user(user_id)

    # Формируем результат
    result_text = "🎯 Судя по твоим ответам:\n"

    if user.get('who'):
        result_text += f"— ты {user['who'].lower()}\n"
    if user.get('audience'):
        result_text += f"— работаешь в {user['audience'].lower()}\n"
    if user.get('need'):
        clean_need = user['need'].replace('🌐 ', '').replace('🎨 ', '').replace('🔄 ', '').replace('🧠 ', '')
        result_text += f"— тебе нужен {clean_need.lower()}\n"
    if user.get('stage'):
        result_text += f"— стадия: {user['stage'].lower()}\n"

    result_text += (
        "\n⚠️ В 80% таких случаев главная проблема не в дизайне, а в:\n"
        "– неверной структуре\n"
        "– отсутствии смысла для клиента\n"
        "– слабом первом экране\n\n"
        "✅ Хорошая новость: это решается.\n\n"
        "💡 Мини-инсайт:\n"
        "Если сайт не отвечает на вопрос «почему я должен купить именно у тебя» "
        "в первые 5 секунд — он не продаёт.\n\n"
        "🤝 Я могу:\n"
        "– посмотреть твою ситуацию\n"
        "– подсказать, что реально нужно\n"
        "– сказать честно, стоит ли сейчас делать сайт\n\n"
        "📞 Это не продажа. 10–15 минут диалога."
    )

    markup = create_keyboard(['✍️ Написать Илье', '📄 Посмотреть кейсы', '🤔 Подумать'])
    bot.send_message(message.chat.id, result_text, reply_markup=markup)


def handle_final_response(message, user_id, text):
    """Обработка финального ответа"""
    if text == '✍️ Написать Илье':
        user = db.get_user(user_id)

        # Формируем фразу для лички
        details = []
        if user.get('who'):
            details.append(user['who'].split('/')[0].strip().lower())
        if user.get('need'):
            clean_need = user['need'].replace('🌐 ', '').replace('🎨 ', '').replace('🔄 ', '').replace('🧠 ', '')
            details.append(clean_need.lower())

        phrase = f"«Я из бота, мой запрос — {', '.join(details)}»"

        response = (
            f"Отлично! 🚀\n\n"
            f"Переходи в личку: {ILIA_USERNAME}\n\n"
            f"Напиши ему фразу:\n"
            f"{phrase}\n\n"
            f"Так Илья быстрее включится и будет говорить по делу."
        )

        bot.send_message(message.chat.id, response)

    elif text == '📄 Посмотреть кейсы':
        cases_text = (
            "📁 Примеры кейсов:\n\n"
            "1. B2B-платформа для поставщиков\n"
            "2. Лендинг для психолога\n\n"
            "💬 Если хочешь такой же результат — напиши в личку."
        )
        markup = create_keyboard(['✍️ Написать Илье'])
        bot.send_message(message.chat.id, cases_text, reply_markup=markup)

    elif text == '🤔 Подумать':
        bot.send_message(message.chat.id, "Хорошо. Когда будешь готов — пиши /start ✌️")


# ========== ЗАПУСК БОТА ==========
if __name__ == '__main__':
    # Пробуем получить информацию о боте (тест токена)
    try:
        bot_info = bot.get_me()
        print(f"✅ Бот авторизован: @{bot_info.username}")
        print(f"✅ Имя бота: {bot_info.first_name}")
    except Exception as e:
        print(f"❌ Ошибка авторизации: {e}")
        print("\n🔧 РЕШЕНИЕ:")
        print("1. Получите токен у @BotFather в Telegram")
        print("2. Добавьте его в переменные окружения Render как BOT_TOKEN")
        print("3. Перезапустите сервис на Render")
        exit(1)

    print("=" * 50)
    print(f"📝 Бот готов к работе! Ищите в Telegram: @{bot_info.username}")
    print("🛑 Для остановки бота используйте Ctrl+C в терминале")
    print("=" * 50)

    # Запуск бота
    try:
        bot.infinity_polling()
    except KeyboardInterrupt:
        print("\n👋 Бот остановлен по запросу пользователя")
    except Exception as e:
        print(f"❌ Критическая ошибка при работе бота: {e}")
        logger.error(f"Критическая ошибка: {e}")