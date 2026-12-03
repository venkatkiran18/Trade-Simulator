
import streamlit as st
from supabase import create_client


# Existing privileged server-side client
@st.cache_resource
def get_admin_client():
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_SECRET_KEY"]

    return create_client(url, key)


# Backward compatibility:
# Existing database.py and auth.py can still use this function.
def get_supabase_client():
    return get_admin_client()


# Public client for Supabase Auth operations.
# Do not cache this client because authentication state is user-specific.
def get_auth_client():
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_PUBLISHABLE_KEY"]

    return create_client(url, key)


# Create an authenticated client for an individual user's session.
def get_user_client(access_token, refresh_token):
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_PUBLISHABLE_KEY"]

    client = create_client(url, key)
    client.auth.set_session(access_token, refresh_token)

    return client
