#!/usr/bin/env python3
from cryptography.fernet import Fernet

def generate_key():
    """Generate a new encryption key"""
    key = Fernet.generate_key().decode()
    print(f"New encryption key: {key}")
    print("\nAdd this to your config.yaml:")
    print(f"encryption_key: \"{key}\"")

if __name__ == "__main__":
    generate_key()