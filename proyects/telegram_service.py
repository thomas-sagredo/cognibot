# telegram_service.py — Motor de flujos CogniBot para Telegram
"""
Gestiona la comunicación con la Bot API de Telegram y ejecuta el motor
de flujos de chatbot (equivalente al antiguo whatsapp_service.py).

Usa Long Polling para recibir actualizaciones: el bot consulta a Telegram
periódicamente sin necesidad de HTTPS/webhooks.
"""

import re
import logging
import asyncio
import threading
from typing import Dict, List, Optional
from sqlalchemy.orm import Session, sessionmaker

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, Bot
from telegram.ext import (
    Application,
    ApplicationBuilder,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)

from models import TelegramIntegration, Conversation, Message, Chatbot, Analytics
from db import SessionLocal
from datetime import datetime
import ai_service

logger = logging.getLogger(__name__)


# ─── INTERPOLACIÓN DE VARIABLES ──────────────────────────────────────────────
def interpolate(text: str, variables: Dict[str, str]) -> str:
    """Reemplaza {{variable}} con su valor en el diccionario de sesión."""
    def replacer(match):
        key = match.group(1) or match.group(2)
        return variables.get(key, f"{{{key}}}")
    # Regex para matchear {{var}} o {var}
    return re.sub(r'\{\{(\w+)\}\}|\{(\w+)\}', replacer, text or '')


# ─── NAVEGACIÓN POR EDGES ─────────────────────────────────────────────────────
def find_next_node(
    current_node_id: str,
    edges: List[Dict],
    nodes: List[Dict],
    source_handle: Optional[str] = None,
) -> Optional[Dict]:
    """
    Encuentra el siguiente nodo siguiendo los edges del flujo.
    Si se especifica source_handle, busca el edge de esa opción específica.
    """
    if source_handle:
        edge = next(
            (e for e in edges
             if e.get("source") == current_node_id and e.get("sourceHandle") == source_handle),
            None,
        )
    else:
        edge = next((e for e in edges if e.get("source") == current_node_id), None)

    if not edge:
        return None
    return next((n for n in nodes if n["id"] == edge["target"]), None)


# ─── GESTOR DE APLICACIONES DE TELEGRAM ─────────────────────────────────────
class TelegramBotManager:
    """
    Gestiona múltiples bots de Telegram (uno por chatbot configurado).
    Cada bot corre su propio loop de Long Polling en un hilo separado.
    """

    def __init__(self):
        # dict: chatbot_id → (Application, thread)
        self._bots: Dict[int, tuple] = {}
        self._lock = threading.Lock()

    def start_bot(self, chatbot_id: int, bot_token: str) -> bool:
        """Arranca el polling de un bot. Retorna True si arrancó correctamente."""
        with self._lock:
            if chatbot_id in self._bots:
                logger.info(f"Bot para chatbot {chatbot_id} ya está corriendo")
                return True

        def run_polling():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                app = (
                    ApplicationBuilder()
                    .token(bot_token)
                    .build()
                )
                # Registrar handlers
                app.add_handler(MessageHandler(filters.TEXT, make_message_handler(chatbot_id)))
                app.add_handler(CallbackQueryHandler(make_callback_handler(chatbot_id)))

                logger.info(f"🤖 Bot Telegram iniciado para chatbot {chatbot_id}")
                with self._lock:
                    self._bots[chatbot_id] = (app, threading.current_thread())

                app.run_polling(
                    allowed_updates=["message", "callback_query"],
                    drop_pending_updates=True,
                    stop_signals=[],       # No capturar señales del SO (estamos en thread)
                )
            except Exception as e:
                logger.error(f"💥 Error en polling para chatbot {chatbot_id}: {e}")
                with self._lock:
                    self._bots.pop(chatbot_id, None)

        thread = threading.Thread(
            target=run_polling,
            name=f"telegram-bot-{chatbot_id}",
            daemon=True,
        )
        thread.start()
        logger.info(f"🧵 Thread de polling iniciado para chatbot {chatbot_id}")
        return True

    def stop_bot(self, chatbot_id: int) -> bool:
        """Detiene el polling de un bot."""
        with self._lock:
            entry = self._bots.pop(chatbot_id, None)
        if not entry:
            return False
        app, _ = entry
        try:
            asyncio.run_coroutine_threadsafe(app.stop(), asyncio.get_event_loop())
        except Exception:
            pass
        return True

    def is_running(self, chatbot_id: int) -> bool:
        with self._lock:
            return chatbot_id in self._bots

    def running_bots(self) -> List[int]:
        with self._lock:
            return list(self._bots.keys())


