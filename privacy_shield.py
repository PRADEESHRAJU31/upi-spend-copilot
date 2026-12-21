import re

def mask(text):
    text = re.sub(r"(P2P/)[A-Z ]+", r"\1[NAME]", text)
    text = re.sub(r"[\w.\-]+@[a-z]+", "[UPI_ID]", text)
    text = re.sub(r"\b\d{10}\b", "[PHONE]", text)
    text = re.sub(r"X{2,}\d{4}", "[ACCOUNT]", text)
    return text
