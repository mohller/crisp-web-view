import streamlit as st


def render():
    st.markdown(
        """
<div style="text-align:center; padding: 0.5rem 0 1.5rem 0;">
    <h1 style="margin-bottom:0.5rem;">Watch a Cosmic Ray Fall Apart</h1>
    <p style="max-width:720px; margin:0 auto; color: var(--site-text-muted);">
        When an ultra-high-energy cosmic ray (a bare atomic nucleus, sometimes as
        heavy as iron) travels across the universe, it doesn't arrive unchanged.
        Photons from the cosmic microwave background and the extragalactic
        background light hit it hard enough to fragment it, and unstable isotopes
        decay along the way. <a href="https://github.com/mohller/crisp" target="_blank"><code>crisp</code></a>
        is a Python package that computes this exactly: it assembles the relevant
        cross sections, photon fields, and decay data into a transport equation
        and solves it as a matrix exponential, no Monte Carlo simulation required.
    </p>
    <div class="tags" style="justify-content:center;">
        <span class="tag">UHECR Propagation</span>
        <span class="tag">Nuclear Cascade Transport</span>
        <span class="tag">Photodisintegration</span>
        <span class="tag">Exact Phase-Type Distributions</span>
        <span class="tag">Extragalactic Background Light</span>
    </div>
</div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("Install crisp yourself"):
        st.code("pip install crisp-pypi", language="bash")
        st.markdown(
            "Source: [github.com/mohller/crisp](https://github.com/mohller/crisp) · "
            "API docs: [documentation](https://leonel-morejon.org/crisp/crisp.html) · "
            "Method paper: Morejon & Kampert, *Astronomy & Astrophysics* (2026), "
            "[doi:10.1051/0004-6361/202557405](https://doi.org/10.1051/0004-6361/202557405) · "
            "Author: [leonel-morejon.org](https://leonel-morejon.org/)"
        )

    st.divider()
    st.subheader("Pick a demo")

    col1, col2, col3 = st.columns(3)
    with col1:
        with st.container(border=True):
            st.markdown("#### :material/target: Cross-Section Explorer")
            st.markdown("How photons break nuclei apart. Pick a nuclide, overlay physics models, "
                        "watch the giant dipole resonance.")
            if st.button("Open →", key="home_xsec", width="stretch"):
                st.switch_page(st.session_state["_page_cross_sections"])
    with col2:
        with st.container(border=True):
            st.markdown("#### :material/orbit: Nuclear Decay Explorer")
            st.markdown("Which nuclei are radioactive, and what do they decay into? "
                        "Browse half-lives on a Segrè chart.")
            if st.button("Open →", key="home_decay", width="stretch"):
                st.switch_page(st.session_state["_page_nuclear_decays"])
    with col3:
        with st.container(border=True):
            st.markdown("#### :material/rocket_launch: Cosmic Journey Simulator")
            st.markdown("Inject a nucleus at a chosen energy and watch it fragment as it "
                        "propagates across cosmic distances.")
            if st.button("Open →", key="home_prop", width="stretch"):
                st.switch_page(st.session_state["_page_propagation"])
