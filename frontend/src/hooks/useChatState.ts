import { useState, useCallback, useRef, useEffect } from "react";
import { Conversation, ChatMessage } from "@/types/chat";

const STREAM_URL = "http://localhost:8000/chat/stream";
const CHAT_URL   = "http://localhost:8000/chat";
const createId   = () => Math.random().toString(36).slice(2, 10);

export function useChatState() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId,      setActiveId]      = useState<string | null>(null);
  const [isTyping,      setIsTyping]      = useState(false);

  const conversationsRef = useRef(conversations);
  useEffect(() => {
    conversationsRef.current = conversations;
  }, [conversations]);

  const activeConversation =
    conversations.find((c) => c.id === activeId) ?? null;

  const createConversation = useCallback(() => {
    const current = conversationsRef.current.find((c) => c.id === activeId);
    if (current && current.messages.length === 0) {
      return current.id; // already on a fresh chat, do nothing
  }
    const conv: Conversation = {
      id: createId(),
      title: "New Chat",
      messages: [],
      createdAt: new Date(),
      updatedAt: new Date(),
    };
    setConversations((prev) => [conv, ...prev]);
    setActiveId(conv.id);
    return conv.id;
  }, [activeId]);

  const selectConversation = useCallback((id: string) => {
    setActiveId(id);
  }, []);

  const updateTitle = useCallback((convId: string, content: string) => {
    const title = content.length > 40 ? content.slice(0, 40) + "…" : content;
    setConversations((prev) =>
      prev.map((c) => (c.id === convId ? { ...c, title } : c))// on utilise map car elle retourne un nouveau tableau on modifie jamais le tableau original
    );
  }, []);

  const sendMessage = useCallback(
    async (content: string) => {
      if (!content.trim()) return;

      let currentId = activeId;
      if (!currentId) {
        currentId = createConversation();
      }

      const userMessage: ChatMessage = {
        id: createId(),
        role: "user",
        content,
        timestamp: new Date(),
      };

      // Build history from ref (avoids stale closure)
      const currentConv = conversationsRef.current.find(
        (c) => c.id === currentId
      );
      const isFirstMessage = (currentConv?.messages ?? []).length === 0;
      const historyMessages = (currentConv?.messages ?? []).map((m) => ({
        role: m.role,
        content: m.content,
      }));
      const fullMessages = [...historyMessages, { role: "user", content }];

      // Show user message immediately
      setConversations((prev) =>
        prev.map((conv) =>
          conv.id === currentId
            ? { ...conv, messages: [...conv.messages, userMessage], updatedAt: new Date() }
            : conv
        )
      );

      if (isFirstMessage) updateTitle(currentId, content);

      setIsTyping(true);

      const botMessageId = createId();

      // ── Helper: safely fill the bot bubble (update if exists, append if not) ──
      const fillBotMessage = (prev: Conversation[], reply: string): Conversation[] =>
        prev.map((conv) =>
          conv.id !== currentId
            ? conv
            : {
                ...conv,
                updatedAt: new Date(),
                messages: conv.messages.some((m) => m.id === botMessageId)
                  ? conv.messages.map((m) =>
                      m.id === botMessageId ? { ...m, content: reply } : m
                    )
                  : [
                      ...conv.messages,
                      {
                        id: botMessageId,
                        role: "assistant" as const,
                        content: reply,
                        timestamp: new Date(),
                      },
                    ],
              }
        );

      // ── Try streaming ─────────────────────────────────────────────────────────
      let streamSucceeded = false;

      try {
        const res = await fetch(STREAM_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ messages: fullMessages }),
        });

        if (!res.ok || !res.body) throw new Error("Stream not available");

        const reader  = res.body.getReader();
        const decoder = new TextDecoder();
        let fullReply  = "";
        let bubbleAdded = false; // track whether we've inserted the bot bubble yet

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          const chunk = decoder.decode(value, { stream: true });
          const lines = chunk.split("\n").filter((l) => l.startsWith("data: "));

          for (const line of lines) {
            const data = line.replace("data: ", "").trim();
            if (data === "[DONE]") break;

            try {
              const parsed = JSON.parse(data);
              if (parsed.error) throw new Error(parsed.error);

              if (parsed.token) {
                streamSucceeded = true;

                // Add the bot bubble on the FIRST real token only
                if (!bubbleAdded) {
                  bubbleAdded = true;
                  setIsTyping(false); // dots off — real content is arriving
                  setConversations((prev) =>
                    prev.map((conv) =>
                      conv.id === currentId
                        ? {
                            ...conv,
                            messages: [
                              ...conv.messages,
                              {
                                id: botMessageId,
                                role: "assistant" as const,
                                content: parsed.token,
                                timestamp: new Date(),
                              },
                            ],
                            updatedAt: new Date(),
                          }
                        : conv
                    )
                  );
                  fullReply = parsed.token;
                } else {
                  // Subsequent tokens — just update the existing bubble
                  fullReply += parsed.token;
                  setConversations((prev) =>
                    prev.map((conv) =>
                      conv.id === currentId
                        ? {
                            ...conv,
                            messages: conv.messages.map((m) =>
                              m.id === botMessageId
                                ? { ...m, content: fullReply }
                                : m
                            ),
                          }
                        : conv
                    )
                  );
                }
              }
            } catch {
              // malformed chunk — skip
            }
          }
        }

        // Safety net
        setIsTyping(false);

      } catch (streamError) {
        console.warn("Streaming failed, falling back:", streamError);
      }

      // ── Fallback to regular POST if streaming produced nothing ────────────────
      if (!streamSucceeded) {
        setIsTyping(true);

        try {
          const res = await fetch(CHAT_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ messages: fullMessages }),
          });

          if (!res.ok) {
            const errText = await res.text();
            throw new Error(`Backend error: ${errText}`);
          }

          const data = await res.json();

          // fillBotMessage safely appends — no empty bubble was added this path
          setConversations((prev) => fillBotMessage(prev, data.reply));

        } catch (fallbackError) {
          console.error("Chat error:", fallbackError);
          setConversations((prev) =>
            fillBotMessage(prev, "❌ Sorry, I encountered an error. Please try again.")
          );
        } finally {
          setIsTyping(false);
        }
      }
    },
    [activeId, createConversation, updateTitle]
  );

  return {
    conversations,
    activeConversation,
    activeId,
    isTyping,
    createConversation,
    selectConversation,
    sendMessage,
  };
}