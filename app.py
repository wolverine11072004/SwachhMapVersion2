# app.py - SwacchMap (final cleaned version)
import streamlit as st
import json
import os
import time
from datetime import datetime
import hashlib
import folium
from geopy.geocoders import Nominatim
from streamlit_folium import st_folium
from folium.plugins import HeatMap
from functools import lru_cache

# -------------------- PAGE CONFIG -------------------- #
st.set_page_config(page_title="SwacchMap", layout="wide")

# -------------------- PATHS -------------------- #
USER_FILE = "users.json"
REPORT_FILE = "reports.json"
UPLOAD_DIR = "uploads"
TOKENS_FILE = "user_tokens.json"
GEOCACHE_FILE = "geocache.json"

os.makedirs(UPLOAD_DIR, exist_ok=True)

# -------------------- JSON HELPERS -------------------- #
def load_json_file(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default

def save_json_file(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

# -------------------- AUTH / USERS -------------------- #
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def load_users():
    # users stored as { "username": "passwordhash" } OR { "username": {"password": "..."} }
    u = load_json_file(USER_FILE, {})
    # normalize: if value is dict with "password" key, keep as-is; if string treat as hash.
    normalized = {}
    for k, v in u.items():
        if isinstance(v, dict) and "password" in v:
            normalized[k] = v
        else:
            normalized[k] = {"password": v, "tokens": 0}
    return normalized

def save_users(users_dict):
    # write normalized structure {username: {"password": "...", "tokens":N}}
    save_json_file(USER_FILE, users_dict)

def save_user(username, password):
    users = load_users()
    if username in users:
        return False
    users[username] = {"password": hash_password(password), "tokens": 0}
    save_users(users)
    return True

def authenticate_user(username, password):
    users = load_users()
    entry = users.get(username)
    if not entry:
        return False
    return entry.get("password") == hash_password(password)

# -------------------- REPORTS -------------------- #
def load_reports():
    return load_json_file(REPORT_FILE, [])

def save_report(report):
    reports = load_reports()
    reports.append(report)
    save_json_file(REPORT_FILE, reports)

# -------------------- TOKENS -------------------- #
def load_tokens():
    # tokens persisted separately for easy access OR stored inside users.json; we keep both in sync
    tokens = load_json_file(TOKENS_FILE, {})
    return tokens

def save_tokens(tokens):
    save_json_file(TOKENS_FILE, tokens)

def add_tokens(username, amount):
    if not username:
        return
    tokens = load_tokens()
    tokens[username] = tokens.get(username, 0) + amount
    save_tokens(tokens)
    # also sync to users.json tokens field
    users = load_users()
    if username in users:
        users[username]["tokens"] = tokens[username]
        save_users(users)

def get_user_tokens(username):
    tokens = load_tokens()
    # fallback to users.json
    if username in tokens:
        return tokens[username]
    users = load_users()
    return users.get(username, {}).get("tokens", 0)

# -------------------- GEOCACHE -------------------- #
def load_geocache():
    return load_json_file(GEOCACHE_FILE, {})

def save_geocache(cache):
    save_json_file(GEOCACHE_FILE, cache)

def get_coords_cached(location_name, geolocator, cache):
    if not location_name:
        return None
    key = location_name.strip().lower()
    if key in cache:
        return cache[key]  # stored as [lat, lon] or None
    try:
        loc = geolocator.geocode(location_name, timeout=10)
        coords = [loc.latitude, loc.longitude] if loc else None
    except Exception:
        coords = None
    cache[key] = coords
    return coords

# -------------------- SESSION SETUP -------------------- #
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.username = ""
# keep geocache in session for speed
if "geocache" not in st.session_state:
    st.session_state.geocache = load_geocache()

# ensure tokens file exists and synced
if not os.path.exists(TOKENS_FILE):
    # initialize from users.json if possible
    users = load_users()
    tokens_init = {u: users[u].get("tokens", 0) for u in users}
    save_tokens(tokens_init)

# -------------------- UI STYLES / HEADER -------------------- #
st.markdown("""
    <style>
        .main-header { text-align: center; font-size: 36px; font-weight:700; color: #00b894; margin-bottom:3px; }
        .sub-header { text-align:center; color:#636e72; margin-top:0; margin-bottom:12px; }
        .report-box { background-color: #ffffff; padding: 16px; border-radius: 12px; box-shadow: 0px 3px 8px rgba(0,0,0,0.08); }
        .small-muted { color: #6c757d; font-size:12px; }
    </style>
""", unsafe_allow_html=True)

st.markdown("<div class='main-header'>🧹 SwacchMap</div>", unsafe_allow_html=True)
st.markdown("<div class='sub-header'>Report issues, track progress, and gamify clean cities 🌍</div>", unsafe_allow_html=True)

# -------------------- LOGIN / SIGNUP -------------------- #
def show_login():
    st.subheader("🔐 Login")
    username = st.text_input("Username", key="login_username")
    password = st.text_input("Password", type="password", key="login_password")
    if st.button("Login"):
        if authenticate_user(username, password):
            st.session_state.logged_in = True
            st.session_state.username = username
            # sync tokens into session (optional)
            st.session_state.tokens = get_user_tokens(username)
            st.success(f"Welcome back, {username}!")
            time.sleep(0.2)
            st.rerun()
        else:
            st.error("Invalid username or password.")

def show_signup():
    st.subheader("📝 Sign Up")
    username = st.text_input("Choose a username", key="signup_username")
    password = st.text_input("Choose a password", type="password", key="signup_password")
    confirm = st.text_input("Confirm password", type="password", key="signup_confirm")
    if st.button("Sign Up"):
        if not username or not password:
            st.error("All fields are required.")
        elif password != confirm:
            st.error("Passwords do not match.")
        elif save_user(username, password):
            # create tokens entry
            add_tokens(username, 0)
            st.success("Account created — please login.")
        else:
            st.error("Username already exists.")

# -------------------- REPORT FORM -------------------- #
def show_report_issue():
    st.subheader("📤 Report a Cleanliness Issue")
    # Wrap the form in a card style
    st.markdown("<div class='report-box'>", unsafe_allow_html=True)

    location = st.text_input("Location", key="report_location_input",
                             help="Enter a place name or address (e.g., Park Street, Kolkata)")
    description = st.text_area("Issue Description", key="report_description_input")
    image = st.file_uploader("Upload an image (optional)", type=["jpg", "jpeg", "png"], key="report_image_input")

    if st.button("Submit Report"):
        if not location or not description:
            st.error("Please provide both location and description.")
        else:
            filename = None
            if image:
                filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{image.name}"
                with open(os.path.join(UPLOAD_DIR, filename), "wb") as f:
                    f.write(image.read())

            report = {
                "username": st.session_state.username or "Unknown User",
                "location": location,
                "description": description,
                "image": filename,
                "timestamp": datetime.now().isoformat(),
                "status": "Pending"
            }

            # small progress / spinner for polish
            with st.spinner("Submitting report..."):
                save_report(report)
                # award tokens
                add_tokens(st.session_state.username, 10)   # base
                if image:
                    add_tokens(st.session_state.username, 5)  # bonus
                # update session token display
                st.session_state.tokens = get_user_tokens(st.session_state.username)
                time.sleep(0.3)

            st.success("✅ Report submitted successfully! Thanks for keeping your city clean! 🎉")
            st.balloons()
            st.markdown("</div>", unsafe_allow_html=True)
            # rerun to refresh lists and leaderboards
            time.sleep(0.2)
            st.rerun()

    # close card if the user didn't submit
    if not st.session_state.get("_just_submitted"):
        st.markdown("</div>", unsafe_allow_html=True)

# -------------------- VIEW REPORTS -------------------- #
def show_view_reports():
    st.subheader("📋 Submitted Reports")
    reports = load_reports()

    # Filters & Search
    status_filter = st.selectbox("Filter by status", ["All", "Pending", "In Progress", "Resolved"], key="filter_status")
    location_search = st.text_input("Search by location or user", key="search_box")

    filtered = reports
    if status_filter != "All":
        filtered = [r for r in filtered if r.get("status", "Pending") == status_filter]
    if location_search:
        q = location_search.lower()
        filtered = [r for r in filtered if q in r.get("location", "").lower() or q in r.get("username", "").lower()]

    if not filtered:
        st.info("No reports match your filters.")
        return

    updated = False
    # show newest first
    for idx, report in enumerate(reversed(filtered)):
        # find index in full list (best-effort match)
        all_reports = load_reports()
        key = (report.get("username"), report.get("timestamp"), report.get("location"))
        report_index = None
        for i, ar in enumerate(all_reports):
            if (ar.get("username"), ar.get("timestamp"), ar.get("location")) == key:
                report_index = i
                break

        st.markdown("---")
        st.markdown(f"*User:* {report.get('username', 'Unknown')}")
        st.markdown(f"*Location:* {report.get('location', 'N/A')}")
        st.markdown(f"*Description:* {report.get('description', 'N/A')}")
        # colorful status label
        status = report.get("status", "Pending")
        color = {"Pending": "orange", "In Progress": "blue", "Resolved": "green"}.get(status, "gray")
        st.markdown(f"*Status:* <span style='color:{color}; font-weight:bold'>{status}</span>", unsafe_allow_html=True)
        st.markdown(f"*Timestamp:* {report.get('timestamp', 'N/A')}")

        if report.get("image"):
            img_path = os.path.join(UPLOAD_DIR, report["image"])
            if os.path.exists(img_path):
                st.image(img_path, width=300)

        # admin controls: update status
        if st.session_state.username and st.session_state.username.lower() == "admin" and report_index is not None:
            status_options = ["Pending", "In Progress", "Resolved"]
            current = all_reports[report_index].get("status", "Pending")
            try:
                default_idx = status_options.index(current)
            except ValueError:
                default_idx = 0
            new_status = st.selectbox("Update status", status_options, index=default_idx, key=f"status_{report_index}")
            if st.button("Save status", key=f"save_{report_index}"):
                all_reports[report_index]["status"] = new_status
                save_json_file(REPORT_FILE, all_reports)
                # reward tokens when resolved
                if new_status == "Resolved":
                    resolved_user = all_reports[report_index].get("username")
                    add_tokens(resolved_user, 20)
                st.success("Status updated.")
                updated = True

    if updated:
        time.sleep(0.2)
        st.rerun()

    # CSV download button
    try:
        import pandas as pd
        if reports:
            df = pd.DataFrame(reports)
            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button("⬇ Download Reports (CSV)", csv, "reports.csv", "text/csv")
    except Exception:
        pass

# -------------------- MAP VIEW -------------------- #
@lru_cache(maxsize=256)
def geocode_lru(location_name):
    try:
        geolocator = Nominatim(user_agent="swacchmap")
        return geolocator.geocode(location_name, timeout=10)
    except Exception:
        return None

def geocode_location(location_name):
    try:
        geolocator = Nominatim(user_agent="swacchmap_app")
        location = geolocator.geocode(location_name)
        if location:
            return {"lat": location.latitude, "lon": location.longitude}
    except:
        return None

def show_map_view():
    st.subheader("🗺 Map View of Reports")
    reports = load_reports()

    if not reports:
        st.info("No reports to display.")
        return

    map_data = []
    for report in reports:
        if report.get("location"):
            loc = geocode_location(report["location"])
            if loc:
                map_data.append({"lat": loc["lat"], "lon": loc["lon"]})

    if map_data:
        st.map(map_data)
    else:
        st.warning("No valid location coordinates found.")


# -------------------- STATS / LEADERBOARD -------------------- #
def show_user_stats_sidebar():
    reports = load_reports()
    user_reports = [r for r in reports if isinstance(r, dict) and r.get("username") == st.session_state.username]
    total = len(user_reports)

    # streak calculation (consecutive days)
    dates = sorted({r.get("timestamp","")[:10] for r in user_reports if r.get("timestamp")}, reverse=True)
    streak = 0
    today = datetime.now().date()
    for i, d in enumerate(dates):
        try:
            dt = datetime.strptime(d, "%Y-%m-%d").date()
            if (today - dt).days == i:
                streak += 1
            else:
                break
        except Exception:
            continue

    st.sidebar.markdown(f"📊 *Total Reports:* {total}")
    st.sidebar.markdown(f"🔥 *Current Streak:* {streak} days")
    tokens = get_user_tokens(st.session_state.username)
    st.sidebar.markdown(f"💰 *Tokens:* {tokens}")

    # Progress bar for tokens
    max_tokens = 50  # Example goal
    st.sidebar.write("🎯 *Progress towards goal*")
    st.sidebar.progress(min(tokens / max_tokens, 1.0))

    # badges
    if total >= 1:
        st.sidebar.markdown("🏅 First Report")
    if tokens >= 50:
        st.sidebar.markdown("🥉 50+ tokens")
    if tokens >= 100:
        st.sidebar.markdown("🥈 100+ tokens")
    if tokens >= 200:
        st.sidebar.markdown("🥇 200+ tokens")

def show_leaderboard_sidebar():
    reports = load_reports()
    counts = {}
    for r in reports:
        if not isinstance(r, dict):
            continue
        user = r.get("username", "Unknown")
        counts[user] = counts.get(user, 0) + 1
    if not counts:
        return
    st.sidebar.markdown("## 🏆 Top Contributors")
    sorted_users = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:5]
    medals = ["🥇","🥈","🥉"]
    for idx, (user, cnt) in enumerate(sorted_users, start=1):
        medal = medals[idx-1] if idx <= 3 else "•"
        st.sidebar.write(f"{medal} *{user}* — {cnt} reports")

# -------------------- MAIN APP -------------------- #
def main_app():
    st.sidebar.success(f"Logged in as: {st.session_state.username}")
    show_user_stats_sidebar()
    show_leaderboard_sidebar()

    if st.sidebar.button("🚪 Logout"):
        st.session_state.logged_in = False
        st.session_state.username = ""
        time.sleep(0.2)
        st.rerun()

    tab1, tab2, tab3 = st.tabs(["📝 Report Issue", "📂 View Reports", "🗺 Map View"])
    with tab1:
        show_report_issue()
    with tab2:
        show_view_reports()
    with tab3:
        show_map_view()

# -------------------- ROUTER -------------------- #
if not st.session_state.logged_in:
    page = st.radio("Select Page", ["Login", "Sign Up"])
    if page == "Login":
        show_login()
    else:
        show_signup()
else:
    main_app()