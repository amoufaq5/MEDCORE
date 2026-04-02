import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useChat } from "../hooks/useChat";
import ChatMessageComponent from "../components/ChatMessage";

export default function Chat() {
  const [input, setInput] = useState("");
  const { messages, isLoading, error, send, reset } = useChat();
  const bottomRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const userType = localStorage.getItem("user_type") || "patient";

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async () => {
    const trimmed = input.trim();
    if (!trimmed || isLoading) return;
    setInput("");
    await send(trimmed, userType);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="h-screen flex flex-col">
      {/* Header */}
      <div className="bg-white border-b px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <button onClick={() => navigate("/")} className="text-[#1B4F72] hover:underline text-sm">&larr; Home</button>
          <h1 className="font-semibold text-[#1B4F72]">Medical Assistant</h1>
        </div>
        <button onClick={reset} className="text-sm text-gray-500 hover:text-gray-700">New Chat</button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6">
        {messages.length === 0 && (
          <div className="text-center text-gray-400 mt-20">
            <p className="text-lg font-medium">How can I help you today?</p>
            <p className="text-sm mt-2">Ask about symptoms, medications, drug interactions, or medical conditions.</p>
          </div>
        )}
        {messages.map((msg) => (
          <ChatMessageComponent key={msg.id} message={msg} />
        ))}
        {isLoading && (
          <div className="flex justify-start mb-4">
            <div className="bg-white shadow border border-gray-100 rounded-2xl px-4 py-3">
              <div className="flex gap-1">
                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: "0.1s" }} />
                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: "0.2s" }} />
              </div>
            </div>
          </div>
        )}
        {error && <div className="text-center text-[#C0392B] text-sm my-2">{error}</div>}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="bg-white border-t px-4 py-3">
        <div className="max-w-3xl mx-auto flex gap-2">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a medical question..."
            rows={1}
            className="flex-1 border rounded-xl px-4 py-2.5 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-[#2E86C1]"
          />
          <button
            onClick={handleSend}
            disabled={isLoading || !input.trim()}
            className="bg-[#1B4F72] text-white px-5 py-2.5 rounded-xl font-medium hover:bg-[#154360] disabled:opacity-50 text-sm"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}
