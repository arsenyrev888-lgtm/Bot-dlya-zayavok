import asyncio
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
BUSINESS_NAME = os.getenv("BUSINESS_NAME", "Салон красоты «Ромашка»")

PRICES = (
    "Маникюр — 1500 руб\n"
    "Стрижка — 2000 руб\n"
    "Окрашивание — от 4000 руб\n"
    "Массаж лица — 2500 руб"
)

CONTACT = (
    "Телефон: +7 (900) 123-45-67\n"
    "WhatsApp: +7 (900) 123-45-67\n"
    "Email: info@example.com"
)


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")


def run_health_server():
    port = int(os.getenv("PORT", "8080"))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    server.serve_forever()


logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()


class OrderForm(StatesGroup):
    waiting_name = State()
    waiting_phone = State()
    waiting_comment = State()


def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Оставить заявку", callback_data="order")],
        [InlineKeyboardButton(text="Узнать цены", callback_data="prices")],
        [InlineKeyboardButton(text="Связаться с человеком", callback_data="contact")],
    ])


def back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Назад в меню", callback_data="menu")]
    ])


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        f"Здравствуйте!\n\nВы обратились в {BUSINESS_NAME}.\n\nВыберите действие:",
        reply_markup=main_menu_kb(),
    )


@dp.callback_query(F.data == "menu")
async def back_to_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        f"{BUSINESS_NAME}\n\nВыберите действие:",
        reply_markup=main_menu_kb(),
    )
    await callback.answer()


@dp.callback_query(F.data == "prices")
async def show_prices(callback: CallbackQuery):
    await callback.message.edit_text(
        f"Наши цены:\n\n{PRICES}",
        reply_markup=back_kb(),
    )
    await callback.answer()


@dp.callback_query(F.data == "contact")
async def show_contact(callback: CallbackQuery):
    await callback.message.edit_text(
        f"Связаться с нами:\n\n{CONTACT}\n\nИли оставьте заявку:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Оставить заявку", callback_data="order")],
            [InlineKeyboardButton(text="Назад в меню", callback_data="menu")],
        ]),
    )
    await callback.answer()


@dp.callback_query(F.data == "order")
async def start_order(callback: CallbackQuery, state: FSMContext):
    await state.set_state(OrderForm.waiting_name)
    await callback.message.edit_text(
        "Оформление заявки.\n\nШаг 1 из 3. Как вас зовут?",
        reply_markup=back_kb(),
    )
    await callback.answer()


@dp.message(OrderForm.waiting_name)
async def process_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(OrderForm.waiting_phone)
    await message.answer(
        f"Приятно познакомиться!\n\nШаг 2 из 3. Укажите телефон:",
        reply_markup=back_kb(),
    )


@dp.message(OrderForm.waiting_phone)
async def process_phone(message: Message, state: FSMContext):
    await state.update_data(phone=message.text.strip())
    await state.set_state(OrderForm.waiting_comment)
    await message.answer("Шаг 3 из 3. Что вас интересует?", reply_markup=back_kb())


@dp.message(OrderForm.waiting_comment)
async def process_comment(message: Message, state: FSMContext):
    data = await state.get_data()
    order_text = (
        "Новая заявка!\n\n"
        f"Имя: {data.get('name', '-')}\n"
        f"Телефон: {data.get('phone', '-')}\n"
        f"Комментарий: {message.text.strip()}\n\n"
        f"Клиент: {message.from_user.full_name} (id: {message.from_user.id})"
    )
    try:
        await bot.send_message(ADMIN_ID, order_text)
        await message.answer(
            "Спасибо! Ваша заявка принята, мы свяжемся с вами.",
            reply_markup=main_menu_kb(),
        )
    except Exception as e:
        logging.error(f"Ошибка отправки админу: {e}")
        await message.answer("Не удалось доставить заявку. Попробуйте позже.")
    await state.clear()


@dp.message()
async def fallback(message: Message):
    await message.answer("Выберите действие в меню:", reply_markup=main_menu_kb())


async def main():
    if not BOT_TOKEN or not ADMIN_ID:
        logging.error("Не заданы BOT_TOKEN или ADMIN_ID")
        return
    threading.Thread(target=run_health_server, daemon=True).start()
    await bot.delete_webhook(drop_pending_updates=True)
    logging.info("Бот запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
