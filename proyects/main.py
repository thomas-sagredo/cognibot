"""
main.py — CogniBot API (FastAPI + PostgreSQL + Telegram)

Endpoints:
  - Auth:         POST /register, POST /login
  - Perfil:       GET  /api/user/profile
  - Chatbots:     GET/POST /api/chatbots, GET/PUT /api/chatbots/{id}
  - Variables:    GET/PUT  /api/variables
  - Telegram:     POST/GET /api/telegram/setup/{id}, GET /api/telegram/status/{id}
  - Conversaciones: GET /api/conversations/{chatbot_id}
                    GET /api/conversations/{id}/messages
"""

import logging
import os
from datetime import datetime, timedelta, date
from typing import List
from collections import Counter

from fastapi import FastAPI, Depends, HTTPException, status, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel

from db import Base, engine, SessionLocal
from models import (
    Usuario, Plan, Chatbot, UserVariables,
    TelegramIntegration, Conversation, Message, Analytics,
)
from auth import hash_password, verify_password, create_access_token, verify_token
from telegram_service import bot_manager
import ai_service

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── Aplicación ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="CogniBot API",
    version="2.0.0",
    description="API para construir y ejecutar chatbots visuales con Telegram",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
_origins_raw = os.environ.get("ALLOWED_ORIGINS", "http://localhost:8080,http://localhost:5173")
_allowed_origins = [o.strip() for o in _origins_raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Startup ───────────────────────────────────────────────────────────────────
@app.on_event("startup")
def on_startup():
    """Crear tablas y arrancar todos los bots de Telegram activos."""
    Base.metadata.create_all(bind=engine)
    logger.info("✅ Tablas de PostgreSQL creadas/verificadas")

    # Cargar bots activos desde la base de datos
    db = SessionLocal()
    try:
        integrations = db.query(TelegramIntegration).filter(
            TelegramIntegration.activo == True
        ).all()
        for integration in integrations:
            bot_manager.start_bot(integration.chatbot_id, integration.bot_token)
            logger.info(f"🤖 Bot arrancado para chatbot {integration.chatbot_id}")
    except Exception as e:
        logger.error(f"💥 Error arrancando bots: {e}")
    finally:
        db.close()


# ── Dependencias ──────────────────────────────────────────────────────────────
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_usuario_actual(
    db: Session = Depends(get_db),
    token: dict = Depends(verify_token),
) -> Usuario:
    usuario = db.query(Usuario).filter(Usuario.email == token["sub"]).first()
    if not usuario:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    return usuario


# ─────────────────────────────────────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/register", summary="Registrar nuevo usuario")
def register(email: str, password: str, nombre: str, db: Session = Depends(get_db)):
    if db.query(Usuario).filter(Usuario.email == email).first():
        raise HTTPException(status_code=400, detail="El usuario ya existe")

    nuevo_usuario = Usuario(
        email=email,
        password_hash=hash_password(password),
        nombre=nombre,
        plan_id=1,
    )
    db.add(nuevo_usuario)
    db.commit()
    return {"msg": "Usuario registrado con éxito"}


@app.post("/login", summary="Iniciar sesión")
def login(email: str, password: str, db: Session = Depends(get_db)):
    try:
        user = db.query(Usuario).filter(Usuario.email == email).first()

        if not user or not verify_password(password, user.password_hash):
            raise HTTPException(status_code=401, detail="Credenciales inválidas")

        if not user.plan_id:
            user.plan_id = 1
            db.commit()

        db.refresh(user)
        token = create_access_token({"sub": user.email})
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "email": user.email,
                "nombre": user.nombre,
                "plan": user.plan.nombre,
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"💥 Error en login: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


# ─────────────────────────────────────────────────────────────────────────────
# PERFIL
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/user/profile")
def obtener_perfil(usuario: Usuario = Depends(get_usuario_actual), db: Session = Depends(get_db)):
    cantidad_chatbots = db.query(Chatbot).filter(
        Chatbot.usuario_id == usuario.id,
        Chatbot.activo == True,
    ).count()

    # Fallback limits if plan is None
    plan_nombre = usuario.plan.nombre if usuario.plan else "free"
    max_chatbots = usuario.plan.max_chatbots if usuario.plan else 3
    max_nodos = usuario.plan.max_nodos_por_chatbot if usuario.plan else 15
    caracteristicas = usuario.plan.caracteristicas if usuario.plan else {
        "exportar_pdf": False, "api_access": False, "custom_domain": False, "soporte_prioritario": False
    }

    return {
        "usuario": {
            "id": usuario.id,
            "email": usuario.email,
            "nombre": usuario.nombre,
            "plan": plan_nombre,
        },
        "limites": {
            "max_chatbots": max_chatbots,
            "max_nodos": max_nodos,
            "chatbots_creados": cantidad_chatbots,
        },
        "caracteristicas": caracteristicas,
    }


class UpgradePlanRequest(BaseModel):
    plan_id: int

@app.post("/api/user/upgrade")
def upgrade_plan(
    request: UpgradePlanRequest,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db)
):
    plan_existente = db.query(Plan).filter(Plan.id == request.plan_id).first()
    if not plan_existente:
        raise HTTPException(status_code=404, detail="Plan no encontrado")
        
    usuario.plan_id = request.plan_id
    db.commit()
    return {"mensaje": f"Plan actualizado a {plan_existente.nombre} exitosamente"}