# Instancia global
bot_manager = TelegramBotManager()


# ─── HANDLERS DE TELEGRAM ─────────────────────────────────────────────────────

def make_message_handler(chatbot_id: int):
    """Fábrica de handlers de mensajes de texto para un chatbot específico."""

    async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not update.message or not update.message.text:
            return

        user = update.effective_user
        user_id = str(user.id)
        user_name = user.full_name or user.username or f"Usuario {user_id}"
        text = update.message.text
        
        logger.info(f"RECIBIDO MENSAJE TELEGRAM (Bot {chatbot_id}): {text} de {user_name}")

        db: Session = SessionLocal()
        try:
            await _process_user_message(
                chatbot_id=chatbot_id,
                user_identifier=user_id,
                user_name=user_name,
                message_text=text,
                button_callback_id=None,
                telegram_message_id=update.message.message_id,
                context=context,
                db=db,
            )
            db.commit()
        except Exception as e:
            logger.error(f"💥 Error procesando mensaje: {e}", exc_info=True)
            db.rollback()
        finally:
            db.close()

    return handle_message


def make_callback_handler(chatbot_id: int):
    """Fábrica de handlers de botones inline para un chatbot específico."""

    async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()   # Necesario para quitar el spinner del botón

        user = update.effective_user
        user_id = str(user.id)
        user_name = user.full_name or user.username or f"Usuario {user_id}"

        # El callback_data es el ID de la opción (ej: "opt-1234567890")
        callback_data = query.data or ""
        # El texto visible del botón que presionó
        button_text = ""
        if query.message and query.message.reply_markup:
            for row in query.message.reply_markup.inline_keyboard:
                for btn in row:
                    if btn.callback_data == callback_data:
                        button_text = btn.text
                        break

        db: Session = SessionLocal()
        try:
            await _process_user_message(
                chatbot_id=chatbot_id,
                user_identifier=user_id,
                user_name=user_name,
                message_text=button_text,
                button_callback_id=callback_data,
                telegram_message_id=None,
                context=context,
                db=db,
            )
            db.commit()
        except Exception as e:
            logger.error(f"💥 Error procesando callback: {e}", exc_info=True)
            db.rollback()
        finally:
            db.close()

    return handle_callback


# ─── MOTOR PRINCIPAL ─────────────────────────────────────────────────────────

async def _process_user_message(
    chatbot_id: int,
    user_identifier: str,
    user_name: str,
    message_text: str,
    button_callback_id: Optional[str],
    telegram_message_id: Optional[int],
    context: ContextTypes.DEFAULT_TYPE,
    db: Session,
):
    """Procesa un mensaje entrante de Telegram y avanza el flujo del chatbot."""

    # Buscar o crear conversación activa
    conversation = db.query(Conversation).filter(
        Conversation.chatbot_id == chatbot_id,
        Conversation.user_identifier == user_identifier,
        Conversation.estado == "active",
    ).first()

    if not conversation:
        conversation = Conversation(
            chatbot_id=chatbot_id,
            user_identifier=user_identifier,
            user_name=user_name,
            platform="telegram",
            current_node_id=None,
            session_variables={},
        )
        db.add(conversation)
        db.flush()

    # Guardar mensaje del usuario
    db.add(Message(
        conversation_id=conversation.id,
        telegram_message_id=telegram_message_id,
        sender_type="user",
        content=message_text or button_callback_id or "",
    ))

    # Ejecutar motor de flujo
    await _process_chatbot_flow(
        conversation=conversation,
        user_input=message_text,
        button_callback_id=button_callback_id,
        context=context,
        db=db,
    )


