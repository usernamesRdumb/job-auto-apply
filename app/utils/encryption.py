import os

from cryptography.fernet import Fernet, InvalidToken


def _get_key_path() -> str:
    from app.utils.paths import data_dir
    return os.path.join(data_dir(), ".crypto_key")


def _load_or_generate_key() -> bytes:
    key_path = _get_key_path()
    os.makedirs(os.path.dirname(key_path), exist_ok=True)
    if os.path.exists(key_path):
        with open(key_path, "rb") as f:
            return f.read().strip()
    key = Fernet.generate_key()
    with open(key_path, "wb") as f:
        f.write(key)
    return key


def get_cipher() -> Fernet:
    return Fernet(_load_or_generate_key())


def encrypt(plain_text: str) -> str:
    return get_cipher().encrypt(plain_text.encode()).decode()


def decrypt(encrypted_token: str) -> str | None:
    try:
        return get_cipher().decrypt(encrypted_token.encode()).decode()
    except InvalidToken:
        return None
