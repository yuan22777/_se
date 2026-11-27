import json
from google import genai
from google.genai import types

# ==========================================
# 0. 初始化 Google 官方客戶端
# ==========================================
client = genai.Client(api_key="GOOGLE_API_KEY")  # <-- 請替換成你的金鑰

# ==========================================
# 1. 定義實際執行的本地工具函式
# ==========================================
def get_current_weather(city: str, unit: str = "celsius") -> dict:
    """模擬查詢城市即時天氣"""
    mock_weather_db = {
        "台北": {"temp_c": 22, "condition": "多雲時晴", "humidity": "68%"},
        "東京": {"temp_c": 14, "condition": "晴朗微風", "humidity": "45%"},
        "倫敦": {"temp_c": 9, "condition": "細雨綿綿", "humidity": "85%"},
    }

    data = mock_weather_db.get(city)
    if not data:
        return {"error": f"找不到 {city} 的天氣資料"}

    temp = data["temp_c"]
    if unit == "fahrenheit":
        temp = round(temp * 9 / 5 + 32, 1)

    return {
        "city": city,
        "temperature": temp,
        "unit": unit,
        "condition": data["condition"],
        "humidity": data["humidity"],
    }

AVAILABLE_TOOLS = {
    "get_current_weather": get_current_weather
}

# ==========================================
# 2. 定義給 LLM 看的工具規格書
# ==========================================
weather_tool_decl = types.FunctionDeclaration(
    name="get_current_weather",
    description="取得指定城市的即時氣溫、天氣狀況與濕度。",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "city": types.Schema(
                type=types.Type.STRING,
                description="城市名稱，例如：台北、東京、倫敦",
            ),
            "unit": types.Schema(
                type=types.Type.STRING,
                enum=["celsius", "fahrenheit"],
                description="溫度單位，攝氏（celsius）或華氏（fahrenheit），預設為 celsius",
            ),
        },
        required=["city"],
    ),
)

agent_config = types.GenerateContentConfig(
    system_instruction="你是一個專業的天氣與穿搭顧問。請主動使用工具查詢準確天氣後，再給出具體建議。",
    tools=[types.Tool(function_declarations=[weather_tool_decl])],
)

# ==========================================
# 3. 核心 Agent 執行迴圈（Agent Loop）
# ==========================================
def run_weather_agent(user_prompt: str, max_iterations: int = 5) -> str:
    # 初始化對話記憶
    contents = [
        types.Content(role="user", parts=[types.Part.from_text(text=user_prompt)])
    ]

    for step in range(1, max_iterations + 1):
        print(f"\n--- [第 {step} 輪思考] ---")

        response = client.models.generate_content(
            model="gemini-3.8-flash",
            contents=contents,
            config=agent_config,
        )

        # 將模型這回合的回覆存回記憶
        assistant_content = response.candidates[0].content
        contents.append(assistant_content)

        # 終止條件：若模型沒有請求呼叫任何工具，直接回傳文字答案
        if not response.function_calls:
            return response.text

        # 執行所有請求的工具，並收集回傳結果
        tool_response_parts = []
        for fn_call in response.function_calls:
            func_name = fn_call.name
            func_args = dict(fn_call.args)

            print(f"🛠️ 執行工具: {func_name} | 參數: {func_args}")

            func_to_call = AVAILABLE_TOOLS.get(func_name)
            if func_to_call:
                tool_output = func_to_call(**func_args)
            else:
                tool_output = {"error": f"未知的工具: {func_name}"}

            print(f"📦 工具回傳: {json.dumps(tool_output, ensure_ascii=False)}")

            # 將工具執行結果包裝成 FunctionResponse
            tool_response_parts.append(
                types.Part.from_function_response(
                    name=func_name,
                    response=tool_output,
                )
            )

        # 將工具回傳結果以 role="user" 寫回對話記憶，進入下一輪思考
        contents.append(types.Content(role="user", parts=tool_response_parts))

    return "⚠️ 已達最大執行次數上限，任務強制終止。"

# ==========================================
# 4. 實際測試
# ==========================================
if __name__ == "__main__":
    query = "我明天要從台北飛去東京出差，請幫我比較兩地現在的氣溫（東京請用華氏顯示），並給我穿衣建議。"
    print(f"使用者提問：{query}")
    final_answer = run_weather_agent(query)
    print(f"\n✅ 最終回覆：\n{final_answer}")