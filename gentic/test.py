import google.generativeai as genai

genai.configure(api_key="AIzaSyDO1JK-WAkSOjafV3cC5KCXt-DQdpB-T5U")
model = genai.GenerativeModel("gemini-1.5-flash")

response = model.generate_content("Hello Gemini!")
print(response.text)
