對話紀錄:https://share.gemini.google/gKDe1mRC6me8

# 🌤️ Weather & Outfit AI Agent（從零實作的智慧天氣穿搭顧問）

本專案展示如何在不依賴任何第三方 Agent 框架（如 LangChain、LlamaIndex）的情況下，僅使用官方 `google-genai` SDK 從零建構一個具備 **工具呼叫（Function Calling）**、**短期對話記憶** 與 **多輪自主執行迴圈（Agent Loop）** 的 AI Agent。

---

## ✨ 核心功能與架構特色

* **原生 Agent 執行迴圈（Agent Loop）：** 實作完整的「思考（Thought）→ 行動（Action）→ 觀察（Observation）」閉環，讓模型自主決定何時呼叫工具、何時結束推理並產出最終回覆。
* **並行工具呼叫（Parallel Tool Calling）：** 當使用者同時詢問多個城市（如台北與東京）時，模型能在單一回合內同時觸發多個查詢請求並彙整結果。
* **單位動態換算支援：** 透過 Tool Schema 的 `enum` 限制，模型能根據使用者需求自動指定回傳攝氏（`celsius`）或華氏（`fahrenheit`）溫度。
* **安全防護機制（Guardrails）：** 內建 `max_iterations` 最大迴圈次數上限，防止工具異常時陷入無窮迴圈與無限 API 呼叫。

---

## 🛠️ 環境需求與安裝

* Python 3.10 或以上版本
* 一組有效的 Google Gemini API Key（可於 [Google AI Studio](https://aistudio.google.com/apikey) 免費申請）

### 1. 安裝相依套件

```bash
pip install google-genai