# ─────────────────────────────────────────────────────────────────────────────
# IA GENERATIVA
# ─────────────────────────────────────────────────────────────────────────────

class AIGenerateRequest(BaseModel):
    prompt: str

@app.post("/api/ai/generate_workflow")
def generate_workflow(
    request: AIGenerateRequest,
    usuario: Usuario = Depends(get_usuario_actual)
):
    if not request.prompt.strip():
        raise HTTPException(status_code=400, detail="El prompt no puede estar vacío")
        
    try:
        workflow_json = ai_service.generar_flujo_con_ia(request.prompt)
        return {"mensaje": "Flujo generado exitosamente", "workflow": workflow_json}
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error inesperado: {str(e)}")


# ─────────────────────────────────────────────────────────────────────────────
# CHATBOTS
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/chatbots")
def obtener_chatbots(usuario: Usuario = Depends(get_usuario_actual), db: Session = Depends(get_db)):
    chatbots = db.query(Chatbot).filter(
        Chatbot.usuario_id == usuario.id,
        Chatbot.activo == True,
    ).all()
    return [
        {
            "id": cb.id,
            "nombre": cb.nombre,
            "descripcion": cb.descripcion,
            "configuracion": cb.configuracion,
            "creado_en": cb.creado_en,
            "actualizado_en": cb.actualizado_en,
        }
        for cb in chatbots
    ]


