# models.py — CogniBot (PostgreSQL / Telegram)
from sqlalchemy import (
    Column, Integer, String, Text, JSON, Boolean,
    DateTime, ForeignKey, UniqueConstraint,
)
from sqlalchemy.orm import relationship
from datetime import datetime
from db import Base


class Plan(Base):
    __tablename__ = "planes"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(50), unique=True, nullable=False)
    max_chatbots = Column(Integer, default=1)
    max_nodos_por_chatbot = Column(Integer, default=20)
    precio_mensual = Column(Integer, default=0)
    caracteristicas = Column(JSON)


class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    nombre = Column(String(50))
    plan_id = Column(Integer, ForeignKey("planes.id"), default=1)
    activo = Column(Boolean, default=True)
    creado_en = Column(DateTime, default=datetime.utcnow)

    chatbots = relationship("Chatbot", back_populates="usuario")
    plan = relationship("Plan")


class Chatbot(Base):
    __tablename__ = "chatbots"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    descripcion = Column(Text)
    configuracion = Column(JSON)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"))
    activo = Column(Boolean, default=True)
    creado_en = Column(DateTime, default=datetime.utcnow)
    actualizado_en = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    usuario = relationship("Usuario", back_populates="chatbots")
    telegram_integration = relationship(
        "TelegramIntegration", back_populates="chatbot", uselist=False
    )


class UserVariables(Base):
    __tablename__ = "user_variables"
    __table_args__ = (
        UniqueConstraint("usuario_id", name="uq_user_variables_usuario"),
    )

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    variables = Column(JSON, default=list)
    actualizado_en = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ── Integración Telegram ───────────────────────────────────────────────────────

class TelegramIntegration(Base):
    """Configuración del bot de Telegram para un chatbot."""
    __tablename__ = "telegram_integrations"

    id = Column(Integer, primary_key=True, index=True)
    chatbot_id = Column(Integer, ForeignKey("chatbots.id"), nullable=False, unique=True)
    bot_token = Column(String(200), nullable=False)   # Token de @BotFather
    bot_username = Column(String(100))                # @username del bot
    activo = Column(Boolean, default=True)
    creado_en = Column(DateTime, default=datetime.utcnow)

    chatbot = relationship("Chatbot", back_populates="telegram_integration")


# ── Conversaciones y Mensajes ─────────────────────────────────────────────────

class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    chatbot_id = Column(Integer, ForeignKey("chatbots.id"), nullable=False)
    # Para Telegram: telegram_id del usuario (puede ser int grande → String)
    user_identifier = Column(String(50), nullable=False)
    user_name = Column(String(100))
    platform = Column(String(20), default="telegram")
    current_node_id = Column(String(50))
    session_variables = Column(JSON, default=dict)
    estado = Column(String(20), default="active")   # active, completed, paused
    iniciado_en = Column(DateTime, default=datetime.utcnow)
    actualizado_en = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    chatbot = relationship("Chatbot")
    mensajes = relationship("Message", back_populates="conversation")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False)
    telegram_message_id = Column(Integer)             # ID del mensaje en Telegram
    sender_type = Column(String(10), nullable=False)  # 'user' o 'bot'
    content_type = Column(String(20), default="text")
    content = Column(Text, nullable=False)
    node_id = Column(String(50))
    extra_data = Column(JSON, default=dict)
    enviado_en = Column(DateTime, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="mensajes")


class Analytics(Base):
    __tablename__ = "analytics"

    id = Column(Integer, primary_key=True, index=True)
    chatbot_id = Column(Integer, ForeignKey("chatbots.id"), nullable=False)
    fecha = Column(DateTime, default=datetime.utcnow)
    metric_type = Column(String(50), nullable=False)
    metric_value = Column(Integer, default=1)
    extra_data = Column(JSON, default=dict)

    chatbot = relationship("Chatbot")