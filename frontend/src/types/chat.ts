export interface ChartData {
  label: string;
  value: number;
}

export interface DashboardPayload {
  type: "chart";
  chartType: "bar" | "pie" | "line";
  title?: string;
  data: ChartData[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: Date;
  dashboard?: DashboardPayload;
}

export interface Conversation {
  id: string;
  title: string;
  messages: ChatMessage[];
  createdAt: Date;
  updatedAt: Date;
}
