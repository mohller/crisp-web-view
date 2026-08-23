# Interactive Showcase Website for `crisp`

## Context

`github.com/mohller/crisp` (PyPI: `crisp-pypi`, by Leonel Morejon, Uni Wuppertal) is **not** a CSS/UI framework — it's a Python scientific package that computes ultra-high-energy cosmic ray (UHECR) propagation physics: photodisintegration/photomeson cross sections, nuclear decay chains, and exact nuclear-cascade transport solved via matrix exponentials. This was confirmed by reading the actual repo (README, module list, `core.py`, `photonuclear_cross_sections.py`, `__init__.py`, `data/` contents) since the name suggested a CSS toolkit at first glance.

The goal is a modern website that lets visitors *interact* with a curated slice of crisp's real physics — not a static marketing page — so they build intuition for what the package does, runnable either locally or on a free-tier host with real compute.

Decisions already made with the user (do not re-litigate):
- **Architecture**: Streamlit (Python-only interactive dashboard), chosen over a custom React+FastAPI build and over a Pyodide/static-only approach — fastest path to a genuinely interactive, deployable app given crisp is pure-Python scientific code.
- **Scope**: a curated **3-demo MVP** (not all 5 of crisp's example notebooks), structured so more demos can be added later without restructuring.

Key facts from the actual source that shape this plan:
- `GDR_atlas`, `PSB_model`, `SimProp_model` (in `crisp/photonuclear_cross_sections.py`) and the decay data (`crisp/data/nucleardecays.py` + bundled `nubase2016.txt`) are **fully self-contained inside the package** — verified via the GitHub contents API (`PSB1976.csv`, `SimProp_models_*.csv/txt`, TALYS xsect files, `nubase2016.txt` all live under `crisp/data/`). **No network download is needed for the MVP.** Only `CRPropa_model`/`TabulatedDisintegration` (via `fetch_crpropa_tables()`) and `Photomeson` (via `fetch_astrophomes()`) need the CRPropa3-data/AstroPhoMes fetch — both out of MVP scope.
- `crisp.core.InteractionCore` is the expensive object: constructing it (rate tensors, FFT convolution, matrix assembly) takes real time depending on the `boosts` grid (library default `np.logspace(6, 14, 201)`); it must be built **once and cached**, never per-request. Per-query methods (`species_evolution_boost_range`, `cdf_boost_range`, `pdf_boost_range`) are cheap once the core exists, but still non-trivial for slider-drag-triggered reruns.
- `InteractionCore.energy_of_boost` / `boost_of_energy` let the UI expose physical energy (eV) instead of raw Lorentz factors.
- Hosting comparison: Hugging Face Spaces `cpu-basic` free tier = 2 vCPU/16GB RAM (Docker SDK); Streamlit Community Cloud free tier ≈ 1GB RAM; Render free tier = 512MB/0.1 CPU with 15-min sleep. This makes HF Spaces the right primary target for the one demo that needs real compute.

## The 3 MVP Demo Panels

Ordered cheap → heavy, doubling as a pedagogical arc (single interaction → single nuclide's fate → full cosmological journey):

1. **Cross-Section Explorer** — "How Photons Break Nuclei Apart." Pick a nuclide (Z, A) and overlay cross-section models (`GDR_atlas`, `PSB_model`, `SimProp_model`) via `cross_section_table`, log-log plot of σ(ε) vs photon energy. No `InteractionCore`, sub-100ms/query, fully reactive widgets.
2. **Nuclear Decay Explorer** — "Which Nuclei Are Radioactive?" Pick a nuclide; show half-life, decay channels/branching ratios, daughter nuclides, plus a small Segrè chart (N vs Z) highlighting the selection. Built only on `crisp.data.nucleardecays` — no `InteractionCore` needed, cheapest interactive panel after #1.
3. **Cosmic Journey Simulator** — "How Far Can a Nucleus Travel?" Pick a source nuclide, injection spectral index α, and energy (eV); plot survival probability vs propagation distance L (`cdf_boost_range`/`pdf_boost_range`) and a stacked-area species breakdown at a chosen L (`species_evolution_boost_range`). Built on one cached `InteractionCore(xsec_model=PSB_model())`.

Deferred (not in MVP, but layout leaves room): photomeson/pion/neutrino production, `UHECR_statistics`, `extragalactic`, `source_models`.

## App Structure

```
crisp_web_view/
├── app.py                      # entrypoint: theme/page config, st.navigation([...]) over screens/*,
│                                #   shared header/footer, warms the default InteractionCore + decay table at startup
├── screens/
│   ├── home.py                 # what crisp is, why UHECR propagation matters, pip install, paper link,
│   │                            #   3 demo cards (cheap→heavy order)
│   ├── cross_sections.py       # Panel 1 UI
│   ├── nuclear_decays.py       # Panel 2 UI
│   └── propagation.py          # Panel 3 UI
├── crisp_adapter/               # ONLY layer that imports `crisp` directly — screens/* never do
│   ├── nuclides.py             # Z<->symbol table, curated presets (p, He-4, N-14, Fe-56), option lists
│   ├── xsec.py                 # build_model(name) [cache_resource]; query_cross_sections(...) [cache_data]
│   ├── decays.py                # get_decay_table() [cache_resource]; lookup_nuclide(Z, A) [cache_data]
│   └── propagation.py           # get_core(config_key) [cache_resource]; survival_curve(...),
│                                 #   population_breakdown(...) [cache_data]; WEB_BOOST_GRID (reduced grid)
├── viz/
│   ├── theme.py                 # shared Plotly template (log axes, palette, hover mode) — apply dataviz skill
│   ├── xsec_plots.py
│   ├── decay_plots.py
│   └── propagation_plots.py
├── .streamlit/config.toml       # [theme] dark base, accent colors, enableCORS=false (needed under HF iframe)
├── assets/custom.css            # card-style Home layout, chart spacing, styled st.metric KPIs
├── Dockerfile                   # see deployment section — no data-prefetch layer needed for MVP
├── requirements.txt              # crisp-pypi, streamlit, plotly (numpy/scipy/pandas pulled transitively)
├── README.md                     # HF Spaces YAML frontmatter: sdk: docker, app_port: 8501
└── .dockerignore
```

Enforce one rule throughout: `screens/*.py` call into `crisp_adapter/*` and pass results to `viz/*` figure builders — they never touch `crisp` directly. This keeps Streamlit's rerun-per-interaction model away from expensive package internals and keeps the adapter layer testable headlessly (`tests/test_adapters.py`, no Streamlit needed).

Use the current `st.Page`/`st.navigation` API (not the legacy `pages/` folder) so `app.py` retains control of shared chrome and explicit page ordering/icons.

## Caching Strategy

- `st.cache_resource`: `get_decay_table()`, `build_model(name)` (one instance per model name), `get_core(config_key)` (the one `InteractionCore`, keyed on a small hashable config tuple, never on the model object itself).
- `st.cache_data`: `query_cross_sections(model_name, Z, A, eps_tuple)`, `survival_curve(...)`, `population_breakdown(...)` — critical on Panel 3 so slider drags don't repeat matrix-exponential work.
- Cap `WEB_BOOST_GRID` well below the library's 201-point default (~50–60 points) for interactive responsiveness; keep it as a named, documented constant so it's obvious how to restore research-grade resolution later.
- At `app.py` module load (runs once per worker), warm the default `InteractionCore` and one `survival_curve` call for the default nuclide (Fe-56) so Panel 3's first paint isn't a blank spinner. Don't warm every model combination — just the one default.
- Prefer discrete presets/number inputs over continuous-drag sliders for propagation distance L if live matrix-exponential calls prove too slow for smooth dragging.

## Data Handling

No prefetch needed for the MVP — everything Panels 1–3 use ships inside `crisp-pypi`. If `CRPropa_model`/`Photomeson` are added later, prefetch at **Docker build time** (a `RUN python -c "from crisp.data_download import fetch_crpropa_tables; fetch_crpropa_tables()"` layer placed after dependency install but before app source `COPY`, with `CRPROPA_TABLES_PATH`/`ASTROPHOMES_PATH` env vars set explicitly) — never on cold start. Keep `data_setup/prefetch.py` as the place for this, unused for now.

## Deployment

**Primary: Hugging Face Spaces, Docker SDK, `cpu-basic` free hardware.** 2 vCPU/16GB RAM comfortably covers `InteractionCore` construction and holding it cached in memory; the Docker SDK (vs. native Streamlit SDK) keeps the same Dockerfile usable locally or on any other host. Needs: HF YAML frontmatter in `README.md` (`sdk: docker`, `app_port: 8501`), `CMD` running `streamlit run app.py --server.address=0.0.0.0 --server.port=8501 --server.headless=true`, and `server.enableCORS=false` in `.streamlit/config.toml` for HF's iframe embedding.

**Fallback: Streamlit Community Cloud** (zero-Docker, git-push deploy) — its ~1GB RAM is tight for Panel 3, so if used, shrink `WEB_BOOST_GRID` further and pin Panel 3 to one default config, or show a "run locally / see HF Spaces for full resolution" note. Render's free tier (512MB/0.1 CPU, sleeps after 15 min) is not viable for Panel 3 — usable only as a fallback for Panels 1–2 with Panel 3 disabled.

**Local dev**: `python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && streamlit run app.py` — no prefetch step required.

## Visual/UX Direction

- Dark-base theme via `.streamlit/config.toml` `[theme]` (deep blue/violet primary, warm accent, "Inter" font) — fits an astrophysics showcase and reads well as "modern."
- Small `assets/custom.css` injected once in `app.py` for card-style Home demo links, chart spacing, and `st.metric` KPI styling (e.g., "survival probability at L" as a headline number on Panel 3).
- Consistent Plotly template in `viz/theme.py` (log-log grids, unified hover, colorblind-safe multi-model palette) — **load the `dataviz` skill when actually building these figures**, since 3 pages of related physics plots should read as one visual system, not ad hoc per-page choices.
- Nuclide picker as a constrained `st.selectbox` sourced from the active model's actual supported nuclide list (never free-text Z/A, to avoid runtime errors on unsupported nuclides), labeled with element symbol + mass number (e.g. "⁵⁶Fe"), plus curated preset buttons (p, He-4, N-14, Fe-56).
- Each demo page gets a collapsible "Physics behind this panel" expander with `st.latex` (decay law, transport equation, reaction notation) and 2–3 plain-language sentences, citing Morejon & Kampert (A&A, 2026) and linking to the paper and `github.com/mohller/crisp`.

## Verification

- `crisp_adapter/*` functions should be exercised headlessly first (plain Python, no Streamlit) to confirm real signatures/behavior against the installed `crisp-pypi` version before wiring UI — the exact method signatures above come from reading GitHub source and should be re-checked against whatever version actually installs.
- Run `streamlit run app.py` locally and manually click through all 3 panels: confirm Panel 1 renders overlaid cross-section curves instantly, Panel 2's nuclide picker + Segrè chart respond instantly, Panel 3's first paint uses the warmed cache (no long blank spinner) and subsequent distance/nuclide changes stay responsive.
- Build the Docker image locally (`docker build . && docker run -p 8501:8501 ...`) and re-check all 3 panels behave identically before pushing to HF Spaces.
- Deploy to HF Spaces and confirm the live Space loads and all 3 panels work under the iframe (CORS setting).

---

## Implementation notes (verified against installed `crisp-pypi==0.3.0`)

These correct/refine a few details above after exercising the real package (Python 3.14, installed in a venv outside the project dir since the project lives on a vfat drive with no symlink support):

- `GDR_atlas`, `PSB_model`, `SimProp_model` all construct with no required args and expose `.nuclei` as a `list[(Z, A)]`. `cross_section(eps, Z, A)` takes `eps` in MeV and returns mb.
- `crisp.core.get_nucid((Z, A))` / `get_ZA(nucid)` use the encoding `nucid = A*100 + Z` (confirmed: neutron `(0,1)` ↔ 100, triton `(1,3)` ↔ 301).
- `crisp.data.nucleardecays.NuclearDataTable()` takes no required args; `.prepare_decay_table()` returns `dict[nucid -> {"decay_time": float_seconds, "channels": [[branching_ratio, *daughter_nucids_or_-1], ...]}]`; `.get_stable_species(Amax=...)` returns `list[(Z, A)]`.
- `InteractionCore(xsec_model=PSB_model(), boosts=np.logspace(6, 14, 60))` builds in ~2.2s (vs. the library's 201-point default). No `target_photons` needs to be passed explicitly — it defaults to the CMB photon density (`cmb_photon_density_GeVcm3`) internally.
- To evaluate a propagation scenario: call `ic.get_distribution_parameters(mass_lims=(A, 0), injection_type=('only species', (Z, A)), absorption_type=('only mass', []))` → `(alpha, mass_range, true_range, reduced_tensor)`, then `ic.species_evolution_boost_range(L_array, alpha=alpha, mass_range=mass_range, true_range=true_range, boost_range=[boost])` where `boost = ic.boost_of_energy((Z, A), energy_eV / 1e9)`. Passing a single-element `boost_range` collapses the boost axis so the result is directly usable. Result shape is `(1, len(L), len(true_range) + 1)` — the last column is a bookkeeping "escaped/absorbed" state, not a real species.
- **Energy range that actually shows interesting physics** for Fe-56 with this reduced grid: survival is ~1.0 (no interaction) below ~1e19 eV, transitions smoothly from ~1 to 0 across L = 1–10,000 Mpc around **1e20 eV**, and is already fully disintegrated at 1e21+ eV. The energy slider/preset should default near 1e20 eV and span roughly 1e19–1e21 eV to stay in the interesting regime.
- `GDR_atlas.nuclei` includes entries up to Z=136, which aren't real elements (systematics extrapolation) — the nuclide picker must restrict to a curated Z range (roughly 1–30, i.e. H–Zn) intersected with whatever the active model actually supports, not the raw `.nuclei` list.

## Bugs found and fixed during implementation (via headless testing, not manual clicking)

No browser automation (`chromium-cli`, `playwright`) was available in this environment, so the app was driven with Streamlit's own official `streamlit.testing.v1.AppTest` — it actually executes `app.py`/each screen's `render()` and simulates real widget interactions (button clicks, slider drags, selectbox changes), which caught two real bugs that a static read of the code would have missed:

1. **Keyed-widget-owns-its-state**: a preset button handler doing `st.session_state["x"] = value` has no effect on a *different* widget's displayed value if that widget was given its own separate `key=` (e.g. a selectbox with `key="x_select"` reading `index=...` computed from `st.session_state["x"]`) — once a widget has a `key`, Streamlit treats that key as owned by the widget itself on every subsequent rerun, and a manually-computed `index=`/`value=` argument is only honored the very first time. Fix applied throughout: give the widget the *same* key as the semantic session-state variable itself (e.g. the cross-section/decay nuclide selectbox is `key="xsec_nuclide"` / `key="decay_nuclide"` directly, and the propagation energy slider is `key="prop_energy_slider"` directly), seed it once with `st.session_state.setdefault(...)`, and have preset buttons write straight to that same key *before* the widget is instantiated later in the same script run.
2. **Nuclear Decay Explorer's stable-nuclide gap**: `crisp.data.nucleardecays.NuclearDataTable().prepare_decay_table()` only contains entries for *unstable* nuclides — a stable pick like Fe-56 has no row. The picker's `options` list was originally built only from that table (`get_tracked_nuclides()`), so selecting a stable preset (Fe-56, proton, He-4) set a value outside the selectbox's own option list, which silently fell back to whatever option happened to be first (tritium) instead of erroring. Fixed by adding `crisp_adapter.decays.get_selectable_nuclides()` (tracked ∪ stable, curated) and using that as the picker's option universe, so a stable pick correctly shows "stable, no decay channels" instead of silently substituting the wrong nuclide.

Also fixed along the way: `st.Page(..., icon="①")` raises `StreamlitAPIException` (circled-digit characters aren't valid "emoji" per Streamlit's validator) — switched to keycap emoji (`1️⃣`/`2️⃣`/`3️⃣`); and `use_container_width=True` is deprecated across `st.button`/`st.plotly_chart` in the installed Streamlit version (1.61) in favor of `width="stretch"`.

`AppTest.switch_page()` only supports legacy file-based pages, not the `st.Page(callable)` functions this app uses with `st.navigation` — multi-step interaction testing was done by pointing `AppTest.from_file()` at tiny one-line wrapper scripts that import and call a single screen's `render()` directly, bypassing the navigation shell. The navigation shell itself was separately smoke-tested by running the real `streamlit run app.py` server and hitting `/_stcore/health` plus checking server logs for tracebacks.

**Not verified in this environment**: Docker wasn't available, so the `Dockerfile` build itself was not test-built — only reasoned through (standard `pip install -r requirements.txt` + `streamlit run` pattern, versions pinned to what was actually installed and tested: `crisp-pypi==0.3.0`, `streamlit==1.61.1`, `plotly==6.9.0`). Build and run it locally before deploying to Hugging Face Spaces.

## Post-MVP addition: choosing the ending species (Panel 3)

Panel 3 now lets you pick what you're tracking, not just watch the source
nuclide survive. `crisp_adapter/propagation.py`'s `propagate(z, a, energy_ev)`
was reworked to cache the *full* `(n_L, n_species)` population-evolution
matrix on `(z, a, energy_ev)` alone — dragging the distance slider or
switching which species you're inspecting is then a free array lookup
(`PropagationResult.species_curve` / `.mass_range_curve` / `.snapshot_at`),
not a new matrix-exponential solve. Three ways to pick a target, per the
request that prompted this: a "Single nuclide" dropdown, a "Mass range"
pair of number inputs, or clicking a bar directly in the composition
snapshot chart (`st.plotly_chart(..., on_select="rerun")`, with each bar's
`(Z, A)` attached as Plotly `customdata` so the click handler doesn't need
to parse label text).

Deliberate framing choice: the target curve is the **instantaneous
population fraction of that species vs. L** (it can rise then fall as
fragmentation continues), not a monotonic "cumulative arrival probability"
— the latter would need reconstructing the transport matrix with the target
as a true absorbing boundary (`get_distribution_parameters(absorption_type=
('only species'/'only mass', ...))`), a different physics question. The
chosen framing reuses the same no-absorption matrix already needed for the
source survival curve and the composition snapshot, so one solve answers
all three views; it was judged the better fit for "what does the mix look
like at distance L" as asked, but a cumulative-arrival mode is a natural
follow-up if that turns out to be what's wanted instead.

Not independently verified: click-to-select specifically, since no browser
automation was available in this environment (see "Bugs found..." above) —
`AppTest` has no driver for Plotly's `on_select` click events, so this path
was verified by code review (the selection-state shape documented in
Streamlit's own `PlotlyState`/`PlotlySelectionState` TypedDicts) and by
confirming every other code path around it (dropdown and mass-range modes,
source-switch clamping of a stale target) via `AppTest`. Worth a manual
click-through before relying on it.

## Panel 3 redesign: exact arrival-distance PDF, adaptive distance axis

Superseded the population-fraction-curve approach above per explicit
follow-up feedback: show the actual hitting-time distribution
`InteractionCore.pdf_boost_range` computes (probability density of the
distance L at which a nucleus first becomes a member of a user-chosen
*target* group, having started as a user-chosen *source* group), and never
use a fixed distance axis — always locate the window that actually contains
the distribution first.

**Both source and target are now real user inputs**, each either a single
nuclide or a mass range (`crisp_adapter.propagation.GroupSpec`), via
`_group_picker()` in `screens/propagation.py`. This maps onto
`InteractionCore.get_distribution_parameters(injection_type=..., absorption_type=...)`
— which, discovered empirically, is **inconsistent about the shape it wants
for `'only species'`**: `injection_type` compares with `!=` against a bare
`(Z, A)` tuple, but `absorption_type` checks `in` against a *list* of
`(Z, A)` tuples; passing a bare tuple as the absorption target silently
matches nothing (Python iterates its two ints, neither equal to a `(Z, A)`
pair) rather than raising — `GroupSpec.to_crisp_group(core, role)` exists
specifically to get this right per role, and this was caught by testing,
not by reading the docstring (which doesn't mention the difference).

**Adaptive distance axis**: `compute_arrival()` first runs a coarse
`cdf_boost_range` scan over a deliberately huge net (`COARSE_SEARCH_GRID_MPC`,
12 decades, 1e-4 to 1e8 Mpc) to find the asymptotic total arrival
probability `p_total`, then locates the 0.5th/99.5th percentile distances by
interpolating that coarse CDF, pads by 3x on each side, and *only then*
computes the actual fine-resolution PDF/CDF plotted to the user — so the
distance axis is always sized to the real distribution instead of a
one-size-fits-all range that could clip a fast-disintegrating case down to
nothing or show 99% empty space for a slow one. Verified this window is
correct via a numerical sanity check: `trapz(pdf, l_grid) ≈ cdf[-1] - cdf[0]`
over the located window agreed to 3 decimal places in testing.

**Two distinct degenerate cases**, both caught with a specific message
rather than plotting nonsense: (1) the target removes *nothing* from the
source's cascade (`len(true_range) == len(mass_range)`) -- e.g. target mass
outside what's reachable; (2) the source starts *entirely inside* the
target (e.g. target == source), which doesn't trip check (1) since a
species can legitimately be its own sole absorption state, but makes
crisp's own CDF formula degenerate to a trivial 1.0 at every L ("already
arrived at L=0") rather than raising -- this needed its own check
(`alpha_vec` restricted to the transient/non-target states sums to ~0).
This second case is exactly what shipped without being caught the first
time this panel was tested after the `to_crisp_group` role fix above --
worth remembering that "no exception" and "physically correct" are
different bars, especially for a formula degenerating gracefully to a
plausible-looking constant.

The old population-fraction "Composition at one distance" bar chart is kept
as a secondary, exploratory view (same no-absorption transport as the
original MVP), including the click-a-bar-to-set-target wiring -- it now
also drives the *target* picker rather than a plain curve overlay, and its
own distance slider is bounded to whatever adaptive window the current
arrival computation found (or a fallback default range when no target is
set yet), rather than a fixed range either.

## Panel 3 addition: selectable nuclear model and EBL photon field

Both were previously hardcoded inside `get_core()` (`PSB_model`, CMB only)
with no UI exposure. `crisp_adapter.propagation.PhysicsConfig` (frozen
dataclass: `xsec_model`, `ebl_model`) now flows through `get_core`,
`available_nuclides`, `compute_arrival`, and `composition`, and two
selectboxes at the top of the panel drive it.

**Nuclear (cross-section) model** — `XSEC_MODEL_BUILDERS` offers `PSB
(1976)` and `SimProp` only, **not** `GDR_atlas`. Measured directly: GDR_atlas
carries 8,980 nuclei (vs. ~51 for the other two, from its systematics-atlas
extrapolation -- see the earlier nuclide-picker curation note), and building
`InteractionCore` from it was still running after 90+ seconds and climbing
memory before being killed. It's a fine choice in the Cross-Section Explorer
(a single `.cross_section()` call, no transport matrix), just not for a
matrix that has to be assembled once per config here.

**Photon background field** — `EBL_MODEL_SPLINES` offers the CMB alone
(unchanged default) plus three EBL models bundled in `crisp/data/`
(Gilmore 2012, Saldaña-López 2021, Andrews 2018) as `RectBivariateSpline`
objects over (energy, redshift), loaded once at import time by
`crisp.background_photon_models`, no fetch needed. `_make_ebl_photon_field()`
wraps one into the GeV/cm³ callable `InteractionCore.target_photons` wants,
always evaluated at z=0 (present-day EBL — consistent with this panel's
existing no-redshift, straight-line simplification), and explicitly zeroes
any query outside the spline's tabulated energy domain rather than trusting
`RectBivariateSpline`'s unbounded polynomial extrapolation there.

This isn't a cosmetic addition: verified that at 3e19 eV, Fe-56 → any
lighter mass has a CDF of essentially 0 out to 1000 Mpc against the CMB
alone, but reaches ~65% by L=100 Mpc once Gilmore12 EBL is added at the
same energy — matching the standard UHECR-literature point that EBL photons
(≈eV in the lab frame, vs. the CMB's ≈meV) need far less Lorentz boost to
reach the giant-dipole resonance in the nucleus rest frame, so EBL opens up
photodisintegration at energies where CMB alone wouldn't touch a nucleus.
Exercised this in the UI, not just standalone: lowering the energy slider
into that CMB-negligible regime correctly shows the "probability negligible"
warning with CMB only, then a proper arrival distribution appears the
moment an EBL model is selected, with no other input changed.

## Composition chart redesign: A-vs-Z nuclide chart, log colormap

The "Composition at one distance" panel was a horizontal bar chart of only
the top 7 species -- per direct feedback it "wasn't really showing much."
Replaced with `composition_nuclide_chart_figure()` in `viz/propagation_plots.py`:
every tracked species plotted as a square marker on mass number A (x) vs.
proton number Z (y), colored by population fraction on a **log** scale
(`NUCLIDE_CHART_LOG_FLOOR = -6`, using the same validated sequential blue
ramp as elsewhere in the app, `viz.theme.SEQUENTIAL_BLUE`) -- linear color
was rejected first since population fractions span many orders of magnitude
and a linear map made everything except the single dominant species read as
flat near-white. The source nuclide is outlined (not filled) so it stays
identifiable even after it fades to near-zero population at large L. Each
marker still carries `[Z, A, population]` as Plotly customdata, so the
existing click-to-set-target wiring in `screens/propagation.py` needed no
changes at all -- only the figure function changed.

Since no browser automation is available in this environment (established
earlier), this one was verified by literally rendering it: `kaleido` plus
`plotly_get_chrome` (a lightweight bundled Chromium, distinct from the
node/playwright/chromium-cli stack that's genuinely unavailable here) let
Plotly figures export to PNG, which caught a real bug `AppTest` couldn't --
a stray "trace 0" legend entry overlapping the colorbar title, from the
main scatter trace not being marked `showlegend=False` (Plotly gives every
unnamed trace a legend entry by default once more than one trace is
present; the source-highlight trace was already correctly marked, the main
one wasn't). Confirmed the fix visually, then re-rendered at increasing L
for the same source to confirm the color hot-spot actually migrates from
the source down toward lighter fragments as the cascade progresses, rather
than the map being static/miswired.

## EBL labeling, brand header/logo, and site-matching theme

Three follow-up requests: (1) the EBL dropdown didn't make clear that
picking an EBL model *adds* it to the CMB rather than replacing it; (2) the
crisp logo should appear on every page; (3) the overall look should be
closer to the package author's own site, https://leonel-morejon.org/.

**EBL labeling** — `crisp_adapter/propagation.py`'s `EBL_MODEL_SPLINES` keys
changed from `"None (CMB only)"` / `"Gilmore 2012"` to `"CMB only"` /
`"CMB + EBL (Gilmore 2012)"` etc., so the always-on CMB is stated in every
option label, not just in a tooltip. `PhysicsConfig`'s default and the
selectbox's own label (`"Photon background (CMB + EBL)"`) updated to match.

**Brand header + logo** — fetched `doc/crisp_logo_light.svg` from the crisp
repo (verified by inspecting fill/stroke colors across all three variants:
`crisp_logo.svg`/`crisp_logo_dark.svg` are black-ink `#000000`, for light
backgrounds; `crisp_logo_light.svg` is white-ink `#ffffff`, the one that's
actually visible on this app's dark background — the "_light"/"_dark"
naming refers to which background the logo is *for*, not the ink color, so
this needed checking rather than guessing from the filename). Saved to
`assets/crisp_logo.svg`, base64-inlined into a `.brand-header` block
rendered in `app.py` *before* `nav.run()` — since `st.navigation`/`Page.run()`
just executes the selected page's function inline at that point in the
script, anything rendered earlier in `app.py` persists across every page
render, which is what makes one header definition cover all four pages
without duplicating it per-screen.

**Site-matching theme** — fetched the real `styles.css` from
leonel-morejon.org directly (`curl`, not just an AI summary of the page,
which had only offered vague "likely #FFFFFF" guesses) and pulled its exact
dark-mode CSS custom properties: `--bg:#0f172a`, `--bg-alt:#1e293b`,
`--text:#e2e8f0`, `--text-muted:#94a3b8`, `--accent:#60a5fa`,
`--border:#334155`, font stack `system-ui, -apple-system, "Segoe UI",
Roboto, "Helvetica Neue", Arial, sans-serif`. Applied to
`.streamlit/config.toml`'s `[theme]` block, `viz/theme.py`'s Plotly surface/
text/gridline tokens and the sequential blue ramp, and `assets/custom.css`
(font stack override, `.tag` pills and `.card` hover lift matching the
site's own `.tag`/`.card` rules). The categorical hue *order* from the
dataviz skill's validated palette was kept for the rest of the multi-series
slots (orange/aqua/yellow/...) — only slot 1 (blue) was swapped to the
site's accent — since re-validating a whole new palette against this
background was out of scope for a branding pass; revisit if a chart ever
shows a colorblind-ambiguous pair in practice. Home's hero section was
rewritten to mirror the site's own hero structure (H1 + lead paragraph +
pill-tag row of research topics), and its old page-level `st.title()` was
dropped since the new persistent header already states the brand name.

**Verification**: no browser automation tool was available, but `kaleido`'s
bundled Chrome (installed earlier for the nuclide-chart work) could be
driven directly via the Chrome DevTools Protocol for full-page screenshots
of the *actual running Streamlit server* (not just isolated Plotly
figures) -- `websockets` (already available) plus `requests` against
`chrome --remote-debugging-port`, navigate + real wall-clock wait +
`Page.captureScreenshot`, since headless Chrome's own `--screenshot` CLI
flag captures before Streamlit's WebSocket-delivered content finishes
loading and returns a placeholder-skeleton page. This full-page rendering
caught a second real bug beyond the three requested changes: `viz/theme.py`'s
shared `apply_layout()` was unconditionally forcing `type="linear"` on
every axis, which silently broke the Nuclear Decay Explorer's branching-
ratio bar chart -- Plotly coerced the categorical species-label axis to
numeric and the bars vanished (visible only as an empty plot with `0/2/4`
y-ticks). Neither `AppTest` (doesn't render Plotly) nor the earlier kaleido
checks (only ever used on the propagation charts, which are all genuinely
numeric axes) had exercised this path. Fixed by only setting `type="log"`
when explicitly requested and omitting the key otherwise, letting Plotly
auto-detect category vs. linear axes as it normally would. Confirmed fixed
by re-rendering both the isolated figure and the live page.

## Multi-column nuclide picker, larger sidebar logo

Two more follow-ups: the "or choose any nuclide" dropdowns needed too much
scrolling once nuclide lists ran into the hundreds, and the logo/links
should appear larger at the top of the sidebar (matching the earlier
header), not just above the page content.

**Multi-column picker** — `screens/widgets.py`'s new `nuclide_picker()`
replaces every plain `st.selectbox` nuclide chooser with an `st.popover`
containing one row per element (Z) and one button per tracked mass number
(A) in that row -- it reads like a compact nuclide chart and needs a
fraction of the scrolling a single-column list would. Bound to
`st.session_state[key]` the same way every other widget in this app is
(see the keyed-widget-owns-its-state note above), so preset buttons and
click handlers still work unchanged.

Checking actual list sizes first turned up a real pre-existing data-scope
issue: the Cross-Section Explorer's picker (union of all 3 xsec models'
`.nuclei`) had **938 entries**, and the Nuclear Decay Explorer's had 459.
The decay explorer's 459 are genuine NUBASE-characterized nuclides -- kept
as-is, now just organized into 30 element-rows instead of one long list.
The cross-section explorer's 938 turned out to be mostly noise: GDR
Atlas's `.nuclei` is a dense theoretical (Z, A) systematics grid (up to
~55 isotopes per element within Z<=30, including combinations nowhere
near the valley of stability), not a curated set -- confirmed by printing
its per-element isotope counts. The picker now offers only the PSB+SimProp
union (54 nuclides, matching what was already curated and sane), while GDR
Atlas stays fully selectable as a comparison-model overlay in "Compare
models" and is still evaluated at whatever nuclide gets picked -- its own
coverage check (already in place) is the safety net if a picked nuclide
ever falls outside it.

**Larger sidebar logo** — first attempt injected the logo via plain
`st.sidebar.markdown()` *before* `st.navigation(...)`/`nav.run()`, on the
assumption that sidebar content honors normal top-to-bottom script order.
It doesn't: `st.navigation`'s page list occupies a reserved slot always
pinned to the top of the sidebar regardless of call order, so that attempt
rendered *below* the nav list, not above it -- caught by screenshot, not
guessed. Streamlit has a dedicated API for exactly this, `st.logo()`,
which does render in the correct reserved region above the nav; switched
to that (`size="large"`, linked to the GitHub repo) with the name/tagline/
links kept as a supplementary `st.sidebar.markdown()` block right below
the nav (Streamlit's own ordering constraint, not a choice). Verified via
DOM inspection (not just a screenshot) that the CSS testid in this
Streamlit version is `stSidebarLogo`, not `stLogo` as the API name would
suggest, and that the reserved header slot is a fixed 60px tall sitting
flush at the viewport's top edge -- sizing the logo past ~48px pushes it
partly above y=0 and off-screen, found by comparing `getBoundingClientRect()`
coordinates before and after each size change rather than eyeballing a
screenshot alone.

**Screenshot methodology note**: partway through this pass, `Page.captureScreenshot`
with `captureBeyondViewport: true` + an explicit `clip` region (the pattern
used for every screenshot up to this point) turned out to spuriously clip
a few pixels off the top of the page -- this was mistaken for a real CSS
bug once, on the sidebar logo, before a side-by-side DOM check
(`getBoundingClientRect()` showing the element safely on-screen) proved
the element itself wasn't clipped. Switching to a plain `Page.captureScreenshot`
call with no `clip`/`captureBeyondViewport` args resolved it and was used
for the rest of this session's verification. Worth remembering: a
screenshot is a tool output like any other and can itself be wrong --
cross-check against the DOM before trusting a visual artifact as a real bug.

## Header restored, fully custom sidebar nav, em dash sweep, docs link

Follow-up feedback after the above: the main-content header (logo + links)
had been removed when branding moved to the sidebar in the previous pass --
wanted back, not replaced. The sidebar logo needed to be bigger with
"CRISP" capitalized, and the logo/name/links needed to sit **above** the
nav items, not below. The nav icons needed to look better. All em dashes
in on-page text needed to go. And the API docs page
(https://leonel-morejon.org/crisp/crisp/core.html) needed linking.

**Restored header + fixed sidebar ordering together**: getting links above
the nav turned out to need a structural change, not a CSS tweak. Streamlit
has no supported way to place regular content above `st.navigation`'s
automatic page list -- confirmed in the previous pass, where `st.logo()`
was the only element allowed in that reserved slot, and it only supports
one image and one link. The fix: call `st.navigation(pages, position="hidden")`
to suppress the automatic list entirely, then rebuild the sidebar by hand
in `app.py` with plain elements in the order wanted -- the brand block
first, then one `st.page_link(page, icon=...)` per page. Since this is now
just a regular script flow (not fighting a reserved slot), the sidebar
logo could go back to its natural size (72px, no more 48px ceiling from
the old `stSidebarHeader`'s fixed 60px slot) and the *same* brand HTML
(logo + `CRISP` + tagline + links) is reused for both the sidebar and the
restored main-content header via one shared `.brand-block` CSS class, with
a `.sidebar-brand .brand-block` override for the sidebar's larger, stacked
layout -- one Python string built once in `app.py`, rendered into both
places, so the two can't drift out of sync.

**Nav icons** -- swapped the emoji-keycap icons (`1️⃣`/`2️⃣`/`3️⃣`, chosen
in the very first pass mostly to dodge `st.Page`'s icon validator) for
Material Symbols via `st.page_link(..., icon=":material/...:")`, matched
to what each panel actually does: `:material/home:`, `:material/bolt:`
(photon impact, Cross-Section Explorer), `:material/science:` (Nuclear
Decay Explorer), `:material/rocket_launch:` (Cosmic Journey Simulator).
`st.page_link` also turned out to render the current page with active-state
styling automatically, which the old automatic nav list did too but the
hand-built replacement gets for free from the same widget.

**Em dashes** -- swept every `screens/*.py` and `viz/*.py` display string
(markdown bodies, `st.caption`/`st.help` text, chart titles, and the
`ArrivalUnavailable` exception messages surfaced via `st.warning`) and
rewrote each around a comma, colon, semicolon, or parenthetical instead of
deleting the dash outright, so no sentence lost its connective structure.
Left em dashes alone in `crisp_adapter/*.py` and `screens/widgets.py`
docstrings/comments -- those are source-code documentation, never rendered
in the running app, so they're outside "text shown in the pages." Verified
by extracting *rendered* markdown/caption text via `AppTest` and asserting
`"—" not in text` per page, rather than trusting the grep-and-eyeball pass
alone.

**Docs link** -- added `https://leonel-morejon.org/crisp/crisp/core.html`
in three places where it's actually relevant: Home's "Install crisp
yourself" expander (alongside the GitHub/paper links), the Nuclear Decay
Explorer's physics expander (where `InteractionCore`'s decay-table use is
mentioned), and the Cosmic Journey Simulator's physics expander (linked
directly on `InteractionCore.pdf_boost_range`, the method the whole panel
is built on) -- not added to the sidebar/header brand links, which
intentionally stay to just the two most general destinations (author site,
GitHub repo) rather than growing a long link list in a space that's meant
to stay compact.

## Doc link fix, 2x logo, sidebar text removed

Quick follow-up: the docs URL was wrong (`.../crisp/crisp/core.html` ->
`.../crisp/crisp.html`, fixed in all three places it was linked -- Home,
Nuclear Decay Explorer, Cosmic Journey Simulator), the logo needed to be
2x larger in both the sidebar and the main-content header, and the
separate "CRISP" text label in the sidebar needed to go since the logo
image already has that wordmark baked in (confirmed earlier by reading the
SVG source directly).

`.brand-block img` 44px -> 88px (main header), `.sidebar-brand .brand-block
img` 72px -> 144px. The sidebar's `.brand-name` span is now `display: none`
rather than removed from the markup -- the same `_brand_html` string in
`app.py` still renders into both the header and the sidebar, so hiding it
with a CSS override scoped to `.sidebar-brand` keeps that one-string-two-
places setup intact instead of forking it into two near-duplicate blocks.
The main header keeps its own "CRISP" text label (smaller logo there, so
the image's own wordmark reads less clearly) -- only asked to remove it
from the sidebar.

Worth a one-line note for future reference: at 144px the sidebar screenshot
briefly looked like it had "CRISP" written twice, which would have been a
real bug (the hidden span reappearing) -- checked via `getComputedStyle()`
on the actual span (`display: "none"`, confirmed) before concluding it was
just the SVG's own wordmark reading larger and clearer at 2x, not a
duplicate. Same lesson as the earlier screenshot-clipping false alarm:
check the DOM before trusting what a screenshot seems to show.

## Scale-correct squares, decay chart redesign, click-selection deep-dive

Three more requests: size the Cosmic Journey Simulator's composition
squares to the actual A/Z axis scale so they can't overlap; give the
Nuclear Decay Explorer's Segrè chart the same square-with-color-coding
treatment instead of dots; make the nuclide picker popover close itself
after a click.

**Scale-correct squares (both charts)** -- `go.Scatter` markers are sized
in *pixels*, never in data units, so the old approach could only ever
approximate "correctly scaled." Rebuilt both
`composition_nuclide_chart_figure` (propagation) and `segre_chart_figure`
(decays) on `go.Heatmap`: an integer A/Z (or N/Z) grid with one exact 1x1
cell per axis-unit, `NaN` for untracked combinations (rendered as
transparent gaps via `hoverongaps=False`), plus `fig.update_yaxes(
scaleanchor="x", scaleratio=1)` so cells are visually square, not just
correctly spaced. The selected/source nuclide is now a `fig.add_shape`
rectangle outline in data coordinates (exactly matching one cell) rather
than a separate oversized marker guessing at pixel size. The Segrè chart
keeps stable nuclides' *true* color even when selected (an outline on top
marks the selection) rather than a third "selected" hue, so the map never
hides what the selection actually is; a legend still shows all three
because Heatmap traces don't produce one on their own -- three invisible
`(x=[None], y=[None])` scatter traces exist purely to draw the swatches.

**Click-to-target broke, then got fixed, via a real investigation, not
guesswork** -- switching to `go.Heatmap` cost the click-to-target
interaction, for reasons confirmed by directly attaching `plotly_click`/
`plotly_selected` listeners in a live browser rather than assumed from
docs:
1. `go.Heatmap` doesn't support Plotly's `selectedpoints` mechanism at
   all. `plotly_click` fires with the correct cell every time; Streamlit's
   `on_select` bridge listens to `plotly_selected`, which came back empty
   for any heatmap interaction (click or box-drag), regardless of
   `dragmode`.
2. The fix pattern is a transparent `go.Scatter` marker per real (A, Z)
   point, layered with the heatmap, since Scatter *does* support
   selection. First attempt (heatmap first, scatter added after) still
   lost every hit-test to the heatmap regardless of trace array order --
   Heatmap apparently wins hit-testing ties over Scatter unconditionally.
   The fix that actually changed `curveNumber` in the click log: give the
   heatmap `hoverinfo="skip"` so Plotly stops considering it for
   hit-testing entirely, and move the hover tooltip + click role onto the
   scatter overlay (`opacity=0.002`, not `0` -- a fully-transparent
   marker gets no hit-testing either, confirmed the same way).
3. Even after the click correctly hit the scatter trace, `plotly_selected`
   *still* didn't populate a plain click, because Plotly's `dragmode`
   (drag gestures) and `clickmode` (stationary clicks) are two independent
   layout properties -- `clickmode` defaults to `"event"` (fires
   `plotly_click` only) and needs `"event+select"` for a plain click to
   also count as a selection. Both are now set on the composition chart:
   `dragmode="select"`, `clickmode="event+select"`.

**What's still unverified, and why that's a tooling limit, not a code
gap**: after all three fixes, synthetic clicks dispatched via the Chrome
DevTools Protocol (`Input.dispatchMouseEvent`) still didn't produce a
populated Streamlit selection -- but an isolation test proved this is a
limitation of that testing method, not the app: a *minimal* fresh
Streamlit app (bare `go.Scatter`, `dragmode="select"`,
`clickmode="event+select"`, nothing else) showed the identical empty
result under the same synthetic clicks. Plotly's real-browser click
handling apparently depends on gesture nuances CDP's synthetic mouse
events don't fully reproduce. The three config fixes above are correct
per Plotly's own documented `dragmode`/`clickmode`/`hoverinfo` semantics
and were each verified to change the *measurable* browser-side behavior
(which trace's `curveNumber` gets hit, whether `plotly_click` fires) --
only the final Streamlit-side selection state couldn't be confirmed via
this environment's tooling. Worth a real manual click-through once
deployed.

**Popover auto-close**: investigated directly rather than assumed --
`PopoverContainer.open` (in Streamlit's own source,
`elements/lib/mutable_popover_container.py`) has a setter, but nothing in
that class or `st.popover()` ever reads `._open` back out to send to the
frontend; it exists to let a script *read* whether a popover is open
(when `on_change="rerun"` is set), not to close one programmatically. A
live click-test inside an open popover confirmed it stays open after
selecting a grid button, matching the documented behavior ("Interacting
with widgets inside of an open popover... keep[s] the popover open").
There is no supported way to force-close a popover from Python in this
Streamlit version -- raised this limitation directly rather than
attempting a fragile undocumented workaround (e.g. injecting JS to
simulate an outside click, which would need `st.components.v1.html`'s
sandboxed iframe to reach into and manipulate the parent document, is
unsupported cross-origin behavior, and would be fragile against Streamlit
version changes).

## Nuclide chart margins fixed, redundant arrival metric removed

**The empty-gutter problem**: both grid charts (the Segrè chart and the
propagation composition chart) were rendered with
`st.plotly_chart(..., width="stretch")`, which stretches the figure to
fill whatever width the Streamlit column happens to be. `scaleanchor="x"`
(equal aspect) then has to pad whichever axis doesn't match that
container's aspect ratio to keep cells square -- for the Segrè chart this
meant a lot of empty space and an N-axis range padded far past where any
real nuclide sits; the propagation composition chart had the same issue.
Stretching to fill a container is the wrong instinct for a chart whose
cell geometry is fixed by the data (1x1 per axis unit): the box handed to
Plotly needs to already have the data's own aspect ratio, or padding is
unavoidable.

**Fix**: added `equal_aspect_grid_size(x_range, y_range, *, cell_px=20,
has_colorbar, min_width=480, max_width=1100)` to `viz/theme.py`. It
computes an explicit `(width, height, margin)` box from the actual
tracked A/Z (or N/Z) range at a fixed pixel-per-cell size, capping total
width at `max_width` by shrinking `cell_px` proportionally if the grid
would otherwise be too wide (the propagation chart's wider tracked mass
range hits this cap; the Segrè chart doesn't). Both
`composition_nuclide_chart_figure` and `segre_chart_figure` now call this
and set the returned `width`/`margin` directly on the figure, and both
`st.plotly_chart` call sites switched from `width="stretch"` to
`width="content"` so the box Plotly receives is the one already sized to
match the data -- nothing left to pad. Verified via kaleido
(composition chart: 1100x511px, colorbar-clamped; Segrè chart: 840x690px,
unclamped -- both dramatically tighter than before) and confirmed live in
the browser: the Segrè chart's N-axis now runs ~0-38 instead of padding
into negative values, with visibly taller, better-proportioned cells.

**Removed the "P(ever becomes ...)" metric** from the propagation page,
between the arrival PDF chart and the composition snapshot section, per
request -- for the "first passage" model this panel implements, that
probability is always exactly 1 (the transport matrix guarantees the
source eventually leaves the transient states), so the metric never
carried information. Confirmed no other code referenced the removed
`st.metric` call or its inputs.

## CRPropa3-data cross-section model added (Panels 1 and 3)

Originally deferred in this plan's Context section because `CRPropa_model`
needs `crisp.data_download.fetch_crpropa_tables()` to pull tables from the
CRPropa3-data GitHub repo at runtime -- unlike GDR Atlas/PSB/SimProp, whose
data ships inside `crisp-pypi` itself. Added now, using exactly that
utility rather than reimplementing the fetch: both
`crisp_adapter/xsec.py` and `crisp_adapter/propagation.py` gained a
`_build_crpropa_model()` builder that calls
`fetch_crpropa_tables(tables=["PD_Talys1.8_Khan"])` (the one table variant
CRPropa itself defaults to for photodisintegration) and constructs
`CRPropa_model(path=tables_root + "PD_Talys1.8_Khan/")`. The download is
cached by crisp itself under `~/.cache/crisp/CRPropa3-data/tables/` --
`fetch_crpropa_tables` no-ops if the table is already present -- and the
builder itself sits behind each module's existing `st.cache_resource`, so
only the very first selection in a process pays the network fetch.

**Why this one doesn't hit the GDR Atlas problem**: measured directly
rather than assumed, since GDR Atlas was excluded from Panel 3 for
exactly this reason (8,980 nuclei, 90+s `InteractionCore` build). CRPropa's
Talys 1.8 table covers 179 nuclei up to Fe-56 (Z<=26) -- comparable to
PSB/SimProp's ~51-183 tracked species -- and builds an `InteractionCore`
on the reduced 60-point boost grid in ~4s. Added to both
`crisp_adapter/xsec.py`'s `MODEL_BUILDERS` (Cross-Section Explorer, always
available as a comparison overlay) and `crisp_adapter/propagation.py`'s
`XSEC_MODEL_BUILDERS` (Cosmic Journey Simulator's `InteractionCore`,
alongside PSB and SimProp) -- GDR Atlas stays excluded from the latter,
unchanged.

**Verified working, not just headlessly**: `xsec.build_model`,
`xsec.available_nuclides`/`query_cross_section`, and
`propagation.available_nuclides`/`compute_arrival` all exercised directly
against the real network-backed model (179/183 tracked nuclides, nonzero
Fe-56 cross section, a valid arrival PDF). `AppTest` driven through both
UI selectors (`Compare models` multiselect on Panel 1, `Nuclear
(cross-section) model` selectbox on Panel 3) confirmed no exceptions.
Then confirmed in a real running browser via CDP: Panel 1's overlay plot
shows CRPropa3-data's curve tracking GDR Atlas/PSB/SimProp through the
giant-dipole-resonance region; Panel 3 rebuilds its `InteractionCore` and
re-renders the arrival PDF and composition chart (visibly the densest
nuclide grid of the three models, matching its larger tracked-species
count) with no errors.

## Log-scale distance slider, linear cross-section axis, energy-weighted toggle

Three requested legibility/physics fixes, one per panel:

**Panel 3's snapshot-distance slider is now log-scale**, not linear.
`screens/propagation.py`'s "Composition at one distance" slider used to
range linearly over `[l_min, l_max]` -- the same window `compute_arrival`
adaptively sizes to the 0.5-99.5th percentile of arrival probability,
which regularly spans 2-3 decades. A linear slider spent almost all its
travel on the (visually dominant but often low-density) long-distance
tail, making the short-distance end -- frequently where most of the PDF's
actual mass sits -- nearly impossible to land on precisely. Fixed the same
way the injection-energy slider already works: the widget's own key now
stores `log10(L)` (`prop_snapshot_log_l`, `step=0.02`), and `l_mpc = 10 **
log_l` is computed after. Verified live: slider value 1.25 correctly
showed `= 17.86 Mpc` (10^1.25 approx 17.8, matching after the app's own
higher-precision default_l feed).

**Cross-Section Explorer's y-axis is now linear**, not log. The giant
dipole resonance is the physically interesting feature on this chart, and
a log-decade axis compressed its peak into a small fraction of the plot
height while devoting most of the vertical space to the near-zero tails
on either side. Dropped `log_y=True` in `viz/xsec_plots.py`'s
`apply_layout` call (also dropped the `np.clip(sigma, 1e-6, None)` floor
that existed only to keep a log axis from choking on zeros -- irrelevant,
and slightly distorting, on a linear one). Confirmed live: the ⁵⁶Fe
resonance peak (~90-115 mb depending on model) now reads clearly against
a 0-120 mb linear axis.

**Energy-weighted cross-section toggle added**, using crisp's own
transform rather than reimplementing it --
`crisp.photonuclear_cross_sections.energy_weight_sigma(sigma, eps)`,
which computes $g(\varepsilon) = (2/\varepsilon^2)\int_0^\varepsilon
\varepsilon' \sigma(\varepsilon')\, d\varepsilon'$, the actual integrand
`crisp.interaction_rates.compute_rates` folds against an isotropic photon
field's energy density to get an interaction rate (per the method paper).
`crisp_adapter/xsec.py`'s `query_cross_section` gained a `weighted: bool`
parameter that applies this transform to the already-computed
`model.cross_section(...)` row; `viz/xsec_plots.py`'s
`cross_section_figure` gained a matching `weighted` flag that swaps the
title and y-axis label ($g(\varepsilon)$ vs. $\sigma$). Wired to a new
`st.checkbox` in `screens/cross_sections.py`, with the transform's
formula and physical meaning added to the panel's "Physics behind this
panel" expander. Confirmed the transform actually *reshapes* the curve
(not just rescales it) both by direct calculation (⁵⁶Fe/PSB: raw peak 89.6
mb at 18.6 MeV -> weighted peak 52.6 mb at 22.7 MeV, then a long
1/y^2-ish tail) and by rendering it via kaleido.

**Checkbox click unverifiable via CDP, same known limitation as before**:
synthetic `Input.dispatchMouseEvent` clicks on the checkbox's native
`<input type="checkbox">` (correct element, correct coordinates, both
verified via `getBoundingClientRect()`) didn't toggle the visible state in
two separate attempts, consistent with the CDP synthetic-click gap already
documented earlier in this file for the composition chart's click-to-target
scatter overlay -- not re-litigated here, just re-encountered on a
different widget type. The underlying behavior was instead confirmed via
`AppTest` (`checkbox.set_value(True).run()` succeeds, no exception) and by
computing/rendering the transform directly, which is what actually proves
the feature works; real manual click-through recommended once deployed.

## Cross-section model registry consolidated into crisp_adapter/xsec_models.py

Prompted by a question worth investigating directly: is Panel 3 actually
using crisp's own nuclear-model machinery correctly? Read `crisp/core.py`
end to end rather than assuming. It turns out crisp ships named per-model
subclasses (`InteractionCore_PSB_CMB`, `InteractionCore_SimProp_CMB`,
`InteractionCore_CRPdata_CMB`, `InteractionCore_CRPdata_EBL`,
`InteractionCore_Source`) that look, at a glance, like "the" way to wire a
model into an `InteractionCore` -- but every one of them is an explicitly
**deprecated** wrapper whose own docstring says to construct the base
class directly instead, e.g. `InteractionCore_PSB_CMB`: "Deprecated
wrapper. Construct the base class directly instead:
`InteractionCore(xsec_model=PSB_model(), ...)`." That's exactly the
pattern `crisp_adapter/propagation.py`'s `get_core()` already used, and
matches the base class's own documented `xsec_model` parameter ("a
`Cross_Section_Model` instance (e.g. `PSB_model()`, `SimProp_model(M=2)`,
`CRPropa_model(path=...)`)"). Verified rather than just read: built a core
for each offered model and inspected `core.xsec_model`'s type and
`.nuclei` count (correct in all three cases), then re-ran the same check
under `-W error::DeprecationWarning` -- nothing fired, confirming the
adapter never touches the deprecated wrapper path.

**What genuinely was worth fixing**: `crisp_adapter/xsec.py` (Panel 1) and
`crisp_adapter/propagation.py` (Panel 3) each built their *own* separate
`PSB_model()`/`SimProp_model()`/`CRPropa_model()` instance behind their
own separate `st.cache_resource`. Functionally harmless (both panels still
got a correct, correctly-typed model), but wasteful: switching from Panel
1 to Panel 3 (or back) with the same model selected paid a second
build -- and for CRPropa3-data specifically, that included redundantly
checking/re-touching the on-disk table cache. Consolidated the registry
and the single `@st.cache_resource` builder into a new
`crisp_adapter/xsec_models.py`; both `xsec.py` and `propagation.py` now
import `build_model`/`MODEL_BUILDERS` from there instead of each defining
their own. `xsec.py` re-exports `MODEL_BUILDERS` (screens/cross_sections.py
still reads `xsec.MODEL_BUILDERS`, unchanged); `propagation.py`'s
`XSEC_MODEL_BUILDERS` is now just the shared registry filtered to exclude
GDR Atlas, keeping the same name so `screens/propagation.py` needed no
changes either.

Verified the consolidation actually shares state, not just code: built
`PSB_model` via `xsec.build_model('PSB (1976)')`, separately built a core
via `propagation.get_core(PhysicsConfig(xsec_model='PSB (1976)', ...))`,
and confirmed `core.xsec_model is` the first instance (identical `id()`) --
one physical `PSB_model` object now serves both panels, not two
independent ones. Full `AppTest` regression across all four pages,
including driving the CRPropa selector on both panels, passes clean.

## Section icons replace circled numbers in page titles

Requested icons: a target/bullseye for Cross-Section Explorer, an atom for
Nuclear Decay Explorer, a rocket for Cosmic Journey Simulator -- used in
place of the ①②③ unicode digits every `st.title()` (and the Home page's
matching demo cards) used until now.

**No literal "atom" glyph exists in Streamlit's bundled Material Symbols
set** -- checked directly against `streamlit.material_icon_names.
ALL_MATERIAL_ICONS` (4,267 names) rather than guessing: no match for
"atom", "molecule", "electron", "nuclear", or "particle". `orbit` (rings
around a center point) is the closest visual stand-in and was confirmed by
rendering it live -- reads clearly as a nucleus-with-orbiting-electron
glyph at title size. `target` is a literal, exact-name match for the
bullseye ask. `rocket_launch` was already in use.

**Same three icons now appear in four places, not just the page titles**,
for visual consistency between the sidebar nav and the pages it links to
(previously the sidebar used unrelated `:material/bolt:` and
`:material/science:` for these two entries): `st.title()` in each of
`screens/cross_sections.py`, `screens/nuclear_decays.py`,
`screens/propagation.py`; the `st.Page(..., icon=...)` calls and
`st.page_link(..., icon=...)` calls in `app.py`; and the matching demo
card headers (`st.markdown("#### ...")`) on `screens/home.py`. Confirmed
via a throwaway preview app that Streamlit's `:material/name:` icon
shorthand renders identically in `st.title`, `st.Page`, `st.page_link`,
and plain `st.markdown` strings -- one consistent monochrome icon style
throughout, rather than mixing in color emoji for some of the four
locations. `st.Page`'s `icon=` parameter accepting the material shorthand
(not just single-emoji, which is all `app.py` had used for `st.Page` icons
before) was verified with a minimal `AppTest`, not assumed.

Verified live: root-URL load shows the sidebar's four nav icons and the
Home page's three demo cards using the new icons consistently; the
Cross-Section Explorer's page title renders a large bullseye target icon
matching its sidebar entry exactly. (A raw new-tab CDP navigation straight
to `/home` briefly showed Streamlit's own "Page not found... running the
app's main page" toast before resolving -- reproduced only via that direct
tab-creation testing path, not via the root URL or in-app navigation, so
noted as a testing artifact rather than investigated further.)

## CRPropa3-data model: fixed missing light nuclei (deuteron, triton, He-3, He-4)

Reported directly by the user rather than found in testing: the
CRPropa3-data option was "not good enough" for nuclei with A<=12. Verified
why -- `CRPropa3-data`'s Talys 1.8 (Khan) table (a statistical nuclear
model) simply has no entries at all for deuteron, triton, He-3, or He-4:
none of `(1,2)`, `(1,3)`, `(2,3)`, `(2,4)` appear in its `.nuclei`. That
last one matters a lot here: He-4 is one of this app's own preset
nuclides, so selecting CRPropa3-data and the He-4 preset together
silently produced a source that couldn't propagate at all.

**Fix**: `crisp_adapter/xsec_models.py`'s `_build_crpropa_model()` now
also fetches the `PD_external` table and combines it with Talys via
`crisp.photonuclear_cross_sections.Model_Rack`, per the user's specific
request. One correctness issue found and fixed along the way, not just
assumed away: `Model_Rack.cross_section` *sums* every member model's
contribution for a nucleus both cover, rather than picking one -- and
Talys and PD_external actually do overlap on 10 light nuclei (Li-6/7,
Be-7/9/10/11, B-10/11, C-10/11), each with independently-tabulated,
non-identical, comparable-magnitude cross sections (verified directly,
e.g. B-10's peak cross section is ~7 mb in both tables) -- combining them
unfiltered would have silently doubled the interaction rate for all ten.
Fixed using `Cross_Section_Model`'s own `filter_nuclei` constructor hook
(a `(Z, A) -> bool` predicate applied while `CRPropa_model` parses its
table): `PD_external` is built with a filter excluding every nucleus
already in the Talys table, leaving zero overlap, so the rack's combined
183 nuclei -- 179 from Talys plus deuteron/triton/He-3/He-4 from
`PD_external` -- each come from exactly one source. Verified directly:
`B-10`'s cross section from the combined rack matches the Talys-only
value exactly (no doubling), and He-4 now has a real, nonzero cross
section and successfully computes a propagation arrival distribution
where it previously couldn't be tracked at all. Relabeled the option
"CRPropa3-data (Talys 1.8 + external)" to reflect the combination.
`InteractionCore` build time is unaffected in practice (~5s vs. ~4s
before, both well within budget).