async def _process_chatbot_flow(
    conversation: Conversation,
    user_input: str,
    button_callback_id: Optional[str],
    context: ContextTypes.DEFAULT_TYPE,
    db: Session,
):
    """Motor principal del flujo — avanza nodo a nodo según la entrada del usuario."""
    try:
        chatbot = db.query(Chatbot).filter(Chatbot.id == conversation.chatbot_id).first()
        if not chatbot or not chatbot.configuracion:
            logger.info("Bot no configurado.")
            return

        nodes: List[Dict] = chatbot.configuracion.get("nodes", [])
        edges: List[Dict] = chatbot.configuracion.get("edges", [])
        vars_: Dict[str, str] = conversation.session_variables or {}
        
        logger.info(f"Procesando mensaje. Nodes: {len(nodes)}. Current Node: {conversation.current_node_id}")

        # Siempre guardar el ultimo texto del usuario para el nodo RAG
        if user_input:
            vars_["__last_user_input"] = user_input
            conversation.session_variables = dict(vars_)

        # Primera interacción: ir al nodo start
        if not conversation.current_node_id:
            start = next((n for n in nodes if n.get("type") == "start"), None)
            if start:
                conversation.current_node_id = start["id"]
                logger.info("Iniciando desde START")
                await _execute_node(conversation, start, nodes, edges, vars_, context, db)
            else:
                logger.warning("No se encontró nodo tipo 'start'")
            return

        current = next((n for n in nodes if n["id"] == conversation.current_node_id), None)
        if not current:
            # El flujo fue modificado (ej. generado por IA) y el nodo viejo ya no existe
            # Reiniciamos la conversación llevándolo al nodo de inicio
            start = next((n for n in nodes if n.get("type") == "start"), None)
            if start:
                conversation.current_node_id = start["id"]
                logger.info("Nodo actual no existe, reiniciando a START")
                await _execute_node(conversation, start, nodes, edges, vars_, context, db)
            else:
                logger.warning("No se encontró nodo tipo 'start' al reiniciar")
            return

        logger.info(f"Ejecutando nodo actual {current.get('type')}")

        node_type = current.get("type")

        if node_type == "input":
            var_name = current.get("data", {}).get("variableName")
            if var_name and user_input:
                vars_[var_name] = user_input
                conversation.session_variables = dict(vars_)
            next_node = find_next_node(current["id"], edges, nodes)
            if next_node:
                conversation.current_node_id = next_node["id"]
                await _execute_node(conversation, next_node, nodes, edges, vars_, context, db)

        elif node_type in ("option", "tg_buttons"):
            options = current.get("data", {}).get("options") or current.get("data", {}).get("tgButtons") or []
            matched_option = None

            # Primero por callback ID (respuesta de botón inline)
            if button_callback_id:
                matched_option = next((o for o in options if o.get("id") == button_callback_id), None)

            # Fallback por texto
            if not matched_option and user_input:
                matched_option = next(
                    (o for o in options
                     if user_input.strip().lower() == (o.get("label") or o.get("text") or "").strip().lower()),
                    None,
                )

            if matched_option:
                next_node = find_next_node(current["id"], edges, nodes, source_handle=matched_option["id"])
                if not next_node:
                    next_node = find_next_node(current["id"], edges, nodes)
                if next_node:
                    conversation.current_node_id = next_node["id"]
                    await _execute_node(conversation, next_node, nodes, edges, vars_, context, db)
            else:
                await _execute_node(conversation, current, nodes, edges, vars_, context, db)

        else:
            next_node = find_next_node(current["id"], edges, nodes)
            if next_node:
                conversation.current_node_id = next_node["id"]
                await _execute_node(conversation, next_node, nodes, edges, vars_, context, db)

    except Exception as e:
        logger.error(f"💥 Error en process_chatbot_flow: {e}", exc_info=True)


