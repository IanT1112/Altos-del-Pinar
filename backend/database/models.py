from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from backend.core.config import now_lima


class Base(DeclarativeBase):
    pass


class Event(Base):
    """Evento aceptado. evento_id único = garantía de idempotencia."""
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    evento_id: Mapped[str] = mapped_column(unique=True)
    lead: Mapped[str]
    ruta_o_evento: Mapped[str]
    responsable: Mapped[str]
    fecha_hora: Mapped[datetime]
    creado_en: Mapped[datetime] = mapped_column(default=now_lima)


class ProcessingLog(Base):
    """Una fila por cada intento, incluidos duplicados y rechazos."""
    __tablename__ = "processing_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    evento_id: Mapped[str | None]
    resultado: Mapped[str]
    detalle: Mapped[str]
    datos: Mapped[dict] = mapped_column(JSON)
    creado_en: Mapped[datetime] = mapped_column(default=now_lima)


class Opportunity(Base):
    __tablename__ = "opportunities"
    __table_args__ = (CheckConstraint("estado IN ('ACTIVA','PAGADA')"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    lead: Mapped[str] = mapped_column(unique=True)
    ruta: Mapped[str | None]  # nula si el primer evento conocido fue el pago
    responsable: Mapped[str]
    estado: Mapped[str]
    evento_id: Mapped[str] = mapped_column(ForeignKey("events.evento_id"))
    fecha_evento: Mapped[datetime]
    pagada_en: Mapped[datetime | None]
    pasos: Mapped[list["FollowUpStep"]] = relationship(
        back_populates="oportunidad", order_by="FollowUpStep.programado_para"
    )


class FollowUpStep(Base):
    __tablename__ = "followup_steps"
    __table_args__ = (
        UniqueConstraint("evento_id", "numero"),  # un plan por evento inicial
        CheckConstraint("numero BETWEEN 1 AND 10"),
        CheckConstraint("estado IN ('PENDIENTE','APROBADO','ENVIADO','DETENIDO')"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    oportunidad_id: Mapped[int] = mapped_column(ForeignKey("opportunities.id"), index=True)
    evento_id: Mapped[str] = mapped_column(ForeignKey("events.evento_id"))
    ruta: Mapped[str]
    numero: Mapped[int]
    programado_para: Mapped[datetime]
    responsable: Mapped[str]
    material: Mapped[str]
    tipo_contenido: Mapped[str]
    etiqueta: Mapped[str]
    objetivo: Mapped[str]
    tipo_accion: Mapped[str]
    estado: Mapped[str]
    aprobado_por: Mapped[str | None]
    oportunidad: Mapped[Opportunity] = relationship(back_populates="pasos")


class SimulatedMessage(Base):
    """Salida simulada: una fila equivale a un envío. Nunca sale un mensaje real."""
    __tablename__ = "simulated_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    paso_id: Mapped[int] = mapped_column(ForeignKey("followup_steps.id"), unique=True)
    lead: Mapped[str]
    responsable: Mapped[str]
    material: Mapped[str]
    creado_en: Mapped[datetime] = mapped_column(default=now_lima)


class AuditLog(Base):
    """Historial de cambios de estado de oportunidades, pasos y solicitudes de reserva."""
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_entidad", "entidad", "entidad_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    entidad: Mapped[str]
    entidad_id: Mapped[int]
    estado_anterior: Mapped[str | None]
    estado_nuevo: Mapped[str]
    actor: Mapped[str]
    detalle: Mapped[str]
    creado_en: Mapped[datetime] = mapped_column(default=now_lima)


class AgendaSlot(Base):
    __tablename__ = "agenda_slots"
    __table_args__ = (UniqueConstraint("closer", "inicio"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    closer: Mapped[str]
    inicio: Mapped[datetime]


class BookingRequest(Base):
    __tablename__ = "booking_requests"
    # Repetir la misma solicitud no puede crear otra fila.
    __table_args__ = (UniqueConstraint("comprador", "slot_solicitado_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    comprador: Mapped[str]
    slot_solicitado_id: Mapped[int] = mapped_column(ForeignKey("agenda_slots.id"))
    slot_alternativo_id: Mapped[int | None] = mapped_column(ForeignKey("agenda_slots.id"))
    estado: Mapped[str]
    creado_en: Mapped[datetime] = mapped_column(default=now_lima)
    slot_solicitado: Mapped[AgendaSlot] = relationship(foreign_keys=[slot_solicitado_id])
    slot_alternativo: Mapped[AgendaSlot | None] = relationship(foreign_keys=[slot_alternativo_id])
    reserva: Mapped["Booking | None"] = relationship(back_populates="solicitud")


class Booking(Base):
    """Reserva confirmada. slot_id único: un horario no puede tener dos dueños."""
    __tablename__ = "bookings"
    id: Mapped[int] = mapped_column(primary_key=True)
    slot_id: Mapped[int] = mapped_column(ForeignKey("agenda_slots.id"), unique=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("booking_requests.id"), unique=True)
    creado_en: Mapped[datetime] = mapped_column(default=now_lima)
    slot: Mapped[AgendaSlot] = relationship()
    solicitud: Mapped[BookingRequest] = relationship(back_populates="reserva")


class BookingSnapshot(Base):
    """Foto de la agenda antes y después de aceptar una alternativa."""
    __tablename__ = "booking_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("booking_requests.id"))
    momento: Mapped[str]
    contenido: Mapped[dict] = mapped_column(JSON)
    creado_en: Mapped[datetime] = mapped_column(default=now_lima)


class AssistantQuery(Base):
    """Registro de consultas y fuentes utilizadas."""
    __tablename__ = "assistant_queries"
    id: Mapped[int] = mapped_column(primary_key=True)
    modo: Mapped[str]
    pregunta: Mapped[str]
    respuesta: Mapped[str]
    suficiente: Mapped[bool]
    fuentes: Mapped[list] = mapped_column(JSON)
    creado_en: Mapped[datetime] = mapped_column(default=now_lima)
