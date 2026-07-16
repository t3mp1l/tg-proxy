"""/profile — дублирует главный экран /start для удобства."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.handlers.menu import build_main_screen
from db.models.user import User

router = Router()


@router.message(Command("profile"))
async def cmd_profile(message: Message, session: AsyncSession, db_user: User) -> None:
    text, keyboard = await build_main_screen(session, db_user)
    await message.answer(text, parse_mode="HTML", reply_markup=keyboard)
