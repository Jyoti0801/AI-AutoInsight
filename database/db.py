
import os
import bcrypt
from getpass import getpass
from dotenv import load_dotenv
from pymongo import MongoClient
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)




# -----------------------------
# MONGODB ATLAS CONNECTION
# -----------------------------

import streamlit as st

MONGO_URI = os.getenv("MONGO_URI")

# Streamlit Cloud secrets fallback
if not MONGO_URI:
    try:
        MONGO_URI = st.secrets["MONGO_URI"]
    except Exception:
        MONGO_URI = None

if not MONGO_URI:
    raise RuntimeError(
        "MONGO_URI is missing. Configure it in your .env or Streamlit secrets."
    )

_client = MongoClient(
    MONGO_URI,
    serverSelectionTimeoutMS=10000
)

# Verify cloud database connection
_client.admin.command("ping")

_db = _client["AI_AutoInsight"]

users_collection = _db["users"]
admins_collection = _db["admins"]


# -----------------------------
# PASSWORD SECURITY
# -----------------------------

def hash_password(plain_password: str) -> bytes:
    return bcrypt.hashpw(
        plain_password.encode("utf-8"),
        bcrypt.gensalt()
    )


def verify_password(
    plain_password: str,
    hashed_password
) -> bool:
    try:
        if isinstance(hashed_password, str):
            hashed_password = hashed_password.encode("utf-8")

        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password
        )

    except (ValueError, TypeError, AttributeError):
        return False


# -----------------------------
# CHECK EXISTING ACCOUNTS
# -----------------------------

def user_exists(username=None, email=None) -> bool:
    query = []

    if username:
        query.append({"username": username})

    if email:
        query.append({"email": email})

    if not query:
        return False

    return (
        users_collection.find_one({"$or": query}) is not None
        or admins_collection.find_one({"$or": query}) is not None
    )


# -----------------------------
# CREATE NORMAL USER
# -----------------------------

def create_user(
    full_name: str,
    username: str,
    email: str,
    password: str,
    role: str = "user"
) -> bool:

    # Public user registration cannot create admins.
    if role != "user":
        return False

    full_name = full_name.strip()
    username = username.strip()
    email = email.strip().lower()

    if not all([full_name, username, email, password]):
        return False

    if len(password) < 6:
        return False

    if user_exists(username=username, email=email):
        return False

    users_collection.insert_one({
        "full_name": full_name,
        "username": username,
        "email": email,
        "password": hash_password(password),
        "role": "user"
    })

    return True


# -----------------------------
# CREATE ADMIN WITHOUT INVITATION CODE
# -----------------------------

def create_admin_user(
    full_name: str,
    username: str,
    email: str,
    password: str,
) -> bool:

    full_name = full_name.strip()
    username = username.strip()
    email = email.strip().lower()

    if not all([full_name, username, email, password]):
        return False

    if len(password) < 6:
        return False

    # Prevent duplicate identities across both collections.
    duplicate_query = {
        "$or": [
            {"username": username},
            {"email": email},
        ]
    }

    if (
        users_collection.find_one(duplicate_query)
        or admins_collection.find_one(duplicate_query)
    ):
        return False

    admins_collection.insert_one({
        "full_name": full_name,
        "username": username,
        "email": email,
        "password": hash_password(password),
        "role": "admin"
    })

    return True



# -----------------------------
# LOGIN AUTHENTICATION
# -----------------------------

def authenticate_user(
    username_or_email: str,
    password: str,
    role: str = None
):
    """
    Authenticate users and admins automatically.

    role=None:
        Check admins first, then normal users.

    role='user':
        Check only the users collection.

    role='admin':
        Check only the admins collection.
    """

    if role not in (None, "user", "admin"):
        return None

    login_value = username_or_email.strip()

    if not login_value or not password:
        return None

    account_query = {
        "$or": [
            {"username": login_value},
            {"email": login_value.lower()}
        ]
    }

    if role == "admin":
        collections = [admins_collection]

    elif role == "user":
        collections = [users_collection]

    else:
        # Automatic role detection.
        collections = [
            admins_collection,
            users_collection
        ]

    for collection in collections:

        account = collection.find_one(account_query)

        if not account:
            continue

        if verify_password(
            password,
            account.get("password", "")
        ):

            actual_role = account.get("role")

            if actual_role not in ("user", "admin"):
                return None

            # Verify collection and stored role agree.
            if collection is admins_collection:
                if actual_role != "admin":
                    return None
            else:
                if actual_role != "user":
                    return None

            return account

    return None


# -----------------------------
# CREATE ADMIN FROM TERMINAL
# OPTIONAL ALTERNATIVE
# -----------------------------

def create_admin_account():
    """Create an admin account using the Python terminal."""

    try:
        _client.admin.command("ping")

        print("\nCreate an AI-AutoInsight admin account")

        full_name = input("Admin full name: ").strip()
        email = input("Admin email: ").strip().lower()

        if not full_name or not email:
            print("Please enter a name and email.")
            return

        username = email.split("@")[0].strip()

        if user_exists(username=username, email=email):
            print("This email or username is already registered.")
            return

        password = getpass(
            "Admin password (minimum 6 characters): "
        )
        confirm = getpass("Confirm admin password: ")

        if len(password) < 6:
            print("Password must contain at least 6 characters.")
            return

        if password != confirm:
            print("Passwords do not match.")
            return

        success = create_admin_user(
            full_name=full_name,
            username=username,
            email=email,
            password=password
        )

        if success:
            print("Admin account created successfully.")
        else:
            print("Admin account creation failed.")

    except Exception as error:
        print(f"Admin setup failed: {error}")


def create_static_admin():
    """Create or reset the fixed AI-AutoInsight admin account."""

    try:
        _client.admin.command("ping")

        email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("ADMIN_PASSWORD", "")

        if not email or not password:
            print("ERROR: Admin credentials missing from .env")
            return False

        if len(password) < 8:
            print("ERROR: Password must be at least 8 characters.")
            return False

        # Prevent an existing customer account from becoming admin.
        existing_user = users_collection.find_one({
            "$or": [
                {"email": email},
                {"username": "admin"}
            ]
        })

        if existing_user:
            print("ERROR: Admin email or username belongs to a user.")
            return False

        admin_data = {
            "full_name": "admin",
            "username": "admin",
            "email": email,
            "password": hash_password(password),
            "role": "admin"
        }

        existing_admin = admins_collection.find_one({
            "$or": [
                {"email": email},
                {"username": "admin"}
            ]
        })

        if existing_admin:
            admins_collection.update_one(
                {"_id": existing_admin["_id"]},
                {"$set": admin_data}
            )
            print("Existing admin password updated successfully!")

        else:
            admins_collection.insert_one(admin_data)
            print("Static admin account created successfully!")

        return True

    except Exception as error:
        print("Admin setup failed:", error)
        return False


