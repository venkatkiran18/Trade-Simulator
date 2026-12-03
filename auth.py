
import hashlib
import hmac
import secrets
import uuid

from supabase_client import get_supabase_client, get_auth_client

ITERATIONS = 310_000


class EmailConfirmationRequired(Exception):
    """Raised when an existing account has just been migrated."""


def _hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS
    )


def register(email, password):
    email = email.strip().lower()

    if "@" not in email or "." not in email.split("@")[-1]:
        raise ValueError("Enter a valid email address.")

    if len(password) < 10:
        raise ValueError("Use a password with at least 10 characters.")

    salt = secrets.token_bytes(16)
    digest = _hash_password(password, salt)
    user_id = str(uuid.uuid4())

    admin = get_supabase_client()

    # Create the TradeSim account first
    try:
        admin.table("users").insert({
            "id": user_id,
            "email": email,
            "password_salt": salt.hex(),
            "password_hash": digest.hex()
        }).execute()

        admin.table("accounts").insert({
            "user_id": user_id,
            "virtual_cash": 99999.00
        }).execute()

    except Exception:
        admin.table("accounts").delete().eq(
            "user_id", user_id
        ).execute()

        admin.table("users").delete().eq(
            "id", user_id
        ).execute()

        raise

    # Create the Supabase Auth account
    try:
        auth_client = get_auth_client()

        result = auth_client.auth.sign_up({
            "email": email,
            "password": password
        })

        if not result.user:
            raise RuntimeError(
                "Supabase did not return a user."
            )

    except Exception:
        # Roll back the new TradeSim records if signup failed
        admin.table("accounts").delete().eq(
            "user_id", user_id
        ).execute()

        admin.table("users").delete().eq(
            "id", user_id
        ).execute()

        raise

    # Link the Supabase Auth ID to the TradeSim ID
    admin.table("users").update({
        "auth_user_id": str(result.user.id)
    }).eq("id", user_id).execute()

    # New users must verify their email before logging in
    raise EmailConfirmationRequired(email)

def login(email, password):
    email = email.strip().lower()

    admin = get_supabase_client()

    response = (
        admin.table("users")
        .select(
            "id,email,password_salt,password_hash,auth_user_id"
        )
        .eq("email", email)
        .limit(1)
        .execute()
    )

    if not response.data:
        return None

    row = response.data[0]

    # Existing account already linked to Supabase Auth
    if row["auth_user_id"]:
        auth_client = get_auth_client()

        result = auth_client.auth.sign_in_with_password({
            "email": email,
            "password": password
        })

        if not result.user:
            return None

        if str(result.user.id) != str(row["auth_user_id"]):
            return None

        return {
            "id": row["id"],
            "email": row["email"]
        }

    # Verify the existing TradeSim password
    salt = bytes.fromhex(row["password_salt"])
    expected = bytes.fromhex(row["password_hash"])
    actual = _hash_password(password, salt)

    if not hmac.compare_digest(actual, expected):
        return None

    # Create the Supabase Auth account
    auth_client = get_auth_client()

    result = auth_client.auth.sign_up({
        "email": email,
        "password": password
    })

    if not result.user:
        raise RuntimeError(
            "Supabase did not return a user. Please try again."
        )

    auth_user_id = str(result.user.id)

    # Link Auth ID to the existing TradeSim user ID
    admin.table("users").update({
        "auth_user_id": auth_user_id
    }).eq("id", row["id"]).execute()

    # Email confirmation is required before login
    raise EmailConfirmationRequired(email)


def initialize_auth_db():
    # Supabase tables already exist.
    pass
