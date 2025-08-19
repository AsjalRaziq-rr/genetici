import json
import subprocess
import pyautogui
import time
import os
import google.generativeai as genai
from openai import OpenAI
from mistralai import Mistral

# ===== CONFIG =====
GEMINI_API_KEY = "AIzaSyDO1JK-WAkSOjafV3cC5KCXt-DQdpB-T5U"
OPENROUTER_API_KEY = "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"
MISTRAL_API_KEY = "PuD4Dc4xvYBtKaqDipczAw7FPs5ixoUk"

genai.configure(api_key=GEMINI_API_KEY)

openrouter_client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
)

mistral_client = Mistral(api_key=MISTRAL_API_KEY)

# ===== CHAT MEMORY =====
chat_history = []
agent_mode = False  # Toggle for agent mode

# ===== MODEL SELECTION =====
def choose_model():
    print("\n🤖 Choose AI Model:")
    print("1. Gemini (Google)")
    print("2. Qwen Coder (OpenRouter)")
    print("3. Codestral (Mistral)")
    choice = input("Enter choice (1, 2, or 3): ").strip()
    if choice == "1":
        return "gemini"
    elif choice == "2":
        return "qwen"
    else:
        return "mistral"

# ===== LOW-LEVEL TOOLS =====
def read_file(file_path):
    """Read content from a file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        return f.read()

def write_file(file_path, content=""):
    """Write content to a file."""
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    return f"File {file_path} created successfully"

def execute_cli(command):
    """Execute a CLI command and return output."""
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    return f"Exit code: {result.returncode}\nOutput: {result.stdout}\nError: {result.stderr}"

# ===== TOOL REGISTRY =====
TOOLS = {
    "read_file": read_file,
    "write_file": write_file,
    "execute_cli": execute_cli
}

# ===== NORMAL CHAT =====
def normal_chat(user_input, model_type):
    context = ""
    if chat_history:
        context = "Previous conversation:\n"
        for entry in chat_history[-3:]:
            context += f"User: {entry['user']}\nAI: {entry['result']}\n\n"

    prompt = f"""
{context}
You are a helpful AI assistant. Respond naturally to the user's question.

User: "{user_input}"
"""

    try:
        if model_type == "gemini":
            model = genai.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content(prompt)
            return response.candidates[0].content.parts[0].text.strip()
        elif model_type == "qwen":
            completion = openrouter_client.chat.completions.create(
                model="qwen/qwen3-coder:free",
                messages=[{"role": "user", "content": prompt}]
            )
            return completion.choices[0].message.content.strip()
        else:  # mistral
            response = mistral_client.chat.complete(
                model="codestral-latest",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2048,
                temperature=0.7
            )
            return response.choices[0].message.content.strip()
    except Exception as e:
        return f"Error: {e}"

# ===== AI DECISION ENGINE =====
def decide_tool(user_input, model_type, retries=2):
    context = ""
    if chat_history:
        context = "Previous conversation:\n"
        for entry in chat_history[-3:]:
            context += f"User: {entry['user']}\nAction: {entry['action']}\nResult: {entry['result']}\n\n"

    prompt = f"""
{context}
You are a Windows PC agent. Available tools:
- read_file(file_path)
- write_file(file_path, content)  
- execute_cli(command)

CRITICAL: Respond ONLY with valid JSON. No explanations, no markdown, no text before or after.

Use tools when needed:
[
{{"tool": "write_file", "params": {{"file_path": "index.html", "content": "<!DOCTYPE html>..."}}}},
{{"tool": "write_file", "params": {{"file_path": "style.css", "content": "body{{...}}"}}}},
{{"tool": "execute_cli", "params": {{"command": "start index.html"}}}}
]

Or single tool:
{{"tool": "read_file", "params": {{"file_path": "file.txt"}}}}

