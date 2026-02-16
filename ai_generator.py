from openai import AsyncOpenAI
from config import OPENAI_API_KEY
from database import get_setting

client = AsyncOpenAI(api_key=OPENAI_API_KEY)


async def generate_comment(post_text: str) -> str | None:
    """Generate a natural comment for a given post text."""
    if not post_text or not post_text.strip():
        return None

    creativity = float(await get_setting("creativity") or "0.7")
    system_prompt = await get_setting("prompt")

    try:
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": f"Напиши комментарий к этому посту:\n\n{post_text[:2000]}",
                },
            ],
            temperature=creativity,
            max_tokens=200,
        )
        comment = response.choices[0].message.content
        return comment.strip() if comment else None
    except Exception as e:
        print(f"[AI] Error generating comment: {e}")
        return None
