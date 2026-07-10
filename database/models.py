from datetime import datetime
from typing import Optional, List

from sqlalchemy import (
    BigInteger, Boolean, DateTime, ForeignKey,
    Integer, String, Text, func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Tariff(Base):
    """Admin tomonidan yaratilgan paketlar."""
    __tablename__ = "tariffs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False)          # so'mda
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    source_limit: Mapped[int] = mapped_column(Integer, nullable=False)   # manba limiti
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    users: Mapped[List["User"]] = relationship("User", back_populates="tariff")
    payments: Mapped[List["PendingPayment"]] = relationship("PendingPayment", back_populates="tariff")

    def __repr__(self) -> str:
        return f"<Tariff {self.name} {self.price}>"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    current_tariff_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("tariffs.id", ondelete="SET NULL"), nullable=True
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tariff: Mapped[Optional["Tariff"]] = relationship("Tariff", back_populates="users")
    sources: Mapped[List["MonitoredSource"]] = relationship(
        "MonitoredSource", back_populates="user", cascade="all, delete-orphan"
    )
    payments: Mapped[List["PendingPayment"]] = relationship(
        "PendingPayment", back_populates="user", cascade="all, delete-orphan"
    )

    @property
    def has_active_plan(self) -> bool:
        if not self.current_tariff_id or not self.expires_at:
            return False
        from datetime import timezone
        return self.expires_at > datetime.now(timezone.utc)

    def __repr__(self) -> str:
        return f"<User {self.telegram_id}>"


class MonitoredSource(Base):
    """Foydalanuvchi qo'shgan kuzatuv manbalari."""
    __tablename__ = "monitored_sources"

    PLATFORM_WEB = "web"
    PLATFORM_TELEGRAM = "telegram"
    PLATFORM_YOUTUBE = "youtube"
    PLATFORM_INSTAGRAM = "instagram"
    PLATFORM_FACEBOOK = "facebook"

    PLATFORMS = [PLATFORM_WEB, PLATFORM_TELEGRAM, PLATFORM_YOUTUBE,
                 PLATFORM_INSTAGRAM, PLATFORM_FACEBOOK]

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform_type: Mapped[str] = mapped_column(String(20), nullable=False)
    source_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    source_label: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_content_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="sources")

    def __repr__(self) -> str:
        return f"<Source {self.platform_type}:{self.source_url[:40]}>"


class PendingPayment(Base):
    """Admin tasdig'ini kutayotgan to'lovlar."""
    __tablename__ = "pending_payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    tariff_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tariffs.id", ondelete="CASCADE"), nullable=False
    )
    receipt_file_id: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    receipt_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="payments")
    tariff: Mapped["Tariff"] = relationship("Tariff", back_populates="payments")


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    value: Mapped[str] = mapped_column(String(500), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
