import base64
from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="crisp: interactive physics showcase",
    page_icon="☄️",
    layout="wide",
)

_css_path = Path(__file__).parent / "assets" / "custom.css"
if _css_path.exists():
    st.markdown(f"<style>{_css_path.read_text()}</style>", unsafe_allow_html=True)

from screens import cross_sections, home, nuclear_decays, propagation  # noqa: E402

home_page = st.Page(home.render, title="Home", icon="🏠", default=True, url_path="home")
xsec_page = st.Page(
    cross_sections.render, title="Cross-Section Explorer", icon=":material/target:", url_path="cross-sections",
)
decay_page = st.Page(
    nuclear_decays.render, title="Nuclear Decay Explorer", icon=":material/orbit:", url_path="nuclear-decays",
)
prop_page = st.Page(
    propagation.render, title="Cosmic Journey Simulator", icon=":material/rocket_launch:", url_path="propagation",
)

# Let Home's demo cards switch_page() to the right target without re-importing.
st.session_state["_page_cross_sections"] = xsec_page
st.session_state["_page_nuclear_decays"] = decay_page
st.session_state["_page_propagation"] = prop_page

# `st.navigation`'s automatic page list occupies a reserved slot always
# pinned to the top of the sidebar, regardless of script call order --
# regular st.sidebar content can never be placed above it, only below (this
# was tried and confirmed by inspecting the live DOM, not assumed). Hiding
# the automatic list (position="hidden") and building the sidebar entirely
# out of regular elements -- brand block, then st.page_link nav items -- is
# the only way to get full control over what appears above the nav and to
# use custom (Material) icons instead of the built-in emoji-only ones.
nav = st.navigation([home_page, xsec_page, decay_page, prop_page], position="hidden")

_logo_path = Path(__file__).parent / "assets" / "crisp_logo.svg"
if _logo_path.exists():
    _logo_b64 = base64.b64encode(_logo_path.read_bytes()).decode()

    _brand_html = f"""
    <div class="brand-block">
        <img src="data:image/svg+xml;base64,{_logo_b64}" alt="crisp logo">
        <div class="brand-text">
            <span class="brand-name">CRISP</span>
            <span class="brand-tagline">interactive physics showcase</span>
            <span class="brand-links">
                <a href="https://leonel-morejon.org/" target="_blank">Leonel Morejón</a>
                <a href="https://github.com/mohller/crisp" target="_blank">GitHub</a>
            </span>
        </div>
    </div>
    """
    st.markdown(_brand_html, unsafe_allow_html=True)  # header above every page's main content

    with st.sidebar:
        st.markdown(f'<div class="sidebar-brand">{_brand_html}</div>', unsafe_allow_html=True)
        st.page_link(home_page, label="Home", icon=":material/home:")
        st.page_link(xsec_page, label="Cross-Section Explorer", icon=":material/target:")
        st.page_link(decay_page, label="Nuclear Decay Explorer", icon=":material/orbit:")
        st.page_link(prop_page, label="Cosmic Journey Simulator", icon=":material/rocket_launch:")
        st.divider()


@st.cache_resource(show_spinner=False)
def _warm_default_demo_state():
    """Runs once per worker process: builds the one cached InteractionCore
    and primes it with a query for the default nuclide, so Panel 3's first
    visitor doesn't hit a cold multi-second build.
    """
    from crisp_adapter import decays as decays_adapter
    from crisp_adapter import propagation as prop_adapter

    decays_adapter.get_decay_table()
    source = prop_adapter.GroupSpec(kind="species", species=(26, 56))
    target = prop_adapter.GroupSpec(kind="mass_range", mass_range=(1, 55))
    prop_adapter.compute_arrival(source, target, prop_adapter.SUGGESTED_ENERGY_EV[(26, 56)])
    return True


_warm_default_demo_state()

nav.run()
