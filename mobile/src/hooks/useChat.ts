import { create } from "zustand";
import { sendQuery } from "../api/client";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  confidence?: number;
  confidenceLevel?: string;
  domain?: string;
  escalationTriggered?: boolean;
  escalationMessage?: string;
}

interface ChatState {
  messages: Message[];
  sessionId: string;
  isLoading: boolean;
  send: (query: string, userType?: string) => Promise<void>;
  reset: () => void;
}

function uid(): string {
  return Math.random().toString(36).substring(2) + Date.now().toString(36);
}

export const useChat = create<ChatState>((set, get) => ({
  messages: [],
  sessionId: uid(),
  isLoading: false,

  send: async (query: string, userType = "patient") => {
    const { sessionId, messages } = get();
    const userMsg: Message = { id: uid(), role: "user", content: query };
    set({ messages: [...messages, userMsg], isLoading: true });

    try {
      const resp = await sendQuery({ query, session_id: sessionId, user_type: userType, include_cot: true });
      const aiMsg: Message = {
        id: resp.response_id,
        role: "assistant",
        content: resp.response_text,
        confidence: resp.confidence,
        confidenceLevel: resp.confidence_level,
        domain: resp.domain,
        escalationTriggered: resp.escalation_triggered,
        escalationMessage: resp.escalation_message,
      };
      set((s) => ({ messages: [...s.messages, aiMsg], isLoading: false }));
    } catch {
      set({ isLoading: false });
    }
  },

  reset: () => set({ messages: [], sessionId: uid() }),
}));
