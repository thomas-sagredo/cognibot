import React, { useState } from 'react';
import { Check, Loader2, Sparkles, Zap, Shield } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { apiService } from '@/services/api';
import { toast } from 'sonner';

const PLANES = [
  {
    id: 1,
    nombre: 'Free',
    precio: '$0',
    descripcion: 'Para probar y aprender',
    caracteristicas: [
      'Hasta 3 chatbots',
      '15 nodos por flujo',
      'Soporte comunitario'
    ],
    color: 'bg-gray-100 dark:bg-gray-800',
    icon: <Sparkles className="w-6 h-6 text-gray-500" />
  },
  {
    id: 2,
    nombre: 'Premium',
    precio: '$99',
    descripcion: 'Para negocios en crecimiento',
    caracteristicas: [
      'Hasta 10 chatbots',
      '50 nodos por flujo',
      'Exportar a PDF',
      'Soporte prioritario'
    ],
    color: 'bg-blue-50 dark:bg-blue-900/20 border-blue-200 dark:border-blue-800',
    icon: <Zap className="w-6 h-6 text-blue-500" />,
    destacado: true
  },
  {
    id: 3,
    nombre: 'Enterprise',
    precio: '$299',
    descripcion: 'Para agencias y grandes empresas',
    caracteristicas: [
      'Hasta 100 chatbots',
      '200 nodos por flujo',
      'Dominio personalizado',
      'API Access'
    ],
    color: 'bg-purple-50 dark:bg-purple-900/20 border-purple-200 dark:border-purple-800',
    icon: <Shield className="w-6 h-6 text-purple-500" />
  }
];

export const PricingPanel: React.FC = () => {
  const { user, refetchUser } = useAuth();
  const [loadingPlan, setLoadingPlan] = useState<number | null>(null);

  const handleUpgrade = async (planId: number, nombre: string) => {
    setLoadingPlan(planId);
    try {
      await apiService.upgradePlan(planId);
      toast.success(`¡Felicidades! Has actualizado al plan ${nombre}`);
      if (refetchUser) {
        await refetchUser();
      } else {
        // Fallback reload if refetchUser isn't available
        setTimeout(() => window.location.reload(), 1500);
      }
    } catch (error: any) {
      toast.error(`Error al actualizar el plan: ${error.message}`);
    } finally {
      setLoadingPlan(null);
    }
  };

  if (!user) return <div className="p-8 text-center"><Loader2 className="w-8 h-8 animate-spin mx-auto text-blue-500" /></div>;

  const currentPlanName = user.plan?.toLowerCase() || 'free';

  return (
    <div className="p-8 dark:bg-gray-900 min-h-full">
      <div className="max-w-5xl mx-auto">
        <div className="text-center mb-12">
          <h1 className="text-3xl font-bold mb-4 bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
            Planes y Suscripciones
          </h1>
          <p className="text-gray-600 dark:text-gray-400 max-w-2xl mx-auto">
            Actualiza tu plan para desbloquear más chatbots, flujos más complejos y características exclusivas.
            Actualmente estás en el plan <span className="font-bold text-blue-600 dark:text-blue-400 capitalize">{currentPlanName}</span>.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          {PLANES.map((plan) => {
            const isCurrentPlan = currentPlanName === plan.nombre.toLowerCase();

            return (
              <div 
                key={plan.id}
                className={`rounded-2xl p-6 relative flex flex-col ${plan.color} ${plan.destacado ? 'border-2 shadow-xl scale-105 z-10' : 'border border-gray-200 dark:border-gray-800 shadow-sm'}`}
              >
                {plan.destacado && (
                  <span className="absolute -top-3 left-1/2 -translate-x-1/2 bg-blue-500 text-white text-xs font-bold px-3 py-1 rounded-full">
                    MÁS POPULAR
                  </span>
                )}
                
                <div className="flex items-center gap-3 mb-4">
                  {plan.icon}
                  <h3 className="text-xl font-bold dark:text-white">{plan.nombre}</h3>
                </div>
                
                <p className="text-sm text-gray-500 dark:text-gray-400 mb-6 min-h-[40px]">
                  {plan.descripcion}
                </p>
                
                <div className="mb-6">
                  <span className="text-4xl font-extrabold dark:text-white">{plan.precio}</span>
                  <span className="text-gray-500 dark:text-gray-400">/mes</span>
                </div>
                
                <ul className="space-y-3 mb-8 flex-1">
                  {plan.caracteristicas.map((caracteristica, index) => (
                    <li key={index} className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
                      <Check className="w-4 h-4 text-green-500 flex-shrink-0" />
                      <span>{caracteristica}</span>
                    </li>
                  ))}
                </ul>
                
                <button
                  onClick={() => handleUpgrade(plan.id, plan.nombre)}
                  disabled={isCurrentPlan || loadingPlan !== null}
                  className={`w-full py-3 px-4 rounded-xl font-semibold transition-all flex items-center justify-center gap-2
                    ${isCurrentPlan 
                      ? 'bg-green-500 text-white cursor-default' 
                      : plan.destacado 
                        ? 'bg-blue-600 hover:bg-blue-700 text-white shadow-md' 
                        : 'bg-white dark:bg-gray-800 border-2 border-gray-200 dark:border-gray-700 hover:border-blue-500 dark:text-white'
                    } disabled:opacity-50`}
                >
                  {loadingPlan === plan.id ? (
                    <><Loader2 className="w-5 h-5 animate-spin" /> Procesando...</>
                  ) : isCurrentPlan ? (
                    <><Check className="w-5 h-5" /> Tu Plan Actual</>
                  ) : (
                    'Actualizar Plan'
                  )}
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
