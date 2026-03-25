import ReactMarkdown from "react-markdown";
import { ChatMessage } from "@/types/chat";
import { DashboardCard } from "./DashboardCard";
import { Bot, User } from "lucide-react";

interface MessageBubbleProps {
  message: ChatMessage;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === "user";

  return (
    <div className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}>
      {!isUser && (
        <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center shrink-0 mt-1">
          <Bot className="h-4 w-4 text-primary-foreground" />
        </div>
      )}

      <div className={`max-w-[75%] min-w-0 ${isUser ? "order-first" : ""}`}>
        {!isUser && (
          <span className="text-xs font-medium text-muted-foreground mb-1 block">RedMind</span>
        )}

        <div
          className={`rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
            isUser
              ? "bg-chat-user text-chat-user-fg rounded-br-md"
              : "bg-chat-assistant text-chat-assistant-fg border rounded-bl-md shadow-sm"
          }`}
        >
          {isUser ? (
            <p>{message.content}</p>
          ) : (
            <div className="prose-chat">
              <ReactMarkdown>{message.content}</ReactMarkdown>
            </div>
          )}
        </div>

        {message.dashboard && <DashboardCard dashboard={message.dashboard} />}

        <p className={`text-[10px] text-muted-foreground mt-1 ${isUser ? "text-right" : "text-left"}`}>
          {message.timestamp.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
        </p>
      </div>

      {isUser && (
        <div className="w-8 h-8 rounded-full bg-foreground/10 flex items-center justify-center shrink-0 mt-1">
          <User className="h-4 w-4 text-foreground" />
        </div>
      )}
    </div>
  );
}
