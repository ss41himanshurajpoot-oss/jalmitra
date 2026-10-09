import streamlit as st

from ui import inject_css
from i18n import initialize_language, language_selector, tr

st.set_page_config(
    page_title="JalMitra · Smart irrigation",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="expanded",
)
initialize_language()
inject_css()
language_selector()

pages = st.navigation(
    [
        st.Page("views/farmer.py", title=tr("page_farmer"), icon="🌱", default=True),
        st.Page("views/operator.py", title=tr("page_operator"), icon="⚡"),
        st.Page("views/impact.py", title=tr("page_impact"), icon="🌍"),
    ],
    position="sidebar",
)
pages.run()
