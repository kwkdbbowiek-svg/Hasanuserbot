"""
Barcha CRUD operatsiyalari — faqat shu fayl DB ga tegadi.
"""
from datetime import datetime, timezone, timedelta
from typing import Optional, List

from sqlalchemy import select, update, delete, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database.models import (
    MonitoredSource, PendingPayment, SystemSetting, Tariff, User,
)
from utils.logger import logger


# ═══════════════════════════ USER ════════════════════════════

async def get_or_create_user(
    session: AsyncSession, telegram_id: int, username: Optional[str] = None
) -> tuple["User", bool]:
    r = await session.execute(
        select(User)
        .options(selectinload(User.tariff))
        .where(User.telegram_id == telegram_id)
    )
    user = r.scalar_one_or_none()
    if user:
        if username and user.username != username:
            user.username = username
            await session.commit()
        return user, False
    user = User(telegram_id=telegram_id, username=username)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user, True


async def get_user_by_telegram_id(session: AsyncSession, tid: int) -> Optional[User]:
    r = await session.execute(
        select(User).options(selectinload(User.tariff)).where(User.telegram_id == tid)
    )
    return r.scalar_one_or_none()


async def get_user_by_id(session: AsyncSession, uid: int) -> Optional[User]:
    r = await session.execute(
        select(User).options(selectinload(User.tariff)).where(User.id == uid)
    )
    return r.scalar_one_or_none()


async def activate_user_tariff(
    session: AsyncSession, user_id: int, tariff_id: int
) -> User:
    r = await session.execute(
        select(User).options(selectinload(User.tariff)).where(User.id == user_id)
    )
    user = r.scalar_one()
    tariff = await get_tariff_by_id(session, tariff_id)
    now = datetime.now(timezone.utc)
    if user.expires_at and user.expires_at > now:
        user.expires_at = user.expires_at + timedelta(days=tariff.duration_days)
    else:
        user.expires_at = now + timedelta(days=tariff.duration_days)
    user.current_tariff_id = tariff_id
    await session.commit()
    await session.refresh(user)
    return user


async def deactivate_expired_users(session: AsyncSession) -> List[User]:
    """Muddati tugagan foydalanuvchilarni qaytaradi (tariff ni o'chiradi)."""
    now = datetime.now(timezone.utc)
    r = await session.execute(
        select(User).where(
            User.current_tariff_id.isnot(None),
            User.expires_at < now,
        )
    )
    users = list(r.scalars().all())
    for u in users:
        u.current_tariff_id = None
        u.expires_at = None
    if users:
        await session.commit()
    return users


async def set_user_inactive(session: AsyncSession, telegram_id: int) -> None:
    await session.execute(
        update(User).where(User.telegram_id == telegram_id).values(is_active=False)
    )
    await session.commit()


async def get_all_active_users(session: AsyncSession) -> List[User]:
    r = await session.execute(select(User).where(User.is_active == True))
    return list(r.scalars().all())


async def count_users(session: AsyncSession) -> dict:
    total = await session.scalar(select(func.count(User.id))) or 0
    paid = await session.scalar(
        select(func.count(User.id)).where(User.current_tariff_id.isnot(None))
    ) or 0
    return {"total": total, "paid": paid}


# ═══════════════════════════ TARIFF ═══════════════════════════

async def get_all_tariffs(session: AsyncSession, active_only: bool = True) -> List[Tariff]:
    q = select(Tariff)
    if active_only:
        q = q.where(Tariff.is_active == True)
    r = await session.execute(q.order_by(Tariff.price.asc()))
    return list(r.scalars().all())


async def get_tariff_by_id(session: AsyncSession, tid: int) -> Optional[Tariff]:
    r = await session.execute(select(Tariff).where(Tariff.id == tid))
    return r.scalar_one_or_none()


async def create_tariff(
    session: AsyncSession, name: str, price: int, duration_days: int, source_limit: int
) -> Tariff:
    t = Tariff(name=name, price=price, duration_days=duration_days, source_limit=source_limit)
    session.add(t)
    await session.commit()
    await session.refresh(t)
    return t


async def update_tariff(
    session: AsyncSession, tariff_id: int, **kwargs
) -> Optional[Tariff]:
    await session.execute(
        update(Tariff).where(Tariff.id == tariff_id).values(**kwargs)
    )
    await session.commit()
    return await get_tariff_by_id(session, tariff_id)


async def delete_tariff(session: AsyncSession, tariff_id: int) -> None:
    await session.execute(delete(Tariff).where(Tariff.id == tariff_id))
    await session.commit()


# ═══════════════════════ MONITORED SOURCE ═════════════════════

