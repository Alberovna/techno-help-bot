# bot.py — Бот "ТехноПомощь": приём заявок на ремонт техники
import os
import csv
from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import (
    Message, ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
    CallbackQuery, FSInputFile
)
from aiogram.filters import Command, CommandStart
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from decouple import config
import asyncio
import uvicorn
from web import app as web_app

BOT_TOKEN = config("BOT_TOKEN")
ADMIN_ID = config("ADMIN_ID", cast=int)
BOT_USERNAME = config("BOT_USERNAME")
GOOGLE_SHEET_ID = config("GOOGLE_SHEET_ID", default=None)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
router = Router()
CSV_FILE = "zayavki.csv"

if not os.path.exists(CSV_FILE):
    with open(CSV_FILE, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["Тип устройства", "Модель", "Проблема", "Контакт"])

class RepairForm(StatesGroup):
    device_type = State()
    model = State()
    problem = State()
    contact = State()
    confirm = State()

def load_requests():
    if not os.path.exists(CSV_FILE):
        return []
    requests = []
    with open(CSV_FILE, encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            requests.append({"id": i, **row})
    return requests

@router.message(CommandStart())
async def cmd_start(message: Message):
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🔧 Подать заявку"), KeyboardButton(text="ℹ️ О сервисе")]],
        resize_keyboard=True
    )
    await message.answer("Добро пожаловать в «ТехноПомощь»!\nНажмите «Подать заявку», чтобы оставить запрос на ремонт.", reply_markup=kb)

@router.message(F.text == "ℹ️ О сервисе")
async def about(message: Message):
    await message.answer("🔧 Мы ремонтируем:\n• Смартфоны\n• Ноутбуки\n• Планшеты\n• И другую технику\n\nГарантия на все работы! 🛠️")

@router.message(F.text == "🔧 Подать заявку")
async def start_repair(message: Message, state: FSMContext):
    await message.answer("📱 Укажите тип устройства (например: смартфон, ноутбук):")
    await state.set_state(RepairForm.device_type)

@router.message(RepairForm.device_type)
async def get_device_type(message: Message, state: FSMContext):
    await state.update_data(device_type=message.text)
    await message.answer("🔤 Укажите модель устройства (например: iPhone 14, Lenovo IdeaPad 3):")
    await state.set_state(RepairForm.model)

@router.message(RepairForm.model)
async def get_model(message: Message, state: FSMContext):
    await state.update_data(model=message.text)
    await message.answer("❗ Опишите проблему (например: не включается, треснул экран):")
    await state.set_state(RepairForm.problem)

@router.message(RepairForm.problem)
async def get_problem(message: Message, state: FSMContext):
    await state.update_data(problem=message.text)
    await message.answer("📞 Укажите контакт для связи (телефон или @username):")
    await state.set_state(RepairForm.contact)

@router.message(RepairForm.contact)
async def get_contact(message: Message, state: FSMContext):
    
    await state.update_data(contact=message.text)
    data = await state.get_data()
    text = (
        "Проверьте вашу заявку:\n\n"
        f"🔹 Тип: {data['device_type']}\n"
        f"🔹 Модель: {data['model']}\n"
        f"🔹 Проблема: {data['problem']}\n"
        f"🔹 Контакт: {data['contact']}\n\n"
        "Всё верно?"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Отправить", callback_data="confirm_yes"),
            InlineKeyboardButton(text="❌ Заполнить заново", callback_data="confirm_no")
        ]
    ])
    await message.answer(text, reply_markup=kb)
    await state.set_state(RepairForm.confirm)

@router.callback_query(RepairForm.confirm, F.data == "confirm_yes")
async def confirm_send(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    with open(CSV_FILE, mode='a', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([data['device_type'], data['model'], data['problem'], data['contact']])
    await callback.message.edit_text("✅ Заявка отправлена! Скоро с вами свяжутся.")
    if ADMIN_ID:
        try:
            await bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    "🆕 Новая заявка на ремонт!\n\n"
                    f"🔹 Тип: {data['device_type']}\n"
                    f"🔹 Модель: {data['model']}\n"
                    f"🔹 Проблема: {data['problem']}\n"
                    f"🔹 Контакт: {data['contact']}"
                )
            )
        except Exception as e:
            print(f"Не удалось отправить админу: {e}")
    await state.clear()
    await callback.answer()

@router.callback_query(RepairForm.confirm, F.data == "confirm_no")
async def confirm_no(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text("Хорошо! Давайте начнём сначала.\n📱 Укажите тип устройства:")
    await state.set_state(RepairForm.device_type)
    await callback.answer()

@router.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ Доступ запрещён")
        return
    requests = load_requests()
    if not requests:
        await message.answer("📭 Нет заявок")
        return
    for req in requests:
        text = (
            f"ID: {req['id']}\n"
            f"🔹 Тип: {req['Тип устройства']}\n"
            f"🔹 Модель: {req['Модель']}\n"
            f"🔹 Проблема: {req['Проблема']}\n"
            f"🔹 Контакт: {req['Контакт']}"
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🗑 Удалить", callback_data=f"delete_{req['id']}")]
        ])
        await message.answer(text, reply_markup=kb)

@router.callback_query(F.data.startswith("delete_"))
async def delete_request(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    req_id = int(callback.data.split("_")[1])
    requests = load_requests()
    if 0 <= req_id < len(requests):
        with open(CSV_FILE, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(["Тип устройства", "Модель", "Проблема", "Контакт"])
            for i, req in enumerate(requests):
                if i != req_id:
                    writer.writerow([req["Тип устройства"], req["Модель"], req["Проблема"], req["Контакт"]])
        await callback.message.edit_text("✅ Заявка удалена")
    else:
        await callback.answer("Заявка не найдена", show_alert=True)
    await callback.answer()

@router.message(Command("get_csv"))
async def send_csv(message: Message):
    if message.from_user.id == ADMIN_ID:
        try:
            await message.answer_document(document=FSInputFile(CSV_FILE), caption="📄 Все заявки:")
        except Exception as e:
            await message.answer(f"Ошибка: {e}")
    else:
        await message.answer("Эта команда только для админа.")

async def main():
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    async def run_web():
        config_uvicorn = uvicorn.Config(web_app, host="0.0.0.0", port=8000, log_level="info")
        server = uvicorn.Server(config_uvicorn)
        await server.serve()
    async def run_bot():
        await main()
    loop = asyncio.get_event_loop()
    loop.create_task(run_bot())
    loop.run_until_complete(run_web())