User: "{user_input}"
"""

    for attempt in range(retries):
        try:
            if model_type == "gemini":
                model = genai.GenerativeModel("gemini-1.5-flash")
                response = model.generate_content(prompt)
                raw_text = response.candidates[0].content.parts[0].text.strip()
            elif model_type == "qwen":
                completion = openrouter_client.chat.completions.create(
                    model="qwen/qwen3-coder:free",
                    messages=[{"role": "user", "content": prompt}]
                )
                raw_text = completion.choices[0].message.content.strip()
            else:  # mistral
                response = mistral_client.chat.complete(
                    model="codestral-latest",
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=2048,
                    temperature=0.7
                )
                raw_text = response.choices[0].message.content.strip()

            # Remove markdown code blocks first
            if "```json" in raw_text:
                start = raw_text.find("```json") + 7
                end = raw_text.find("```", start)
                raw_text = raw_text[start:end].strip()
            elif "```" in raw_text:
                start = raw_text.find("```") + 3
                end = raw_text.find("```", start)
                raw_text = raw_text[start:end].strip()

            # Find JSON start
            json_start = -1
            for i, char in enumerate(raw_text):
                if char in '[{':
                    json_start = i
                    break
            
            if json_start == -1:
                raise ValueError("No JSON found")

            # Extract complete JSON using bracket counting
            brackets = 0
            json_end = len(raw_text)
            start_char = raw_text[json_start]
            
            for i in range(json_start, len(raw_text)):
                if raw_text[i] in '[{':
                    brackets += 1
                elif raw_text[i] in ']}':
                    brackets -= 1
                    if brackets == 0:
                        json_end = i + 1
                        break
            
            json_str = raw_text[json_start:json_end]
            return json.loads(json_str)
            
        except json.JSONDecodeError as e:
            print(f"⚠️ JSON error attempt {attempt+1}: {str(e)}")
            if attempt == retries - 1:
                return {"tool": None, "params": {}}
        except Exception as e:
            print(f"⚠️ Model error attempt {attempt+1}: {e}")
            if attempt == retries - 1:
                return {"tool": None, "params": {}}

    return {"tool": None, "params": {}}

# ===== MAIN LOOP =====
print("💻 AI Assistant Started")
selected_model = choose_model()
print(f"✅ Using {selected_model.upper()} model")
print(f"🤖 Agent Mode: {'ON' if agent_mode else 'OFF'}")
print("Commands: 'exit', 'switch', 'agent' (toggle agent mode)\n")

while True:
    user_input = input("You: ")
    
    if user_input.lower() in ["exit", "quit"]:
        break
    
    if user_input.lower() == "switch":
        selected_model = choose_model()
        print(f"✅ Switched to {selected_model.upper()} model\n")
        continue
    
    if user_input.lower() == "agent":
        agent_mode = not agent_mode
        print(f"🤖 Agent Mode: {'ON' if agent_mode else 'OFF'}\n")
        continue

    if agent_mode:
        # Agent mode - use tools
        decision = decide_tool(user_input, selected_model)
        print(f"🤖 JSON Decision: {json.dumps(decision, indent=2)}")

        if isinstance(decision, list):
            tools_to_run = decision
        else:
            tools_to_run = [decision]

        results = []
        for i, tool_decision in enumerate(tools_to_run):
            if not isinstance(tool_decision, dict):
                print(f"❌ Invalid tool format at index {i}: {tool_decision}")
                continue
                
            tool_name = tool_decision.get("tool")
            params = tool_decision.get("params", {})

            if not tool_name or tool_name not in TOOLS:
                print(f"❌ Unknown or missing tool: {tool_name}")
                continue

            print(f"🔧 Using tool: {tool_name} with params: {params}")

            for key, value in params.items():
                if value is None:
                    params[key] = input(f"AI: Please provide {key}: ")

            try:
                result = TOOLS[tool_name](**params)
                if result:
                    print(f"✅ Result: {result}")
                    results.append(result)
            except Exception as e:
                error_msg = f"Error running tool {tool_name}: {e}"
                print(f"❌ {error_msg}")
                results.append(error_msg)

        chat_history.append({
            "user": user_input,
            "action": json.dumps(decision),
            "result": " | ".join(results) if results else "No results"
        })
    else:
        # Normal chat mode
        response = normal_chat(user_input, selected_model)
        print(f"🤖 {response}\n")
        
        chat_history.append({
            "user": user_input,
            "action": "normal_chat",
            "result": response
        })