async def _execute_node(
    conversation: Conversation,
    node: Dict,
    nodes: List[Dict],
    edges: List[Dict],
    vars_: Dict[str, str],
    context: ContextTypes.DEFAULT_TYPE,
    db: Session,
    user_input_for_rag: Optional[str] = None,
):
    """Ejecuta un nodo: envía el mensaje correspondiente vía Telegram y avanza si no espera respuesta."""
    import asyncio, requests, json as json_lib

    try:
        chat_id = int(conversation.user_identifier)
        d = node.get("data", {})
        ntype = node.get("type")
        nid = node["id"]

        async def send_text(text: str):
            await context.bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML")

        async def send_buttons(text: str, options: List[Dict]):
            """Envía mensaje con botones InlineKeyboard."""
            keyboard = [
                [InlineKeyboardButton(
                    text=(o.get("label") or o.get("text") or f"Opción {i+1}")[:64],
                    callback_data=o.get("id", f"opt-{i}"),
                )]
                for i, o in enumerate(options[:10])
            ]
            markup = InlineKeyboardMarkup(keyboard)
            await context.bot.send_message(
                chat_id=chat_id,
                text=text,
                reply_markup=markup,
                parse_mode="HTML",
            )

        # ── Nodo start / message ─────────────────────────────────────────────
        if ntype in ("start", "message"):
            text = interpolate(d.get("text") or "¡Hola! ¿En qué puedo ayudarte?", vars_)
            await send_text(text)
            _save_bot_msg(conversation, text, nid, db)
            next_node = find_next_node(nid, edges, nodes)
            if next_node:
                conversation.current_node_id = next_node["id"]
                await _execute_node(conversation, next_node, nodes, edges, vars_, context, db)

        # ── Nodo option / tg_buttons ─────────────────────────────────────────
        elif ntype in ("option", "tg_buttons"):
            text = interpolate(d.get("text") or "¿Qué opción elegís?", vars_)
            options = d.get("options") or d.get("tgButtons") or []
            if options:
                await send_buttons(text, options)
            else:
                await send_text(text)
            _save_bot_msg(conversation, text, nid, db)
            # Esperar respuesta del usuario

        # ── Nodo input ───────────────────────────────────────────────────────
        elif ntype == "input":
            text = interpolate(d.get("text") or "Por favor escribí tu respuesta:", vars_)
            await send_text(text)
            _save_bot_msg(conversation, text, nid, db)
            # Esperar respuesta del usuario

        # ── Nodo action ──────────────────────────────────────────────────────
        elif ntype == "action":
            var_name = d.get("variableName")
            var_value = interpolate(d.get("variableValue") or "", vars_)
            if var_name:
                vars_[var_name] = var_value
                conversation.session_variables = dict(vars_)
            next_node = find_next_node(nid, edges, nodes)
            if next_node:
                conversation.current_node_id = next_node["id"]
                await _execute_node(conversation, next_node, nodes, edges, vars_, context, db)

        # ── Nodo condition ───────────────────────────────────────────────────
        elif ntype == "condition":
            var_val = vars_.get(d.get("variableName") or "", "").lower()
            expected = (d.get("variableValue") or "").lower()
            is_true = var_val == expected
            handle = "true" if is_true else "false"
            next_node = find_next_node(nid, edges, nodes, source_handle=handle)
            if not next_node:
                next_node = find_next_node(nid, edges, nodes)
            if next_node:
                conversation.current_node_id = next_node["id"]
                await _execute_node(conversation, next_node, nodes, edges, vars_, context, db)

        # ── Nodo delay ───────────────────────────────────────────────────────
        elif ntype == "delay":
            secs = d.get("delaySeconds") or 1
            # En Long Polling no podemos hacer sleep real fácilmente sin bloquear
            # Guardamos el timestamp y avanzamos (el delay es decorativo en este modo)
            _save_bot_msg(conversation, f"⏳ (pausa de {secs}s)", nid, db)
            next_node = find_next_node(nid, edges, nodes)
            if next_node:
                conversation.current_node_id = next_node["id"]
                await _execute_node(conversation, next_node, nodes, edges, vars_, context, db)

        # ── Nodo webhook ─────────────────────────────────────────────────────
        elif ntype == "webhook":
            url = interpolate(d.get("webhookUrl") or "", vars_)
            method = d.get("webhookMethod") or "GET"
            response_var = d.get("webhookResponseVar")
            try:
                if method == "POST":
                    body_str = interpolate(d.get("webhookBody") or "{}", vars_)
                    resp = requests.post(url, json=json_lib.loads(body_str), timeout=8)
                else:
                    resp = requests.get(url, timeout=8)
                result = resp.text[:500]
                if response_var:
                    vars_[response_var] = result
                    conversation.session_variables = dict(vars_)
            except Exception as we:
                logger.warning(f"⚠ Webhook error: {we}")
                if response_var:
                    vars_[response_var] = "(error en API)"
                    conversation.session_variables = dict(vars_)
            next_node = find_next_node(nid, edges, nodes)
            if next_node:
                conversation.current_node_id = next_node["id"]
                await _execute_node(conversation, next_node, nodes, edges, vars_, context, db)

        # ── Nodo end ─────────────────────────────────────────────────────────
        elif ntype == "end":
            text = interpolate(d.get("text") or "Conversación finalizada. ¡Hasta luego! 👋", vars_)
            await send_text(text)
            _save_bot_msg(conversation, text, nid, db)
            conversation.estado = "completed"

        # ── Nodo ai_rag (Inteligencia Artificial con contexto propio) ─────────
        elif ntype == "ai_rag":
            context_text = d.get("context_text") or ""
            # La pregunta del usuario es el mensaje que acabó de enviar
            # Se toma de conversation.session_variables o del último mensaje
            user_question = conversation.session_variables.get("__last_user_input", user_input_for_rag or "")
            try:
                ai_response = ai_service.responder_con_rag(context_text, user_question)
            except Exception as rag_err:
                logger.error(f"Error en nodo RAG: {rag_err}")
                ai_response = "Lo siento, hubo un error procesando tu consulta. Intentá de nuevo."
            await send_text(ai_response)
            _save_bot_msg(conversation, ai_response, nid, db)
            # El nodo RAG avanza automáticamente (no espera nueva entrada)
            next_node = find_next_node(nid, edges, nodes)
            if next_node:
                conversation.current_node_id = next_node["id"]
                await _execute_node(conversation, next_node, nodes, edges, vars_, context, db, user_input_for_rag=user_question)

        # ── Nodo note (decorativo) ────────────────────────────────────────────
        elif ntype == "note":
            next_node = find_next_node(nid, edges, nodes)
            if next_node:
                conversation.current_node_id = next_node["id"]
                await _execute_node(conversation, next_node, nodes, edges, vars_, context, db)

        # ── Analytics ─────────────────────────────────────────────────────────
        db.add(Analytics(
            chatbot_id=conversation.chatbot_id,
            metric_type=f"node_executed_{ntype}",
            extra_data={"node_id": nid, "node_label": d.get("label", ntype), "conversation_id": conversation.id},
        ))

    except Exception as e:
        logger.error(f"💥 Error ejecutando nodo {node.get('id')}: {e}", exc_info=True)


def _save_bot_msg(conversation: Conversation, content: str, node_id: str, db: Session):
    """Persiste un mensaje del bot en la base de datos."""
    db.add(Message(
        conversation_id=conversation.id,
        sender_type="bot",
        content=content,
        node_id=node_id,
    ))
