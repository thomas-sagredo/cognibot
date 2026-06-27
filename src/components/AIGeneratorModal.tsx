import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { Sparkles, Loader2, Bot, X } from 'lucide-react';
import { apiService } from '@/services/api';
import { toast } from 'sonner';

interface AIGeneratorModalProps {
  isOpen: boolean;
  onClose: () => void;
  onGenerate: (nodes: any[], edges: any[]) => void;
}

export const AIGeneratorModal: React.FC<AIGeneratorModalProps> = ({ isOpen, onClose, onGenerate }) => {
  const [prompt, setPrompt] = useState('');
  const [isGenerating, setIsGenerating] = useState(false);

  // Cerrar con Escape
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !isGenerating) onClose();
    };
    if (isOpen) window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [isOpen, isGenerating, onClose]);

  const handleGenerate = async () => {
    if (!prompt.trim()) {
      toast.error('Por favor, describí el chatbot que necesitás.');
      return;
    }
    setIsGenerating(true);
    try {
      const response = await apiService.generateWorkflowWithAI(prompt);
      if (response.workflow && response.workflow.nodes && response.workflow.edges) {
        onGenerate(response.workflow.nodes, response.workflow.edges);
        toast.success('¡Flujo generado con éxito! 🎉');
        setPrompt('');
        onClose();
      } else {
        throw new Error('Formato de flujo inválido recibido de la IA');
      }
    } catch (error: any) {
      toast.error(error.message || 'Error al generar el flujo con IA');
    } finally {
      setIsGenerating(false);
    }
  };

  if (!isOpen) return null;

  return createPortal(
    <div
      className="fixed inset-0 flex items-center justify-center p-4"
      style={{ zIndex: 99999, backgroundColor: 'rgba(0,0,0,0.55)', backdropFilter: 'blur(4px)' }}
      onClick={(e) => { if (e.target === e.currentTarget && !isGenerating) onClose(); }}
    >
      <div
        className="bg-white dark:bg-gray-900 rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden"
        style={{ animation: 'aiModalIn 0.2s ease-out' }}
      >
        {/* Header */}
        <div
          className="flex items-center justify-between px-6 py-4 border-b border-gray-100 dark:border-gray-800"
          style={{ background: 'linear-gradient(135deg, #f5f3ff, #ede9fe)' }}
        >
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl flex items-center justify-center"
              style={{ background: 'linear-gradient(135deg, #7c3aed, #6d28d9)' }}>
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <div>
              <h2 className="text-base font-bold text-gray-900 dark:text-white">
                Generar flujo con IA
              </h2>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                Gemini creará el diagrama completo automáticamente
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            disabled={isGenerating}
            className="p-1.5 rounded-lg text-gray-400 hover:text-gray-700 hover:bg-white transition-all disabled:opacity-40"
          >
            <X size={16} />
          </button>
        </div>

        {/* Body */}
        <div className="px-6 py-5 space-y-4">
          <div>
            <label className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">
              ¿Cómo querés que sea tu chatbot?
            </label>
            <textarea
              className="w-full min-h-[140px] p-3.5 text-sm rounded-xl outline-none dark:bg-gray-800 dark:text-white resize-none transition-colors placeholder-gray-400"
              style={{ border: '2px solid #e5e7eb', lineHeight: 1.6 }}
              onFocus={e => (e.target.style.borderColor = '#7c3aed')}
              onBlur={e => (e.target.style.borderColor = '#e5e7eb')}
              placeholder={`Ejemplos:\n• Un chatbot para una pizzería que muestre el menú, tome el pedido y confirme la dirección.\n• Un bot de soporte que responda preguntas de envíos y devoluciones.\n• Un asistente de turno médico que pida nombre, síntoma y turno disponible.`}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              disabled={isGenerating}
              // eslint-disable-next-line jsx-a11y/no-autofocus
              autoFocus
            />
            <p className="text-xs text-gray-400 mt-1.5">
              Cuanto más detallada sea la descripción, mejor será el flujo generado.
            </p>
          </div>

          {/* Info box */}
          <div className="flex gap-3 p-3.5 rounded-xl text-sm"
            style={{ background: '#faf5ff', border: '1px solid #c4b5fd' }}>
            <Bot className="w-4 h-4 text-purple-600 flex-shrink-0 mt-0.5" />
            <p className="text-purple-800 leading-relaxed">
              El flujo generado <b>reemplazará</b> el diagrama actual. Para conservar el actual, guardalo primero antes de usar esta función.
            </p>
          </div>
        </div>

        {/* Footer */}
        <div className="flex justify-end gap-3 px-6 py-4 bg-gray-50 dark:bg-gray-800/50"
          style={{ borderTop: '1px solid #f3f4f6' }}>
          <button
            onClick={onClose}
            disabled={isGenerating}
            className="px-4 py-2 text-sm font-medium text-gray-600 dark:text-gray-300 bg-white dark:bg-gray-800 rounded-xl hover:bg-gray-50 transition-all disabled:opacity-50"
            style={{ border: '1px solid #e5e7eb' }}
          >
            Cancelar
          </button>
          <button
            onClick={handleGenerate}
            disabled={!prompt.trim() || isGenerating}
            className="flex items-center gap-2 px-5 py-2 text-sm font-semibold text-white rounded-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed active:scale-95"
            style={{
              background: prompt.trim() && !isGenerating
                ? 'linear-gradient(135deg, #7c3aed, #6d28d9)'
                : '#9ca3af',
              boxShadow: prompt.trim() && !isGenerating ? '0 4px 14px rgba(124,58,237,0.4)' : 'none',
            }}
          >
            {isGenerating ? (
              <><Loader2 className="w-4 h-4 animate-spin" /> Generando con Gemini...</>
            ) : (
              <><Sparkles className="w-4 h-4" /> Generar Flujo</>
            )}
          </button>
        </div>
      </div>

      <style>{`
        @keyframes aiModalIn {
          from { opacity: 0; transform: scale(0.95) translateY(-10px); }
          to   { opacity: 1; transform: scale(1)    translateY(0);     }
        }
      `}</style>
    </div>,
    document.body
  );
};

