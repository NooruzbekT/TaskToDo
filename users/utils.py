import random
def generate_bot_code(length: int = 6) -> str:
    return "".join(random.choice("0123456789") for _ in range(length))