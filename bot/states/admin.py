"""FSM-состояния для админ-панели."""

from aiogram.fsm.state import State, StatesGroup


class AdminStates(StatesGroup):
    searching_user = State()

    grant_user_id = State()
    grant_days = State()
    grant_confirm = State()

    ban_user_id = State()

    broadcast_target = State()
    broadcast_text = State()
    broadcast_confirm = State()
