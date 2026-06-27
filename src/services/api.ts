// services/api.ts — CogniBot API Service
import { UserProfile, Chatbot, Variable } from '@/types/chatbot';

const inferredHost = typeof window !== 'undefined' ? window.location.hostname : 'localhost';
const API_BASE_URL =
  (import.meta.env?.VITE_API_BASE_URL as string | undefined) ||
  `http://${inferredHost}:8000`;

class ApiService {
  private async getAuthHeaders() {
    const token = localStorage.getItem('token');
    if (!token) throw new Error('No authentication token found');
    return {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    };
  }

  private async handleResponse(response: Response) {
    if (!response.ok) {
      if (response.status === 401) {
        localStorage.removeItem('token');
        localStorage.removeItem('auth-storage');
        window.location.href = '/login.html';
        throw new Error('Sesión expirada. Por favor inicia sesión nuevamente.');
      }
      const errorData = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(errorData.detail || `HTTP error! status: ${response.status}`);
    }
    return response.json();
  }

  // ── Auth ──────────────────────────────────────────────────────────────────

  async getProfile(): Promise<UserProfile> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/user/profile`, { headers: await this.getAuthHeaders() })
    );
  }

  async upgradePlan(planId: number): Promise<{ mensaje: string }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/user/upgrade`, {
        method: 'POST',
        headers: await this.getAuthHeaders(),
        body: JSON.stringify({ plan_id: planId })
      })
    );
  }

  // ── IA Generativa ─────────────────────────────────────────────────────────

  async generateWorkflowWithAI(prompt: string): Promise<{ mensaje: string; workflow: any }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/ai/generate_workflow`, {
        method: 'POST',
        headers: await this.getAuthHeaders(),
        body: JSON.stringify({ prompt })
      })
    );
  }

  // ── Analytics (Observabilidad) ────────────────────────────────────────────

  async getAnalytics(chatbotId: number): Promise<{
    sesiones_totales: number;
    sesiones_hoy: number;
    sesiones_completadas: number;
    mensajes_totales: number;
    nodos_mas_transitados: Array<{ node_id: string; label: string; veces: number }>;
    sesiones_por_dia: Array<{ fecha: string; sesiones: number }>;
  }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/analytics/${chatbotId}`, {
        headers: await this.getAuthHeaders()
      })
    );
  }

  // ── Chatbots ──────────────────────────────────────────────────────────────


  async getChatbots(): Promise<Chatbot[]> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/chatbots`, { headers: await this.getAuthHeaders() })
    );
  }

  async getChatbot(id: number): Promise<Chatbot> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/chatbots/${id}`, { headers: await this.getAuthHeaders() })
    );
  }

  async saveChatbot(data: {
    nombre: string;
    descripcion?: string;
    configuracion: {
      nodes: unknown[];
      edges: unknown[];
      variables?: Variable[];
      settings: { nombre: string; descripcion?: string };
    };
  }): Promise<{ id: number; mensaje: string }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/chatbots`, {
        method: 'POST',
        headers: await this.getAuthHeaders(),
        body: JSON.stringify(data),
      })
    );
  }

  async updateChatbot(
    id: number,
    data: {
      nombre?: string;
      descripcion?: string;
      configuracion?: {
        nodes: unknown[];
        edges: unknown[];
        variables?: Variable[];
        settings: { nombre: string; descripcion?: string };
      };
    }
  ): Promise<{ mensaje: string }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/chatbots/${id}`, {
        method: 'PUT',
        headers: await this.getAuthHeaders(),
        body: JSON.stringify(data),
      })
    );
  }

  async deleteChatbot(id: number): Promise<{ mensaje: string }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/chatbots/${id}`, {
        method: 'DELETE',
        headers: await this.getAuthHeaders(),
      })
    );
  }

  // ── Variables ─────────────────────────────────────────────────────────────

  async getVariables(): Promise<{ variables: Variable[]; actualizado_en: string | null }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/variables`, { headers: await this.getAuthHeaders() })
    );
  }

  async saveVariables(variables: Variable[]): Promise<{ mensaje: string }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/variables`, {
        method: 'PUT',
        headers: await this.getAuthHeaders(),
        body: JSON.stringify({ variables }),
      })
    );
  }

  // ── Telegram Integration ──────────────────────────────────────────────────

  async setupTelegramIntegration(
    chatbotId: number,
    data: { bot_token: string; bot_username?: string }
  ): Promise<{ mensaje: string; chatbot_id: number; polling_activo: boolean }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/telegram/setup/${chatbotId}`, {
        method: 'POST',
        headers: await this.getAuthHeaders(),
        body: JSON.stringify(data),
      })
    );
  }

  async getTelegramStatus(chatbotId: number): Promise<{
    configurado: boolean;
    activo?: boolean;
    polling_activo?: boolean;
    bot_username?: string;
    creado_en?: string;
    mensaje?: string;
  }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/telegram/status/${chatbotId}`, {
        headers: await this.getAuthHeaders(),
      })
    );
  }

  async getTelegramIntegration(chatbotId: number): Promise<{
    configurado: boolean;
    activo?: boolean;
    polling_activo?: boolean;
    bot_username?: string;
  }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/telegram/integration/${chatbotId}`, {
        headers: await this.getAuthHeaders(),
      })
    );
  }

  async stopTelegramBot(chatbotId: number): Promise<{ detenido: boolean }> {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/telegram/stop/${chatbotId}`, {
        method: 'POST',
        headers: await this.getAuthHeaders(),
      })
    );
  }

  // ── Conversaciones ────────────────────────────────────────────────────────

  async getConversations(chatbotId: number): Promise<
    {
      id: number;
      user_identifier: string;
      user_name: string;
      platform: string;
      estado: string;
      message_count: number;
      iniciado_en: string;
      actualizado_en: string;
    }[]
  > {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/conversations/${chatbotId}`, {
        headers: await this.getAuthHeaders(),
      })
    );
  }

  async getConversationMessages(conversationId: number): Promise<
    {
      id: number;
      sender_type: string;
      content_type: string;
      content: string;
      node_id?: string;
      enviado_en: string;
    }[]
  > {
    return this.handleResponse(
      await fetch(`${API_BASE_URL}/api/conversations/${conversationId}/messages`, {
        headers: await this.getAuthHeaders(),
      })
    );
  }
}

export const apiService = new ApiService();