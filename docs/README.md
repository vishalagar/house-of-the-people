# Docs

- [spec.md](spec.md): product and data spec.
- [sources/](sources/README.md): where the debate PDFs come from and how they are fetched.
- [pilot/](pilot/README.md): numbers from the LS3 + LS16 pilot (crawl, extract, segment).
- [pilot/hindi/](pilot/hindi/README.md): Hindi text, legacy fonts and the converter licence.
- [pilot/linking/](pilot/linking/README.md): matching speakers to MPs.
- [site/](site/README.md): how the site's data is built and refreshed, and what is counted.
- [pilot/full-crawl-plan/](pilot/full-crawl-plan/README.md): size of all 18 Lok Sabhas, and two crawl routes.

Legacy Hindi font conversion uses indic2unicode (GPLv3). It is installed and run locally only
(`$ATLAS_DATA_DIR/vendor`, as a separate process) and is not distributed with this repo.
