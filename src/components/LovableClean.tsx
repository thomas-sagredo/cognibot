/**
 * LovableClean — Shell principal de CogniBot con navegación y secciones
 * 
 * Secciones:
 *  - Dashboard: métricas y estadísticas
 *  - Constructor: editor visual de flujos (ReactFlow)
 *  - Conversaciones: bandeja de mensajes Telegram
 *  - Integraciones: configuración del bot de Telegram
 */
import { useState, useEffect } from 'react';
import { Bot, BarChart3, Moon, Sun, Zap, MessageSquare, Settings, LogOut, User, Sparkles } from 'lucide-react';
import { ChatbotFlowBuilder } from './ChatbotFlowBuilder';
import { InboxPanel } from './InboxPanel';
import { useAuth } from '@/hooks/useAuth';
import { TelegramSetupPanel } from './TelegramSetupPanel';
import { PricingPanel } from './PricingPanel';
import { apiService } from '@/services/api';

// ── Dashboard Real con Observabilidad ────────────────────────────────────────
const RealDashboard = () => {
  const [chatbots, setChatbots] = useState<Array<{ id: number; nombre: string }>>([]);
  const [selectedBot, setSelectedBot] = useState<number | null>(null);
  const [analytics, setAnalytics] = useState<{
    sesiones_totales: number;
    sesiones_hoy: number;
    sesiones_completadas: number;
    mensajes_totales: number;
    nodos_mas_transitados: Array<{ node_id: string; label: string; veces: number }>;
    sesiones_por_dia: Array<{ fecha: string; sesiones: number }>;
  } | null>(null);
  const [loadingBots, setLoadingBots] = useState(true);
  const [loadingAnalytics, setLoadingAnalytics] = useState(false);

  useEffect(() => {
    apiService.getChatbots().then((list) => {
      setChatbots(list);
      if (list.length > 0) setSelectedBot(list[0].id);
    }).catch(() => {}).finally(() => setLoadingBots(false));
  }, []);

  useEffect(() => {
    if (!selectedBot) return;
    setLoadingAnalytics(true);
    setAnalytics(null);
    apiService.getAnalytics(selectedBot)
      .then(setAnalytics)
      .catch(() => setAnalytics(null))
      .finally(() => setLoadingAnalytics(false));
  }, [selectedBot]);

  const maxSesiones = analytics?.sesiones_por_dia
    ? Math.max(...analytics.sesiones_por_dia.map(d => d.sesiones), 1)
    : 1;

  const maxNodo = analytics?.nodos_mas_transitados?.[0]?.veces || 1;

  return (
    <div className="p-6 dark:bg-gray-900 min-h-full overflow-y-auto">
      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
              Dashboard de Observabilidad
            </h1>
            <p className="text-sm text-gray-500 dark:text-gray-400 mt-0.5">Métricas en tiempo real de tus chatbots</p>
          </div>
          {/* Selector de bot */}
          {chatbots.length > 1 && (
            <select
              className="text-sm border border-gray-200 dark:border-gray-700 rounded-lg px-3 py-2 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-2 focus:ring-blue-400"
              value={selectedBot ?? ''}
              onChange={e => setSelectedBot(Number(e.target.value))}
            >
              {chatbots.map(b => <option key={b.id} value={b.id}>{b.nombre}</option>)}
            </select>
          )}
        </div>

        {loadingBots ? (
          <div className="flex items-center justify-center h-40 text-gray-400">Cargando chatbots...</div>
        ) : chatbots.length === 0 ? (
          <div className="bg-white dark:bg-gray-800 rounded-xl shadow p-8 text-center border dark:border-gray-700">
            <Bot className="w-14 h-14 text-blue-400 mx-auto mb-4" />
            <h2 className="text-lg font-bold dark:text-white mb-1">Sin chatbots todavía</h2>
            <p className="text-sm text-gray-500 dark:text-gray-400">Creá tu primer chatbot en el Constructor para ver métricas aquí.</p>
          </div>
        ) : (
          <>
            {/* Tarjetas de métricas */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
              {[
                { label: 'Sesiones Totales', value: analytics?.sesiones_totales, icon: '💬', gradient: 'from-blue-500 to-blue-600' },
                { label: 'Sesiones Hoy', value: analytics?.sesiones_hoy, icon: '📅', gradient: 'from-emerald-500 to-emerald-600' },
                { label: 'Completadas', value: analytics?.sesiones_completadas, icon: '✅', gradient: 'from-purple-500 to-purple-600' },
                { label: 'Mensajes', value: analytics?.mensajes_totales, icon: '📨', gradient: 'from-orange-500 to-orange-600' },
              ].map(card => (
                <div key={card.label} className={`bg-gradient-to-br ${card.gradient} p-5 rounded-xl text-white shadow-lg`}>
                  <div className="flex items-center justify-between mb-2">
                    <p className="text-xs font-medium opacity-80">{card.label}</p>
                    <span className="text-xl">{card.icon}</span>
                  </div>
                  {loadingAnalytics ? (
                    <div className="h-8 w-16 bg-white/20 rounded animate-pulse" />
                  ) : (
                    <p className="text-3xl font-extrabold">{card.value ?? '—'}</p>
                  )}
                </div>
              ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Nodos más transitados */}
              <div className="bg-white dark:bg-gray-800 rounded-xl shadow p-5 border dark:border-gray-700">
                <h2 className="text-sm font-bold text-gray-700 dark:text-gray-300 mb-4">🔥 Nodos más visitados</h2>
                {loadingAnalytics ? (
                  <div className="space-y-3">{[...Array(4)].map((_, i) => (
                    <div key={i} className="h-8 bg-gray-100 dark:bg-gray-700 rounded animate-pulse" />
                  ))}</div>
                ) : !analytics?.nodos_mas_transitados?.length ? (
                  <p className="text-sm text-gray-400 text-center py-6">Sin datos todavía. ¡Conectá tu bot de Telegram!</p>
                ) : (
                  <div className="space-y-3">
                    {analytics.nodos_mas_transitados.map((nodo, i) => (
                      <div key={nodo.node_id}>
                        <div className="flex justify-between items-center mb-1">
                          <span className="text-xs font-medium text-gray-700 dark:text-gray-300 truncate max-w-[70%]">
                            {i + 1}. {nodo.label}
                          </span>
                          <span className="text-xs font-bold text-purple-600 dark:text-purple-400">{nodo.veces}x</span>
                        </div>
                        <div className="h-2 bg-gray-100 dark:bg-gray-700 rounded-full overflow-hidden">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-blue-500 to-purple-500 transition-all duration-700"
                            style={{ width: `${Math.round((nodo.veces / maxNodo) * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Gráfico de sesiones por día */}
              <div className="bg-white dark:bg-gray-800 rounded-xl shadow p-5 border dark:border-gray-700">
                <h2 className="text-sm font-bold text-gray-700 dark:text-gray-300 mb-4">📈 Sesiones — últimos 7 días</h2>
                {loadingAnalytics ? (
                  <div className="flex items-end gap-2 h-28">{[...Array(7)].map((_, i) => (
                    <div key={i} className="flex-1 bg-gray-100 dark:bg-gray-700 rounded animate-pulse" style={{ height: `${30 + Math.random() * 70}%` }} />
                  ))}</div>
                ) : !analytics?.sesiones_por_dia?.length ? (
                  <p className="text-sm text-gray-400 text-center py-6">Sin datos todavía.</p>
                ) : (
                  <div className="flex items-end gap-2 h-28">
                    {analytics.sesiones_por_dia.map((d) => (
                      <div key={d.fecha} className="flex-1 flex flex-col items-center gap-1">
                        <span className="text-[9px] font-bold text-blue-600 dark:text-blue-400">{d.sesiones || ''}</span>
                        <div
                          className="w-full rounded-t bg-gradient-to-t from-blue-500 to-purple-500 transition-all duration-700 min-h-[4px]"
                          style={{ height: `${Math.max(4, Math.round((d.sesiones / maxSesiones) * 96))}px` }}
                          title={`${d.fecha}: ${d.sesiones} sesiones`}
                        />
                        <span className="text-[9px] text-gray-400">{d.fecha}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
};


const SimpleBuilder = () => (
  <div className="p-0 h-full">
    <ChatbotFlowBuilder />
  </div>
);

// ── Panel de Integraciones con Telegram ───────────────────────────────────────
const IntegrationsPanel = () => {
  const [chatbots, setChatbots] = useState<{ id: number; nombre: string }[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiService.getChatbots().then((list) => {
      setChatbots(list);
      if (list.length > 0) setSelected(list[0].id);
    }).catch(() => {}).finally(() => setLoading(false));
  }, []);

  const selectedBot = chatbots.find((c) => c.id === selected);

  return (
    <div className="p-8 dark:bg-gray-900 min-h-full">
      <h1 className="text-3xl font-bold mb-2 bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
        Integraciones
      </h1>
      <p className="text-gray-500 dark:text-gray-400 text-sm mb-6">
        Conectá tus chatbots con Telegram
      </p>

      {loading ? (
        <div className="flex items-center justify-center h-40 text-gray-400">Cargando...</div>
      ) : chatbots.length === 0 ? (
        <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-8 border dark:border-gray-700 text-center">
          <Bot className="w-16 h-16 text-blue-400 mx-auto mb-4" />
          <h2 className="text-xl font-semibold mb-2 dark:text-white">Sin chatbots</h2>
          <p className="text-gray-500 dark:text-gray-400 text-sm">
            Primero creá un chatbot en el Constructor, luego volvé aquí para conectarlo con Telegram.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Lista de chatbots */}
          <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg border dark:border-gray-700 overflow-hidden">
            <div className="p-4 border-b dark:border-gray-700">
              <h2 className="text-sm font-bold text-gray-700 dark:text-gray-300">Tus chatbots</h2>
            </div>
            <div className="divide-y dark:divide-gray-700">
              {chatbots.map((cb) => (
                <button
                  key={cb.id}
                  onClick={() => setSelected(cb.id)}
                  className={`w-full flex items-center gap-3 px-4 py-3 text-left transition-all
                    ${selected === cb.id
                      ? 'bg-blue-50 dark:bg-blue-900/30 border-l-4 border-l-blue-500'
                      : 'hover:bg-gray-50 dark:hover:bg-gray-700/50 border-l-4 border-l-transparent'}`}
                >
                  <div className="w-8 h-8 rounded-lg bg-blue-100 dark:bg-blue-900/50 flex items-center justify-center">
                    <Bot size={16} className="text-blue-600 dark:text-blue-400" />
                  </div>
                  <span className="text-sm font-medium text-gray-800 dark:text-gray-200 truncate">
                    {cb.nombre}
                  </span>
                </button>
              ))}
            </div>
          </div>

          {/* Panel de configuración */}
          <div className="lg:col-span-2 bg-white dark:bg-gray-800 rounded-xl shadow-lg border dark:border-gray-700 p-6">
            {selectedBot && (
              <>
                <div className="flex items-center gap-3 mb-6 pb-4 border-b dark:border-gray-700">
                  <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center">
                    <Bot size={18} className="text-white" />
                  </div>
                  <div>
                    <h2 className="text-base font-bold text-gray-900 dark:text-white">
                      {selectedBot.nombre}
                    </h2>
                    <p className="text-xs text-gray-500 dark:text-gray-400">
                      Configuración de Telegram
                    </p>
                  </div>
                </div>
                <TelegramSetupPanel
                  chatbotId={selectedBot.id}
                  chatbotNombre={selectedBot.nombre}
                />
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

// ── Componente principal ──────────────────────────────────────────────────────
const LovableClean = () => {
  const [currentView, setCurrentView] = useState<'dashboard' | 'builder' | 'conversations' | 'integrations' | 'pricing'>('dashboard');
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('cognibot-dark') === 'true');
  const { user, logout } = useAuth();

  useEffect(() => {
    if (darkMode) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
    localStorage.setItem('cognibot-dark', String(darkMode));
  }, [darkMode]);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!user || !token) {
      window.location.href = '/login.html';
    }
  }, [user]);

  const handleLogout = () => {
    logout();
    window.location.href = '/login.html';
  };

  const navItems = [
    { id: 'dashboard' as const, icon: BarChart3, label: 'Dashboard' },
    { id: 'builder' as const, icon: Zap, label: 'Constructor' },
    { id: 'conversations' as const, icon: MessageSquare, label: 'Conversaciones' },
    { id: 'integrations' as const, icon: Settings, label: 'Integraciones' },
    { id: 'pricing' as const, icon: Sparkles, label: 'Planes' },
  ];

  return (
    <div className="flex flex-col h-screen bg-gray-50 dark:bg-gray-950 transition-colors duration-200">

      {/* ── HEADER ───────────────────────────────────────────────────────────── */}
      <header className="flex-shrink-0 border-b bg-white dark:bg-gray-900 dark:border-gray-800 shadow-sm z-50 transition-colors duration-200">
        <div className="container mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            {/* Logo */}
            <div className="flex items-center space-x-4">
              <div className="bg-gradient-to-r from-blue-500 to-purple-500 rounded-xl p-2">
                <Bot className="w-6 h-6 text-white" />
              </div>
              <h1 className="text-2xl font-bold bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
                CogniBot
              </h1>
            </div>

            {/* Acciones */}
            <div className="flex items-center space-x-3">
              {user && (
                <div className="flex items-center gap-2 px-3 py-1.5 bg-gray-100 dark:bg-gray-800 rounded-lg">
                  <User className="w-4 h-4 text-gray-500 dark:text-gray-400" />
                  <span className="text-sm font-medium text-gray-700 dark:text-gray-300">{user.nombre}</span>
                  <span className="text-xs px-1.5 py-0.5 bg-blue-100 dark:bg-blue-900/50 text-blue-700 dark:text-blue-300 rounded-full font-medium capitalize">
                    {user.plan}
                  </span>
                </div>
              )}

              <button
                onClick={() => setDarkMode(!darkMode)}
                className="p-2 rounded-lg text-gray-500 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 transition-all"
                title={darkMode ? 'Modo claro' : 'Modo oscuro'}
              >
                {darkMode
                  ? <Sun className="w-5 h-5 text-yellow-400" />
                  : <Moon className="w-5 h-5" />
                }
              </button>

              <button
                onClick={handleLogout}
                className="flex items-center gap-2 px-3 py-2 text-sm text-gray-600 dark:text-gray-400 hover:text-red-600 dark:hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 rounded-lg transition-all"
                title="Cerrar sesión"
              >
                <LogOut className="w-4 h-4" />
                <span className="hidden sm:block">Salir</span>
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* ── NAV ──────────────────────────────────────────────────────────────── */}
      <nav className="flex-shrink-0 border-b bg-white dark:bg-gray-900 dark:border-gray-800 transition-colors duration-200">
        <div className="container mx-auto px-6">
          <div className="flex space-x-1">
            {navItems.map(({ id, icon: Icon, label }) => (
              <button
                key={id}
                onClick={() => setCurrentView(id)}
                className={`relative flex items-center space-x-2 px-4 py-3 text-sm font-medium transition-all ${
                  currentView === id
                    ? 'text-blue-600 dark:text-blue-400'
                    : 'text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-200'
                }`}
              >
                {currentView === id && (
                  <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-gradient-to-r from-blue-500 to-purple-500" />
                )}
                <Icon className="w-4 h-4" />
                <span>{label}</span>
              </button>
            ))}
          </div>
        </div>
      </nav>

      {/* ── CONTENIDO PRINCIPAL ───────────────────────────────────────────────── */}
      <main className="flex-1 overflow-auto h-full">
        {currentView === 'dashboard' && <RealDashboard />}
        {currentView === 'builder' && <SimpleBuilder />}
        {currentView === 'conversations' && <InboxPanel />}
        {currentView === 'integrations' && <IntegrationsPanel />}
        {currentView === 'pricing' && <PricingPanel />}
      </main>
    </div>
  );
};

export default LovableClean;
