/**
 * TelegramSetupPanel — Configuración del bot de Telegram para un chatbot
 *
 * Permite al usuario:
 * 1. Ingresar el token del bot de @BotFather
 * 2. Ver el estado de polling (activo/inactivo)
 * 3. Detener/reiniciar el bot
 */
import React, { useState, useEffect } from 'react';
import {
  Bot, CheckCircle2, XCircle, Loader2, Send,
  Eye, EyeOff, AlertCircle, RefreshCw, StopCircle,
  ExternalLink, Copy, Check,
} from 'lucide-react';
import { apiService } from '@/services/api';

interface TelegramStatus {
  configurado: boolean;
  activo?: boolean;
  polling_activo?: boolean;
  bot_username?: string;
  creado_en?: string;
}

interface Props {
  chatbotId: number;
  chatbotNombre: string;
}

export const TelegramSetupPanel: React.FC<Props> = ({ chatbotId, chatbotNombre }) => {
  const [status, setStatus] = useState<TelegramStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [botToken, setBotToken] = useState('');
  const [botUsername, setBotUsername] = useState('');
  const [showToken, setShowToken] = useState(false);
  const [copiedStep, setCopiedStep] = useState<number | null>(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const loadStatus = async () => {
    setLoading(true);
    try {
      const data = await apiService.getTelegramStatus(chatbotId);
      setStatus(data);
    } catch {
      setStatus({ configurado: false });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStatus();
  }, [chatbotId]);

  const handleSave = async () => {
    if (!botToken.trim()) {
      setError('El token del bot es requerido');
      return;
    }
    setSaving(true);
    setError('');
    setSuccess('');
    try {
      await apiService.setupTelegramIntegration(chatbotId, {
        bot_token: botToken.trim(),
        bot_username: botUsername.trim() || undefined,
      });
      setSuccess('✅ Bot configurado e iniciado correctamente');
      setBotToken('');
      setBotUsername('');
      await loadStatus();
    } catch (e: unknown) {
      setError((e as Error).message || 'Error configurando el bot');
    } finally {
      setSaving(false);
    }
  };

  const handleStop = async () => {
    try {
      await apiService.stopTelegramBot(chatbotId);
      await loadStatus();
    } catch {
      setError('Error deteniendo el bot');
    }
  };

  const copyToClipboard = (text: string, step: number) => {
    navigator.clipboard.writeText(text);
    setCopiedStep(step);
    setTimeout(() => setCopiedStep(null), 2000);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-40">
        <Loader2 className="animate-spin text-blue-500" size={24} />
      </div>
    );
  }

  return (
    <div className="space-y-6 p-1">

      {/* ── Estado actual ── */}
      <div className={`flex items-center gap-4 p-4 rounded-xl border-2 ${
        status?.polling_activo
          ? 'bg-green-50 border-green-200 dark:bg-green-900/20 dark:border-green-800'
          : 'bg-gray-50 border-gray-200 dark:bg-gray-800 dark:border-gray-700'
      }`}>
        <div className={`w-12 h-12 rounded-xl flex items-center justify-center ${
          status?.polling_activo ? 'bg-green-500' : 'bg-gray-400'
        }`}>
          <Bot className="text-white" size={22} />
        </div>
        <div className="flex-1">
          <div className="flex items-center gap-2">
            {status?.polling_activo ? (
              <CheckCircle2 size={16} className="text-green-600" />
            ) : (
              <XCircle size={16} className="text-gray-400" />
            )}
            <span className={`font-bold text-sm ${
              status?.polling_activo ? 'text-green-700 dark:text-green-400' : 'text-gray-600 dark:text-gray-400'
            }`}>
              {status?.polling_activo ? 'Bot activo — recibiendo mensajes' : 'Bot no configurado'}
            </span>
          </div>
          {status?.bot_username && (
            <a
              href={`https://t.me/${status.bot_username.replace('@', '')}`}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1 text-xs text-blue-600 dark:text-blue-400 mt-1 hover:underline"
            >
              <Send size={10} />
              @{status.bot_username.replace('@', '')}
              <ExternalLink size={10} />
            </a>
          )}
        </div>
        <div className="flex gap-2">
          <button
            onClick={loadStatus}
            className="p-2 rounded-lg hover:bg-white dark:hover:bg-gray-700 text-gray-500 transition-all"
            title="Actualizar estado"
          >
            <RefreshCw size={14} />
          </button>
          {status?.polling_activo && (
            <button
              onClick={handleStop}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-red-600 bg-red-50 dark:bg-red-900/30 dark:text-red-400 rounded-lg hover:bg-red-100 transition-all"
            >
              <StopCircle size={13} />
              Detener
            </button>
          )}
        </div>
      </div>

      {/* ── Guía de configuración ── */}
      <div>
        <h3 className="text-sm font-bold text-gray-700 dark:text-gray-300 mb-3 flex items-center gap-2">
          <AlertCircle size={15} className="text-blue-500" />
          Cómo obtener tu token de Telegram
        </h3>
        <div className="space-y-2">
          {[
            {
              n: 1,
              text: 'Abrí Telegram y buscá',
              code: '@BotFather',
              link: 'https://t.me/BotFather',
            },
            { n: 2, text: 'Enviá el comando', code: '/newbot' },
            {
              n: 3,
              text: 'Seguí las instrucciones y copiá el token que te dan',
              code: null,
            },
            {
              n: 4,
              text: 'Pegá el token abajo y hacé clic en Guardar',
              code: null,
            },
          ].map((step) => (
            <div
              key={step.n}
              className="flex items-start gap-3 p-3 bg-blue-50 dark:bg-blue-900/20 rounded-lg"
            >
              <span className="w-6 h-6 rounded-full bg-blue-600 text-white text-xs font-bold flex items-center justify-center flex-shrink-0 mt-0.5">
                {step.n}
              </span>
              <div className="flex-1 text-sm text-gray-700 dark:text-gray-300">
                {step.text}{' '}
                {step.code && (
                  <button
                    onClick={() => copyToClipboard(step.code!, step.n)}
                    className="inline-flex items-center gap-1 px-2 py-0.5 bg-blue-100 dark:bg-blue-800 text-blue-700 dark:text-blue-300 rounded font-mono text-xs hover:bg-blue-200 transition-all"
                  >
                    {step.code}
                    {copiedStep === step.n ? (
                      <Check size={10} className="text-green-500" />
                    ) : (
                      <Copy size={10} />
                    )}
                  </button>
                )}
                {step.link && (
                  <a
                    href={step.link}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="ml-1 text-blue-600 dark:text-blue-400 hover:underline inline-flex items-center gap-1 text-xs"
                  >
                    <ExternalLink size={10} />
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* ── Formulario ── */}
      <div className="space-y-4">
        <div>
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-400 uppercase tracking-wide mb-1.5">
            Token del Bot *
          </label>
          <div className="relative">
            <input
              type={showToken ? 'text' : 'password'}
              value={botToken}
              onChange={(e) => setBotToken(e.target.value)}
              placeholder="123456789:ABCdefGHIjklMNOpqrSTUVwxyz..."
              className="w-full border border-gray-200 dark:border-gray-600 rounded-lg px-3 py-2.5 pr-10 text-sm bg-white dark:bg-gray-800 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-400 font-mono"
            />
            <button
              onClick={() => setShowToken(!showToken)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
            >
              {showToken ? <EyeOff size={15} /> : <Eye size={15} />}
            </button>
          </div>
        </div>

        <div>
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-400 uppercase tracking-wide mb-1.5">
            Username del Bot (opcional)
          </label>
          <div className="relative">
            <span className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 text-sm">@</span>
            <input
              type="text"
              value={botUsername}
              onChange={(e) => setBotUsername(e.target.value)}
              placeholder="mi_cognibot"
              className="w-full border border-gray-200 dark:border-gray-600 rounded-lg pl-7 pr-3 py-2.5 text-sm bg-white dark:bg-gray-800 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-400"
            />
          </div>
        </div>

        {/* Mensajes */}
        {error && (
          <div className="flex items-start gap-2 p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg text-sm text-red-700 dark:text-red-400">
            <XCircle size={15} className="flex-shrink-0 mt-0.5" />
            {error}
          </div>
        )}
        {success && (
          <div className="flex items-start gap-2 p-3 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg text-sm text-green-700 dark:text-green-400">
            <CheckCircle2 size={15} className="flex-shrink-0 mt-0.5" />
            {success}
          </div>
        )}

        <button
          onClick={handleSave}
          disabled={saving || !botToken.trim()}
          className="w-full flex items-center justify-center gap-2 py-2.5 px-4 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-300 dark:disabled:bg-gray-700 text-white font-semibold text-sm rounded-xl transition-all"
        >
          {saving ? (
            <><Loader2 className="animate-spin" size={16} /> Configurando...</>
          ) : (
            <><Bot size={16} /> {status?.configurado ? 'Actualizar Bot' : 'Guardar y Activar Bot'}</>
          )}
        </button>
      </div>

      {/* ── Info del chatbot ── */}
      <div className="p-3 bg-gray-50 dark:bg-gray-800/50 rounded-lg border border-gray-100 dark:border-gray-700">
        <p className="text-xs text-gray-500 dark:text-gray-400">
          <span className="font-semibold">Chatbot:</span> {chatbotNombre}
          {status?.polling_activo && (
            <span className="ml-3 inline-flex items-center gap-1">
              <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
              <span className="text-green-600 dark:text-green-400">En línea</span>
            </span>
          )}
        </p>
      </div>
    </div>
  );
};
