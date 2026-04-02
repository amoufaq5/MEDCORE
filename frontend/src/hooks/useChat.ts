import { create } from "zustand";
import { v4 as uuid } from "uuid";
import { sendQuery } from "../api/client";
import type { ChatMessage, QueryResponse } from "../types";

interface ChatState {
  messages: ChatMessage[];
  sessionId: string;
  isLoading: boolean;
  error: string | null;
  patientId: string | null;
  setPatientId: (id: string | null) => void;
  send: (query: string, userType?: string) => Promise<void>;
  reset: () => void;
}

// Generate a simple UUID without external dependency
function simpleUuid(): string {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export const useChat = create<ChatState>((set, get) => ({
  messages: [],
  sessionId: simpleUuid(),
  isLoading: false,
  error: null,
  patientId: null,

  setPatientId: (id) => set({ patientId: id }),

  send: async (query: string, userType = "patient") => {
    const { sessionId, patientId, messages } = get();
    const userMsg: ChatMessage = {
      id: simpleUuid(),
      role: "user",
      content: query,
      timestamp: new Date(),
    };
    set({ messages: [...messages, userMsg], isLoading: true, error: null });

    try {
      const response = await sendQuery({
        query,
        session_id: sessionId,
        user_type: userType,
        patient_id: patientId || undefined,
        include_cot: true,
      });

      const aiMsg: ChatMessage = {
        id: response.response_id,
        role: "assistant",
        content: response.response_text,
        response,
        timestamp: new Date(),
      };
      set((s) => ({ messages: [...s.messages, aiMsg], isLoading: false }));
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Failed to send query";
      set({ isLoading: false, error: message });
    }
  },

  reset: () => set({ messages: [], sessionId: simpleUuid(), error: null }),
}));
