import google.generativeai as genai
import os

genai.configure(api_key="AIzaSyAvPiq3cDGqsxC1dJemPh3PvTlfeDjkX4E")

try:
    # List models to see what's available
    print("Available Gemini models:")
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(m.name)
    
    # Try a simple text generation with a likely valid model
    model_name = 'gemini-1.5-flash'
    print(f"\nTesting with model: {model_name}")
    model = genai.GenerativeModel(model_name)
    response = model.generate_content("Hi")
    print(f"Response: {response.text}")
    
except Exception as e:
    print(f"Error: {e}")