async def get_user_sources(session: AsyncSession, user_id: int) -> List[MonitoredSource]:
    r = await session.execute(
        select(MonitoredSource)
        .where(MonitoredSource.user_id == user_id, MonitoredSource.is_active == True)
        .order_by(MonitoredSource.created_at.asc())
    )
    return list(r.scalars().all())


async def count_user_sources(session: AsyncSession, user_id: int) -> int:
    return await session.scalar(
        select(func.count(MonitoredSource.id)).where(
            MonitoredSource.user_id == user_id, MonitoredSource.is_active == True
        )
    ) or 0


async def add_source(
    session: AsyncSession,
    user_id: int,
    platform_type: str,
    source_url: str,
    source_label: Optional[str] = None,
) -> MonitoredSource:
    src = MonitoredSource(
        user_id=user_id,
        platform_type=platform_type,
        source_url=source_url,
        source_label=source_label,
    )
    session.add(src)
    await session.commit()
    await session.refresh(src)
    return src


async def delete_source(session: AsyncSession, source_id: int, user_id: int) -> bool:
    r = await session.execute(
        delete(MonitoredSource)
        .where(MonitoredSource.id == source_id, MonitoredSource.user_id == user_id)
        .returning(MonitoredSource.id)
    )
    await session.commit()
    return r.scalar_one_or_none() is not None


async def update_last_content_id(
    session: AsyncSession, source_id: int, content_id: str
) -> None:
    await session.execute(
        update(MonitoredSource)
        .where(MonitoredSource.id == source_id)
        .values(last_content_id=content_id)
    )
    await session.commit()


async def get_all_active_sources(session: AsyncSession) -> List[MonitoredSource]:
    """Scheduler uchun: barcha aktiv manbalari bo'lgan foydalanuvchilar."""
    r = await session.execute(
        select(MonitoredSource)
        .options(selectinload(MonitoredSource.user))
        .where(MonitoredSource.is_active == True)
        .join(User, User.id == MonitoredSource.user_id)
        .where(User.is_active == True)
    )
    return list(r.scalars().all())


async def deactivate_all_user_sources(session: AsyncSession, user_id: int) -> int:
    r = await session.execute(
        update(MonitoredSource)
        .where(MonitoredSource.user_id == user_id, MonitoredSource.is_active == True)
        .values(is_active=False)
        .returning(MonitoredSource.id)
    )
    await session.commit()
    return len(r.fetchall())


async def count_all_active_sources(session: AsyncSession) -> int:
    return await session.scalar(
        select(func.count(MonitoredSource.id)).where(MonitoredSource.is_active == True)
    ) or 0


# ═══════════════════════ PENDING PAYMENTS ═════════════════════

async def create_payment(
    session: AsyncSession,
    user_id: int,
    tariff_id: int,
    receipt_file_id: Optional[str] = None,
    receipt_text: Optional[str] = None,
) -> PendingPayment:
    p = PendingPayment(
        user_id=user_id,
        tariff_id=tariff_id,
        receipt_file_id=receipt_file_id,
        receipt_text=receipt_text,
        status="pending",
    )
    session.add(p)
    await session.commit()
    await session.refresh(p)
    return p


async def get_pending_payments(session: AsyncSession) -> List[PendingPayment]:
    r = await session.execute(
        select(PendingPayment)
        .options(selectinload(PendingPayment.user), selectinload(PendingPayment.tariff))
        .where(PendingPayment.status == "pending")
        .order_by(PendingPayment.created_at.asc())
    )
    return list(r.scalars().all())


async def get_payment_by_id(session: AsyncSession, pid: int) -> Optional[PendingPayment]:
    r = await session.execute(
        select(PendingPayment)
        .options(selectinload(PendingPayment.user), selectinload(PendingPayment.tariff))
        .where(PendingPayment.id == pid)
    )
    return r.scalar_one_or_none()


async def update_payment_status(session: AsyncSession, pid: int, status: str) -> None:
    await session.execute(
        update(PendingPayment).where(PendingPayment.id == pid).values(status=status)
    )
    await session.commit()


# ═══════════════════════ SYSTEM SETTINGS ══════════════════════

async def get_setting(session: AsyncSession, key: str) -> Optional[str]:
    r = await session.execute(
        select(SystemSetting.value).where(SystemSetting.key == key)
    )
    return r.scalar_one_or_none()


async def set_setting(session: AsyncSession, key: str, value: str) -> None:
    r = await session.execute(select(SystemSetting).where(SystemSetting.key == key))
    s = r.scalar_one_or_none()
    if s:
        s.value = value
        s.updated_at = datetime.now(timezone.utc)
    else:
        session.add(SystemSetting(key=key, value=value))
    await session.commit()
