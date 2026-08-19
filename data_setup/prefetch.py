"""Not used by the MVP -- Panels 1-3 only need crisp models that ship their
data inside the package (GDR_atlas, PSB_model, SimProp_model, the bundled
nubase decay table). Keep this here for when CRPropa_model, TabulatedDisintegration,
or Photomeson are added: run it as a Docker build-time layer (see Dockerfile),
never on cold start, so the tables are baked into the image.

    RUN python data_setup/prefetch.py
"""

from __future__ import annotations


def main() -> None:
    from crisp.data_download import fetch_astrophomes, fetch_crpropa_tables

    fetch_crpropa_tables()
    fetch_astrophomes()


if __name__ == "__main__":
    main()
