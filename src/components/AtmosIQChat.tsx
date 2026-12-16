
"use client";

import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";

import {
  Activity,
  ArrowUp,
  Bot,
  Check,
  ChevronDown,
  CircleHelp,
  Leaf,
  RotateCcw,
  Sparkles,
  Wind,
  X,
} from "lucide-react";

import {
  generateDemoReply,
  type ChatMessage,
} from "@/components/atmosiq-chat";

const suggestions = [
  {
    label: "Analyse Delhi's air quality",
    icon: Activity,
  },
  {
    label: "Compare Bengaluru and Mumbai",
    icon: Wind,
  },
  {
    label: "Explain PM2.5 levels",
    icon: Leaf,
  },
  {
    label: "How does FireWatch work?",
    icon: CircleHelp,
  },
];

const welcomeMessage: ChatMessage = {
  id: "welcome",
  role: "assistant",
  content:
    "Hello! I'm AtmosIQ Intelligence. I can help you understand India's air quality, investigate pollution patterns and interpret atmospheric forecasts. What would you like to explore?",
};

export default function AtmosIQChat() {
  const [isOpen, setIsOpen] = useState(false);
  const [input, setInput] = useState("");
  const [isTyping, setIsTyping] = useState(false);

  const [messages, setMessages] = useState<ChatMessage[]>([
    welcomeMessage,
  ]);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [messages, isTyping, isOpen]);

  useEffect(() => {
    if (isOpen) {
      const timer = window.setTimeout(() => {
        inputRef.current?.focus();
      }, 250);

      return () => window.clearTimeout(timer);
    }
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setIsOpen(false);
      }
    };

    window.addEventListener("keydown", handleKeyDown);

    return () =>
      window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen]);

  async function sendMessage(text: string) {
    const trimmed = text.trim();

    if (!trimmed || isTyping) return;

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: trimmed,
    };

    setMessages((previous) => [
      ...previous,
      userMessage,
    ]);

    setInput("");
    setIsTyping(true);

    try {
      const response = await generateDemoReply(trimmed);

      const assistantMessage: ChatMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: response,
      };

      setMessages((previous) => [
        ...previous,
        assistantMessage,
      ]);
    } catch {
      setMessages((previous) => [
        ...previous,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content:
            "Something went wrong while preparing the response. Please try again.",
        },
      ]);
    } finally {
      setIsTyping(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendMessage(input);
  }

  function clearConversation() {
    if (isTyping) return;

    setMessages([welcomeMessage]);
    setInput("");
  }

  return (
    <>
      {/* FLOATING ASSISTANT BUTTON */}
      <button
        type="button"
        className={`atmos-chat-launcher ${
          isOpen ? "launcher-active" : ""
        }`}
        onClick={() => setIsOpen((previous) => !previous)}
        aria-label={
          isOpen
            ? "Close AtmosIQ Intelligence"
            : "Open AtmosIQ Intelligence"
        }
        aria-expanded={isOpen}
      >
        {isOpen ? (
          <X size={23} />
        ) : (
          <>
            <Sparkles size={23} />
            <span className="chat-launcher-pulse" />
          </>
        )}

        {!isOpen && (
          <span className="chat-launcher-tooltip">
            Ask AtmosIQ Intelligence
          </span>
        )}
      </button>

      {/* CHAT PANEL */}
      <section
        className={`atmos-chat-panel ${
          isOpen ? "chat-panel-open" : ""
        }`}
        aria-label="AtmosIQ Intelligence chat"
        aria-hidden={!isOpen}
      >
        {/* HEADER */}
        <header className="atmos-chat-header">
          <div className="chat-brand">
            <div className="chat-brand-icon">
              <Wind size={21} />
              <span />
            </div>

            <div className="chat-brand-copy">
              <h3>AtmosIQ Intelligence</h3>
              <div className="chat-status">
                <i />
                Atmospheric assistant
              </div>
            </div>
          </div>

          <div className="chat-header-actions">
            <button
              type="button"
              title="Clear conversation"
              aria-label="Clear conversation"
              onClick={clearConversation}
              disabled={isTyping}
            >
              <RotateCcw size={16} />
            </button>

            <button
              type="button"
              title="Minimize assistant"
              aria-label="Minimize assistant"
              onClick={() => setIsOpen(false)}
            >
              <ChevronDown size={19} />
            </button>
          </div>
        </header>

        {/* DEMO NOTICE */}
        <div className="chat-demo-strip">
          <span>
            <Sparkles size={12} />
            FRONTEND DEMONSTRATION
          </span>
          <span>MOCK RESPONSES</span>
        </div>

        {/* MESSAGES */}
        <div className="atmos-chat-messages">
          <div className="chat-date-divider">
            <span>YOUR ATMOSPHERIC INTELLIGENCE DESK</span>
          </div>

          {messages.map((message) => (
            <div
              key={message.id}
              className={`chat-message-row ${
                message.role === "user"
                  ? "user-message-row"
                  : "assistant-message-row"
              }`}
            >
              {message.role === "assistant" && (
                <div className="chat-avatar">
                  <Bot size={17} />
                </div>
              )}

              <div
                className={`chat-message ${
                  message.role === "user"
                    ? "user-message"
                    : "assistant-message"
                }`}
              >
                {message.role === "assistant" && (
                  <span className="message-author">
                    ATMOSIQ INTELLIGENCE
                  </span>
                )}

                <p>{message.content}</p>
              </div>
            </div>
          ))}

          {messages.length === 1 && (
            <div className="chat-suggestions">
              <span className="suggestions-label">
                <Sparkles size={13} />
                EXPLORE A TOPIC
              </span>

              {suggestions.map(({ label, icon: Icon }) => (
                <button
                  type="button"
                  key={label}
                  className="chat-suggestion"
                  onClick={() => void sendMessage(label)}
                  disabled={isTyping}
                >
                  <Icon size={15} />
                  <span>{label}</span>
                  <ArrowUp size={13} />
                </button>
              ))}
            </div>
          )}

          {isTyping && (
            <div className="chat-message-row assistant-message-row">
              <div className="chat-avatar">
                <Bot size={17} />
              </div>

              <div className="chat-typing">
                <span />
                <span />
                <span />
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* INPUT */}
        <div className="atmos-chat-footer">
          <form
            className="chat-input-form"
            onSubmit={handleSubmit}
          >
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={(event) =>
                setInput(event.target.value)
              }
              placeholder="Ask about the atmosphere..."
              aria-label="Your message"
              disabled={isTyping}
              maxLength={1000}
            />

            <button
              type="submit"
              disabled={!input.trim() || isTyping}
              aria-label="Send message"
            >
              <ArrowUp size={19} />
            </button>
          </form>

          <div className="chat-footer-note">
            <span>
              <Check size={11} />
              Scientific explanations
            </span>
            <span>DEMO MODE</span>
          </div>
        </div>
      </section>
    </>
  );
}