@app.get("/api/chatbots/{chatbot_id}")
def obtener_chatbot(
    chatbot_id: int,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    chatbot = db.query(Chatbot).filter(
        Chatbot.id == chatbot_id,
        Chatbot.usuario_id == usuario.id,
    ).first()
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot no encontrado")
    return {
        "id": chatbot.id,
        "nombre": chatbot.nombre,
        "descripcion": chatbot.descripcion,
        "configuracion": chatbot.configuracion,
    }


@app.post("/api/chatbots")
def crear_chatbot(
    chatbot_data: dict,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    cantidad_chatbots = db.query(Chatbot).filter(
        Chatbot.usuario_id == usuario.id,
        Chatbot.activo == True,
    ).count()

    max_chatbots = usuario.plan.max_chatbots if usuario.plan else 3
    max_nodos = usuario.plan.max_nodos_por_chatbot if usuario.plan else 15

    if cantidad_chatbots >= max_chatbots:
        raise HTTPException(
            status_code=400,
            detail=f"Límite de {max_chatbots} chatbots alcanzado. Mejora tu plan para crear más.",
        )

    if "configuracion" in chatbot_data:
        nodos = chatbot_data["configuracion"].get("nodes", [])
        if len(nodos) > max_nodos:
            raise HTTPException(
                status_code=400,
                detail=f"Límite de {max_nodos} nodos alcanzado. Mejora tu plan para crear flujos más grandes.",
            )

    chatbot = Chatbot(
        nombre=chatbot_data["nombre"],
        descripcion=chatbot_data.get("descripcion", ""),
        configuracion=chatbot_data.get("configuracion", {}),
        usuario_id=usuario.id,
    )
    db.add(chatbot)
    db.commit()
    db.refresh(chatbot)
    return {"id": chatbot.id, "mensaje": "Chatbot creado exitosamente"}


@app.put("/api/chatbots/{chatbot_id}")
def actualizar_chatbot(
    chatbot_id: int,
    chatbot_data: dict,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    chatbot = db.query(Chatbot).filter(
        Chatbot.id == chatbot_id,
        Chatbot.usuario_id == usuario.id,
    ).first()
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot no encontrado")

    max_nodos = usuario.plan.max_nodos_por_chatbot if usuario.plan else 15

    if "configuracion" in chatbot_data:
        nodos = chatbot_data["configuracion"].get("nodes", [])
        if len(nodos) > max_nodos:
            raise HTTPException(
                status_code=400,
                detail=f"Límite de {max_nodos} nodos alcanzado. Mejora tu plan para continuar.",
            )

    chatbot.nombre = chatbot_data.get("nombre", chatbot.nombre)
    chatbot.descripcion = chatbot_data.get("descripcion", chatbot.descripcion)
    chatbot.configuracion = chatbot_data.get("configuracion", chatbot.configuracion)
    chatbot.actualizado_en = datetime.utcnow()
    db.commit()
    return {"mensaje": "Chatbot actualizado exitosamente"}


@app.delete("/api/chatbots/{chatbot_id}")
def eliminar_chatbot(
    chatbot_id: int,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    chatbot = db.query(Chatbot).filter(
        Chatbot.id == chatbot_id,
        Chatbot.usuario_id == usuario.id,
    ).first()
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot no encontrado")

    # Detener bot de Telegram si está corriendo
    bot_manager.stop_bot(chatbot_id)

    chatbot.activo = False
    chatbot.actualizado_en = datetime.utcnow()
    db.commit()
    return {"mensaje": "Chatbot eliminado exitosamente"}


# ─────────────────────────────────────────────────────────────────────────────
# VARIABLES
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/variables")
def obtener_variables(usuario: Usuario = Depends(get_usuario_actual), db: Session = Depends(get_db)):
    registro = db.query(UserVariables).filter(UserVariables.usuario_id == usuario.id).first()
    return {
        "variables": registro.variables if registro else [],
        "actualizado_en": registro.actualizado_en if registro else None,
    }


@app.put("/api/variables")
def guardar_variables(
    payload: dict,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    if "variables" not in payload or not isinstance(payload["variables"], list):
        raise HTTPException(status_code=400, detail="Formato inválido de variables")

    registro = db.query(UserVariables).filter(UserVariables.usuario_id == usuario.id).first()
    if not registro:
        registro = UserVariables(usuario_id=usuario.id, variables=payload["variables"])
        db.add(registro)
    else:
        registro.variables = payload["variables"]
        registro.actualizado_en = datetime.utcnow()
    db.commit()
    return {"mensaje": "Variables guardadas correctamente"}


# ─────────────────────────────────────────────────────────────────────────────
# TELEGRAM INTEGRATION
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/api/telegram/setup/{chatbot_id}")
def setup_telegram_integration(
    chatbot_id: int,
    data: dict,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    """Configura y arranca el bot de Telegram para un chatbot."""
    chatbot = db.query(Chatbot).filter(
        Chatbot.id == chatbot_id,
        Chatbot.usuario_id == usuario.id,
    ).first()
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot no encontrado")

    bot_token = data.get("bot_token")
    if not bot_token:
        raise HTTPException(status_code=400, detail="bot_token es requerido")

    # Buscar integración existente o crear nueva
    integration = db.query(TelegramIntegration).filter(
        TelegramIntegration.chatbot_id == chatbot_id
    ).first()

    if integration:
        # Detener el bot anterior si está corriendo
        bot_manager.stop_bot(chatbot_id)
        integration.bot_token = bot_token
        integration.bot_username = data.get("bot_username", integration.bot_username)
        integration.activo = True
    else:
        integration = TelegramIntegration(
            chatbot_id=chatbot_id,
            bot_token=bot_token,
            bot_username=data.get("bot_username"),
            activo=True,
        )
        db.add(integration)

    db.commit()

    # Arrancar el bot
    started = bot_manager.start_bot(chatbot_id, bot_token)
    if not started:
        raise HTTPException(status_code=500, detail="No se pudo iniciar el bot de Telegram")

    return {
        "mensaje": "Bot de Telegram configurado e iniciado exitosamente",
        "chatbot_id": chatbot_id,
        "bot_username": data.get("bot_username"),
        "polling_activo": True,
    }


@app.get("/api/telegram/status/{chatbot_id}")
def get_telegram_status(
    chatbot_id: int,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    """Estado actual del bot de Telegram."""
    chatbot = db.query(Chatbot).filter(
        Chatbot.id == chatbot_id,
        Chatbot.usuario_id == usuario.id,
    ).first()
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot no encontrado")

    integration = db.query(TelegramIntegration).filter(
        TelegramIntegration.chatbot_id == chatbot_id
    ).first()

    if not integration:
        return {"configurado": False, "mensaje": "Bot de Telegram no configurado"}

    is_running = bot_manager.is_running(chatbot_id)
    return {
        "configurado": True,
        "activo": integration.activo,
        "polling_activo": is_running,
        "bot_username": integration.bot_username,
        "creado_en": integration.creado_en,
    }


@app.get("/api/telegram/integration/{chatbot_id}")
def get_telegram_integration(
    chatbot_id: int,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    """Datos de configuración del bot de Telegram."""
    chatbot = db.query(Chatbot).filter(
        Chatbot.id == chatbot_id,
        Chatbot.usuario_id == usuario.id,
    ).first()
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot no encontrado")

    integration = db.query(TelegramIntegration).filter(
        TelegramIntegration.chatbot_id == chatbot_id
    ).first()

    if not integration:
        return {"configurado": False}

    return {
        "configurado": True,
        "activo": integration.activo,
        "bot_username": integration.bot_username,
        # No se devuelve el bot_token por seguridad
        "polling_activo": bot_manager.is_running(chatbot_id),
    }


@app.post("/api/telegram/stop/{chatbot_id}")
def stop_telegram_bot(
    chatbot_id: int,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    """Detiene el polling del bot de Telegram."""
    chatbot = db.query(Chatbot).filter(
        Chatbot.id == chatbot_id,
        Chatbot.usuario_id == usuario.id,
    ).first()
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot no encontrado")

    stopped = bot_manager.stop_bot(chatbot_id)
    return {"detenido": stopped}


# ─────────────────────────────────────────────────────────────────────────────
# ANALYTICS (Observabilidad)
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/analytics/{chatbot_id}")
def get_analytics(
    chatbot_id: int,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    """Dashboard de observabilidad: sesiones y nodos más transitados."""
    chatbot = db.query(Chatbot).filter(
        Chatbot.id == chatbot_id,
        Chatbot.usuario_id == usuario.id,
    ).first()
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot no encontrado")

    # ── Conteos de sesiones
    sesiones_totales = db.query(Conversation).filter(
        Conversation.chatbot_id == chatbot_id
    ).count()

    hoy = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    sesiones_hoy = db.query(Conversation).filter(
        Conversation.chatbot_id == chatbot_id,
        Conversation.iniciado_en >= hoy,
    ).count()

    sesiones_completadas = db.query(Conversation).filter(
        Conversation.chatbot_id == chatbot_id,
        Conversation.estado == "completed",
    ).count()

    # ── Total de mensajes del chatbot
    mensajes_totales = (
        db.query(Message)
        .join(Conversation)
        .filter(Conversation.chatbot_id == chatbot_id)
        .count()
    )

    # ── Nodos más transitados (via tabla Analytics)
    eventos = db.query(Analytics).filter(
        Analytics.chatbot_id == chatbot_id,
        Analytics.metric_type.like("node_executed_%"),
    ).all()

    node_counter: Counter = Counter()
    node_labels: dict = {}
    for ev in eventos:
        nid = (ev.extra_data or {}).get("node_id", "unknown")
        label = (ev.extra_data or {}).get("node_label", ev.metric_type.replace("node_executed_", ""))
        node_counter[nid] += 1
        node_labels[nid] = label

    top_nodos = [
        {"node_id": nid, "label": node_labels.get(nid, nid), "veces": count}
        for nid, count in node_counter.most_common(5)
    ]

    # ── Sesiones por día (ultimos 7 dias)
    mensajes_por_dia = []
    for i in range(6, -1, -1):
        dia = hoy - timedelta(days=i)
        siguiente_dia = dia + timedelta(days=1)
        count = db.query(Conversation).filter(
            Conversation.chatbot_id == chatbot_id,
            Conversation.iniciado_en >= dia,
            Conversation.iniciado_en < siguiente_dia,
        ).count()
        mensajes_por_dia.append({
            "fecha": dia.strftime("%d/%m"),
            "sesiones": count,
        })

    return {
        "sesiones_totales": sesiones_totales,
        "sesiones_hoy": sesiones_hoy,
        "sesiones_completadas": sesiones_completadas,
        "mensajes_totales": mensajes_totales,
        "nodos_mas_transitados": top_nodos,
        "sesiones_por_dia": mensajes_por_dia,
    }


# ─────────────────────────────────────────────────────────────────────────────
# CONVERSACIONES
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/conversations/{chatbot_id}")
def get_conversations(
    chatbot_id: int,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    chatbot = db.query(Chatbot).filter(
        Chatbot.id == chatbot_id,
        Chatbot.usuario_id == usuario.id,
    ).first()
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot no encontrado")

    conversations = (
        db.query(Conversation)
        .filter(Conversation.chatbot_id == chatbot_id)
        .order_by(Conversation.actualizado_en.desc())
        .limit(100)
        .all()
    )

    result = []
    for conv in conversations:
        message_count = db.query(Message).filter(Message.conversation_id == conv.id).count()
        result.append({
            "id": conv.id,
            "user_identifier": conv.user_identifier,
            "user_name": conv.user_name,
            "platform": conv.platform,
            "estado": conv.estado,
            "message_count": message_count,
            "iniciado_en": conv.iniciado_en,
            "actualizado_en": conv.actualizado_en,
        })
    return result


@app.get("/api/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: int,
    usuario: Usuario = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    conversation = (
        db.query(Conversation)
        .join(Chatbot)
        .filter(
            Conversation.id == conversation_id,
            Chatbot.usuario_id == usuario.id,
        )
        .first()
    )
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")

    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.enviado_en.asc())
        .all()
    )

    return [
        {
            "id": msg.id,
            "sender_type": msg.sender_type,
            "content_type": msg.content_type,
            "content": msg.content,
            "node_id": msg.node_id,
            "enviado_en": msg.enviado_en,
        }
        for msg in messages
    ]


# ─────────────────────────────────────────────────────────────────────────────
# HEALTH
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/")
def read_root():
    return {
        "message": "CogniBot API is running",
        "version": "2.0.0",
        "bots_activos": bot_manager.running_bots(),
    }


@app.get("/health")
def health_check():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)