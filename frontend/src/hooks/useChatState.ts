import { useState, useCallback } from "react";
import { Conversation, ChatMessage, DashboardPayload } from "@/types/chat";

const BACKEND_URL = "http://localhost:8000/chat";

const createId = () => Math.random().toString(36).slice(2, 10);

const SAMPLE_CONVERSATIONS: Conversation[] = [
  {
    id: "demo-1",
    title: "Bug report for Web Platform",
    messages: [
      { id: "m1", role: "user", content: "Create a bug in project Web Platform: Login page crashes on mobile", timestamp: new Date(Date.now() - 3600000) },
      { id: "m2", role: "assistant", content: "✅ **Issue created successfully**\n\n- **Project:** Web Platform\n- **Tracker:** Bug\n- **Subject:** Login page crashes on mobile\n- **Status:** New\n- **ID:** #4521", timestamp: new Date(Date.now() - 3500000) },
    ],
    createdAt: new Date(Date.now() - 3600000),
    updatedAt: new Date(Date.now() - 3500000),
  },
  {
    id: "demo-2",
    title: "Project activity dashboard",
    messages: [
      { id: "m3", role: "user", content: "Show me the activity dashboard for Q1", timestamp: new Date(Date.now() - 86400000) },
      {
        id: "m4", role: "assistant", content: "Here's the project activity for Q1:", timestamp: new Date(Date.now() - 86300000),
        dashboard: {
          type: "chart",
          chartType: "bar",
          title: "Issues by Status — Q1",
          data: [
            { label: "New", value: 24 },
            { label: "In Progress", value: 18 },
            { label: "Resolved", value: 45 },
            { label: "Closed", value: 32 },
            { label: "Rejected", value: 5 },
          ],
        },
      },
    ],
    createdAt: new Date(Date.now() - 86400000),
    updatedAt: new Date(Date.now() - 86300000),
  },
];

export function useChatState() {
  const [conversations, setConversations] = useState<Conversation[]>(SAMPLE_CONVERSATIONS);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [isTyping, setIsTyping] = useState(false);

  const activeConversation = conversations.find((c) => c.id === activeId) ?? null;

  const createConversation = useCallback(() => {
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
  }, []);

  const selectConversation = useCallback((id: string) => {
    setActiveId(id);
  }, []);

  const sendMessage = useCallback(async (content: string) => {
    if (!content.trim()) return;
  
    // Auto-create a conversation if none is active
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
  
    setConversations(prev => prev.map(conv =>
      conv.id === currentId
        ? { ...conv, messages: [...conv.messages, userMessage], updatedAt: new Date() }
        : conv
    ));
  
    setIsTyping(true);
  
    try {
      const res = await fetch(BACKEND_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          messages: [{ role: "user", content }]
        }),
      });
  
      if (!res.ok) throw new Error("Backend error");
  
      const data = await res.json();
  
      const botMessage: ChatMessage = {
        id: createId(),
        role: "assistant",
        content: data.reply,
        timestamp: new Date(),
      };
  
      setConversations(prev => prev.map(conv =>
        conv.id === currentId
          ? { ...conv, messages: [...conv.messages, botMessage], updatedAt: new Date() }
          : conv
      ));
  
    } catch (error) {
      console.error("Chat error:", error);
    } finally {
      setIsTyping(false);
    }
  }, [activeId, createConversation]); // add createConversation to deps
  

  return { conversations, activeConversation, activeId, isTyping, createConversation, selectConversation, sendMessage };
}