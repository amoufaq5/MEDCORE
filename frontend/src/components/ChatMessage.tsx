import { useState } from "react";
import ConfidenceBar from "./ConfidenceBar";
import EscalationAlert from "./EscalationAlert";
import type { ChatMessage as ChatMessageType } from "../types";

interface Props {
  message: ChatMessageType;
}

const DOMAIN_COLORS: Record<string, string> = {
  clinical: "bg-blue-100 text-blue-800",
  pharmacology: "bg-purple-100 text-purple-800",
  radiology: "bg-teal-100 text-teal-800",
  pharma_qa: "bg-amber-100 text-amber-800",
  general: "bg-gray-100 text-gray-800",
};

export default function ChatMessage({ message }: Props) {
  const [showCot, setShowCot] = useState(false);
  const isUser = message.role === "user";
  const resp = message.response;

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"} mb-4`}>
      <div
        className={`max-w-[75%] rounded-2xl px-4 py-3 ${
          isUser ? "bg-[#2E86C1] text-white" : "bg-white shadow border border-gray-100"
        }`}
      >
        <p className={`text-sm whitespace-pre-wrap ${isUser ? "text-white" : "text-gray-800"}`}>
          {message.content}
        </p>

        {resp && !isUser && (
          <div className="mt-2 space-y-2">
            {resp.escalation_triggered && resp.escalation_message && (
              <EscalationAlert message={resp.escalation_message} type={resp.escalation_type} />
            )}

            <div className="flex items-center gap-2 flex-wrap">
              <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${DOMAIN_COLORS[resp.domain] || DOMAIN_COLORS.general}`}>
                {resp.domain}
              </span>
              <span className="text-xs text-gray-400">{resp.processing_time_ms}ms</span>
            </div>

            <ConfidenceBar confidence={resp.confidence} level={resp.confidence_level} />

            {resp.chain_of_thought && (
              <div>
                <button
                  onClick={() => setShowCot(!showCot)}
                  className="text-xs text-[#2E86C1] hover:underline"
                >
                  {showCot ? "Hide reasoning" : "Show reasoning"}
                </button>
                {showCot && (
                  <pre className="mt-1 text-xs bg-gray-50 p-2 rounded text-gray-600 overflow-x-auto whitespace-pre-wrap">
                    {resp.chain_of_thought}
                  </pre>
                )}
              </div>
            )}

            {resp.sources.length > 0 && (
              <div className="text-xs text-gray-400">
                Sources: {resp.sources.join(", ")}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
