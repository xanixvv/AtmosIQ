
export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
};

type ChatResponse = {
  reply?: string;
  model?: string;
  data_source?: string;
  data_sources?: string[];
  data_retrieved_at?: string;
  forecast_status?: string;
  air_quality_status?: string;
  firewatch_status?: string;
};

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

export async function generateAtmosIQReply(
  prompt: string
): Promise<string> {
  const message = prompt.trim();

  if (!message) {
    return "Please enter a question about AtmosIQ.";
  }

  try {
    const response = await fetch(`${API_BASE}/api/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ message }),
      cache: "no-store",
    });

    const result = await response.json();

    if (!response.ok) {
      const detail =
        result.detail || `Backend returned HTTP ${response.status}`;

      throw new Error(
        typeof detail === "string"
          ? detail
          : JSON.stringify(detail)
      );
    }

    const chatResult = result as ChatResponse;

    if (!chatResult.reply?.trim()) {
      throw new Error("Gemini returned an empty response.");
    }

    return chatResult.reply.trim();
  } catch (error) {
    console.error("AtmosIQ chatbot error:", error);

    return [
      "I couldn't generate a response from AtmosIQ Intelligence.",
      error instanceof Error ? error.message : "Unknown error.",
      "",
      "Please check that the FastAPI backend and Gemini service are running.",
    ].join("\n");
  }
}
