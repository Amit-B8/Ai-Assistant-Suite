from src.services.llm_service import generate_response

if __name__ == "__main__":
    print("Testing LLM connection...")
    try:
        response = generate_response("What is 2+2? Answer in one word.")
        print(f"AI Response: {response}")
    except Exception as exc:
        print(f"Test failed: {exc}")
