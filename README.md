---
title: crisp Interactive Showcase
emoji: ☄️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 8501
pinned: false
license: mit
---

# crisp — interactive physics showcase

An interactive Streamlit site for [`crisp`](https://github.com/mohller/crisp)
(Cosmic Ray Stochastic Interactions for Propagation), a Python package that
computes ultra-high-energy cosmic ray propagation physics: photodisintegration
cross sections, nuclear decays, and nuclear-cascade transport solved exactly
as a matrix exponential.

Three demos, in increasing order of what they compute:

1. **Cross-Section Explorer** — pick a nuclide, overlay cross-section models,
   see the giant dipole resonance.
2. **Nuclear Decay Explorer** — half-lives, branching ratios, a Segrè chart.
3. **Cosmic Journey Simulator** — inject a nucleus at a chosen energy and
   watch it fragment across cosmic distances (built on `crisp.core.InteractionCore`).

See [`PLAN.md`](./PLAN.md) for the full design rationale, including exactly
which parts of the `crisp` API each demo uses and why.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate   # use --copies if your
                                                       # project dir is on a
                                                       # filesystem without
                                                       # symlink support (e.g. vfat/exFAT)
pip install -r requirements.txt
streamlit run app.py
```

Then open http://localhost:8501.

## Run with Docker

```bash
docker build -t crisp-showcase .
docker run -p 8501:8501 crisp-showcase
```

## Deploy

**Primary target: Hugging Face Spaces (Docker SDK, `cpu-basic` free
hardware).** Push this repo to a new Space — the YAML frontmatter above is
already set up for it (`sdk: docker`, `app_port: 8501`). The Cosmic Journey
Simulator builds a matrix-exponential transport model on first use and
benefits from the free tier's 2 vCPU / 16 GB RAM.

**Fallback: Streamlit Community Cloud** — zero-Docker, git-push deploy, but
its ~1 GB RAM is tighter; see `PLAN.md` for what to trim if you use it
instead.
