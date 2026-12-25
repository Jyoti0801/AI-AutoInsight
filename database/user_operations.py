import bcrypt
from database.db import users_collection


def register_user(name, email, password):
    # Check whether email already exists
    existing_user = users_collection.find_one({"email": email})

    if existing_user:
        return False, "Email already registered."

    # Hash password
    hashed_password = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    )

    # Create user
    user = {
        "name": name,
        "email": email,
        "password": hashed_password
    }

    users_collection.insert_one(user)

    return True, "Registration successful."


def authenticate_user(email, password):
    # Find user
    user = users_collection.find_one({"email": email})

    if not user:
        return False, None

    # Check password
    password_correct = bcrypt.checkpw(
        password.encode("utf-8"),
        user["password"]
    )

    if password_correct:
        return True, user

    return False, None