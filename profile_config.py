"""Profile configuration for KAIF-RIZVI's Neofetch GitHub README."""

GITHUB_USERNAME = "KAIF-RIZVI"

# Optional birthday (YYYY-MM-DD) if you add an Uptime row later
BIRTHDAY = "2006-01-01"

TERMINAL_HEADER = "kaif@rizvi"
RIGHT_COL_WIDTH = 66

# Left-side ASCII art file (used verbatim)
ASCII_ART_PATH = "image.txt"

SYSTEM_INFO = [
    ("OS", "Windows 11, Android 16, macOS"),
    ("Uptime", "{uptime}"),
    ("Education", "B.Tech. Computer Science & Engineering"),
    ("Host", "KCC Institute of Technology & Management"),
    ("Location", "New Delhi, India"),
    ("Role", "Software Engineer | AI/ML Engineer"),
    ("IDE", "VS Code"),
]

LANGUAGES_INFO = [
    ("Languages.Programming", "C++, Python, JavaScript, SQL"),
    ("Languages.Web", "HTML, CSS, React.js, FastAPI"),
    ("Languages.Database", "MySQL, PostgreSQL, Qdrant, Redis"),
    ("Languages.Real", "English, Hindi"),
]

FOCUS_INFO = [
    ("Focus.AI", "ML, Deep Learning, LLMs, NLP"),
    ("Focus.Engineering", "DSA, System Design, Software Engineering"),
    ("Focus.Building", "AI Systems, Code Intelligence, Automation"),
]

PROFESSIONAL_INFO = [
    ("Organization", "OriginX Labs"),
    ("Designation", "Founder & CEO"),
    ("Projects.Featured", "OpenELARA, OriginX Labs"),
    ("Research", "AI/ML & Software Engineering"),
]

CONTACT_INFO = [
    ("Email.Personal", "kaiferizvi2006@gmail.com"),
    ("GitHub", "github.com/KAIF-RIZVI"),
    ("LinkedIn", "linkedin.com/in/mohdkaifrizvi"),
]

# Fallback stats used when rendering offline (--render-only) before first GitHub Action run
DEFAULT_STATS = {
    "repos": 9,
    "contributed": 9,
    "top_langs": "C++, Python",
    "loc_add": 64200,
    "loc_del": 11800,
}

THEMES = {
    "dark": {
        "bg": "#161b22",
        "border": "#30363d",
        "text": "#c9d1d9",
        "ascii": "#c9d1d9",
        "key": "#ffa657",
        "value": "#a5d6ff",
        "dot": "#6e7681",
        "header": "#c9d1d9",
        "add": "#3fb950",
        "del": "#f85149",
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "text": "#24292f",
        "ascii": "#24292f",
        "key": "#bc4c00",
        "value": "#0550ae",
        "dot": "#afb8c1",
        "header": "#24292f",
        "add": "#1a7f37",
        "del": "#cf222e",
    },
}
