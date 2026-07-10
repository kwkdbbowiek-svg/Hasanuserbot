from aiogram.fsm.state import State, StatesGroup


class AddSourceForm(StatesGroup):
    choose_platform = State()
    waiting_for_url = State()


class PaymentForm(StatesGroup):
    choose_tariff = State()
    waiting_for_receipt = State()


class BroadcastForm(StatesGroup):
    waiting_for_message = State()
    confirm = State()


# Admin: Tarif CRUD
class TariffCreateForm(StatesGroup):
    name = State()
    price = State()
    duration_days = State()
    source_limit = State()
    confirm = State()


class TariffEditForm(StatesGroup):
    choose_field = State()
    waiting_value = State()
