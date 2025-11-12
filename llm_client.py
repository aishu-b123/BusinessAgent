import os
from dotenv import load_dotenv
import google.genai as genai

load_dotenv()
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_KEY:
    raise ValueError("GEMINI_API_KEY missing in .env")

client = genai.Client(api_key=GEMINI_KEY)

class GeminiClient:
    def __init__(self, model_name="gemini-2.5-flash"):
        self.model_name = model_name

    def generate(self, prompt: str, temperature: float = 0.25, max_output_tokens: int = 1000) -> str:
        try:
            response = client.models.generate_content(
                model=self.model_name,
                contents=[prompt]
            )
            if hasattr(response, "text"):
                return response.text.strip()
            if hasattr(response, "candidates") and response.candidates:
                for c in response.candidates:
                    if hasattr(c, "content") and hasattr(c.content, "parts"):
                        texts = [p.text for p in c.content.parts if hasattr(p, "text")]
                        if texts:
                            return " ".join(texts).strip()

            return "⚠️ No text returned by Gemini."
        except Exception as e:
            return f"⚠️ Gemini API Error: {e}"
